"""Пример минимального сервера FastAPI поверх движка — стартовая точка для роли C.
Minimal FastAPI server on top of the engine — a starting point for role C.

Без LLM: C добавляет LLM-части сам (текст → находки, гипотезы, explanation_text).
No LLM here: C adds the LLM parts (text → findings, hypotheses, explanation_text).

Запуск из корня проекта / Run from the project root:
    pip install fastapi uvicorn
    uvicorn docs.server_example:app --reload
Документация API в браузере / API docs in the browser: http://localhost:8000/docs
"""

from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from engine import (ValidationError, diagnose, known_codes, known_diseases, known_exposures,
                    load_case, load_kb, public_case, reveal_hidden, unknown_codes,
                    unknown_exposures)

ROOT = Path(__file__).resolve().parent.parent
KB = load_kb(ROOT / "kb")
CASES = {p.stem: load_case(p) for p in sorted((ROOT / "cases").glob("*.json"))}
# Какие скрытые данные уже раскрыты в демо: case_id → set(id).
# Which hidden items are already revealed in the demo: case_id → set(id).
REVEALED: dict[str, set] = {}

app = FastAPI(title="Dr. House API")
# Разрешить браузеру D обращаться к серверу с другого порта.
# Let D's browser call the server from another port.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                   allow_headers=["*"])


def _current_case(case_id):
    """Пациент с учётом уже раскрытых данных. / The case with already revealed data."""
    if case_id not in CASES:
        raise HTTPException(status_code=404, detail=f"case '{case_id}' not found")
    return reveal_hidden(CASES[case_id], REVEALED.get(case_id, set()))


def _board(case, hypotheses=None):
    """Всё, что нужно D для одного экрана. / Everything D needs for one screen."""
    return {
        "case": public_case(case),
        "result": diagnose(case, KB, hypotheses=hypotheses),
        "warnings": {
            "unknown_codes": unknown_codes(case, KB),
            "unknown_exposures": unknown_exposures(case, KB),
        },
        "explanation_text": None,  # заполняет C через LLM / filled by C via the LLM
    }


@app.get("/vocabulary")
def vocabulary():
    """Списки для LLM: выбирать коды и болезни только отсюда.
    Lists for the LLM: pick codes and diseases only from here.
    """
    return {"codes": known_codes(KB), "diseases": known_diseases(KB),
            "exposures": known_exposures(KB)}


@app.get("/cases")
def list_cases():
    """Список пациентов для демо. / List of demo cases."""
    return [{"id": cid, "anchor_diagnosis": c.get("anchor_diagnosis")}
            for cid, c in CASES.items()]


@app.get("/cases/{case_id}")
def get_case(case_id: str):
    """Текущий экран доски для пациента. / Current board screen for a case."""
    return _board(_current_case(case_id))


@app.post("/cases/{case_id}/add-finding")
def add_finding(case_id: str, ids: list[str] | None = Body(default=None, embed=True)):
    """Кнопка демо: раскрыть скрытые данные (все или по id) и пересчитать.
    Demo button: reveal hidden data (all or by id) and recompute.

    Тело / body: {"ids": ["m1"]} или пусто — раскрыть всё / or empty — reveal all.
    """
    case = _current_case(case_id)
    hidden = [h["id"] for h in case["hidden_findings"]]
    chosen = hidden if ids is None else ids
    missing = [i for i in chosen if i not in hidden]
    if missing:
        raise HTTPException(status_code=400, detail=f"not hidden in this case: {missing}")
    REVEALED.setdefault(case_id, set()).update(chosen)
    return _board(_current_case(case_id))


@app.post("/cases/{case_id}/reset")
def reset(case_id: str):
    """Вернуть демо в начало (снова спрятать данные). / Reset the demo (hide data again)."""
    REVEALED.pop(case_id, None)
    return _board(_current_case(case_id))


@app.post("/diagnose")
def diagnose_free(case: dict = Body(...), hypotheses: list[str] | None = Body(default=None)):
    """Пациент, собранный C из текста врача (+ гипотезы от LLM).
    A case built by C from the doctor's text (+ hypotheses from the LLM).

    Тело / body: {"case": {...}, "hypotheses": ["viral_infection", ...]}
    """
    try:
        return _board(case, hypotheses)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
