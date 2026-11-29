# Dr. House is live!

Decision support that finds the **hidden root cause** of symptoms when the obvious
diagnosis is wrong — with noisy, incomplete or contradictory data — and shows a
step-by-step chain of evidence. Synthetic data only; not a medical device.

## How it fits together

```
cases/*.json  kb/*.json            patients and knowledge base (role A)
        │
        ▼
engine/      deterministic reasoning: scores hypotheses, finds exposures in time
             windows, detects source conflicts, rejects the anchor diagnosis,
             suggests the next test — no LLM, same input → same output (role B)
        │
        ▼
api/         FastAPI server + demo state; doctor's note → codes in two levels
             (LLM, then offline keywords) and LLM summaries checked against the
             engine's ranking (role C)
        │
        ▼
ui/          Streamlit hypothesis board (role D)
```

## Quick start

```sh
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt -r api/requirements.txt -r ui/requirements.txt
```

Optional LLM for the doctor's note (any OpenAI-compatible API, e.g. the hackathon's
PERUN models): copy `.env.example` to `.env` and fill in the URL, model and key.
Without it the app uses the offline keyword parser — everything still works.

Demo UI (calls the engine directly):

```sh
python -m streamlit run ui/app.py
```

API server (optional, http://127.0.0.1:8000/docs):

```sh
uvicorn api.main:app --reload
```

Tests, accuracy report and weight sensitivity:

```sh
python -m pytest
python evaluate.py --markdown docs/RESULTS.md
python sensitivity.py --markdown docs/SENSITIVITY.md
```

Latest results: [`docs/RESULTS.md`](docs/RESULTS.md) (accuracy, robustness to noisy /
incomplete / false data, anchoring bias) and [`docs/SENSITIVITY.md`](docs/SENSITIVITY.md)
(how much the results depend on each weight).

Engine on one case from the command line:

```sh
python -m engine cases/atropine_01.json --reveal
```

## Demo scenario

A 68-year-old woman: fast heart rate, blurred vision, mild fever, dry flushed skin,
confusion. Doctors think viral infection; treatment fails. Before pharmacy records,
the engine marks the anchor as not supported and asks for medication records.
After the pharmacy record arrives (atropine eye drops started 2 days before onset,
which the patient denied), anticholinergic toxicity moves to first place and the
engine explains why.

## Docs

- `docs/FEATURES.md` — all features and the principles behind them
- `docs/SOURCES.md` — medical references behind the knowledge base
- `docs/RESULTS.md`, `docs/SENSITIVITY.md` — evaluation results and weight sensitivity
- `docs/examples/` — example engine outputs
- `ui/README.md` — the interface
