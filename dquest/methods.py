"""Review types and the methodology / reporting standards attached to each.

Each review type fixes:
  * the question framework (PICO or PCC) shown in the protocol,
  * the reporting guideline whose checklist and flow-diagram wording are used,
  * which workflow modules apply (critical appraisal, GRADE, meta-analysis, evidence map),
  * default critical-appraisal tools and extraction fields.
"""

FRAMEWORKS = {
    "PICO": {
        "name": "PICO",
        "fields": [
            ("P", "Population", "Who? Condition, age, setting"),
            ("I", "Intervention / exposure", "What is done or experienced?"),
            ("C", "Comparator", "Compared with what? (placebo, usual care, no exposure)"),
            ("O", "Outcomes", "Primary and secondary outcomes"),
            ("S", "Study designs", "e.g. RCTs; cohort studies; cross-sectional"),
        ],
    },
    "PCC": {
        "name": "PCC",
        "fields": [
            ("P", "Population", "Characteristics of participants"),
            ("C", "Concept", "The core concept examined (interventions, phenomena, outcomes)"),
            ("Cx", "Context", "Setting, geography, culture, time"),
            ("S", "Types of evidence sources", "e.g. primary studies, reviews, grey literature, policy documents"),
        ],
    },
    "CoCoPop": {
        "name": "CoCoPop (prevalence)",
        "fields": [
            ("Co", "Condition", "Disease, symptom or condition of interest"),
            ("Ctx", "Context", "Setting, geography, time period"),
            ("Pop", "Population", "Who? Age group, sex, characteristics"),
            ("S", "Study designs", "e.g. cross-sectional, cohort"),
        ],
    },
}

# ---------------------------------------------------------------- PRISMA 2020 (Page et al., BMJ 2021)
PRISMA_2020 = [
    ("1", "Title", "Title", "Identify the report as a systematic review."),
    ("2", "Abstract", "Abstract", "See the PRISMA 2020 for Abstracts checklist."),
    ("3", "Introduction", "Rationale", "Describe the rationale for the review in the context of existing knowledge."),
    ("4", "Introduction", "Objectives", "Provide an explicit statement of the objective(s) or question(s) the review addresses."),
    ("5", "Methods", "Eligibility criteria", "Specify the inclusion and exclusion criteria and how studies were grouped for the syntheses."),
    ("6", "Methods", "Information sources", "Specify all databases, registers, websites, organisations, reference lists and other sources searched, with the date each was last searched."),
    ("7", "Methods", "Search strategy", "Present the full search strategies for all databases, registers and websites, including filters and limits."),
    ("8", "Methods", "Selection process", "Methods used to decide inclusion: how many reviewers screened each record, whether they worked independently, automation tools used."),
    ("9", "Methods", "Data collection process", "Methods used to collect data: number of reviewers, independence, processes for obtaining or confirming data, automation tools."),
    ("10a", "Methods", "Data items — outcomes", "List and define all outcomes for which data were sought."),
    ("10b", "Methods", "Data items — other variables", "List and define all other variables (participant and intervention characteristics, funding sources)."),
    ("11", "Methods", "Study risk of bias assessment", "Methods and tool(s) used to assess risk of bias, reviewers, independence."),
    ("12", "Methods", "Effect measures", "Specify for each outcome the effect measure(s) (e.g. risk ratio, mean difference)."),
    ("13a", "Methods", "Synthesis methods — eligibility", "Processes used to decide which studies were eligible for each synthesis."),
    ("13b", "Methods", "Synthesis methods — preparation", "Methods to prepare data for presentation or synthesis (missing summary statistics, conversions)."),
    ("13c", "Methods", "Synthesis methods — tabulation", "Methods to tabulate or visually display results of individual studies and syntheses."),
    ("13d", "Methods", "Synthesis methods — synthesis", "Methods used to synthesise results and rationale; for meta-analysis, model(s), heterogeneity methods and software."),
    ("13e", "Methods", "Synthesis methods — heterogeneity", "Methods to explore possible causes of heterogeneity (subgroup analysis, meta-regression)."),
    ("13f", "Methods", "Synthesis methods — sensitivity", "Sensitivity analyses conducted to assess robustness of the synthesised results."),
    ("14", "Methods", "Reporting bias assessment", "Methods to assess risk of bias due to missing results (reporting biases)."),
    ("15", "Methods", "Certainty assessment", "Methods to assess certainty (confidence) in the body of evidence (e.g. GRADE)."),
    ("16a", "Results", "Study selection", "Results of search and selection, ideally with a flow diagram."),
    ("16b", "Results", "Study selection — exclusions", "Cite studies that might appear to meet the criteria but were excluded, and explain why."),
    ("17", "Results", "Study characteristics", "Cite each included study and present its characteristics."),
    ("18", "Results", "Risk of bias in studies", "Present assessments of risk of bias for each included study."),
    ("19", "Results", "Results of individual studies", "For all outcomes, summary statistics for each group and an effect estimate with precision, ideally with forest plots."),
    ("20a", "Results", "Results of syntheses — characteristics", "Briefly summarise characteristics and risk of bias among contributing studies."),
    ("20b", "Results", "Results of syntheses — statistical", "Results of all statistical syntheses: summary estimate, precision, heterogeneity measures."),
    ("20c", "Results", "Results of syntheses — heterogeneity", "Results of investigations of possible causes of heterogeneity."),
    ("20d", "Results", "Results of syntheses — sensitivity", "Results of sensitivity analyses."),
    ("21", "Results", "Reporting biases", "Assessments of risk of bias due to missing results for each synthesis."),
    ("22", "Results", "Certainty of evidence", "Assessments of certainty in the body of evidence for each outcome."),
    ("23a", "Discussion", "Interpretation", "General interpretation of the results in the context of other evidence."),
    ("23b", "Discussion", "Limitations of the evidence", "Limitations of the evidence included in the review."),
    ("23c", "Discussion", "Limitations of the review", "Limitations of the review processes used."),
    ("23d", "Discussion", "Implications", "Implications for practice, policy and future research."),
    ("24a", "Other information", "Registration", "Registration information (register name and number) or state not registered."),
    ("24b", "Other information", "Protocol", "Where the protocol can be accessed, or state none was prepared."),
    ("24c", "Other information", "Amendments", "Describe and explain amendments to registration or protocol."),
    ("25", "Other information", "Support", "Sources of financial or non-financial support and role of funders."),
    ("26", "Other information", "Competing interests", "Declare competing interests of review authors."),
    ("27", "Other information", "Availability of data, code and other materials", "Which materials are publicly available and where: data extraction forms, extracted data, analytic code."),
]

# ---------------------------------------------------------------- PRISMA-ScR (Tricco et al., Ann Intern Med 2018)
PRISMA_SCR = [
    ("1", "Title", "Title", "Identify the report as a scoping review."),
    ("2", "Abstract", "Structured summary", "Background, objectives, eligibility criteria, sources of evidence, charting methods, results, and conclusions."),
    ("3", "Introduction", "Rationale", "Rationale in the context of what is already known; explain why the questions lend themselves to a scoping review approach."),
    ("4", "Introduction", "Objectives", "Explicit statement of the questions and objectives with reference to key elements (population, concept, context)."),
    ("5", "Methods", "Protocol and registration", "Whether a protocol exists, where it can be accessed, and registration information."),
    ("6", "Methods", "Eligibility criteria", "Characteristics of the sources of evidence used as eligibility criteria, with rationale."),
    ("7", "Methods", "Information sources", "All information sources in the search and the date the most recent search was executed."),
    ("8", "Methods", "Search", "Full electronic search strategy for at least one database, including limits, so it could be repeated."),
    ("9", "Methods", "Selection of sources of evidence", "Process for selecting sources of evidence (screening and eligibility)."),
    ("10", "Methods", "Data charting process", "Methods of charting data, whether charting forms were calibrated and tested, independence, processes for obtaining and confirming data."),
    ("11", "Methods", "Data items", "List and define all variables for which data were sought and any assumptions and simplifications."),
    ("12", "Methods", "Critical appraisal of individual sources of evidence (optional)", "If done, the rationale, methods and how the information was used."),
    ("13", "Methods", "Synthesis of results", "Methods of handling and summarising the data that were charted."),
    ("14", "Results", "Selection of sources of evidence", "Numbers screened, assessed for eligibility and included, with reasons for exclusions, ideally in a flow diagram."),
    ("15", "Results", "Characteristics of sources of evidence", "For each source, the characteristics for which data were charted, with citations."),
    ("16", "Results", "Critical appraisal within sources of evidence (optional)", "If done, present data on critical appraisal of included sources."),
    ("17", "Results", "Results of individual sources of evidence", "For each included source, relevant data charted that relate to the review questions and objectives."),
    ("18", "Results", "Synthesis of results", "Summarise and/or present the charting results as they relate to the review questions and objectives."),
    ("19", "Discussion", "Summary of evidence", "Summarise main results, link to questions and objectives, consider relevance to key groups."),
    ("20", "Discussion", "Limitations", "Discuss the limitations of the scoping review process."),
    ("21", "Discussion", "Conclusions", "General interpretation with respect to objectives, potential implications and next steps."),
    ("22", "Funding", "Funding", "Sources of funding for the included sources of evidence and for the scoping review, and the role of funders."),
]

CHECKLISTS = {"PRISMA 2020": PRISMA_2020, "PRISMA-ScR": PRISMA_SCR}

# Modules: rob (critical appraisal), grade, meta (meta-analysis), map (evidence map)
REVIEW_TYPES = {
    "systematic_review": {
        "name": "Systematic review",
        "framework": "PICO",
        "reporting": "PRISMA 2020",
        "modules": {"rob": "required", "grade": "required", "meta": "optional", "map": "optional"},
        "rob_tools": ["rob2", "robins_i", "nos_cohort", "quadas2", "casp_qual"],
        "unit": "studies",
        "reviewers": 2,
        "guidance": [
            "Register the protocol (e.g. PROSPERO) before screening.",
            "Two reviewers screen independently at title/abstract and full text; conflicts adjudicated.",
            "Assess risk of bias of every included study with a design-appropriate tool (RoB 2 for RCTs, ROBINS-I for non-randomised intervention studies).",
            "Rate certainty of evidence per outcome with GRADE.",
            "Synthesise narratively (SWiM) or by meta-analysis where studies are sufficiently similar.",
            "Report with PRISMA 2020, including the flow diagram and full search strategies.",
        ],
    },
    "meta_analysis": {
        "name": "Systematic review with meta-analysis",
        "framework": "PICO",
        "reporting": "PRISMA 2020",
        "modules": {"rob": "required", "grade": "required", "meta": "required", "map": "optional"},
        "rob_tools": ["rob2", "robins_i", "nos_cohort", "quadas2"],
        "unit": "studies",
        "reviewers": 2,
        "guidance": [
            "All systematic review requirements apply (protocol, dual screening, risk of bias, GRADE).",
            "Pre-specify effect measures, model (random effects: REML; consider Hartung–Knapp), and heterogeneity assessment (I², τ², prediction interval).",
            "Pre-specify subgroup and sensitivity analyses (e.g. excluding high risk-of-bias studies, leave-one-out).",
            "Assess small-study effects / publication bias with funnel plots and Egger's test when ≥10 studies.",
            "Report all syntheses (PRISMA 2020 items 13 and 20) and share data and code (item 27).",
        ],
    },
    "prevalence_review": {
        "name": "Systematic review of prevalence (with meta-analysis)",
        "framework": "CoCoPop",
        "reporting": "PRISMA 2020",
        "modules": {"rob": "required", "grade": "optional", "meta": "required", "map": "optional"},
        "rob_tools": ["nos_cohort"],
        "unit": "studies",
        "reviewers": 2,
        "guidance": [
            "Use the CoCoPop framework and appraise studies with a prevalence-appropriate tool (add it under Risk of bias → Custom tool).",
            "Pool proportions with a variance-stabilising transformation (logit or Freeman–Tukey double arcsine) under a random-effects model.",
            "Expect high I² in prevalence data; report prediction intervals and explore heterogeneity by subgroup (region, period, setting).",
            "Report with PRISMA 2020.",
        ],
    },
    "scoping_review": {
        "name": "Scoping review",
        "framework": "PCC",
        "reporting": "PRISMA-ScR",
        "modules": {"rob": "optional", "grade": "off", "meta": "off", "map": "required"},
        "rob_tools": ["casp_qual", "nos_cohort"],
        "unit": "sources of evidence",
        "reviewers": 2,
        "guidance": [
            "Follow JBI scoping review methodology; register or publish the protocol (e.g. OSF).",
            "Use the Population–Concept–Context (PCC) framework.",
            "Critical appraisal is generally not required (PRISMA-ScR items 12 and 16 are optional).",
            "Chart data with a piloted charting form; present results in descriptive tables and an evidence map.",
            "Do not pool effect estimates or grade certainty — scoping reviews map the evidence and identify gaps.",
            "Report with PRISMA-ScR.",
        ],
    },
    "rapid_review": {
        "name": "Rapid review",
        "framework": "PICO",
        "reporting": "PRISMA 2020",
        "modules": {"rob": "required", "grade": "optional", "meta": "optional", "map": "optional"},
        "rob_tools": ["rob2", "robins_i", "nos_cohort"],
        "unit": "studies",
        "reviewers": 1,
        "guidance": [
            "Follow Cochrane Rapid Reviews Methods Group guidance: document every streamlined step.",
            "Single-reviewer screening is acceptable with a second reviewer verifying exclusions (e.g. a 20% sample).",
            "Report with PRISMA 2020 and state the abbreviations used.",
        ],
    },
    "umbrella_review": {
        "name": "Umbrella review (review of reviews)",
        "framework": "PICO",
        "reporting": "PRISMA 2020",
        "modules": {"rob": "required", "grade": "optional", "meta": "optional", "map": "optional"},
        "rob_tools": [],
        "unit": "reviews",
        "reviewers": 2,
        "guidance": [
            "Include systematic reviews; appraise them with a review-level tool such as AMSTAR 2 (add it under Risk of bias → Custom tool).",
            "Manage overlap of primary studies across reviews (e.g. citation matrix, corrected covered area).",
            "Report with PRISMA 2020 (consider the PRIOR statement for overviews of reviews).",
        ],
    },
    "other": {
        "name": "Other evidence synthesis (narrative, mixed-methods, qualitative)",
        "framework": "PICO",
        "reporting": "PRISMA 2020",
        "modules": {"rob": "optional", "grade": "optional", "meta": "optional", "map": "optional"},
        "rob_tools": ["casp_qual", "rob2", "robins_i", "nos_cohort"],
        "unit": "studies",
        "reviewers": 2,
        "guidance": [
            "State the synthesis approach explicitly (e.g. SWiM for narrative synthesis, ENTREQ / thematic synthesis for qualitative, JBI convergent integrated for mixed methods).",
            "Choose the reporting guideline that matches the method and attach its checklist.",
        ],
    },
}


# Default exclusion reasons follow the review's question framework. They are only a starting list:
# owners edit them in Settings, and full-text reasons appear verbatim in the flow diagram.
EXCLUSION_REASONS = {
    "PICO": ["Wrong population", "Wrong intervention", "Wrong comparator", "Wrong outcome", "Wrong study design",
             "Full text not retrievable", "Not in English", "Duplicate publication"],
    "PCC": ["Wrong population", "Wrong concept", "Wrong context", "Wrong type of source",
            "Full text not retrievable", "Not in English", "Duplicate publication"],
    "CoCoPop": ["Wrong condition", "Wrong context or setting", "Wrong population",
                "Prevalence or incidence not reported (or not extractable)", "Wrong study design (e.g. case series, non-random sample)",
                "Full text not retrievable", "Not in English", "Duplicate publication"],
}
EXCLUSION_REASONS_BY_TYPE = {
    "umbrella_review": ["Not a systematic review", "Wrong population", "Wrong intervention", "Wrong outcome",
                        "Superseded by a more recent update", "Full text not retrievable", "Not in English", "Duplicate publication"],
}


def exclusion_reasons(key: str) -> list:
    return list(EXCLUSION_REASONS_BY_TYPE.get(key) or EXCLUSION_REASONS[review_type(key)["framework"]])


def review_type(key: str) -> dict:
    return REVIEW_TYPES.get(key or "systematic_review", REVIEW_TYPES["systematic_review"])


def framework_text(project: dict, framework: dict) -> str:
    """Flatten the structured question into text (used for ranking and AI prompts)."""
    fw = FRAMEWORKS[review_type(project.get("review_type"))["framework"]]
    parts = []
    for key, label, _ in fw["fields"]:
        v = (framework or {}).get(key, "").strip()
        if v:
            parts.append(f"{label}: {v}")
    return "\n".join(parts)


# Default extraction (or, for scoping reviews, data-charting) fields per review type
EXTRACTION_TEMPLATES = {
    "default": [
        ("Country", "text", [], "Separate several with ;"), ("Study design", "select", ["RCT", "Cluster RCT", "Non-randomised trial", "Cohort", "Case-control", "Cross-sectional", "Qualitative", "Mixed methods", "Other"], ""),
        ("Setting", "text", [], ""), ("Sample size (total N)", "number", [], "Number randomised / enrolled"),
        ("Population", "longtext", [], "Inclusion criteria, age, sex"), ("Intervention / exposure", "longtext", [], ""),
        ("Comparator", "longtext", [], ""), ("Primary outcome", "text", [], ""),
        ("Follow-up duration", "text", [], ""), ("Key results", "longtext", [], "Effect estimates with 95% CI"),
        ("Funding source", "text", [], ""), ("Conflicts of interest declared", "boolean", [], ""),
    ],
    "scoping_review": [
        ("Country", "text", [], "Separate several with ;"), ("WHO region", "select", ["African", "Americas", "South-East Asian", "European", "Eastern Mediterranean", "Western Pacific", "Multiple / global"], ""),
        ("Type of evidence source", "select", ["Primary research", "Systematic review", "Other review", "Guideline / policy", "Grey literature", "Other"], ""),
        ("Study design", "text", [], ""), ("Population", "longtext", [], ""), ("Concept", "text", [], "Separate several with ;"),
        ("Context / setting", "text", [], "Separate several with ;"), ("Outcomes / findings reported", "text", [], "Separate several with ;"),
        ("Key findings relevant to the review question", "longtext", [], ""), ("Research gaps noted by authors", "longtext", [], ""),
    ],
    "prevalence_review": [
        ("Country", "text", [], ""), ("WHO region", "select", ["African", "Americas", "South-East Asian", "European", "Eastern Mediterranean", "Western Pacific", "Multiple / global"], ""),
        ("Setting", "select", ["Community", "Hospital", "Primary care", "School", "Workplace", "Other"], ""),
        ("Study design", "select", ["Cross-sectional", "Cohort", "Other"], ""), ("Data collection period", "text", [], ""),
        ("Population", "longtext", [], ""), ("Case definition / diagnostic method", "text", [], ""),
        ("Sample size (N)", "number", [], ""), ("Number of cases (n)", "number", [], ""), ("Prevalence (%)", "number", [], "As reported"),
        ("Funding source", "text", [], ""),
    ],
}
