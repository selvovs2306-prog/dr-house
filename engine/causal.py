"""Связь «болезнь → болезнь»: первопричина и её последствие.
"Disease → disease" links: a root cause and its consequence.

В справочнике у болезни-последствия: "can_be_caused_by": ["type_2_diabetes_mellitus", ...].
In the KB the consequence lists: "can_be_caused_by": ["type_2_diabetes_mellitus", ...].

Первопричина «наследует» находки своего последствия, только если у неё есть ПРЯМОЕ
подтверждение — положительный тест из её confirm (например, повышенный hba1c).
Иначе любая частая болезнь объясняла бы всё подряд.
A root cause "inherits" its consequence's findings only with DIRECT support — a positive
test from its own confirm list (e.g. elevated hba1c). Otherwise any common disease
would explain everything.
"""

from engine.findings import is_abnormal


def consequences_of(disease, kb_diseases):
    """Болезни, которые по справочнику могут быть вызваны disease (по алфавиту).
    Diseases that, per the KB, can be caused by disease (sorted).
    """
    return sorted(name for name, entry in kb_diseases.items()
                  if disease in entry.get("can_be_caused_by", []))


def direct_support(kb_entry, findings):
    """Положительные (отклонённые) тесты из confirm болезни. / Positive confirm tests of a disease."""
    confirm = set(kb_entry.get("confirm", []))
    return [f for f in findings if is_abnormal(f) and f.get("code") in confirm]


def inherited_findings(disease, kb_diseases, findings, own_ids, match, min_support=1,
                       extra_support=0):
    """Находки, которые первопричина объясняет через свои последствия.
    Findings the root cause explains through its consequences.

    min_support — сколько независимых доводов нужно, чтобы назвать болезнь первопричиной:
    разные положительные тесты из confirm + extra_support (например, 1 за найденную причину —
    лекарство/воздействие). Нужен хотя бы один положительный тест.
    min_support — how many independent lines of evidence are needed to call the disease a
    root cause: different positive confirm tests + extra_support (e.g. 1 for a found cause —
    a medication/exposure). At least one positive test is always required.
    match — функция match_findings (передаётся, чтобы не было циклического импорта).
    match is match_findings (passed in to avoid a circular import).
    Возвращает (inherited, consequences, support). / Returns (inherited, consequences, support).
    """
    support = direct_support(kb_diseases[disease], findings)
    if not support or len({f["code"] for f in support}) + extra_support < max(min_support, 1):
        return [], [], support
    against = set(kb_diseases[disease].get("against", []))
    inherited, used, seen = [], [], set(own_ids)
    for consequence in consequences_of(disease, kb_diseases):
        explains, _, _ = match(kb_diseases[consequence], findings)
        gained = [f for f in explains
                  if f["id"] not in seen and is_abnormal(f) and f["code"] not in against]
        if gained:
            used.append(consequence)
            for f in gained:
                seen.add(f["id"])
                inherited.append(f)
    return inherited, used, support
