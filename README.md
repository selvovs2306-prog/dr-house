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
api/         FastAPI server + demo state; LLM hooks for text parsing and
             explanations (role C)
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

Demo UI (calls the engine directly):

```sh
python -m streamlit run ui/app.py
```

API server (optional, http://127.0.0.1:8000/docs):

```sh
uvicorn api.main:app --reload
```

Tests and accuracy report:

```sh
python -m pytest
python evaluate.py
```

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

- `CLAUDE.md` — engine contract (input, knowledge base, output) and algorithm
- `docs/ENGINE_API.md` — how the server uses the engine, API routes
- `docs/ROLE_A_GUIDE.md` — how to write cases and the knowledge base
- `ui/README.md` — the interface
