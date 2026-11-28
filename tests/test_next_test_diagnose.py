"""Тесты next_best_test и сборки ответа diagnose. / next_best_test and diagnose assembly tests."""

from engine.diagnose import anchor_verdict, candidate_diseases, diagnose
from engine.loader import reveal_hidden
from engine.next_test import distinguishing_test, next_best_test, records_request

TOX, VIRAL, ARR = "anticholinergic_toxicity", "viral_infection", "arrhythmia"


def _h(disease, gated=False, unexplained=(), contradicts=()):
    return {"disease": disease, "gated": gated, "unexplained": list(unexplained),
            "contradicts": list(contradicts), "evidence_chain": []}


# --- next_best_test ---------------------------------------------------------

def test_distinguishing_test_prefers_confirm_of_leader(kb):
    res = distinguishing_test([TOX, VIRAL], kb["diseases"], set())
    assert res["kind"] == "test" and res["code"] == "mydriasis"
    assert res["separates"] == [TOX, VIRAL]
    assert TOX in res["reason"]


def test_distinguishing_test_skips_observed(kb):
    assert distinguishing_test([TOX, VIRAL], kb["diseases"], {"mydriasis"})["code"] == \
        "urinary_retention"


def test_distinguishing_test_edge_cases(kb):
    assert distinguishing_test([], kb["diseases"], set()) is None
    assert distinguishing_test([VIRAL], kb["diseases"], set())["code"] == "crp"
    assert distinguishing_test([VIRAL], kb["diseases"], {"crp"}) is None


def test_records_request_when_cause_is_missing():
    ranked = [_h(VIRAL, unexplained=["f2", "f4"]), _h(TOX, gated=True)]
    res = records_request(ranked)
    assert res["kind"] == "records" and res["code"] == "medication_records"
    assert res["separates"] == [TOX, VIRAL]


def test_records_request_ignores_poorly_fitting_gated():
    ranked = [_h(VIRAL), _h(TOX, gated=True, unexplained=["f1"])]
    assert records_request(ranked) is None


def test_records_request_only_top3():
    ranked = [_h("a"), _h("b"), _h("c"), _h(TOX, gated=True)]
    assert records_request(ranked) is None
    assert records_request([]) is None


def test_next_best_test_falls_back_to_test(kb):
    res = next_best_test([_h(TOX), _h(VIRAL)], kb["diseases"], set())
    assert res["kind"] == "test" and res["code"] == "mydriasis"


# --- candidates and anchor --------------------------------------------------

def test_candidate_diseases_splits_unknown(kb):
    known, unknown = candidate_diseases(kb["diseases"], [TOX, "lyme_disease", TOX], VIRAL)
    assert known == [TOX, VIRAL]
    assert unknown == ["lyme_disease"]


def test_anchor_verdicts():
    case = {"treatments": [{"for": VIRAL, "name": "x", "outcome": "no_effect"}]}
    no_treat = {"treatments": []}
    assert anchor_verdict(VIRAL, [_h(TOX), _h(VIRAL)], case)["verdict"] == "rejected"
    assert anchor_verdict(VIRAL, [_h(VIRAL)], case)["verdict"] == "doubtful"
    assert anchor_verdict(VIRAL, [_h(VIRAL, unexplained=["f1"])], no_treat)["verdict"] == \
        "doubtful"
    assert anchor_verdict(VIRAL, [_h(VIRAL, contradicts=["f1"])], no_treat)["verdict"] == \
        "doubtful"
    block = anchor_verdict(VIRAL, [_h(VIRAL)], no_treat)
    assert block["verdict"] == "supported" and block["rank"] == 1
    assert anchor_verdict("ghost", [_h(VIRAL)], no_treat)["verdict"] == "unknown"
    assert anchor_verdict(None, [_h(VIRAL)], no_treat) is None


# --- diagnose assembly ------------------------------------------------------

def test_diagnose_output_contract(atropine_case, kb):
    result = diagnose(reveal_hidden(atropine_case), kb)
    assert set(result) == {"case_id", "anchor", "hypotheses", "unscored", "conflicts",
                           "next_best_test"}
    assert result["case_id"] == "atropine_01"
    assert set(result["anchor"]) == {"disease", "verdict", "rank", "unexplained",
                                     "contradicts", "treatment_failed"}
    keys = {"disease", "score", "explains", "contradicts", "unexplained", "exposures",
            "missing_exposure", "evidence_chain"}
    for h in result["hypotheses"]:
        assert set(h) == keys
        assert 0.0 <= h["score"] <= 1.0
    scores = [h["score"] for h in result["hypotheses"]]
    assert scores == sorted(scores, reverse=True)
    assert set(result["next_best_test"]) == {"kind", "code", "separates", "reason"}


def test_leader_chain_explains_anchor_rejection(atropine_case, kb):
    chain = diagnose(reveal_hidden(atropine_case), kb)["hypotheses"][0]["evidence_chain"]
    assert any(VIRAL in line and "rejected" in line for line in chain)
    assert any("atropine_eye_drops" in line and "2026-11-10" in line for line in chain)


def test_diagnose_with_explicit_hypotheses_still_scores_anchor(atropine_case, kb):
    result = diagnose(reveal_hidden(atropine_case), kb, hypotheses=[TOX, "lyme_disease"])
    assert [h["disease"] for h in result["hypotheses"]] == [TOX, VIRAL]
    assert [u["disease"] for u in result["unscored"]] == ["lyme_disease"]


def test_unknown_anchor_goes_to_unscored(atropine_case, kb):
    result = diagnose(dict(atropine_case, anchor_diagnosis="ghost"), kb)
    assert result["anchor"]["verdict"] == "unknown"
    assert [u["disease"] for u in result["unscored"]] == ["ghost"]


def test_anchor_doubtful_without_pharmacy(atropine_case, kb):
    result = diagnose(atropine_case, kb)  # без аптеки вирус лидирует / without pharmacy viral leads
    assert result["anchor"]["verdict"] == "doubtful"
    assert any("doubtful" in line for line in result["hypotheses"][0]["evidence_chain"])


def test_anchor_supported_when_it_explains_everything(kb):
    case = {"id": "ctrl", "anchor_diagnosis": ARR, "symptom_onset": "2026-11-12",
            "findings": [
                {"id": "f1", "type": "symptom", "code": "tachycardia", "source": "exam",
                 "reliability": 0.9},
                {"id": "f2", "type": "symptom", "code": "palpitations", "source": "patient",
                 "reliability": 0.9}],
            "medications": [], "treatments": []}
    result = diagnose(case, kb)
    assert result["hypotheses"][0]["disease"] == ARR
    assert result["anchor"]["verdict"] == "supported"
