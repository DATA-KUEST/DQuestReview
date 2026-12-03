"""Relevance ranking and AI assistance.

Two layers:
  * Local active learning (always available, no API key): TF-IDF + logistic
    regression trained on the screening decisions made so far.  Before any
    decisions exist it falls back to TF-IDF similarity with the inclusion
    criteria text.  Re-run it as you screen and relevant records float up.
  * Claude (optional, needs ANTHROPIC_API_KEY or `ant auth login`): scores
    records against the eligibility criteria with a short rationale, and
    suggests values for data-extraction fields from abstract / full text.
    AI output is advisory only — it never casts a vote.
"""
import json
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

MODEL = os.environ.get("DQUEST_MODEL", "claude-opus-5-5")


def _doc(r):
    title = r.get("title") or ""
    return f"{title} {title} {r.get('abstract') or ''} {r.get('keywords') or ''}"  # title weighted x2


_tfidf_cache = {}  # cache_key -> (signature, matrix). Text rarely changes; labels change constantly.


def _vectorize(refs, criteria, cache_key):
    sig = (len(refs), sum(r["id"] for r in refs), max(r["id"] for r in refs), hash(criteria))
    hit = _tfidf_cache.get(cache_key) if cache_key is not None else None
    if hit and hit[0] == sig:
        return hit[1]
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=2 if len(refs) > 200 else 1,
                          max_features=40000, sublinear_tf=True, dtype=np.float32)
    X = vec.fit_transform([_doc(r) for r in refs] + [criteria or ""])
    if cache_key is not None:
        _tfidf_cache[cache_key] = (sig, X)
    return X


def ml_rank(refs: list, labels: dict, criteria: str = "", cache_key=None) -> dict:
    """refs: list of ref dicts. labels: {ref_id: 1/0}. Returns {ref_id: score 0..1} and model info."""
    if not refs:
        return {"scores": {}, "mode": "empty"}
    try:
        X = _vectorize(refs, criteria, cache_key)
    except ValueError:
        return {"scores": {r["id"]: 0.5 for r in refs}, "mode": "empty"}
    Xr, Xc = X[:-1], X[-1]
    ids = [r["id"] for r in refs]
    y_idx = [i for i, rid in enumerate(ids) if rid in labels]
    y = [labels[ids[i]] for i in y_idx]
    if len(set(y)) == 2:
        clf = LogisticRegression(class_weight="balanced", max_iter=1000, C=2.0, solver="liblinear")
        clf.fit(Xr[y_idx], y)
        p = clf.predict_proba(Xr)[:, 1]
        mode = f"active learning ({sum(y)} included / {len(y) - sum(y)} excluded)"
    elif criteria.strip():
        p = (Xr @ Xc.T).toarray().ravel()
        if p.max() > 0:
            p = p / p.max()
        mode = "similarity to inclusion criteria (screen ≥1 include and ≥1 exclude to enable learning)"
    else:
        p = np.full(len(ids), 0.5)
        mode = "no signal yet (add criteria or screen some records)"
    return {"scores": {rid: float(s) for rid, s in zip(ids, p)}, "mode": mode}


def ml_estimate(refs: list, labels: dict, criteria: str = "", cache_key=None):
    """Expected number of relevant records among the unlabelled ones (sum of calibrated probabilities).

    Uses an unweighted logistic regression so probabilities stay on the observed prevalence scale.
    Heuristic: prioritised screening labels a non-random sample, so treat it as a rough guide only.
    """
    ids = [r["id"] for r in refs]
    y_idx = [i for i, rid in enumerate(ids) if rid in labels]
    y = [labels[ids[i]] for i in y_idx]
    un_idx = [i for i, rid in enumerate(ids) if rid not in labels]
    if len(set(y)) < 2 or not un_idx:
        return None
    X = _vectorize(refs, criteria, cache_key)[:-1]
    clf = LogisticRegression(max_iter=1000, C=2.0, solver="liblinear")
    clf.fit(X[y_idx], y)
    p = clf.predict_proba(X[un_idx])[:, 1]
    return {"expected": float(p.sum()), "sd": float(np.sqrt((p * (1 - p)).sum())), "n_unlabelled": len(un_idx)}


# ------------------------------------------------------------------ Claude
def llm_available() -> bool:
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
                or os.environ.get("DQUEST_LLM_ENABLED"))


_client = None


def _get_client():
    global _client
    if _client is None:
        import anthropic
        _client = anthropic.Anthropic()
    return _client


def _call_json(system: str, user: str, schema: dict, effort: str = "low") -> dict:
    client = _get_client()
    resp = client.beta.messages.create(
        model=MODEL,
        max_tokens=4000,
        system=system,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": user}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("Model declined this request")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("Response was cut off (max_tokens)")
    text = "".join(b.text for b in resp.content if b.type == "text")
    return json.loads(text)


SCREEN_SCHEMA = {
    "type": "object",
    "properties": {
        "relevance": {"type": "integer", "description": "0-100 likelihood the record meets the criteria"},
        "decision": {"type": "string", "enum": ["include", "exclude", "maybe"]},
        "reason": {"type": "string", "description": "One or two sentences citing which criteria are met or failed"},
    },
    "required": ["relevance", "decision", "reason"],
    "additionalProperties": False,
}

SCREEN_SYSTEM = (
    "You help researchers screen records for a systematic review at the title/abstract stage. "
    "Judge the record only against the eligibility criteria given. At this stage reviewers are "
    "inclusive: when the abstract is missing or ambiguous on a criterion, lean towards 'maybe' "
    "rather than 'exclude'. Keep the reason short and specific."
)


def llm_screen_one(project: dict, ref: dict) -> dict:
    user = (
        f"Review question: {project.get('question') or '(not stated)'}\n\n"
        f"Inclusion criteria:\n{project.get('criteria_include') or '(none given)'}\n\n"
        f"Exclusion criteria:\n{project.get('criteria_exclude') or '(none given)'}\n\n"
        f"--- Record ---\nTitle: {ref.get('title')}\nYear: {ref.get('year')}\n"
        f"Journal: {ref.get('journal')}\nKeywords: {ref.get('keywords')}\n"
        f"Abstract: {ref.get('abstract') or '(no abstract)'}"
    )
    out = _call_json(SCREEN_SYSTEM, user, SCREEN_SCHEMA, effort="low")
    out["relevance"] = max(0, min(100, int(out.get("relevance", 0))))
    return out


def llm_screen_many(project: dict, refs: list, workers: int = 6) -> list:
    """Returns list of (ref_id, result_or_None, error_or_None)."""
    def work(r):
        try:
            return r["id"], llm_screen_one(project, r), None
        except Exception as e:  # keep going on individual failures
            return r["id"], None, f"{type(e).__name__}: {e}"
    with ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(work, refs))


EXTRACT_SYSTEM = (
    "You extract data from research papers for a systematic review. For each requested field "
    "return the value as reported in the paper. If a value is not reported write 'NR'. Do not "
    "infer or calculate values that are not in the text. Provide a short verbatim quote as "
    "evidence when possible."
)


def llm_extract(fields: list, ref: dict) -> dict:
    props = {}
    for f in fields:
        desc = f["name"] + (f" — {f['hint']}" if f.get("hint") else "")
        opts = json.loads(f.get("options") or "[]")
        if f["ftype"] == "select" and opts:
            desc += f". Choose one of: {', '.join(opts)} (or NR)"
        if f["ftype"] == "boolean":
            desc += ". Answer Yes, No or NR"
        props[str(f["id"])] = {
            "type": "object",
            "description": desc,
            "properties": {"value": {"type": "string"}, "evidence": {"type": "string"}},
            "required": ["value", "evidence"],
            "additionalProperties": False,
        }
    schema = {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}
    body = ref.get("fulltext") or ""
    source = "full text" if body else "abstract only (no full text uploaded)"
    if not body:
        body = ref.get("abstract") or ""
    user = (
        f"Fields to extract:\n" + "\n".join(f"- [{f['id']}] {f['name']}" + (f": {f['hint']}" if f.get('hint') else "") for f in fields)
        + f"\n\nSource: {source}\nTitle: {ref.get('title')}\nAuthors: {ref.get('authors')}\nYear: {ref.get('year')}\n\n{body}"
    )
    return _call_json(EXTRACT_SYSTEM, user, schema, effort="medium")
