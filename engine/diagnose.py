"""Главная точка входа: diagnose(case, kb, hypotheses=None) -> dict по контракту.
Main entry point: diagnose(case, kb, hypotheses=None) -> dict per the contract.

ground_truth здесь никогда не читается. / ground_truth is never read here.
"""

from engine.conflicts import detect_conflicts
from engine.findings import describe, observed_codes, onset_date
from engine.loader import prepare_case
from engine.next_test import next_best_test
from engine.scoring import (DEFAULT_WEIGHTS, apply_exposure_gate, failed_treatments,
                            rank, score_hypothesis, softmax)
from engine.temporal import case_exposures, find_exposures

NOT_IN_KB = "not in KB: no data on which findings this disease explains"


def candidate_diseases(kb_diseases, hypotheses, anchor):
    """Разделить гипотезы (переданные или все из kb, плюс якорь) на известные и неизвестные.
    Split hypotheses (given ones or all of kb, plus the anchor) into known and unknown.

    Неизвестные — которых нет в справочнике: их нечем оценить, но и молча терять нельзя.
    Unknown ones are missing from the KB: they cannot be scored, but must not vanish silently.
    Возвращает (known, unknown), порядок сохраняется. / Returns (known, unknown), order kept.
    """
    names = list(hypotheses) if hypotheses else list(kb_diseases)
    if anchor and anchor not in names:
        names.append(anchor)
    known, unknown, seen = [], [], set()
    for name in names:
        if name in seen:
            continue
        seen.add(name)
        (known if name in kb_diseases else unknown).append(name)
    return known, unknown


def anchor_verdict(anchor, ranked, case):
    """Блок anchor: место якоря, что он не объясняет и вердикт.
    The anchor block: its rank, what it fails to explain, and the verdict.

    rejected  — якорь не на 1-м месте / anchor is not ranked first;
    doubtful  — на 1-м, но есть необъяснённое, противоречия или лечение не помогло /
                first, but has unexplained or contradicting findings, or failed treatment;
    supported — на 1-м и всё объясняет / first and explains everything;
    unknown   — якоря нет в справочнике / anchor is missing from the KB.
    """
    if not anchor:
        return None
    position = next((i for i, h in enumerate(ranked) if h["disease"] == anchor), None)
    if position is None:
        return {"disease": anchor, "verdict": "unknown", "rank": None,
                "unexplained": [], "contradicts": [], "treatment_failed": False}
    entry = ranked[position]
    failed = bool(failed_treatments(anchor, case.get("treatments", [])))
    if position > 0:
        verdict = "rejected"
    elif entry["unexplained"] or entry["contradicts"] or failed:
        verdict = "doubtful"
    else:
        verdict = "supported"
    return {"disease": anchor, "verdict": verdict, "rank": position + 1,
            "unexplained": entry["unexplained"], "contradicts": entry["contradicts"],
            "treatment_failed": failed}


def anchor_line(block, ranked, case):
    """Строка для цепочки лидера: почему у якоря такой вердикт. None для unknown.
    Line for the leader's chain: why the anchor got its verdict. None for unknown.
    """
    if block is None or block["verdict"] == "unknown":
        return None
    by_id = {f["id"]: f for f in case["findings"]}
    parts = []
    if block["unexplained"]:
        parts.append("does not explain " + ", ".join(describe(by_id[i]) for i in block["unexplained"]))
    if block["contradicts"]:
        parts.append("is contradicted by " + ", ".join(describe(by_id[i]) for i in block["contradicts"]))
    if block["treatment_failed"]:
        parts.append("its treatment had no effect")
    name = block["disease"]
    if block["verdict"] == "rejected":
        leader = ranked[0]
        if name in leader.get("root_cause_of", []):
            return (f"Anchor diagnosis {name} is a consequence, not the root cause: "
                    f"{leader['disease']} explains it → rejected as the final answer")
        reason = "; ".join(parts) if parts else f"scores lower than {leader['disease']}"
        return f"Anchor diagnosis {name} {reason} → rejected"
    if block["verdict"] == "doubtful":
        return f"Anchor diagnosis {name} leads, but {'; '.join(parts)} → doubtful"
    return f"Anchor diagnosis {name} explains all abnormal findings → supported"


def diagnose(case, kb, hypotheses=None, weights=DEFAULT_WEIGHTS):
    """Проверить гипотезы и вернуть ответ движка по контракту.
    Check hypotheses and return the engine response per the contract.

    Некорректный пациент → ValidationError с понятным текстом (а не KeyError).
    An invalid case → ValidationError with a readable message (not a KeyError).
    """
    case = prepare_case(case)
    diseases = kb["diseases"]
    onset = onset_date(case)
    anchor = case.get("anchor_diagnosis")

    conflicts, multipliers = detect_conflicts(case)
    exposures = find_exposures(case_exposures(case), onset, kb["drugs"])
    known, unknown = candidate_diseases(diseases, hypotheses, anchor)

    scored = [
        score_hypothesis(name, diseases[name], case, exposures, onset, multipliers, weights,
                         kb_diseases=diseases)
        for name in known
    ]
    ranked = rank(apply_exposure_gate(scored, weights))
    probs = softmax([h["raw"] for h in ranked], weights.temperature)

    anchor_block = anchor_verdict(anchor, ranked, case)
    line = anchor_line(anchor_block, ranked, case)
    if line:
        ranked[0] = dict(ranked[0], evidence_chain=ranked[0]["evidence_chain"] + [line])

    hypotheses_out = [
        {
            "disease": h["disease"],
            "score": round(p, 3),
            "explains": h["explains"],
            "contradicts": h["contradicts"],
            "unexplained": h["unexplained"],
            "exposures": h["exposures"],
            "missing_exposure": h["gated"],
            "evidence_chain": h["evidence_chain"],
        }
        for h, p in zip(ranked, probs)
    ]

    return {
        "case_id": case["id"],
        "anchor": anchor_block,
        "hypotheses": hypotheses_out,
        "unscored": [{"disease": name, "reason": NOT_IN_KB} for name in unknown],
        "conflicts": conflicts,
        "next_best_test": next_best_test(ranked, diseases, observed_codes(case["findings"])),
    }
