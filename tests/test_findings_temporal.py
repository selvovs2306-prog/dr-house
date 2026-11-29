"""Тесты находок и временного окна. / Findings and time-window tests."""

from datetime import date

from engine.findings import (abnormal_findings, base_code, describe, effective_reliability,
                             is_abnormal, is_normal, observed_codes)
from engine.temporal import (case_exposures, cause_windows, days_before, exposures_for,
                             find_exposures, in_window)

ONSET = date(2026, 11, 12)
DRUGS = {"atropine_eye_drops": {"causes": ["anticholinergic_toxicity"]}}


def test_is_abnormal_by_type_and_normal_flag():
    assert is_abnormal({"type": "symptom"})
    assert is_abnormal({"type": "lab"})
    assert not is_abnormal({"type": "lab", "normal": True})
    assert not is_abnormal({"type": "history"})


def test_abnormal_findings_keeps_order(atropine_case):
    assert [f["id"] for f in abnormal_findings(atropine_case["findings"])] == [
        "f1", "f2", "f3", "f4", "f5"]


def test_effective_reliability_applies_source_multiplier():
    f = {"source": "patient", "reliability": 0.8}
    assert effective_reliability(f, {}) == 0.8
    assert effective_reliability(f, {"patient": 0.5}) == 0.4
    assert effective_reliability({"source": "exam", "reliability": 0.9}, {"patient": 0.5}) == 0.9


def test_describe_includes_value():
    assert describe({"code": "fever", "value": 37.9, "unit": "C"}) == "fever 37.9C"
    assert describe({"code": "confusion"}) == "confusion"


def test_window_boundaries():
    assert days_before("2026-11-10", ONSET) == 2
    assert in_window("2026-11-05", ONSET)       # −7 дней / −7 days
    assert in_window("2026-11-11", ONSET)       # −1 день / −1 day
    assert not in_window("2026-11-04", ONSET)   # −8 дней / −8 days
    assert not in_window("2026-11-12", ONSET)   # в день онсета / on onset day


def test_find_exposures_filters_window_and_kb():
    meds = [
        {"id": "m1", "name": "atropine_eye_drops", "start": "2026-11-10", "source": "pharmacy"},
        {"id": "m2", "name": "atropine_eye_drops", "start": "2026-10-01", "source": "pharmacy"},
        {"id": "m3", "name": "unknown_drug", "start": "2026-11-10", "source": "pharmacy"},
    ]
    found = find_exposures(meds, ONSET, DRUGS)
    assert [e["id"] for e in found] == ["m1"]
    assert found[0]["days_before"] == 2
    assert exposures_for("anticholinergic_toxicity", found) == found
    assert exposures_for("viral_infection", found) == []


def test_normal_helpers():
    assert is_normal({"code": "hba1c", "normal": True})
    assert is_normal({"code": "normal_hba1c"})
    assert not is_normal({"code": "hba1c"})
    assert base_code({"code": "normal_hba1c"}) == "hba1c"
    assert not is_abnormal({"type": "lab", "code": "normal_hba1c"})
    assert observed_codes([{"code": "normal_hba1c"}]) == {"normal_hba1c", "hba1c"}
    assert describe({"code": "hba1c", "normal": True}) == "hba1c (normal)"


def test_in_window_open_upper_bound():
    assert in_window("2000-01-01", ONSET, 365, None)
    assert not in_window("2026-11-01", ONSET, 365, None)


def test_cause_windows_string_and_object():
    drug = {"causes": ["a", {"disease": "b", "min_days": 0, "max_days": 180},
                       {"disease": "c", "min_days": 3650, "max_days": None}, {"disease": "d"}]}
    assert cause_windows(drug) == [("a", 1, 7), ("b", 0, 180), ("c", 3650, None), ("d", 1, 7)]


def test_find_exposures_per_cause_window():
    drugs = {"ibuprofen": {"causes": [{"disease": "ckd", "min_days": 90, "max_days": None},
                                      "gastritis"]}}
    old = [{"id": "m1", "name": "ibuprofen", "start": "2025-01-01", "source": "ehr"}]
    new = [{"id": "m1", "name": "ibuprofen", "start": "2026-11-10", "source": "ehr"}]
    assert find_exposures(old, ONSET, drugs)[0]["causes"] == ["ckd"]
    assert find_exposures(new, ONSET, drugs)[0]["causes"] == ["gastritis"]


def test_case_exposures_merges_medications_and_exposures():
    case = {"medications": [{"name": "a"}], "exposures": [{"name": "cigarette_smoking"}]}
    assert [r["name"] for r in case_exposures(case)] == ["a", "cigarette_smoking"]
    assert case_exposures({}) == []


def test_drug_level_window_and_priority():
    drug = {"causes": ["ckd", {"disease": "htn", "max_days": 10}], "window": {"min_days": 14, "max_days": 60}}
    assert cause_windows(drug) == [("ckd", 14, 60), ("htn", 14, 10)]
    open_drug = {"causes": ["copd"], "window": {"min_days": 0, "max_days": None}}
    assert cause_windows(open_drug) == [("copd", 0, None)]


def test_find_exposures_dedupes_same_record():
    rec = {"id": "m1", "name": "atropine_eye_drops", "start": "2026-11-10", "source": "pharmacy"}
    dup = dict(rec, id="e1")
    assert [e["id"] for e in find_exposures([rec, dup], ONSET, DRUGS)] == ["m1"]


def test_absent_finding_helpers():
    from engine.findings import is_absent
    f = {"type": "sign", "code": "diaphoresis", "present": False}
    assert is_absent(f) and not is_abnormal(f)
    assert describe(f) == "no diaphoresis"


def test_cause_windows_dict_format():
    drug = {"causes": {"ckd": {"min_days": 365, "max_days": None},
                       "htn": {"min_days": 0, "max_days": 60}, "x": {}}}
    assert cause_windows(drug) == [("ckd", 365, None), ("htn", 0, 60), ("x", 1, 7)]
