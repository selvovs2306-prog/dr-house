# Dr. House — features and how they work

**Dr. House finds the hidden root cause of a patient’s symptoms when the obvious diagnosis is
wrong, and shows the evidence for every step.**

It is a decision-support board for doctors. It does not replace the doctor: it doubts the
first idea, looks for causes in time, notices when sources disagree, asks for the evidence it
is missing and explains every conclusion in plain sentences.

> All patients in this project are synthetic. Dr. House is a hackathon prototype, not a
> medical device, and must not be used for real clinical decisions.

## Contents

1. [The problem](#1-the-problem)
2. [How a case goes through the system](#2-how-a-case-goes-through-the-system)
3. [Input: demo cases and the doctor’s note](#3-input-demo-cases-and-the-doctors-note)
4. [The reasoning engine](#4-the-reasoning-engine)
5. [The evidence chain](#5-the-evidence-chain)
6. [The hypothesis board](#6-the-hypothesis-board)
7. [Where AI is used, and where it is not](#7-where-ai-is-used-and-where-it-is-not)
8. [The knowledge base](#8-the-knowledge-base)
9. [Quality: how we tested it](#9-quality-how-we-tested-it)
10. [Limits](#10-limits)
11. [Running it](#11-running-it)

---

## 1. The problem

A 68-year-old woman has a fast heart rate, blurred vision, a mild fever, dry flushed skin and
confusion. The doctors think of a viral infection or an arrhythmia and treat both. Nothing
helps.

The real cause: atropine eye drops, started two days before the symptoms and absorbed into the
blood (anticholinergic poisoning). The patient said she takes “no new medications”, because eye
drops did not feel like medicine to her. The pharmacy record says otherwise.

This is the pattern Dr. House is built for:

- **Anchoring bias.** The first diagnosis sticks, even when it does not explain everything.
- **Incomplete data.** The key fact (a medication, an exposure, a lab test) is missing.
- **Contradictory data.** The patient’s words and the records disagree.

## 2. How a case goes through the system

```
 Doctor’s note (free text)          Demo case (structured)
            │                                │
            ▼                                │
 1. UNDERSTAND   AI + offline parser turn    │
                 text into known codes,      │
                 dates are computed by code  │
            │                                │
            └──────────────┬─────────────────┘
                           ▼
 2. REASON       deterministic engine scores every disease
                 in the knowledge base (no AI inside)
                           │
                           ▼
 3. CHALLENGE    verdict on the doctors’ diagnosis:
                 supported / doubtful / rejected
                           │
                           ▼
 4. ASK          next best step: request records,
                 or the test that separates the top two
                           │
                           ▼
 5. EXPLAIN      hypothesis board + evidence chain
                 (+ a short plain-language summary)
                           │
                 new data arrives (pharmacy, lab) ──► back to step 2
```

The loop at the end matters: Dr. House is meant to be used while a case unfolds. When new
records arrive, one click adds them and the whole ranking is recalculated.

## 3. Input: demo cases and the doctor’s note

### Demo cases

Ready-made synthetic patients. Each one has findings (symptoms, exam results, lab tests), each
with its **source** and **reliability**, medications and exposures with start dates, the
doctors’ initial diagnosis and the treatment tried so far. Some data is **hidden** at the start
and arrives with a button (“Add pharmacy records”, “Add lab results”), so you can see how the
reasoning changes when new evidence comes in.

### The doctor’s note

A doctor can describe a patient in their own words, in **English, Slovak or Russian**. Dr. House
recognises:

| What | Example |
|---|---|
| Symptoms and signs | “fast heart rate, dry skin, confused” |
| Absent signs | “no sweating”, “no sputum” |
| Normal test results | “blood pressure normal on repeated measurement”, “normal HbA1c” |
| Age, sex, temperature | “68-year-old woman”, “37.9 °C” |
| The doctors’ suspected diagnosis | “suspected viral infection” |
| Treatment tried and its result | “antibiotics didn’t help” |
| Medications and exposures **with a start date** | “atropine eye drops started 2 days before the symptoms”, “lisinopril 3 weeks ago”, “smoker for 20 years”, “since 2025” |
| Where a fact comes from | “pharmacy records show…” → source *pharmacy* |

The note is processed in three steps: (1) the doctor writes, (2) the doctor **reviews** what
was recognised (recognised items as cards, unrecognised fragments listed separately), (3) the
hypothesis board opens for this patient. Nothing goes into the reasoning without the doctor
seeing it first.

A medication without a date is shown with a warning: without a date the engine cannot check
whether it fits the time window (see 4.6).

## 4. The reasoning engine

### Principles

- **Deterministic.** Plain Python, no AI and no network inside the engine. The same input
  always gives the same output, so every result can be reproduced and checked.
- **Every point has a reason.** Each part of a score writes a sentence into the evidence chain.
  If something cannot be explained in a sentence, it is not in the score.
- **Every disease is a hypothesis.** The engine does not start from the doctors’ diagnosis. It
  scores every disease in the knowledge base the same way, and the doctors’ diagnosis is
  just one of them.
- **No guessing.** If a hypothesis needs a cause that has not been found, the engine says what
  to look for instead of ranking it on top.

### 4.1 What a disease explains, and what it leaves unexplained

For every disease the knowledge base lists its **typical** findings and its **confirming**
tests. A finding that matches counts **for** the disease. An abnormal finding that the disease
does not explain counts **against** it, at half weight. A disease that explains five of five
symptoms beats one that explains three and leaves two hanging.

### 4.2 Source reliability

Not all facts are equally trustworthy. Every finding carries a reliability from 0 to 1, and it
multiplies everything that finding contributes:

| Source | Typical reliability |
|---|---|
| Pharmacy records, lab results, electronic health records | 0.95 |
| Physical examination | about 0.9 |
| The patient’s own words | 0.7 |

### 4.3 Findings that contradict a disease

Some findings speak directly against a disease. Sweating, for example, is not expected in
anticholinergic poisoning (the skin is dry). Such a finding costs the disease a full point,
twice the cost of an unexplained finding. Normal test results that speak against a disease
weigh even more (see 4.5).

### 4.4 Absent signs

“No sweating” is information too. If a sign that a disease usually causes is reported as
absent, that is a weak argument against the disease (half weight). If the absent sign is one of
the disease’s confirming signs, it is a strong argument against it. If the absent sign is one
that would argue *against* the disease, its absence fits the disease.

### 4.5 Rule-out tests

A normal result of a disease’s confirming test nearly excludes the disease: a normal HbA1c or
fasting glucose for type 2 diabetes, repeatedly normal blood pressure for hypertension, a
normal eGFR for chronic kidney disease. Such a result costs three times as much as an ordinary
contradiction (×3), because that is how doctors use these tests.

### 4.6 Causes in time: medications and exposures

A medication or exposure counts as a cause **only if it started inside the right time window
before the symptoms**. Atropine eye drops started 2 days before the symptoms fit. The same
drops started 3 months earlier do not. Each cause has its own window in the knowledge base:

| Cause | Can cause | Window before symptoms |
|---|---|---|
| Atropine eye drops | anticholinergic poisoning | 1–4 days |
| Scopolamine, diphenhydramine, tricyclic antidepressants | anticholinergic poisoning (the last two also arrhythmia) | 1–7 days |
| Lisinopril, enalapril, captopril (ACE inhibitors) | ACE inhibitor cough | 10–30 days |
| Ibuprofen (long-term) | chronic kidney disease | over 1 year |
| Ibuprofen | hypertension | 0–60 days |
| Pseudoephedrine | hypertension | 1–7 days |
| Prednisone | hypertension, type 2 diabetes | 30–365 days |
| Oral contraceptives | hypertension | 30–365 days |
| Azithromycin | arrhythmia | 1–7 days |
| Cigarette smoking, occupational dust | COPD | any time before (chronic exposure) |

A cause found in its window gives the disease a large bonus, and the evidence chain names the
exact dates (“started 2026-11-10, symptoms since 2026-11-12 — 2 days later”). A drug outside
its window, or a drug that cannot cause this disease, gives nothing.

### 4.7 Sources that contradict each other

If the patient says “no new medications” but the pharmacy reports a new drug, Dr. House shows
the conflict and **halves the reliability of everything the patient said**, then recalculates.
The patient is not lying on purpose; people often forget eye drops, creams or supplements. The
records are simply more reliable.

### 4.8 Treatment that did not help

If a disease was treated and the treatment had no effect, that is evidence against the disease.
It does not exclude it, but it lowers its score by one point.

### 4.9 How common a disease is

Common diseases get a small head start (+0.5). Rare ones get none. This keeps the system from
jumping to an exotic diagnosis on thin evidence, but a well-supported rare disease still wins
easily.

### 4.10 The exposure gate: no cause, no first place

Some diseases only happen when there is a cause, for example poisoning (a drug) or ACE inhibitor
cough (an ACE inhibitor). If no such cause has been found, the disease gets a penalty **and is
capped below the best ordinary hypothesis**, even if it explains the symptoms perfectly.

Instead of guessing, the engine then recommends **requesting medication records** (pharmacy or
electronic health records). In the demo this is the moment to press “Add pharmacy records”:
the drug appears, the cause is found, and the poisoning moves to first place.

### 4.11 Root cause: when one disease causes another

Diseases can cause other diseases: type 2 diabetes and hypertension can damage the kidneys, and
kidney disease can raise blood pressure. The knowledge base records these links.

If a disease that can cause another one is confirmed by **two independent proofs** (two
different positive tests, or one test plus a known cause such as a drug), the engine treats it
as the root cause. It then also explains the findings of its consequence, and ranks above it.
The consequence gets the note *“consequence, not the root cause”*. With only one proof, the
engine says *“a second confirm test or a known cause is needed”* and does not make the jump.

Example: kidney disease findings plus a high HbA1c **and** a high fasting glucose → type 2
diabetes is named as the root cause. Kidney findings plus only one diabetes test → kidney
disease stays first, and the engine asks for a second test.

### 4.12 Verdict on the doctors’ diagnosis

The doctors’ initial diagnosis is scored like every other hypothesis and gets a verdict:

| Verdict | Meaning |
|---|---|
| **Supported** | It is first and explains everything. |
| **Doubtful** | It is first, but something is unexplained, contradicts it, or its treatment failed. |
| **Rejected** | Another hypothesis ranks higher. The evidence chain says what it does not explain. |
| **Not in the knowledge base** | It cannot be scored. It is still shown, not silently dropped. |

### 4.13 Next best step

The engine always suggests one thing to do next:

- **Request records** (pharmacy / health records) if a hypothesis in the top three fits the
  findings as well as the leader but its cause has not been found. This comes first.
- Otherwise, **the test that separates the top two**: a sign or test expected in one of them but
  not in the other, which has not been checked yet. Example: dilated pupils are expected in
  anticholinergic poisoning but not in a viral infection.

### 4.14 From points to percentages

All parts above add up to a raw score:

```
score =   Σ reliability of explained findings
        − 0.5 × Σ reliability of unexplained findings
        − 1.0 × Σ reliability of contradicting findings
              (a normal test result counts ×3, an absent typical sign ×0.5)
        + 1.5 if a cause was found in its time window
        − 1.0 if its treatment had no effect
        − 1.5 if it needs a cause and none was found
        + 0.5 if the disease is common
```

The raw scores are turned into percentages that add up to 100% (softmax). The percentages show
**relative confidence between the hypotheses**, not a calibrated medical probability.

## 5. The evidence chain

Every hypothesis comes with a list of concrete sentences, with facts and dates. Real output for
the atropine patient after the pharmacy record is added:

1. *atropine_eye_drops started 2026-11-10 (source: pharmacy), symptoms since 2026-11-12 — 2 days later*
2. *According to the KB, atropine_eye_drops causes anticholinergic_toxicity*
3. *anticholinergic_toxicity explains 5 of 5 abnormal findings: tachycardia, blurred_vision, fever 37.9C, dry_flushed_skin, confusion*
4. *Anchor diagnosis viral_infection does not explain blurred_vision, dry_flushed_skin, confusion; its treatment had no effect → rejected*

And for a root-cause case (diabetes behind kidney disease):

- *Positive hba1c 7.9%, fasting_glucose 142mg/dL confirm type_2_diabetes_mellitus; according to the KB, type_2_diabetes_mellitus can cause chronic_kidney_disease → it also explains leg_edema, elevated_bp, foamy_urine, nausea, egfr, acr*
- *Anchor diagnosis chronic_kidney_disease is a consequence, not the root cause*

A doctor can check every line against the patient’s data. Nothing in the ranking is hidden.

## 6. The hypothesis board

The interface is one screen in three columns: **Patient · Hypothesis board · Evidence chain**.

- **Patient:** findings with their source (exam, patient, pharmacy, lab), medications and
  exposures, treatment so far and a timeline. Newly added data is marked **NEW**.
- **Initial diagnosis card:** the doctors’ diagnosis with its verdict and what it does not explain.
- **Hypotheses** ranked by percentage. Every symptom is marked as ✓ explained, × contradicting
  or · not explained by that hypothesis. A badge shows **“Cause not found”** when a needed cause
  is missing.
- **Before and after:** when new data arrives, each hypothesis shows its rank change
  (“↑ Rank 02 → 01”) and its percentage before the new data, with an animated bar.
- **Evidence chain** with highlighted codes and dates, **source conflicts**, and
  **“What to check next”**.
- **Plain-language summary** of the result (see section 7).
- **“LLM also suggests”:** conditions outside the knowledge base that the AI thinks are worth
  considering. They are shown separately and never scored.

## 7. Where AI is used, and where it is not

We use a large language model (gpt-oss-120b on the PERUN supercomputer, TU Košice) only at the
edges of the system. **It never decides the diagnosis.**

| AI does | Safeguard |
|---|---|
| Turns the doctor’s note into codes from the knowledge base | Codes that do not exist in the knowledge base are dropped. |
| Reads medications and their start dates | Dates are computed by code, not by the AI. If the rule-based parser understood a date, it wins. |
| Writes a 2–3 sentence plain-language summary | If the summary names a different leading hypothesis than the engine, it is thrown away and a template is shown instead. |
| Suggests extra conditions outside the knowledge base | Shown separately, never scored. |

**Offline mode.** If the AI is not available (no internet, no key, an error), a rule-based
parser built from the knowledge base takes over automatically: synonyms, negations (“no
sweating”), age, sex, temperature, medications and their dates. The whole demo works without
internet. When the AI does work, its result is completed with what the rule-based parser found.

## 8. The knowledge base

The medical knowledge lives in plain JSON files, separate from the code. Adding a disease or a
drug means adding an entry, not changing the program.

**Diseases (8):**

| Disease | Needs a found cause | Can be caused by |
|---|---|---|
| Anticholinergic poisoning | yes (a drug) | — |
| Viral infection | no | — |
| Arrhythmia | no | anticholinergic poisoning, chronic kidney disease |
| ACE inhibitor cough | yes (an ACE inhibitor) | — |
| Hypertension | no | chronic kidney disease |
| Type 2 diabetes mellitus | no | — |
| Chronic kidney disease | no | type 2 diabetes, hypertension |
| Chronic obstructive pulmonary disease (COPD) | no | — |

For each disease the knowledge base lists typical findings, findings that speak against it,
confirming tests and how common it is. The medical reference for each disease is in
[SOURCES.md](SOURCES.md). In total it covers **12 medications, 2 non-drug
exposures** (smoking, occupational dust) and **70 finding codes** (symptoms, signs and tests),
with display names in English and Slovak.

## 9. Quality: how we tested it

Results on 20 synthetic patients (`python evaluate.py`, full table in
[RESULTS.md](RESULTS.md)):

| Check | Result |
|---|---|
| True cause ranked first, all data revealed | **100%** (20 of 20) |
| One finding removed (141 variants) | 98% first, 100% in top 3 |
| Two findings removed | 95% first, 100% in top 3 |
| A misleading extra symptom added | 100% |
| Source reliability randomly lowered (×0.6–1.0) | 100% |
| An old medication outside its window added | 100% |
| A wrong medication inside its window added | 100% |
| Wrong initial diagnosis rejected | **17 of 17** |
| Correct initial diagnosis kept (control patients) | **3 of 3** |
| Hidden medication: asked for records, then found the cause | **5 of 5** |
| Found the cause once hidden data (records, labs) arrived | **14 of 14** |

**Before the hidden data arrives** the true cause is first in 65% and in the top three in 95%.
This is intended: when the key evidence is missing, the right answer is “request the records”,
not a lucky guess.

**Blind patients.** Three patients were written by a teammate and never used to tune anything.
The true cause is in the top three for all of them, and first for two of the three.

**Not tuned to our cases.** We changed every weight of the formula from half to double its
value. **6 of the 8 weights do not change any result at all**, and no change costs more than 1%
([SENSITIVITY.md](SENSITIVITY.md)). The results come from the structure of the reasoning, not
from carefully picked numbers.

**Automated tests:** 175 (engine, server, AI layer without network, interface).

## 10. Limits

- **Synthetic data only.** No real patients were used, and the system has not been evaluated
  by clinicians.
- **Small knowledge base.** 8 diseases. A disease that is not in the knowledge base cannot be
  ranked; it can only appear among the AI suggestions.
- **Percentages are not probabilities.** They compare hypotheses with each other.
- **Medical facts** in the knowledge base were compiled by our team from public medical
  references, listed in [SOURCES.md](SOURCES.md). They have not been reviewed by a clinician.

**Next steps:** a larger knowledge base with a source for every disease and time window,
evaluation with doctors on anonymised cases, and reading data directly from hospital,
pharmacy and lab systems.

## 11. Running it

```sh
pip install -r requirements.txt -r api/requirements.txt -r ui/requirements.txt
python -m streamlit run ui/app.py
```

The board opens at http://localhost:8501. The AI is optional: copy `.env.example` to `.env`
and add an OpenAI-compatible endpoint and key. Without it the offline parser is used.

There is also a REST server (FastAPI, `uvicorn api.main:app`, docs at
http://127.0.0.1:8000/docs) with endpoints to list cases, get the board, add hidden data,
diagnose a custom patient and parse free text. The engine can be run alone from the command
line: `python -m engine cases/atropine_01.json --reveal`.

More: [README.md](../README.md) (setup), [SOURCES.md](SOURCES.md) (medical references),
[RESULTS.md](RESULTS.md), [SENSITIVITY.md](SENSITIVITY.md), [examples/](examples/) (engine
outputs).
