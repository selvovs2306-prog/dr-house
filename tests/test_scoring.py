"""Тесты балла гипотез. / Hypothesis scoring tests."""

from datetime import date

import pytest

from engine.scoring import (Weights, apply_exposure_gate, days_text, failed_treatments,
                            match_findings, rank, score_hypothesis, softmax)

ONSET = date(2026, 11, 12)


def _f(fid, code, rel=1.0, source="exam", ftype="symptom", **extra):
    return {"id": fid, "type": ftype, "code": code, "source": source, "reliability": rel, **extra}


def _entry(typical=(), against=(), prior="rare", requires=False):
    return {"prior": prior, "requires_exposure": requires, "typical": list(typical),
            "against": list(against), "confirm": []}


def test_match_findings_splits_correctly():
    findings = [_f("a", "fever"), _f("b", "rash"), _f("c", "diaphoresis"),
                _f("d", "denies_new_medications", ftype="history")]
    ex, con, unex = match_findings(_entry(typical=["fever"], against=["diaphoresis"]), findings)
    assert [f["id"] for f in ex] == ["a"]
    assert [f["id"] for f in con] == ["c"]
    assert [f["id"] for f in unex] == ["b"]  # history не требует объяснения / not abnormal


def test_normal_lab_does_not_explain():
    findings = [_f("l1", "crp", ftype="lab", normal=True)]
    ex, _, unex = match_findings(_entry(typical=["crp"]), findings)
    assert ex == [] and unex == []


def _confirm_entry(confirm=(), against=()):
    entry = _entry(against=against)
    entry["confirm"] = list(confirm)
    return entry


def test_positive_confirm_test_is_explained():
    findings = [_f("l1", "hba1c", ftype="lab")]
    ex, con, unex = match_findings(_confirm_entry(confirm=["hba1c"]), findings)
    assert [f["id"] for f in ex] == ["l1"] and con == [] and unex == []


def test_normal_confirm_test_contradicts():
    findings = [_f("l1", "hba1c", ftype="lab", normal=True)]
    ex, con, unex = match_findings(_confirm_entry(confirm=["hba1c"]), findings)
    assert ex == [] and [f["id"] for f in con] == ["l1"] and unex == []


@pytest.mark.parametrize("finding", [
    _f("l1", "hba1c", ftype="lab", normal=True),   # флаг / flag
    _f("l1", "normal_hba1c", ftype="lab"),          # код с префиксом / prefixed code
])
def test_normal_result_matches_normal_prefix_in_against(finding):
    ex, con, unex = match_findings(_confirm_entry(against=["normal_hba1c"]), [finding])
    assert ex == [] and [f["id"] for f in con] == ["l1"] and unex == []


def test_score_formula_terms():
    w = Weights()
    case = {"findings": [_f("a", "fever", 0.8), _f("b", "rash", 0.6), _f("c", "sweat", 0.5)],
            "treatments": [{"for": "h", "name": "t", "outcome": "no_effect"}]}
    h = score_hypothesis("h", _entry(typical=["fever"], against=["sweat"], prior="common"),
                         case, [], ONSET, {}, w)
    expected = 0.8 - w.alpha * 0.6 - w.beta * 0.5 - w.delta + w.prior["common"]
    assert h["raw"] == pytest.approx(expected)
    assert not h["gated"]


def test_exposure_bonus_and_chain():
    exp = [{"id": "m1", "name": "drug", "start": "2026-11-10", "source": "pharmacy",
            "days_before": 2, "causes": ["h"]}]
    case = {"findings": [_f("a", "fever", 1.0)], "treatments": []}
    h = score_hypothesis("h", _entry(typical=["fever"], requires=True), case, exp, ONSET, {})
    assert h["raw"] == pytest.approx(1.0 + Weights().gamma)
    assert h["exposures"] == ["m1"] and not h["gated"]
    assert "2 days later" in h["evidence_chain"][0]
    assert "2026-11-10" in h["evidence_chain"][0]


def test_missing_required_exposure_is_penalized_and_gated():
    case = {"findings": [_f("a", "fever", 1.0)], "treatments": []}
    h = score_hypothesis("h", _entry(typical=["fever"], requires=True), case, [], ONSET, {})
    assert h["raw"] == pytest.approx(1.0 - Weights().epsilon)
    assert h["gated"]
    assert any("requires an exposure" in line and "2026-11-12" in line
               for line in h["evidence_chain"])


def test_exposure_gate_caps_below_best_regular():
    scored = [{"disease": "tox", "raw": 5.0, "gated": True, "evidence_chain": []},
              {"disease": "flu", "raw": 1.0, "gated": False, "evidence_chain": []}]
    out = apply_exposure_gate(scored, Weights(gate_margin=0.5))
    assert out[0]["raw"] == pytest.approx(0.5)
    assert "pharmacy" in out[0]["evidence_chain"][-1]
    assert scored[0]["raw"] == 5.0  # вход не изменён / input untouched


def test_exposure_gate_noop_when_all_gated():
    scored = [{"disease": "tox", "raw": 5.0, "gated": True, "evidence_chain": []}]
    assert apply_exposure_gate(scored) == scored


def test_failed_treatments():
    tr = [{"for": "h", "name": "a", "outcome": "no_effect"},
          {"for": "h", "name": "b", "outcome": "improved"},
          {"for": "g", "name": "c", "outcome": "no_effect"}]
    assert [t["name"] for t in failed_treatments("h", tr)] == ["a"]


def test_softmax_and_rank():
    probs = softmax([2.0, 1.0, 1.0])
    assert sum(probs) == pytest.approx(1.0) and probs[0] > probs[1] == probs[2]
    assert softmax([]) == []
    ranked = rank([{"disease": "b", "raw": 1.0}, {"disease": "a", "raw": 1.0},
                   {"disease": "c", "raw": 2.0}])
    assert [h["disease"] for h in ranked] == ["c", "a", "b"]


@pytest.mark.parametrize("n,text", [(0, "0 days"), (1, "1 day"), (2, "2 days"),
                                    (7, "7 days"), (90, "about 3 months"),
                                    (7300, "about 20 years")])
def test_days_text(n, text):
    assert days_text(n) == text


# --- отсутствующие признаки ("present": false) / absent signs -------------------

def test_absent_expected_sign_contradicts_weakly():
    entry = _entry(typical=["fever"])
    absent = _f("a", "fever", 1.0, present=False)
    ex, con, unex = match_findings(entry, [absent])
    assert ex == [] and [f["id"] for f in con] == ["a"] and unex == []
    h = score_hypothesis("h", entry, {"findings": [absent], "treatments": []}, [], ONSET, {})
    assert h["raw"] == pytest.approx(-Weights().zeta)
    assert any("no fever" in line for line in h["evidence_chain"])


def test_absent_confirm_sign_contradicts_strongly():
    entry = _confirm_entry(confirm=["mydriasis"])
    absent = _f("a", "mydriasis", 1.0, ftype="sign", present=False)
    h = score_hypothesis("h", entry, {"findings": [absent], "treatments": []}, [], ONSET, {})
    assert h["raw"] == pytest.approx(-Weights().beta)


def test_absent_against_sign_is_explained():
    entry = _entry(against=["diaphoresis"])
    absent = _f("a", "diaphoresis", 1.0, ftype="sign", present=False)
    ex, con, _ = match_findings(entry, [absent])
    assert [f["id"] for f in ex] == ["a"] and con == []
    h = score_hypothesis("h", entry, {"findings": [absent], "treatments": []}, [], ONSET, {})
    assert h["raw"] == pytest.approx(Weights().zeta)


def test_absent_normal_code_is_ignored():
    entry = _entry(against=["normal_egfr"])
    ex, con, unex = match_findings(entry, [_f("a", "normal_egfr", ftype="sign", present=False)])
    assert ex == con == unex == []


def test_normal_rule_out_result_is_strong():
    entry = _entry(against=["normal_bp_repeated"])
    normal = _f("a", "normal_bp_repeated", 1.0, ftype="sign")
    h = score_hypothesis("h", entry, {"findings": [normal], "treatments": []}, [], ONSET, {})
    assert h["raw"] == pytest.approx(-Weights().rule_out)


def test_exposure_gate_keeps_order_between_gated():
    scored = [{"disease": "a", "raw": 5.0, "gated": True, "evidence_chain": []},
              {"disease": "b", "raw": 3.0, "gated": True, "evidence_chain": []},
              {"disease": "c", "raw": 1.0, "gated": False, "evidence_chain": []}]
    out = {h["disease"]: h["raw"] for h in apply_exposure_gate(scored, Weights(gate_margin=0.5))}
    assert out["a"] == pytest.approx(0.5) and out["b"] == pytest.approx(-1.5)
    assert out["c"] == 1.0


def test_softmax_temperature_softens_but_keeps_order():
    hard = softmax([3.0, 1.0, 0.0], 1.0)
    soft = softmax([3.0, 1.0, 0.0], 2.0)
    assert soft[0] < hard[0] and soft[2] > hard[2]
    assert soft == sorted(soft, reverse=True) and sum(soft) == pytest.approx(1.0)
