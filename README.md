# LitReview

A self-hosted, multi-user literature manager for systematic reviews: import → de-duplicate → dual-blind
title/abstract screening with AI relevance ranking → full-text screening with PDFs → conflict resolution →
risk of bias → data extraction → PRISMA 2020 diagram → CSV/Excel export.

## Run it

```bash
pip install -r requirements.txt
```

```bash
python -m uvicorn litman.main:app --host 0.0.0.0 --port 8000
```

Open http://localhost:8000, create an account, create a review. Teammates register on the same server and
the owner adds them under **Settings → Team**. Data lives in `data/litman.db` (SQLite) and `data/pdfs/`;
set `LITMAN_DB` to put the database elsewhere.

To try it quickly, import `samples/demo_database_A.ris` and `samples/demo_database_B.bib`
(22 fictitious records, 13 cross-database duplicates).

### Optional: Claude assistance

Start the server with an Anthropic API key (`export ANTHROPIC_API_KEY=...`) to enable:

* **Claude relevance scoring** — scores records 0–100 against your question and inclusion/exclusion criteria,
  with a one-line reason and an include/maybe/exclude suggestion.
* **AI-assisted data extraction** — fills empty extraction fields from the uploaded PDF text (or the abstract),
  each with a supporting quote.

Model defaults to `claude-opus-5-5` (override with `LITMAN_MODEL`). AI output is advisory only: it never casts
a vote, and suggested extraction values must be saved by a reviewer.

## Features

| Area | What it does |
|---|---|
| Import | RIS (EndNote, Zotero, Mendeley, Scopus, Embase, WoS), BibTeX, PubMed/MEDLINE `.nbib`, CSV. Each file is tagged with its source and type (database / register / other) for PRISMA. |
| De-duplication | Exact DOI and PMID, then fuzzy normalised-title matching blocked by year (±1) with a first-author check (RapidFuzz; ~2 s for 20k records). Near-certain pairs auto-merge; the rest are shown side by side with differing fields highlighted. Merging keeps the richer record, fills its gaps and carries over votes. |
| Screening | One record at a time, keyboard driven (`I` include, `M` maybe, `E` exclude, `S` skip, `U` undo, `1–9` exclusion reason). Inclusion/exclusion term highlighting with `*` wildcards. Ordering by ML relevance, Claude relevance, random (stable per reviewer), title or year. |
| Blind team voting | 1–3 reviewers per record. In blind mode reviewers only see their own votes; owners adjudicate. Agreement (% and Cohen's κ) per reviewer pair on the overview. |
| AI ranking | TF-IDF + logistic regression active learning, retrained automatically every 10 decisions and after each import (cached features: ~0.1 s re-rank at 20k records). Before any decisions it ranks by similarity to the inclusion criteria. |
| Conflicts | T/A: include and maybe both mean "go to full text"; a split with exclude is a conflict. Full text: any disagreement or maybe is a conflict. Owner decides; full-text exclusions require a reason. |
| Full text | Upload/view PDFs inline next to the record; text is extracted for AI extraction. "Full text not retrievable" is counted as *reports not retrieved*. |
| Risk of bias | RoB 2, ROBINS-I, Newcastle–Ottawa (cohort), QUADAS-2, CASP qualitative, plus custom tools. Per-reviewer assessments with support quotes, owner consensus, traffic-light summary. |
| Data extraction | Custom form (text, long text, number, select, yes/no) or a one-click standard template (design, N, PICO, outcomes, results, funding…). Per-reviewer entries side by side, owner consensus. |
| PRISMA 2020 | Flow diagram computed live from imports, de-duplication and decisions, with manual fields for automation-tool removals etc. Download SVG/PNG. |
| Export | Excel workbook (PRISMA, screening log, extraction, RoB), individual CSV/Excel tables, RIS of included studies. |

## Development

```bash
python -m pytest -q
```

Layout: `litman/main.py` (FastAPI routes), `parsers.py`, `dedup.py`, `ai.py`, `rob.py`, `db.py` (SQLite schema);
`litman/static/` is a no-build vanilla-JS front end.
