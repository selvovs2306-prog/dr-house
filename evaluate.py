"""Оценка точности движка: топ-1 / топ-3 на cases/, испорченных копиях и cases/blind/,
плюс метрики работы с bias (якорем) и ожидания улики.
Engine accuracy: top-1 / top-3 on cases/, corrupted copies and cases/blind/,
plus anchor-bias metrics and waiting for the key evidence.

Единственное место, где читается ground_truth. / The only place that reads ground_truth.
cases/blind/ — только для отчёта, веса под него не подгонять.
cases/blind/ is for reporting only, never tune weights on it.

Запуск / Usage:
    python evaluate.py [--cases cases] [--kb kb] [--out results.json] [--markdown docs/RESULTS.md]
"""

import argparse
import json
import sys
from pathlib import Path

from engine.diagnose import diagnose
from engine.loader import ValidationError, load_case, load_kb, reveal_hidden
from engine.scoring import DEFAULT_WEIGHTS
from perturb import generate_variants

KIND_ORDER = ("base", "full", "drop", "drop2", "distractor", "noisy", "decoy", "false_lead")
KIND_TEXT = {  # для отчёта / for the report
    "base": "before hidden data (demo start)",
    "full": "all data revealed",
    "drop": "one finding missing",
    "drop2": "two findings missing",
    "distractor": "misleading extra symptom",
    "noisy": "unreliable sources (reliability x0.6-1.0)",
    "decoy": "old medication outside its window",
    "false_lead": "wrong medication inside its window",
}


def gt_rank(result, ground_truth):
    """Место правильного ответа (1-based) или None. / Rank of the true answer (1-based) or None."""
    ranking = [h["disease"] for h in result["hypotheses"]]
    return ranking.index(ground_truth) + 1 if ground_truth in ranking else None


def make_row(dataset, case, kind, variant, ground_truth, result):
    """Одна строка результатов. / One result row."""
    rank = gt_rank(result, ground_truth)
    hyps = result["hypotheses"]
    anchor = result.get("anchor") or {}
    return {
        "set": dataset,
        "case_id": case["id"],
        "kind": kind,
        "variant": variant,
        "ground_truth": ground_truth,
        "anchor": anchor.get("disease"),
        "anchor_rank": anchor.get("rank"),
        "has_hidden": bool(case.get("hidden_findings")),
        # Спрятана ли сама причина (лекарство/воздействие), а не подтверждающий анализ.
        # Whether the cause itself (medication/exposure) is hidden, not a confirming test.
        "hidden_cause": any(h.get("type") in ("medication", "exposure")
                            for h in case.get("hidden_findings", [])),
        "top3": [h["disease"] for h in hyps[:3]],
        "rank": rank,
        "top1": rank == 1,
        "top3_hit": rank is not None and rank <= 3,
        # Отрыв лидера от второго места (уверенность). / Leader's lead over #2 (confidence).
        "margin": round(hyps[0]["score"] - hyps[1]["score"], 3) if len(hyps) > 1 else 1.0,
    }


def scenarios(case, kb, ground_truth):
    """Все прогоны одного кейса: base (как есть), full (hidden раскрыты) и порча full.
    All runs of one case: base (as given), full (hidden revealed) and corruptions of full.

    Возвращает список (kind, variant, case). / Returns a list of (kind, variant, case).
    """
    full = reveal_hidden(case)
    runs = [("base", "base", case), ("full", "full", full)]
    return runs + generate_variants(full, kb, ground_truth)


def evaluate_case(case, kb, dataset, weights=DEFAULT_WEIGHTS):
    """Прогнать все сценарии одного кейса. / Run every scenario of one case."""
    ground_truth = case["ground_truth"]
    # Движку отдаём кейс без ground_truth. / The engine gets the case without ground_truth.
    blind = {k: v for k, v in case.items() if k != "ground_truth"}
    return [
        make_row(dataset, case, kind, name, ground_truth, diagnose(variant, kb, weights=weights))
        for kind, name, variant in scenarios(blind, kb, ground_truth)
    ]


def load_cases(case_dir):
    """Загрузить все *.json папки. Возвращает (cases, errors). / Load every *.json; (cases, errors)."""
    cases, errors = [], []
    for path in sorted(Path(case_dir).glob("*.json")):
        try:
            case = load_case(path)
        except (ValidationError, json.JSONDecodeError) as exc:
            errors.append({"file": str(path), "error": str(exc)})
            continue
        if not case.get("ground_truth"):
            errors.append({"file": str(path), "error": "missing ground_truth"})
            continue
        cases.append(case)
    return cases, errors


def evaluate_dir(case_dir, kb, dataset, weights=DEFAULT_WEIGHTS):
    """Прогнать все *.json папки. Возвращает (rows, errors).
    Run every *.json in a folder. Returns (rows, errors).
    """
    cases, errors = load_cases(case_dir)
    rows = [row for case in cases for row in evaluate_case(case, kb, dataset, weights)]
    return rows, errors


def summarize(rows):
    """Точность по (набор, вид прогона). / Accuracy per (set, run kind).

    {set: {kind: {"n", "top1", "top3", "margin"}}}, доли 0..1. / shares 0..1.
    """
    summary = {}
    for row in rows:
        cell = summary.setdefault(row["set"], {}).setdefault(row["kind"], [0, 0, 0, 0.0])
        cell[0] += 1
        cell[1] += row["top1"]
        cell[2] += row["top3_hit"]
        cell[3] += row.get("margin", 0.0)
    return {
        dataset: {
            kind: {"n": n, "top1": round(t1 / n, 3), "top3": round(t3 / n, 3),
                   "margin": round(m / n, 3)}
            for kind, (n, t1, t3, m) in sorted(kinds.items(), key=lambda kv: _kind_key(kv[0]))
        }
        for dataset, kinds in summary.items()
    }


def _share(hits, total):
    return {"n": total, "rate": round(hits / total, 3) if total else None}


def bias_metrics(rows, dataset="cases"):
    """Работа с якорем и ожидание улики (по прогонам base/full одного набора).
    Anchor handling and waiting for the evidence (base/full runs of one set).

    - anchor_rejected: якорь неверный → после всех данных он не на 1-м месте;
      wrong anchor → not ranked #1 once all data is in.
    - anchor_kept: якорь верный (контроль) → остаётся на 1-м месте;
      correct anchor (control) → stays #1.
    - waits_for_evidence: спрятана сама причина (лекарство) → до неё ответ НЕ на 1-м месте,
      после — на 1-м; hidden cause (medication) → truth NOT #1 before it and #1 after.
    - found_after_reveal: любой кейс со скрытыми данными → после раскрытия ответ на 1-м месте;
      any case with hidden data → truth is #1 once it is revealed.
    """
    by = {(r["case_id"], r["kind"]): r for r in rows if r["set"] == dataset}
    full = [r for (cid, kind), r in by.items() if kind == "full" and r["anchor"]]
    wrong = [r for r in full if r["anchor"] != r["ground_truth"]]
    right = [r for r in full if r["anchor"] == r["ground_truth"]]
    hidden = [r for r in wrong if r["has_hidden"]]
    cause_hidden = [r for r in hidden if r.get("hidden_cause", True)]
    waits = [r for r in cause_hidden if not by[(r["case_id"], "base")]["top1"] and r["top1"]]
    return {
        "anchor_rejected": _share(sum(r["anchor_rank"] != 1 for r in wrong), len(wrong)),
        "anchor_kept": _share(sum(r["anchor_rank"] == 1 for r in right), len(right)),
        "waits_for_evidence": _share(len(waits), len(cause_hidden)),
        "found_after_reveal": _share(sum(r["top1"] for r in hidden), len(hidden)),
    }


def _kind_key(kind):
    return KIND_ORDER.index(kind) if kind in KIND_ORDER else len(KIND_ORDER)


def format_table(summary):
    """Таблица для консоли. / Console table."""
    lines = [f"{'set':<8} {'kind':<11} {'n':>4} {'top-1':>7} {'top-3':>7} {'margin':>7}",
             "-" * 49]
    for dataset, kinds in summary.items():
        for kind, s in kinds.items():
            lines.append(f"{dataset:<8} {kind:<11} {s['n']:>4} "
                         f"{s['top1']:>7.0%} {s['top3']:>7.0%} {s.get('margin', 0):>7.2f}")
    return "\n".join(lines)


def format_bias(bias):
    """Метрики bias для консоли. / Bias metrics for the console."""
    def cell(m):
        return "n/a" if m["rate"] is None else f"{m['rate']:.0%} of {m['n']}"
    return ("Anchor bias (cases/, all data revealed):\n"
            f"  wrong initial diagnosis rejected : {cell(bias['anchor_rejected'])}\n"
            f"  correct initial diagnosis kept   : {cell(bias['anchor_kept'])}\n"
            f"  waits for the hidden cause       : {cell(bias['waits_for_evidence'])}\n"
            f"  finds the cause after hidden data: {cell(bias['found_after_reveal'])}")


def format_failures(rows):
    """Список прогонов, где правильный ответ не на 1-м месте. / Runs where the truth is not #1."""
    bad = [r for r in rows if not r["top1"] and r["kind"] != "base"]
    return "\n".join(
        f"  {r['set']}/{r['case_id']} [{r['variant']}]: truth {r['ground_truth']} "
        f"rank {r['rank']}, top-3 {r['top3']}"
        for r in bad
    )


def format_markdown(summary, bias, n_cases):
    """Отчёт для питча (docs/RESULTS.md). / Report for the pitch (docs/RESULTS.md)."""
    def pct(x):
        return "n/a" if x is None else f"{x:.0%}"
    out = ["# Dr. House — evaluation results", "",
           f"Generated by `python evaluate.py --markdown docs/RESULTS.md` on {n_cases} synthetic "
           "cases in `cases/`. The engine is deterministic: the same input always gives the "
           "same output.", "",
           "## Accuracy and robustness", "",
           "| Scenario | Runs | Top-1 | Top-3 | Avg. lead over #2 |", "|---|---|---|---|---|"]
    for kind, s in summary.get("cases", {}).items():
        out.append(f"| {KIND_TEXT.get(kind, kind)} | {s['n']} | {pct(s['top1'])} | "
                   f"{pct(s['top3'])} | {s['margin']:.2f} |")
    out += ["", "\"Before hidden data\" is the demo start: when the key evidence is still hidden,",
            "the true cause is *not expected* at #1 — the engine should ask for it instead.", "",
            "## Overcoming anchoring bias", "",
            "| Check | Result |", "|---|---|",
            f"| Wrong initial diagnosis rejected | {pct(bias['anchor_rejected']['rate'])} "
            f"of {bias['anchor_rejected']['n']} |",
            f"| Correct initial diagnosis kept (control cases) | {pct(bias['anchor_kept']['rate'])} "
            f"of {bias['anchor_kept']['n']} |",
            f"| Waits for the hidden cause (medication), then finds it | "
            f"{pct(bias['waits_for_evidence']['rate'])} of {bias['waits_for_evidence']['n']} |",
            f"| Finds the cause once hidden data (records, labs) arrives | "
            f"{pct(bias['found_after_reveal']['rate'])} of {bias['found_after_reveal']['n']} |"]
    blind = summary.get("blind")
    if blind:
        out += ["", "## Blind cases (written by another team member, never used for tuning)", "",
                "Written by another team member; the engine's weights were never adjusted "
                "to them, so they show how it generalises to unseen cases.", "",
                "| Scenario | Runs | Top-1 | Top-3 |", "|---|---|---|---|"]
        for kind, s in blind.items():
            out.append(f"| {KIND_TEXT.get(kind, kind)} | {s['n']} | {pct(s['top1'])} | "
                       f"{pct(s['top3'])} |")
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python evaluate.py")
    parser.add_argument("--cases", default="cases", help="cases folder (blind/ inside)")
    parser.add_argument("--kb", default="kb", help="KB folder")
    parser.add_argument("--out", default="results.json", help="output JSON path")
    parser.add_argument("--markdown", help="also write a Markdown report (e.g. docs/RESULTS.md)")
    args = parser.parse_args(argv)

    kb = load_kb(args.kb)
    rows, errors = evaluate_dir(args.cases, kb, "cases")
    blind_rows, blind_errors = evaluate_dir(Path(args.cases) / "blind", kb, "blind")
    n_cases = len({r["case_id"] for r in rows})
    rows += blind_rows
    errors += blind_errors
    summary = summarize(rows)
    bias = bias_metrics(rows)

    sys.stdout.reconfigure(encoding="utf-8")
    print(format_table(summary))
    print("\n" + format_bias(bias))
    print("\nbase = hidden_findings not revealed: if the key evidence is hidden, "
          "the truth is not expected at #1 here (demo scenario)")
    failures = format_failures(rows)
    if failures:
        print("\nTruth not at #1 (excluding base):\n" + failures)
    for e in errors:
        print(f"\nSKIPPED {e['file']}: {e['error']}")

    Path(args.out).write_text(
        json.dumps({"summary": summary, "bias": bias, "rows": rows, "errors": errors},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nSaved {args.out}")
    if args.markdown:
        Path(args.markdown).write_text(format_markdown(summary, bias, n_cases), encoding="utf-8")
        print(f"Saved {args.markdown}")


if __name__ == "__main__":
    main()
