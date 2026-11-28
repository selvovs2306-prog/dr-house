"""Оценка точности движка: топ-1 / топ-3 на cases/, испорченных копиях и cases/blind/.
Engine accuracy evaluation: top-1 / top-3 on cases/, corrupted copies and cases/blind/.

Единственное место, где читается ground_truth. / The only place that reads ground_truth.
cases/blind/ — только для отчёта, веса под него не подгонять.
cases/blind/ is for reporting only, never tune weights on it.

Запуск / Usage: python evaluate.py [--cases cases] [--kb kb] [--out results.json]
"""

import argparse
import json
import sys
from pathlib import Path

from engine.diagnose import diagnose
from engine.loader import ValidationError, load_case, load_kb, reveal_hidden
from perturb import generate_variants

KIND_ORDER = ("base", "full", "drop", "distractor", "noisy", "decoy")


def gt_rank(result, ground_truth):
    """Место правильного ответа (1-based) или None. / Rank of the true answer (1-based) or None."""
    ranking = [h["disease"] for h in result["hypotheses"]]
    return ranking.index(ground_truth) + 1 if ground_truth in ranking else None


def make_row(dataset, case_id, kind, variant, ground_truth, result):
    """Одна строка результатов. / One result row."""
    rank = gt_rank(result, ground_truth)
    return {
        "set": dataset,
        "case_id": case_id,
        "kind": kind,
        "variant": variant,
        "ground_truth": ground_truth,
        "top3": [h["disease"] for h in result["hypotheses"][:3]],
        "rank": rank,
        "top1": rank == 1,
        "top3_hit": rank is not None and rank <= 3,
    }


def scenarios(case, kb, ground_truth):
    """Все прогоны одного кейса: base (как есть), full (hidden раскрыты) и порча full.
    All runs of one case: base (as given), full (hidden revealed) and corruptions of full.

    Возвращает список (kind, variant, case). / Returns a list of (kind, variant, case).
    """
    full = reveal_hidden(case)
    runs = [("base", "base", case), ("full", "full", full)]
    return runs + generate_variants(full, kb, ground_truth)


def evaluate_case(case, kb, dataset):
    """Прогнать все сценарии одного кейса. / Run every scenario of one case."""
    ground_truth = case["ground_truth"]
    # Движку отдаём кейс без ground_truth. / The engine gets the case without ground_truth.
    blind = {k: v for k, v in case.items() if k != "ground_truth"}
    return [
        make_row(dataset, case["id"], kind, name, ground_truth, diagnose(variant, kb))
        for kind, name, variant in scenarios(blind, kb, ground_truth)
    ]


def evaluate_dir(case_dir, kb, dataset):
    """Прогнать все *.json папки. Возвращает (rows, errors).
    Run every *.json in a folder. Returns (rows, errors).
    """
    rows, errors = [], []
    for path in sorted(Path(case_dir).glob("*.json")):
        try:
            case = load_case(path)
        except (ValidationError, json.JSONDecodeError) as exc:
            errors.append({"file": str(path), "error": str(exc)})
            continue
        if not case.get("ground_truth"):
            errors.append({"file": str(path), "error": "missing ground_truth"})
            continue
        rows.extend(evaluate_case(case, kb, dataset))
    return rows, errors


def summarize(rows):
    """Точность по (набор, вид прогона). / Accuracy per (set, run kind).

    {set: {kind: {"n", "top1", "top3"}}}, доли 0..1. / shares 0..1.
    """
    summary = {}
    for row in rows:
        cell = summary.setdefault(row["set"], {}).setdefault(row["kind"], [0, 0, 0])
        cell[0] += 1
        cell[1] += row["top1"]
        cell[2] += row["top3_hit"]
    return {
        dataset: {
            kind: {"n": n, "top1": round(t1 / n, 3), "top3": round(t3 / n, 3)}
            for kind, (n, t1, t3) in sorted(kinds.items(), key=lambda kv: _kind_key(kv[0]))
        }
        for dataset, kinds in summary.items()
    }


def _kind_key(kind):
    return KIND_ORDER.index(kind) if kind in KIND_ORDER else len(KIND_ORDER)


def format_table(summary):
    """Таблица для консоли. / Console table."""
    lines = [f"{'set':<8} {'kind':<11} {'n':>4} {'top-1':>7} {'top-3':>7}", "-" * 41]
    for dataset, kinds in summary.items():
        for kind, s in kinds.items():
            lines.append(f"{dataset:<8} {kind:<11} {s['n']:>4} "
                         f"{s['top1']:>7.0%} {s['top3']:>7.0%}")
    return "\n".join(lines)


def format_failures(rows):
    """Список прогонов, где правильный ответ не на 1-м месте. / Runs where the truth is not #1."""
    bad = [r for r in rows if not r["top1"] and r["kind"] != "base"]
    return "\n".join(
        f"  {r['set']}/{r['case_id']} [{r['variant']}]: truth {r['ground_truth']} "
        f"rank {r['rank']}, top-3 {r['top3']}"
        for r in bad
    )


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python evaluate.py")
    parser.add_argument("--cases", default="cases", help="cases folder (blind/ inside)")
    parser.add_argument("--kb", default="kb", help="KB folder")
    parser.add_argument("--out", default="results.json", help="output JSON path")
    args = parser.parse_args(argv)

    kb = load_kb(args.kb)
    rows, errors = evaluate_dir(args.cases, kb, "cases")
    blind_rows, blind_errors = evaluate_dir(Path(args.cases) / "blind", kb, "blind")
    rows += blind_rows
    errors += blind_errors
    summary = summarize(rows)

    sys.stdout.reconfigure(encoding="utf-8")
    print(format_table(summary))
    print("\nbase = hidden_findings not revealed: if the key evidence is hidden, "
          "the truth is not expected at #1 here (demo scenario)")
    failures = format_failures(rows)
    if failures:
        print("\nTruth not at #1 (excluding base):\n" + failures)
    for e in errors:
        print(f"\nSKIPPED {e['file']}: {e['error']}")

    Path(args.out).write_text(
        json.dumps({"summary": summary, "rows": rows, "errors": errors},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\nSaved {args.out}")


if __name__ == "__main__":
    main()
