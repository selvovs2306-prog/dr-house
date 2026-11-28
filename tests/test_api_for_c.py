"""Тесты публичного API для роли C. / Tests of the public API for role C."""

import json

import pytest

import engine
from engine import (ValidationError, diagnose, known_codes, known_diseases, known_exposures,
                    prepare_case, public_case, reveal_hidden, unknown_codes, unknown_exposures)
from engine.loader import validate_case

MINIMAL = {"id": "llm_1", "symptom_onset": "2026-11-12", "findings": [
    {"id": "f1", "type": "symptom", "code": "tachycardia", "source": "patient",
     "reliability": 0.6}]}


# --- prepare_case / validation ---------------------------------------------

def test_prepare_case_fills_defaults_and_is_pure():
    case = prepare_case(MINIMAL)
    assert case["medications"] == [] and case["exposures"] == [] and case["treatments"] == []
    assert "medications" not in MINIMAL


def test_prepare_case_readable_error():
    bad = {"id": "x", "symptom_onset": "2026-11-12",
           "findings": [{"id": "f1", "type": "symptom", "source": "exam", "reliability": 0.9}]}
    with pytest.raises(ValidationError, match=r"findings\[0\]: missing 'code'"):
        prepare_case(bad)


@pytest.mark.parametrize("bad, fragment", [
    ("not a dict", "must be a JSON object"),
    ({"id": "x", "symptom_onset": "2026-11-12", "findings": "fever"}, "must be a list"),
    ({"id": "x", "symptom_onset": "2026-11-12", "findings": [
        {"id": "f1", "type": "vital", "code": "fever", "source": "exam", "reliability": 0.9}]},
     "type must be one of"),
    ({"id": "x", "symptom_onset": "2026-11-12", "findings": [
        {"id": "f1", "type": "symptom", "code": "fever", "source": "exam",
         "reliability": "high"}]}, "reliability must be a number"),
    ({"id": "x", "symptom_onset": "2026-11-12", "findings": [], "hidden_findings": [
        {"id": "m1", "type": "medication", "start": "2026-11-10"}]},
     "hidden_findings[0]: missing 'name'"),
])
def test_validate_case_catches_llm_mistakes(bad, fragment):
    assert any(fragment in e for e in validate_case(bad))


def test_diagnose_raises_validation_error_not_keyerror(kb):
    with pytest.raises(ValidationError):
        diagnose({"id": "x", "findings": []}, kb)


def test_diagnose_accepts_minimal_llm_case(kb):
    result = diagnose(MINIMAL, kb)
    assert result["case_id"] == "llm_1" and result["anchor"] is None
    json.dumps(result)  # сериализуется для FastAPI / serializable for FastAPI


# --- public_case -----------------------------------------------------------

def test_public_case_hides_answer_and_hidden_data(atropine_case):
    pub = public_case(atropine_case)
    assert "ground_truth" not in pub and "hidden_findings" not in pub
    assert pub["hidden_available"] == [{"id": "m1", "type": "medication", "source": "pharmacy"}]
    assert "ground_truth" in atropine_case  # вход не изменён / input untouched


def test_public_case_after_reveal(atropine_case):
    pub = public_case(reveal_hidden(atropine_case))
    assert pub["hidden_available"] == []
    assert [m["id"] for m in pub["medications"]] == ["m1"]


def test_reveal_hidden_with_empty_selection_reveals_nothing(atropine_case):
    assert reveal_hidden(atropine_case, set())["medications"] == []


# --- vocabulary ------------------------------------------------------------

def test_known_lists(kb):
    assert known_diseases(kb) == ["anticholinergic_toxicity", "arrhythmia", "viral_infection"]
    assert known_exposures(kb) == ["atropine_eye_drops"]
    codes = known_codes(kb)
    assert codes == sorted(codes)
    assert {"tachycardia", "mydriasis", "diaphoresis", "crp", "denies_new_medications"} <= set(codes)


def test_known_codes_strips_normal_prefix():
    kb = {"diseases": {"d": {"typical": [], "against": ["normal_hba1c"], "confirm": []}},
          "drugs": {}}
    assert "hba1c" in known_codes(kb) and "normal_hba1c" not in known_codes(kb)


def test_unknown_codes_and_exposures(atropine_case, kb, real_kb):
    assert unknown_codes(atropine_case, real_kb) == []
    assert unknown_exposures(atropine_case, real_kb) == []
    baseline = unknown_codes(atropine_case, kb)  # заглушка знает меньше кодов / stub knows fewer
    case = dict(atropine_case,
                findings=atropine_case["findings"] + [
                    {"id": "f9", "type": "symptom", "code": "dry_skin", "source": "patient",
                     "reliability": 0.5}],
                medications=[{"id": "m9", "name": "aspirin", "start": "2026-11-11"}])
    assert unknown_codes(case, kb) == baseline + ["dry_skin"]
    assert unknown_exposures(case, kb) == ["aspirin"]


def test_public_api_exports():
    for name in engine.__all__:
        assert hasattr(engine, name)
