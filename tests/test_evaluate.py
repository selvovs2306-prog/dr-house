"""Тесты оценки точности. / Evaluation tests."""

import json
import random
import shutil

from tests.conftest import ROOT
from engine.loader import reveal_hidden
from evaluate import (bias_metrics, evaluate_dir, format_bias, format_markdown, format_table,
                      gt_rank, main, summarize)
from perturb import drop_two, false_lead, generate_variants


def _row(dataset, kind, top1, top3_hit, margin=0.5):
    return {"set": dataset, "kind": kind, "top1": top1, "top3_hit": top3_hit, "margin": margin}


def test_gt_rank():
    result = {"hypotheses": [{"disease": "a"}, {"disease": "b"}]}
    assert gt_rank(result, "b") == 2
    assert gt_rank(result, "c") is None


def test_summarize_shares_order_and_margin():
    rows = [_row("cases", "full", True, True, 0.8), _row("cases", "full", False, True, 0.2),
            _row("cases", "base", False, False)]
    summary = summarize(rows)
    assert list(summary["cases"]) == ["base", "full"]
    assert summary["cases"]["full"] == {"n": 2, "top1": 0.5, "top3": 1.0, "margin": 0.5}
    assert "full" in format_table(summary)


def _bias_row(cid, kind, truth, anchor, anchor_rank, top1, hidden=True):
    return {"set": "cases", "case_id": cid, "kind": kind, "ground_truth": truth,
            "anchor": anchor, "anchor_rank": anchor_rank, "top1": top1, "has_hidden": hidden}


def test_bias_metrics():
    rows = [
        # неверный якорь, ждёт улику / wrong anchor, waits for evidence
        _bias_row("a", "base", "tox", "viral", 1, False),
        _bias_row("a", "full", "tox", "viral", 2, True),
        # неверный якорь, сразу правильно (без скрытых данных) / wrong anchor, no hidden data
        _bias_row("b", "base", "ckd", "dm", 2, True, hidden=False),
        _bias_row("b", "full", "ckd", "dm", 2, True, hidden=False),
        # контроль: якорь верный и сохранён / control: correct anchor kept
        _bias_row("c", "base", "viral", "viral", 1, True),
        _bias_row("c", "full", "viral", "viral", 1, True),
    ]
    bias = bias_metrics(rows)
    assert bias["anchor_rejected"] == {"n": 2, "rate": 1.0}
    assert bias["anchor_kept"] == {"n": 1, "rate": 1.0}
    assert bias["waits_for_evidence"] == {"n": 1, "rate": 1.0}
    assert "100% of 2" in format_bias(bias)
    md = format_markdown({"cases": {"full": {"n": 3, "top1": 1.0, "top3": 1.0, "margin": 0.7}}},
                         bias, 3)
    assert "Overcoming anchoring bias" in md and "| all data revealed | 3 | 100% |" in md


def test_bias_metrics_empty():
    assert bias_metrics([])["anchor_kept"] == {"n": 0, "rate": None}


def test_evaluate_dir_on_atropine(kb):
    rows, errors = evaluate_dir(ROOT / "cases", kb, "cases")
    assert errors == []
    by_kind = {r["variant"]: r for r in rows if r["case_id"] == "atropine_01"}
    assert by_kind["base"]["rank"] != 1      # демо: без аптеки не 1-е / demo: not #1
    assert by_kind["full"]["top1"]           # с аптекой — 1-е / with pharmacy — #1


def test_evaluate_dir_reports_bad_files(tmp_path, kb):
    (tmp_path / "broken.json").write_text("{not json")
    (tmp_path / "nogt.json").write_text(json.dumps(
        {"id": "x", "symptom_onset": "2026-01-01", "findings": []}))
    rows, errors = evaluate_dir(tmp_path, kb, "cases")
    assert rows == [] and len(errors) == 2


def test_new_perturbations(atropine_case, real_kb):
    full = reveal_hidden(atropine_case)
    two, gone = drop_two(full, random.Random("x"))
    assert len(gone) == 2 and len(two["findings"]) == len(full["findings"]) - 2
    lead, name = false_lead(full, real_kb, "anticholinergic_toxicity")
    assert name and "anticholinergic_toxicity" not in str(real_kb["drugs"][name]["causes"])
    assert lead["medications"][-1]["id"] == "lead1"
    kinds = {k for k, _, _ in generate_variants(full, real_kb, "anticholinergic_toxicity")}
    assert {"drop2", "false_lead"} <= kinds


def test_main_writes_results_and_markdown(tmp_path, capsys):
    cases = tmp_path / "cases"
    (cases / "blind").mkdir(parents=True)
    shutil.copy(ROOT / "cases" / "atropine_01.json", cases)
    out, md = tmp_path / "results.json", tmp_path / "RESULTS.md"
    main(["--cases", str(cases), "--kb", str(ROOT / "kb"), "--out", str(out),
          "--markdown", str(md)])
    data = json.loads(out.read_text(encoding="utf-8"))
    assert set(data) == {"summary", "bias", "rows", "errors"}
    assert "top-1" in capsys.readouterr().out
    assert md.read_text(encoding="utf-8").startswith("# Dr. House")
