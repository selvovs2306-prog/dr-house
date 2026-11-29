"""Поиск экспозиций (лекарства и другие воздействия) во временном окне до онсета.
Finding exposures (medications and other exposures) in a time window before onset.

Окно задаётся в kb/drugs.json (и kb/exposures.json) тремя способами:
The window is set in kb/drugs.json (and kb/exposures.json) in three ways:

    "causes": ["anticholinergic_toxicity"]                      # окно по умолчанию / default window
    "causes": ["x"], "window": {"min_days": 14, "max_days": 60} # окно лекарства / drug-level window
    "causes": [{"disease": "ace_inhibitor_cough",
                "min_days": 0, "max_days": 180}]                # окно пары / per-pair window
    "max_days": null                                            # без верхней границы / no upper bound

Приоритет: окно пары > окно лекарства > окно по умолчанию.
Priority: per-pair window > drug-level window > default window.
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

    Строка берёт окно лекарства ("window"), а если его нет — окно по умолчанию;
    объект задаёт своё окно (пропущенные границы — из окна лекарства / по умолчанию).
    A string uses the drug-level "window", else the default; an object sets its own
    (missing bounds come from the drug-level window / the default).
    """
    base = drug.get("window") or {}
    lo_default = base.get("min_days", WINDOW_MIN_DAYS)
    hi_default = base["max_days"] if "max_days" in base else WINDOW_MAX_DAYS
    causes = drug["causes"]
    if isinstance(causes, dict):
        # Формат A: {"болезнь": {"min_days", "max_days"}} — окно для каждой болезни.
        # Role A's format: {"disease": {"min_days", "max_days"}} — a window per disease.
        causes = [dict(window or {}, disease=disease) for disease, window in causes.items()]
    out = []
    for cause in causes:
        if isinstance(cause, str):
            out.append((cause, lo_default, hi_default))
        else:
            out.append((cause["disease"], cause.get("min_days", lo_default),
                        cause["max_days"] if "max_days" in cause else hi_default))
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
    out, seen = [], set()
    for rec in records:
        drug = drugs_kb.get(rec["name"])
        # Одна и та же запись в medications и exposures считается один раз.
        # The same record in both medications and exposures counts once.
        if drug is None or (rec["name"], rec["start"]) in seen:
            continue
        seen.add((rec["name"], rec["start"]))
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
