# Dr. House — Streamlit demo interface (role D)

The three-column diagnostic board: patient card, hypothesis board, evidence chain.
It shows **live engine results** — no mock data.

## Run from the repository root

```sh
python -m pip install -r ui/requirements.txt
python -m streamlit run ui/app.py
```

Opens at http://localhost:8501.

## Where the data comes from

`ui/backend.py` decides:

- **direct (default)** — imports `api/store.py` and calls the engine in the same
  process. Nothing else needs to run.
- **http** — calls role C's FastAPI server. Start the server (`uvicorn api.main:app`)
  and set `DR_HOUSE_API_URL=http://127.0.0.1:8000` before starting Streamlit.

Both modes return the same payload: `case` (public patient, no `ground_truth`,
hidden data only as `hidden_available`), `result` (engine output, see `docs/examples/`),
`previous_scores`, `warnings`, `explanation_text`.

## Files

| File | Purpose |
| --- | --- |
| `ui/app.py` | Streamlit UI, styling, English texts (`UI_LANG`) |
| `ui/backend.py` | Data source: `api/store.py` directly or the HTTP server |
| `ui/requirements.txt` | Dependencies for the interface only |
| `kb/labels.json` | Display names for codes (`en`, plus `sk` kept for later) |

## What the UI handles

- Case selector over all `cases/*.json` (not `cases/blind/`).
- One button per hidden data source (pharmacy, lab, exam…), plus Reset.
- Anchor verdicts `supported` / `doubtful` / `rejected` / `unknown`.
- "Cause not found" badge (`missing_exposure`), score before the reveal,
  top-4 hypotheses with the rest collapsed, `unscored` hypotheses.
- Timeline built from `symptom_onset` and medication / exposure start dates.
- Conflicts, next best step (`records` or `test`) with the engine's reason.

The interface is in English, like all codes and the engine's evidence chain:
page translators (Google Translate) handle English best. The app guards against
translator DOM changes, so translating the page in the browser is safe.
Slovak labels from the first version stay in `kb/labels.json` under `"sk"`;
switching `UI_LANG` in `ui/app.py` uses them for code names (UI texts are English).
