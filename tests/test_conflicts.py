"""Тесты противоречий источников. / Source conflict tests."""

from engine.conflicts import detect_conflicts
from engine.loader import reveal_hidden


def test_no_conflict_without_medications(atropine_case):
    conflicts, mult = detect_conflicts(atropine_case)
    assert conflicts == [] and mult == {}


def test_denial_vs_pharmacy_is_conflict(atropine_case):
    conflicts, mult = detect_conflicts(reveal_hidden(atropine_case))
    assert [c["between"] for c in conflicts] == [["f6", "m1"]]
    assert "atropine_eye_drops" in conflicts[0]["note"]
    assert "2026-11-10" in conflicts[0]["note"]
    assert mult == {"patient": 0.5}


def test_patient_reported_medication_is_not_conflict():
    case = {"findings": [{"id": "f6", "code": "denies_new_medications", "source": "patient"}],
            "medications": [{"id": "m1", "name": "x", "start": "2026-01-01", "source": "patient"}]}
    assert detect_conflicts(case) == ([], {})


def test_non_drug_exposure_is_not_medication_conflict():
    case = {"findings": [{"id": "f6", "code": "denies_new_medications", "source": "patient"}],
            "medications": [],
            "exposures": [{"id": "e1", "name": "cigarette_smoking", "start": "2000-01-01",
                           "source": "ehr"}]}
    assert detect_conflicts(case) == ([], {})
