"""Online literature sources: PubMed (NCBI E-utilities), OpenAlex, and open-access PDF retrieval.

No API keys are needed. If the user saves a contact email in Settings it is sent as NCBI's `email`
parameter and OpenAlex's `mailto` (their "polite pool"), and enables Unpaywall lookups, which
require one. Nothing personal is sent otherwise.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from . import parsers

UA = "DQuestReview/1.0 (systematic review software)"
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
OPENALEX = "https://api.openalex.org"


class SourceError(RuntimeError):
    pass


def _get(url, params=None, timeout=60, raw=False):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
                return data if raw else data.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
            raise SourceError(f"{urllib.parse.urlparse(url).netloc} returned HTTP {e.code}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise SourceError(f"Could not reach {urllib.parse.urlparse(url).netloc}: {last}")


# ------------------------------------------------------------------ PubMed
def pubmed_count(query: str, email: str = "") -> dict:
    d = json.loads(_get(f"{EUTILS}/esearch.fcgi", {"db": "pubmed", "term": query, "retmode": "json", "retmax": 0,
                                                    "tool": "DQuestReview", "email": email}))
    es = d.get("esearchresult", {})
    if "ERROR" in es:
        raise SourceError(es["ERROR"])
    return {"count": int(es.get("count", 0)), "translation": es.get("querytranslation", "")}


def pubmed_fetch(query: str, max_records: int = 10000, email: str = "") -> list:
    d = json.loads(_get(f"{EUTILS}/esearch.fcgi", {"db": "pubmed", "term": query, "retmode": "json", "retmax": 0,
                                                    "usehistory": "y", "tool": "DQuestReview", "email": email}))
    es = d["esearchresult"]
    total = min(int(es.get("count", 0)), max_records)
    recs = []
    for start in range(0, total, 500):
        text = _get(f"{EUTILS}/efetch.fcgi", {"db": "pubmed", "query_key": es["querykey"], "WebEnv": es["webenv"],
                                              "retstart": start, "retmax": min(500, total - start), "rettype": "medline",
                                              "retmode": "text", "tool": "DQuestReview", "email": email}, timeout=120)
        recs += parsers.parse_medline(text)
        time.sleep(0.35)  # NCBI: max 3 requests/second without an API key
    return recs[:total]


# ------------------------------------------------------------------ OpenAlex
def _abstract(inv):
    if not inv:
        return ""
    pos = {}
    for word, idxs in inv.items():
        for i in idxs:
            pos[i] = word
    return " ".join(pos[i] for i in sorted(pos))


def openalex_record(w: dict) -> dict:
    rec = {k: "" for k in parsers.FIELDS}
    rec["title"] = w.get("display_name") or w.get("title") or ""
    rec["abstract"] = _abstract(w.get("abstract_inverted_index"))
    rec["authors"] = "; ".join(a.get("author", {}).get("display_name", "") for a in w.get("authorships") or [])
    rec["year"] = str(w.get("publication_year") or "")
    src = ((w.get("primary_location") or {}).get("source") or {})
    rec["journal"] = src.get("display_name") or ""
    bib = w.get("biblio") or {}
    rec["volume"], rec["issue"] = bib.get("volume") or "", bib.get("issue") or ""
    if bib.get("first_page"):
        rec["pages"] = bib["first_page"] + (f"-{bib['last_page']}" if bib.get("last_page") else "")
    rec["doi"] = parsers.clean_doi(w.get("doi") or "")
    pmid = (w.get("ids") or {}).get("pmid") or ""
    rec["pmid"] = pmid.rstrip("/").split("/")[-1] if pmid else ""
    rec["url"] = (w.get("primary_location") or {}).get("landing_page_url") or w.get("id") or ""
    rec["keywords"] = "; ".join(k.get("display_name", "") for k in w.get("keywords") or [])
    return {k: re.sub(r"\s+", " ", v or "").strip() for k, v in rec.items()}


def _openalex_params(query: str, email: str):
    q = query.strip()
    # Accept either plain search text or an OpenAlex filter expression (e.g. "title_and_abstract.search:...,publication_year:>2015")
    if re.match(r"^[a-z_.]+:", q):
        return {"filter": q, "mailto": email}
    return {"search": q, "mailto": email}


def openalex_count(query: str, email: str = "", api_key: str = "") -> dict:
    d = json.loads(_get(f"{OPENALEX}/works", _openalex_params(query, email) | {"per-page": 1, "select": "id", "api_key": api_key}))
    return {"count": int(d["meta"]["count"])}


SELECT = "id,doi,display_name,publication_year,ids,authorships,primary_location,biblio,keywords,abstract_inverted_index"


def openalex_fetch(query: str, max_records: int = 10000, email: str = "", api_key: str = "") -> list:
    """Page-number paging needs no key but OpenAlex caps it at 10,000 results; with a (free) API key,
    cursor paging lifts that limit."""
    recs = []
    base = _openalex_params(query, email) | {"per-page": 200, "select": SELECT, "api_key": api_key}
    if api_key:
        cursor = "*"
        while cursor and len(recs) < max_records:
            d = json.loads(_get(f"{OPENALEX}/works", base | {"cursor": cursor}))
            recs += [openalex_record(w) for w in d.get("results", [])]
            cursor = d["meta"].get("next_cursor") if d.get("results") else None
    else:
        max_records = min(max_records, 10000)
        page = 1
        while len(recs) < max_records:
            d = json.loads(_get(f"{OPENALEX}/works", base | {"page": page}))
            recs += [openalex_record(w) for w in d.get("results", [])]
            if len(d.get("results", [])) < 200:
                break
            page += 1
    return recs[:max_records]


# ------------------------------------------------------------------ open-access PDFs
def oa_pdf_candidates(doi: str, email: str = "") -> dict:
    """Return {'pdf_urls': [...], 'landing': url} from OpenAlex (and Unpaywall if an email is set)."""
    urls, landing = [], f"https://doi.org/{doi}"
    try:
        w = json.loads(_get(f"{OPENALEX}/works/https://doi.org/{urllib.parse.quote(doi)}",
                            {"mailto": email, "select": "best_oa_location,locations,open_access"}))
        best = w.get("best_oa_location") or {}
        if best.get("pdf_url"):
            urls.append(best["pdf_url"])
        landing = best.get("landing_page_url") or landing
        for loc in w.get("locations") or []:
            if loc.get("pdf_url") and loc["pdf_url"] not in urls:
                urls.append(loc["pdf_url"])
        if (w.get("open_access") or {}).get("oa_url") and not urls:
            landing = w["open_access"]["oa_url"]
    except SourceError:
        pass
    if email:
        try:
            u = json.loads(_get(f"https://api.unpaywall.org/v2/{urllib.parse.quote(doi)}", {"email": email}))
            for loc in [u.get("best_oa_location") or {}] + (u.get("oa_locations") or []):
                if loc.get("url_for_pdf") and loc["url_for_pdf"] not in urls:
                    urls.append(loc["url_for_pdf"])
        except SourceError:
            pass
    return {"pdf_urls": urls, "landing": landing}


def download_pdf(url: str, max_mb: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/pdf,*/*"})
    try:  # single attempt: publisher sites that block automated downloads should fail fast
        with urllib.request.urlopen(req, timeout=45) as r:
            data = r.read(max_mb * 1024 * 1024 + 1)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise SourceError(f"download failed: {e}") from e
    if not data.startswith(b"%PDF"):
        raise SourceError("link did not return a PDF (publisher page or login wall)")
    if len(data) > max_mb * 1024 * 1024:
        raise SourceError("PDF too large")
    return data


# ------------------------------------------------------------------ completing truncated records
SNIPPET = re.compile(r"^\s*(\.\.\.|…)|(\.\.\.|…)\s*$|\s(\.\.\.|…)\s")


def is_incomplete(text: str, min_len: int = 0) -> bool:
    """True for empty text or a search-engine snippet (leading/trailing/internal ellipses, e.g. Google Scholar exports)."""
    t = (text or "").strip()
    return not t or bool(SNIPPET.search(t)) or len(t) < min_len


def openalex_by_dois(dois: list, email: str = "", api_key: str = "") -> dict:
    """Look up works by DOI, 50 per request. Returns {doi(lowercase): record}."""
    out = {}
    dois = [d for d in dict.fromkeys(d.lower() for d in dois if d)]
    for i in range(0, len(dois), 50):
        chunk = dois[i:i + 50]
        f = "doi:" + "|".join("https://doi.org/" + d for d in chunk)
        d = json.loads(_get(f"{OPENALEX}/works", {"filter": f, "per-page": 50, "select": SELECT,
                                                  "mailto": email, "api_key": api_key}))
        for w in d.get("results", []):
            rec = openalex_record(w)
            if rec["doi"]:
                out[rec["doi"].lower()] = rec
    return out


def openalex_by_title(title: str, year: str = "", email: str = "", api_key: str = ""):
    """Best OpenAlex match for a title (and year, if known); None unless the titles clearly agree."""
    from rapidfuzz import fuzz
    q = re.sub(r"[^\w\s-]", " ", title)[:250].strip()
    if len(q) < 15:
        return None
    flt = f"title.search:{q}" + (f",publication_year:{int(year) - 1}-{int(year) + 1}" if str(year).isdigit() else "")
    d = json.loads(_get(f"{OPENALEX}/works", {"filter": flt, "per-page": 5, "select": SELECT, "mailto": email, "api_key": api_key}))
    norm = lambda s: re.sub(r"\W+", " ", (s or "").lower()).strip()  # noqa: E731
    best = max((openalex_record(w) for w in d.get("results", [])), key=lambda r: fuzz.ratio(norm(r["title"]), norm(title)), default=None)
    if best and fuzz.ratio(norm(best["title"]), norm(title)) >= 93:
        return best
    return None


def pubmed_by_pmids(pmids: list, email: str = "") -> dict:
    out = {}
    pmids = [p for p in dict.fromkeys(pmids) if p and str(p).isdigit()]
    for i in range(0, len(pmids), 200):
        text = _post_efetch(pmids[i:i + 200], email)
        for r in parsers.parse_medline(text):
            if r.get("pmid"):
                out[r["pmid"]] = r
        time.sleep(0.35)
    return out


def _post_efetch(ids, email):
    return _get(f"{EUTILS}/efetch.fcgi", {"db": "pubmed", "id": ",".join(ids), "rettype": "medline", "retmode": "text",
                                          "tool": "DQuestReview", "email": email}, timeout=120)
