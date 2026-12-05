"""DQuestReview — literature screening, appraisal and extraction server."""
import csv
import hashlib
import io
import json
import os
import re
import random
import secrets
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import ai, db, dedup, methods, parsers, rob

STATIC = Path(__file__).resolve().parent / "static"
app = FastAPI(title="DQuestReview")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

LIGHT_COLS = ("id, project_id, import_id, title, abstract, authors, year, journal, volume, issue, pages, doi, pmid, "
              "url, keywords, duplicate_of, ta_final, ft_final, ft_final_reason, pdf_name, ml_score, llm_score, "
              "llm_decision, llm_reason")
NOT_RETRIEVED = "Full text not retrievable"


def pdf_dir() -> Path:
    p = db.db_path().parent / "pdfs"
    p.mkdir(parents=True, exist_ok=True)
    return p


# ======================================================================= auth
def _hash_pw(pw: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()
    return f"{salt}${h}"


def _check_pw(pw: str, stored: str) -> bool:
    salt, _ = stored.split("$", 1)
    return secrets.compare_digest(_hash_pw(pw, salt), stored)


def current_user(authorization: Optional[str] = Header(None), token: Optional[str] = Query(None)):
    tok = token
    if authorization and authorization.lower().startswith("bearer "):
        tok = authorization[7:]
    if not tok:
        raise HTTPException(401, "Not signed in")
    u = db.row("SELECT u.id, u.username, u.display_name FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=?", (tok,))
    if not u:
        raise HTTPException(401, "Session expired")
    return u


def membership(pid: int, user: dict) -> dict:
    p = db.row("SELECT * FROM projects WHERE id=?", (pid,))
    if not p:
        raise HTTPException(404, "Project not found")
    m = db.row("SELECT role FROM members WHERE project_id=? AND user_id=?", (pid, user["id"]))
    if not m:
        raise HTTPException(403, "You are not a member of this project")
    p["my_role"] = m["role"]
    return p


def require_owner(p: dict):
    if p["my_role"] != "owner":
        raise HTTPException(403, "Only project owners can do this")


class Credentials(BaseModel):
    username: str
    password: str
    display_name: Optional[str] = None
    invite: Optional[str] = None


# ---------------------------------------------------------------- sign-up control
# DQUEST_REGISTRATION: "open" (anyone can create an account; the default, used by the desktop app),
# "invite" (a new account needs an invite code from an admin) or "closed" (no new accounts).
REG_MODES = ("open", "invite", "closed")
INVITE_DAYS = 14


def registration_mode() -> str:
    m = os.environ.get("DQUEST_REGISTRATION", "open").strip().lower()
    m = m if m in REG_MODES else "invite"   # a misspelt value fails safe
    if m == "open":
        from . import tunnel
        if tunnel.active():                 # shared online from the desktop app: never open sign-up
            return "invite"
    return m


def is_admin(uid: int) -> bool:
    """Admins manage invites. Users flagged is_admin; if nobody is flagged, the first account."""
    if db.row("SELECT 1 FROM users WHERE id=? AND is_admin=1", (uid,)):
        return True
    if db.row("SELECT 1 FROM users WHERE is_admin=1"):
        return False
    first = db.row("SELECT MIN(id) AS id FROM users")
    return bool(first and first["id"] == uid)


def require_admin(user: dict):
    if not is_admin(user["id"]):
        raise HTTPException(403, "Only the site administrator can do this")


def create_user(username: str, password: str, display_name: Optional[str] = None, admin: bool = False) -> int:
    uname = username.strip().lower()
    if len(uname) < 2 or len(password) < 6:
        raise HTTPException(400, "Username ≥2 characters and password ≥6 characters required")
    if not re.fullmatch(r"[a-z0-9._@-]+", uname):
        raise HTTPException(400, "Username may contain only letters, digits and . _ @ -")
    if db.row("SELECT id FROM users WHERE username=?", (uname,)):
        raise HTTPException(409, "Username already taken")
    cur = db.execute("INSERT INTO users(username, display_name, pw_hash, is_admin) VALUES (?,?,?,?)",
                     (uname, (display_name or username).strip(), _hash_pw(password), 1 if admin else 0))
    return cur.lastrowid


@app.get("/api/registration")
def registration_info():
    return {"mode": registration_mode()}


@app.post("/api/register")
def register(c: Credentials):
    mode = registration_mode()
    if mode == "closed":
        raise HTTPException(403, "New accounts are switched off on this server. Ask the administrator.")
    code = (c.invite or "").strip()
    if mode == "invite":
        if not code:
            raise HTTPException(403, "An invite code is needed to create an account. Ask the administrator for one.")
        inv = db.row("SELECT * FROM invites WHERE code=? AND used_by IS NULL AND expires_at > datetime('now')", (code,))
        if not inv:
            raise HTTPException(403, "This invite code is not valid: it may be mistyped, already used or expired.")
    uid = create_user(c.username, c.password, c.display_name)
    if mode == "invite":
        cur = db.execute("UPDATE invites SET used_by=?, used_at=datetime('now') WHERE code=? AND used_by IS NULL", (uid, code))
        if cur.rowcount != 1:   # someone used the same code a moment earlier
            db.execute("DELETE FROM users WHERE id=?", (uid,))
            raise HTTPException(403, "This invite code has just been used.")
    return login(Credentials(username=c.username, password=c.password)) | {"user_id": uid}


@app.post("/api/login")
def login(c: Credentials):
    u = db.row("SELECT * FROM users WHERE username=?", (c.username.strip().lower(),))
    if not u or not _check_pw(c.password, u["pw_hash"]):
        raise HTTPException(401, "Wrong username or password")
    tok = secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions(token, user_id) VALUES (?,?)", (tok, u["id"]))
    return {"token": tok, "user": {"id": u["id"], "username": u["username"], "display_name": u["display_name"],
                                   "is_admin": is_admin(u["id"])}}


class InviteIn(BaseModel):
    note: str = ""


@app.get("/api/invites")
def list_invites(user=Depends(current_user)):
    require_admin(user)
    rows = db.rows("""SELECT i.code, i.note, i.created_at, i.expires_at, i.used_at, u.username AS used_by,
                      (i.used_by IS NULL AND i.expires_at > datetime('now')) AS active
                      FROM invites i LEFT JOIN users u ON u.id=i.used_by ORDER BY i.created_at DESC LIMIT 100""")
    return {"mode": registration_mode(), "days": INVITE_DAYS, "invites": rows}


@app.post("/api/invites")
def create_invite(body: InviteIn, user=Depends(current_user)):
    require_admin(user)
    code = secrets.token_urlsafe(9)
    db.execute("INSERT INTO invites(code, note, created_by, expires_at) VALUES (?,?,?,datetime('now', ?))",
               (code, body.note.strip()[:200], user["id"], f"+{INVITE_DAYS} days"))
    return db.row("SELECT code, note, expires_at FROM invites WHERE code=?", (code,))


@app.delete("/api/invites/{code}")
def revoke_invite(code: str, user=Depends(current_user)):
    require_admin(user)
    db.execute("DELETE FROM invites WHERE code=? AND used_by IS NULL", (code,))
    return {"ok": True}


@app.post("/api/logout")
def logout(authorization: Optional[str] = Header(None)):
    if authorization and authorization.lower().startswith("bearer "):
        db.execute("DELETE FROM sessions WHERE token=?", (authorization[7:],))
    return {"ok": True}


@app.get("/api/me")
def me(user=Depends(current_user)):
    return user | {"is_admin": is_admin(user["id"])}


# ======================================================================= status logic
def stage_status(votes: list, required: int, final: Optional[str], stage: str) -> str:
    """Decision status of one record at one stage.

    Title/abstract: include and maybe both count as 'send to full text'; any
    split between that and exclude is a conflict. Full text: maybe is a conflict.
    """
    if final in ("include", "exclude"):
        return final
    if not votes:
        return "unscreened"
    decs = [v["decision"] for v in votes]
    if stage == "ta":
        cls = {"exclude" if d == "exclude" else "include" for d in decs}
    else:
        cls = {"maybe" if d == "maybe" else d for d in decs}
        if "maybe" in cls:
            return "conflict"
    if len(cls) > 1:
        return "conflict"
    if len(votes) < required:
        return "in_progress"
    return cls.pop()


def effective_reviewers(p: dict) -> int:
    """Reviewers needed per record: the project setting, capped at the number of team members, so a solo
    reviewer is never left waiting for a second vote that cannot come. Adding a teammate restores dual screening."""
    team = db.row("SELECT COUNT(*) AS n FROM members WHERE project_id=?", (p["id"],))["n"]
    return max(1, min(int(p["reviewers_required"] or 1), team or 1))


def project_state(p: dict) -> dict:
    """Load all non-duplicate refs + votes, compute per-stage status. Returns dict rid->info."""
    refs = db.rows(f"SELECT {LIGHT_COLS} FROM refs WHERE project_id=? AND duplicate_of IS NULL", (p["id"],))
    votes = db.rows("SELECT v.*, u.display_name FROM votes v JOIN refs r ON r.id=v.ref_id JOIN users u ON u.id=v.user_id "
                    "WHERE r.project_id=? AND r.duplicate_of IS NULL", (p["id"],))
    by_ref = defaultdict(lambda: {"ta": [], "ft": []})
    for v in votes:
        by_ref[v["ref_id"]][v["stage"]].append(v)
    req = effective_reviewers(p)
    out = {}
    for r in refs:
        vv = by_ref[r["id"]]
        r["ta_status"] = stage_status(vv["ta"], req, r["ta_final"], "ta")
        if r["ta_status"] == "include":
            r["ft_status"] = stage_status(vv["ft"], req, r["ft_final"], "ft")
        else:
            r["ft_status"] = None
        r["_votes"] = vv
        out[r["id"]] = r
    return out


def ft_exclusion_reason(r: dict) -> str:
    if r.get("ft_final") == "exclude" and r.get("ft_final_reason"):
        return r["ft_final_reason"]
    reasons = [v["reason"] for v in r["_votes"]["ft"] if v["decision"] == "exclude" and v["reason"]]
    return Counter(reasons).most_common(1)[0][0] if reasons else "Reason not recorded"


def visible_votes(p: dict, user: dict, votes: list) -> list:
    if not p["blind"]:
        return votes
    return [v for v in votes if v["user_id"] == user["id"]]


def public_ref(r: dict, p: dict, user: dict) -> dict:
    d = {k: v for k, v in r.items() if not k.startswith("_")}
    if "labels" not in d and "id" in d:
        d["labels"] = [x["label_id"] for x in db.rows("SELECT label_id FROM ref_labels WHERE ref_id=?", (d["id"],))]
    if "_votes" in r:
        d["votes"] = {s: [{"user": v["display_name"], "user_id": v["user_id"], "decision": v["decision"],
                           "reason": v["reason"], "note": v["note"]} for v in visible_votes(p, user, r["_votes"][s])]
                      for s in ("ta", "ft")}
        d["vote_counts"] = {s: len(r["_votes"][s]) for s in ("ta", "ft")}
    return d


# ======================================================================= projects
class ProjectIn(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    question: Optional[str] = None
    criteria_include: Optional[str] = None
    criteria_exclude: Optional[str] = None
    highlight_include: Optional[str] = None
    highlight_exclude: Optional[str] = None
    exclusion_reasons: Optional[list] = None
    reviewers_required: Optional[int] = None
    blind: Optional[bool] = None
    prisma_extra: Optional[dict] = None
    review_type: Optional[str] = None
    framework: Optional[dict] = None
    registration: Optional[str] = None


def _project_out(p):
    p = dict(p)
    p["exclusion_reasons"] = json.loads(p["exclusion_reasons"] or "[]")
    p["prisma_extra"] = json.loads(p["prisma_extra"] or "{}")
    p["blind"] = bool(p["blind"])
    p["framework"] = json.loads(p.get("framework") or "{}")
    p["review_type"] = p.get("review_type") or "systematic_review"
    rt = methods.review_type(p["review_type"])
    p["method"] = {"name": rt["name"], "framework": rt["framework"], "reporting": rt["reporting"], "modules": rt["modules"],
                   "rob_tools": rt["rob_tools"], "unit": rt["unit"], "guidance": rt["guidance"],
                   "framework_fields": methods.FRAMEWORKS[rt["framework"]]["fields"]}
    p.pop("stop_sample", None)
    if "id" in p and "reviewers_required" in p:
        p["reviewers_effective"] = effective_reviewers(p)
    return p


@app.get("/api/projects")
def list_projects(user=Depends(current_user)):
    ps = db.rows("SELECT p.*, m.role AS my_role, (SELECT COUNT(*) FROM refs r WHERE r.project_id=p.id AND r.duplicate_of IS NULL) AS n_refs "
                 "FROM projects p JOIN members m ON m.project_id=p.id WHERE m.user_id=? ORDER BY p.id DESC", (user["id"],))
    return [_project_out(p) for p in ps]


@app.post("/api/projects")
def create_project(body: ProjectIn, user=Depends(current_user)):
    if not (body.name or "").strip():
        raise HTTPException(400, "Name required")
    if body.review_type and body.review_type not in methods.REVIEW_TYPES:
        raise HTTPException(400, "Unknown review type")
    if body.reviewers_required is None:
        body.reviewers_required = methods.review_type(body.review_type)["reviewers"]
    if body.exclusion_reasons is None:
        body.exclusion_reasons = methods.exclusion_reasons(body.review_type)
    cur = db.execute("INSERT INTO projects(name, description, created_by) VALUES (?,?,?)",
                     (body.name.strip(), body.description or "", user["id"]))
    pid = cur.lastrowid
    db.execute("INSERT INTO members(project_id, user_id, role) VALUES (?,?, 'owner')", (pid, user["id"]))
    update_project(pid, body, user)
    return get_project(pid, user)


@app.get("/api/projects/{pid}")
def get_project(pid: int, user=Depends(current_user)):
    p = membership(pid, user)
    out = _project_out(p)
    out["members"] = db.rows("SELECT u.id, u.username, u.display_name, m.role FROM members m JOIN users u ON u.id=m.user_id "
                             "WHERE m.project_id=? ORDER BY m.role DESC, u.display_name", (pid,))
    return out


@app.patch("/api/projects/{pid}")
def update_project(pid: int, body: ProjectIn, user=Depends(current_user)):
    p = membership(pid, user)
    require_owner(p)
    data = body.model_dump(exclude_none=True)
    if "exclusion_reasons" in data:
        data["exclusion_reasons"] = json.dumps([str(x).strip() for x in data["exclusion_reasons"] if str(x).strip()])
    if "prisma_extra" in data:
        data["prisma_extra"] = json.dumps(data["prisma_extra"])
    if "framework" in data:
        data["framework"] = json.dumps({str(k): str(v) for k, v in data["framework"].items()})
    if "review_type" in data and data["review_type"] not in methods.REVIEW_TYPES:
        raise HTTPException(400, "Unknown review type")
    if "review_type" in data and "exclusion_reasons" not in data:
        # switching review type: swap in the new framework's reasons only if the owner never edited the old defaults
        current = json.loads(p["exclusion_reasons"] or "[]")
        old_type = p.get("review_type") or "systematic_review"
        if current in (methods.exclusion_reasons(old_type), methods.EXCLUSION_REASONS["PICO"]):
            data["exclusion_reasons"] = json.dumps(methods.exclusion_reasons(data["review_type"]))
    if "blind" in data:
        data["blind"] = int(data["blind"])
    if "reviewers_required" in data:
        data["reviewers_required"] = max(1, min(5, int(data["reviewers_required"])))
    for k, v in data.items():
        db.execute(f"UPDATE projects SET {k}=? WHERE id=?", (v, pid))
    return {"ok": True}


@app.delete("/api/projects/{pid}")
def delete_project(pid: int, user=Depends(current_user)):
    require_owner(membership(pid, user))
    db.execute("DELETE FROM projects WHERE id=?", (pid,))
    return {"ok": True}


class MemberIn(BaseModel):
    username: str
    role: str = "reviewer"


@app.post("/api/projects/{pid}/members")
def add_member(pid: int, body: MemberIn, user=Depends(current_user)):
    require_owner(membership(pid, user))
    u = db.row("SELECT id FROM users WHERE username=?", (body.username.strip().lower(),))
    if not u:
        raise HTTPException(404, "No user with that username — ask them to register first")
    role = "owner" if body.role == "owner" else "reviewer"
    db.execute("INSERT INTO members(project_id, user_id, role) VALUES (?,?,?) "
               "ON CONFLICT(project_id, user_id) DO UPDATE SET role=excluded.role", (pid, u["id"], role))
    return {"ok": True}


@app.delete("/api/projects/{pid}/members/{uid}")
def remove_member(pid: int, uid: int, user=Depends(current_user)):
    require_owner(membership(pid, user))
    owners = db.rows("SELECT user_id FROM members WHERE project_id=? AND role='owner'", (pid,))
    if len(owners) == 1 and owners[0]["user_id"] == uid:
        raise HTTPException(400, "A project needs at least one owner")
    db.execute("DELETE FROM members WHERE project_id=? AND user_id=?", (pid, uid))
    return {"ok": True}


# ======================================================================= import
FIELDS_SQL = ", ".join(parsers.FIELDS)


@app.post("/api/projects/{pid}/import")
async def import_refs(pid: int, file: UploadFile = File(...), source_name: str = Form(""),
                      source_type: str = Form("database"), user=Depends(current_user)):
    membership(pid, user)
    raw = await file.read()
    for enc in ("utf-8-sig", "utf-16", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    fmt, recs = parsers.detect_and_parse(file.filename, text)
    if not recs:
        raise HTTPException(400, "No references found. Supported: RIS, BibTeX, PubMed/MEDLINE (.nbib), CSV.")
    st = source_type if source_type in ("database", "register", "other") else "database"
    cur = db.execute("INSERT INTO imports(project_id, filename, source_name, source_type, record_count) VALUES (?,?,?,?,?)",
                     (pid, file.filename, source_name.strip() or file.filename, st, len(recs)))
    iid = cur.lastrowid
    conn = db.get_conn()
    conn.executemany(f"INSERT INTO refs(project_id, import_id, {FIELDS_SQL}) VALUES (?,?,{','.join('?' * len(parsers.FIELDS))})",
                     [(pid, iid, *[r[f] for f in parsers.FIELDS]) for r in recs])
    conn.commit()
    try:
        rank_ml(pid, user)  # give the new records an initial relevance score
    except Exception:
        pass
    return {"import_id": iid, "format": fmt, "count": len(recs)}


@app.get("/api/projects/{pid}/imports")
def list_imports(pid: int, user=Depends(current_user)):
    membership(pid, user)
    return db.rows("SELECT * FROM imports WHERE project_id=? ORDER BY id", (pid,))


@app.delete("/api/projects/{pid}/imports/{iid}")
def delete_import(pid: int, iid: int, user=Depends(current_user)):
    require_owner(membership(pid, user))
    db.execute("DELETE FROM refs WHERE project_id=? AND import_id=?", (pid, iid))
    db.execute("DELETE FROM imports WHERE project_id=? AND id=?", (pid, iid))
    return {"ok": True}


# ======================================================================= records
def ref_labels(pid: int) -> dict:
    """ref_id -> [label_id, ...] for the project."""
    out = defaultdict(list)
    for r in db.rows("SELECT rl.ref_id, rl.label_id FROM ref_labels rl JOIN labels l ON l.id=rl.label_id "
                     "WHERE l.project_id=? ORDER BY l.name", (pid,)):
        out[r["ref_id"]].append(r["label_id"])
    return out


def _split_kw(s):
    return [k.strip() for k in re.split(r"[;,]", s or "") if k.strip()]


def _my_decision(r, uid, stage="ta"):
    v = next((v for v in r["_votes"][stage] if v["user_id"] == uid), None)
    return v["decision"] if v else "undecided"


def split_terms(s):
    return [t.strip() for t in re.split(r"[,;\n]", s or "") if t.strip()]


def term_regex(s):
    """Same matching rule as the screening highlighter: word start, `*` wildcard, case-insensitive."""
    terms = split_terms(s)
    if not terms:
        return None
    parts = [re.escape(t).replace(r"\*", r"\w*") for t in terms]
    return re.compile(r"\b(" + "|".join(parts) + ")", re.I)


def _ref_text(r):
    return f"{r['title']} {r['abstract'] or ''} {r['keywords'] or ''}"


@app.get("/api/projects/{pid}/refs")
def list_refs(pid: int, q: str = "", ta: str = "", ft: str = "", included: bool = False, duplicates: bool = False,
              sort: str = "id", limit: int = 100, offset: int = 0, label: str = "", mine: str = "", mine_stage: str = "ta",
              year_from: str = "", year_to: str = "", journal: str = "", keyword: str = "", has_abstract: str = "",
              has_pdf: str = "", term: str = "", facets: bool = False, ids: bool = False, user=Depends(current_user)):
    """Records with filters. `facets=1` adds counts for the filter sidebar (computed on the other active filters);
    `ids=1` adds the ordered ids of every match, for previous/next navigation in list screening."""
    p = membership(pid, user)
    if duplicates:
        rs = db.rows(f"SELECT {LIGHT_COLS} FROM refs WHERE project_id=? AND duplicate_of IS NOT NULL ORDER BY id", (pid,))
        return {"total": len(rs), "items": rs[offset: offset + limit]}
    state = project_state(p)
    labs = ref_labels(pid)
    for r in state.values():
        r["labels"] = labs.get(r["id"], [])
    uid = user["id"]
    ql = q.lower().strip()
    jl, kl = journal.lower().strip(), keyword.lower().strip()
    term_re = term_regex(term)

    def year(r):
        m = re.search(r"\d{4}", r["year"] or "")
        return int(m.group()) if m else None
    checks = {
        "q": lambda r: not ql or ql in (r["title"] + " " + r["abstract"] + " " + r["authors"] + " " + r["doi"] + " " + (r["keywords"] or "")).lower(),
        "ta": lambda r: not ta or r["ta_status"] == ta,
        "ft": lambda r: not ft or r["ft_status"] == ft,
        "included": lambda r: not included or r["ft_status"] == "include",
        "label": lambda r: not label or (not r["labels"] if label == "none" else int(label) in r["labels"]),
        "mine": lambda r: not mine or ((mine_stage == "ta" or r["ta_status"] == "include") and _my_decision(r, uid, mine_stage) == mine),
        "year": lambda r: (not year_from and not year_to) or (year(r) is not None and (not year_from or year(r) >= int(year_from))
                                                            and (not year_to or year(r) <= int(year_to))),
        "journal": lambda r: not jl or (r["journal"] or "").strip().lower() == jl,
        "keyword": lambda r: not kl or kl in [k.lower() for k in _split_kw(r["keywords"])],
        "has_abstract": lambda r: not has_abstract or bool((r["abstract"] or "").strip()) == (has_abstract == "1"),
        "has_pdf": lambda r: not has_pdf or bool(r["pdf_name"]) == (has_pdf == "1"),
        "term": lambda r: not term_re or bool(term_re.search(_ref_text(r))),
    }
    allr = list(state.values())
    items = [r for r in allr if all(c(r) for c in checks.values())]
    keyf = {"ml": lambda r: -(r["ml_score"] or -1), "llm": lambda r: -(r["llm_score"] or -1),
            "year": lambda r: r["year"] or "", "title": lambda r: r["title"].lower()}.get(sort, lambda r: r["id"])
    items.sort(key=keyf)
    out = {"total": len(items), "items": [public_ref(r, p, user) for r in items[offset: offset + limit]]}
    if ids:
        out["ids"] = [r["id"] for r in items]
    if facets:
        def without(name):  # records matching every filter except `name`, so a facet shows its alternatives
            return [r for r in allr if all(c(r) for k, c in checks.items() if k != name)]
        f = {}
        f["mine"] = Counter(_my_decision(r, uid, mine_stage) for r in without("mine")
                            if mine_stage == "ta" or r["ta_status"] == "include")
        f["ta"] = Counter(r["ta_status"] for r in without("ta"))
        f["ft"] = Counter(r["ft_status"] for r in without("ft") if r["ft_status"])
        lc = Counter()
        for r in without("label"):
            lc.update(r["labels"] or ["none"])
        f["label"] = {str(k): v for k, v in lc.items()}
        f["year"] = Counter(str(year(r)) for r in without("year") if year(r))
        f["journal"] = Counter((r["journal"] or "").strip() for r in without("journal") if (r["journal"] or "").strip()).most_common(25)
        kc = Counter()
        for r in without("keyword"):
            kc.update({k.lower(): 1 for k in _split_kw(r["keywords"])})
        f["keyword"] = kc.most_common(40)
        f["has_abstract"] = Counter("1" if (r["abstract"] or "").strip() else "0" for r in without("has_abstract"))
        f["has_pdf"] = Counter("1" if r["pdf_name"] else "0" for r in without("has_pdf"))
        pool = [_ref_text(r) for r in without("term")]
        for kind, src in (("terms_include", p.get("highlight_include")), ("terms_exclude", p.get("highlight_exclude"))):
            f[kind] = [(t, sum(1 for x in pool if rx.search(x))) for t in split_terms(src) for rx in [term_regex(t)]]
        out["facets"] = {k: (dict(v) if isinstance(v, Counter) else v) for k, v in f.items()}
    return out


@app.get("/api/projects/{pid}/refs/{rid}")
def get_ref(pid: int, rid: int, user=Depends(current_user)):
    p = membership(pid, user)
    state = project_state(p)
    if rid not in state:
        r = db.row(f"SELECT {LIGHT_COLS} FROM refs WHERE id=? AND project_id=?", (rid, pid))
        if not r:
            raise HTTPException(404, "Record not found")
        return r
    out = public_ref(state[rid], p, user)
    if p["my_role"] == "owner":  # owners see all votes for adjudication, even when blind
        out["all_votes"] = public_ref(state[rid], p | {"blind": 0}, user)["votes"]
    return out


# ======================================================================= stats & agreement
def cohen_kappa(pairs):
    n = len(pairs)
    if n == 0:
        return None
    po = sum(1 for a, b in pairs if a == b) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return None if pe == 1 else round((po - pe) / (1 - pe), 3)


@app.get("/api/projects/{pid}/stats")
def stats(pid: int, user=Depends(current_user)):
    p = membership(pid, user)
    state = project_state(p)
    out = {"ta": Counter(), "ft": Counter(), "reviewers": [], "kappa": []}
    for r in state.values():
        out["ta"][r["ta_status"]] += 1
        if r["ft_status"]:
            out["ft"][r["ft_status"]] += 1
    members = db.rows("SELECT u.id, u.display_name FROM members m JOIN users u ON u.id=m.user_id WHERE m.project_id=?", (pid,))
    per_user = defaultdict(dict)  # stage -> uid -> {rid: cls}
    for r in state.values():
        for s in ("ta", "ft"):
            for v in r["_votes"][s]:
                cls = ("exclude" if v["decision"] == "exclude" else "include") if s == "ta" else v["decision"]
                per_user[(s, v["user_id"])][r["id"]] = cls
    for m in members:
        out["reviewers"].append({"id": m["id"], "name": m["display_name"],
                                 "ta_votes": len(per_user.get(("ta", m["id"]), {})),
                                 "ft_votes": len(per_user.get(("ft", m["id"]), {}))})
    for s in ("ta", "ft"):
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                va, vb = per_user.get((s, a["id"]), {}), per_user.get((s, b["id"]), {})
                common = set(va) & set(vb)
                if len(common) >= 5:
                    pairs = [(va[k], vb[k]) for k in common]
                    out["kappa"].append({"stage": s, "a": a["display_name"], "b": b["display_name"], "n": len(common),
                                         "agreement": round(sum(x == y for x, y in pairs) / len(pairs), 3),
                                         "kappa": cohen_kappa(pairs)})
    out["ta"], out["ft"] = dict(out["ta"]), dict(out["ft"])
    out["duplicates"] = db.row("SELECT COUNT(*) n FROM refs WHERE project_id=? AND duplicate_of IS NOT NULL", (pid,))["n"]
    out["total_imported"] = db.row("SELECT COUNT(*) n FROM refs WHERE project_id=?", (pid,))["n"]
    return out


# ======================================================================= deduplication
@app.get("/api/projects/{pid}/duplicates")
def get_duplicates(pid: int, user=Depends(current_user)):
    membership(pid, user)
    refs = db.rows(f"SELECT {LIGHT_COLS} FROM refs WHERE project_id=? AND duplicate_of IS NULL", (pid,))
    dismissed = {(d["a"], d["b"]) for d in db.rows("SELECT a, b FROM dedup_dismissed WHERE project_id=?", (pid,))}
    pairs = dedup.find_duplicates(refs, dismissed)
    by_id = {r["id"]: r for r in refs}
    for pr in pairs:
        pr["ref_a"], pr["ref_b"] = by_id[pr["a"]], by_id[pr["b"]]
    return {"pairs": pairs, "certain": sum(p["certain"] for p in pairs)}


def _merge(pid: int, keep_id: int, remove_id: int):
    keep = db.row("SELECT * FROM refs WHERE id=? AND project_id=?", (keep_id, pid))
    rem = db.row("SELECT * FROM refs WHERE id=? AND project_id=?", (remove_id, pid))
    if not keep or not rem or keep_id == remove_id:
        raise HTTPException(400, "Invalid pair")
    if keep["duplicate_of"] or rem["duplicate_of"]:
        return False
    # fill gaps in the kept record from the duplicate
    for f in parsers.FIELDS:
        if not keep[f] and rem[f]:
            db.execute(f"UPDATE refs SET {f}=? WHERE id=?", (rem[f], keep_id))
    if len(rem["abstract"] or "") > len(keep["abstract"] or ""):
        db.execute("UPDATE refs SET abstract=? WHERE id=?", (rem["abstract"], keep_id))
    # carry over votes the kept record doesn't have yet
    db.execute("UPDATE OR IGNORE votes SET ref_id=? WHERE ref_id=?", (keep_id, remove_id))
    db.execute("UPDATE refs SET duplicate_of=? WHERE id=?", (keep_id, remove_id))
    return True


class PairIn(BaseModel):
    a: int
    b: int
    keep: Optional[int] = None


@app.post("/api/projects/{pid}/duplicates/merge")
def merge_pair(pid: int, body: PairIn, user=Depends(current_user)):
    membership(pid, user)
    a = db.row("SELECT * FROM refs WHERE id=? AND project_id=?", (body.a, pid))
    b = db.row("SELECT * FROM refs WHERE id=? AND project_id=?", (body.b, pid))
    if not a or not b:
        raise HTTPException(404, "Record not found")
    if body.keep in (body.a, body.b):
        keep, rem = (a, b) if body.keep == body.a else (b, a)
    else:
        keep, rem = dedup.choose_keeper(a, b)
    _merge(pid, keep["id"], rem["id"])
    return {"kept": keep["id"], "removed": rem["id"]}


@app.post("/api/projects/{pid}/duplicates/dismiss")
def dismiss_pair(pid: int, body: PairIn, user=Depends(current_user)):
    membership(pid, user)
    db.execute("INSERT OR IGNORE INTO dedup_dismissed(project_id, a, b) VALUES (?,?,?)",
               (pid, min(body.a, body.b), max(body.a, body.b)))
    return {"ok": True}


@app.post("/api/projects/{pid}/duplicates/auto")
def auto_merge(pid: int, user=Depends(current_user)):
    membership(pid, user)
    merged = 0
    for pr in get_duplicates(pid, user)["pairs"]:
        if not pr["certain"]:
            continue
        a = db.row("SELECT * FROM refs WHERE id=?", (pr["a"],))
        b = db.row("SELECT * FROM refs WHERE id=?", (pr["b"],))
        # follow chains: if one side was already merged in this run, merge into its keeper
        while a["duplicate_of"]:
            a = db.row("SELECT * FROM refs WHERE id=?", (a["duplicate_of"],))
        while b["duplicate_of"]:
            b = db.row("SELECT * FROM refs WHERE id=?", (b["duplicate_of"],))
        if a["id"] == b["id"]:
            continue
        keep, rem = dedup.choose_keeper(a, b)
        if _merge(pid, keep["id"], rem["id"]):
            merged += 1
    return {"merged": merged}


@app.post("/api/projects/{pid}/refs/{rid}/unmerge")
def unmerge(pid: int, rid: int, user=Depends(current_user)):
    membership(pid, user)
    db.execute("UPDATE refs SET duplicate_of=NULL WHERE id=? AND project_id=?", (rid, pid))
    return {"ok": True}


# ======================================================================= screening
def _stable_rand(rid: int, uid: int) -> float:
    return random.Random(rid * 1_000_003 + uid).random()


@app.get("/api/projects/{pid}/screen/next")
def screen_next(pid: int, stage: str = "ta", order: str = "ml", exclude: str = "", user=Depends(current_user)):
    p = membership(pid, user)
    if stage not in ("ta", "ft"):
        raise HTTPException(400, "stage must be ta or ft")
    state = project_state(p)
    req = effective_reviewers(p)
    skip = {int(x) for x in exclude.split(",") if x.strip().isdigit()}
    eligible = [r for r in state.values() if (stage == "ta" or r["ta_status"] == "include")]
    mine = [r for r in eligible if any(v["user_id"] == user["id"] for v in r["_votes"][stage])]
    final_key = "ta_final" if stage == "ta" else "ft_final"
    todo = [r for r in eligible
            if not any(v["user_id"] == user["id"] for v in r["_votes"][stage])
            and len(r["_votes"][stage]) < req and not r[final_key]]
    keys = {
        "ml": lambda r: (-(r["ml_score"] if r["ml_score"] is not None else -1), r["id"]),
        "llm": lambda r: (-(r["llm_score"] if r["llm_score"] is not None else -1), r["id"]),
        "title": lambda r: (r["title"].lower(), r["id"]),
        "year": lambda r: (r["year"] or "9999", r["id"]),
        "random": lambda r: (_stable_rand(r["id"], user["id"]), r["id"]),
    }
    todo.sort(key=keys.get(order, keys["ml"]))
    if order == "stopcheck":  # serve the random stopping-check sample in its drawn order
        sample = json.loads(p.get("stop_sample") or "null")
        pos = {rid: i for i, rid in enumerate(sample["ids"])} if sample else {}
        todo = sorted((r for r in todo if r["id"] in pos), key=lambda r: pos[r["id"]])
    queue = [r for r in todo if r["id"] not in skip] or todo
    nxt = public_ref(queue[0], p, user) if queue else None
    if nxt and stage == "ft":
        nxt["has_fulltext"] = bool(queue[0]["pdf_name"])
    return {"ref": nxt, "eligible": len(eligible), "done_by_me": len(mine), "remaining_for_me": len(todo)}


class VoteIn(BaseModel):
    stage: str = "ta"
    decision: str
    reason: str = ""
    note: str = ""


@app.post("/api/projects/{pid}/refs/{rid}/vote")
def vote(pid: int, rid: int, body: VoteIn, user=Depends(current_user)):
    p = membership(pid, user)
    if body.stage not in ("ta", "ft") or body.decision not in ("include", "exclude", "maybe"):
        raise HTTPException(400, "Invalid stage or decision")
    r = db.row("SELECT id, duplicate_of FROM refs WHERE id=? AND project_id=?", (rid, pid))
    if not r or r["duplicate_of"]:
        raise HTTPException(404, "Record not found (or merged as duplicate)")
    if body.stage == "ft":
        st = project_state(p).get(rid)
        if not st or st["ta_status"] != "include":
            raise HTTPException(400, "Record has not passed title/abstract screening")
        if body.decision == "exclude" and not body.reason.strip():
            raise HTTPException(400, "Full-text exclusions need a reason (used in the PRISMA diagram)")
    db.execute("INSERT INTO votes(ref_id, user_id, stage, decision, reason, note) VALUES (?,?,?,?,?,?) "
               "ON CONFLICT(ref_id, user_id, stage) DO UPDATE SET decision=excluded.decision, reason=excluded.reason, "
               "note=excluded.note, created_at=CURRENT_TIMESTAMP",
               (rid, user["id"], body.stage, body.decision, body.reason.strip(), body.note.strip()))
    return {"ok": True}


@app.delete("/api/projects/{pid}/refs/{rid}/vote")
def unvote(pid: int, rid: int, stage: str = "ta", user=Depends(current_user)):
    membership(pid, user)
    db.execute("DELETE FROM votes WHERE ref_id=? AND user_id=? AND stage=?", (rid, user["id"], stage))
    return {"ok": True}


@app.get("/api/projects/{pid}/screen/history")
def history(pid: int, stage: str = "ta", limit: int = 50, user=Depends(current_user)):
    membership(pid, user)
    return db.rows("SELECT v.ref_id, v.decision, v.reason, v.created_at, r.title FROM votes v JOIN refs r ON r.id=v.ref_id "
                   "WHERE r.project_id=? AND v.user_id=? AND v.stage=? ORDER BY v.created_at DESC, v.id DESC LIMIT ?",
                   (pid, user["id"], stage, limit))


@app.get("/api/projects/{pid}/conflicts")
def conflicts(pid: int, stage: str = "ta", user=Depends(current_user)):
    p = membership(pid, user)
    if p["blind"] and p["my_role"] != "owner":
        raise HTTPException(403, "Blind mode is on — only owners can view conflicts until it is switched off")
    key = "ta_status" if stage == "ta" else "ft_status"
    state = project_state(p)
    unblinded = p | {"blind": 0}
    return [public_ref(r, unblinded, user) for r in state.values() if r[key] == "conflict"]


class ResolveIn(BaseModel):
    stage: str
    decision: Optional[str] = None   # include | exclude | None (clear)
    reason: str = ""


@app.post("/api/projects/{pid}/refs/{rid}/resolve")
def resolve(pid: int, rid: int, body: ResolveIn, user=Depends(current_user)):
    p = membership(pid, user)
    require_owner(p)
    if body.decision not in ("include", "exclude", None):
        raise HTTPException(400, "Decision must be include or exclude")
    if body.stage == "ta":
        db.execute("UPDATE refs SET ta_final=? WHERE id=? AND project_id=?", (body.decision, rid, pid))
    elif body.stage == "ft":
        if body.decision == "exclude" and not body.reason.strip():
            raise HTTPException(400, "Full-text exclusions need a reason")
        db.execute("UPDATE refs SET ft_final=?, ft_final_reason=? WHERE id=? AND project_id=?",
                   (body.decision, body.reason.strip() or None, rid, pid))
    else:
        raise HTTPException(400, "stage must be ta or ft")
    return {"ok": True}


# ======================================================================= AI ranking
@app.get("/api/ai/status")
def ai_status(user=Depends(current_user)):
    return {"llm_available": ai.llm_available(), "model": ai.MODEL}


def project_question_text(p: dict) -> str:
    return methods.framework_text(p, json.loads(p.get("framework") or "{}"))


@app.post("/api/projects/{pid}/rank/ml")
def rank_ml(pid: int, user=Depends(current_user)):
    p = membership(pid, user)
    state = project_state(p)
    labels = {}
    for r in state.values():
        votes = r["_votes"]["ta"]
        if r["ta_status"] in ("include", "exclude"):
            labels[r["id"]] = int(r["ta_status"] == "include")
        elif votes:  # partially screened: use majority of votes so far
            inc = sum(v["decision"] != "exclude" for v in votes)
            labels[r["id"]] = int(inc * 2 >= len(votes))
        if r["ft_status"] in ("include", "exclude"):
            labels[r["id"]] = int(r["ft_status"] == "include")
    criteria = " ".join(filter(None, [p["question"], project_question_text(p), p["criteria_include"], p["highlight_include"]]))
    res = ai.ml_rank(list(state.values()), labels, criteria, cache_key=(str(db.db_path()), pid))
    conn = db.get_conn()
    conn.executemany("UPDATE refs SET ml_score=? WHERE id=?", [(s, rid) for rid, s in res["scores"].items()])
    conn.commit()
    return {"mode": res["mode"], "scored": len(res["scores"]), "labelled": len(labels)}


class LLMRankIn(BaseModel):
    limit: int = 50
    only_unscored: bool = True
    order: str = "ml"


@app.post("/api/projects/{pid}/rank/llm")
def rank_llm(pid: int, body: LLMRankIn, user=Depends(current_user)):
    p = membership(pid, user)
    if not ai.llm_available():
        raise HTTPException(400, "Claude is not configured on the server (set ANTHROPIC_API_KEY)")
    if not (p["criteria_include"] or p["question"]):
        raise HTTPException(400, "Add the review question / inclusion criteria in Settings first")
    state = project_state(p)
    cands = [r for r in state.values() if r["ta_status"] in ("unscreened", "in_progress")]
    if body.only_unscored:
        cands = [r for r in cands if r["llm_score"] is None]
    if body.order == "ml":
        cands.sort(key=lambda r: -(r["ml_score"] or 0))
    cands = cands[: max(1, min(500, body.limit))]
    results = ai.llm_screen_many(p | {"question": (p["question"] or "") + "\n" + project_question_text(p)}, cands)
    ok, errors = 0, []
    for rid, res, err in results:
        if res:
            db.execute("UPDATE refs SET llm_score=?, llm_decision=?, llm_reason=? WHERE id=?",
                       (res["relevance"] / 100, res["decision"], res["reason"], rid))
            ok += 1
        else:
            errors.append({"ref_id": rid, "error": err})
    return {"scored": ok, "errors": errors[:10], "failed": len(errors)}


# ======================================================================= full text PDFs
@app.post("/api/projects/{pid}/refs/{rid}/pdf")
async def upload_pdf(pid: int, rid: int, file: UploadFile = File(...), user=Depends(current_user)):
    membership(pid, user)
    if not db.row("SELECT id FROM refs WHERE id=? AND project_id=?", (rid, pid)):
        raise HTTPException(404, "Record not found")
    data = await file.read()
    if not data.startswith(b"%PDF"):
        raise HTTPException(400, "That file is not a PDF")
    path = pdf_dir() / f"{pid}_{rid}.pdf"
    path.write_bytes(data)
    text = ""
    try:
        from pypdf import PdfReader
        text = "\n".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(data)).pages)
    except Exception:
        pass
    db.execute("UPDATE refs SET pdf_name=?, fulltext=? WHERE id=?", (file.filename, text, rid))
    return {"ok": True, "pages_text_chars": len(text)}


@app.get("/api/projects/{pid}/refs/{rid}/pdf")
def get_pdf(pid: int, rid: int, user=Depends(current_user)):
    membership(pid, user)
    path = pdf_dir() / f"{pid}_{rid}.pdf"
    if not path.exists():
        raise HTTPException(404, "No PDF uploaded")
    return FileResponse(path, media_type="application/pdf", headers={"Content-Disposition": "inline"})


@app.delete("/api/projects/{pid}/refs/{rid}/pdf")
def delete_pdf(pid: int, rid: int, user=Depends(current_user)):
    membership(pid, user)
    path = pdf_dir() / f"{pid}_{rid}.pdf"
    if path.exists():
        path.unlink()
    db.execute("UPDATE refs SET pdf_name=NULL, fulltext=NULL WHERE id=? AND project_id=?", (rid, pid))
    return {"ok": True}


# ======================================================================= risk of bias
def _templates(pid: int) -> dict:
    out = {k: v | {"key": k, "builtin": True} for k, v in rob.BUILTIN.items()}
    for t in db.rows("SELECT * FROM rob_templates WHERE project_id=?", (pid,)):
        d = json.loads(t["definition"])
        out[f"custom:{t['id']}"] = d | {"key": f"custom:{t['id']}", "name": t["name"], "builtin": False}
    return out


@app.get("/api/projects/{pid}/rob/templates")
def rob_templates(pid: int, user=Depends(current_user)):
    membership(pid, user)
    return list(_templates(pid).values())


class TemplateIn(BaseModel):
    name: str
    domains: list          # [{name, hint}]
    judgments: list = ["Low", "Some concerns", "High"]
    overall: list = []


@app.post("/api/projects/{pid}/rob/templates")
def create_template(pid: int, body: TemplateIn, user=Depends(current_user)):
    require_owner(membership(pid, user))
    domains = [{"key": f"d{i + 1}", "name": d.get("name", "").strip(), "hint": d.get("hint", "")}
               for i, d in enumerate(body.domains) if d.get("name", "").strip()]
    if not domains or not body.judgments:
        raise HTTPException(400, "A template needs at least one domain and one judgment option")
    definition = {"domains": domains, "judgments": body.judgments, "overall": body.overall or body.judgments}
    cur = db.execute("INSERT INTO rob_templates(project_id, name, definition) VALUES (?,?,?)",
                     (pid, body.name.strip() or "Custom tool", json.dumps(definition)))
    return {"key": f"custom:{cur.lastrowid}"}


@app.delete("/api/projects/{pid}/rob/templates/{tid}")
def delete_template(pid: int, tid: int, user=Depends(current_user)):
    require_owner(membership(pid, user))
    db.execute("DELETE FROM rob_templates WHERE id=? AND project_id=?", (tid, pid))
    db.execute("DELETE FROM rob_assessments WHERE template=?", (f"custom:{tid}",))
    return {"ok": True}


def _included(p) -> list:
    inc = sorted((r for r in project_state(p).values() if r["ft_status"] == "include"),
                 key=lambda r: (study_label(r), r["id"]))
    counts = Counter(study_label(r) for r in inc)
    seen = Counter()
    for r in inc:  # disambiguate "Smith 2020a", "Smith 2020b"
        base = study_label(r)
        if counts[base] > 1:
            r["_label"] = base + "abcdefghijklmnopqrstuvwxyz"[seen[base]]
            seen[base] += 1
    return inc


@app.get("/api/projects/{pid}/rob")
def rob_overview(pid: int, template: str = "rob2", user=Depends(current_user)):
    p = membership(pid, user)
    tpls = _templates(pid)
    if template not in tpls:
        raise HTTPException(404, "Unknown template")
    inc = _included(p)
    ids = [r["id"] for r in inc]
    assessments = db.rows(f"SELECT a.*, COALESCE(u.display_name, 'Consensus') AS reviewer FROM rob_assessments a "
                          f"LEFT JOIN users u ON u.id=a.user_id WHERE a.template=? AND a.ref_id IN ({','.join('?' * len(ids)) or 'NULL'})",
                          (template, *ids))
    for a in assessments:
        a["answers"] = json.loads(a["answers"])
    if p["blind"] and p["my_role"] != "owner":
        assessments = [a for a in assessments if a["user_id"] in (0, user["id"])]
    return {"template": tpls[template], "studies": [{"id": r["id"], "label": study_label(r), "title": r["title"],
                                                     "has_pdf": bool(r["pdf_name"])} for r in inc],
            "assessments": assessments}


class RobIn(BaseModel):
    template: str
    answers: dict
    overall: str = ""
    consensus: bool = False


@app.put("/api/projects/{pid}/refs/{rid}/rob")
def save_rob(pid: int, rid: int, body: RobIn, user=Depends(current_user)):
    p = membership(pid, user)
    if body.template not in _templates(pid):
        raise HTTPException(404, "Unknown template")
    if body.consensus:
        require_owner(p)
    uid = 0 if body.consensus else user["id"]
    db.execute("INSERT INTO rob_assessments(ref_id, user_id, template, answers, overall) VALUES (?,?,?,?,?) "
               "ON CONFLICT(ref_id, user_id, template) DO UPDATE SET answers=excluded.answers, overall=excluded.overall, "
               "updated_at=CURRENT_TIMESTAMP", (rid, uid, body.template, json.dumps(body.answers), body.overall))
    return {"ok": True}


# ======================================================================= data extraction
class FieldIn(BaseModel):
    name: Optional[str] = None
    ftype: Optional[str] = None
    options: Optional[list] = None
    hint: Optional[str] = None
    position: Optional[int] = None


FTYPES = ("text", "longtext", "number", "select", "boolean")


@app.get("/api/projects/{pid}/fields")
def list_fields(pid: int, user=Depends(current_user)):
    membership(pid, user)
    fs = db.rows("SELECT * FROM extraction_fields WHERE project_id=? ORDER BY position, id", (pid,))
    for f in fs:
        f["options"] = json.loads(f["options"] or "[]")
    return fs


@app.post("/api/projects/{pid}/fields")
def add_field(pid: int, body: FieldIn, user=Depends(current_user)):
    require_owner(membership(pid, user))
    if not (body.name or "").strip():
        raise HTTPException(400, "Field name required")
    ft = body.ftype if body.ftype in FTYPES else "text"
    pos = db.row("SELECT COALESCE(MAX(position), 0) + 1 AS n FROM extraction_fields WHERE project_id=?", (pid,))["n"]
    cur = db.execute("INSERT INTO extraction_fields(project_id, name, ftype, options, hint, position) VALUES (?,?,?,?,?,?)",
                     (pid, body.name.strip(), ft, json.dumps(body.options or []), body.hint or "", pos))
    return {"id": cur.lastrowid}


@app.patch("/api/projects/{pid}/fields/{fid}")
def edit_field(pid: int, fid: int, body: FieldIn, user=Depends(current_user)):
    require_owner(membership(pid, user))
    data = body.model_dump(exclude_none=True)
    if "options" in data:
        data["options"] = json.dumps(data["options"])
    if "ftype" in data and data["ftype"] not in FTYPES:
        raise HTTPException(400, "Bad field type")
    for k, v in data.items():
        db.execute(f"UPDATE extraction_fields SET {k}=? WHERE id=? AND project_id=?", (v, fid, pid))
    return {"ok": True}


@app.delete("/api/projects/{pid}/fields/{fid}")
def delete_field(pid: int, fid: int, user=Depends(current_user)):
    require_owner(membership(pid, user))
    db.execute("DELETE FROM extraction_fields WHERE id=? AND project_id=?", (fid, pid))
    return {"ok": True}


TEMPLATE_FIELDS = [
    ("Country", "text", [], ""), ("Study design", "select", ["RCT", "Cluster RCT", "Cohort", "Case-control", "Cross-sectional", "Qualitative", "Other"], ""),
    ("Setting", "text", [], ""), ("Sample size (total N)", "number", [], "Number randomised / enrolled"),
    ("Population", "longtext", [], "Inclusion criteria, age, sex"), ("Intervention", "longtext", [], ""),
    ("Comparator", "longtext", [], ""), ("Primary outcome", "text", [], ""),
    ("Follow-up duration", "text", [], ""), ("Key results", "longtext", [], "Effect estimates with 95% CI"),
    ("Funding source", "text", [], ""), ("Conflicts of interest declared", "boolean", [], ""),
]


@app.post("/api/projects/{pid}/fields/template")
def add_template_fields(pid: int, user=Depends(current_user)):
    require_owner(membership(pid, user))
    p = membership(pid, user)
    tpl = methods.EXTRACTION_TEMPLATES.get(p.get("review_type"), methods.EXTRACTION_TEMPLATES["default"])
    have = {f["name"] for f in db.rows("SELECT name FROM extraction_fields WHERE project_id=?", (pid,))}
    added = 0
    for name, ft, opts, hint in tpl:
        if name not in have:
            add_field(pid, FieldIn(name=name, ftype=ft, options=opts, hint=hint), user)
            added += 1
    return {"added": added}


def study_label(r: dict) -> str:
    if r.get("_label"):
        return r["_label"]
    first = (r.get("authors") or "").split(";")[0].strip()
    surname = first.split(",")[0] if "," in first else (first.split(" ")[-1] if first else "Anon")
    return f"{surname} {r.get('year') or 'n.d.'}"


@app.get("/api/projects/{pid}/extraction")
def extraction_overview(pid: int, user=Depends(current_user)):
    p = membership(pid, user)
    inc = _included(p)
    ids = [r["id"] for r in inc]
    entries = db.rows(f"SELECT e.*, COALESCE(u.display_name, 'Consensus') AS reviewer FROM extractions e "
                      f"LEFT JOIN users u ON u.id=e.user_id WHERE e.ref_id IN ({','.join('?' * len(ids)) or 'NULL'})", tuple(ids))
    for e in entries:
        e["data"] = json.loads(e["data"])
    if p["blind"] and p["my_role"] != "owner":
        entries = [e for e in entries if e["user_id"] in (0, user["id"])]
    return {"fields": list_fields(pid, user),
            "studies": [{"id": r["id"], "label": study_label(r), "title": r["title"], "doi": r["doi"],
                         "has_pdf": bool(r["pdf_name"])} for r in inc],
            "entries": entries}


class ExtractionIn(BaseModel):
    data: dict
    consensus: bool = False


@app.put("/api/projects/{pid}/refs/{rid}/extraction")
def save_extraction(pid: int, rid: int, body: ExtractionIn, user=Depends(current_user)):
    p = membership(pid, user)
    if body.consensus:
        require_owner(p)
    uid = 0 if body.consensus else user["id"]
    db.execute("INSERT INTO extractions(ref_id, user_id, data) VALUES (?,?,?) ON CONFLICT(ref_id, user_id) "
               "DO UPDATE SET data=excluded.data, updated_at=CURRENT_TIMESTAMP", (rid, uid, json.dumps(body.data)))
    return {"ok": True}


@app.post("/api/projects/{pid}/refs/{rid}/extraction/ai")
def ai_extract(pid: int, rid: int, user=Depends(current_user)):
    from . import api2
    p = membership(pid, user)
    if not ai.llm_available():
        raise HTTPException(400, "Claude is not set up: add an Anthropic API key in Settings")
    try:
        out = api2.ai_extract_one(p, rid)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(502, f"AI extraction failed: {e}")
    return {"suggestions": out["data"], "source": out["source"]}


# ======================================================================= PRISMA
@app.get("/api/projects/{pid}/prisma")
def prisma(pid: int, user=Depends(current_user)):
    p = membership(pid, user)
    imports = db.rows("SELECT * FROM imports WHERE project_id=? ORDER BY id", (pid,))
    sources = defaultdict(lambda: defaultdict(int))
    for i in imports:
        sources[i["source_type"]][i["source_name"]] += i["record_count"]
    manual = db.row("SELECT COUNT(*) n FROM refs WHERE project_id=? AND import_id IS NULL", (pid,))["n"]
    state = project_state(p)
    dups = db.row("SELECT COUNT(*) n FROM refs WHERE project_id=? AND duplicate_of IS NOT NULL", (pid,))["n"]
    ta = Counter(r["ta_status"] for r in state.values())
    ft_rows = [r for r in state.values() if r["ta_status"] == "include"]
    ft = Counter(r["ft_status"] for r in ft_rows)
    ft_ex = Counter(ft_exclusion_reason(r) for r in ft_rows if r["ft_status"] == "exclude")
    not_retrieved = ft_ex.pop(NOT_RETRIEVED, 0)
    extra = json.loads(p["prisma_extra"] or "{}")
    return {
        "databases": [{"name": k, "n": v} for k, v in sources["database"].items()],
        "registers": [{"name": k, "n": v} for k, v in sources["register"].items()],
        "other_sources": [{"name": k, "n": v} for k, v in sources["other"].items()] + ([{"name": "Manual", "n": manual}] if manual else []),
        "identified": sum(i["record_count"] for i in imports) + manual,
        "duplicates_removed": dups,
        "screened": len(state),
        "ta_excluded": ta.get("exclude", 0),
        "ta_pending": ta.get("unscreened", 0) + ta.get("in_progress", 0) + ta.get("conflict", 0),
        "sought": len(ft_rows),
        "not_retrieved": not_retrieved,
        "assessed": len(ft_rows) - not_retrieved,
        "ft_excluded": [{"reason": k, "n": v} for k, v in ft_ex.most_common()],
        "ft_pending": ft.get("unscreened", 0) + ft.get("in_progress", 0) + ft.get("conflict", 0),
        "included": ft.get("include", 0),
        "extra": extra,
        "reporting": methods.review_type(p.get("review_type"))["reporting"],
        "unit": methods.review_type(p.get("review_type"))["unit"],
    }


# ======================================================================= export
def _screening_rows(p, user):
    state = project_state(p)
    members = {m["id"]: m["display_name"] for m in db.rows(
        "SELECT u.id, u.display_name FROM members m JOIN users u ON u.id=m.user_id WHERE m.project_id=?", (p["id"],))}
    header = ["id", "study", "title", "authors", "year", "journal", "doi", "pmid", "ta_status", "ft_status",
              "ft_exclusion_reason", "ml_score", "ai_score", "ai_suggestion", "ai_reason", "labels"]
    lab_names = {l["id"]: l["name"] for l in db.rows("SELECT id, name FROM labels WHERE project_id=?", (p["id"],))}
    labs = ref_labels(p["id"])
    for uid, name in members.items():
        header += [f"TA: {name}", f"FT: {name}", f"FT reason: {name}"]
    out = [header]
    for r in sorted(state.values(), key=lambda x: x["id"]):
        row = [r["id"], study_label(r), r["title"], r["authors"], r["year"], r["journal"], r["doi"], r["pmid"],
               r["ta_status"], r["ft_status"] or "", ft_exclusion_reason(r) if r["ft_status"] == "exclude" else "",
               round(r["ml_score"], 4) if r["ml_score"] is not None else "",
               round(r["llm_score"] * 100) if r["llm_score"] is not None else "", r["llm_decision"] or "", r["llm_reason"] or "",
               "; ".join(lab_names[i] for i in labs.get(r["id"], []) if i in lab_names)]
        for uid in members:
            ta = next((v for v in r["_votes"]["ta"] if v["user_id"] == uid), None)
            ftv = next((v for v in r["_votes"]["ft"] if v["user_id"] == uid), None)
            row += [ta["decision"] if ta else "", ftv["decision"] if ftv else "", ftv["reason"] if ftv else ""]
        out.append(row)
    return out


def _extraction_rows(p, user, consensus_only=False):
    ov = extraction_overview(p["id"], user)
    fields = ov["fields"]
    studies = {s["id"]: s for s in ov["studies"]}
    header = ["study", "title", "doi", "reviewer"] + [f["name"] for f in fields]
    out = [header]
    entries = sorted(ov["entries"], key=lambda e: (studies[e["ref_id"]]["label"], e["user_id"] != 0, e["reviewer"]))
    seen = set()
    for e in entries:
        if consensus_only and e["user_id"] != 0:
            continue
        s = studies[e["ref_id"]]
        seen.add(e["ref_id"])
        out.append([s["label"], s["title"], s["doi"], e["reviewer"]] + [e["data"].get(str(f["id"]), "") for f in fields])
    if not consensus_only:  # Claude's values, kept separate from reviewers' and labelled as such
        for a in db.rows("SELECT ref_id, data, source FROM ai_extractions WHERE project_id=?", (p["id"],)):
            if a["ref_id"] in studies:
                d, s = json.loads(a["data"]), studies[a["ref_id"]]
                seen.add(a["ref_id"])
                out.append([s["label"], s["title"], s["doi"], f"Claude (AI, unverified; {a['source']})"]
                           + [(d.get(str(f["id"])) or {}).get("value", "") for f in fields])
    for sid, s in studies.items():  # included studies not yet extracted
        if sid not in seen:
            out.append([s["label"], s["title"], s["doi"], ""] + [""] * len(fields))
    return out


def _rob_rows(p, user):
    out = [["tool", "study", "reviewer", "domain", "judgment", "support", "overall"]]
    for key, tpl in _templates(p["id"]).items():
        ov = rob_overview(p["id"], key, user)
        labels = {s["id"]: s["label"] for s in ov["studies"]}
        for a in ov["assessments"]:
            for d in tpl["domains"]:
                ans = a["answers"].get(d["key"], {})
                out.append([tpl["name"], labels.get(a["ref_id"], a["ref_id"]), a["reviewer"], d["name"],
                            ans.get("judgment", ""), ans.get("support", ""), a["overall"]])
    return out


def _prisma_rows(p, user):
    pr = prisma(p["id"], user)
    out = [["PRISMA 2020 item", "n"]]
    for s in pr["databases"]:
        out.append([f"Records identified — database: {s['name']}", s["n"]])
    for s in pr["registers"]:
        out.append([f"Records identified — register: {s['name']}", s["n"]])
    for s in pr["other_sources"]:
        out.append([f"Records identified — other: {s['name']}", s["n"]])
    out += [["Records identified (total)", pr["identified"]], ["Duplicate records removed", pr["duplicates_removed"]],
            ["Records screened", pr["screened"]], ["Records excluded (title/abstract)", pr["ta_excluded"]],
            ["Records awaiting title/abstract decision", pr["ta_pending"]],
            ["Reports sought for retrieval", pr["sought"]], ["Reports not retrieved", pr["not_retrieved"]],
            ["Reports assessed for eligibility", pr["assessed"]]]
    for e in pr["ft_excluded"]:
        out.append([f"Reports excluded — {e['reason']}", e["n"]])
    out += [["Reports awaiting full-text decision", pr["ft_pending"]], ["Studies included in review", pr["included"]]]
    return out


def _csv_response(rows, name):
    buf = io.StringIO()
    csv.writer(buf).writerows(rows)
    return Response("﻿" + buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})


def _xlsx_response(sheets: dict, name):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    wb.remove(wb.active)
    for title, rows in sheets.items():
        ws = wb.create_sheet(title[:31])
        for r in rows:
            ws.append([("" if v is None else v) for v in r])
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="2F4A6D")
            c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "A2"
        for i, col in enumerate(ws.columns, 1):
            width = max((len(str(c.value or "")) for c in list(col)[:200]), default=8)
            ws.column_dimensions[get_column_letter(i)].width = max(8, min(60, width + 2))
        if ws.max_row > 1:
            ws.auto_filter.ref = ws.dimensions
    buf = io.BytesIO()
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}.xlsx"'})


@app.get("/api/projects/{pid}/export/{what}")
def export(pid: int, what: str, fmt: str = "csv", consensus_only: bool = False, user=Depends(current_user)):
    p = membership(pid, user)
    safe = "".join(c if c.isalnum() else "_" for c in p["name"])[:40] or "review"
    if what == "included.ris":
        return Response(parsers.to_ris(_included(p)), media_type="application/x-research-info-systems",
                        headers={"Content-Disposition": f'attachment; filename="{safe}_included.ris"'})
    from . import api2

    def reporting_rows():
        r = api2.reporting(pid, user)
        return [[r["checklist"] + " item", "Section", "Topic", "Status", "Reported on page / section"]] + \
            [[i["item"], i["section"], i["topic"], {"done": "Yes", "partial": "Partly", "na": "Not applicable"}.get(i["status"], ""), i["location"]]
             for i in r["items"]]

    builders = {"screening": lambda: _screening_rows(p, user),
                "extraction": lambda: _extraction_rows(p, user, consensus_only),
                "rob": lambda: _rob_rows(p, user), "prisma": lambda: _prisma_rows(p, user),
                "grade": lambda: api2.grade_rows(pid, user), "meta": lambda: api2.ma_rows_export(pid, user),
                "reporting": reporting_rows}
    if what == "workbook":
        mods = methods.review_type(p.get("review_type"))["modules"]
        chart = "Data charting" if p.get("review_type") == "scoping_review" else "Data extraction"
        sheets = {methods.review_type(p.get("review_type"))["reporting"].replace("PRISMA-ScR", "PRISMA-ScR flow"): _prisma_rows(p, user),
                  "Screening": _screening_rows(p, user), chart: _extraction_rows(p, user, consensus_only)}
        if mods["rob"] != "off":
            sheets["Risk of bias"] = _rob_rows(p, user)
        if mods["meta"] != "off":
            sheets["Meta-analysis"] = api2.ma_rows_export(pid, user)
        if mods["grade"] != "off":
            sheets["GRADE SoF"] = api2.grade_rows(pid, user)
        sheets["Reporting checklist"] = reporting_rows()
        return _xlsx_response(sheets, f"{safe}_review")
    if what not in builders:
        raise HTTPException(404, "Unknown export")
    rows = builders[what]()
    if fmt == "xlsx":
        return _xlsx_response({what.capitalize(): rows}, f"{safe}_{what}")
    return _csv_response(rows, f"{safe}_{what}")


# ======================================================================= frontend
@app.get("/", response_class=HTMLResponse)
def index():
    return (STATIC / "index.html").read_text()


# extra routers (methods, synthesis, search, desktop) are defined in separate modules
from .api2 import router as _router2  # noqa: E402

app.include_router(_router2)
