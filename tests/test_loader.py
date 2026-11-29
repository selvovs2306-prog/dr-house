"""Тесты загрузки и валидации. / Loader and validation tests."""

import json

import pytest

from engine.loader import ValidationError, load_case, reveal_hidden, validate_case, validate_kb


def test_load_case_fills_defaults(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"id": "x", "symptom_onset": "2026-01-01", "findings": []}))
    case = load_case(path)
    assert case["medications"] == [] and case["treatments"] == [] and case["hidden_findings"] == []


def test_validate_case_reports_missing_fields():
    errors = validate_case({"id": "x", "findings": [{"id": "f1"}]})
    assert any("symptom_onset" in e for e in errors)
    assert any("findings[0]: missing 'code'" in e for e in errors)


def test_validate_case_rejects_bad_date_and_reliability():
    case = {"id": "x", "symptom_onset": "12.11.2026", "findings": [
        {"id": "f1", "type": "symptom", "code": "fever", "source": "exam", "reliability": 1.5}]}
    errors = validate_case(case)
    assert any("ISO" in e for e in errors)
    assert any("0..1" in e for e in errors)


def test_validate_case_detects_duplicate_ids():
    f = {"id": "f1", "type": "symptom", "code": "fever", "source": "exam", "reliability": 0.9}
    assert any("duplicate" in e for e in validate_case(
        {"id": "x", "symptom_onset": "2026-01-01", "findings": [f, dict(f)]}))


def test_load_case_raises_on_invalid(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"id": "x"}))
    with pytest.raises(ValidationError):
        load_case(path)


def test_kb_strips_meta_keys(kb):
    assert "_note" not in kb["diseases"] and "_note" not in kb["drugs"]


def test_validate_kb_catches_unknown_cause():
    kb = {"diseases": {}, "drugs": {"x": {"causes": ["ghost"]}}}
    assert any("unknown disease 'ghost'" in e for e in validate_kb(kb))


def test_reveal_hidden_moves_medication_and_keeps_input(atropine_case):
    revealed = reveal_hidden(atropine_case)
    assert [m["id"] for m in revealed["medications"]] == ["m1"]
    assert revealed["hidden_findings"] == []
    assert atropine_case["medications"] == []  # вход не изменён / input untouched


def test_reveal_hidden_by_id_and_non_medication():
    case = {"id": "x", "symptom_onset": "2026-01-01", "findings": [], "hidden_findings": [
        {"id": "h1", "type": "symptom", "code": "mydriasis", "source": "exam", "reliability": 0.9},
        {"id": "h2", "type": "medication", "name": "d", "start": "2025-12-30"}]}
    revealed = reveal_hidden(case, finding_ids={"h1"})
    assert [f["id"] for f in revealed["findings"]] == ["h1"]
    assert [h["id"] for h in revealed["hidden_findings"]] == ["h2"]


def test_validate_kb_cause_objects():
    diseases = {"copd": {"prior": "common", "requires_exposure": True, "typical": [],
                         "against": [], "confirm": []}}
    ok = {"diseases": diseases, "drugs": {"smoking": {"causes": [
        {"disease": "copd", "min_days": 3650, "max_days": None}]}}}
    assert validate_kb(ok) == []
    bad = {"diseases": diseases, "drugs": {
        "x": {"causes": [{"disease": "copd", "min_days": 10, "max_days": 5}]},
        "y": {"causes": [{"min_days": 1}]},
        "z": {"causes": [{"disease": "copd", "min_days": "1"}]}}}
    errors = validate_kb(bad)
    assert any("min_days > max_days" in e for e in errors)
    assert any("drugs.y" in e for e in errors)
    assert any("drugs.z" in e and "integers" in e for e in errors)


def test_reveal_hidden_exposure_goes_to_exposures():
    case = {"id": "x", "symptom_onset": "2026-01-01", "findings": [], "hidden_findings": [
        {"id": "e1", "type": "exposure", "name": "cigarette_smoking", "start": "2000-01-01"}]}
    revealed = reveal_hidden(case)
    assert [e["id"] for e in revealed["exposures"]] == ["e1"]
    assert revealed["medications"] == [] and revealed["findings"] == []


def test_load_kb_merges_exposures_file(tmp_path):
    import json as _json
    disease = {"prior": "common", "requires_exposure": True, "typical": [], "against": [], "confirm": []}
    (tmp_path / "diseases.json").write_text(_json.dumps({"copd": disease}))
    (tmp_path / "drugs.json").write_text(_json.dumps({"x": {"causes": ["copd"], "window": {"min_days": 1, "max_days": 2}}}))
    (tmp_path / "exposures.json").write_text(_json.dumps({"smoking": {"causes": ["copd"], "window": {"min_days": 0, "max_days": None}}}))
    from engine.loader import load_kb as _load_kb
    assert sorted(_load_kb(tmp_path)["drugs"]) == ["smoking", "x"]
    (tmp_path / "exposures.json").write_text(_json.dumps({"x": {"causes": ["copd"]}}))
    with pytest.raises(ValidationError, match="both drugs.json and exposures.json"):
        _load_kb(tmp_path)


def test_validate_kb_window_errors():
    disease = {"prior": "common", "requires_exposure": False, "typical": [], "against": [], "confirm": []}
    kb = {"diseases": {"d": disease}, "drugs": {"x": {"causes": ["d"], "window": {"min_days": 5, "max_days": 1}},
                                                  "y": {"causes": ["d"], "window": "7"}}}
    errors = validate_kb(kb)
    assert any("drugs.x" in e and "min_days > max_days" in e for e in errors)
    assert any("drugs.y" in e for e in errors)


def test_validate_case_present_must_be_bool():
    case = {"id": "x", "symptom_onset": "2026-01-01", "findings": [
        {"id": "f1", "type": "sign", "code": "miosis", "source": "exam", "reliability": 0.9, "present": "no"}]}
    assert any("present must be true or false" in e for e in validate_case(case))


def test_validate_kb_dict_causes():
    disease = {"prior": "common", "requires_exposure": False, "typical": [], "against": [], "confirm": []}
    ok = {"diseases": {"d": disease}, "drugs": {"x": {"causes": {"d": {"min_days": 0, "max_days": 60}}}}}
    assert validate_kb(ok) == []
    bad = {"diseases": {"d": disease}, "drugs": {
        "x": {"causes": {"ghost": {"min_days": 0, "max_days": 1}}},
        "y": {"causes": {"d": {"min_days": 9, "max_days": 1}}},
        "z": {"causes": {"d": 5}}}}
    errors = validate_kb(bad)
    assert any("unknown disease 'ghost'" in e for e in errors)
    assert any("drugs.y" in e for e in errors) and any("drugs.z" in e for e in errors)
