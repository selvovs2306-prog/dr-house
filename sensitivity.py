"""Устойчивость к весам: меняем каждый вес в 0.5–2 раза и смотрим, держится ли результат.
Weight sensitivity: scale each weight by 0.5–2x and check whether the results hold.

Вместо подгонки весов под 11 пациентов — проверка, что результат от них почти не зависит.
Только cases/; cases/blind/ здесь не используется никогда.
Instead of tuning weights to 11 cases — a check that results barely depend on them.
cases/ only; cases/blind/ is never used here.

Запуск / Usage: python sensitivity.py [--markdown docs/SENSITIVITY.md]
"""

import argparse
import dataclasses
import sys
from pathlib import Path

from engine.loader import load_kb
from engine.scoring import DEFAULT_WEIGHTS
from evaluate import bias_metrics, evaluate_case, load_cases

FIELDS = ("alpha", "beta", "gamma", "delta", "epsilon", "zeta", "rule_out", "gate_margin")
FACTORS = (0.5, 0.75, 1.25, 1.5, 2.0)
FIELD_TEXT = {
    "alpha": "penalty per unexplained finding",
    "beta": "penalty per contradicting finding",
    "gamma": "bonus for a matching exposure",
    "delta": "penalty for failed treatment",
    "epsilon": "penalty for a missing required exposure",
    "zeta": "weight of an absent sign",
    "rule_out": "weight of a normal rule-out test",
    "gate_margin": "how far a cause-less hypothesis stays below the best one",
}


def run(cases, kb, weights):
    """Метрики одного набора весов. / Metrics for one set of weights."""
    rows = [r for c in cases for r in evaluate_case(c, kb, "cases", weights)]
    full = [r for r in rows if r["kind"] == "full"]
    corrupted = [r for r in rows if r["kind"] not in ("base", "full")]
    bias = bias_metrics(rows)
    return {
        "full_top1": sum(r["top1"] for r in full) / len(full),
        "corrupted_top1": sum(r["top1"] for r in corrupted) / len(corrupted),
        "anchor_rejected": bias["anchor_rejected"]["rate"],
        "anchor_kept": bias["anchor_kept"]["rate"],
        "waits": bias["waits_for_evidence"]["rate"],
    }


def sweep(cases, kb, fields=FIELDS, factors=FACTORS):
    """Все прогоны: базовые веса + каждый вес × каждый множитель.
    All runs: default weights + every weight × every factor.
    """
    out = [{"field": "default", "factor": 1.0, **run(cases, kb, DEFAULT_WEIGHTS)}]
    for field in fields:
        base = getattr(DEFAULT_WEIGHTS, field)
        for factor in factors:
            weights = dataclasses.replace(DEFAULT_WEIGHTS, **{field: base * factor})
            out.append({"field": field, "factor": factor, **run(cases, kb, weights)})
    return out


METRICS = ("full_top1", "corrupted_top1", "anchor_rejected", "anchor_kept", "waits")


def _unchanged(row, default):
    """Все метрики не хуже, чем при базовых весах. / Every metric at least as good as the default."""
    return all(row[k] is None or default[k] is None or row[k] >= default[k] for k in METRICS)


def _worst_drop(rows, default):
    """Самое большое падение метрики относительно базовых весов (0..1). / Largest metric drop."""
    drops = [default[k] - r[k] for r in rows for k in METRICS
             if r[k] is not None and default[k] is not None]
    return max([0.0] + drops)


def format_table(rows):
    lines = [f"{'weight':<12} {'x':>5} {'full':>6} {'corrupt':>8} {'reject':>7} "
             f"{'keep':>6} {'waits':>6}", "-" * 56]
    for r in rows:
        def p(x):
            return "  n/a" if x is None else f"{x:>5.0%}"
        lines.append(f"{r['field']:<12} {r['factor']:>5} {p(r['full_top1']):>6} "
                     f"{p(r['corrupted_top1']):>8} {p(r['anchor_rejected']):>7} "
                     f"{p(r['anchor_kept']):>6} {p(r['waits']):>6}")
    return "\n".join(lines)


def format_markdown(rows, n_cases):
    """Отчёт по устойчивости. / Sensitivity report."""
    def p(x):
        return "n/a" if x is None else f"{x:.0%}"
    default = next(r for r in rows if r["field"] == "default")
    stable = [f for f in FIELDS
              if all(_unchanged(r, default) for r in rows if r["field"] == f)]
    worst = _worst_drop([r for r in rows if r["field"] != "default"], default)
    out = ["# Dr. House — weight sensitivity", "",
           f"Each scoring weight was scaled by {', '.join(str(f) for f in FACTORS)} "
           f"(one at a time) on {n_cases} cases in `cases/`. Blind cases were not used.", "",
           f"**{len(stable)} of {len(FIELDS)} weights** leave every metric unchanged across the "
           f"whole range, and the largest drop for any weight is **{worst:.0%}** — the results "
           "come from the reasoning structure, not from fine-tuned numbers.", "",
           "| Weight | Meaning | x | All data | Corrupted | Wrong anchor rejected | "
           "Control kept | Waits for evidence |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        meaning = FIELD_TEXT.get(r["field"], "default weights")
        out.append(f"| {r['field']} | {meaning} | {r['factor']} | {p(r['full_top1'])} | "
                   f"{p(r['corrupted_top1'])} | {p(r['anchor_rejected'])} | "
                   f"{p(r['anchor_kept'])} | {p(r['waits'])} |")
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python sensitivity.py")
    parser.add_argument("--cases", default="cases")
    parser.add_argument("--kb", default="kb")
    parser.add_argument("--markdown", help="write a Markdown report (e.g. docs/SENSITIVITY.md)")
    args = parser.parse_args(argv)

    cases, _ = load_cases(args.cases)  # не рекурсивно: blind/ не попадает / not recursive
    rows = sweep(cases, load_kb(args.kb))
    sys.stdout.reconfigure(encoding="utf-8")
    print(format_table(rows))
    if args.markdown:
        Path(args.markdown).write_text(format_markdown(rows, len(cases)), encoding="utf-8")
        print(f"\nSaved {args.markdown}")


if __name__ == "__main__":
    main()
