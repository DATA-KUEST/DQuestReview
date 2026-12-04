import io
import math
import os

import pytest

from dquest import meta
from tests.test_app import RIS, auth, client, upload  # noqa: F401  (fixture re-export)

BCG = [(4, 119, 11, 128), (6, 300, 29, 274), (3, 228, 11, 209), (62, 13536, 248, 12619), (33, 5036, 47, 5761),
       (180, 1361, 372, 1079), (8, 2537, 10, 619), (505, 87886, 499, 87892), (29, 7470, 45, 7232), (17, 1699, 65, 1600),
       (186, 50448, 141, 27197), (5, 2493, 3, 2338), (27, 16886, 29, 17825)]
BCG_ROWS = [{"label": f"S{i}", "data": {"e1": a, "n1": a + b, "e2": c, "n2": c + d}} for i, (a, b, c, d) in enumerate(BCG, 1)]


def test_meta_matches_metafor_bcg():
    """Reference values: metafor rma() on dat.bcg (measure = 'RR')."""
    r = meta.run("binary", "RR", BCG_ROWS, "REML")["overall"]
    assert round(r["random"]["est"], 4) == -0.7145 and round(r["random"]["se"], 4) == 0.1798
    assert round(r["tau2"], 4) == 0.3132 and round(r["I2"], 2) == 92.22 and round(r["Q"], 4) == 152.2330
    d = meta.run("binary", "RR", BCG_ROWS, "DL")["overall"]
    assert round(d["random"]["est"], 4) == -0.7141 and round(d["tau2"], 4) == 0.3088
    assert round(r["fixed"]["est"], 4) == -0.4303 and round(r["fixed"]["se"], 4) == 0.0405


def test_effect_sizes():
    e = meta.effect("binary", "OR", {"e1": 0, "n1": 10, "e2": 3, "n2": 10})  # zero cell -> +0.5
    assert math.isclose(e["yi"], math.log((0.5 * 7.5) / (10.5 * 3.5)))
    g = meta.effect("continuous", "SMD", {"m1": 10, "sd1": 2, "n1": 20, "m2": 9, "sd2": 2, "n2": 20})
    assert 0.48 < g["yi"] < 0.5  # d = 0.5, Hedges' correction ~0.98
    # Freeman-Tukey back-transform recovers the proportion
    ft = meta.effect("proportion", "PFT", {"x": 30, "n": 100})
    assert abs(meta.back("PFT", ft["yi"], 100) - 0.30) < 0.005
    lo = meta.effect("proportion", "PLO", {"x": 0, "n": 50})
    assert lo["yi"] < -4
    gen = meta.effect("generic", "GENLOG", {"est": 2, "lower": 1, "upper": 4})
    assert math.isclose(gen["yi"], math.log(2)) and math.isclose(math.sqrt(gen["vi"]), math.log(4) / (2 * 1.959964), rel_tol=1e-4)
    with pytest.raises(meta.RowError):
        meta.effect("binary", "RR", {"e1": 0, "n1": 10, "e2": 0, "n2": 12})


def test_pooled_prevalence_and_subgroups():
    rows = [{"label": f"S{i}", "subgroup": "A" if i < 4 else "B", "data": {"x": x, "n": n}}
            for i, (x, n) in enumerate([(12, 100), (20, 150), (8, 90), (40, 120), (35, 100), (50, 160)])]
    for m in ("PLO", "PFT"):
        r = meta.run("proportion", m, rows, "REML")
        assert 0.1 < r["overall"]["random"]["est_bt"] < 0.35
        assert r["subgroups"]["p"] < 0.05 and len(r["leave_one_out"]) == 6
    assert "metaprop" in meta.r_script("Prev", "proportion", "PLO", rows) and "meta set yi sei" in meta.stata_script("Prev", "proportion", "PLO", rows)
    assert "metabin" in meta.r_script("x", "binary", "RR", BCG_ROWS, hksj=True) and 'method.random.ci = "HK"' in meta.r_script("x", "binary", "RR", BCG_ROWS, hksj=True)
    assert "esize(lnrratio) random(reml) se(khartung)" in meta.stata_script("x", "binary", "RR", BCG_ROWS, hksj=True)


def test_review_types_grade_reporting_ma(client):
    h = auth(client, "dana")
    m = client.get("/api/methods").json()
    assert m["review_types"]["scoping_review"]["reporting"] == "PRISMA-ScR"
    sc = client.post("/api/projects", headers=h, json={"name": "Scope", "review_type": "scoping_review"}).json()
    assert sc["method"]["framework"] == "PCC" and sc["method"]["modules"]["meta"] == "off"
    rep = client.get(f"/api/projects/{sc['id']}/reporting", headers=h).json()
    assert rep["checklist"] == "PRISMA-ScR" and len(rep["items"]) == 22
    client.post(f"/api/projects/{sc['id']}/fields/template", headers=h)
    names = [f["name"] for f in client.get(f"/api/projects/{sc['id']}/fields", headers=h).json()]
    assert "Concept" in names and "WHO region" in names

    pid = client.post("/api/projects", headers=h, json={"name": "MA", "review_type": "meta_analysis",
                                                      "framework": {"P": "adults", "I": "BCG vaccine", "O": "tuberculosis"}}).json()["id"]
    r = client.get(f"/api/projects/{pid}/reporting", headers=h).json()
    assert r["checklist"] == "PRISMA 2020" and len(r["items"]) == 42
    assert client.put(f"/api/projects/{pid}/reporting/13d", headers=h, json={"status": "done", "location": "Methods p.6"}).status_code == 200

    g = client.post(f"/api/projects/{pid}/grade", headers=h, json={"data": {"outcome": "TB incidence", "design": "rct",
        "domains": {"inconsistency": {"level": 2, "reason": "I² = 92%"}, "risk_of_bias": {"level": 1}}}}).json()
    lst = client.get(f"/api/projects/{pid}/grade", headers=h).json()
    assert lst[0]["certainty"] == "Very low" and lst[0]["symbols"] == "⊕◯◯◯"
    obs = {"outcome": "x", "design": "obs", "upgrades": {"large_effect": 2}}
    client.put(f"/api/projects/{pid}/grade/{g['id']}", headers=h, json={"data": obs})
    assert client.get(f"/api/projects/{pid}/grade", headers=h).json()[0]["certainty"] == "High"

    a = client.post(f"/api/projects/{pid}/ma", headers=h, json={"name": "BCG", "data_type": "binary", "measure": "RR"}).json()
    res = client.put(f"/api/projects/{pid}/ma/{a['id']}/rows", headers=h, json={"rows": BCG_ROWS + [{"label": "bad", "data": {"e1": 5}}]}).json()
    assert round(res["result"]["overall"]["random"]["est_bt"], 4) == 0.4894 and res["result"]["errors"][0]["label"] == "bad"
    client.patch(f"/api/projects/{pid}/ma/{a['id']}", headers=h, json={"settings": {"method": "DL", "hksj": True}})
    assert client.get(f"/api/projects/{pid}/ma/{a['id']}", headers=h).json()["result"]["overall"]["hksj"] is True
    assert "metafor" in client.get(f"/api/projects/{pid}/ma/{a['id']}/script?lang=r", headers=h).text
    assert "meta esize" in client.get(f"/api/projects/{pid}/ma/{a['id']}/script?lang=stata", headers=h).text
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(client.get(f"/api/projects/{pid}/export/workbook", headers=h).content))
    assert "GRADE SoF" in wb.sheetnames and "Meta-analysis" in wb.sheetnames
    assert any("POOLED" in str(c.value) for c in wb["Meta-analysis"]["D"])


def test_stopping_rules(client):
    h = auth(client, "eve")
    pid = client.post("/api/projects", headers=h, json={"name": "Stop", "reviewers_required": 1}).json()["id"]
    many = "".join(RIS.replace("Exercise therapy", f"Exercise therapy variant {i}").replace("Diet and", f"Diet {i} and") for i in range(10))
    upload(client, h, pid, "m.ris", many, "DB")
    refs = client.get(f"/api/projects/{pid}/refs?limit=100", headers=h).json()["items"]
    for r in refs[:6]:
        client.post(f"/api/projects/{pid}/refs/{r['id']}/vote", headers=h,
                    json={"stage": "ta", "decision": "include" if "Exercise" in r["title"] else "exclude"})
    s = client.get(f"/api/projects/{pid}/stopping", headers=h).json()
    assert s["screened"] == 6 and "model" in s and s["level"] == "continue"
    assert client.post(f"/api/projects/{pid}/stopping/sample", headers=h).json()["pool"] == 14
    for _ in range(14):
        nx = client.get(f"/api/projects/{pid}/screen/next?order=stopcheck", headers=h).json()["ref"]
        if not nx:
            break
        client.post(f"/api/projects/{pid}/refs/{nx['id']}/vote", headers=h, json={"stage": "ta", "decision": "exclude"})
    s = client.get(f"/api/projects/{pid}/stopping", headers=h).json()
    assert s["sample"]["drawn_screened"] == 14 and s["sample"]["relevant_in_sample"] == 0


def test_desktop_local_session(client, monkeypatch):
    assert client.post("/api/local-session").status_code == 404
    monkeypatch.setenv("DQUEST_DESKTOP", "1")
    # TestClient's peer is 'testclient', i.e. not loopback: must be refused
    assert client.post("/api/local-session").status_code == 404
    from dquest import api2
    monkeypatch.setattr(api2, "_is_local", lambda request: True)
    tok = client.post("/api/local-session").json()["token"]
    assert client.get("/api/me", headers={"Authorization": f"Bearer {tok}"}).json()["username"] == "owner"
    h = {"Authorization": f"Bearer {tok}"}
    assert client.put("/api/desktop", headers=h, json={"share": True}).json()["restart_required"]
    assert client.get("/api/desktop").json()["share"] is True


@pytest.mark.skipif(not os.environ.get("DQUEST_LIVE"), reason="set DQUEST_LIVE=1 to call PubMed/OpenAlex")
def test_live_sources(client):
    h = auth(client, "live")
    pid = client.post("/api/projects", headers=h, json={"name": "Live"}).json()["id"]
    q = '"low back pain"[tiab] AND exercise[tiab] AND randomized controlled trial[pt] AND 2023[dp]'
    c = client.post(f"/api/projects/{pid}/search/count", headers=h, json={"source": "pubmed", "query": q}).json()
    assert c["count"] > 10
    imp = client.post(f"/api/projects/{pid}/search/import", headers=h, json={"source": "pubmed", "query": q, "max_records": 30}).json()
    assert imp["count"] == 30
    oa = client.post(f"/api/projects/{pid}/search/import", headers=h,
                     json={"source": "openalex", "query": "exercise therapy chronic low back pain randomized", "max_records": 250}).json()
    assert oa["count"] == 250
    refs = client.get(f"/api/projects/{pid}/refs?limit=400", headers=h).json()["items"]
    assert sum(1 for r in refs if r["abstract"]) > 150 and sum(1 for r in refs if r["doi"]) > 200
    imports = client.get(f"/api/projects/{pid}/imports", headers=h).json()
    assert imports[0]["search_query"] == q and imports[0]["search_date"]


OA_DOIS = ["10.1371/journal.pmed.1000097", "10.1136/bmj.n71"]  # PRISMA 2009 (PLOS) and PRISMA 2020 (BMJ), both open access


@pytest.mark.skipif(not os.environ.get("DQUEST_LIVE"), reason="set DQUEST_LIVE=1 to call OpenAlex")
def test_live_oa_lookup():
    from dquest import sources
    for doi in OA_DOIS:
        info = sources.oa_pdf_candidates(doi)
        assert info["pdf_urls"], doi
        assert info["landing"].startswith("http")
    nothing = sources.oa_pdf_candidates("10.9999/does-not-exist.12345")
    assert nothing["pdf_urls"] == []
    # completing a Google Scholar snippet: full abstract and journal come back from OpenAlex and PubMed
    rec = sources.openalex_by_dois(["10.1002/jid.3931"])["10.1002/jid.3931"]
    assert len(rec["abstract"]) > 300 and rec["journal"] == "Journal of International Development"
    assert sources.openalex_by_title("Which freedoms benefit the poor? A two-horse race between economic and political "
                                     "freedoms on health-adjusted life expectancy and child mortality, 1990-2020", "2024")
    assert len(sources.pubmed_by_pmids(["33782057"])["33782057"]["abstract"]) > 300


@pytest.mark.skipif(not os.environ.get("DQUEST_LIVE_PDF"),
                    reason="set DQUEST_LIVE_PDF=1 to download PDFs from publisher sites (needs open internet)")
def test_live_find_and_attach_oa_pdfs(client):
    """End to end: included records with open-access DOIs get a PDF attached, with text extracted."""
    h = auth(client, "pdf")
    pid = client.post("/api/projects", headers=h, json={"name": "PDF", "reviewers_required": 1}).json()["id"]
    client.patch(f"/api/projects/{pid}", headers=h, json={"reviewers_required": 1})
    ris = "".join(f"TY  - JOUR\nTI  - Open-access paper {i}\nPY  - 2020\nDO  - {d}\nER  - \n" for i, d in enumerate(OA_DOIS))
    ris += "TY  - JOUR\nTI  - Paper without a DOI\nPY  - 2020\nER  - \n"
    upload(client, h, pid, "oa.ris", ris, "Test")
    for r in client.get(f"/api/projects/{pid}/refs?limit=10", headers=h).json()["items"]:
        client.post(f"/api/projects/{pid}/refs/{r['id']}/vote", headers=h, json={"stage": "ta", "decision": "include"})
    res = client.post(f"/api/projects/{pid}/pdfs/find", headers=h, json={"limit": 10}).json()
    assert res["checked"] == 2 and len(res["no_doi"]) == 1
    assert len(res["found"]) >= 1, res  # publishers occasionally block automated downloads; one must succeed
    rid = res["found"][0]["id"]
    pdf = client.get(f"/api/projects/{pid}/refs/{rid}/pdf", headers=h)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    ref = client.get(f"/api/projects/{pid}/refs/{rid}", headers=h).json()
    assert ref["pdf_name"].endswith(".pdf")


def test_solo_reviewer_records_reach_full_text(client):
    """Dual screening is the default, but a one-person team must not stall waiting for a second vote."""
    h = auth(client, "solo")
    pid = client.post("/api/projects", headers=h, json={"name": "Solo", "review_type": "scoping_review"}).json()["id"]
    p = client.get(f"/api/projects/{pid}", headers=h).json()
    assert p["reviewers_required"] == 2 and p["reviewers_effective"] == 1
    upload(client, h, pid, "a.ris", RIS, "DB")
    nxt = client.get(f"/api/projects/{pid}/screen/next?stage=ta", headers=h).json()["ref"]
    client.post(f"/api/projects/{pid}/refs/{nxt['id']}/vote", headers=h, json={"stage": "ta", "decision": "include"})
    ft = client.get(f"/api/projects/{pid}/screen/next?stage=ft", headers=h).json()
    assert ft["eligible"] == 1 and ft["ref"]["id"] == nxt["id"]
    # adding a teammate restores dual screening: the record now waits for their vote
    auth(client, "mate")
    client.post(f"/api/projects/{pid}/members", headers=h, json={"username": "mate", "role": "reviewer"})
    assert client.get(f"/api/projects/{pid}", headers=h).json()["reviewers_effective"] == 2
    assert client.get(f"/api/projects/{pid}/screen/next?stage=ft", headers=h).json()["eligible"] == 0


def test_complete_snippet_abstracts(client, monkeypatch):
    from dquest import sources
    assert sources.is_incomplete("… we use a new measure based on … approach for …")
    assert sources.is_incomplete("") and sources.is_incomplete("Journal of International ...")
    assert not sources.is_incomplete("Background: full text. Results: fine.")
    full = {"title": "T", "abstract": "We examine theoretically and empirically whether democratic rights matter.",
            "journal": "Journal of International Development", "authors": "Helmersen, IH; de Soysa, I",
            "doi": "10.1002/jid.3931", "pmid": "", "year": "2024"}
    monkeypatch.setattr(sources, "openalex_by_dois", lambda dois, *a: {"10.1002/jid.3931": full})
    monkeypatch.setattr(sources, "pubmed_by_pmids", lambda pmids, *a: {})
    monkeypatch.setattr(sources, "openalex_by_title", lambda *a: None)
    h = auth(client, "gs")
    pid = client.post("/api/projects", headers=h, json={"name": "GS"}).json()["id"]
    ris = ("TY  - JOUR\nTI  - Which freedoms benefit the poor?\nAB  - … Additionally, we use a new measure … approach for …\n"
           "JO  - Journal of International ...\nPY  - 2024\nDO  - 10.1002/jid.3931\nER  - \n"
           "TY  - JOUR\nTI  - A record with a complete abstract already\nAB  - Complete abstract text.\nPY  - 2020\nER  - \n")
    upload(client, h, pid, "gs.ris", ris, "Google Scholar")
    st = client.get(f"/api/projects/{pid}/abstracts/status", headers=h).json()
    assert st == {"total": 2, "missing": 0, "snippet": 1, "incomplete": 1}
    r = client.post(f"/api/projects/{pid}/abstracts/complete", headers=h, json={}).json()
    assert r["checked"] == 1 and r["updated"] == 1
    refs = {x["title"]: x for x in client.get(f"/api/projects/{pid}/refs", headers=h).json()["items"]}
    fixed = refs["Which freedoms benefit the poor?"]
    assert fixed["abstract"] == full["abstract"] and fixed["journal"] == "Journal of International Development"
    assert client.get(f"/api/projects/{pid}/abstracts/status", headers=h).json()["incomplete"] == 0


def test_default_exclusion_reasons_follow_framework(client):
    h = auth(client, "reasons")
    mk = lambda t: client.post("/api/projects", headers=h, json={"name": t, "review_type": t}).json()  # noqa: E731
    scr, sr, prev, umb = mk("scoping_review"), mk("systematic_review"), mk("prevalence_review"), mk("umbrella_review")
    assert "Wrong concept" in scr["exclusion_reasons"] and "Wrong context" in scr["exclusion_reasons"]
    assert "Wrong comparator" not in scr["exclusion_reasons"] and "Wrong intervention" not in scr["exclusion_reasons"]
    assert "Wrong comparator" in sr["exclusion_reasons"]
    assert "Wrong condition" in prev["exclusion_reasons"] and "Not a systematic review" in umb["exclusion_reasons"]
    # switching type swaps untouched defaults ...
    client.patch(f"/api/projects/{sr['id']}", headers=h, json={"review_type": "scoping_review"})
    assert "Wrong concept" in client.get(f"/api/projects/{sr['id']}", headers=h).json()["exclusion_reasons"]
    # ... but never overwrites reasons the owner edited
    custom = ["Not a machine learning approach (conventional statistics only)", "Wrong population"]
    client.patch(f"/api/projects/{scr['id']}", headers=h, json={"exclusion_reasons": custom})
    client.patch(f"/api/projects/{scr['id']}", headers=h, json={"review_type": "systematic_review"})
    assert client.get(f"/api/projects/{scr['id']}", headers=h).json()["exclusion_reasons"] == custom
    # an explicit list at creation wins
    own = client.post("/api/projects", headers=h, json={"name": "x", "review_type": "scoping_review", "exclusion_reasons": ["A"]}).json()
    assert own["exclusion_reasons"] == ["A"]
    assert client.get("/api/methods").json()["review_types"]["scoping_review"]["exclusion_reasons"][1] == "Wrong concept"


def test_bulk_ai_charting_with_stub(client, monkeypatch):
    """Bulk Claude charting: every included study, PDF sent as a document when uploaded, values stored with
    evidence, never written into a reviewer's or the consensus extraction."""
    import json as _json
    import time
    from types import SimpleNamespace as NS
    from dquest import ai
    from tests.test_app import _tiny_pdf

    calls = []

    class Msgs:
        def create(self, **kw):
            calls.append(kw)
            props = kw["output_config"]["format"]["schema"]["properties"]
            out = {k: {"value": "Random forest", "evidence": "p.3: we trained a random forest"} for k in props}
            return NS(stop_reason="end_turn", content=[NS(type="text", text=_json.dumps(out))])

    monkeypatch.setattr(ai, "_client", NS(beta=NS(messages=Msgs())))
    h = auth(client, "chart")
    pid = client.post("/api/projects", headers=h, json={"name": "C", "review_type": "scoping_review"}).json()["id"]
    upload(client, h, pid, "a.ris", RIS, "DB")
    refs = client.get(f"/api/projects/{pid}/refs", headers=h).json()["items"]
    for r in refs:
        for stage in ("ta", "ft"):
            client.post(f"/api/projects/{pid}/refs/{r['id']}/vote", headers=h, json={"stage": stage, "decision": "include"})
    client.post(f"/api/projects/{pid}/refs/{refs[0]['id']}/pdf", headers=h, files={"file": ("p.pdf", _tiny_pdf(), "application/pdf")})

    st = client.get(f"/api/projects/{pid}/extraction/ai", headers=h).json()
    assert st["available"] is False and st["included"] == 2
    assert client.post(f"/api/projects/{pid}/extraction/ai/run", headers=h, json={}).status_code == 400  # no key yet

    monkeypatch.setenv("DQUEST_LLM_ENABLED", "1")
    assert client.post(f"/api/projects/{pid}/extraction/ai/run", headers=h, json={}).status_code == 400  # no form yet
    client.post(f"/api/projects/{pid}/fields", headers=h, json={"name": "ML algorithm", "ftype": "text"})
    job = client.post(f"/api/projects/{pid}/extraction/ai/run", headers=h, json={}).json()
    assert job["total"] == 2
    for _ in range(100):
        st = client.get(f"/api/projects/{pid}/extraction/ai", headers=h).json()
        if not st["job"]["running"]:
            break
        time.sleep(0.05)
    assert st["done"] == 2 and st["job"]["failed"] == [] and st["with_pdf"] == 1
    by_ref = {i["ref_id"]: i for i in st["items"]}
    assert by_ref[refs[0]["id"]]["source"] == "PDF" and by_ref[refs[1]["id"]]["source"] == "abstract"
    assert list(by_ref[refs[0]["id"]]["data"].values())[0]["evidence"].startswith("p.3")
    docs = [c for c in calls if isinstance(c["messages"][0]["content"], list)]
    assert len(docs) == 1 and docs[0]["messages"][0]["content"][0]["type"] == "document"
    assert "Review type: Scoping review" in docs[0]["messages"][0]["content"][1]["text"]
    # AI values are suggestions only: no reviewer or consensus extraction was written
    assert client.get(f"/api/projects/{pid}/extraction", headers=h).json()["entries"] == []
    # a second run skips studies already done unless redo is asked for
    assert client.post(f"/api/projects/{pid}/extraction/ai/run", headers=h, json={}).json()["total"] == 0
    # AI rows appear in the extraction export, labelled as unverified
    csv = client.get(f"/api/projects/{pid}/export/extraction?fmt=csv", headers=h).text
    assert "Claude (AI, unverified; PDF)" in csv and "Random forest" in csv


def test_api_key_settings(client, monkeypatch):
    from dquest import ai
    h = auth(client, "keys")
    assert client.put("/api/ai/key", headers=h, json={"key": "sk-ant-x"}).status_code == 403  # not desktop
    monkeypatch.setenv("DQUEST_ALLOW_KEY_UI", "1")
    monkeypatch.setattr(ai, "check_key", lambda k: (_ for _ in ()).throw(RuntimeError("401 invalid x-api-key")))
    bad = client.put("/api/ai/key", headers=h, json={"key": "sk-ant-bad"})
    assert bad.status_code == 400 and "did not work" in bad.json()["detail"]
    monkeypatch.setattr(ai, "check_key", lambda k: None)
    ok = client.put("/api/ai/key", headers=h, json={"key": "sk-ant-api03-abcdefghijklmnop"}).json()
    assert ok["source"] == "settings" and ok["saved_hint"].startswith("sk-ant-api") and "abcdefghijk" not in ok["saved_hint"]
    assert ai.llm_available()
    assert client.get("/api/ai/status", headers=h).json()["llm_available"] is True
    client.put("/api/ai/key", headers=h, json={"key": ""})
    assert client.get("/api/ai/key", headers=h).json()["source"] in ("", "environment")


def test_labels_facets_bulk_and_terms(client):
    h = auth(client, "lab")
    pid = client.post("/api/projects", headers=h, json={"name": "Lab", "reviewers_required": 1}).json()["id"]
    upload(client, h, pid, "a.ris", RIS, "DB")
    refs = client.get(f"/api/projects/{pid}/refs", headers=h).json()["items"]
    a, b = refs[0]["id"], refs[1]["id"]
    # labels: create, duplicate rejected, apply, filter, facet counts
    bg = client.post(f"/api/projects/{pid}/labels", headers=h, json={"name": "Background"}).json()
    assert client.post(f"/api/projects/{pid}/labels", headers=h, json={"name": "background"}).status_code == 409
    chk = client.post(f"/api/projects/{pid}/labels", headers=h, json={"name": "Check later"}).json()
    assert bg["color"] != chk["color"]
    assert client.put(f"/api/projects/{pid}/refs/{a}/labels", headers=h, json={"add": [bg["id"], chk["id"]]}).json()["labels"]
    r = client.get(f"/api/projects/{pid}/refs?label={bg['id']}&facets=1&ids=1", headers=h).json()
    assert r["total"] == 1 and r["ids"] == [a] and r["items"][0]["labels"] == sorted([bg["id"], chk["id"]])
    assert r["facets"]["label"][str(bg["id"])] == 1 and r["facets"]["label"]["none"] == 1  # other filters only
    assert client.get(f"/api/projects/{pid}/refs?label=none", headers=h).json()["ids" if False else "total"] == 1
    # bulk: label many, then my own exclude vote for many
    assert client.post(f"/api/projects/{pid}/refs/bulk", headers=h, json={"ref_ids": [a, b], "action": "label_add", "label_id": chk["id"]}).json()["updated"] == 2
    assert client.get(f"/api/projects/{pid}/labels", headers=h).json()[0]["n"] in (1, 2)
    client.post(f"/api/projects/{pid}/refs/bulk", headers=h, json={"ref_ids": [b], "action": "vote", "decision": "exclude", "reason": "Wrong population"})
    f = client.get(f"/api/projects/{pid}/refs?facets=1&mine=undecided", headers=h).json()
    assert f["total"] == 1 and f["facets"]["mine"] == {"undecided": 1, "exclude": 1}
    assert client.get(f"/api/projects/{pid}/refs?ta=exclude", headers=h).json()["total"] == 1
    bad = client.post(f"/api/projects/{pid}/refs/bulk", headers=h, json={"ref_ids": [a], "action": "vote", "stage": "ft", "decision": "include"})
    assert bad.status_code == 400  # not through title/abstract yet
    # year / keyword / abstract facets exist
    assert f["facets"]["year"] and "has_abstract" in f["facets"]
    # labels appear in the screening export
    assert "Check later" in client.get(f"/api/projects/{pid}/export/screening?fmt=csv", headers=h).text
    # select-to-highlight adds a term once
    client.post(f"/api/projects/{pid}/highlight", headers=h, json={"term": " machine  learning ", "kind": "include"})
    out = client.post(f"/api/projects/{pid}/highlight", headers=h, json={"term": "Machine learning", "kind": "include"}).json()
    assert out["highlight_include"].lower().count("machine learning") == 1
    # deleting a label removes it from records
    client.delete(f"/api/projects/{pid}/labels/{chk['id']}", headers=h)
    assert chk["id"] not in client.get(f"/api/projects/{pid}/refs/{a}", headers=h).json()["labels"]


def test_term_facets_filter_and_suggestions(client):
    h = auth(client, "terms")
    pid = client.post("/api/projects", headers=h, json={"name": "Terms", "reviewers_required": 1}).json()["id"]
    recs = []
    for i in range(8):
        ml = i < 4
        recs.append(f"TY  - JOUR\nTI  - {'Machine learning' if ml else 'Logistic regression'} model study {i}\n"
                    f"AB  - We used {'random forest classifiers and deep learning' if ml else 'conventional regression analysis'} on cohort {i}.\n"
                    f"PY  - 2020\nER  - \n")
    upload(client, h, pid, "t.ris", "\n".join(recs), "DB")
    items = client.get(f"/api/projects/{pid}/refs?sort=id", headers=h).json()["items"]
    client.patch(f"/api/projects/{pid}", headers=h, json={"highlight_include": "machine learn*, random forest", "highlight_exclude": "regression"})
    f = client.get(f"/api/projects/{pid}/refs?facets=1", headers=h).json()["facets"]
    assert dict(map(tuple, f["terms_include"])) == {"machine learn*": 4, "random forest": 4}
    assert dict(map(tuple, f["terms_exclude"])) == {"regression": 4}
    assert client.get(f"/api/projects/{pid}/refs?term=machine learn*", headers=h).json()["total"] == 4
    # suggestions: frequent phrases before enough votes, discriminative ones after
    assert client.get(f"/api/projects/{pid}/terms/suggest", headers=h).json()["mode"] == "frequent"
    for r in items:
        d = "include" if "Machine" in r["title"] else "exclude"
        client.post(f"/api/projects/{pid}/refs/{r['id']}/vote", headers=h, json={"stage": "ta", "decision": d})
    s = client.get(f"/api/projects/{pid}/terms/suggest", headers=h).json()
    assert s["mode"] == "votes"
    inc = [t for t, *_ in s["include"]]
    exc = [t for t, *_ in s["exclude"]]
    assert any("deep" in t or "classifiers" in t for t in inc) and any("conventional" in t for t in exc)
    assert "random forest" not in inc  # already a highlight term
    # removing a term
    out = client.post(f"/api/projects/{pid}/highlight", headers=h, json={"term": "Random Forest", "kind": "include", "remove": True}).json()
    assert out["highlight_include"] == "machine learn*"


def test_charting_pack_export_and_import(client):
    """Subscription workflow: pack zip (PDFs, template CSV, prompt), then the filled CSV comes back as
    ✦ to-verify suggestions, never as a saved extraction."""
    import csv
    import io
    import zipfile
    from tests.test_app import _tiny_pdf
    h = auth(client, "pack")
    pid = client.post("/api/projects", headers=h, json={"name": "Pack test", "review_type": "scoping_review"}).json()["id"]
    upload(client, h, pid, "a.ris", RIS, "DB")
    refs = client.get(f"/api/projects/{pid}/refs", headers=h).json()["items"]
    assert client.get(f"/api/projects/{pid}/extraction/pack", headers=h).status_code == 400  # no form yet
    client.post(f"/api/projects/{pid}/fields", headers=h, json={"name": "ML algorithm", "ftype": "text", "hint": "e.g. random forest"})
    client.post(f"/api/projects/{pid}/fields", headers=h, json={"name": "Country", "ftype": "select", "options": ["Kenya", "Ghana"]})
    for r in refs:
        for stage in ("ta", "ft"):
            client.post(f"/api/projects/{pid}/refs/{r['id']}/vote", headers=h, json={"stage": stage, "decision": "include"})
    client.post(f"/api/projects/{pid}/refs/{refs[0]['id']}/pdf", headers=h, files={"file": ("p.pdf", _tiny_pdf(), "application/pdf")})

    res = client.get(f"/api/projects/{pid}/extraction/pack", headers=h)
    assert res.status_code == 200 and res.headers["content-type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(res.content))
    names = z.namelist()
    assert {"charting_template.csv", "PROMPT.md", "README.md"} <= set(names)
    assert sum(n.startswith("pdfs/") for n in names) == 1 and sum(n.startswith("abstracts/") for n in names) == 1
    prompt = z.read("PROMPT.md").decode()
    assert "**ML algorithm**" in prompt and "Kenya; Ghana" in prompt and "e.g. random forest" in prompt
    rows = list(csv.reader(io.StringIO(z.read("charting_template.csv").decode("utf-8-sig"))))
    assert rows[0] == ["study_id", "study", "title", "year", "doi", "file", "source",
                       "ML algorithm", "ML algorithm | evidence", "Country", "Country | evidence"]
    assert len(rows) == 3 and {r[0] for r in rows[1:]} == {f"DQ{r['id']}" for r in refs}
    assert all(f in names for f in (r[5] for r in rows[1:]))

    # Claude fills one row (semicolon-delimited, as Excel in some locales saves it), adds a stray column,
    # and an unknown study id
    rows[0].append("Notes")
    rows[1][7:11] = ["Random forest", 'p.3: "we trained a random forest"', "Kenya", "p.2: in western Kenya"]
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerows(rows + [["DQ999999", "X", "", "", "", "", "", "Y", "", "", ""]])
    r = client.post(f"/api/projects/{pid}/extraction/pack/import", headers=h,
                    files={"file": ("charting_results.csv", out.getvalue().encode("utf-8-sig"), "text/csv")}).json()
    assert r["imported"] == 1 and r["unknown_columns"] == ["Notes"] and r["missing_fields"] == []
    assert {s["reason"] for s in r["skipped"]} == {"no values filled in", "not an included study in this review"}
    st = client.get(f"/api/projects/{pid}/extraction/ai", headers=h).json()
    assert st["done"] == 1
    item = st["items"][0]
    assert item["source"].startswith("imported CSV") and "Random forest" in [d["value"] for d in item["data"].values()]
    assert any("western Kenya" in d["evidence"] for d in item["data"].values())
    assert 'p.3: "we trained a random forest"' in [d["evidence"] for d in item["data"].values()]
    ext = client.get(f"/api/projects/{pid}/extraction", headers=h).json()
    assert ext["entries"] == []  # suggestions only, nothing saved until a reviewer checks it
    bad = client.post(f"/api/projects/{pid}/extraction/pack/import", headers=h, files={"file": ("x.csv", b"a,b\n1,2\n", "text/csv")})
    assert bad.status_code == 400
