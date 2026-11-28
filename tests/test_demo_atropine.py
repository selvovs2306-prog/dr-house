"""Демо-сценарий атропина: приёмочные тесты на НАСТОЯЩЕМ справочнике A (kb/).
Atropine demo scenario: acceptance tests on role A's REAL KB (kb/).

Если эти тесты падают после правки kb/ — сломан сценарий демо, это надо обсудить с A.
If these fail after a kb/ edit, the demo story is broken — discuss with role A.
"""

from engine.diagnose import diagnose
from engine.loader import reveal_hidden

TARGET = "anticholinergic_toxicity"


def _ranking(result):
    return [h["disease"] for h in result["hypotheses"]]


def test_atropine_without_pharmacy(atropine_case, real_kb):
    """Без аптеки у токсического синдрома нет причины → не 1-е место.
    Without pharmacy data the toxic syndrome has no cause → not ranked first.
    """
    result = diagnose(atropine_case, real_kb)
    assert _ranking(result)[0] != TARGET
    # Но гипотеза остаётся в игре (топ-3), чтобы врач видел, что искать.
    # But it stays in play (top-3) so the doctor sees what to look for.
    assert TARGET in _ranking(result)[:3]
    # Якорь не подтверждён; движок просит данные о лекарствах.
    # The anchor is not supported; the engine asks for medication records.
    assert result["anchor"]["verdict"] in ("doubtful", "rejected")
    assert result["next_best_test"]["kind"] == "records"
    assert result["next_best_test"]["separates"][0] == TARGET


def test_atropine_with_pharmacy(atropine_case, real_kb):
    """После аптечной записи отравление выходит на 1-е место.
    After the pharmacy record arrives, the poisoning is ranked first.
    """
    result = diagnose(reveal_hidden(atropine_case), real_kb)
    assert _ranking(result)[0] == TARGET

    top = result["hypotheses"][0]
    assert top["exposures"] == ["m1"]
    assert set(top["explains"]) == {"f1", "f2", "f3", "f4", "f5"}
    assert top["unexplained"] == []
    assert top["missing_exposure"] is False

    assert result["anchor"]["disease"] == "viral_infection"
    assert result["anchor"]["verdict"] == "rejected"
    assert {"f2", "f4"} <= set(result["anchor"]["unexplained"])

    assert any(c["between"] == ["f6", "m1"] for c in result["conflicts"])
    assert result["next_best_test"]["kind"] == "test"
    assert result["next_best_test"]["code"] == "mydriasis"


def test_diagnose_is_deterministic(atropine_case, real_kb):
    """Одинаковый вход → одинаковый выход. / Same input → same output."""
    case = reveal_hidden(atropine_case)
    assert diagnose(case, real_kb) == diagnose(case, real_kb)


def test_diagnose_ignores_ground_truth(atropine_case, real_kb):
    """Движок не смотрит на ground_truth. / The engine never reads ground_truth."""
    case = reveal_hidden(atropine_case)
    tampered = dict(case, ground_truth="arrhythmia")
    stripped = {k: v for k, v in case.items() if k != "ground_truth"}
    assert diagnose(case, real_kb) == diagnose(tampered, real_kb) == diagnose(stripped, real_kb)
