"""Тесты связи «болезнь → болезнь» (первопричина). / Disease → disease (root cause) tests."""

import pytest

from engine.causal import consequences_of, direct_support, inherited_findings
from engine.diagnose import diagnose
from engine.loader import validate_kb
from engine.scoring import match_findings

KB = {
    "diseases": {
        "diabetes": {"prior": "common", "requires_exposure": False, "typical": ["polyuria"],
                     "against": [], "confirm": ["hba1c"]},
        "kidney": {"prior": "common", "requires_exposure": False,
                   "typical": ["polyuria", "edema", "egfr_low"], "against": [], "confirm": [],
                   "can_be_caused_by": ["diabetes"]},
    },
    "drugs": {},
}


def _f(fid, code, ftype="symptom", **extra):
    return {"id": fid, "type": ftype, "code": code, "source": "exam", "reliability": 0.9, **extra}


FINDINGS = [_f("f1", "polyuria"), _f("f2", "edema"), _f("f3", "egfr_low", "lab")]


def test_consequences_and_support():
    assert consequences_of("diabetes", KB["diseases"]) == ["kidney"]
    assert consequences_of("kidney", KB["diseases"]) == []
    assert direct_support(KB["diseases"]["diabetes"], FINDINGS) == []
    hba1c = _f("h1", "hba1c", "lab")
    assert direct_support(KB["diseases"]["diabetes"], FINDINGS + [hba1c]) == [hba1c]
    normal = _f("h1", "hba1c", "lab", normal=True)
    assert direct_support(KB["diseases"]["diabetes"], [normal]) == []


def test_no_inheritance_without_direct_support():
    inherited, used, support = inherited_findings("diabetes", KB["diseases"], FINDINGS,
                                                  {"f1"}, match_findings)
    assert inherited == used == support == []


def test_inheritance_with_positive_confirm_test():
    findings = FINDINGS + [_f("h1", "hba1c", "lab")]
    inherited, used, support = inherited_findings("diabetes", KB["diseases"], findings,
                                                  {"f1", "h1"}, match_findings)
    assert [f["id"] for f in inherited] == ["f2", "f3"] and used == ["kidney"]
    assert [f["id"] for f in support] == ["h1"]


def _case(extra=()):
    return {"id": "c", "anchor_diagnosis": "kidney", "symptom_onset": "2026-01-10",
            "findings": FINDINGS + list(extra)}


def test_root_cause_outranks_its_consequence():
    before = diagnose(_case(), KB)
    assert before["hypotheses"][0]["disease"] == "kidney"
    after = diagnose(_case([_f("h1", "hba1c", "lab")]), KB)
    top = after["hypotheses"][0]
    assert top["disease"] == "diabetes"
    assert set(top["explains"]) == {"f1", "f2", "f3", "h1"} and top["unexplained"] == []
    assert any("can cause kidney" in line for line in top["evidence_chain"])
    assert any("consequence, not the root cause" in line for line in top["evidence_chain"])
    assert after["anchor"]["verdict"] == "rejected"


def test_validate_kb_can_be_caused_by():
    bad = {"diseases": {"a": {"prior": "rare", "requires_exposure": False, "typical": [],
                              "against": [], "confirm": [], "can_be_caused_by": ["ghost", "a"]}},
           "drugs": {}}
    errors = validate_kb(bad)
    assert any("unknown disease 'ghost'" in e for e in errors)
    assert any("itself" in e for e in errors)
