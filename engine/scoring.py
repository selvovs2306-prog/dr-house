"""Оценка гипотез: балл и строки evidence_chain.
Hypothesis scoring: score and evidence_chain lines.
"""

import math
from dataclasses import dataclass, field

from engine.findings import (NORMAL_PREFIX, base_code, describe, effective_reliability,
                             is_abnormal, is_absent, is_normal)
from engine.causal import inherited_findings
from engine.temporal import exposures_for


@dataclass(frozen=True)
class Weights:
    """Веса формулы балла (тюнить только по cases/, не по cases/blind/).
    Score formula weights (tune on cases/ only, never on cases/blind/).
    """
    alpha: float = 0.5      # штраф за необъяснённые / penalty per unexplained
    beta: float = 1.0       # штраф за противоречащие / penalty per contradicting
    gamma: float = 1.5      # бонус за экспозицию / exposure bonus
    delta: float = 1.0      # штраф за неэффективное лечение / failed treatment penalty
    epsilon: float = 1.5    # штраф: нужна экспозиция, а её нет / missing required exposure
    zeta: float = 0.5       # вес отсутствующего признака / weight of an absent sign
    # Нормальный результат главного теста болезни (normal_bp, нормальный hba1c) её почти
    # исключает. / A normal result of a disease's defining test nearly rules it out.
    rule_out: float = 3.0
    # Сколько разных положительных тестов нужно, чтобы назвать болезнь первопричиной.
    # How many different positive tests are needed to call a disease a root cause.
    root_cause_min_confirm: int = 2
    # Температура softmax: >1 — проценты мягче (порядок гипотез не меняется).
    # Softmax temperature: >1 makes percentages softer (the ranking does not change).
    temperature: float = 2.0
    prior: dict = field(default_factory=lambda: {"common": 0.5, "uncommon": 0.25, "rare": 0.0})
    # Насколько гипотеза без найденной причины ниже лучшей «обычной».
    # How far below the best regular hypothesis a cause-less one is capped.
    gate_margin: float = 0.5


DEFAULT_WEIGHTS = Weights()


def days_text(n):
    """Интервал словами: «1 day», «2 days», «about 3 months», «about 20 years».
    Interval as text: "1 day", "2 days", "about 3 months", "about 20 years".
    """
    if n >= 730:
        return f"about {round(n / 365)} years"
    if n >= 60:
        return f"about {round(n / 30)} months"
    return f"{n} day" if n == 1 else f"{n} days"


def _codes(findings):
    return ", ".join(describe(f) for f in findings)


def _rel_sum(findings, multipliers):
    return sum(effective_reliability(f, multipliers) for f in findings)


def match_findings(kb_entry, findings):
    """Разложить находки на explains / contradicts / unexplained.
    Split findings into explains / contradicts / unexplained.

    Объясняет: отклонение с кодом из typical ИЛИ confirm (положительный тест подтверждает).
    Explains: an abnormal finding whose code is in typical OR confirm (a positive test confirms).
    Противоречит: код из against; нормальный результат теста из confirm;
    нормальный результат, записанный в against как "normal_<code>".
    Contradicts: a code in against; a normal result of a confirm test;
    a normal result listed in against as "normal_<code>".
    Отсутствующий признак ("present": false): если болезнь его ожидает (typical / confirm) —
    противоречит; если болезнь предсказывает его отсутствие (against) — объясняет.
    An absent sign ("present": false): contradicts a disease that expects it (typical /
    confirm); is explained by a disease that predicts its absence (against).
    Противоречащая находка не считается ещё и необъяснённой (без двойного штрафа).
    A contradicting finding is not also counted as unexplained (no double penalty).
    """
    explain_codes = set(kb_entry["typical"]) | set(kb_entry["confirm"])
    against, confirm = set(kb_entry["against"]), set(kb_entry["confirm"])
    explains, contradicts = [], []
    for f in findings:
        if "code" not in f:
            continue
        if is_absent(f):
            if f["code"].startswith(NORMAL_PREFIX):
                continue  # «нормы нет» = отклонение, уже сказано самим анализом / redundant
            if f["code"] in against:
                explains.append(f)
            elif f["code"] in explain_codes:
                contradicts.append(f)
            continue
        if is_normal(f):
            code = base_code(f)
            if code in confirm or NORMAL_PREFIX + code in against:
                contradicts.append(f)
        elif f["code"] in against:
            contradicts.append(f)
        elif f["code"] in explain_codes:
            explains.append(f)
    used = {f["id"] for f in explains + contradicts}
    unexplained = [f for f in findings if is_abnormal(f) and f["id"] not in used]
    return explains, contradicts, unexplained


def evidence_weight(finding, kb_entry, role, weights=DEFAULT_WEIGHTS):
    """Вес находки в балле. role: "explains" или "contradicts".
    A finding's weight in the score. role: "explains" or "contradicts".

    Отсутствующий признак слабее присутствующего (zeta), кроме отсутствия
    подтверждающего признака из confirm (beta). Нормальный результат исключающего теста —
    сильнее обычного довода против (rule_out).
    An absent sign is weaker than a present one (zeta), except a missing confirm sign (beta).
    A normal result of a rule-out test is stronger than a regular contradiction (rule_out).
    """
    if not is_absent(finding):
        if role == "explains":
            return 1.0
        return weights.rule_out if is_normal(finding) else weights.beta
    if role == "explains":
        return weights.zeta
    return weights.beta if finding["code"] in kb_entry["confirm"] else weights.zeta


def _weighted_sum(findings, kb_entry, role, multipliers, weights):
    return sum(evidence_weight(f, kb_entry, role, weights) * effective_reliability(f, multipliers)
               for f in findings)


def failed_treatments(disease, treatments):
    """Лечение этой болезни, которое не помогло. / Treatments for this disease that failed."""
    return [t for t in treatments if t.get("for") == disease and t.get("outcome") == "no_effect"]


def score_hypothesis(disease, kb_entry, case, exposures, onset, multipliers,
                     weights=DEFAULT_WEIGHTS, kb_diseases=None):
    """Посчитать сырой балл одной гипотезы и её цепочку доказательств.
    Compute one hypothesis' raw score and its evidence chain.

    kb_diseases (весь справочник) нужен для первопричин: болезнь с прямым подтверждением
    объясняет и находки своих последствий (can_be_caused_by).
    kb_diseases (the whole KB) enables root causes: a disease with direct support also
    explains the findings of its consequences (can_be_caused_by).
    """
    findings = case["findings"]
    explains, contradicts, unexplained = match_findings(kb_entry, findings)
    inherited, consequences, support, pending = [], [], [], []
    if kb_diseases:
        own_ids = {f["id"] for f in explains + contradicts}
        has_cause = 1 if exposures_for(disease, exposures) else 0
        inherited, consequences, support = inherited_findings(
            disease, kb_diseases, findings, own_ids, match_findings,
            weights.root_cause_min_confirm, has_cause)
        if support and not inherited:
            # Одного теста мало: какие последствия болезнь объяснила бы при втором тесте?
            # One test is not enough: which consequences would a second test unlock?
            _, pending, _ = inherited_findings(disease, kb_diseases, findings, own_ids,
                                               match_findings, 1)
        inherited_ids = {f["id"] for f in inherited}
        explains = explains + inherited
        unexplained = [f for f in unexplained if f["id"] not in inherited_ids]
    own_exposures = exposures_for(disease, exposures)
    failed = failed_treatments(disease, case.get("treatments", []))
    n_abnormal = sum(1 for f in findings if is_abnormal(f))
    chain = []

    raw = _weighted_sum(explains, kb_entry, "explains", multipliers, weights)
    raw -= weights.alpha * _rel_sum(unexplained, multipliers)
    raw -= _weighted_sum(contradicts, kb_entry, "contradicts", multipliers, weights)

    for e in own_exposures:
        chain.append(
            f"{e['name']} started {e['start']} (source: {e['source']}), "
            f"symptoms since {onset.isoformat()} — {days_text(e['days_before'])} later"
        )
        chain.append(f"According to the KB, {e['name']} causes {disease}")
    if own_exposures:
        raw += weights.gamma

    if support and not inherited and kb_diseases and pending:
        chain.append(
            f"Only one line of evidence for {disease} ({_codes(support)}) → not enough to "
            f"call it the root cause of {', '.join(pending)}; a second confirm test or a known "
            f"cause is needed"
        )
    if inherited:
        chain.append(
            f"Positive {_codes(support)}{' and a known cause' if has_cause else ''} confirm "
            f"{disease}; according to the KB, "
            f"{disease} can cause {', '.join(consequences)} → it also explains "
            f"{_codes(inherited)}"
        )

    n_explained = sum(1 for f in explains if is_abnormal(f))
    if explains:
        chain.append(
            f"{disease} explains {n_explained} of {n_abnormal} abnormal findings: "
            f"{_codes(explains)}"
        )
    if unexplained:
        chain.append(f"{disease} does not explain: {_codes(unexplained)}")
    if contradicts:
        chain.append(f"Against {disease}: {_codes(contradicts)}")

    for t in failed:
        chain.append(
            f"Treatment {t['name']} (for {disease}) — outcome: no_effect → score lowered"
        )
    if failed:
        raw -= weights.delta

    requires = bool(kb_entry.get("requires_exposure"))
    if requires and not own_exposures:
        chain.append(
            f"{disease} requires an exposure, but none of its known causes (medication "
            f"or other exposure) was found in the expected time window before "
            f"{onset.isoformat()} → score lowered"
        )
        raw -= weights.epsilon

    prior = kb_entry.get("prior", "rare")
    bonus = weights.prior.get(prior, 0.0)
    if bonus:
        chain.append(f"Prior frequency of {disease}: {prior} → small bonus")
        raw += bonus

    return {
        "disease": disease,
        "raw": raw,
        "explains": [f["id"] for f in explains],
        "contradicts": [f["id"] for f in contradicts],
        "unexplained": [f["id"] for f in unexplained],
        "exposures": [e["id"] for e in own_exposures],
        "gated": requires and not own_exposures,
        "root_cause_of": consequences,
        "evidence_chain": chain,
    }


def apply_exposure_gate(scored, weights=DEFAULT_WEIGHTS):
    """Гипотеза без найденной причины не может обогнать лучшую обычную гипотезу.
    A hypothesis without a found cause cannot outrank the best regular one.

    Все такие гипотезы сдвигаются вниз на ОДНУ величину, поэтому порядок и разрывы между
    ними сохраняются (раньше они слипались в одну точку). Если все гипотезы без
    причины — ничего не меняем.
    All such hypotheses shift down by the SAME amount, so their order and gaps are kept
    (they used to collapse into one point). If every hypothesis lacks a cause, nothing changes.
    """
    regular = [h for h in scored if not h["gated"]]
    gated = [h for h in scored if h["gated"]]
    if not regular or not gated:
        return scored
    best = max(regular, key=lambda h: (h["raw"], h["disease"]))
    cap = best["raw"] - weights.gate_margin
    offset = max(h["raw"] for h in gated) - cap
    if offset <= 0:
        return scored
    out = []
    for h in scored:
        if h["gated"]:
            h = dict(h, raw=h["raw"] - offset, evidence_chain=h["evidence_chain"] + [
                f"No cause (exposure) found for {h['disease']} → capped below "
                f"{best['disease']} until confirmed; request medication records "
                f"(source: pharmacy)"
            ])
        out.append(h)
    return out


def softmax(values, temperature=1.0):
    """Нормализация в 0..1 с суммой 1; temperature > 1 делает распределение мягче.
    Normalize to 0..1 summing to 1; temperature > 1 makes the distribution softer.
    """
    if not values:
        return []
    top = max(values)
    exps = [math.exp((v - top) / temperature) for v in values]
    total = sum(exps)
    return [e / total for e in exps]


def rank(scored):
    """Отсортировать по баллу убыв., при равенстве — по имени (детерминизм).
    Sort by score desc, ties broken by name (determinism).
    """
    return sorted(scored, key=lambda h: (-h["raw"], h["disease"]))
