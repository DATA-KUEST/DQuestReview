# DQuestReview User Manual

Version 1.0 · for the Windows desktop app (the same steps apply when DQuestReview runs on a shared server)

Screenshots show example reviews with made-up records, created only to illustrate the software.

This manual explains every screen and every button in DQuestReview, step by step, in the order you will meet them during a review.
You do not need to read it all at once: use the contents to jump to the stage you are working on.

---

## Contents

1. [How to read this manual](#1-how-to-read-this-manual)
2. [What DQuestReview does](#2-what-dquestreview-does)
3. [Installing, starting, updating and closing](#3-installing-starting-updating-and-closing)
4. [Finding your way around the screen](#4-finding-your-way-around-the-screen)
5. [Choosing the right review type](#5-choosing-the-right-review-type)
6. [Creating a review](#6-creating-a-review)
7. [Protocol tab](#7-protocol-tab)
8. [Settings tab: set up before screening](#8-settings-tab-set-up-before-screening)
9. [Import tab: searching databases and importing files](#9-import-tab-searching-databases-and-importing-files)
10. [Duplicates tab](#10-duplicates-tab)
11. [How screening decisions turn into record statuses](#11-how-screening-decisions-turn-into-record-statuses)
12. [Title/abstract tab: screening one record at a time](#12-titleabstract-tab-screening-one-record-at-a-time)
13. [Records tab: list screening with filters, labels and bulk actions](#13-records-tab-list-screening-with-filters-labels-and-bulk-actions)
14. [Deciding when to stop screening](#14-deciding-when-to-stop-screening)
15. [Conflicts tab](#15-conflicts-tab)
16. [Full text tab](#16-full-text-tab)
17. [Risk of bias / Critical appraisal tab](#17-risk-of-bias--critical-appraisal-tab)
18. [Data extraction / Data charting tab](#18-data-extraction--data-charting-tab)
19. [Using Claude for extraction or charting](#19-using-claude-for-extraction-or-charting)
20. [Meta-analysis tab](#20-meta-analysis-tab)
21. [GRADE tab](#21-grade-tab)
22. [Evidence map tab](#22-evidence-map-tab)
23. [PRISMA flow tab](#23-prisma-flow-tab)
24. [Reporting checklist tab](#24-reporting-checklist-tab)
25. [Export tab](#25-export-tab)
26. [Overview tab](#26-overview-tab)
27. [Working with a team](#27-working-with-a-team)
28. [Backing up, moving and restoring your data](#28-backing-up-moving-and-restoring-your-data)
29. [Worked example: a scoping review from start to finish](#29-worked-example-a-scoping-review-from-start-to-finish)
30. [Keyboard shortcuts](#30-keyboard-shortcuts)
31. [Troubleshooting and frequently asked questions](#31-troubleshooting-and-frequently-asked-questions)
32. [Glossary](#32-glossary)

---

## 1. How to read this manual

- **Bold text** is the exact name of a button, tab, menu or field as it appears on screen. For example, **Import results** means the button labelled "Import results".
- `Code text` is something you type, or a file or folder name.
- Numbered steps must be done in order. Bulleted points can be read in any order.
- **Owner only** marks actions that only a review owner can do (see [Roles](#roles-owner-and-reviewer)).
- "Record" means one reference (one row from a database search). After full-text screening, an included record is called a "study" (or a "source of evidence" in scoping reviews, or a "review" in umbrella reviews).
- Screen labels change slightly with the review type. For example, a scoping review shows **Data charting** and **Critical appraisal** where a systematic review shows **Data extraction** and **Risk of bias**. The manual gives both names.

---

## 2. What DQuestReview does

DQuestReview takes you through the whole evidence-synthesis process in one place:

| Stage | Tab | What you do there |
|---|---|---|
| Plan | **Protocol**, **Settings** | Choose the review type, write the question (PICO, PCC or CoCoPop), set criteria, exclusion reasons and team |
| Search | **Import** | Search PubMed or OpenAlex inside the app, or import RIS/BibTeX/NBIB/CSV files from other databases |
| De-duplicate | **Duplicates** | Merge duplicate records found by DOI, PMID or similar titles |
| Screen titles and abstracts | **Title/abstract** or **Records** | Include, exclude or "maybe" each record, alone or with blind co-reviewers |
| Resolve disagreements | **Conflicts** | The owner makes the final decision where reviewers disagree |
| Screen full texts | **Full text** | Attach PDFs (or find open-access ones), include or exclude with a reason |
| Appraise | **Risk of bias** / **Critical appraisal** | Judge each included study with RoB 2, ROBINS-I, Newcastle–Ottawa, QUADAS-2, CASP or your own tool |
| Extract | **Data extraction** / **Data charting** | Fill in a form for each included study, by hand or with Claude's help |
| Synthesise | **Meta-analysis**, **GRADE**, **Evidence map** | Pool results, rate certainty, map the evidence and gaps |
| Report | **PRISMA flow**, **Reporting checklist**, **Export** | Download the flow diagram, track the checklist and export everything |

Two principles run through the software:

1. **Nothing is decided by AI.** The relevance ranking and Claude's suggestions only help you. A record moves on only because of a human reviewer's vote, and an extracted value counts only when a reviewer checks and saves it.
2. **Everything is counted for reporting.** Imports, duplicates and every decision with its reason feed the PRISMA flow diagram automatically.

---

## 3. Installing, starting, updating and closing

### 3.1 Installing on Windows

1. Open the DQuestReview GitHub page and click **Releases** (right-hand side).
   - If there is no release yet, click **Actions → Windows build**, open the newest run with a green tick, scroll to **Artifacts** and download the Windows file.
2. Download `DQuestReview-Setup-x.y.z.exe` (x.y.z is the version number).
3. Double-click the downloaded file.
4. If Windows shows "Windows protected your PC", click **More info**, then **Run anyway**. This appears because the installer is not signed with a paid certificate.
5. Follow the installer: click **Next**, choose whether to add a desktop shortcut, then click **Install** and **Finish**.

A **portable zip** is also available. Unzip it anywhere (for example a USB stick) and double-click `DQuestReview.exe`. It works the same way without installing.

### 3.2 Starting the app

1. Click **Start** and choose **DQuestReview** (or double-click the desktop shortcut).
2. Two things open:
   - **Your web browser**, showing DQuestReview. This is where you work.
   - **A small control window** titled "DQuestReview". It shows:
     - **Running at http://127.0.0.1:8765/**: the address of the app on your computer.
     - **Data folder**: where your reviews are stored.
     - **Open DQuestReview**: opens the app in your browser again if you closed the tab.
     - **Open data folder**: opens the folder that holds your data.
     - **Quit**: stops DQuestReview.
3. On your own computer you are signed in automatically as **Me (this computer)**. No password is needed.

> **Important:** keep the control window open while you work. Closing it stops DQuestReview, and the browser tab will stop responding.

If you start DQuestReview a second time while it is already running, it just opens another browser tab on the running copy.

### 3.3 Where your data is kept

Everything is stored in one folder: `%APPDATA%\DQuestReview` (usually `C:\Users\<your name>\AppData\Roaming\DQuestReview`). It contains:

- `dquest.db`: the database with all reviews, records, votes, appraisals and extractions.
- `pdfs\`: every PDF you uploaded or that was found for you.

Uninstalling or updating the program does **not** delete this folder. See [Backing up](#28-backing-up-moving-and-restoring-your-data).

### 3.4 Updating to a new version

1. Click **Quit** in the control window.
2. Download and run the new installer. It replaces the old program.
3. Start DQuestReview. Your reviews are still there, and any database changes are applied automatically.

### 3.5 Closing

Click **Quit** in the control window (or close the control window). You can then close the browser tab.

### 3.6 Running from source (any operating system)

If you are comfortable with Python, install Python 3.11+ and run:

```bash
pip install -r requirements.txt
```

```bash
python run_dquest.py
```

---

## 4. Finding your way around the screen

### 4.1 The top bar

- **DQuestReview** (left): click it to return to the list of your reviews.
- **/ Review name**, followed by a grey label with the review type (for example "Scoping review") and your role in brackets: **(owner)** or **(reviewer)**.
- **User manual** (right): opens this manual (needs an internet connection).
- **Your name · Sign out** (right). On the desktop, signing out is not needed.

### 4.2 The tab bar

Inside a review, a row of tabs runs across the top. Tabs that do not apply to your review type are hidden. For example, a scoping review has no **Meta-analysis** or **GRADE** tab. Tabs marked "(optional)" are available but not required by your review type's reporting guideline.

Typical order: **Overview · Protocol · Import · Duplicates · Records · Title/abstract · Full text · Conflicts · Risk of bias (or Critical appraisal) · Data extraction (or Data charting) · Meta-analysis · GRADE · Evidence map · PRISMA flow · Reporting checklist · Export · Settings**.

On a narrow screen the tab bar scrolls sideways.

### 4.3 Common elements

- **Coloured labels ("pills")**: green = include, red = exclude, amber = maybe or conflict, grey = other states such as "unscreened".
- **Highlighted words**: green highlight = an inclusion term, red highlight = an exclusion term (you choose these terms; see [8.1](#81-screening-panel-owner-only)).
- **✦**: marks anything produced by Claude (AI). ✦ values are suggestions until a person saves them.
- **Messages at the bottom of the screen** ("toasts") confirm actions, such as "Saved", or explain an error. They disappear after a few seconds.
- **Light and dark mode** follow your Windows setting automatically.

<a id="roles-owner-and-reviewer"></a>
### 4.4 Roles: owner and reviewer

| Action | Owner | Reviewer |
|---|---|---|
| Screen, vote, appraise, extract | ✓ | ✓ |
| Create labels and tick them on records | ✓ | ✓ |
| Edit protocol, criteria, highlight terms, exclusion reasons | ✓ | – |
| Add highlight terms by selecting text | ✓ | – |
| Add or remove team members | ✓ | – |
| Resolve conflicts, save consensus appraisal or extraction | ✓ | – |
| Edit the extraction form, create custom appraisal tools | ✓ | – |
| Rename or delete labels, delete imports, delete the review | ✓ | – |

The person who creates a review is its owner. A review can have several owners.

---

## 5. Choosing the right review type

The review type decides the question framework, the reporting guideline, the wording of the flow diagram, the starting exclusion reasons and which tabs appear. Choose the one that matches your protocol:

| Review type | Question framework | Reporting guideline | Reviewers per record (default) | Appraisal | GRADE | Meta-analysis | Evidence map |
|---|---|---|---|---|---|---|---|
| Systematic review | PICO | PRISMA 2020 | 2 | required | required | optional | optional |
| Systematic review with meta-analysis | PICO | PRISMA 2020 | 2 | required | required | required | optional |
| Systematic review of prevalence (with meta-analysis) | CoCoPop | PRISMA 2020 | 2 | required | optional | required | optional |
| Scoping review | PCC | PRISMA-ScR | 2 | optional | off | off | required |
| Rapid review | PICO | PRISMA 2020 | 1 | required | optional | optional | optional |
| Umbrella review (review of reviews) | PICO | PRISMA 2020 | 2 | required | optional | optional | optional |
| Other evidence synthesis (narrative, mixed-methods, qualitative) | PICO | PRISMA 2020 | 2 | optional | optional | optional | optional |

**Quick guide:**

- You want to **map what research exists** on a broad topic (concepts, methods, settings, gaps) → **Scoping review**.
- You want to **answer a focused effectiveness question** and judge the certainty of the evidence → **Systematic review**, or **Systematic review with meta-analysis** if you will pool numbers.
- You want **how common** a condition is → **Systematic review of prevalence**.
- You must deliver fast with stated shortcuts → **Rapid review**.
- Your included "studies" are themselves systematic reviews → **Umbrella review**.

**Question frameworks:**

- **PICO**: Population, Intervention/exposure, Comparator, Outcomes (plus Study designs).
- **PCC**: Population, Concept, Context (plus Types of evidence sources).
- **CoCoPop**: Condition, Context, Population (plus Study designs).

You can change the review type later on the **Protocol** tab. Existing data is kept. See [7](#7-protocol-tab).

---

## 6. Creating a review

1. Click **DQuestReview** in the top bar to reach the home page. You see two panels: **Your reviews** and **New review**.
2. In **New review**, type a **Name**. For example: `Machine learning for tuberculosis outcome prediction`.
3. Choose the **Type of evidence synthesis** from the list.
4. Read the blue box below it, which updates as you choose. It shows:
   - the question framework and reporting guideline;
   - the default number of reviewers per record;
   - which modules are required, optional or off;
   - guidance on the standards that apply;
   - the **Starting exclusion reasons**, which you can edit later.
5. Click **Create**.
6. DQuestReview opens the new review on the **Protocol** tab.

![Figure 1. The home page: Your reviews (left) and New review with the review-type summary (right).](images/01_home.png)

To open an existing review later, click its row in **Your reviews**. Each row shows the type, reporting guideline, number of records and your role.

---

## 7. Protocol tab

The left panel, **Review protocol**, holds your plan. The right panel, **Methods for a …**, explains what the software will apply.

### 7.1 Filling in the protocol (owner only)

1. **Title**: the name of the review. You can rename it here.
2. **Type of evidence synthesis**: change it only if your protocol changed. See 7.3.
3. **Protocol registration**: for example `PROSPERO CRD42025…` or an OSF DOI.
4. The **framework section** (PICO, PCC or CoCoPop) has one box per element. Write each element in a sentence or a list. For PCC, for example:
   - **Population**: "Patients with drug-susceptible or drug-resistant tuberculosis, any age."
   - **Concept**: "Machine learning methods (e.g. random forest, neural networks, gradient boosting) used to predict treatment outcomes."
   - **Context**: "Any country or health-care setting."
   - **Types of evidence sources**: "Primary research of any design; conference abstracts excluded."
5. **Review question**: one sentence. For example: "What machine learning approaches have been used to predict tuberculosis treatment outcomes, and in which settings?"
6. **Inclusion criteria**: one per line. These are used by the relevance ranking and by Claude, so be specific.
7. **Exclusion criteria**: one per line. For example: "Studies using only conventional statistical models (e.g. logistic regression) without a machine learning comparison."
8. Click **Save protocol**.

![Figure 2. The Protocol tab: the PCC framework fields on the left and the methods that will be applied on the right.](images/02_protocol.png)

### 7.2 Reading the methods panel

The right panel lists:

- the **Question framework**, **Reporting guideline** and **Unit of inclusion** ("studies", "sources of evidence" or "reviews");
- each module (**Critical appraisal**, **GRADE certainty**, **Meta-analysis**, **Evidence map**), labelled **required**, **optional** or **off**;
- **Suggested appraisal tools** for this review type;
- the current **Exclusion reasons**, with a link to edit them in Settings;
- **Standards applied**: the methodological guidance this review type follows.

### 7.3 Changing the review type

Choosing a different type and saving changes the framework, reporting checklist, flow-diagram wording and visible tabs. Your records, votes, appraisals and extractions are kept. Exclusion reasons switch to the new framework's defaults **only** if you never edited them.

---

## 8. Settings tab: set up before screening

Do this before you start screening. It is the last tab in the row.

### 8.1 Screening panel (owner only)

1. **Highlight: inclusion terms**: words to colour green in titles and abstracts. Separate them with commas. Use `*` as a wildcard for word endings. For example: `machine learn*, random forest, neural network*, deep learning, XGBoost`.
   - `learn*` matches learn, learning, learned, learners.
   - Matching ignores capital letters and starts at the beginning of a word.
2. **Highlight: exclusion terms**: words to colour red. For example: `logistic regression, qualitative, protocol, editorial`.
3. **Exclusion reasons**: one per line, in the order you want. The first nine can be chosen with the keys 1 to 9 while screening.
   - To add a reason, type it on a new line. For example, for studies that use conventional statistics instead of machine learning, add: `Wrong analytical approach (conventional statistics, not ML)`.
   - Full-text exclusion reasons appear word for word in the PRISMA flow diagram, so phrase them as you want them published.
   - Keep `Full text not retrievable`. It is counted as "Reports not retrieved" in PRISMA.
4. **Reviewers per record**: 1, 2 or 3. This is how many independent votes each record needs before it gets a status.
   - With **2**, each record needs two reviewers' votes. If you are the only team member, DQuestReview uses your vote alone (see [11.3](#113-working-alone-when-two-reviewers-are-required)).
5. **Blind mode**:
   - **On: reviewers can't see each other's decisions**. Use this for independent dual screening (recommended).
   - **Off: decisions visible to all**.
6. Click **Save**.

You can also add highlight terms while screening by selecting text. See [12.6](#126-adding-highlight-terms-by-selecting-text-owner-only).

![Figure 3. Settings: the Screening panel (left) and the Team, Share on your network and AI assistance panels (right).](images/03_settings.png)

### 8.2 Your account

1. **Display name**: how your name appears to teammates.
2. **Contact email for literature databases** (optional): sent only to PubMed, OpenAlex and Unpaywall as their "polite use" contact. Saving it also lets DQuestReview find more open-access PDFs through Unpaywall.
3. **OpenAlex API key** (optional, free): needed only to import more than 10,000 OpenAlex records in one search.
4. **New password**: leave it blank to keep the current one. On the desktop, set a password for the `owner` account only if you want to sign in from another computer while sharing on your network.
5. Click **Save account**.

### 8.3 Team (owner only)

See [Working with a team](#27-working-with-a-team).

### 8.4 Share on your network (desktop only)

Lets teammates on the same office or home network use this review from their browser. See [27.1](#271-sharing-from-your-computer-on-the-same-network).

### 8.5 AI assistance

- **Relevance ranking** is always on. It uses a model that runs on your computer and retrains from your decisions. It costs nothing and sends nothing anywhere.
- **Claude** (optional) needs an Anthropic API key. With a key, Claude can score records with reasons while you screen, and can extract or chart data from included studies.
  1. Get a key at platform.claude.com (Settings → API keys). This is a Claude Console account billed by usage, and it is **separate from a claude.ai subscription**.
  2. Paste the key (it starts with `sk-ant-`) into the box and click **Save key**. DQuestReview checks the key, then stores it only in the database on this computer.
  3. To remove it, click **Remove**.
- **No API key?** You can still use Claude for extraction or charting through your claude.ai subscription or Claude Code with the **charting pack**. See [19.3](#193-option-b-with-your-claude-subscription-charting-pack).

### 8.6 Labels

Labels organise records. Examples: "background", "check with team", "ML methods", "possible protocol". They are **not** screening decisions and do not affect the flow diagram.

- To add a label, type a name in **New label name** and click **Add label**.
- To rename a label (owner only), edit its name and click outside the box.
- To change its colour (owner only), click the colour square.
- To delete it (owner only), click **Delete**. It is removed from every record.

![Figure 4. Settings → Labels: the label manager.](images/04_settings_ai_labels.png)

### 8.7 Danger zone (owner only)

**Delete this review** permanently deletes the review with its records, votes, appraisals and extractions. You are asked to confirm. This cannot be undone, so back up first.

---

## 9. Import tab: searching databases and importing files

Import each database search **separately**. The PRISMA diagram counts records per source.

### 9.1 Searching PubMed or OpenAlex inside the app

The **Search a database** panel:

1. **Source**: choose **PubMed (MEDLINE)** or **OpenAlex**.
2. **Query**:
   - For **PubMed**, use normal PubMed syntax. For example: `(tuberculosis[MeSH] OR tuberculosis[tiab]) AND ("machine learning"[tiab] OR "random forest"[tiab] OR "neural network"[tiab]) AND (outcome*[tiab] OR mortality[tiab])`.
   - For **OpenAlex**, use free text such as `tuberculosis "machine learning" treatment outcome`, or an OpenAlex filter such as `title_and_abstract.search:(tuberculosis AND "machine learning"),publication_year:>2014`.
3. Click **Count results** first. The number of matching records appears next to the buttons. For PubMed, PubMed's interpretation of your query is shown too, so you can check it.
4. Adjust the query until the count makes sense.
5. **Import at most**: a safety limit (default 5,000).
6. **Source name in PRISMA**: how this source appears in the flow diagram (default "PubMed" or "OpenAlex").
7. Click **Import results**. Large searches take about a minute.

The exact query and the date are saved with the import, for your search-strategy reporting (PRISMA item 7).

![Figure 5. The Import tab: Search a database and Import a file (left), the list of imported searches and the abstract check (right).](images/05_import.png)

### 9.2 Importing a file from another database

Export your results from the other database first:

| Database or tool | Export format to choose |
|---|---|
| Scopus, Web of Science, Embase, CINAHL, EBSCO, Ovid | RIS |
| EndNote, Zotero, Mendeley | RIS (or BibTeX) |
| PubMed (website) | "PubMed" format (.nbib or .txt) |
| Google Scholar (via Publish or Perish, etc.) | RIS or CSV |
| A spreadsheet | CSV with a header row (title, abstract, authors, year, journal, doi…) |

Then, in the **Import a file** panel:

1. **File(s)**: click **Choose files** and select one or more files. Accepted: `.ris`, `.bib`, `.bibtex`, `.nbib`, `.txt`, `.csv`, `.tsv`, `.enw`.
2. **Source name**: for example `Scopus`, `Embase (Ovid)`, `CINAHL`. If left blank, the file name is used.
3. **Source type (PRISMA)**:
   - **Database**: bibliographic databases.
   - **Register**: trial registers such as ClinicalTrials.gov.
   - **Other**: citation searching, websites, organisations, hand searching.
4. Click **Import**. A message confirms how many records were imported.

### 9.3 The imported searches list

The right panel, **Imported searches**, shows each import with its source, type, file name or query, and number of records.

- **Delete** (owner only) removes that import **and all its records and their votes**. Use it only if you imported the wrong file.
- **Next: remove duplicates ›** takes you to the Duplicates tab.

### 9.4 Completing shortened or missing abstracts

Exports from Google Scholar and some other tools contain only short snippets ending in "…" instead of full abstracts. Below the imports list, DQuestReview shows how many abstracts are complete, shortened or missing.

1. Click **Complete abstracts from PubMed / OpenAlex**.
2. DQuestReview looks each record up by PMID, DOI or exact title and replaces snippets with full abstracts (and repairs shortened journal or author fields). It takes about one minute per 1,000 records.
3. A message reports how many were completed and how many were not found.

You can also complete a single record while screening with **Fetch full abstract** (see [12.3](#123-the-record-card)).

---

## 10. Duplicates tab

The same article often comes from several databases. Remove duplicates **before** screening so you do not screen the same paper twice.

1. Open the **Duplicates** tab. DQuestReview scans all records. This takes a few seconds.
2. The header shows **N candidate pairs · M near-certain**.
3. Click **Auto-merge M near-certain** to merge all pairs matched by an identical DOI or PMID, or by a very high title-similarity score.
4. Review the remaining pairs one by one. Each panel shows:
   - why the pair was found (for example "Fuzzy title match") and a similarity score;
   - the two records side by side. Fields that differ are highlighted.
5. For each pair, click:
   - **Keep left**: the left record is kept and the right one is merged into it;
   - **Keep right**: the opposite;
   - **Not duplicates**: the pair is dismissed and will not be shown again.

Merging keeps the chosen record, fills its empty fields from the duplicate (for example a missing abstract or DOI) and carries over any votes. The merged record is counted as a "duplicate removed" in PRISMA.

If more than 100 pairs exist, the first 100 are shown. Resolve them to see more.

![Figure 6. The Duplicates tab: candidate pairs shown side by side, with Keep left, Keep right and Not duplicates.](images/10_duplicates.png)

---

## 11. How screening decisions turn into record statuses

Read this once: it explains why records do or do not move to the next stage.

### 11.1 Title/abstract stage

Each reviewer votes **Include**, **Maybe** or **Exclude**. **Maybe** counts like Include at this stage: it sends the record on to full text.

| Votes | Status |
|---|---|
| No votes yet | **unscreened** (shown as "not screened" in the Records tab) |
| Fewer votes than "Reviewers per record", all agreeing | **in progress** |
| All required votes in, all Include/Maybe | **include** → goes to Full text |
| All required votes in, all Exclude | **exclude** |
| At least one Include/Maybe **and** at least one Exclude | **conflict** → goes to the Conflicts tab |
| An owner resolved it | the owner's decision (include or exclude) |

### 11.2 Full-text stage

Only records with title/abstract status **include** reach this stage. Each reviewer votes **Include** or **Exclude**. Excluding at full text **requires a reason**.

| Votes | Status |
|---|---|
| Disagreement, or any "maybe" | **conflict** |
| All required votes in and agreeing | **include** or **exclude** |
| Owner resolved | the owner's decision |

A record with full-text status **include** is an **included study**. It appears in appraisal, extraction, meta-analysis and the evidence map.

<a id="113-working-alone-when-two-reviewers-are-required"></a>
### 11.3 Working alone when two reviewers are required

If the review requires 2 or 3 reviewers but you are the only team member, DQuestReview counts your vote alone so your records keep moving. A blue note on the screening page reminds you of this. When you add a teammate, records also need their vote from then on.

---

## 12. Title/abstract tab: screening one record at a time

This tab shows one record at a time, in the order you choose, so you can work quickly with the keyboard. (The [Records tab](#13-records-tab-list-screening-with-filters-labels-and-bulk-actions) offers the same decisions as a list.)

### 12.1 The toolbar

From left to right:

- **Title & abstract screening** and the counts: **N screened by you · M left for you · K eligible**. A progress bar below shows your share done.
- **Order** list:
  - **Most relevant first (ML)** (default, recommended): records most likely to be relevant come first, so you find includes early.
  - **Claude relevance**: by Claude's score, if you have scored records with Claude.
  - **Random**, **Title**, **Year**.
  - **Stopping-check sample**: used for the stopping test (see [14](#14-deciding-when-to-stop-screening)).
- **↻ Re-rank**: retrains the relevance model on all decisions so far and re-orders the queue. It also happens automatically after every 10 votes.
- **✦ Claude score next 25** (only with an API key): Claude reads the next 25 unscreened records and gives each a 0–100 score, a suggestion and a one-line reason.
- **show AI hints**: shows or hides the ML and Claude scores on the card.
- **hide authors & journals**: hides author names and journal titles to reduce bias. Your choice is remembered on this computer.

Under the toolbar you may see:

- the **solo reviewer note** (see 11.3);
- the **Abstracts** note with **Complete abstracts from PubMed / OpenAlex** if some abstracts are snippets (see 9.4);
- **When can we stop screening?** (see 14).

<a id="123-the-record-card"></a>
### 12.3 The record card

1. **Title** in large text, with highlight terms coloured.
2. **Authors, journal, year, DOI link and PubMed link**. If authors and journals are hidden, a **Show** link reveals them for this record only.
3. **🏷 Labels**: click it to tick labels for this record or create a new one (see 13.6).
4. **AI box** (if AI hints are on): ML relevance out of 100, and Claude's score, suggestion and reason if available. These are advisory only.
5. **Abstract**: shown in full and scrollable, with highlight terms coloured.
6. **Fetch full abstract**: appears when the abstract is missing or looks like a shortened snippet. Click it to look the record up in PubMed and OpenAlex.
7. **Keywords**, if the record has them.

![Figure 7. The Title/abstract tab: toolbar, stopping panel (collapsed), record card with highlighted terms, decision buttons and recent decisions.](images/06_screening.png)

### 12.4 Making a decision

1. Optional: choose an **Exclusion reason** from the list, or press a number key **1–9**. At title/abstract the reason is optional, but recording it helps later.
2. Optional: type a **Note**. Notes are visible to whoever adjudicates conflicts.
3. Click **Include** (key **I**), **Maybe** (key **M**) or **Exclude** (key **E**).
4. The next record appears immediately.

Other buttons:

- **Skip** (key **S**): moves the record to the end of your queue for this session without voting.
- **Undo last** (key **U**): removes your most recent vote and brings that record back.

### 12.5 Your recent decisions

Below the card, **Your recent decisions** lists your last 15 votes. Click **Change** next to any of them to remove that vote and return the record to your queue.

<a id="126-adding-highlight-terms-by-selecting-text-owner-only"></a>
### 12.6 Adding highlight terms by selecting text (owner only)

1. With the mouse, select a word or phrase in the title or abstract (2 to 80 characters).
2. A small box appears: **Highlight "…" as include term / exclude term**.
3. Click one. The term is added to the review's highlight list, and the text is re-coloured immediately for everyone.

![Figure 8. Selecting text in the abstract offers to add it as an inclusion or exclusion highlight term.](images/07_select_term.png)

### 12.7 When the queue is empty

"Nothing left for you here 🎉" means you have voted on every eligible record. Other reviewers may still be working. Check **Conflicts**. If you skipped records, a button offers to show them again.

---

## 13. Records tab: list screening with filters, labels and bulk actions

The Records tab shows **all** records as a list with filters, so you can screen, find, label and act on many records at once. It has three panels: **filters** (left), **record list** (middle) and **record detail** (right). On a narrow screen they stack vertically.

![Figure 9. The Records tab: filters (left), record list (middle) and record detail (right).](images/09_records.png)

### 13.1 Choosing the stage

At the top of the filter panel, click **Title/abstract** or **Full text**.

- **Title/abstract**: all records. Your decisions are title/abstract votes.
- **Full text**: only records included at title/abstract. Your decisions are full-text votes (an exclusion needs a reason).

### 13.2 Filters (left panel)

Each filter shows how many records match. Click a value to filter by it, and click it again to remove the filter. Counts take the other active filters into account, so you always see what choosing a value would give.

- **My decisions**: **Not decided by me**, **include**, **maybe**, **exclude**. Tip: choose **Not decided by me** to see only what you still need to screen.
- **Record status** (or **Full-text status**): the combined status from all reviewers (see 11).
- **Labels**: each label, and **No label**.
- **Highlight terms**: every inclusion and exclusion term with the number of records containing it. Click a term to list only those records.
  - Owners can remove a term with **×**.
  - **💡 Suggest terms**: see 13.7.
- **Years**: type a range in the two boxes and click **Go**.
- **Abstract**: **Has abstract** / **No abstract**.
- **PDF** (full-text stage): **PDF attached** / **No PDF**.
- **Journals** and **Keywords**: the most common values. Click the heading to expand.
- **Clear N filters**: removes all filters except the search text.

Your filters are remembered while the browser tab is open.

### 13.3 The record list (middle panel)

1. **Search** box: searches title, abstract, authors and DOI as you type.
2. **Sort**: **Most relevant (ML)**, **Claude relevance**, **Import order**, **Title** or **Year**.
3. **Select page**: ticks every record on the current page.
4. **N matching**: how many records match the filters.
5. **Hide authors & journals**: as in 12.1.
6. Each row shows a tick box, the title (with highlights), authors · journal · year, labels, and on the right **your** decision (a dash "—" means you have not decided).
7. Click a row to open it in the detail panel.
8. Use **‹** and **›** at the bottom to move between pages of 50.

### 13.4 The detail panel (right panel)

1. **Record X of N** and **‹ Previous** (key **K**) / **Next ›** (key **J**).
2. **Title**, **authors/journal/year/DOI/PMID**.
3. **Statuses**: title/abstract status, full-text status, and other reviewers' votes when visible. In blind mode only owners see them.
4. **🏷 Labels** (see 13.6), **AI box**, **Abstract**, **Keywords**, **Fetch full abstract** (when needed), and **Open PDF** (full-text stage, when attached).
5. **Decision area**:
   1. Choose an **Exclusion reason** (required for full-text exclusions) and type an optional **Note**. If you already voted, your reason and note are filled in.
   2. Click **Include** (I), **Maybe** (M, title/abstract only) or **Exclude** (E). The button matching your current vote has a ring around it.
   3. **Clear my decision** removes your vote.
   4. **Go to next after deciding** (on by default) jumps to the next record in the list after each vote. Untick it to stay on the same record.

### 13.5 Bulk actions

Use this for clear-cut groups. For example, after filtering by the exclusion term "protocol", you might exclude all study protocols at once.

1. Tick the records in the list. Or tick **Select page**, then click **Select all N matching** to select every record that matches the filters.
2. A blue box appears: **N selected**.
3. To vote:
   1. Optional: choose a **Reason**. It is required for full-text exclusions.
   2. Click **Include**, **Maybe** or **Exclude**.
   3. If more than 20 records are selected, confirm.
4. To label: choose a label in **Label…** and click **Add label** or **Remove label**.
5. **Clear selection** unticks everything.

![Figure 10. Bulk actions: three records ticked, the blue bulk-action box, and Suggest terms results in the filter panel.](images/11_records_bulk.png)

> Bulk decisions are recorded as **your own votes**. In dual screening, the other reviewer still screens those records independently, and disagreements still become conflicts.

<a id="136-labels-on-a-record"></a>
### 13.6 Labels on a record

1. In the detail panel (or on the Title/abstract card), click **🏷 Labels**.
2. Tick or untick existing labels. The change is saved immediately.
3. To create a new label, type its name in **New label** and click **Add**. It is created and applied to this record.

Labels appear as small coloured chips on the record and in the list.

![Figure 11. The Labels menu on a record: tick labels or create a new one.](images/12_labels_menu.png)

<a id="137-suggested-terms"></a>
### 13.7 Suggested terms (💡)

1. In the filter panel under **Highlight terms**, click **💡 Suggest terms**.
2. Before you have at least 3 includes and 3 excludes, it lists **frequent phrases** in your records.
3. Afterwards, it lists:
   - **More common in records voted include**: words and two-word phrases that appear much more often in your includes (for example "random forest", "deep learning");
   - **More common in records voted exclude** (for example "logistic regression", "qualitative").

   The numbers are "includes/excludes" containing the term.
4. Click a suggested term to search for it.
5. Owners can click **+** to add it as an inclusion or exclusion highlight term.

Suggestions help you spot useful terms. They never make decisions.

### 13.8 Keyboard shortcuts in the Records tab

| Key | Action |
|---|---|
| J or ↓ | Next record |
| K or ↑ | Previous record |
| I / M / E | Include / Maybe / Exclude the open record |
| X | Tick or untick the open record for bulk actions |

Shortcuts do nothing while the cursor is in a text box. Click outside the box first.

---

## 14. Deciding when to stop screening

With "most relevant first" ordering, relevant records are found early. For very large searches you may decide to stop before screening everything. The **When can we stop screening?** panel on the Title/abstract tab helps you decide.

![Figure 12. The stopping panel expanded: relevant found, estimated relevant left, estimated recall and excludes in a row.](images/08_stopping.png)

1. Click **When can we stop screening?** to expand it. The coloured label gives a quick view: **keep screening**, **consider checking** or **safe to stop**.
2. The four boxes show:
   - **Relevant found**: records voted include or maybe, and how many have been screened;
   - **Estimated relevant left**: a model-based estimate with a range (needs both includes and excludes);
   - **Estimated recall**: the share of relevant records probably found so far (a heuristic);
   - **Excludes in a row**: the number of consecutive excludes since the last include or maybe.
3. For a statistically defensible stop, run the **random-sample stopping test** (Callaghan & Müller-Hansen, 2020):
   1. Owner: click **Start stopping-check sample**, then confirm. A random sample of the unscreened records is drawn.
   2. Click **Screen the sample now** (the order switches to **Stopping-check sample**) and screen the sampled records normally.
   3. The panel reports the target recall, how many sampled records were screened, how many were relevant, and a p-value. A ✓ means the test supports stopping at the target recall.
   4. **Discard sample** (owner) removes the sample if you want to start again.
4. Report the stopping method and result in your methods section. For a systematic review, screening every record remains the standard. Stopping early should be pre-specified in your protocol.

---

## 15. Conflicts tab

1. Choose **Title/abstract** or **Full text** at the top right.
2. Each panel shows a record where reviewers disagree (or, at full text, someone voted maybe): title, authors, an **Abstract** to expand, and a table of each reviewer's vote, reason and note.
3. **Owner only:**
   1. At full text, choose an **Exclusion reason** if you will exclude.
   2. Click **Include** or **Exclude**. This is the final decision for that stage and the record moves on.
   3. At full text, **Open PDF** opens the attached paper.

In blind mode only owners can see this tab. Good practice is to discuss conflicts with the other reviewer, then record the agreed decision.

![Figure 13. The Conflicts tab: each reviewer's vote and reason, with the owner's Include and Exclude buttons.](images/13_conflicts.png)

---

## 16. Full text tab

This tab works like the Title/abstract tab, for records included at title/abstract, with the PDF shown next to the record.

### 16.1 Getting the PDFs

**Find them automatically (open-access copies):**

1. Click **Find open-access PDFs** in the toolbar.
2. DQuestReview looks up each record without a PDF (up to 40 per click) through OpenAlex, and through Unpaywall if you saved a contact email (8.2). It downloads legal open-access copies and attaches them.
3. A box reports how many were attached. It also lists records without a downloadable copy, each with an **open article page** link, and records with no DOI.
4. Click again to process the next batch.

**Upload the rest yourself:**

1. Get the PDF (library access, interlibrary loan, author request).
2. On the record, click **Choose file** under **Full text**, select the PDF and click **Upload PDF**.
3. The PDF appears in a viewer on the right. **Open in new tab** shows it full size, and **Remove** detaches it.

### 16.2 Screening a full text

1. Read the PDF on the right.
2. Click **Include** (I), or choose an **Exclusion reason** and click **Exclude** (E). A reason is required: it is counted in the PRISMA diagram.
3. If you cannot obtain the paper, exclude it with **Full text not retrievable**. It is counted as "Reports not retrieved".

Records included here are your **included studies**.

![Figure 14. The Full text tab: the record and decision buttons on the left, the attached PDF on the right.](images/14_fulltext.png)

---

## 17. Risk of bias / Critical appraisal tab

Shows included studies only.

### 17.1 Choosing a tool

Use the list at the top right:

| Tool | Use for |
|---|---|
| RoB 2 | Randomised trials |
| ROBINS-I | Non-randomised studies of interventions |
| Newcastle–Ottawa (cohort) | Cohort studies |
| QUADAS-2 | Diagnostic accuracy studies |
| CASP qualitative | Qualitative studies |
| **+ Custom tool** (owner) | Any other checklist, e.g. AMSTAR 2 for umbrella reviews, or PROBAST-style items for prediction-model studies |

The table shows one row per study and one column per domain, with a traffic-light symbol: **+** low, **!** some concerns, **−** high, **×** critical, **?** no information.

![Figure 15. The appraisal summary table using the Newcastle–Ottawa Scale.](images/15_appraisal_table.png)

### 17.2 Assessing a study

1. Click a study's row. The form opens below.
2. For each domain, choose a **judgment** and type the **Support for judgment** (a quote and page number).
3. Choose the **Overall judgment**.
4. Click **Save my assessment**.
5. If another reviewer has assessed the same study, their judgments are shown under each domain. Owners can agree the final version and click **Save as consensus**.

The summary table shows the consensus where it exists, otherwise your own assessment.

![Figure 16. The appraisal form: a judgment and supporting quote for each domain, then the overall judgment.](images/15b_appraisal_form.png)

### 17.3 Creating a custom tool (owner only)

1. Click **+ Custom tool**.
2. **Name**: for example `AMSTAR 2`.
3. **Domains / items**: one per line. Optionally add a hint after a `|`. For example: `Protocol registered before the review? | Was an a-priori design provided?`.
4. **Judgment options**: comma-separated, for example `Yes, Partial yes, No`.
5. **Overall options**: for example `High, Moderate, Low, Critically low`.
6. Click **Create tool**. It appears in the tool list.

---

## 18. Data extraction / Data charting tab

### 18.1 Building the form (owner only)

The first time, the tab says "No fields defined yet".

1. Click **Add standard fields** to start from a template suited to your review type. Or click **build your own**.
2. Click **Edit form** at any time to open the field editor. Each row is one field:
   - **Field**: the name, for example `ML algorithm(s)` or `Country`;
   - **Type**:
     - **text**: a short answer;
     - **longtext**: a paragraph;
     - **number**: a number;
     - **select**: a fixed list of options (type them, comma-separated, in **Options**);
     - **boolean**: Yes / No / NR;
   - **Hint**: guidance for reviewers (and for Claude), for example `List every algorithm compared; separate with ;`.
3. To add a field, fill in the last row and click **Add**. To change one, edit it and click **Save** on that row. To delete one, click **✕**.
4. Click **Done**.

![Figure 17. The form editor: field name, type, options and hint for each field.](images/18_form_editor.png)

**Tip for evidence maps:** if a study can have several values (several countries, several algorithms), tell reviewers to separate them with `;`. The evidence map then counts each value.

Example charting form for an ML-in-TB scoping review: Country; WHO region; Study design; Data source; Sample size; TB type (DS/DR); Outcome predicted; ML algorithm(s); Comparator model (e.g. logistic regression); Validation method; Performance metrics (AUC etc.); Key findings; Limitations noted by authors.

### 18.2 The extraction table

- One row per included study, one column per field.
- **Status** column:
  - **consensus**: an owner saved the agreed values;
  - **yours**: you saved values;
  - **✦ to verify**: Claude's suggested values are waiting for a reviewer to check them;
  - **not started**.
- Values in *✦ grey italics* are Claude's unchecked suggestions.
- **Export CSV** / **Export Excel** download the table.

![Figure 18. The Data charting tab: the Claude panel, the subscription (charting pack) panel and the table with status for each study.](images/16_charting.png)

### 18.3 Extracting a study by hand

1. Click the study's row. The form opens below, with the PDF beside it if one is attached.
2. Fill in each field from the paper. Use `NR` for "not reported".
3. Click **Save my extraction** (or **Save my charting**).
4. When two reviewers have extracted the same study, each sees the other's values under each field. An owner fills in the agreed values and clicks **Save as consensus**.

---

## 19. Using Claude for extraction or charting

Claude can read each included paper and fill in your form, quoting the sentence (with page number) each value came from. You then check each value and save. **Nothing counts until you save.** Report "AI-assisted extraction/charting with human verification" in your methods (PRISMA 2020 item 9; PRISMA-ScR item 10).

There are two ways to run it.

### 19.1 Before either option

1. Build the form (18.1). Clear field names and hints give better results.
2. Attach as many PDFs as possible (16.1). Claude reads the whole PDF, including tables; without a PDF it reads only the abstract.

### 19.2 Option A: with an API key (inside the app)

1. Save an API key in **Settings → AI assistance** (8.5).
2. On the extraction tab, the **✦ Claude** panel shows how many studies are done, how many have PDFs, and an **Estimated cost**.
3. Click **✦ Extract N studies with Claude** (or **✦ Chart N studies with Claude**).
4. A progress bar shows the work: about 20–60 seconds per paper, 4 at a time. You can keep working, and **Stop** halts after the papers in progress.
5. When finished, the studies show **✦ to verify**.
6. **Re-run all** runs Claude again on every study, for example after you change the form. It replaces Claude's earlier suggestions, not anything you saved.
7. For one study only, open it and click **✦ Suggest with Claude** (or **✦ Re-run Claude on this study**).

<a id="193-option-b-with-your-claude-subscription-charting-pack"></a>
### 19.3 Option B: with your Claude subscription (charting pack)

No API key is needed. Claude runs in Claude Code or claude.ai using your subscription.

**Step 1: download the pack.**

1. On the extraction tab, open **Use your Claude subscription (Claude Code or claude.ai)**.
2. Click **⬇ Download charting pack** (or **extraction pack**). A zip file downloads. It contains:
   - `pdfs/`: each included study's PDF, named by study ID (for example `DQ12_Okoro-2021.pdf`);
   - `abstracts/`: a text file with the title and abstract for each study without a PDF;
   - `charting_template.csv`: one row per study. It has the columns `study_id`, `study`, `title`, `year`, `doi`, `file` and `source`, then, for each of your fields, a column with the exact field name and a `<field> | evidence` column;
   - `PROMPT.md`: the instructions for Claude, including your review question and every field's description, type and allowed options;
   - `README.md`: these steps.

**Step 2a: run it in Claude Code (best for many studies).**

1. Unzip the pack into a folder.
2. Open a terminal in that folder (in Windows Explorer, right-click inside the folder and choose **Open in Terminal**).
3. Type `claude` and press Enter.
4. Type: `Follow the instructions in PROMPT.md for every study.`
5. Claude reads each file and saves progress after each study. When it finishes, check that `charting_results.csv` is in the folder.

**Step 2b: or run it in claude.ai.**

1. Start a new chat.
2. Upload `charting_template.csv`, `PROMPT.md` and the PDFs of 5 to 10 studies.
3. Type: `Follow PROMPT.md for the studies whose PDFs I uploaded. Return only those rows as a CSV file.`
4. Download the CSV Claude produces.
5. Repeat for the next batch in a new chat.

**Step 3: import the results.**

1. Back on the extraction tab, in the same panel, click **Choose file**, select the filled CSV and click **Import Claude's results**.
2. A message reports:
   - how many studies were imported;
   - any rows skipped, and why (for example "no values filled in" or "not an included study in this review");
   - columns that did not match a field (for example because you renamed a field after downloading);
   - fields missing from the file.
3. You can import several batches. Rows with no values are ignored, so they never overwrite earlier imports.

**Things to know:**

- Do not rename the column headers or the `study_id` values: they link results to your studies.
- If you change the form, download a new pack.
- Files saved by Excel with semicolons (common in some countries) are accepted.
- Subscription plans have usage limits, and long PDFs use more of them.

### 19.4 Verifying Claude's values (both options)

1. Click a study marked **✦ to verify**.
2. A box explains that Claude's values are filled in. Under each field you see **✦ Claude (source): value — "quote"**.
3. For each field, find the quote in the paper (the PDF is beside the form) and check that the value is correct and complete. Correct anything wrong.
4. Click **Save my extraction** (or **Save my charting**). Only now do the values count. The status changes to **yours**.
5. In dual extraction, the second reviewer does the same, and an owner saves the consensus.

![Figure 19. Verifying Claude's values: each field is pre-filled, with Claude's value and quote underneath, and the PDF beside the form.](images/17_verify_form.png)

---

## 20. Meta-analysis tab

Shown for review types where meta-analysis is required or optional.

### 20.1 Creating an analysis

1. In **New analysis**, type the **Outcome / analysis name**, for example `Treatment success`.
2. Choose the **Data type**:
   - **Dichotomous (events / totals)**: for odds ratio (OR), risk ratio (RR) or risk difference (RD);
   - **Continuous (mean, SD, N)**: for mean difference (MD) or standardised mean difference (SMD, Hedges' g);
   - **Single proportions (prevalence)**: logit, Freeman–Tukey double arcsine or untransformed;
   - **Generic inverse variance (estimate + CI)**: for already-calculated effects such as hazard ratios (log scale) or AUC differences.
3. Choose the **Effect measure**.
4. Click **Create**. A row is created for every included study.

### 20.2 Entering data

1. In the **Data** grid, type each study's numbers (columns depend on the data type, for example Events/Total for each group).
2. **Use**: untick a study to leave it out, for example for a sensitivity analysis excluding high risk-of-bias studies.
3. **Subgroup**: type a group name to run a subgroup analysis.
4. **+ Row** adds a row. **Paste from Excel** accepts rows copied from a spreadsheet, tab-separated: study, subgroup, then the data columns.
5. Click **Save & run**. A row with a problem turns red, with the reason shown.

![Figure 20. The Meta-analysis tab: list of analyses and New analysis (left), model settings and the data grid (right).](images/24_meta_data.png)

### 20.3 Model settings

- **Random effects: REML** (default), **Random effects: DerSimonian–Laird** or **Fixed effect (inverse variance)**.
- **Hartung–Knapp CI**: a more conservative confidence interval, recommended when there are few studies.

Changing a setting re-runs the analysis.

### 20.4 Reading the results

- **Pooled result** with 95% CI, number of studies and p-value.
- **I²**, **τ²** and **Q**: heterogeneity statistics.
- **95% prediction interval**: the range where the effect in a new study is expected to fall (needs at least 3 studies).
- **Forest plot**, with **Download forest plot (SVG)**.
- **Small-study effects**: funnel plot and Egger's test. A warning appears with fewer than 10 studies, when these tests are not informative.
- **Sensitivity: leave-one-out**: the result with each study omitted in turn.
- **Subgroup analysis** and a test for subgroup differences, if you entered subgroups.

![Figure 21. Meta-analysis results: pooled estimate, heterogeneity, prediction interval and the forest plot with subgroups.](images/24b_meta_results.png)

### 20.5 Reproducing the analysis in R or Stata

- **R script** downloads a script using the `meta` and `metafor` packages that reproduces the analysis exactly.
- **Stata do-file** downloads the Stata equivalent.
- **Results (Excel)** downloads all analyses.
- **Delete** removes the analysis.

---

## 21. GRADE tab

Rates the certainty of evidence for each outcome.

1. Click **+ Outcome**.
2. Enter the **Outcome**, its **Importance** (Critical / Important / Not important), **No. of studies**, **No. of participants** and **Study design**. Randomised trials start at **High** certainty; observational studies start at **Low**.
3. Under **Rating down**, for each domain choose **Not serious**, **Serious (−1)** or **Very serious (−2)** and write the reason. The domains are risk of bias, inconsistency, indirectness, imprecision and publication bias.
4. Under **Rating up**, mainly for observational evidence, choose large effect (+1/+2), dose–response gradient (+1) or plausible confounding that would reduce the effect (+1).
5. Enter the **Relative effect (95% CI)** and **Absolute effect**, and any **Other footnotes**.
6. The box at the bottom calculates the certainty live: **⊕⊕⊕⊕ High**, **⊕⊕⊕◯ Moderate**, **⊕⊕◯◯ Low** or **⊕◯◯◯ Very low**.
7. Click **Save**. The outcome appears in the summary-of-findings table. Click a row to edit it, or **Delete** to remove it.

![Figure 22. The GRADE outcome form with the live certainty rating at the bottom.](images/25b_grade_form.png)

**Excel** and **CSV** download the summary-of-findings table.

![Figure 23. The GRADE summary-of-findings table.](images/25_grade_table.png)

---

## 22. Evidence map tab

Required for scoping reviews. Built from the extracted/charted data of included studies (consensus values where they exist).

1. **Distribution**: choose a field (for example Country). A bar chart shows how many studies have each value.
2. **Publications per year**: a bar chart by year.
3. **Evidence and gap map**: choose a field for **Rows** (for example ML algorithm) and one for **Columns** (for example Outcome predicted).
   - Each cell shows the number of studies with that combination. Darker means more studies. Hover over a cell to see which studies.
   - **Empty cells with a dashed outline are evidence gaps.**
   - **CSV** downloads the table.

Values separated by `;` in a field are counted separately (see 18.1).

![Figure 24. The Evidence map: distribution by country, publications per year, and an evidence-and-gap map of ML algorithm by outcome predicted.](images/19_evidence_map.png)

---

## 23. PRISMA flow tab

1. The flow diagram (PRISMA 2020, or PRISMA-ScR for scoping reviews) updates live from your imports, duplicates and decisions. It shows:
   - records from each database, register and other source;
   - duplicates removed;
   - records screened and excluded;
   - reports sought, not retrieved and assessed;
   - full-text exclusions grouped by reason;
   - studies included.
2. **Download SVG** (for editing or journals) or **Download PNG** (for slides and documents). **Counts (CSV)** gives the numbers.
3. **Manual adjustments** (owner): enter numbers DQuestReview cannot know, then click **Save**:
   - **Marked ineligible by automation tools**;
   - **Removed for other reasons**;
   - **Studies included (if ≠ reports)**: when several reports describe one study;
   - **Reports of included studies**.

"awaiting decision" lines appear while screening is unfinished. They disappear when every record has a final status.

![Figure 25. The PRISMA-ScR flow diagram with download buttons and manual adjustments.](images/20_prisma.png)

---

## 24. Reporting checklist tab

1. The checklist matches your review type: PRISMA 2020 (42 items) or PRISMA-ScR (22 items).
2. For each item, set **Status** (**Reported**, **Partly** or **Not applicable**) and type the **Location reported**, for example `Methods, p.5`.
3. Changes save automatically. The bar at the top shows progress.
4. **Excel** / **CSV** download the completed checklist for journal submission.

![Figure 26. The PRISMA-ScR reporting checklist with status and location for each item.](images/21_reporting.png)

---

## 25. Export tab

| Export | Contents |
|---|---|
| **Complete workbook** (Excel) | Flow-diagram counts, screening decisions, extraction, appraisal, meta-analysis, GRADE and the reporting checklist in one file |
| **Screening log** (CSV / Excel) | Every unique record with title/abstract and full-text status, each reviewer's votes, reasons, labels and AI scores |
| **Data extraction table** | One row per study per reviewer, plus consensus rows; or **Consensus only** |
| **Risk of bias** | Study × reviewer × domain, with judgment and support |
| **PRISMA counts** | The numbers in every box of the diagram |
| **Meta-analysis** | Study-level data, effects and pooled results (if the module is on) |
| **GRADE summary of findings** | Certainty per outcome with reasons (if the module is on) |
| **Reporting checklist** | Status and location of each item |
| **Included studies** (RIS) | References of included studies for EndNote, Zotero or Mendeley |

![Figure 27. The Export tab.](images/22_export.png)

---

## 26. Overview tab

The review's dashboard:

- **Totals**: Imported, Duplicates removed, Unique records, Conflicts, Included.
- **Progress bars** for title/abstract and full-text screening, with counts by status.
- **Reviewers**: each reviewer's number of title/abstract and full-text votes.
- **Inter-rater agreement**: percentage agreement and Cohen's κ for each pair of reviewers who screened at least 5 of the same records. Report κ in your methods.
- **Records**: a searchable, sortable table of all records. Click one to see its full details, every visible vote, PDF link and Claude's reasoning. **‹ Back** returns.

![Figure 28. The Overview tab: totals, screening progress, reviewers and inter-rater agreement (Cohen's κ), and the records table.](images/23_overview.png)

---

## 27. Working with a team

<a id="271-sharing-from-your-computer-on-the-same-network"></a>
### 27.1 Sharing from your computer on the same network

1. In **Settings → Share on your network**, tick **Allow other computers on my network to connect**.
2. Click **Quit** in the control window and start DQuestReview again.
3. Settings now shows an address such as `http://192.168.1.20:8765`. If Windows asks whether to allow DQuestReview through the firewall, click **Allow**.
4. Give that address to your teammates. They:
   1. open it in their browser;
   2. click **Create an account**, then enter a username, password and display name;
   3. tell you their username.
5. In **Settings → Team**, type their username, choose **Reviewer** (or **Owner**) and click **Add**.
6. They now see the review in **Your reviews**.

Keep DQuestReview running on your computer while they work. All data stays in your database.

### 27.2 Recommended dual-screening workflow

1. Owner: set **Reviewers per record** to 2 and **Blind mode** to On.
2. Both reviewers screen independently on Title/abstract or Records.
3. Owner: resolve **Conflicts** after discussion.
4. Repeat for full text.
5. Report the agreement (κ) from the Overview tab.
6. Appraise and extract in duplicate, then the owner saves consensus versions.

### 27.3 Removing a member

In **Settings → Team**, click **Remove** next to the person. Their votes remain.

### 27.4 Putting DQuestReview online

The same software can run as a website, so teammates in different places can work in the same reviews. You need a small Linux server (a VPS, for example a Hostinger KVM plan) and, ideally, a domain name. Ordinary web-hosting plans cannot run it. A setup script installs everything with one command. The step-by-step guide is in [docs/SERVER_SETUP.md](https://github.com/DQUEST-RESEARCH-ANALYTICS/DQuestReview/blob/main/docs/SERVER_SETUP.md).

On a server, sign-up is **invite-only**:

1. The **administrator** (the account created by the setup script) sees an **Invite people** panel on the home page.
2. Type who the invite is for (optional) and click **Create invite**.
3. Click **Copy link** and send it to the person. Each link works once and expires after 14 days. **Revoke** cancels an unused one.
4. The person opens the link, and the **Create an account** page opens with the invite code filled in. They choose a username and password.
5. Add them to your review in **Settings → Team** (27.1, step 5).

To move your desktop reviews to the server, give the `owner` account a password first (8.2), then follow "Moving your desktop reviews to the server" in the guide.

### 27.5 Sharing online for testing, without a server

For short test sessions with people outside your network, the desktop app can give your computer a temporary public web address. It is free and needs no account (it uses a Cloudflare "quick tunnel").

1. On the home page, find **Share online for testing**. It appears only on the computer running DQuestReview.
2. Click **Start sharing online** and confirm.
   - The first time, DQuestReview downloads the tunnel program (about 55 MB). This happens once.
   - After up to 30 seconds the panel shows **Online at: https://….trycloudflare.com**. **Copy address** copies it.
3. While sharing is on, sign-up is **invite-only**, and the **Invite people** panel appears below. Type who the invite is for, click **Create invite**, then **Copy link** and send it. The link already contains the online address.
4. When the person has created their account, add them to your review in **Settings → Team** (27.1, step 5).
5. **Stop sharing** takes the address offline. Quitting DQuestReview also stops it.

Good to know:

- The address works only while your computer is on and DQuestReview is running, and it **changes each time** you start sharing. Testers' accounts and work are kept.
- People who come in through the address must sign in. They never get your account, and they see only the reviews you add them to.
- Use a test review with made-up or published records. For a permanent site, use a server (27.4).
- The [tester guide](https://github.com/DQUEST-RESEARCH-ANALYTICS/DQuestReview/blob/main/docs/TESTER_GUIDE.md) has instructions you can send to testers.

---

## 28. Backing up, moving and restoring your data

**Back up**

1. Click **Open data folder** in the control window.
2. Click **Quit**, so the database is not being written while you copy.
3. Copy the whole `DQuestReview` folder to a USB drive or cloud storage. Do this weekly, and before updates.

**Restore or move to another computer**

1. Install DQuestReview on the new computer and start it once, then click **Quit**.
2. Replace the new `%APPDATA%\DQuestReview` folder's contents with your backup.
3. Start DQuestReview.

---

## 29. Worked example: a scoping review from start to finish

Question: *What machine learning approaches have been used to predict tuberculosis treatment outcomes, and in which settings?*

1. **Create** a review named "ML for TB outcome prediction", type **Scoping review** (6).
2. **Protocol**: fill in Population, Concept and Context; the question; inclusion and exclusion criteria; and the OSF registration. Then **Save protocol** (7).
3. **Settings**:
   1. Highlight inclusion terms: `machine learn*, random forest, neural network*, deep learning, gradient boost*, XGBoost, support vector`.
   2. Highlight exclusion terms: `logistic regression, Cox regression, qualitative, protocol`.
   3. Add the exclusion reason `Wrong analytical approach (conventional statistics, not ML)`.
   4. Set 2 reviewers per record, blind mode on, then **Save**.
   5. Enter your contact email and **Save account** (8).
4. **Import**:
   1. Search PubMed in the app. **Count results**, then **Import results**.
   2. Search OpenAlex the same way.
   3. Import RIS files from Scopus and Web of Science, each with its own source name.
   4. If you imported from Google Scholar, click **Complete abstracts** (9).
5. **Duplicates**: **Auto-merge**, then review the remaining pairs (10).
6. **Screen titles and abstracts** in **Records**, filtered to **Not decided by me**:
   1. Press I/E/M for each record.
   2. Label "background" papers.
   3. After 20 or more decisions, click **💡 Suggest terms** and add useful ones.
   4. Exclude obvious study protocols in bulk after filtering by "protocol" (13).
7. **Stopping**: check the stopping panel, and run the random-sample test if you stop early (14).
8. **Conflicts**: resolve with your co-reviewer (15).
9. **Full text**:
   1. **Find open-access PDFs**, then upload the rest.
   2. Include, or exclude with reasons (for example "Wrong analytical approach") (16).
10. **Critical appraisal** (optional for scoping reviews): skip it, or use a custom tool (17).
11. **Data charting**:
    1. **Add standard fields**, then **Edit form** to add the ML-specific fields from 18.1.
    2. **Download charting pack**, run it in Claude Code, then **Import Claude's results** (19.3).
    3. Verify and save each study (19.4).
12. **Evidence map**: Country distribution; a gap map of ML algorithm × Outcome predicted (22).
13. **PRISMA flow**: download the PNG for the manuscript (23).
14. **Reporting checklist**: record the location of each PRISMA-ScR item (24).
15. **Export**: the complete workbook and the RIS of included studies (25).
16. **Back up** the data folder (28).

---

## 30. Keyboard shortcuts

**Title/abstract and Full text tabs**

| Key | Action |
|---|---|
| I | Include |
| E | Exclude |
| M | Maybe (title/abstract only) |
| S | Skip |
| U | Undo last decision |
| 1–9 | Choose exclusion reason 1–9 |

**Records tab**

| Key | Action |
|---|---|
| J or ↓ / K or ↑ | Next / previous record |
| I / M / E | Include / Maybe / Exclude |
| X | Tick the record for bulk actions |

Shortcuts are ignored while typing in a box. Click outside it first.

---

## 31. Troubleshooting and frequently asked questions

**The browser says "This site can't be reached".**
DQuestReview is not running. Start it from the Start menu. If the control window is open, click **Open DQuestReview**.

**Windows warns "Windows protected your PC" when installing.**
Click **More info → Run anyway**. The installer is not signed with a paid certificate.

**My screened records don't appear in Full text.**
A record reaches full text only when its title/abstract status is **include** (see 11). Check the Records tab with **Record status**:
- **in progress** means it still needs another reviewer's vote;
- **conflict** means an owner must resolve it in the Conflicts tab.

If you work alone, DQuestReview counts your vote alone (11.3).

**The abstract ends with "…".**
It is a search-engine snippet. Click **Fetch full abstract** on the record, or **Complete abstracts from PubMed / OpenAlex** on the Import tab (9.4).

**I need an exclusion reason that isn't in the list.**
Owner: **Settings → Exclusion reasons**, add it on a new line, then **Save** (8.1).

**Keyboard shortcuts don't work.**
The cursor is in a text box. Click on an empty part of the page.

**Teammates can't connect over the network.**
Check that sharing is ticked and you restarted DQuestReview. Check that you allowed it through the Windows firewall, and that you are on the same network (not a guest Wi-Fi). Use the address shown in Settings.

**Claude buttons don't appear.**
No API key is saved. Add one in Settings (8.5), or use the charting pack with your subscription (19.3).

**"Authentication failed" or Claude stops early.**
The API key is wrong, expired or out of credit. Check it at platform.claude.com and save it again.

**The charting pack import says columns don't match.**
You renamed fields after downloading, or Claude changed the headers. Download a new pack and run again, or correct the headers to match the field names exactly.

**I deleted something by mistake.**
Restore your last backup of the data folder (28). Deletions cannot be undone in the app.

**Is my data sent anywhere?**
No, except:
- searches you run go to PubMed/OpenAlex;
- abstract and PDF lookups go to PubMed, OpenAlex and Unpaywall;
- Claude features, when you use them, send the relevant record or PDF to Anthropic.

The relevance ranking runs on your computer.

---

## 32. Glossary

| Term | Meaning |
|---|---|
| **Record** | One reference imported from a search |
| **Study / source of evidence** | An included record after full-text screening |
| **Unscreened / in progress / conflict** | Record statuses; see section 11 |
| **Blind mode** | Reviewers cannot see each other's decisions |
| **Invite code** | A single-use code from the site administrator, needed to create an account on a server |
| **Consensus** | The agreed appraisal or extraction saved by an owner |
| **Relevance ranking (ML)** | A local model that orders records by likely relevance, learning from your decisions |
| **Claude** | Anthropic's AI model; optional; suggests scores and extracted values that people check |
| **✦ to verify** | Claude's values waiting for a reviewer to check and save |
| **Charting pack** | A zip for running extraction with your Claude subscription, then importing the results |
| **Highlight terms** | Words coloured green (inclusion) or red (exclusion) in records |
| **Label** | An organising tag on records; not a decision |
| **Recall** | The share of all relevant records that have been found |
| **PRISMA 2020 / PRISMA-ScR** | Reporting guidelines for systematic reviews / scoping reviews |
| **PICO / PCC / CoCoPop** | Question frameworks (see section 5) |
| **RoB 2, ROBINS-I, NOS, QUADAS-2, CASP** | Risk-of-bias and appraisal tools (see section 17) |
| **GRADE** | A system for rating the certainty of evidence |
| **I², τ², Q** | Measures of heterogeneity between studies in a meta-analysis |
| **REML, DerSimonian–Laird, Hartung–Knapp** | Methods for random-effects meta-analysis |
| **Cohen's κ** | Agreement between two reviewers beyond chance |
