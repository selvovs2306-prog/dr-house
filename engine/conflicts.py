"""Противоречия между источниками данных.
Contradictions between data sources.
"""

DENIAL_CODE = "denies_new_medications"
PATIENT_SOURCE = "patient"
# Во сколько раз снижаем надёжность пойманного на противоречии источника.
# How much to scale down the reliability of a source caught contradicting.
CONFLICT_PENALTY = 0.5


def detect_conflicts(case):
    """Найти противоречия «пациент отрицает лекарства» vs записи о лекарствах.
    Detect "patient denies new medications" vs medication records.

    Возвращает (conflicts, source_multipliers).
    Returns (conflicts, source_multipliers).
    """
    denials = [
        f for f in case["findings"]
        if f.get("code") == DENIAL_CODE and f.get("source") == PATIENT_SOURCE
    ]
    meds = [m for m in case.get("medications", []) if m.get("source") != PATIENT_SOURCE]

    conflicts = []
    for denial in denials:
        for med in meds:
            source = med.get("source", "unknown")
            conflicts.append({
                "between": [denial["id"], med.get("id", med["name"])],
                "note": (
                    f"Patient denies new medications, but source {source} "
                    f"reports {med['name']} since {med['start']}"
                ),
                "effect": "reliability of patient statements (source: patient) "
                          f"reduced x{CONFLICT_PENALTY}",
            })

    multipliers = {PATIENT_SOURCE: CONFLICT_PENALTY} if conflicts else {}
    return conflicts, multipliers
