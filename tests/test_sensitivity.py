"""Тесты анализа устойчивости к весам. / Weight sensitivity tests."""

from engine.loader import load_kb
from evaluate import load_cases
from sensitivity import format_markdown, format_table, sweep
from tests.conftest import ROOT


def test_sweep_default_and_one_weight():
    cases, _ = load_cases(ROOT / "cases")
    rows = sweep(cases, load_kb(ROOT / "kb"), fields=("gamma",), factors=(0.5,))
    assert [(r["field"], r["factor"]) for r in rows] == [("default", 1.0), ("gamma", 0.5)]
    assert 0.0 < rows[0]["full_top1"] <= 1.0
    assert "gamma" in format_table(rows)
    assert format_markdown(rows, len(cases)).startswith("# Dr. House — weight sensitivity")
