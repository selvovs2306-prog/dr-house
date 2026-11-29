"""Загрузка пациента и справочника, валидация полей.
Loading of the case and knowledge base, field validation.
"""

import copy
import json
from datetime import date
from pathlib import Path

FINDING_FIELDS = ("id", "type", "code", "source", "reliability")
FINDING_TYPES = ("symptom", "sign", "lab", "history")
MEDICATION_FIELDS = ("name", "start")
RECORD_TYPES = ("medication", "exposure")
LIST_SECTIONS = ("findings", "medications", "exposures", "treatments", "hidden_findings")
DISEASE_FIELDS = ("prior", "requires_exposure", "typical", "against", "confirm")


class ValidationError(ValueError):
    """Ошибка формата входных данных. / Input data format error."""


def _read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _strip_meta(table):
    """Убрать служебные ключи вида "_note". / Drop service keys like "_note"."""
    return {k: v for k, v in table.items() if not k.startswith("_")}


def _is_iso_date(value):
    try:
        date.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


def _finding_errors(where, f):
    """Ошибки одной находки. / Errors of one finding."""
    errors = [f"{where}: missing '{key}'" for key in FINDING_FIELDS if key not in f]
    if "type" in f and f["type"] not in FINDING_TYPES:
        errors.append(f"{where}: type must be one of {list(FINDING_TYPES)}, got {f['type']!r} "
                      "(exam findings like mydriasis are 'sign')")
    if "present" in f and not isinstance(f["present"], bool):
        errors.append(f"{where}: present must be true or false, got {f['present']!r}")
    rel = f.get("reliability")
    if "reliability" in f and (not isinstance(rel, (int, float)) or not 0 <= rel <= 1):
        errors.append(f"{where}: reliability must be a number in 0..1, got {rel!r}")
    return errors


def _record_errors(where, m):
    """Ошибки записи о лекарстве / воздействии. / Errors of a medication / exposure record."""
    errors = [f"{where}: missing '{key}'" for key in MEDICATION_FIELDS if key not in m]
    if "start" in m and not _is_iso_date(m["start"]):
        errors.append(f"{where}: start is not ISO date: {m['start']!r}")
    return errors


def validate_case(case):
    """Вернуть список ошибок (пустой — всё ок). / Return a list of errors (empty = ok)."""
    if not isinstance(case, dict):
        return ["case: must be a JSON object"]
    errors = [f"case: missing '{key}'" for key in ("id", "symptom_onset", "findings")
              if key not in case]
    if "symptom_onset" in case and not _is_iso_date(case["symptom_onset"]):
        errors.append(f"case: symptom_onset is not ISO date: {case['symptom_onset']!r}")
    bad_lists = [k for k in LIST_SECTIONS if k in case and not (
        isinstance(case[k], list) and all(isinstance(x, dict) for x in case[k]))]
    errors += [f"case: '{k}' must be a list of objects" for k in bad_lists]
    if bad_lists:
        return errors

    for i, f in enumerate(case.get("findings", [])):
        errors += _finding_errors(f"findings[{i}]", f)
    for section in ("medications", "exposures"):
        for i, m in enumerate(case.get(section, [])):
            errors += _record_errors(f"{section}[{i}]", m)
    for i, h in enumerate(case.get("hidden_findings", [])):
        where = f"hidden_findings[{i}]"
        if h.get("type") in RECORD_TYPES:
            errors += _record_errors(where, h)
        else:
            errors += _finding_errors(where, h)

    ids = [f.get("id") for f in case.get("findings", [])]
    for section in ("medications", "exposures", "hidden_findings"):
        ids += [m.get("id") for m in case.get(section, []) if m.get("id")]
    dupes = sorted({x for x in ids if ids.count(x) > 1})
    if dupes:
        errors.append(f"case: duplicate ids {dupes}")
    return errors


def validate_kb(kb):
    """Проверить справочник болезней и лекарств. / Validate diseases and drugs KB."""
    errors = []
    for name, d in kb["diseases"].items():
        for key in DISEASE_FIELDS:
            if key not in d:
                errors.append(f"diseases.{name}: missing '{key}'")
        for cause in d.get("can_be_caused_by", []):
            if cause not in kb["diseases"]:
                errors.append(f"diseases.{name}: can_be_caused_by unknown disease '{cause}'")
            elif cause == name:
                errors.append(f"diseases.{name}: can_be_caused_by itself")
    for name, d in kb["drugs"].items():
        if "causes" not in d:
            errors.append(f"drugs.{name}: missing 'causes'")
        causes = d.get("causes", [])
        if isinstance(causes, dict):
            # {"болезнь": {окно}} → тот же формат, что объект пары. / Same as a per-pair object.
            causes = [dict(w or {}, disease=k) if isinstance(w, dict) or w is None
                      else {"disease": k, "min_days": "bad"} for k, w in causes.items()]
        for cause in causes:
            errors += _validate_cause(name, cause, kb["diseases"])
        if "window" in d:
            errors += _validate_window(name, d["window"])
    return errors


def _validate_window(drug, window):
    """Проверить окно лекарства {"min_days", "max_days"}. / Validate a drug-level window."""
    if not isinstance(window, dict):
        return [f"drugs.{drug}: window must be an object with min_days / max_days"]
    lo, hi = window.get("min_days", 0), window.get("max_days", 0)
    if not isinstance(lo, int) or (hi is not None and not isinstance(hi, int)):
        return [f"drugs.{drug}: window min_days/max_days must be integers (max_days may be null)"]
    if hi is not None and lo > hi:
        return [f"drugs.{drug}: window min_days > max_days"]
    return []


def _validate_cause(drug, cause, diseases):
    """Проверить один элемент causes: строка или {disease, min_days, max_days}.
    Validate one causes item: a string or {disease, min_days, max_days}.
    """
    if isinstance(cause, str):
        return [] if cause in diseases else [f"drugs.{drug}: unknown disease '{cause}'"]
    if not isinstance(cause, dict) or "disease" not in cause:
        return [f"drugs.{drug}: cause must be a string or an object with 'disease'"]
    errors = []
    if cause["disease"] not in diseases:
        errors.append(f"drugs.{drug}: unknown disease '{cause['disease']}'")
    lo, hi = cause.get("min_days", 0), cause.get("max_days", 0)
    if not isinstance(lo, int) or (hi is not None and not isinstance(hi, int)):
        errors.append(f"drugs.{drug}: min_days/max_days must be integers (max_days may be null)")
    elif hi is not None and lo > hi:
        errors.append(f"drugs.{drug}: min_days > max_days for '{cause['disease']}'")
    return errors


def _normalize_case(case):
    """Подставить значения по умолчанию для необязательных списков.
    Fill defaults for optional lists.
    """
    out = copy.deepcopy(case)
    for key in ("medications", "exposures", "treatments", "hidden_findings"):
        out.setdefault(key, [])
    return out


def prepare_case(case, where=None):
    """Проверить пациента-словарь (например, собранного C из текста) и подставить
    значения по умолчанию. Бросает ValidationError с понятным списком ошибок.
    Validate a case dict (e.g. built by C from text) and fill defaults.
    Raises ValidationError with a readable list of errors.

    Возвращает новую копию, вход не меняется. / Returns a new copy, input untouched.
    """
    errors = validate_case(case)
    if errors:
        message = "; ".join(errors)
        raise ValidationError(f"{where}: {message}" if where else message)
    return _normalize_case(case)


def load_case(path):
    """Прочитать и проверить пациента из файла. / Read and validate a case file."""
    return prepare_case(_read_json(path), where=str(path))


def public_case(case):
    """Копия пациента для интерфейса: без ground_truth и без ещё скрытых данных.
    A copy of the case for the UI: without ground_truth and not-yet-revealed data.

    Скрытые данные заменяются кратким списком (id, type, source), чтобы D мог
    нарисовать кнопку («Request pharmacy»), но не видел ответ заранее.
    Hidden data is replaced by a short list (id, type, source) so D can draw the
    button ("Request pharmacy") without seeing the answer in advance.
    """
    out = {k: copy.deepcopy(v) for k, v in case.items()
           if k not in ("ground_truth", "hidden_findings")}
    out["hidden_available"] = [
        {"id": h.get("id"), "type": h.get("type"), "source": h.get("source")}
        for h in case.get("hidden_findings", [])
    ]
    return out


def load_kb(kb_dir):
    """Прочитать kb/diseases.json, kb/drugs.json и (если есть) kb/exposures.json.
    Read kb/diseases.json, kb/drugs.json and (if present) kb/exposures.json.

    Лекарства и не-лекарственные воздействия для движка одно и то же: оба попадают
    в kb["drugs"]. Одинаковые имена в двух файлах — ошибка.
    Drugs and non-drug exposures are the same to the engine: both go into kb["drugs"].
    The same name in both files is an error.
    """
    kb_dir = Path(kb_dir)
    drugs = _strip_meta(_read_json(kb_dir / "drugs.json"))
    exposures_path = kb_dir / "exposures.json"
    exposures = _strip_meta(_read_json(exposures_path)) if exposures_path.exists() else {}
    both = sorted(set(drugs) & set(exposures))
    if both:
        raise ValidationError(f"{kb_dir}: names in both drugs.json and exposures.json: {both}")
    kb = {
        "diseases": _strip_meta(_read_json(kb_dir / "diseases.json")),
        "drugs": {**drugs, **exposures},
    }
    errors = validate_kb(kb)
    if errors:
        raise ValidationError(f"{kb_dir}: " + "; ".join(errors))
    return kb


def reveal_hidden(case, finding_ids=None):
    """Перенести hidden_findings в открытые данные (кнопка в демо).
    Move hidden_findings into visible data (the demo button).

    type "medication" → medications, "exposure" → exposures, иначе → findings.
    type "medication" → medications, "exposure" → exposures, otherwise → findings.
    finding_ids=None — раскрыть все. / finding_ids=None reveals all.
    Исходный case не меняется. / The input case is not mutated.
    """
    out = _normalize_case(case)
    keep = []
    for item in out["hidden_findings"]:
        if finding_ids is not None and item.get("id") not in finding_ids:
            keep.append(item)
        elif item.get("type") == "medication":
            out["medications"].append(item)
        elif item.get("type") == "exposure":
            out["exposures"].append(item)
        else:
            out["findings"].append(item)
    out["hidden_findings"] = keep
    return out
