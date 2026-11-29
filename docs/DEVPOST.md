# Devpost texts (copy-paste)

## Elevator pitch (tagline)

Recommended:

> Dr. House finds the hidden root cause when the obvious diagnosis is wrong — and shows the evidence step by step.

Alternatives:

> An explainable diagnostic assistant that challenges the first diagnosis and hunts for the hidden cause in noisy patient data.

> When treatment doesn't work, Dr. House asks why: hypothesis ranking, source conflicts and a clear chain of evidence.

---

## About the project

## Inspiration
Every doctor knows the trap: a patient arrives with a fast heart rate, blurred vision, a mild fever, dry flushed skin and confusion. It looks like a viral infection, the treatment doesn't help — and the real cause is something nobody asked about. In our reference case it was atropine eye drops started two days earlier, absorbed systemically. The patient didn't mention them because "eye drops aren't medicine", and the pharmacy record contradicted her words.

Missed and delayed diagnoses often come from **anchoring bias** — sticking to the first idea — and from incomplete or contradictory data. We wanted a tool that does what a good diagnostician does: doubt the obvious, look for the cause in time, notice when sources disagree, and explain every step.

## What it does
Dr. House is a decision-support board for doctors (synthetic data only, not a medical device):

- **Ranks hypotheses** for every disease in its knowledge base: what each one explains, what contradicts it and what it leaves unexplained, weighted by how reliable each source is (lab and pharmacy > examination > the patient's words).
- **Challenges the initial diagnosis** with a clear verdict — *supported*, *doubtful* or *rejected* — and says why ("does not explain blurred vision and dry skin; treatment had no effect").
- **Looks for causes in time**: a medication or exposure only counts if it started inside the right window before the symptoms (atropine 1–4 days, ACE inhibitors 10–30 days, smoking years).
- **Catches conflicting sources**: "patient denies new medications" vs a pharmacy record lowers trust in the patient's statements.
- **Finds root causes, not just labels**: diabetes confirmed by two tests (or a test plus a known cause) is ranked above the kidney disease it causes — one test alone only triggers "a second test is needed".
- **Asks for the missing evidence**: if a toxic syndrome fits but no cause is known, it doesn't guess — it recommends requesting pharmacy records. One click adds them and the ranking updates live.
- **Shows a step-by-step evidence chain** with concrete facts and dates for every conclusion.
- **Reads free-text doctor's notes** (English, Russian, Slovak): symptoms, absent signs ("no sweating"), normal tests, age, sex, and medications with their start dates.
- **Widens the view**: an LLM suggests extra conditions outside the knowledge base, shown separately and never scored.

## How we built it
- **Reasoning engine (Python, standard library only):** deterministic — the same input always gives the same output. Every score component writes a line into the evidence chain. No LLM inside the engine.
- **LLM layer:** open models on the PERUN supercomputer (TU Košice) through an OpenAI-compatible API (`gpt-oss-120b`). The LLM only translates text into knowledge-base codes, retells the engine's result and suggests extra conditions. Every LLM output is validated: invented codes are dropped, dates are computed by code, and an explanation that contradicts the engine's ranking is rejected.
- **Offline fallback:** a rule-based parser built automatically from the knowledge base (synonyms, negations, dates), so the demo works without internet.
- **Server:** FastAPI. **Interface:** Streamlit — a three-column board (patient · hypotheses · evidence chain) with rank-change animations.
- **Quality:** 175 automated tests, an evaluation suite with corrupted copies of every case, blind cases from a teammate, and a weight-sensitivity analysis.

## Challenges we ran into
- **Making the engine wait for evidence.** A toxic syndrome explained every symptom and won even without any cause. We added an exposure gate: a cause-less hypothesis can't lead — the system asks for records instead.
- **The LLM misreported our own result.** In an early version the summary named the wrong leading hypothesis. Now the summary is checked against the engine's ranking and replaced by a template if it disagrees. Same lesson for dates: the LLM miscounted "4 weeks ago", so dates are computed by code.
- **Data across four people.** Formats drifted (new field names, double negatives, medications outside their windows). We added strict validation, clear error messages and a written guide for writing cases.
- **Avoiding overfitting.** With a small dataset, tuning weights would just fit our own cases. Instead we measured sensitivity: results hold when each weight is halved or doubled.
- **Real-world UI bugs:** browser translators crashed the React-based UI, and dark OS themes made inputs unreadable — both fixed.

## Accomplishments that we're proud of
- On 20 synthetic cases the true cause is **#1 in 100%** once all data is in — and it stays at 95–100% with missing findings, a misleading symptom, unreliable sources, an old medication outside its window, and even **a wrong medication inside its window**.
- **Anchoring bias:** the wrong initial diagnosis was rejected in **17 of 17** cases, the correct one was kept in **3 of 3** control cases, when the cause itself (a medication) was hidden, the engine **waited for it and then found it in 5 of 5** cases, and it found the cause after hidden data arrived in **14 of 14**.
- **Blind cases** written by a teammate and never used for tuning: true cause in the **top-3 in 100%**.
- **6 of 8 scoring weights** can be halved or doubled without changing any metric, and no weight change costs more than 1% — the results come from the reasoning, not from tuned numbers.
- A fully explainable pipeline from a free-text note to a ranked, evidence-backed root cause, working with or without an LLM.

## What we learned
- Explainability is a design choice: if every number must produce a sentence, the logic gets simpler and easier to trust.
- LLMs are great translators and narrators but unreliable judges — keep them at the edges and validate everything they return.
- "I don't know yet, check the pharmacy records" is often the most valuable answer a diagnostic tool can give.
- Clean contracts between team members (JSON formats, validation, tests) matter as much as the algorithm.

## What's next for Dr. House
- A larger knowledge base built from clinical sources, with references for every disease and time window.
- Many more cases, including real anonymised ones evaluated together with clinicians.
- Reading structured data from hospital systems (EHR, pharmacy records, lab results).
- Calibrated probabilities and uncertainty, and a richer model of disease-to-disease causes.
- A study with doctors on how the board changes diagnostic decisions.

---

## Built with

python, fastapi, streamlit, uvicorn, pydantic, pytest, json, llm, gpt-oss-120b, openai-api, perun-supercomputer, html, css, git, github
