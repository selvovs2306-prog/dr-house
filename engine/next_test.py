"""Что проверить дальше: запросить документы или сделать тест.
What to check next: request records or run a test.

Два вида совета / Two kinds of advice:
- "records" — гипотеза хорошо подходит, но для неё не найдена причина (лекарство):
  запросить данные о лекарствах. Приоритетнее теста.
  A hypothesis fits well but its cause (medication) is missing: request medication
  records. Takes priority over a test.
- "test" — код, который различает две лучшие гипотезы.
  A code that separates the two best hypotheses.
"""

MEDICATION_RECORDS = "medication_records"
RECORDS_WINDOW = 3  # смотрим топ-3 / look at the top-3


def records_request(ranked):
    """Совет «запросить данные о лекарствах» или None.
    "Request medication records" advice or None.

    Срабатывает, если в топ-3 есть гипотеза без найденной экспозиции, которая объясняет
    находки не хуже лидера (необъяснённых не больше).
    Fires when a top-3 hypothesis lacks its exposure but explains the findings at least
    as well as the leader (no more unexplained findings).
    """
    if not ranked:
        return None
    leader = ranked[0]
    for h in ranked[:RECORDS_WINDOW]:
        if h["gated"] and len(h["unexplained"]) <= len(leader["unexplained"]):
            rival = leader if h is not leader else (ranked[1] if len(ranked) > 1 else None)
            separates = [h["disease"]] + ([rival["disease"]] if rival else [])
            return {
                "kind": "records",
                "code": MEDICATION_RECORDS,
                "separates": separates,
                "reason": (
                    f"{h['disease']} fits the findings but none of its known causes was "
                    f"found in the expected time window; request medication and exposure "
                    f"history (pharmacy / EHR)"
                ),
            }
    return None


def distinguishing_test(ranked_diseases, kb_diseases, observed):
    """Код, который есть у одной из двух лучших гипотез и нет у другой, ещё не наблюдался.
    A code present for one of the top-2 hypotheses but not the other, not yet observed.

    Порядок поиска: confirm #1, confirm #2, typical #1, typical #2.
    Search order: confirm #1, confirm #2, typical #1, typical #2.
    """
    top = ranked_diseases[:2]
    if not top:
        return None
    if len(top) == 1:
        code = next((c for c in kb_diseases[top[0]]["confirm"] if c not in observed), None)
        if code is None:
            return None
        return {"kind": "test", "code": code, "separates": top,
                "reason": f"{code} would confirm {top[0]}"}

    first, second = top
    a, b = kb_diseases[first], kb_diseases[second]
    codes_a = set(a["confirm"]) | set(a["typical"])
    codes_b = set(b["confirm"]) | set(b["typical"])
    order = [(a["confirm"], codes_b, first, second), (b["confirm"], codes_a, second, first),
             (a["typical"], codes_b, first, second), (b["typical"], codes_a, second, first)]
    for codes, other_codes, owner, other in order:
        for code in codes:
            if code not in other_codes and code not in observed:
                return {"kind": "test", "code": code, "separates": top,
                        "reason": f"{code} is expected in {owner} but not in {other}"}
    return None


def next_best_test(ranked, kb_diseases, observed):
    """Лучший следующий шаг для врача. ranked — оценённые гипотезы по убыванию балла.
    Best next step for the doctor. ranked — scored hypotheses, best first.

    Возвращает {"kind", "code", "separates", "reason"} или None.
    Returns {"kind", "code", "separates", "reason"} or None.
    """
    return records_request(ranked) or distinguishing_test(
        [h["disease"] for h in ranked], kb_diseases, observed)
