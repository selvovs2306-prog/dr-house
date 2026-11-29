"""Вся логика сервера в виде обычных функций (main.py только выставляет их наружу).
All server logic as plain functions (main.py only exposes them over HTTP).

Интерфейс D может вызывать эти функции напрямую (без HTTP) — см. ui/backend.py.
D's interface can call these functions directly (no HTTP) — see ui/backend.py.

Состояние демо (что уже раскрыто) живёт в памяти процесса.
Demo state (what is already revealed) lives in process memory.

Места для LLM (роль C) помечены «LLM HOOK». / LLM spots (role C) are marked "LLM HOOK".
"""

import json
from datetime import date
from pathlib import Path

from engine import (ValidationError, diagnose as engine_diagnose, known_codes, known_diseases,
                    known_exposures, load_case, load_kb, prepare_case, public_case,
                    reveal_hidden, unknown_codes, unknown_exposures)

from . import clinparse, llm, medparse, textparse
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
           "reset", "diagnose_custom", "parse_text", "vocabulary", "explain", "explain_text"]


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


def _findings_text(case):
    """Находки пациента простым текстом для LLM. / The case's findings as plain text for the LLM."""
    parts = []
    patient = case.get("patient") or {}
    if patient:
        parts.append(f"Patient: {patient.get('age', '?')} years, sex {patient.get('sex', '?')}.")
    for f in case.get("findings", []):
        name = label(f["code"])
        if f.get("present") is False:
            name = f"no {name.lower()}"
        elif f.get("normal"):
            name += " (normal)"
        elif "value" in f:
            name += f" {f['value']}{f.get('unit', '')}"
        parts.append(f"- {name}")
    for m in case.get("medications", []) + case.get("exposures", []):
        parts.append(f"- takes {label(m['name'])} since {m['start']}")
    return "\n".join(parts)


_SUGGEST_CACHE = {}


def llm_suggestions(case):
    """Болезни вне справочника от LLM (с кэшем по находкам); без LLM или при ошибке — [].
    Out-of-KB diseases from the LLM (cached per findings); [] without the LLM or on failure.
    """
    if not llm.is_enabled():
        return []
    text = _findings_text(case)
    if text not in _SUGGEST_CACHE:
        kb_labels = {d: label(d) for d in known_diseases(KB)}
        try:
            _SUGGEST_CACHE[text] = llm.llm_suggest_diseases(text, kb_labels)
        except llm.LLMError:
            return []
    model = llm.settings()["model"]
    return [{"disease": s["disease"], "label": s["label"], "source": "llm",
             "reason": f"suggested by LLM ({model}): {s['why'] or 'possible cause'}; "
                       "not in the knowledge base, not scored"}
            for s in _SUGGEST_CACHE[text]]


def _board(case, revealed=(), base_case=None, hypotheses=None):
    """Всё для одного экрана доски. / Everything for one board screen."""
    result = _decorate(engine_diagnose(case, KB, hypotheses=hypotheses))
    # LLM расширяет кругозор: болезни вне справочника — в unscored, без баллов.
    # The LLM widens the view: out-of-KB diseases go to unscored, without scores.
    already = {u["disease"] for u in result["unscored"]}
    result["unscored"] += [s for s in llm_suggestions(case) if s["disease"] not in already]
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
        "explanation_text": explain_text(result),  # LLM, при ошибке шаблон / LLM or template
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


# --- /parse-text: два уровня — LLM, при ошибке ключевые слова ----------------
# /parse-text: two levels — the LLM, falling back to keywords on any failure.

def _test_codes():
    """Коды анализов и измерений (confirm болезней). / Test and measurement codes (confirm)."""
    return {c for d in KB["diseases"].values() for c in d.get("confirm", [])}


def _exposure_codes():
    """Не-лекарственные воздействия (kb/exposures.json). / Non-drug exposures (kb/exposures.json)."""
    path = ROOT / "kb" / "exposures.json"
    if not path.exists():
        return set()
    return {k for k in json.loads(path.read_text(encoding="utf-8")) if not k.startswith("_")}


def _as_date(value):
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


def parse_text(text, onset=None, today=None):
    """Текст врача → находки, лекарства и воздействия (только коды справочника).
    Doctor's text → findings, medications and exposures (KB codes only).

    onset — дата начала симптомов (нужна для «2 days before the symptoms»); today — дата
    записки (для «3 weeks ago», по умолчанию сегодня).
    onset is the symptom onset (for "2 days before the symptoms"); today is the note date
    (for "3 weeks ago"; defaults to today).
    Уровень 1 — LLM (если настроена); уровень 2 — ключевые слова (всегда работает).
    Level 1 is the LLM (if configured); level 2 is keywords (always works).
    В ответе: parser ("llm" | "keywords") и preview_note для интерфейса.
    The reply carries parser ("llm" | "keywords") and preview_note for the UI.
    """
    onset, today = _as_date(onset), _as_date(today)
    codes, labels = known_codes(KB), all_labels("en")
    drugs, exposure_codes = known_exposures(KB), _exposure_codes()
    keywords = textparse.parse_note(text, codes, labels, _test_codes())
    meds = medparse.parse_medications(text, drugs, labels, exposure_codes, onset, today)
    keywords.update(medications=meds["medications"], exposures=meds["exposures"],
                    unresolved=meds["unresolved"])
    # Предполагаемый диагноз врачей и прошлое лечение. / Suspected diagnosis and past treatment.
    keywords.update(clinparse.parse_clinical_context(text, known_diseases(KB)))
    reason = "LLM not configured"
    parsed = None
    if llm.is_enabled():
        try:
            parsed = llm.llm_parse_note(text, codes, labels, known_diseases(KB), drugs,
                                        exposure_codes, onset, today)
            added = merge_findings(parsed, keywords)
            note = f"Parsed by LLM ({llm.settings()['model']}); codes checked against the KB"
            if added:
                note += f"; keyword parser added: {', '.join(added)}"
            parsed.update(parser="llm", preview_note=note + ".")
        except llm.LLMError as exc:
            reason = str(exc)
            parsed = None
    if parsed is None:
        parsed = keywords
        parsed.update(parser="keywords",
                      preview_note=f"Parsed offline with the keyword parser ({reason}).")
    # Предложения с лекарствами — не «нераспознанное»; лекарства без даты — предупреждение.
    # Sentences with medications are not "unrecognised"; undated medications are a warning.
    med_text = " ".join(meds["sentences"]).lower()
    parsed["unknown"] = [u for u in parsed.get("unknown", []) if u.lower() not in med_text]
    parsed["unknown"] += [f"{name}: start date not found (needed for the time window)"
                          for name in parsed.get("unresolved", [])]
    return parsed


def merge_findings(primary, extra):
    """Добавить в ответ LLM находки и лекарства ключевых слов, которых у LLM нет.
    Add keyword findings and medications the LLM missed. Returns the added codes.
    """
    have = {f["code"] for f in primary["findings"]}
    added = []
    for f in extra["findings"]:
        if f["code"] not in have:
            primary["findings"].append(dict(f, id=f"f{len(primary['findings']) + 1}"))
            have.add(f["code"])
            added.append(f["code"])
    for key in ("medications", "exposures"):
        names = {r["name"] for r in primary.get(key, [])}
        exact = {r["name"]: r for r in extra.get(key, [])}
        # Даты считает код, а не LLM: если разбор по шаблону понял дату, она главнее.
        # Dates are computed by code, not the LLM: a rule-based date wins when available.
        for r in primary.get(key, []):
            if r["name"] in exact and exact[r["name"]]["start"] != r["start"]:
                r["start"] = exact[r["name"]]["start"]
                r["source"] = exact[r["name"]]["source"] if r["source"] == "patient" else r["source"]
        for r in extra.get(key, []):
            if r["name"] not in names:
                target = primary.setdefault(key, [])
                prefix = "e" if key == "exposures" else "m"
                target.append(dict(r, id=f"{prefix}{len(target) + 1}"))
                added.append(r["name"])
    dated = {r["name"] for k in ("medications", "exposures") for r in primary.get(k, [])}
    primary["unresolved"] = [n for n in dict.fromkeys(primary.get("unresolved", []) +
                                                       extra.get("unresolved", []))
                             if not any(all_labels("en").get(d) == n for d in dated)]
    for key, value in extra.get("patient", {}).items():
        primary.setdefault("patient", {}).setdefault(key, value)
    if not primary.get("anchor_diagnosis") and extra.get("anchor_diagnosis"):
        primary["anchor_diagnosis"] = extra["anchor_diagnosis"]
        added.append(f"anchor {extra['anchor_diagnosis']}")
    have_tr = {t["name"] for t in primary.get("treatments", [])}
    for t in extra.get("treatments", []):
        if t["name"] not in have_tr:
            primary.setdefault("treatments", []).append(t)
            added.append(t["name"])
    return added


_EXPLAIN_CACHE = {}


def explain_text(result):
    """Пересказ: LLM (с кэшем по результату), при ошибке — шаблон explain().
    Summary: the LLM (cached per result), falling back to the explain() template.
    """
    if not llm.is_enabled():
        return explain(result)
    key = json.dumps(result, sort_keys=True, ensure_ascii=False)
    if key not in _EXPLAIN_CACHE:
        try:
            _EXPLAIN_CACHE[key] = llm.llm_explain(result, all_labels("en"))
        except llm.LLMError:
            return explain(result)
    return _EXPLAIN_CACHE[key]
