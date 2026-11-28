"""Вся логика сервера в виде обычных функций (main.py только выставляет их наружу).
All server logic as plain functions (main.py only exposes them over HTTP).

Интерфейс D может вызывать эти функции напрямую (без HTTP) — см. ui/backend.py.
D's interface can call these functions directly (no HTTP) — see ui/backend.py.

Состояние демо (что уже раскрыто) живёт в памяти процесса.
Demo state (what is already revealed) lives in process memory.

Места для LLM (роль C) помечены «LLM HOOK». / LLM spots (role C) are marked "LLM HOOK".
"""

import re
from pathlib import Path

from engine import (ValidationError, diagnose as engine_diagnose, known_codes, known_diseases,
                    known_exposures, load_case, load_kb, prepare_case, public_case,
                    reveal_hidden, unknown_codes, unknown_exposures)

from .labels import all_labels, label

ROOT = Path(__file__).resolve().parent.parent
KB = load_kb(ROOT / "kb")
# Не рекурсивно: cases/blind/ сервер не показывает. / Not recursive: cases/blind/ is never served.
BASE = {c["id"]: c for c in (load_case(p) for p in sorted((ROOT / "cases").glob("*.json")))}
REVEALED = {}  # case_id -> set(id) уже раскрытых скрытых данных / ids of revealed hidden items
DEMO_CASE = "atropine_01"  # главный демо-пациент — первым в списке / main demo case, listed first


class NotFound(LookupError):
    """Нет такого пациента или скрытой находки (→ HTTP 404). / Unknown case or hidden item (→ 404)."""


__all__ = ["NotFound", "ValidationError", "list_cases", "get_case", "board", "add_finding",
           "reset", "diagnose_custom", "parse_text", "vocabulary", "explain"]


# --- состояние демо / demo state -------------------------------------------

def _base(case_id):
    if case_id not in BASE:
        raise NotFound(f"unknown case '{case_id}'")
    return BASE[case_id]


def _current(case_id):
    """Пациент с уже раскрытыми данными. / The case with already revealed data."""
    return reveal_hidden(_base(case_id), REVEALED.get(case_id, set()))


def list_cases():
    """Пациенты для выбора в интерфейсе: сначала демо (со скрытыми данными), потом по имени.
    Cases for the UI selector: demo cases (with hidden data) first, then by name.
    """
    ordered = sorted(BASE.values(), key=lambda c: (c["id"] != DEMO_CASE,
                                                   not c["hidden_findings"], c["id"]))
    return [{"id": c["id"], "anchor_diagnosis": c.get("anchor_diagnosis"),
             "anchor_label": label(c.get("anchor_diagnosis")), "patient": c.get("patient", {}),
             "has_hidden": bool(c["hidden_findings"])} for c in ordered]


def _public(case, revealed=()):
    """Пациент для интерфейса + названия скрытых данных и что уже раскрыто.
    Case for the UI + labels of hidden data and what is already revealed.
    """
    pub = public_case(case)
    for item in pub["hidden_available"]:
        item["label"] = _hidden_label(item)
    pub["revealed"] = sorted(revealed)
    return pub


def _hidden_label(item):
    source = item.get("source") or "unknown"
    kind = {"medication": "medication record", "exposure": "exposure history"}.get(
        item.get("type"), f"{item.get('type') or 'finding'} result")
    return f"{label(source)} {kind}"


def get_case(case_id):
    """Только пациент (без диагноза). / The case only (no diagnosis)."""
    return _public(_current(case_id), REVEALED.get(case_id, set()))


# --- диагноз / diagnosis -----------------------------------------------------

def explain(result):
    """Короткий пересказ результата обычным текстом (без LLM).
    A short plain-text summary of the result (no LLM).

    LLM HOOK: C заменяет это пересказом от LLM, но только по полям result
    (никаких новых фактов, баллы не менять).
    LLM HOOK: C replaces this with an LLM retelling based only on result fields
    (no new facts, scores unchanged).
    """
    hyps = result["hypotheses"]
    if not hyps:
        return "No hypothesis from the knowledge base could be scored for this case."
    top = hyps[0]
    parts = [f"{label(top['disease'])} ranks first ({round(top['score'] * 100)}%), "
             f"explaining {len(top['explains'])} finding(s)."]
    anchor = result.get("anchor")
    if anchor and anchor["verdict"] in ("rejected", "doubtful"):
        parts.append(f"The initial diagnosis {label(anchor['disease'])} is {anchor['verdict']}.")
    if top.get("missing_exposure"):
        parts.append("Its cause has not been found yet.")
    nbt = result.get("next_best_test")
    if nbt:
        parts.append(f"Next step: {label(nbt['code'])}.")
    return " ".join(parts)


def _decorate(result):
    """Добавить названия кодов для интерфейса (сам контракт движка не меняется).
    Add code labels for the UI (the engine contract itself is unchanged).
    """
    nbt = result.get("next_best_test")
    if nbt:
        nbt["label"] = label(nbt["code"])
    return result


def _board(case, revealed=(), base_case=None, hypotheses=None):
    """Всё для одного экрана доски. / Everything for one board screen."""
    result = _decorate(engine_diagnose(case, KB, hypotheses=hypotheses))
    previous = {}
    if base_case is not None and revealed:
        before = engine_diagnose(base_case, KB, hypotheses=hypotheses)
        previous = {h["disease"]: h["score"] for h in before["hypotheses"]}
    return {
        "case": _public(case, revealed),
        "result": result,
        "previous_scores": previous,  # баллы до раскрытия данных / scores before reveal
        "warnings": {"unknown_codes": unknown_codes(case, KB),
                     "unknown_exposures": unknown_exposures(case, KB)},
        "explanation_text": explain(result),  # LLM HOOK
    }


def board(case_id):
    """Текущий экран доски для пациента демо. / Current board screen for a demo case."""
    revealed = REVEALED.get(case_id, set())
    return _board(_current(case_id), revealed, base_case=_base(case_id))


def add_finding(case_id, ids=None):
    """Кнопка демо: раскрыть скрытые данные (id, список id или None — все) и пересчитать.
    Demo button: reveal hidden data (an id, a list of ids, or None for all) and recompute.
    """
    base = _base(case_id)
    hidden = [h["id"] for h in base["hidden_findings"]]
    chosen = hidden if ids is None else ([ids] if isinstance(ids, str) else list(ids))
    missing = [i for i in chosen if i not in hidden]
    if missing:
        raise NotFound(f"not a hidden finding of '{case_id}': {missing}")
    REVEALED.setdefault(case_id, set()).update(chosen)
    return board(case_id)


def reset(case_id):
    """Вернуть демо в начало. / Reset the demo."""
    _base(case_id)
    REVEALED.pop(case_id, None)
    return board(case_id)


def diagnose_custom(case, hypotheses=None):
    """Пациент, собранный C из текста врача (+ гипотезы от LLM). Без состояния.
    A case built by C from the doctor's text (+ LLM hypotheses). Stateless.

    Ошибка формата → ValidationError (→ HTTP 422). / Bad format → ValidationError (→ 422).
    """
    return _board(prepare_case(case), hypotheses=hypotheses)


# --- словарь для LLM / vocabulary for the LLM --------------------------------

def vocabulary(lang="en"):
    """Списки для LLM: выбирать коды и болезни только отсюда.
    Lists for the LLM: pick codes and diseases only from here.
    """
    return {"codes": known_codes(KB), "diseases": known_diseases(KB),
            "exposures": known_exposures(KB), "labels": all_labels(lang)}


# --- /parse-text: пока по ключевым словам / keyword version for now --------
# LLM HOOK: C заменяет parse_text на LLM с тем же форматом ответа и кодами из vocabulary().
# LLM HOOK: C swaps parse_text for an LLM with the same output and codes from vocabulary().
STEMS = {
    "tachycardia": ["сердцебиен", "серцебитт", "пульс", "racing heart", "tachycard", "tep"],
    "blurred_vision": ["затуман", "размыт", "нечітк", "нечетк", "blurred", "rozmazan"],
    "fever": ["температур", "лихоман", "жар", "fever", "horúčk"],
    "dry_flushed_skin": ["сухая кожа", "сухая, красн", "суха шкіра", "сухість шкіри", "dry skin",
                         "красная кожа", "покрасн", "flushed", "suchá koža"],
    "confusion": ["спутан", "сплутан", "confus", "zmäten"],
    "dry_cough": ["сухой кашель", "сухий кашель", "dry cough", "suchý kašeľ"],
}


def parse_text(text):
    """Текст врача → находки (только известные коды) + нераспознанные фрагменты.
    Doctor's text → findings (known codes only) + unrecognised fragments.
    """
    known = set(known_codes(KB))
    findings, unknown, seen = [], [], set()
    for frag in re.split(r"[,;.\n]|\sи\s|\sта\s|\sand\s|\sa\s", text):
        frag = frag.strip()
        if not frag:
            continue
        low = frag.lower()
        code = next((c for c, stems in STEMS.items()
                     if c in known and any(s in low for s in stems)), None)
        if code is None:
            unknown.append(frag)
        elif code not in seen:
            seen.add(code)
            findings.append({"id": f"f{len(findings) + 1}", "type": "symptom", "code": code,
                             "label": label(code), "source": "patient", "reliability": 0.7})
    return {"findings": findings, "unknown": unknown}
