"""Поиск экспозиций (лекарства и другие воздействия) во временном окне до онсета.
Finding exposures (medications and other exposures) in a time window before onset.

Окно задаётся для каждой пары «лекарство → болезнь» в kb/drugs.json:
The window is set per "drug → disease" pair in kb/drugs.json:

    "causes": ["anticholinergic_toxicity"]                      # окно по умолчанию / default window
    "causes": [{"disease": "ace_inhibitor_cough",
                "min_days": 0, "max_days": 180}]                # своё окно / own window
    "causes": [{"disease": "copd", "min_days": 3650, "max_days": null}]  # без верхней границы / no upper bound
"""

from datetime import date

# Окно по умолчанию [onset − 7 дней, onset − 1 день] (острые отравления).
# Default window [onset − 7 days, onset − 1 day] (acute toxicity).
WINDOW_MAX_DAYS = 7
WINDOW_MIN_DAYS = 1


def days_before(start, onset):
    """Сколько дней от начала приёма до онсета. / Days from exposure start to onset."""
    return (onset - date.fromisoformat(start)).days


def in_window(start, onset, min_days=WINDOW_MIN_DAYS, max_days=WINDOW_MAX_DAYS):
    """Начато ли воздействие в окне до онсета? max_days=None — без верхней границы.
    Did the exposure start inside the window? max_days=None means no upper bound.
    """
    days = days_before(start, onset)
    return days >= min_days and (max_days is None or days <= max_days)


def cause_windows(drug):
    """Список (болезнь, min_days, max_days) из поля causes лекарства.
    List of (disease, min_days, max_days) from a drug's causes field.

    Строка — окно по умолчанию; объект — своё окно (пропущенные границы — по умолчанию).
    A string uses the default window; an object sets its own (missing bounds use defaults).
    """
    out = []
    for cause in drug["causes"]:
        if isinstance(cause, str):
            out.append((cause, WINDOW_MIN_DAYS, WINDOW_MAX_DAYS))
        else:
            out.append((cause["disease"], cause.get("min_days", WINDOW_MIN_DAYS),
                        cause.get("max_days", WINDOW_MAX_DAYS)))
    return out


def case_exposures(case):
    """Все записи о воздействиях пациента: лекарства + прочие экспозиции (курение и т.п.).
    All of the patient's exposure records: medications + other exposures (smoking etc.).
    """
    return list(case.get("medications", [])) + list(case.get("exposures", []))


def find_exposures(records, onset, drugs_kb):
    """Воздействия, известные справочнику, и болезни, в чьё окно они попали.
    Exposures known to the KB and the diseases whose window they fall into.

    Возвращает список dict: id, name, start, source, days_before, causes.
    В causes — только болезни, для которых дата начала попала в окно.
    Returns a list of dicts: id, name, start, source, days_before, causes.
    causes holds only diseases whose window contains the start date.
    """
    out = []
    for rec in records:
        drug = drugs_kb.get(rec["name"])
        if drug is None:
            continue
        causes = [d for d, lo, hi in cause_windows(drug) if in_window(rec["start"], onset, lo, hi)]
        if not causes:
            continue
        out.append({
            "id": rec.get("id", rec["name"]),
            "name": rec["name"],
            "start": rec["start"],
            "source": rec.get("source", "unknown"),
            "days_before": days_before(rec["start"], onset),
            "causes": causes,
        })
    return out


def exposures_for(disease, exposures):
    """Экспозиции, которые могут вызвать данную болезнь. / Exposures that can cause the disease."""
    return [e for e in exposures if disease in e["causes"]]
