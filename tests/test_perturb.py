"""Тесты испорченных копий. / Corrupted copy tests."""

import random

from engine.loader import reveal_hidden
from engine.temporal import in_window
from engine.findings import onset_date
from perturb import (add_finding, add_medication, decoy_medication, distractor_code,
                     drop_finding, generate_variants, scale_reliability)

GT = "anticholinergic_toxicity"


def test_drop_finding_is_pure(atropine_case):
    out = drop_finding(atropine_case, "f2")
    assert "f2" not in [f["id"] for f in out["findings"]]
    assert "f2" in [f["id"] for f in atropine_case["findings"]]


def test_add_finding_and_medication_are_pure(atropine_case):
    n_findings = len(atropine_case["findings"])
    out = add_finding(atropine_case, {"id": "n1", "type": "symptom", "code": "x",
                                      "source": "exam", "reliability": 1.0})
    out = add_medication(out, {"id": "d1", "name": "y", "start": "2026-01-01"})
    assert out["findings"][-1]["id"] == "n1" and out["medications"][-1]["id"] == "d1"
    assert len(atropine_case["findings"]) == n_findings and atropine_case["medications"] == []


def test_scale_reliability_is_deterministic_and_bounded(atropine_case):
    a = scale_reliability(atropine_case, random.Random("s"))
    b = scale_reliability(atropine_case, random.Random("s"))
    assert a == b
    for orig, new in zip(atropine_case["findings"], a["findings"]):
        assert 0.6 * orig["reliability"] - 1e-3 <= new["reliability"] <= orig["reliability"]


def test_distractor_points_to_anchor_not_truth(atropine_case, kb):
    code = distractor_code(atropine_case, kb["diseases"], GT)
    assert code in kb["diseases"]["viral_infection"]["typical"]
    assert code not in kb["diseases"][GT]["typical"]


def test_decoy_medication_is_outside_window(atropine_case, kb):
    med = decoy_medication(atropine_case, kb["drugs"])
    assert med["name"] in kb["drugs"]
    assert not in_window(med["start"], onset_date(atropine_case))
    assert decoy_medication(atropine_case, {}) is None


def test_generate_variants_kinds(atropine_case, kb):
    variants = generate_variants(reveal_hidden(atropine_case), kb, GT)
    kinds = [k for k, _, _ in variants]
    assert kinds.count("drop") == 5  # по одному на каждое отклонение / one per abnormality
    assert {"distractor", "noisy", "decoy"} <= set(kinds)
    assert variants == generate_variants(reveal_hidden(atropine_case), kb, GT)
