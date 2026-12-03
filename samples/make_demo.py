"""Generate a small synthetic demo dataset: two overlapping database exports (RIS + BibTeX).

All records are fictitious and exist only to try the software.
"""
import random
from pathlib import Path

random.seed(7)
HERE = Path(__file__).parent
SURN = ["Smith", "Garcia", "Chen", "Okafor", "Müller", "Rossi", "Kowalski", "Tanaka", "Silva", "Nguyen", "Haddad", "Larsen", "Patel", "Brown", "Ivanova"]
REL = [
    ("Supervised exercise therapy versus usual care for chronic low back pain: a randomised controlled trial",
     "Background: Chronic low back pain is a leading cause of disability. Methods: We randomised {n} adults with chronic low back pain (>12 weeks) to 12 weeks of supervised exercise therapy or usual GP care. Primary outcome was pain intensity (0-10 NRS) at 12 weeks. Results: Exercise reduced pain by 1.4 points (95% CI 0.9 to 1.9) compared with usual care. Conclusions: Supervised exercise is effective for chronic low back pain."),
    ("Yoga compared with physiotherapy for chronic non-specific low back pain: randomised trial",
     "We conducted a randomised trial in {n} adults with chronic non-specific low back pain comparing a 12-week yoga programme with individual physiotherapy. Disability (RMDQ) at 12 weeks was the primary outcome. Yoga was non-inferior to physiotherapy."),
    ("Pilates for chronic low back pain: a multicentre randomised controlled trial",
     "Adults aged 18-65 with chronic low back pain (n={n}) were randomised to Pilates twice weekly or a waiting list. Pilates improved pain and function at 6 months."),
    ("Motor control exercise versus general exercise in chronic low back pain: an RCT",
     "Randomised controlled trial of {n} participants with chronic low back pain. Both groups improved; motor control exercise had slightly greater short-term effect on disability."),
    ("Walking programme for older adults with chronic low back pain: randomised trial",
     "Participants aged over 60 with chronic low back pain (n={n}) were randomised to a progressive walking programme or education. Pain decreased in the walking group at 6 months."),
    ("Effect of high-intensity resistance training on disability in chronic low back pain: randomized clinical trial",
     "In this randomized clinical trial, {n} adults with chronic low back pain received resistance training or low-intensity stretching for 16 weeks. Disability improved more with resistance training."),
    ("Aquatic exercise for chronic low back pain: a pragmatic randomised trial",
     "A pragmatic randomised trial with {n} participants comparing aquatic exercise with land-based exercise for chronic low back pain found similar improvements in pain."),
    ("Tai chi for chronic low back pain in adults: randomized controlled trial",
     "{n} adults with persistent low back pain were randomly allocated to tai chi or wait-list control for 10 weeks. Tai chi reduced bothersomeness of back pain."),
]
IRR = [
    ("Prevalence of low back pain among nurses: a cross-sectional survey", "Cross-sectional survey of {n} nurses reporting 12-month prevalence of low back pain of 64%. No intervention was studied."),
    ("Spinal manipulation for acute low back pain: a randomised trial", "We randomised {n} patients with acute low back pain (<6 weeks) to spinal manipulation or sham. Manipulation produced small short-term benefits."),
    ("Exercise for knee osteoarthritis: a randomised controlled trial", "Randomised trial in {n} adults with knee osteoarthritis comparing strengthening exercise with education."),
    ("Opioid prescribing trends for back pain in primary care, 2005-2020", "Retrospective cohort of {n} primary care patients showing declining opioid prescribing for back pain."),
    ("Cognitive functional therapy: a qualitative study of patient experiences", "Qualitative interviews with {n} people who received cognitive functional therapy for back pain."),
    ("Exercise therapy for chronic low back pain: a systematic review and meta-analysis", "Systematic review of 249 trials of exercise therapy for chronic low back pain. Exercise probably reduces pain compared with no treatment."),
    ("Lumbar fusion versus non-surgical care for chronic low back pain: cohort study", "Prospective cohort of {n} patients undergoing lumbar fusion or non-surgical care."),
    ("Mobile app-based exercise for neck pain: randomised controlled trial", "We randomised {n} office workers with neck pain to an app-based exercise programme or control."),
    ("Exercise in pregnancy-related pelvic girdle pain: randomised trial", "Randomised trial of {n} pregnant women with pelvic girdle pain comparing exercise with usual antenatal care."),
    ("Economic burden of low back pain in Europe: a modelling study", "Cost-of-illness model estimating productivity losses due to low back pain across 28 countries."),
    ("Massage therapy for chronic low back pain: a pilot non-randomised study", "Non-randomised pilot study in {n} participants receiving massage therapy."),
    ("Acupuncture versus sham acupuncture for chronic low back pain in adults", "Randomised sham-controlled trial of acupuncture in {n} adults with chronic low back pain."),
    ("Back school for occupational low back pain prevention", "Cluster-randomised trial of a back school programme in {n} healthy factory workers to prevent back pain."),
    ("Diagnostic accuracy of MRI for lumbar disc herniation", "Diagnostic accuracy study comparing MRI with surgical findings in {n} patients."),
]


def make(seed_titles, rel):
    recs = []
    for i, (t, a) in enumerate(seed_titles):
        n = random.randint(40, 400)
        year = random.randint(2008, 2024)
        authors = random.sample(SURN, random.randint(2, 5))
        recs.append({"title": t, "abstract": a.format(n=n), "year": year,
                     "authors": [f"{s}, {random.choice('ABCDEFGHJKLMNPRST')}." for s in authors],
                     "journal": random.choice(["Spine", "Pain", "BMJ", "J Physiother", "Eur Spine J", "Clin J Pain", "Lancet Rheumatol"]),
                     "doi": f"10.9999/demo.{year}.{100 + i + (0 if rel else 50)}", "relevant": rel})
    return recs


ALL = make(REL, True) + make(IRR, False)
random.shuffle(ALL)

# Database A (RIS): all records
with open(HERE / "demo_database_A.ris", "w") as f:
    for r in ALL:
        f.write("TY  - JOUR\n")
        for a in r["authors"]:
            f.write(f"AU  - {a}\n")
        f.write(f"TI  - {r['title']}\nAB  - {r['abstract']}\nPY  - {r['year']}\nJO  - {r['journal']}\nDO  - {r['doi']}\nKW  - low back pain\nER  - \n\n")

# Database B (BibTeX): overlaps ~60%, some without DOI and with slightly different titles
with open(HERE / "demo_database_B.bib", "w") as f:
    for i, r in enumerate(ALL):
        if i % 5 in (1, 3):
            continue
        title = r["title"]
        doi = r["doi"]
        if i % 5 == 2:
            doi = ""
            title = title.replace(":", " -").replace("randomised", "randomized") + "."
        f.write(f"@article{{rec{i},\n  author = {{{' and '.join(r['authors'])}}},\n  title = {{{title}}},\n"
                f"  journal = {{{r['journal']}}},\n  year = {{{r['year']}}},\n" + (f"  doi = {{{doi}}},\n" if doi else "")
                + f"  abstract = {{{r['abstract']}}}\n}}\n\n")
print("wrote", len(ALL), "records")
