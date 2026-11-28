"""«Испорченные» копии кейсов для проверки устойчивости движка.
Corrupted case copies to test engine robustness.

Используется только evaluate.py, не движком. Все функции чистые: вход не меняется.
Used only by evaluate.py, never by the engine. All functions are pure: input is not mutated.
Случайность — только через переданный rng с фиксированным seed (детерминизм).
Randomness only via a passed-in rng with a fixed seed (determinism).
"""

import copy
import random
from datetime import timedelta

from engine.findings import abnormal_findings, observed_codes, onset_date

NOISE_RELIABILITY = 0.6
RELIABILITY_RANGE = (0.6, 1.0)
DECOY_DAYS_BEFORE = 30  # заведомо вне окна [−7; −1] / clearly outside the [−7; −1] window


def drop_finding(case, finding_id):
    """Неполные данные: убрать одну находку. / Incomplete data: remove one finding."""
    out = copy.deepcopy(case)
    out["findings"] = [f for f in out["findings"] if f["id"] != finding_id]
    return out


def add_finding(case, finding):
    """Шум: добавить находку. / Noise: add a finding."""
    out = copy.deepcopy(case)
    out["findings"].append(dict(finding))
    return out


def add_medication(case, medication):
    """Ложный след: добавить лекарство. / False lead: add a medication."""
    out = copy.deepcopy(case)
    out.setdefault("medications", []).append(dict(medication))
    return out


def scale_reliability(case, rng, low=RELIABILITY_RANGE[0], high=RELIABILITY_RANGE[1]):
    """Ненадёжные источники: умножить каждую reliability на случайное число из [low; high].
    Unreliable sources: multiply each reliability by a random factor in [low; high].
    """
    out = copy.deepcopy(case)
    for f in out["findings"]:
        f["reliability"] = round(f["reliability"] * rng.uniform(low, high), 3)
    return out


def distractor_code(case, kb_diseases, ground_truth):
    """Код, который тянет к якорю (или другой болезни), но не к правильному ответу.
    A code that points to the anchor (or another disease) but not to the true answer.

    None, если такого кода нет. / None if no such code exists.
    """
    gt = kb_diseases.get(ground_truth, {})
    excluded = set(gt.get("typical", [])) | set(gt.get("confirm", [])) | observed_codes(
        case["findings"])
    anchor = case.get("anchor_diagnosis")
    order = [anchor] if anchor in kb_diseases else []
    order += sorted(d for d in kb_diseases if d not in (anchor, ground_truth))
    for disease in order:
        for code in kb_diseases[disease]["typical"]:
            if code not in excluded:
                return code
    return None


def decoy_medication(case, kb_drugs):
    """Лекарство из справочника, начатое далеко до окна (не должно считаться экспозицией).
    A KB medication started far before the window (must not count as exposure).
    """
    if not kb_drugs:
        return None
    start = onset_date(case) - timedelta(days=DECOY_DAYS_BEFORE)
    return {"id": "decoy1", "type": "medication", "name": sorted(kb_drugs)[0],
            "start": start.isoformat(), "source": "pharmacy", "reliability": 0.95}


def generate_variants(case, kb, ground_truth):
    """Все испорченные варианты одного (уже раскрытого) кейса.
    All corrupted variants of one (already revealed) case.

    Возвращает список (kind, name, case). / Returns a list of (kind, name, case).
    kind: drop | distractor | noisy | decoy.
    """
    variants = []
    for f in abnormal_findings(case["findings"]):
        variants.append(("drop", f"drop_{f['id']}", drop_finding(case, f["id"])))

    code = distractor_code(case, kb["diseases"], ground_truth)
    if code:
        noise = {"id": "noise1", "type": "symptom", "code": code, "source": "patient",
                 "reliability": NOISE_RELIABILITY}
        variants.append(("distractor", f"add_{code}", add_finding(case, noise)))

    rng = random.Random(f"{case['id']}:noisy")
    variants.append(("noisy", "noisy_reliability", scale_reliability(case, rng)))

    med = decoy_medication(case, kb["drugs"])
    if med:
        variants.append(("decoy", f"decoy_{med['name']}", add_medication(case, med)))
    return variants
