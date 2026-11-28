# Dr. House — Streamlit demo interface

UI owned by role D. The interface preserves the three-column diagnostic board.
It uses the shared patient in `cases/atropine_01.json` and local diagnostic
fixtures in `ui/data/`. It does not call the engine, an LLM, or the server yet.

## Run from the repository root

Use Python 3.11+ as required by the team project.

```sh
python -m pip install -r ui/requirements.txt
python -m streamlit run ui/app.py
```

The app opens at the URL printed by Streamlit (usually http://localhost:8501).

## Files

| File | Purpose |
| --- | --- |
| `ui/app.py` | Streamlit UI, styling, display labels and demo state |
| `ui/data/MOCK_BEFORE.json` | Diagnostic fixture before pharmacy data |
| `ui/data/MOCK_AFTER.json` | Diagnostic fixture after pharmacy data |
| `ui/requirements.txt` | Dependencies for the interface only |
| `cases/atropine_01.json` | Shared patient; maintained by role A |

The UI's case selector currently lists one case. The pharmacy button switches
between the two UI fixtures and reveals the existing demo timeline. The fixtures
are independent of the engine examples under `docs/examples/`; their scores are
not live engine results. The timeline is still specific to the atropine demo.

## Server integration handoff

The server contract is documented in `docs/ENGINE_API.md`. The eventual payload
contains `case`, `result`, optional `warnings`, and optional `explanation_text`.
Replace the UI fixture loading with that payload when role C's server is ready.
Use the server's public patient representation; never render `ground_truth` or
unrevealed `hidden_findings`.

Integration still needs mappings for `supported`, `doubtful`, `rejected`, and
`unknown`, nullable `anchor`, empty `hypotheses`, and `next_best_test.reason`.
The current third column retains the existing fixture text for later UI work.
No files in `engine/`, `kb/`, `cases/`, or `tests/` were changed by this addition.

## Contribute with VS Code

1. Open the cloned `dr-house` folder (the one containing `engine/` and `cases/`).
2. Create a branch named `ui/demo-interface` from your up-to-date team branch.
3. Copy this `ui/` folder into the repository root.
4. Run the commands above and check both demo states and Reset.
5. Open Source Control, review and stage only files under `ui/`.
6. Commit with `Add Streamlit demo interface`.
7. Publish the branch to the existing remote `origin` and sign in if asked.
8. Open a pull request on GitHub from `ui/demo-interface` into `main`.

A commit is local. Push publishes your commits. A pull request lets the team
review the addition before merging. Publishing a branch requires write access
to the team repository; public read access alone is insufficient.
