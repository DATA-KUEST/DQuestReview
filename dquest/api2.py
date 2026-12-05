"""Review methods, reporting checklists, GRADE, meta-analysis, literature search, open-access PDFs,
stopping rules, per-user settings and desktop-mode endpoints."""
import io
from collections import Counter
import json
import math
import os
import random
import re
import secrets
import socket
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from scipy import stats

from . import ai, db, meta, methods, sources, tunnel
from . import main as M

router = APIRouter()
cu = M.current_user


# ======================================================================= review methods
@router.get("/api/methods")
def get_methods():
    return {"review_types": {k: {"name": v["name"], "framework": v["framework"], "reporting": v["reporting"],
                                 "modules": v["modules"], "reviewers": v["reviewers"], "guidance": v["guidance"],
                                 "exclusion_reasons": methods.exclusion_reasons(k)}
                             for k, v in methods.REVIEW_TYPES.items()},
            "frameworks": methods.FRAMEWORKS}


# ======================================================================= reporting checklist
@router.get("/api/projects/{pid}/reporting")
def reporting(pid: int, user=Depends(cu)):
    p = M.membership(pid, user)
    name = methods.review_type(p.get("review_type"))["reporting"]
    saved = {r["item"]: r for r in db.rows("SELECT * FROM reporting_items WHERE project_id=? AND checklist=?", (pid, name))}
    items = [{"item": i, "section": sec, "topic": t, "text": txt,
              "status": saved.get(i, {}).get("status", ""), "location": saved.get(i, {}).get("location", "")}
             for i, sec, t, txt in methods.CHECKLISTS[name]]
    return {"checklist": name, "items": items}


class ItemIn(BaseModel):
    status: str = ""
    location: str = ""


@router.put("/api/projects/{pid}/reporting/{item}")
def save_item(pid: int, item: str, body: ItemIn, user=Depends(cu)):
    p = M.membership(pid, user)
    name = methods.review_type(p.get("review_type"))["reporting"]
    if item not in {i[0] for i in methods.CHECKLISTS[name]} or body.status not in ("", "done", "partial", "na"):
        raise HTTPException(400, "Unknown item or status")
    db.execute("INSERT INTO reporting_items(project_id, checklist, item, status, location) VALUES (?,?,?,?,?) "
               "ON CONFLICT(project_id, checklist, item) DO UPDATE SET status=excluded.status, location=excluded.location",
               (pid, name, item, body.status, body.location.strip()))
    return {"ok": True}


# ======================================================================= GRADE
GRADE_DOMAINS = ["risk_of_bias", "inconsistency", "indirectness", "imprecision", "publication_bias"]
GRADE_UPGRADES = ["large_effect", "dose_response", "confounding"]
CERTAINTY = {4: "High", 3: "Moderate", 2: "Low", 1: "Very low"}


def grade_certainty(d: dict) -> dict:
    start = 4 if d.get("design", "rct") == "rct" else 2
    down = sum(min(2, max(0, int(d.get("domains", {}).get(k, {}).get("level", 0) or 0))) for k in GRADE_DOMAINS)
    up = sum(min(2 if k == "large_effect" else 1, max(0, int(d.get("upgrades", {}).get(k, 0) or 0))) for k in GRADE_UPGRADES)
    level = max(1, min(4, start - down + up))
    return {"start": start, "downgrade": down, "upgrade": up, "level": level, "certainty": CERTAINTY[level],
            "symbols": "⊕" * level + "◯" * (4 - level)}


@router.get("/api/projects/{pid}/grade")
def grade_list(pid: int, user=Depends(cu)):
    M.membership(pid, user)
    out = []
    for g in db.rows("SELECT * FROM grade_outcomes WHERE project_id=? ORDER BY position, id", (pid,)):
        d = json.loads(g["data"])
        out.append({"id": g["id"], **d, **grade_certainty(d)})
    return out


class GradeIn(BaseModel):
    data: dict


@router.post("/api/projects/{pid}/grade")
def grade_add(pid: int, body: GradeIn, user=Depends(cu)):
    M.membership(pid, user)
    if not str(body.data.get("outcome", "")).strip():
        raise HTTPException(400, "Outcome name required")
    pos = db.row("SELECT COALESCE(MAX(position),0)+1 n FROM grade_outcomes WHERE project_id=?", (pid,))["n"]
    cur = db.execute("INSERT INTO grade_outcomes(project_id, data, position) VALUES (?,?,?)", (pid, json.dumps(body.data), pos))
    return {"id": cur.lastrowid}


@router.put("/api/projects/{pid}/grade/{gid}")
def grade_save(pid: int, gid: int, body: GradeIn, user=Depends(cu)):
    M.membership(pid, user)
    db.execute("UPDATE grade_outcomes SET data=? WHERE id=? AND project_id=?", (json.dumps(body.data), gid, pid))
    return {"ok": True}


@router.delete("/api/projects/{pid}/grade/{gid}")
def grade_delete(pid: int, gid: int, user=Depends(cu)):
    M.membership(pid, user)
    db.execute("DELETE FROM grade_outcomes WHERE id=? AND project_id=?", (gid, pid))
    return {"ok": True}


LEVEL_TXT = {0: "Not serious", 1: "Serious (−1)", 2: "Very serious (−2)"}


def grade_rows(pid, user):
    out = [["Outcome", "Importance", "No. of studies", "Participants", "Design", "Risk of bias", "Inconsistency",
            "Indirectness", "Imprecision", "Publication bias", "Upgrades", "Relative effect (95% CI)",
            "Absolute effect", "Certainty", "Footnotes / reasons"]]
    for g in grade_list(pid, user):
        dom = g.get("domains", {})
        ups = [k.replace("_", " ") + f" (+{g['upgrades'][k]})" for k in GRADE_UPGRADES if int(g.get("upgrades", {}).get(k, 0) or 0)]
        notes = [f"{k.replace('_', ' ').capitalize()}: {dom[k].get('reason')}" for k in GRADE_DOMAINS if dom.get(k, {}).get("reason")]
        if g.get("footnotes"):
            notes.append(g["footnotes"])
        out.append([g.get("outcome"), g.get("importance", ""), g.get("n_studies", ""), g.get("n_participants", ""),
                    "Randomised trials" if g.get("design", "rct") == "rct" else "Observational studies"]
                   + [LEVEL_TXT[int(dom.get(k, {}).get("level", 0) or 0)] for k in GRADE_DOMAINS]
                   + ["; ".join(ups) or "None", g.get("effect_relative", ""), g.get("effect_absolute", ""),
                      f"{g['symbols']} {g['certainty']}", " | ".join(notes)])
    return out


# ======================================================================= meta-analysis
class AnalysisIn(BaseModel):
    name: Optional[str] = None
    data_type: Optional[str] = None
    measure: Optional[str] = None
    settings: Optional[dict] = None


def _analysis(pid, aid):
    a = db.row("SELECT * FROM ma_analyses WHERE id=? AND project_id=?", (aid, pid))
    if not a:
        raise HTTPException(404, "Analysis not found")
    a["settings"] = json.loads(a["settings"] or "{}")
    a["rows"] = [dict(r, data=json.loads(r["data"])) for r in
                 db.rows("SELECT * FROM ma_rows WHERE analysis_id=? ORDER BY position, id", (aid,))]
    return a


@router.get("/api/projects/{pid}/ma")
def ma_list(pid: int, user=Depends(cu)):
    M.membership(pid, user)
    return {"analyses": db.rows("SELECT a.id, a.name, a.data_type, a.measure, (SELECT COUNT(*) FROM ma_rows r WHERE r.analysis_id=a.id) AS k "
                                "FROM ma_analyses a WHERE project_id=? ORDER BY id", (pid,)),
            "measures": meta.MEASURES, "inputs": meta.INPUTS}


@router.post("/api/projects/{pid}/ma")
def ma_create(pid: int, body: AnalysisIn, user=Depends(cu)):
    p = M.membership(pid, user)
    if body.data_type not in meta.MEASURES or body.measure not in meta.MEASURES.get(body.data_type, {}):
        raise HTTPException(400, "Choose a valid data type and effect measure")
    settings = {"method": "REML", "hksj": False} | (body.settings or {})
    cur = db.execute("INSERT INTO ma_analyses(project_id, name, data_type, measure, settings) VALUES (?,?,?,?,?)",
                     (pid, (body.name or "").strip() or "Analysis", body.data_type, body.measure, json.dumps(settings)))
    aid = cur.lastrowid
    # one row per included study; prevalence data pre-filled from extraction where available
    inc = M._included(p)
    ext = {}
    if body.data_type == "proportion":
        fields = {f["name"].lower(): f["id"] for f in db.rows("SELECT id, name FROM extraction_fields WHERE project_id=?", (pid,))}
        fx = next((fields[k] for k in fields if "number of cases" in k or k.startswith("events")), None)
        fn = next((fields[k] for k in fields if k.startswith("sample size")), None)
        if fx and fn:
            for e in db.rows("SELECT ref_id, user_id, data FROM extractions WHERE ref_id IN (%s) ORDER BY user_id" %
                             (",".join(str(r["id"]) for r in inc) or "NULL")):
                d = json.loads(e["data"])
                if e["ref_id"] not in ext or e["user_id"] == 0:
                    ext[e["ref_id"]] = {"x": d.get(str(fx), ""), "n": d.get(str(fn), "")}
    for i, r in enumerate(inc):
        db.execute("INSERT INTO ma_rows(analysis_id, ref_id, label, data, position) VALUES (?,?,?,?,?)",
                   (aid, r["id"], M.study_label(r), json.dumps(ext.get(r["id"], {})), i))
    return {"id": aid}


@router.get("/api/projects/{pid}/ma/{aid}")
def ma_get(pid: int, aid: int, user=Depends(cu)):
    M.membership(pid, user)
    a = _analysis(pid, aid)
    a["result"] = meta.run(a["data_type"], a["measure"], a["rows"], a["settings"].get("method", "REML"), a["settings"].get("hksj", False))
    return a


@router.patch("/api/projects/{pid}/ma/{aid}")
def ma_update(pid: int, aid: int, body: AnalysisIn, user=Depends(cu)):
    M.membership(pid, user)
    a = _analysis(pid, aid)
    if body.name is not None:
        db.execute("UPDATE ma_analyses SET name=? WHERE id=?", (body.name.strip() or "Analysis", aid))
    if body.measure is not None:
        if body.measure not in meta.MEASURES[a["data_type"]]:
            raise HTTPException(400, "Measure does not fit this data type")
        db.execute("UPDATE ma_analyses SET measure=? WHERE id=?", (body.measure, aid))
    if body.settings is not None:
        st = a["settings"] | body.settings
        if st.get("method") not in ("REML", "DL", "FE"):
            raise HTTPException(400, "method must be REML, DL or FE")
        db.execute("UPDATE ma_analyses SET settings=? WHERE id=?", (json.dumps(st), aid))
    return {"ok": True}


@router.delete("/api/projects/{pid}/ma/{aid}")
def ma_delete(pid: int, aid: int, user=Depends(cu)):
    M.membership(pid, user)
    db.execute("DELETE FROM ma_analyses WHERE id=? AND project_id=?", (aid, pid))
    return {"ok": True}


class RowsIn(BaseModel):
    rows: list


@router.put("/api/projects/{pid}/ma/{aid}/rows")
def ma_rows(pid: int, aid: int, body: RowsIn, user=Depends(cu)):
    M.membership(pid, user)
    _analysis(pid, aid)
    conn = db.get_conn()
    conn.execute("DELETE FROM ma_rows WHERE analysis_id=?", (aid,))
    for i, r in enumerate(body.rows):
        label = str(r.get("label", "")).strip()
        if not label:
            continue
        data = {k: str(v).strip() for k, v in (r.get("data") or {}).items()}
        conn.execute("INSERT INTO ma_rows(analysis_id, ref_id, label, subgroup, included, data, position) VALUES (?,?,?,?,?,?,?)",
                     (aid, r.get("ref_id"), label, str(r.get("subgroup", "")).strip(), 1 if r.get("included", True) else 0, json.dumps(data), i))
    conn.commit()
    return ma_get(pid, aid, user)


@router.get("/api/projects/{pid}/ma/{aid}/script")
def ma_script(pid: int, aid: int, lang: str = "r", user=Depends(cu)):
    M.membership(pid, user)
    a = _analysis(pid, aid)
    fn = meta.r_script if lang == "r" else meta.stata_script
    text = fn(a["name"], a["data_type"], a["measure"], a["rows"], a["settings"].get("method", "REML"), a["settings"].get("hksj", False))
    safe = "".join(c if c.isalnum() else "_" for c in a["name"])[:40]
    ext = "R" if lang == "r" else "do"
    return Response(text, media_type="text/plain", headers={"Content-Disposition": f'attachment; filename="{safe}.{ext}"'})


def _fmt(x, pct=False):
    if x is None:
        return ""
    return f"{100 * x:.1f}" if pct else (f"{x:.3f}" if abs(x) < 100 else f"{x:.1f}")


def ma_rows_export(pid, user):
    out = [["Analysis", "Measure", "Model", "Study", "Subgroup", "Estimate", "95% CI lower", "95% CI upper", "Weight (random) %",
            "Weight (fixed) %"]]
    for a in db.rows("SELECT id FROM ma_analyses WHERE project_id=? ORDER BY id", (pid,)):
        r = ma_get(pid, a["id"], user)
        res, pct = r["result"], r["data_type"] == "proportion"
        model = {"REML": "Random effects (REML)", "DL": "Random effects (DerSimonian–Laird)", "FE": "Fixed effect (inverse variance)"}[r["settings"].get("method", "REML")]
        if r["settings"].get("hksj"):
            model += " + Hartung–Knapp"
        for s in res["studies"]:
            out.append([r["name"], res["measure_name"], model, s["label"], s["subgroup"], _fmt(s["est"], pct), _fmt(s["lo"], pct),
                        _fmt(s["hi"], pct), f"{s['w_random']:.1f}", f"{s['w_fixed']:.1f}"])
        ov = res.get("overall")
        if ov:
            key = "fixed" if r["settings"].get("method") == "FE" else "random"
            m = ov[key]
            out.append([r["name"], res["measure_name"], model, "POOLED", "", _fmt(m["est_bt"], pct), _fmt(m["lo_bt"], pct), _fmt(m["hi_bt"], pct), "100", ""])
            out.append([r["name"], "", "", f"Heterogeneity: Q={ov['Q']:.2f}, df={ov['df']}, p={ov['pQ'] if ov['pQ'] is None else round(ov['pQ'], 4)}, "
                        f"I²={ov['I2']:.1f}%, τ²={ov['tau2']:.4f}" + (f"; 95% prediction interval {_fmt(m.get('pi_lo_bt'), pct)} to {_fmt(m.get('pi_hi_bt'), pct)}" if m.get("pi_lo_bt") is not None else ""),
                        "", "", "", "", "", ""])
        out.append([])
    return out


# ======================================================================= literature search import
class SearchIn(BaseModel):
    source: str              # pubmed | openalex
    query: str
    max_records: int = 5000
    source_name: str = ""


def _email(user):
    return db.get_setting(f"user:{user['id']}:email", "") or ""


def _oa_key(user):
    return db.get_setting(f"user:{user['id']}:openalex_key", "") or ""


@router.post("/api/projects/{pid}/search/count")
def search_count(pid: int, body: SearchIn, user=Depends(cu)):
    M.membership(pid, user)
    if not body.query.strip():
        raise HTTPException(400, "Enter a search query")
    try:
        if body.source == "pubmed":
            return sources.pubmed_count(body.query, _email(user))
        if body.source == "openalex":
            out = sources.openalex_count(body.query, _email(user), _oa_key(user))
            if not _oa_key(user) and out["count"] > 10000:
                out["note"] = "OpenAlex allows 10,000 records per search without an API key; add a free key in Settings to import more."
            return out
    except sources.SourceError as e:
        raise HTTPException(502, str(e))
    raise HTTPException(400, "Unknown source")


@router.post("/api/projects/{pid}/search/import")
def search_import(pid: int, body: SearchIn, user=Depends(cu)):
    M.membership(pid, user)
    n = max(1, min(20000, body.max_records))
    try:
        if body.source == "pubmed":
            recs, name = sources.pubmed_fetch(body.query, n, _email(user)), body.source_name or "PubMed"
        elif body.source == "openalex":
            recs, name = sources.openalex_fetch(body.query, n, _email(user), _oa_key(user)), body.source_name or "OpenAlex"
        else:
            raise HTTPException(400, "Unknown source")
    except sources.SourceError as e:
        raise HTTPException(502, str(e))
    if not recs:
        raise HTTPException(400, "The search returned no records")
    cur = db.execute("INSERT INTO imports(project_id, filename, source_name, source_type, record_count, search_query, search_date) "
                     "VALUES (?,?,?,?,?,?,?)", (pid, f"{body.source} search", name, "database", len(recs), body.query.strip(),
                                                date.today().isoformat()))
    iid = cur.lastrowid
    conn = db.get_conn()
    conn.executemany(f"INSERT INTO refs(project_id, import_id, {M.FIELDS_SQL}) VALUES (?,?,{','.join('?' * len(M.parsers.FIELDS))})",
                     [(pid, iid, *[r[f] for f in M.parsers.FIELDS]) for r in recs])
    conn.commit()
    try:
        M.rank_ml(pid, user)
    except Exception:
        pass
    return {"import_id": iid, "count": len(recs)}


# ======================================================================= open-access PDFs
def _store_pdf(pid, rid, data: bytes, name: str):
    (M.pdf_dir() / f"{pid}_{rid}.pdf").write_bytes(data)
    text = ""
    try:
        from pypdf import PdfReader
        text = "\n".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(data)).pages)
    except Exception:
        pass
    db.execute("UPDATE refs SET pdf_name=?, fulltext=? WHERE id=?", (name, text, rid))


class FindIn(BaseModel):
    limit: int = 40


@router.post("/api/projects/{pid}/pdfs/find")
def find_pdfs(pid: int, body: FindIn, user=Depends(cu)):
    p = M.membership(pid, user)
    email = _email(user)
    cands = [r for r in M.project_state(p).values() if r["ta_status"] == "include" and not r["pdf_name"]]
    no_doi = [r for r in cands if not r["doi"]]
    cands = [r for r in cands if r["doi"]][: max(1, min(200, body.limit))]

    def work(r):
        info = sources.oa_pdf_candidates(r["doi"], email)
        for url in info["pdf_urls"][:4]:
            try:
                return r, sources.download_pdf(url), url, info["landing"]
            except sources.SourceError:
                continue
        return r, None, None, info["landing"]

    found, missing = [], []
    with ThreadPoolExecutor(max_workers=4) as ex:
        for r, data, url, landing in ex.map(work, cands):
            if data:
                _store_pdf(pid, r["id"], data, f"{r['doi'].replace('/', '_')}.pdf")
                found.append({"id": r["id"], "title": r["title"], "url": url})
            else:
                missing.append({"id": r["id"], "title": r["title"], "landing": landing})
    return {"checked": len(cands), "found": found, "missing": missing,
            "no_doi": [{"id": r["id"], "title": r["title"]} for r in no_doi]}


# ======================================================================= stopping rules
def _relevant(r):
    if r["ta_status"] == "include":
        return True
    return r["ta_status"] in ("in_progress", "conflict") and any(v["decision"] != "exclude" for v in r["_votes"]["ta"])


def _seen(r):
    return bool(r["_votes"]["ta"]) or bool(r["ta_final"])


@router.get("/api/projects/{pid}/stopping")
def stopping(pid: int, target: float = 0.95, alpha: float = 0.05, user=Depends(cu)):
    p = M.membership(pid, user)
    target = min(0.99, max(0.5, target))
    state = M.project_state(p)
    recs = list(state.values())
    seen = [r for r in recs if _seen(r)]
    found = sum(_relevant(r) for r in seen)
    out = {"total": len(recs), "screened": len(seen), "unscreened": len(recs) - len(seen), "relevant_found": found,
           "target": target, "alpha": alpha}

    # 1) model-based estimate of relevant records still unscreened
    labels = {r["id"]: int(_relevant(r)) for r in seen}
    criteria = " ".join(filter(None, [p["question"], M.project_question_text(p), p["criteria_include"]]))
    est = None
    try:
        est = ai.ml_estimate(recs, labels, criteria, cache_key=(str(db.db_path()), pid))
    except Exception:
        est = None
    if est:
        lo, hi = max(0.0, est["expected"] - 1.96 * est["sd"]), est["expected"] + 1.96 * est["sd"]
        out["model"] = {"expected_remaining": round(est["expected"], 1), "range": [round(lo, 1), round(hi, 1)],
                        "estimated_recall": round(found / (found + est["expected"]), 3) if found + est["expected"] > 0 else None}

    # 2) consecutive irrelevant decisions (most recent first, all reviewers)
    votes = db.rows("SELECT v.decision FROM votes v JOIN refs r ON r.id=v.ref_id WHERE r.project_id=? AND v.stage='ta' "
                    "AND r.duplicate_of IS NULL ORDER BY v.created_at DESC, v.id DESC", (pid,))
    run = 0
    for v in votes:
        if v["decision"] != "exclude":
            break
        run += 1
    out["consecutive_excludes"] = run

    # 3) random-sample hypothesis test (Callaghan & Müller-Hansen, Syst Rev 2020)
    sample = json.loads(p.get("stop_sample") or "null")
    if sample:
        ids = sample["ids"]
        N, r_before = sample["N"], sample["r_before"]
        drawn = [state[i] for i in ids if i in state and _seen(state[i])]
        n, k = len(drawn), sum(_relevant(r) for r in drawn)
        k_tar = math.floor((r_before + k) / target - r_before) + 1
        pval = float(stats.hypergeom(N, k_tar, n).cdf(k)) if k_tar <= N and n else (0.0 if n else 1.0)
        more = None
        if pval >= alpha and k_tar <= N:
            for extra in range(n + 1, N + 1):  # smallest sample that would reject if no further relevant records appear
                if stats.hypergeom(N, k_tar, extra).cdf(k) < alpha:
                    more = extra - n
                    break
        out["sample"] = {"started_at": sample["started_at"], "pool": N, "drawn_screened": n, "relevant_in_sample": k,
                         "relevant_before": r_before, "p_value": round(pval, 4), "reject": pval < alpha,
                         "more_needed_if_no_new_relevant": more}

    # recommendation
    if out.get("sample", {}).get("reject"):
        out["advice"] = (f"Safe to stop: the random sample rejects the hypothesis that recall is below {target:.0%} "
                         f"(p = {out['sample']['p_value']}). Report the stopping method and p-value in your methods.")
        out["level"] = "stop"
    elif out.get("sample"):
        s = out["sample"]
        out["advice"] = ("Keep screening the random sample (order: 'Stopping check sample')." +
                         (f" About {s['more_needed_if_no_new_relevant']} more sampled records without a new relevant one would allow stopping." if s["more_needed_if_no_new_relevant"] else ""))
        out["level"] = "continue"
    elif out.get("model") and out["model"]["estimated_recall"] and out["model"]["estimated_recall"] >= target and run >= 50:
        out["advice"] = ("Heuristics suggest few relevant records remain. To stop with a defensible recall estimate, "
                         "start a stopping-check random sample.")
        out["level"] = "consider"
    else:
        out["advice"] = "Keep screening in relevance order. Stopping is not yet supported by the evidence."
        out["level"] = "continue"
    out["systematic_note"] = ("For systematic reviews, screening every record remains the standard; if you stop early, "
                              "report the method, target recall and test result (PRISMA 2020 item 8).")
    return out


@router.post("/api/projects/{pid}/stopping/sample")
def start_sample(pid: int, user=Depends(cu)):
    p = M.membership(pid, user)
    M.require_owner(p)
    state = M.project_state(p)
    pool = [r["id"] for r in state.values() if not _seen(r)]
    if len(pool) < 10:
        raise HTTPException(400, "Fewer than 10 unscreened records — just screen them all")
    random.SystemRandom().shuffle(pool)
    found = sum(_relevant(r) for r in state.values() if _seen(r))
    sample = {"started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ids": pool, "N": len(pool), "r_before": found}
    db.execute("UPDATE projects SET stop_sample=? WHERE id=?", (json.dumps(sample), pid))
    return {"ok": True, "pool": len(pool)}


@router.delete("/api/projects/{pid}/stopping/sample")
def stop_sample(pid: int, user=Depends(cu)):
    M.require_owner(M.membership(pid, user))
    db.execute("UPDATE projects SET stop_sample=NULL WHERE id=?", (pid,))
    return {"ok": True}


# ======================================================================= per-user settings
class MeIn(BaseModel):
    display_name: Optional[str] = None
    contact_email: Optional[str] = None
    password: Optional[str] = None
    openalex_key: Optional[str] = None


@router.get("/api/me/settings")
def my_settings(user=Depends(cu)):
    return {"display_name": user["display_name"], "username": user["username"], "contact_email": _email(user),
            "openalex_key_set": bool(_oa_key(user))}


@router.put("/api/me/settings")
def save_my_settings(body: MeIn, user=Depends(cu)):
    if body.display_name is not None and body.display_name.strip():
        db.execute("UPDATE users SET display_name=? WHERE id=?", (body.display_name.strip(), user["id"]))
    if body.contact_email is not None:
        e = body.contact_email.strip()
        if e and "@" not in e:
            raise HTTPException(400, "That does not look like an email address")
        db.set_setting(f"user:{user['id']}:email", e)
    if body.openalex_key is not None:
        db.set_setting(f"user:{user['id']}:openalex_key", body.openalex_key.strip())
    if body.password:
        if len(body.password) < 6:
            raise HTTPException(400, "Password must be at least 6 characters")
        db.execute("UPDATE users SET pw_hash=? WHERE id=?", (M._hash_pw(body.password), user["id"]))
    return {"ok": True}


# ======================================================================= desktop mode
def _is_desktop():
    return os.environ.get("DQUEST_DESKTOP") == "1"


LOOPBACK = ("127.0.0.1", "::1", "localhost")
# Headers added by reverse proxies and tunnels (Cloudflare, ngrok, Tailscale, nginx, Caddy...).
PROXY_HEADERS = ("x-forwarded-for", "x-forwarded-host", "x-forwarded-proto", "forwarded", "x-real-ip",
                 "cf-connecting-ip", "cf-ray", "true-client-ip", "x-original-forwarded-for",
                 "tailscale-user-login", "ngrok-skip-browser-warning")


def _host_name(host_header: str) -> str:
    h = (host_header or "").strip().lower()
    if h.startswith("["):                      # [::1]:8765
        return h[1:h.find("]")] if "]" in h else h
    return h.rsplit(":", 1)[0] if h.count(":") == 1 else h


def _is_local(request: Request):
    """True only for a browser on this computer talking to it directly.

    A tunnel or reverse proxy also connects from 127.0.0.1, so a loopback peer is not enough:
    the request must carry no proxy headers and must have been addressed to a loopback name.
    """
    if request.client is None or request.client.host not in LOOPBACK:
        return False
    if any(h in request.headers for h in PROXY_HEADERS):
        return False
    return _host_name(request.headers.get("host", "")) in LOOPBACK


def lan_addresses():
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))  # no packets are sent; picks the outward-facing interface
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127."))


@router.post("/api/local-session")
def local_session(request: Request):
    """Desktop app: sign the person at this computer in automatically (never offered to other machines)."""
    if not (_is_desktop() and _is_local(request)):
        raise HTTPException(404, "Not available")
    u = db.row("SELECT * FROM users WHERE username='owner'")
    if not u:
        db.execute("INSERT INTO users(username, display_name, pw_hash) VALUES (?,?,?)",
                   ("owner", "Me (this computer)", M._hash_pw(secrets.token_urlsafe(24))))
        u = db.row("SELECT * FROM users WHERE username='owner'")
    tok = secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions(token, user_id) VALUES (?,?)", (tok, u["id"]))
    return {"token": tok, "user": {"id": u["id"], "username": u["username"], "display_name": u["display_name"]}}


@router.get("/api/desktop")
def desktop_info(request: Request):
    if not _is_desktop():
        return {"desktop": False}
    if not _is_local(request):
        return {"desktop": True, "local": False}
    return {"desktop": True, "local": True, "share": db.get_setting("share_lan", "0") == "1",
            "port": int(os.environ.get("DQUEST_PORT", "8765")), "data_dir": str(db.db_path().parent),
            "addresses": lan_addresses(), "tunnel": tunnel.state()}


class DesktopIn(BaseModel):
    share: bool


@router.put("/api/desktop")
def desktop_save(body: DesktopIn, request: Request):
    if not (_is_desktop() and _is_local(request)):
        raise HTTPException(403, "Only the person at this computer can change sharing")
    db.set_setting("share_lan", "1" if body.share else "0")
    return {"ok": True, "restart_required": True}


def _require_desk_local(request: Request):
    if not (_is_desktop() and _is_local(request)):
        raise HTTPException(403, "Only the person at this computer can change online sharing")


@router.get("/api/desktop/tunnel")
def tunnel_status(request: Request):
    _require_desk_local(request)
    return tunnel.state()


@router.post("/api/desktop/tunnel")
def tunnel_start(request: Request, user=Depends(cu)):
    _require_desk_local(request)
    return tunnel.start(int(os.environ.get("DQUEST_PORT", "8765")), db.db_path().parent / "tools")


@router.delete("/api/desktop/tunnel")
def tunnel_stop(request: Request, user=Depends(cu)):
    _require_desk_local(request)
    return tunnel.stop()


# ======================================================================= complete truncated abstracts / metadata
class CompleteIn(BaseModel):
    ref_ids: Optional[list] = None      # default: every record with a missing or snippet abstract
    title_lookups: int = 300            # cap on records without DOI/PMID (matched by title, one request each)


def _needs_completion(r):
    return (sources.is_incomplete(r["abstract"]) or bool((r["journal"] or "").strip() and sources.is_incomplete(r["journal"]))
            or "…" in (r["authors"] or "") or (r["authors"] or "").rstrip().endswith("..."))


@router.get("/api/projects/{pid}/abstracts/status")
def abstracts_status(pid: int, user=Depends(cu)):
    M.membership(pid, user)
    refs = db.rows("SELECT abstract, journal, authors FROM refs WHERE project_id=? AND duplicate_of IS NULL", (pid,))
    return {"total": len(refs), "missing": sum(1 for r in refs if not (r["abstract"] or "").strip()),
            "snippet": sum(1 for r in refs if (r["abstract"] or "").strip() and sources.is_incomplete(r["abstract"])),
            "incomplete": sum(1 for r in refs if _needs_completion(r))}


@router.post("/api/projects/{pid}/abstracts/complete")
def complete_abstracts(pid: int, body: CompleteIn, user=Depends(cu)):
    """Replace missing/truncated abstracts (and truncated journal or author fields) with the full record from
    PubMed (by PMID) or OpenAlex (by DOI, otherwise by a close title match)."""
    M.membership(pid, user)
    email, key = _email(user), _oa_key(user)
    refs = db.rows("SELECT id, title, abstract, authors, journal, year, doi, pmid FROM refs WHERE project_id=? AND duplicate_of IS NULL", (pid,))
    if body.ref_ids:
        want = {int(i) for i in body.ref_ids}
        refs = [r for r in refs if r["id"] in want]
    else:
        refs = [r for r in refs if _needs_completion(r)]
    found = {}
    try:
        pm = sources.pubmed_by_pmids([r["pmid"] for r in refs if r["pmid"]], email)
        for r in refs:
            if r["pmid"] in pm and pm[r["pmid"]].get("abstract"):
                found[r["id"]] = pm[r["pmid"]]
        oa = sources.openalex_by_dois([r["doi"] for r in refs if r["doi"] and r["id"] not in found], email, key)
        for r in refs:
            if r["id"] not in found and r["doi"] and r["doi"].lower() in oa:
                found[r["id"]] = oa[r["doi"].lower()]
    except sources.SourceError as e:
        raise HTTPException(502, str(e))
    by_title = [r for r in refs if r["id"] not in found and not r["doi"] and not r["pmid"] and len(r["title"] or "") > 15]
    by_title = by_title[:max(0, body.title_lookups)]

    def lookup(r):
        try:
            return r["id"], sources.openalex_by_title(r["title"], r["year"], email, key)
        except sources.SourceError:
            return r["id"], None
    with ThreadPoolExecutor(max_workers=4) as ex:
        for rid, rec in ex.map(lookup, by_title):
            if rec:
                found[rid] = rec

    updated = 0
    conn = db.get_conn()
    for r in refs:
        new = found.get(r["id"])
        if not new:
            continue
        ch = {}
        na = (new.get("abstract") or "").strip()
        if na and not sources.is_incomplete(na) and (sources.is_incomplete(r["abstract"]) or len(na) > len(r["abstract"] or "")):
            ch["abstract"] = na
        if new.get("journal") and sources.is_incomplete(r["journal"]):
            ch["journal"] = new["journal"]
        if new.get("authors") and ("…" in (r["authors"] or "") or (r["authors"] or "").rstrip().endswith("...") or not r["authors"]):
            ch["authors"] = new["authors"]
        for f in ("doi", "pmid", "year"):
            if new.get(f) and not r[f]:
                ch[f] = new[f]
        if ch:
            conn.execute(f"UPDATE refs SET {', '.join(k + '=?' for k in ch)} WHERE id=?", (*ch.values(), r["id"]))
            updated += 1
    conn.commit()
    if updated:
        ai._tfidf_cache.pop((str(db.db_path()), pid), None)  # text changed: rebuild the relevance features
        try:
            M.rank_ml(pid, user)
        except Exception:
            pass
    return {"checked": len(refs), "updated": updated, "not_found": len(refs) - len(found),
            "title_lookups_skipped": max(0, len([r for r in refs if r["id"] not in found and not r["doi"] and not r["pmid"]]) - len(by_title))}


# ======================================================================= AI data extraction / charting
_ai_jobs = {}   # (db path, pid) -> job dict; one bulk run per project at a time


def _review_context(p):
    rt = methods.review_type(p.get("review_type"))
    q = M.project_question_text(p) if hasattr(M, "project_question_text") else (p.get("question") or "")
    return f"Review type: {rt['name']}.\n{q}".strip()


def ai_extract_one(p, rid):
    fields = db.rows("SELECT * FROM extraction_fields WHERE project_id=? ORDER BY position, id", (p["id"],))
    if not fields:
        raise ValueError("Set up the charting/extraction form first")
    r = db.row("SELECT * FROM refs WHERE id=? AND project_id=?", (rid, p["id"]))
    if not r:
        raise ValueError("Record not found")
    pdf = None
    path = M.pdf_dir() / f"{p['id']}_{rid}.pdf"
    if r["pdf_name"] and path.exists():
        pdf = path.read_bytes()
    out = ai.llm_extract(fields, r, pdf, _review_context(p))
    db.execute("INSERT INTO ai_extractions(ref_id, project_id, data, source, model) VALUES (?,?,?,?,?) "
               "ON CONFLICT(ref_id) DO UPDATE SET data=excluded.data, source=excluded.source, model=excluded.model, "
               "created_at=CURRENT_TIMESTAMP", (rid, p["id"], json.dumps(out["data"]), out["source"], ai.MODEL))
    return out


class AIRunIn(BaseModel):
    redo: bool = False          # re-extract studies that already have AI values (e.g. after changing the form)
    ref_ids: Optional[list] = None


@router.get("/api/projects/{pid}/extraction/ai")
def ai_extraction_list(pid: int, user=Depends(cu)):
    p = M.membership(pid, user)
    inc = {r["id"] for r in M._included(p)}
    rows = [dict(r, data=json.loads(r["data"])) for r in
            db.rows("SELECT ref_id, data, source, model, created_at FROM ai_extractions WHERE project_id=?", (pid,))
            if r["ref_id"] in inc]
    job = _ai_jobs.get((str(db.db_path()), pid))
    with_pdf = sum(1 for r in M._included(p) if r["pdf_name"])
    return {"available": ai.llm_available(), "model": ai.MODEL, "included": len(inc), "with_pdf": with_pdf,
            "done": len(rows), "items": rows,
            "job": {k: v for k, v in job.items() if k != "thread"} if job else None}


@router.post("/api/projects/{pid}/extraction/ai/run")
def ai_extraction_run(pid: int, body: AIRunIn, user=Depends(cu)):
    import threading
    p = M.membership(pid, user)
    if not ai.llm_available():
        raise HTTPException(400, "Claude is not set up: add an Anthropic API key in Settings")
    if not db.rows("SELECT id FROM extraction_fields WHERE project_id=? LIMIT 1", (pid,)):
        raise HTTPException(400, "Set up the charting/extraction form first")
    key = (str(db.db_path()), pid)
    if _ai_jobs.get(key, {}).get("running"):
        raise HTTPException(409, "A Claude extraction run is already in progress for this review")
    done = {r["ref_id"] for r in db.rows("SELECT ref_id FROM ai_extractions WHERE project_id=?", (pid,))}
    todo = [r["id"] for r in M._included(p) if body.redo or r["id"] not in done]
    if body.ref_ids:
        want = {int(i) for i in body.ref_ids}
        todo = [i for i in todo if i in want]
    job = {"running": True, "total": len(todo), "done": 0, "failed": [], "started": datetime.now(timezone.utc).isoformat(),
           "cancel": False}
    _ai_jobs[key] = job
    def run():
        def one(rid):
            if job["cancel"]:
                return
            try:
                ai_extract_one(p, rid)
            except Exception as e:  # keep going; report per study
                title = (db.row("SELECT title FROM refs WHERE id=?", (rid,)) or {}).get("title", "")
                job["failed"].append({"ref_id": rid, "title": title, "error": f"{type(e).__name__}: {e}"[:300]})
                if type(e).__name__ in ("AuthenticationError", "PermissionDeniedError", "NotFoundError"):
                    job["cancel"] = True  # the key or model is wrong: every other study would fail the same way
                    job["stopped_reason"] = "The API key was rejected or cannot use this model. Check it in Settings."
            finally:
                job["done"] += 1
        try:
            with ThreadPoolExecutor(max_workers=4) as ex:
                list(ex.map(one, todo))
        finally:
            job["running"] = False
            job["finished"] = datetime.now(timezone.utc).isoformat()

    threading.Thread(target=run, daemon=True).start()
    return {k: v for k, v in job.items()}


@router.post("/api/projects/{pid}/extraction/ai/cancel")
def ai_extraction_cancel(pid: int, user=Depends(cu)):
    M.membership(pid, user)
    job = _ai_jobs.get((str(db.db_path()), pid))
    if job:
        job["cancel"] = True
    return {"ok": True}


# ---------------------------------------------------------------- Anthropic API key (desktop app)
class KeyIn(BaseModel):
    key: str = ""


def _key_ui_allowed(request: Request) -> bool:
    return (_is_desktop() and _is_local(request)) or os.environ.get("DQUEST_ALLOW_KEY_UI") == "1"


@router.get("/api/ai/key")
def ai_key_status(request: Request, user=Depends(cu)):
    k = ai.saved_api_key()
    return {"source": ai.key_source(), "saved_hint": (k[:10] + "…" + k[-4:]) if k else "",
            "can_edit": _key_ui_allowed(request), "model": ai.MODEL}


@router.put("/api/ai/key")
def ai_key_save(body: KeyIn, request: Request, user=Depends(cu)):
    if not _key_ui_allowed(request):
        raise HTTPException(403, "On a shared server the API key is set by the administrator (ANTHROPIC_API_KEY)")
    key = body.key.strip()
    if key:
        try:
            ai.check_key(key)
        except Exception as e:
            raise HTTPException(400, f"That key did not work: {type(e).__name__}: {str(e)[:200]}")
    db.set_setting("anthropic_api_key", key)
    return ai_key_status(request, user)


# ======================================================================= labels and bulk actions
LABEL_COLORS = ["#2f5fd0", "#1f8a5b", "#b7791f", "#c53030", "#6b46c1", "#0f7d8c", "#b83280", "#4a5568"]


class LabelIn(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None


@router.get("/api/projects/{pid}/labels")
def labels_list(pid: int, user=Depends(cu)):
    M.membership(pid, user)
    return db.rows("SELECT l.id, l.name, l.color, (SELECT COUNT(*) FROM ref_labels rl JOIN refs r ON r.id=rl.ref_id "
                   "WHERE rl.label_id=l.id AND r.duplicate_of IS NULL) AS n FROM labels l WHERE project_id=? ORDER BY name", (pid,))


@router.post("/api/projects/{pid}/labels")
def labels_create(pid: int, body: LabelIn, user=Depends(cu)):
    M.membership(pid, user)  # any team member can create labels (they organise work, they are not decisions)
    name = (body.name or "").strip()[:60]
    if not name:
        raise HTTPException(400, "Label name required")
    if db.row("SELECT id FROM labels WHERE project_id=? AND lower(name)=lower(?)", (pid, name)):
        raise HTTPException(409, "A label with that name already exists")
    n = db.row("SELECT COUNT(*) AS n FROM labels WHERE project_id=?", (pid,))["n"]
    color = body.color if body.color and re.fullmatch(r"#[0-9a-fA-F]{6}", body.color) else LABEL_COLORS[n % len(LABEL_COLORS)]
    cur = db.execute("INSERT INTO labels(project_id, name, color) VALUES (?,?,?)", (pid, name, color))
    return {"id": cur.lastrowid, "name": name, "color": color}


@router.patch("/api/projects/{pid}/labels/{lid}")
def labels_update(pid: int, lid: int, body: LabelIn, user=Depends(cu)):
    M.require_owner(M.membership(pid, user))
    if body.name and body.name.strip():
        db.execute("UPDATE labels SET name=? WHERE id=? AND project_id=?", (body.name.strip()[:60], lid, pid))
    if body.color and re.fullmatch(r"#[0-9a-fA-F]{6}", body.color):
        db.execute("UPDATE labels SET color=? WHERE id=? AND project_id=?", (body.color, lid, pid))
    return {"ok": True}


@router.delete("/api/projects/{pid}/labels/{lid}")
def labels_delete(pid: int, lid: int, user=Depends(cu)):
    M.require_owner(M.membership(pid, user))
    db.execute("DELETE FROM ref_labels WHERE label_id IN (SELECT id FROM labels WHERE id=? AND project_id=?)", (lid, pid))
    db.execute("DELETE FROM labels WHERE id=? AND project_id=?", (lid, pid))
    return {"ok": True}


class RefLabelsIn(BaseModel):
    add: list = []
    remove: list = []


def _check_label_ids(pid, ids):
    ok = {r["id"] for r in db.rows("SELECT id FROM labels WHERE project_id=?", (pid,))}
    ids = [int(i) for i in ids]
    if not set(ids) <= ok:
        raise HTTPException(400, "Unknown label")
    return ids


@router.put("/api/projects/{pid}/refs/{rid}/labels")
def ref_labels_set(pid: int, rid: int, body: RefLabelsIn, user=Depends(cu)):
    M.membership(pid, user)
    if not db.row("SELECT id FROM refs WHERE id=? AND project_id=?", (rid, pid)):
        raise HTTPException(404, "Record not found")
    for lid in _check_label_ids(pid, body.add):
        db.execute("INSERT OR IGNORE INTO ref_labels(ref_id, label_id, user_id) VALUES (?,?,?)", (rid, lid, user["id"]))
    for lid in _check_label_ids(pid, body.remove):
        db.execute("DELETE FROM ref_labels WHERE ref_id=? AND label_id=?", (rid, lid))
    return {"labels": [r["label_id"] for r in db.rows("SELECT label_id FROM ref_labels WHERE ref_id=?", (rid,))]}


class BulkIn(BaseModel):
    ref_ids: list
    action: str                 # label_add | label_remove | vote
    label_id: Optional[int] = None
    decision: Optional[str] = None
    reason: str = ""
    stage: str = "ta"


@router.post("/api/projects/{pid}/refs/bulk")
def refs_bulk(pid: int, body: BulkIn, user=Depends(cu)):
    """Apply a label, or the current reviewer's own decision, to many records at once. Bulk decisions are
    ordinary votes by this reviewer: other reviewers still screen the records independently."""
    p = M.membership(pid, user)
    valid = {r["id"] for r in db.rows("SELECT id FROM refs WHERE project_id=? AND duplicate_of IS NULL", (pid,))}
    ids = [int(i) for i in body.ref_ids if int(i) in valid]
    if len(ids) > 5000:
        raise HTTPException(400, "At most 5,000 records at a time")
    conn = db.get_conn()
    if body.action in ("label_add", "label_remove"):
        (lid,) = _check_label_ids(pid, [body.label_id])
        if body.action == "label_add":
            conn.executemany("INSERT OR IGNORE INTO ref_labels(ref_id, label_id, user_id) VALUES (?,?,?)", [(i, lid, user["id"]) for i in ids])
        else:
            conn.executemany("DELETE FROM ref_labels WHERE ref_id=? AND label_id=?", [(i, lid) for i in ids])
    elif body.action == "vote":
        if body.stage not in ("ta", "ft") or body.decision not in ("include", "exclude", "maybe"):
            raise HTTPException(400, "Invalid stage or decision")
        if body.stage == "ft":
            state = M.project_state(p)
            if any(state.get(i, {}).get("ta_status") != "include" for i in ids):
                raise HTTPException(400, "Some records have not passed title/abstract screening")
            if body.decision == "exclude" and not body.reason.strip():
                raise HTTPException(400, "Full-text exclusions need a reason (used in the flow diagram)")
        conn.executemany("INSERT INTO votes(ref_id, user_id, stage, decision, reason, note) VALUES (?,?,?,?,?,'') "
                         "ON CONFLICT(ref_id, user_id, stage) DO UPDATE SET decision=excluded.decision, reason=excluded.reason, "
                         "created_at=CURRENT_TIMESTAMP",
                         [(i, user["id"], body.stage, body.decision, body.reason.strip()) for i in ids])
    else:
        raise HTTPException(400, "Unknown action")
    conn.commit()
    return {"updated": len(ids)}


class TermIn(BaseModel):
    term: str
    kind: str = "include"   # include | exclude
    remove: bool = False


@router.post("/api/projects/{pid}/highlight")
def add_highlight_term(pid: int, body: TermIn, user=Depends(cu)):
    """Add a word or phrase selected while screening to the project's highlight terms."""
    p = M.membership(pid, user)
    M.require_owner(p)
    term = re.sub(r"\s+", " ", body.term).strip().strip(",;")[:80]
    if not term or body.kind not in ("include", "exclude"):
        raise HTTPException(400, "Select a word or phrase")
    col = "highlight_include" if body.kind == "include" else "highlight_exclude"
    cur = M.split_terms(p[col])
    if body.remove:
        cur = [t for t in cur if t.lower() != term.lower()]
    elif term.lower() not in [t.lower() for t in cur]:
        cur.append(term)
    db.execute(f"UPDATE projects SET {col}=? WHERE id=?", (", ".join(cur), pid))
    return {col: ", ".join(cur)}


@router.get("/api/projects/{pid}/terms/suggest")
def suggest_terms(pid: int, n: int = 12, user=Depends(cu)):
    """Words and two-word phrases that separate records voted include from records voted exclude
    (smoothed log-odds ratio, at least 3 records). Before enough votes exist, returns frequent phrases."""
    import numpy as np
    from sklearn.feature_extraction.text import CountVectorizer
    p = M.membership(pid, user)
    state = M.project_state(p)
    docs, cls = [], []
    for r in state.values():
        votes = [v["decision"] for v in r["_votes"]["ta"]]
        if r["ta_status"] in ("include", "exclude"):
            c = r["ta_status"]
        elif votes and all(v == "exclude" for v in votes):
            c = "exclude"
        elif "include" in votes:
            c = "include"
        else:
            c = None
        docs.append(f"{r['title']}. {r['abstract'] or ''}")
        cls.append(c)
    if len(docs) < 3:
        return {"mode": "none", "include": [], "exclude": []}
    have = {"include": [i for i, c in enumerate(cls) if c == "include"], "exclude": [i for i, c in enumerate(cls) if c == "exclude"]}
    existing = {t.lower() for t in M.split_terms(p["highlight_include"]) + M.split_terms(p["highlight_exclude"])}
    vec = CountVectorizer(ngram_range=(1, 2), stop_words="english", min_df=3, binary=True,
                          token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z-]{2,}\b")
    try:
        X = vec.fit_transform(docs).tocsc()
    except ValueError:
        return {"mode": "none", "include": [], "exclude": []}
    vocab = vec.get_feature_names_out()
    df = np.asarray(X.sum(axis=0)).ravel()
    if len(have["include"]) < 3 or len(have["exclude"]) < 3:
        order = np.argsort(-df)
        common = [(vocab[j], int(df[j])) for j in order if vocab[j] not in existing and df[j] <= 0.6 * len(docs)][:n * 2]
        return {"mode": "frequent", "include": common, "exclude": [],
                "note": "Vote on at least 3 includes and 3 excludes to get terms that separate them."}
    a = np.asarray(X[have["include"]].sum(axis=0)).ravel()
    b = np.asarray(X[have["exclude"]].sum(axis=0)).ravel()
    A, B = len(have["include"]), len(have["exclude"])
    lo = np.log((a + 0.5) / (A - a + 0.5)) - np.log((b + 0.5) / (B - b + 0.5))
    se = np.sqrt(1 / (a + 0.5) + 1 / (A - a + 0.5) + 1 / (b + 0.5) + 1 / (B - b + 0.5))
    z = lo / se
    def pick(sign):
        order = np.argsort(-sign * z)
        out = []
        for j in order:
            if sign * z[j] < 1.5 or len(out) >= n:
                break
            if vocab[j] in existing:
                continue
            out.append((vocab[j], int(a[j]), int(b[j])))
        return out
    return {"mode": "votes", "include": pick(1), "exclude": pick(-1), "n_include": A, "n_exclude": B}


# ======================================================================= charting pack (Claude subscription workflow)
PACK_META = ["study_id", "study", "title", "year", "doi", "file", "source"]
EVID = " | evidence"


def _pack_columns(fields):
    """Field id -> CSV header, using the exact field names (made unique if two fields share a name)."""
    seen, cols = Counter(), {}
    for f in fields:
        name = re.sub(r"\s+", " ", f["name"]).strip()
        seen[name.lower()] += 1
        cols[f["id"]] = name if seen[name.lower()] == 1 else f"{name} ({seen[name.lower()]})"
    return cols


def _safe(s, n=40):
    return re.sub(r"[^A-Za-z0-9]+", "-", s or "").strip("-")[:n] or "study"


def _field_spec(f):
    opts = json.loads(f.get("options") or "[]") if isinstance(f.get("options"), str) else (f.get("options") or [])
    kind = {"number": "number as reported", "boolean": "Yes, No or NR", "longtext": "text (may be a few sentences)",
            "select": "one of: " + "; ".join(opts) + " (or Other: <value>, or NR)" if opts else "text"}.get(f["ftype"], "short text")
    return kind, (f.get("hint") or "").strip()


def _pack_prompt(p, fields, cols, n_studies, n_pdf, charting):
    task = "data charting" if charting else "data extraction"
    lines = []
    for f in fields:
        kind, hint = _field_spec(f)
        lines.append(f"- **{cols[f['id']]}** ({kind}){': ' + hint if hint else ''}")
    return f"""# Prompt: {task} for DQuestReview

You are helping with {task} for an evidence synthesis. A human reviewer will check every value you give
against your quote before it is used, so accuracy and honest "NR" answers matter more than completeness.

{_review_context(p)}

## Files
- `charting_template.csv`: one row per included study ({n_studies} studies).
- `pdfs/`: full texts ({n_pdf} studies). The `file` column names the file for each row.
- `abstracts/`: title and abstract for studies without a PDF (their `source` is `abstract`).

## Fields to fill
For every row, fill each field column below **and** the matching `<field>{EVID}` column.

{chr(10).join(lines)}

## Rules
1. Report values as the study states them, concisely. Read tables and figure captions as well as the text.
2. Do not infer, calculate or convert values the study does not report. If a value is not reported, write `NR` and leave its evidence empty.
3. Evidence: a short verbatim quote from the study (under 40 words), starting with the page number when you can tell it, e.g. `p.4: "..."`.
4. Choice fields: use one of the listed options exactly, or `Other: <value>`. Yes/No fields: `Yes`, `No` or `NR`.
5. Do not change the `study_id`, `study`, `title`, `year`, `doi`, `file` or `source` columns, the headers, or the row order. Do not add columns.
6. Work through the studies one at a time and save after each one, so no work is lost if you stop.
7. Save the result as `charting_results.csv` (UTF-8, comma-separated, standard CSV quoting).
8. When you finish, list any studies you could not read or were unsure about.
"""


def _pack_readme(p, n_studies, n_pdf, charting):
    task = "charting" if charting else "extraction"
    missing = n_studies - n_pdf
    return f"""# DQuestReview {task} pack: {p['name']}

This pack lets Claude fill in your {task} form using your Claude subscription (Claude Code or claude.ai)
instead of an API key. Claude's values come back into DQuestReview as **✦ to verify** suggestions with quotes;
nothing counts until a reviewer checks and saves each study.

Contents: `charting_template.csv`, `PROMPT.md`, `pdfs/` ({n_pdf} PDFs){f", `abstracts/` ({missing} studies without a PDF)" if missing else ""}.

## Option A: Claude Code (best for many studies)
1. Unzip this pack into a folder.
2. Open a terminal in that folder and run `claude`.
3. Type: `Follow the instructions in PROMPT.md for every study.`
4. When it finishes, check that `charting_results.csv` exists.

## Option B: claude.ai
1. Start a new chat and upload `charting_template.csv`, `PROMPT.md` and the PDFs for about 5 to 10 studies.
2. Type: `Follow PROMPT.md for the studies whose PDFs I uploaded. Return only those rows as a CSV file.`
3. Download the CSV and import it. Repeat for the next batch; each import adds to the earlier ones.

## Import the results
In DQuestReview open **{"Data charting" if charting else "Data extraction"} → Import Claude's results** and upload the CSV.
Rows you leave empty are ignored, so partial files are fine.

## Notes
- Subscription plans have usage limits; long PDFs use more. Claude Code can pick up where it stopped.
- Do not rename the column headers or the `study_id` values: they link the results to your studies.
- If you change the form in DQuestReview, download a new pack.
- Report AI-assisted {task} with human verification in your methods.
"""


@router.get("/api/projects/{pid}/extraction/pack")
def charting_pack(pid: int, user=Depends(cu)):
    import csv
    import tempfile
    import zipfile
    from fastapi.responses import FileResponse
    from starlette.background import BackgroundTask
    p = M.membership(pid, user)
    fields = db.rows("SELECT * FROM extraction_fields WHERE project_id=? ORDER BY position, id", (pid,))
    if not fields:
        raise HTTPException(400, "Set up the form first")
    inc = M._included(p)
    if not inc:
        raise HTTPException(400, "No included studies yet")
    charting = p.get("review_type") == "scoping_review"
    cols = _pack_columns(fields)
    tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    tmp.close()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(PACK_META + [h for f in fields for h in (cols[f["id"]], cols[f["id"]] + EVID)])
    n_pdf = 0
    with zipfile.ZipFile(tmp.name, "w", zipfile.ZIP_DEFLATED) as z:
        for r in inc:
            sid = f"DQ{r['id']}"
            path = M.pdf_dir() / f"{pid}_{r['id']}.pdf"
            if r["pdf_name"] and path.exists():
                fname = f"pdfs/{sid}_{_safe(M.study_label(r))}.pdf"
                z.write(path, fname, compress_type=zipfile.ZIP_STORED)
                src, n_pdf = "PDF", n_pdf + 1
            else:
                fname = f"abstracts/{sid}_{_safe(M.study_label(r))}.txt"
                z.writestr(fname, f"Title: {r['title']}\nAuthors: {r['authors']}\nYear: {r['year']}\nJournal: {r['journal']}\n"
                                  f"DOI: {r['doi']}\n\nAbstract:\n{r['abstract'] or '(no abstract available)'}\n")
                src = "abstract"
            w.writerow([sid, M.study_label(r), r["title"], r["year"], r["doi"], fname, src] + [""] * (2 * len(fields)))
        z.writestr("charting_template.csv", "﻿" + buf.getvalue())
        z.writestr("PROMPT.md", _pack_prompt(p, fields, cols, len(inc), n_pdf, charting))
        z.writestr("README.md", _pack_readme(p, len(inc), n_pdf, charting))
    name = f"{_safe(p['name'], 30)}_{'charting' if charting else 'extraction'}_pack_{date.today().isoformat()}.zip"
    return FileResponse(tmp.name, media_type="application/zip", filename=name, background=BackgroundTask(os.unlink, tmp.name))


@router.post("/api/projects/{pid}/extraction/pack/import")
async def charting_pack_import(pid: int, file: UploadFile = File(...), user=Depends(cu)):
    """Load a filled charting CSV as Claude suggestions (✦ to verify); never as saved extractions."""
    import csv
    p = M.membership(pid, user)
    raw = await file.read()
    if len(raw) > 20 * 1024 * 1024:
        raise HTTPException(400, "File too large")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    text = "\n".join(l for l in text.splitlines() if not l.strip().startswith("```"))
    first = text.split("\n", 1)[0]
    delim = max(",;\t", key=first.count)  # Excel saves with ";" in some locales; quoting stays standard
    rows = list(csv.reader(io.StringIO(text), delimiter=delim))
    if not rows:
        raise HTTPException(400, "The file is empty")
    head = [h.strip() for h in rows[0]]
    norm = lambda s: re.sub(r"\s+", " ", s or "").strip().lower()
    fields = db.rows("SELECT * FROM extraction_fields WHERE project_id=? ORDER BY position, id", (pid,))
    cols = _pack_columns(fields)
    hidx = {norm(h): i for i, h in enumerate(head)}
    if "study_id" not in hidx and "study" not in hidx:
        raise HTTPException(400, "No study_id column found. Upload the CSV made from the charting pack template.")
    vcol = {fid: hidx.get(norm(name)) for fid, name in cols.items()}
    ecol = {fid: hidx.get(norm(name + EVID)) for fid, name in cols.items()}
    known = set(PACK_META) | {norm(c) for c in cols.values()} | {norm(c + EVID) for c in cols.values()}
    unknown = [h for h in head if h and norm(h) not in known]
    missing = [cols[f] for f, i in vcol.items() if i is None]
    if all(i is None for i in vcol.values()):
        raise HTTPException(400, "None of the columns match your form's field names. Download a new pack if you changed the form.")
    inc = {r["id"]: r for r in M._included(p)}
    by_label = {norm(M.study_label(r)): rid for rid, r in inc.items()}
    imported, skipped = 0, []
    cell = lambda row, i: row[i].strip() if i is not None and i < len(row) else ""
    for n, row in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in row):
            continue
        sid = cell(row, hidx.get("study_id"))
        m = re.fullmatch(r"(?i)dq\s*(\d+)", sid)
        rid = int(m.group(1)) if m else by_label.get(norm(cell(row, hidx.get("study"))))
        label = sid or cell(row, hidx.get("study")) or f"row {n}"
        if rid not in inc:
            skipped.append({"row": n, "study": label, "reason": "not an included study in this review"})
            continue
        data = {str(fid): {"value": cell(row, vcol[fid]), "evidence": cell(row, ecol[fid])} for fid in cols if vcol[fid] is not None}
        if not any(d["value"] for d in data.values()):
            skipped.append({"row": n, "study": label, "reason": "no values filled in"})
            continue
        src = cell(row, hidx.get("source")).lower()
        source = "imported CSV · " + ("PDF" if src == "pdf" else "abstract" if src == "abstract" else "file")
        db.execute("INSERT INTO ai_extractions(ref_id, project_id, data, source, model) VALUES (?,?,?,?,?) "
                   "ON CONFLICT(ref_id) DO UPDATE SET data=excluded.data, source=excluded.source, model=excluded.model, "
                   "created_at=CURRENT_TIMESTAMP", (rid, pid, json.dumps(data), source, "Claude (subscription, imported)"))
        imported += 1
    return {"imported": imported, "skipped": skipped, "unknown_columns": unknown, "missing_fields": missing}
