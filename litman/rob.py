"""Built-in risk-of-bias / quality-appraisal templates.

Domain names follow the published tools; signalling questions are summarised
as hints — reviewers should consult the full guidance documents.
"""

BUILTIN = {
    "rob2": {
        "name": "RoB 2 (randomised trials)",
        "judgments": ["Low", "Some concerns", "High"],
        "overall": ["Low", "Some concerns", "High"],
        "domains": [
            {"key": "d1", "name": "D1 Randomisation process", "hint": "Random sequence? Allocation concealed? Baseline imbalances suggesting a problem?"},
            {"key": "d2", "name": "D2 Deviations from intended interventions", "hint": "Blinding of participants/carers; deviations due to trial context; appropriate analysis (ITT)?"},
            {"key": "d3", "name": "D3 Missing outcome data", "hint": "Data available for (nearly) all participants? Evidence result not biased? Missingness depends on true value?"},
            {"key": "d4", "name": "D4 Measurement of the outcome", "hint": "Appropriate method? Differed between groups? Assessors aware of allocation?"},
            {"key": "d5", "name": "D5 Selection of the reported result", "hint": "Pre-specified analysis plan? Selected from multiple outcome measurements or analyses?"},
        ],
    },
    "robins_i": {
        "name": "ROBINS-I (non-randomised studies of interventions)",
        "judgments": ["Low", "Moderate", "Serious", "Critical", "No information"],
        "overall": ["Low", "Moderate", "Serious", "Critical", "No information"],
        "domains": [
            {"key": "d1", "name": "Bias due to confounding", "hint": "Potential confounding controlled for? Time-varying confounding?"},
            {"key": "d2", "name": "Bias in selection of participants", "hint": "Selection related to intervention and outcome? Start of follow-up coincides with intervention?"},
            {"key": "d3", "name": "Bias in classification of interventions", "hint": "Intervention groups clearly defined? Recorded at start?"},
            {"key": "d4", "name": "Bias due to deviations from intended interventions", "hint": "Deviations beyond usual practice? Balanced across groups?"},
            {"key": "d5", "name": "Bias due to missing data", "hint": "Outcome data available for nearly all? Excluded for missing intervention/confounder data?"},
            {"key": "d6", "name": "Bias in measurement of outcomes", "hint": "Assessors aware of intervention received? Comparable methods across groups?"},
            {"key": "d7", "name": "Bias in selection of the reported result", "hint": "Selected from multiple outcomes, analyses or subgroups?"},
        ],
    },
    "nos_cohort": {
        "name": "Newcastle–Ottawa Scale (cohort)",
        "judgments": ["★", "★★", "No star"],
        "overall": ["Good", "Fair", "Poor"],
        "domains": [
            {"key": "s1", "name": "Selection: representativeness of exposed cohort", "hint": "Truly or somewhat representative → ★"},
            {"key": "s2", "name": "Selection: selection of non-exposed cohort", "hint": "Drawn from same community → ★"},
            {"key": "s3", "name": "Selection: ascertainment of exposure", "hint": "Secure record or structured interview → ★"},
            {"key": "s4", "name": "Selection: outcome not present at start", "hint": "Demonstrated → ★"},
            {"key": "c1", "name": "Comparability of cohorts", "hint": "Controls for most important factor → ★; any additional factor → ★★"},
            {"key": "o1", "name": "Outcome: assessment of outcome", "hint": "Independent blind assessment or record linkage → ★"},
            {"key": "o2", "name": "Outcome: follow-up long enough", "hint": "Adequate for outcome to occur → ★"},
            {"key": "o3", "name": "Outcome: adequacy of follow-up", "hint": "Complete, or loss unlikely to introduce bias → ★"},
        ],
    },
    "quadas2": {
        "name": "QUADAS-2 (diagnostic accuracy)",
        "judgments": ["Low", "High", "Unclear"],
        "overall": ["Low", "High", "Unclear"],
        "domains": [
            {"key": "d1", "name": "Patient selection", "hint": "Consecutive/random sample? Case-control avoided? Inappropriate exclusions avoided?"},
            {"key": "d2", "name": "Index test", "hint": "Interpreted without knowledge of reference standard? Threshold pre-specified?"},
            {"key": "d3", "name": "Reference standard", "hint": "Likely to correctly classify? Interpreted blind to index test?"},
            {"key": "d4", "name": "Flow and timing", "hint": "Appropriate interval? All received same reference standard? All included in analysis?"},
        ],
    },
    "casp_qual": {
        "name": "CASP (qualitative studies)",
        "judgments": ["Yes", "Can't tell", "No"],
        "overall": ["High quality", "Moderate quality", "Low quality"],
        "domains": [
            {"key": "q1", "name": "Clear statement of aims?", "hint": ""},
            {"key": "q2", "name": "Qualitative methodology appropriate?", "hint": ""},
            {"key": "q3", "name": "Research design appropriate?", "hint": ""},
            {"key": "q4", "name": "Recruitment strategy appropriate?", "hint": ""},
            {"key": "q5", "name": "Data collected in a way that addressed the issue?", "hint": ""},
            {"key": "q6", "name": "Researcher–participant relationship considered?", "hint": ""},
            {"key": "q7", "name": "Ethical issues taken into consideration?", "hint": ""},
            {"key": "q8", "name": "Data analysis sufficiently rigorous?", "hint": ""},
            {"key": "q9", "name": "Clear statement of findings?", "hint": ""},
            {"key": "q10", "name": "How valuable is the research?", "hint": ""},
        ],
    },
}
