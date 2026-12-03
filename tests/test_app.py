import io

import pytest
from fastapi.testclient import TestClient

RIS = """TY  - JOUR
AU  - Smith, John
AU  - Doe, Jane
TI  - Exercise therapy for chronic low back pain: a randomised controlled trial
AB  - We randomised 200 adults with chronic low back pain to exercise therapy or usual care.
PY  - 2020
JO  - Spine Journal
DO  - https://doi.org/10.1000/ABC123
KW  - exercise
KW  - back pain
ER  -

TY  - JOUR
AU  - Brown, A
TI  - Diet and cardiovascular outcomes in older adults
AB  - Cohort study of dietary patterns and heart disease in 5000 older adults.
PY  - 2019
JO  - Heart
ER  -
"""

BIB = """@article{smith2020,
  author = {Smith, John and Doe, Jane},
  title = {Exercise Therapy for Chronic Low-Back Pain: A Randomised Controlled Trial},
  journal = {Spine Journal},
  year = {2020},
  doi = {10.1000/abc123}
}
@article{lee2021,
  author = {Lee, K.},
  title = {{Yoga} versus physiotherapy for chronic low back pain},
  abstract = {Randomised trial comparing yoga with physiotherapy in 120 adults with back pain.},
  journal = {Pain},
  year = {2021}
}
@article{lee2021dup,
  author = {Lee, K.},
  title = {Yoga versus physiotherapy for chronic low back pain.},
  journal = {Pain Med},
  year = {2021}
}
"""

NBIB = """PMID- 12345678
TI  - Mindfulness for anxiety in students: a pilot study of a brief
      online intervention.
AB  - Pilot study of 40 university students.
FAU - Garcia, Maria
DP  - 2018 Mar
JT  - Journal of Anxiety
LID - 10.2000/xyz [doi]

PMID- 87654321
TI  - Acupuncture for low back pain: systematic review.
FAU - Wong, Li
DP  - 2017
JT  - Pain Reviews
"""


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DQUEST_DB", str(tmp_path / "t.db"))
    from dquest.main import app
    return TestClient(app)


def auth(client, name):
    r = client.post("/api/register", json={"username": name, "password": "secret123", "display_name": name.title()})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def upload(client, h, pid, name, text, source):
    r = client.post(f"/api/projects/{pid}/import", headers=h,
                    files={"file": (name, io.BytesIO(text.encode()), "text/plain")},
                    data={"source_name": source, "source_type": "database"})
    assert r.status_code == 200, r.text
    return r.json()


def test_parsers():
    from dquest import parsers
    ris = parsers.parse_ris(RIS)
    assert len(ris) == 2 and ris[0]["doi"] == "10.1000/abc123" and ris[0]["authors"] == "Smith, John; Doe, Jane"
    assert ris[0]["keywords"] == "exercise; back pain"
    bib = parsers.parse_bibtex(BIB)
    assert len(bib) == 3 and bib[1]["title"].startswith("Yoga versus") and "Randomised" in bib[1]["abstract"]
    med = parsers.parse_medline(NBIB)
    assert len(med) == 2 and med[0]["doi"] == "10.2000/xyz" and med[0]["year"] == "2018"
    assert "brief online intervention" in med[0]["title"]
    csvt = "Title,Authors,Year,DOI,Abstract\nA study of things,X Y; Z W,2001,10.1/q,Some abstract\n"
    c = parsers.parse_csv(csvt)
    assert c[0]["authors"] == "X Y; Z W" and c[0]["doi"] == "10.1/q"
    assert parsers.parse_ris(parsers.to_ris(ris))[0]["title"] == ris[0]["title"]


def test_full_workflow(client):
    owner, rev = auth(client, "alice"), auth(client, "bob")
    pid = client.post("/api/projects", headers=owner, json={
        "name": "Back pain review", "question": "Exercise for chronic low back pain",
        "criteria_include": "randomised trial adults chronic low back pain exercise yoga"}).json()["id"]
    assert client.post(f"/api/projects/{pid}/members", headers=owner, json={"username": "bob"}).status_code == 200

    assert upload(client, owner, pid, "pubmed.ris", RIS, "PubMed")["count"] == 2
    assert upload(client, owner, pid, "embase.bib", BIB, "Embase")["count"] == 3
    assert upload(client, owner, pid, "x.nbib", NBIB, "MEDLINE")["count"] == 2

    # --- dedup
    d = client.get(f"/api/projects/{pid}/duplicates", headers=owner).json()
    reasons = {p["reason"] for p in d["pairs"]}
    assert "Same DOI" in reasons and "Similar title" in reasons
    assert client.post(f"/api/projects/{pid}/duplicates/auto", headers=owner).json()["merged"] == 2
    refs = client.get(f"/api/projects/{pid}/refs", headers=owner).json()
    assert refs["total"] == 5
    yoga = next(r for r in refs["items"] if r["title"].startswith("Yoga"))
    assert "Randomised trial" in yoga["abstract"]  # kept the richer record

    # --- ML ranking before any votes uses criteria similarity
    m = client.post(f"/api/projects/{pid}/rank/ml", headers=owner).json()
    assert "criteria" in m["mode"]

    # --- dual blind screening
    def screen_all(h, decide):
        n = 0
        while True:
            nx = client.get(f"/api/projects/{pid}/screen/next?stage=ta", headers=h).json()
            if not nx["ref"]:
                return n
            r = nx["ref"]
            assert all(v["user_id"] == nx["ref"]["votes"]["ta"][0]["user_id"] for v in r["votes"]["ta"]) if r["votes"]["ta"] else True
            client.post(f"/api/projects/{pid}/refs/{r['id']}/vote", headers=h,
                        json={"stage": "ta", "decision": decide(r)})
            n += 1

    back = lambda r: "include" if "back pain" in r["title"].lower() and "systematic" not in r["title"].lower() else "exclude"
    assert screen_all(owner, back) == 5
    # bob disagrees on the yoga paper
    assert screen_all(rob := rev, lambda r: "exclude" if r["title"].startswith("Yoga") else back(r)) == 5

    # blind: bob can't see alice's votes, and can't open conflicts
    detail = client.get(f"/api/projects/{pid}/refs/{yoga['id']}", headers=rob).json()
    assert len(detail["votes"]["ta"]) == 1
    assert client.get(f"/api/projects/{pid}/conflicts?stage=ta", headers=rob).status_code == 403
    conf = client.get(f"/api/projects/{pid}/conflicts?stage=ta", headers=owner).json()
    assert [c["id"] for c in conf] == [yoga["id"]] and len(conf[0]["votes"]["ta"]) == 2
    assert client.post(f"/api/projects/{pid}/refs/{yoga['id']}/resolve", headers=rob,
                       json={"stage": "ta", "decision": "include"}).status_code == 403
    client.post(f"/api/projects/{pid}/refs/{yoga['id']}/resolve", headers=owner, json={"stage": "ta", "decision": "include"})

    st = client.get(f"/api/projects/{pid}/stats", headers=owner).json()
    assert st["ta"] == {"include": 2, "exclude": 3}
    assert st["kappa"][0]["n"] == 5

    # --- ML ranking now learns
    assert "active learning" in client.post(f"/api/projects/{pid}/rank/ml", headers=owner).json()["mode"]

    # --- full text: exclusion needs reason
    ft_ids = []
    for h in (owner, rob):
        while True:
            nx = client.get(f"/api/projects/{pid}/screen/next?stage=ft", headers=h).json()
            if not nx["ref"]:
                break
            r = nx["ref"]
            ft_ids.append(r["id"])
            if r["title"].startswith("Yoga"):
                bad = client.post(f"/api/projects/{pid}/refs/{r['id']}/vote", headers=h, json={"stage": "ft", "decision": "exclude"})
                assert bad.status_code == 400
                client.post(f"/api/projects/{pid}/refs/{r['id']}/vote", headers=h,
                            json={"stage": "ft", "decision": "exclude", "reason": "Wrong comparator"})
            else:
                client.post(f"/api/projects/{pid}/refs/{r['id']}/vote", headers=h, json={"stage": "ft", "decision": "include"})
    assert len(ft_ids) == 4

    # --- PDF upload
    exercise = next(r for r in refs["items"] if r["title"].startswith("Exercise"))
    pdf = _tiny_pdf()
    up = client.post(f"/api/projects/{pid}/refs/{exercise['id']}/pdf", headers=owner, files={"file": ("p.pdf", pdf, "application/pdf")})
    assert up.status_code == 200
    tok = owner["Authorization"][7:]
    assert client.get(f"/api/projects/{pid}/refs/{exercise['id']}/pdf?token={tok}").content.startswith(b"%PDF")

    # --- PRISMA
    pr = client.get(f"/api/projects/{pid}/prisma", headers=owner).json()
    assert pr["identified"] == 7 and pr["duplicates_removed"] == 2 and pr["screened"] == 5
    assert pr["ta_excluded"] == 3 and pr["sought"] == 2 and pr["included"] == 1
    assert pr["ft_excluded"] == [{"reason": "Wrong comparator", "n": 1}]

    # --- RoB
    rb = client.get(f"/api/projects/{pid}/rob?template=rob2", headers=owner).json()
    assert [s["id"] for s in rb["studies"]] == [exercise["id"]]
    client.put(f"/api/projects/{pid}/refs/{exercise['id']}/rob", headers=owner,
               json={"template": "rob2", "answers": {"d1": {"judgment": "Low", "support": "Computer randomised"}}, "overall": "Low"})
    t = client.post(f"/api/projects/{pid}/rob/templates", headers=owner,
                    json={"name": "My tool", "domains": [{"name": "Blinding"}], "judgments": ["Yes", "No"]}).json()
    assert t["key"].startswith("custom:")

    # --- extraction
    client.post(f"/api/projects/{pid}/fields/template", headers=owner)
    fields = client.get(f"/api/projects/{pid}/fields", headers=owner).json()
    n_field = next(f for f in fields if f["name"].startswith("Sample size"))
    client.put(f"/api/projects/{pid}/refs/{exercise['id']}/extraction", headers=owner, json={"data": {str(n_field["id"]): "200"}})
    client.put(f"/api/projects/{pid}/refs/{exercise['id']}/extraction", headers=owner,
               json={"data": {str(n_field["id"]): "200"}, "consensus": True})
    csvr = client.get(f"/api/projects/{pid}/export/extraction?fmt=csv", headers=owner)
    assert "Sample size (total N)" in csvr.text and "Consensus" in csvr.text and "Smith 2020" in csvr.text
    x = client.get(f"/api/projects/{pid}/export/workbook", headers=owner)
    assert x.status_code == 200 and x.content[:2] == b"PK"
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(x.content))
    assert wb.sheetnames == ["PRISMA 2020", "Screening", "Data extraction", "Risk of bias", "Meta-analysis", "GRADE SoF", "Reporting checklist"]
    assert "TY  - JOUR" in client.get(f"/api/projects/{pid}/export/included.ris", headers=owner).text


def test_ft_only_after_ta_include(client):
    h = auth(client, "solo")
    pid = client.post("/api/projects", headers=h, json={"name": "Solo", "reviewers_required": 1}).json()["id"]
    upload(client, h, pid, "a.ris", RIS, "DB")
    rid = client.get(f"/api/projects/{pid}/refs", headers=h).json()["items"][0]["id"]
    assert client.post(f"/api/projects/{pid}/refs/{rid}/vote", headers=h, json={"stage": "ft", "decision": "include"}).status_code == 400
    client.post(f"/api/projects/{pid}/refs/{rid}/vote", headers=h, json={"stage": "ta", "decision": "maybe"})
    r = client.get(f"/api/projects/{pid}/refs/{rid}", headers=h).json()
    assert r["ta_status"] == "include" and r["ft_status"] == "unscreened"


def _tiny_pdf() -> bytes:
    from pypdf import PdfWriter
    w = PdfWriter()
    w.add_blank_page(200, 200)
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


def test_llm_paths_with_stub(client, monkeypatch):
    """Exercise Claude scoring + extraction plumbing with a stubbed SDK client (no network)."""
    import json as _json
    from types import SimpleNamespace as NS
    from dquest import ai

    calls = []

    class Msgs:
        def create(self, **kw):
            calls.append(kw)
            props = kw["output_config"]["format"]["schema"]["properties"]
            if "relevance" in props:
                out = {"relevance": 80, "decision": "include", "reason": "RCT in chronic LBP"}
            else:
                out = {k: {"value": "200", "evidence": "n=200"} for k in props}
            return NS(stop_reason="end_turn", content=[NS(type="text", text=_json.dumps(out))])

    monkeypatch.setattr(ai, "_client", NS(beta=NS(messages=Msgs())))
    monkeypatch.setenv("DQUEST_LLM_ENABLED", "1")
    h = auth(client, "carol")
    pid = client.post("/api/projects", headers=h, json={"name": "L", "criteria_include": "RCTs", "reviewers_required": 1}).json()["id"]
    upload(client, h, pid, "a.ris", RIS, "DB")
    r = client.post(f"/api/projects/{pid}/rank/llm", headers=h, json={"limit": 5}).json()
    assert r == {"scored": 2, "errors": [], "failed": 0}
    assert calls[0]["model"] == ai.MODEL and calls[0]["fallbacks"] == "default"
    items = client.get(f"/api/projects/{pid}/refs?sort=llm", headers=h).json()["items"]
    assert items[0]["llm_score"] == 0.8 and items[0]["llm_decision"] == "include"
    rid = items[0]["id"]
    client.post(f"/api/projects/{pid}/fields", headers=h, json={"name": "Sample size", "ftype": "number"})
    sug = client.post(f"/api/projects/{pid}/refs/{rid}/extraction/ai", headers=h).json()
    assert list(sug["suggestions"].values())[0]["value"] == "200" and sug["source"] == "abstract"
