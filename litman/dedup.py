"""Duplicate detection for large reference lists.

Strategy (fast enough for tens of thousands of records):
  1. exact DOI match           -> certain
  2. exact PMID match          -> certain
  3. normalised-title fuzzy match, blocked by publication year (±1 year,
     or 'unknown' year compared against everything) using RapidFuzz's
     vectorised cdist.  Score >= AUTO_THRESHOLD is treated as certain,
     >= REVIEW_THRESHOLD is offered for manual review.
"""
import re
import unicodedata
from collections import defaultdict

from rapidfuzz import fuzz, process

AUTO_THRESHOLD = 97
REVIEW_THRESHOLD = 88


def norm_title(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    t = re.sub(r"<[^>]+>", " ", t.lower())
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def first_author_surname(authors: str) -> str:
    a = (authors or "").split(";")[0].strip()
    a = a.split(",")[0] if "," in a else (a.split(" ")[-1] if a else "")
    return norm_title(a)


def find_duplicates(refs: list, dismissed: set = frozenset()) -> list:
    """refs: list of dicts with id,title,year,doi,pmid,authors.
    Returns list of {a, b, score, reason, certain} with a < b."""
    pairs = {}

    def add(a, b, score, reason):
        a, b = min(a, b), max(a, b)
        if a == b or (a, b) in dismissed:
            return
        prev = pairs.get((a, b))
        if prev is None or score > prev["score"]:
            pairs[(a, b)] = {"a": a, "b": b, "score": round(float(score), 1), "reason": reason}

    for key, label in (("doi", "Same DOI"), ("pmid", "Same PMID")):
        groups = defaultdict(list)
        for r in refs:
            v = (r.get(key) or "").strip().lower()
            if v:
                groups[v].append(r["id"])
        for ids in groups.values():
            for i in range(1, len(ids)):
                add(ids[0], ids[i], 100, label)

    titled = [r for r in refs if len(norm_title(r.get("title"))) >= 12]
    by_year = defaultdict(list)
    for r in titled:
        by_year[r.get("year") or ""].append(r)

    def compare(left, right, same_block):
        if not left or not right:
            return
        lt = [norm_title(r["title"]) for r in left]
        rt = lt if same_block else [norm_title(r["title"]) for r in right]
        m = process.cdist(lt, rt, scorer=fuzz.ratio, score_cutoff=REVIEW_THRESHOLD, workers=-1)
        idx_i, idx_j = m.nonzero()
        for i, j in zip(idx_i, idx_j):
            if same_block and j <= i:
                continue
            ra, rb = left[i], right[j]
            score = float(m[i, j])
            # Different DOIs → almost certainly different papers (e.g. erratum, companion paper)
            if ra.get("doi") and rb.get("doi") and ra["doi"].lower() != rb["doi"].lower():
                continue
            # penalise if first authors clearly differ
            fa, fb = first_author_surname(ra.get("authors")), first_author_surname(rb.get("authors"))
            if fa and fb and fuzz.ratio(fa, fb) < 70:
                score -= 10
            if score >= REVIEW_THRESHOLD:
                add(ra["id"], rb["id"], score, "Similar title")

    years = sorted(y for y in by_year if y)
    for y in years:
        compare(by_year[y], by_year[y], True)
        nxt = str(int(y) + 1)
        if nxt in by_year:
            compare(by_year[y], by_year[nxt], False)
    if "" in by_year:
        compare(by_year[""], by_year[""], True)
        compare(by_year[""], [r for y in years for r in by_year[y]], False)

    result = sorted(pairs.values(), key=lambda p: -p["score"])
    for p in result:
        p["certain"] = p["score"] >= AUTO_THRESHOLD
    return result


def richness(r: dict) -> int:
    return sum(1 for k in ("title", "abstract", "authors", "year", "journal", "doi", "pmid", "volume", "pages") if r.get(k)) \
        + min(len(r.get("abstract") or ""), 2000) // 200


def choose_keeper(a: dict, b: dict) -> tuple:
    """Return (keep, remove) — keep the more complete record (ties: lower id)."""
    ra, rb = richness(a), richness(b)
    if rb > ra or (rb == ra and b["id"] < a["id"]):
        return b, a
    return a, b
