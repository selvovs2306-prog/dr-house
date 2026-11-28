"""Тесты оценки точности. / Evaluation tests."""

import json
import shutil

from tests.conftest import ROOT
from evaluate import evaluate_dir, format_table, gt_rank, main, summarize


def _row(dataset, kind, top1, top3_hit):
    return {"set": dataset, "kind": kind, "top1": top1, "top3_hit": top3_hit}


def test_gt_rank():
    result = {"hypotheses": [{"disease": "a"}, {"disease": "b"}]}
    assert gt_rank(result, "b") == 2
    assert gt_rank(result, "c") is None


def test_summarize_shares_and_order():
    rows = [_row("cases", "full", True, True), _row("cases", "full", False, True),
            _row("cases", "base", False, False)]
    summary = summarize(rows)
    assert list(summary["cases"]) == ["base", "full"]
    assert summary["cases"]["full"] == {"n": 2, "top1": 0.5, "top3": 1.0}
    assert "full" in format_table(summary)


def test_evaluate_dir_on_atropine(kb):
    rows, errors = evaluate_dir(ROOT / "cases", kb, "cases")
    assert errors == []
    by_kind = {r["variant"]: r for r in rows if r["case_id"] == "atropine_01"}
    assert by_kind["base"]["rank"] == 2      # демо: без аптеки не 1-е / demo: not #1
    assert by_kind["full"]["top1"]           # с аптекой — 1-е / with pharmacy — #1


def test_evaluate_dir_reports_bad_files(tmp_path, kb):
    (tmp_path / "broken.json").write_text("{not json")
    (tmp_path / "nogt.json").write_text(json.dumps(
        {"id": "x", "symptom_onset": "2026-01-01", "findings": []}))
    rows, errors = evaluate_dir(tmp_path, kb, "cases")
    assert rows == [] and len(errors) == 2


def test_main_writes_results(tmp_path, capsys):
    cases = tmp_path / "cases"
    (cases / "blind").mkdir(parents=True)
    shutil.copy(ROOT / "cases" / "atropine_01.json", cases)
    out = tmp_path / "results.json"
    main(["--cases", str(cases), "--kb", str(ROOT / "kb"), "--out", str(out)])
    data = json.loads(out.read_text(encoding="utf-8"))
    assert set(data) == {"summary", "rows", "errors"}
    assert "top-1" in capsys.readouterr().out
