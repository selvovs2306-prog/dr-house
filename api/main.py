"""HTTP-сервер (роль C). Запуск из корня проекта:
HTTP server (role C). Run from the project root:

    uvicorn api.main:app --reload      →  http://127.0.0.1:8000/docs

Вся логика — в store.py; здесь только адреса. / All logic is in store.py; only routes here.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from . import store

app = FastAPI(title="Dr. House API")
# Streamlit / браузер могут ходить с другого порта. / Streamlit or a browser may call from another port.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class DiagnoseIn(BaseModel):
    # Как у C: либо case_id (демо), либо пациент целиком (+ гипотезы).
    # As in role C's API: either case_id (demo) or a whole case (+ hypotheses).
    case_id: str | None = None
    case: dict | None = None
    hypotheses: list[str] | None = None


class AddFindingIn(BaseModel):
    # Одно из двух; оба пустые — раскрыть всё. / Either one; both empty — reveal all.
    finding_id: str | None = None
    ids: list[str] | None = None


class CustomCaseIn(BaseModel):
    case: dict
    hypotheses: list[str] | None = None


class TextIn(BaseModel):
    text: str
    # Дата начала симптомов (YYYY-MM-DD) — для «2 days before the symptoms».
    # Symptom onset (YYYY-MM-DD) — for "2 days before the symptoms".
    onset: str | None = None


def _guard(fn, *args):
    try:
        return fn(*args)
    except store.NotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except store.ValidationError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/vocabulary")
def vocabulary(lang: str = "en"):
    return store.vocabulary(lang)


@app.get("/cases")
def cases():
    return store.list_cases()


@app.get("/cases/{case_id}")
def case(case_id: str):
    return _guard(store.get_case, case_id)


@app.get("/cases/{case_id}/board")
def board(case_id: str):
    return _guard(store.board, case_id)


@app.post("/diagnose")
def diagnose(body: DiagnoseIn):
    if body.case is not None:
        return _guard(store.diagnose_custom, body.case, body.hypotheses)
    if body.case_id:
        return _guard(store.board, body.case_id)
    raise HTTPException(400, "either case_id or case must be provided")


@app.post("/cases/{case_id}/add-finding")
def add_finding(case_id: str, body: AddFindingIn | None = None):
    ids = None
    if body is not None:
        ids = body.ids if body.ids is not None else body.finding_id
    return _guard(store.add_finding, case_id, ids)


@app.post("/cases/{case_id}/reset")
def reset(case_id: str):
    return _guard(store.reset, case_id)


@app.post("/diagnose/custom")
def diagnose_custom(body: CustomCaseIn):
    return _guard(store.diagnose_custom, body.case, body.hypotheses)


@app.post("/parse-text")
def parse_text(body: TextIn):
    try:
        return store.parse_text(body.text, body.onset)
    except ValueError as exc:
        raise HTTPException(422, f"onset must be YYYY-MM-DD: {exc}") from exc
