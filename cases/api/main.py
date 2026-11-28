"""Run from the project root:  uvicorn api.main:app --reload   then open http://127.0.0.1:8000/docs"""
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from . import store

app = FastAPI(title="Dr. House API (role C)")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])   # Streamlit/browser may call from another port


class DiagnoseIn(BaseModel):
    case_id: str


class AddFindingIn(BaseModel):
    finding_id: str


class TextIn(BaseModel):
    text: str


def _guard(fn, *args):
    try:
        return fn(*args)
    except KeyError:
        raise HTTPException(404, "unknown case")
    except LookupError:
        raise HTTPException(404, "unknown finding")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/cases")
def cases():
    return store.list_cases()


@app.get("/cases/{case_id}")
def case(case_id: str):
    return _guard(store.get_case, case_id)


@app.post("/diagnose")
def diagnose(body: DiagnoseIn):
    return _guard(store.diagnose, body.case_id)


@app.post("/cases/{case_id}/add-finding")
def add_finding(case_id: str, body: AddFindingIn):
    return _guard(store.add_finding, case_id, body.finding_id)


@app.post("/cases/{case_id}/reset")
def reset(case_id: str):
    return _guard(store.reset, case_id)


@app.post("/parse-text")
def parse_text(body: TextIn):
    return store.parse_text(body.text)