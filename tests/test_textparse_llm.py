"""Тесты разбора текста врача: ключевые слова и LLM (без сети, ответ LLM подменяется).
Doctor's note parsing tests: keywords and the LLM (no network, LLM reply is faked).
"""

import io
import json

import pytest

from api import llm, store, textparse
from api.labels import all_labels
from engine import known_codes, known_diseases, load_kb
from tests.conftest import ROOT

KB = load_kb(ROOT / "kb")
CODES, LABELS = known_codes(KB), all_labels("en")
TESTS = {c for d in KB["diseases"].values() for c in d["confirm"]}


def _parse(text):
    return textparse.parse_note(text, CODES, LABELS, TESTS)


def _codes(parsed):
    return {(f["code"], "absent" if f.get("present") is False else
             "normal" if f.get("normal") else "present") for f in parsed["findings"]}


# --- уровень 2: ключевые слова / level 2: keywords ------------------------------

def test_keywords_labels_synonyms_and_values():
    r = _parse("68-year-old woman. Racing heart, palpitations, dry mouth, mild fever 37.9, "
               "dry flushed skin, confusion.")
    assert r["patient"] == {"age": 68, "sex": "F"}
    assert {("tachycardia", "present"), ("palpitations", "present"), ("dry_mouth", "present"),
            ("fever", "present"), ("dry_flushed_skin", "present"),
            ("confusion", "present")} <= _codes(r)
    fever = next(f for f in r["findings"] if f["code"] == "fever")
    assert fever["value"] == 37.9 and fever["unit"] == "C"
    assert r["unknown"] == []


def test_keywords_negation_before_and_after():
    r = _parse("No sweating. Afebrile patient without thirst. Мокроты нет.")
    assert ("diaphoresis", "absent") in _codes(r)
    assert ("polydipsia", "absent") in _codes(r)
    assert ("sputum_production", "absent") in _codes(r)


def test_keywords_denial_normal_tests_and_bp():
    r = _parse("Denies taking new medications. Normal ECG. BP elevated 152/94. Normal blood pressure.")
    codes = _codes(r)
    assert ("denies_new_medications", "present") in codes
    assert ("ecg", "normal") in codes and ("elevated_bp", "present") in codes
    assert ("bp_measurement", "normal") in codes
    denial = next(f for f in r["findings"] if f["code"] == "denies_new_medications")
    assert denial["type"] == "history"


def test_keywords_russian_and_unknown():
    r = _parse("Мужчина 59 лет, сухой кашель, температуры нет, сломал руку")
    assert r["patient"] == {"age": 59, "sex": "M"}
    assert {("dry_cough", "present"), ("fever", "absent")} <= _codes(r)
    assert r["unknown"] == ["сломал руку"]


def test_keywords_first_mention_wins_and_only_kb_codes():
    r = _parse("fever, no fever, broken leg")
    assert [(f["code"], f.get("present", True)) for f in r["findings"]] == [("fever", True)]
    assert all(f["code"] in CODES for f in r["findings"])


def test_lexicon_is_built_from_kb():
    lexicon = textparse.build_lexicon(["dry_cough"], {"dry_cough": "Dry cough"})
    assert lexicon["dry cough"] == "dry_cough"
    assert all(code == "dry_cough" for code in lexicon.values())


# --- уровень 1: LLM (подменённый ответ) / level 1: LLM (faked reply) -------------

@pytest.fixture
def llm_on(monkeypatch):
    monkeypatch.setenv("DR_HOUSE_LLM_IN_TESTS", "1")
    monkeypatch.setenv("DR_HOUSE_LLM_DISABLED", "0")
    monkeypatch.setenv("DR_HOUSE_LLM_BASE_URL", "http://llm.test/v1")
    monkeypatch.setenv("DR_HOUSE_LLM_MODEL", "test-model")
    monkeypatch.setenv("DR_HOUSE_LLM_API_KEY", "test-key")


def _fake_reply(content, seen=None):
    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def opener(req, timeout):
        if seen is not None:
            seen.append(req)
        body = {"choices": [{"message": {"content": content}}]}
        return Resp(json.dumps(body).encode("utf-8"))
    return opener


def test_llm_disabled_under_pytest_by_default(monkeypatch):
    monkeypatch.delenv("DR_HOUSE_LLM_IN_TESTS", raising=False)
    assert llm.is_enabled() is False
    with pytest.raises(llm.LLMError):
        llm.chat([{"role": "user", "content": "hi"}])


def test_llm_chat_request_and_reply(llm_on):
    seen = []
    assert llm.chat([{"role": "user", "content": "hi"}], opener=_fake_reply("ok", seen)) == "ok"
    req = seen[0]
    assert req.full_url == "http://llm.test/v1/chat/completions"
    assert req.headers["Authorization"] == "Bearer test-key"
    assert json.loads(req.data)["model"] == "test-model"


def test_extract_json_handles_wrapping():
    assert llm.extract_json('<think>x</think> Sure: ```json\n{"a": {"b": 1}}\n```') == {"a": {"b": 1}}
    with pytest.raises(llm.LLMError):
        llm.extract_json("no json here")


def test_llm_parse_validates_codes(llm_on, monkeypatch):
    reply = json.dumps({
        "patient": {"age": 68, "sex": "F"},
        "findings": [
            {"code": "tachycardia", "type": "symptom", "present": True, "source": "exam"},
            {"code": "diaphoresis", "type": "sign", "present": False, "source": "exam"},
            {"code": "ecg", "type": "lab", "present": True, "normal": True, "source": "lab"},
            {"code": "made_up_code", "type": "symptom", "evidence": "purple toes"},
        ],
        "unknown": ["broke her arm"],
        "suggested_diseases": ["anticholinergic_toxicity", "lyme_disease"],
    })
    monkeypatch.setattr(llm, "chat", lambda messages, **kw: reply)
    r = llm.llm_parse_note("note", CODES, LABELS, known_diseases(KB))
    assert _codes(r) == {("tachycardia", "present"), ("diaphoresis", "absent"), ("ecg", "normal")}
    assert "purple toes" in r["unknown"] and "broke her arm" in r["unknown"]
    assert r["patient"] == {"age": 68, "sex": "F"}
    assert r["suggested_diseases"] == ["anticholinergic_toxicity"]


def test_store_parse_text_falls_back_to_keywords(llm_on, monkeypatch):
    def broken(*args, **kwargs):
        raise llm.LLMError("LLM unreachable: timeout")
    monkeypatch.setattr(llm, "chat", broken)
    r = store.parse_text("Racing heart and no sweating")
    assert r["parser"] == "keywords" and "timeout" in r["preview_note"]
    assert {("tachycardia", "present"), ("diaphoresis", "absent")} <= _codes(r)


def test_store_parse_text_uses_llm_when_available(llm_on, monkeypatch):
    reply = json.dumps({"findings": [{"code": "fever", "present": True}], "unknown": []})
    monkeypatch.setattr(llm, "chat", lambda messages, **kw: reply)
    r = store.parse_text("feverish")
    assert r["parser"] == "llm" and _codes(r) == {("fever", "present")}


def test_store_explain_text_llm_cache_and_fallback(llm_on, monkeypatch):
    result = store.board("atropine_01")["result"]
    calls = []

    def fake_chat(messages, **kw):
        calls.append(1)
        return "Viral infection leads, but pharmacy records are needed."
    monkeypatch.setattr(llm, "chat", fake_chat)
    store._EXPLAIN_CACHE.clear()
    assert store.explain_text(result).startswith("Viral infection leads")
    store.explain_text(result)
    assert len(calls) == 1  # кэш / cached

    def broken(*args, **kwargs):
        raise llm.LLMError("down")
    monkeypatch.setattr(llm, "chat", broken)
    store._EXPLAIN_CACHE.clear()
    assert store.explain_text(result) == store.explain(result)  # шаблон / template


def test_leader_first_check():
    assert llm.leader_first("Viral infection leads, anticholinergic toxicity is capped.",
                            ["Viral infection", "Anticholinergic toxicity"])
    assert not llm.leader_first("Anticholinergic toxicity leads over viral infection.",
                                ["Viral infection", "Anticholinergic toxicity"])
    assert not llm.leader_first("Nothing relevant.", ["Viral infection"])


def test_llm_explain_rejects_wrong_ranking(llm_on, monkeypatch):
    result = store.board("atropine_01")["result"]  # лидер — вирус / the leader is viral
    monkeypatch.setattr(llm, "chat", lambda m, **kw: "Anticholinergic toxicity leads clearly.")
    with pytest.raises(llm.LLMError, match="contradicts the engine ranking"):
        llm.llm_explain(result, LABELS)
    store._EXPLAIN_CACHE.clear()
    assert store.explain_text(result) == store.explain(result)


def test_keywords_english_negations():
    r = _parse("She doesn't sweat at all. Her heart is pounding.")
    assert ("diaphoresis", "absent") in _codes(r) and ("palpitations", "present") in _codes(r)


# --- гипотезы вне справочника от LLM / out-of-KB hypotheses from the LLM -----------

def test_to_code():
    assert llm.to_code("Lyme disease") == "lyme_disease"
    assert llm.to_code("  Serotonin-syndrome! ") == "serotonin_syndrome"


def test_llm_suggest_drops_kb_and_invalid(llm_on, monkeypatch):
    reply = json.dumps({"diseases": [
        {"name": "Anticholinergic toxicity", "why": "already in KB"},
        {"name": "Serotonin syndrome", "why": "fever and confusion"},
        {"name": "Serotonin syndrome", "why": "duplicate"},
        {"name": "x", "why": "too short"},
        {"name": "Thyroid storm", "why": "tachycardia and fever"},
        {"name": "Sepsis", "why": "fever"},
        {"name": "Heat stroke", "why": "over the limit"},
    ]})
    seen = {}

    def fake_chat(messages, **kw):
        seen.update(kw)
        return reply
    monkeypatch.setattr(llm, "chat", fake_chat)
    kb_labels = {"anticholinergic_toxicity": "Anticholinergic toxicity"}
    out = llm.llm_suggest_diseases("- fever", kb_labels)
    assert [s["disease"] for s in out] == ["serotonin_syndrome", "thyroid_storm", "sepsis"]
    assert out[0]["label"] == "Serotonin syndrome" and seen["json_mode"] is True


def test_board_adds_llm_suggestions_to_unscored(llm_on, monkeypatch):
    monkeypatch.setattr(llm, "llm_suggest_diseases",
                        lambda text, kb_labels, limit=3: [
                            {"disease": "serotonin_syndrome", "label": "Serotonin syndrome",
                             "why": "fever and confusion"}])
    monkeypatch.setattr(llm, "llm_explain", lambda result, labels: "Viral infection leads.")
    store._SUGGEST_CACHE.clear()
    data = store.board("atropine_01")
    extra = [u for u in data["result"]["unscored"] if u.get("source") == "llm"]
    assert extra[0]["disease"] == "serotonin_syndrome" and "not scored" in extra[0]["reason"]
    # Баллы движка не зависят от LLM. / Engine scores do not depend on the LLM.
    ranked = [h["disease"] for h in data["result"]["hypotheses"]]
    assert "serotonin_syndrome" not in ranked


def test_board_without_llm_has_no_suggestions():
    data = store.board("atropine_01")
    assert all(u.get("source") != "llm" for u in data["result"]["unscored"])


def test_env_aliases(monkeypatch):
    for key in ("DR_HOUSE_LLM_API_KEY", "DR_HOUSE_LLM_BASE_URL", "DR_HOUSE_LLM_MODEL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("PERUN_BASE_URL", "http://perun.test/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "k")
    s = llm.settings()
    assert s["base_url"] == "http://perun.test/v1" and s["model"] == "gpt-oss-120b"
    assert llm._env("DR_HOUSE_LLM_API_KEY") == "k"


def test_http_diagnose_accepts_whole_case():
    testclient = pytest.importorskip("fastapi.testclient")
    from api.main import app
    client = testclient.TestClient(app)
    case = {"id": "t", "symptom_onset": "2026-11-12", "findings": [
        {"id": "f1", "type": "symptom", "code": "fever", "source": "exam", "reliability": 0.9}]}
    assert client.post("/diagnose", json={"case": case}).json()["result"]["case_id"] == "t"
    assert client.post("/diagnose", json={}).status_code == 400


# --- лекарства и даты из записки / medications and dates from the note --------------

from datetime import date as _date

from api import medparse

DRUGS = list(KB["drugs"])
EXPOSURES = {"cigarette_smoking", "occupational_dust_exposure"}
ONSET, TODAY = _date(2026, 11, 12), _date(2026, 11, 14)


def _meds(text, onset=ONSET):
    return medparse.parse_medications(text, DRUGS, LABELS, EXPOSURES, onset, TODAY)


@pytest.mark.parametrize("sentence, expected", [
    ("atropine eye drops started 2 days before the symptoms", "2026-11-10"),
    ("started lisinopril 3 weeks ago", "2026-10-24"),
    ("benadryl yesterday", "2026-11-13"),
    ("prednisone since 2025", "2025-01-01"),
    ("ibuprofen from 2026-09-01", "2026-09-01"),
    ("атропиновые капли 2 дня назад", "2026-11-12"),
])
def test_medication_start_dates(sentence, expected):
    r = _meds(sentence)
    assert [m["start"] for m in r["medications"]] == [expected]


def test_medication_source_exposures_and_negation():
    r = _meds("Pharmacy records show atropine drops started 2 days before the symptoms. "
              "Smoker for 20 years. No ibuprofen.")
    assert [(m["name"], m["source"], m["reliability"]) for m in r["medications"]] == [
        ("atropine_eye_drops", "pharmacy", 0.95)]
    assert [(e["name"], e["type"]) for e in r["exposures"]] == [("cigarette_smoking", "exposure")]
    assert "ibuprofen" not in {m["name"] for m in r["medications"]}


def test_medication_without_date_is_unresolved():
    r = _meds("Uses atropine drops.")
    assert r["medications"] == [] and r["unresolved"] == ["Atropine eye drops"]
    r = _meds("atropine drops 2 days before the symptoms", onset=None)
    assert r["unresolved"] == ["Atropine eye drops"]  # без даты онсета не посчитать / no onset


def test_store_parse_text_note_with_medication_feeds_engine():
    note = ("68-year-old woman. Racing heart, blurred vision, fever 37.9, dry flushed skin, "
            "confusion. Denies taking new medications. Pharmacy records show atropine eye drops "
            "started 2 days before the symptoms.")
    parsed = store.parse_text(note, "2026-11-12")
    assert [m["name"] for m in parsed["medications"]] == ["atropine_eye_drops"]
    assert not any("atropine" in u.lower() for u in parsed["unknown"])
    case = {"id": "note", "symptom_onset": "2026-11-12", "findings": parsed["findings"],
            "medications": parsed["medications"], "exposures": parsed["exposures"]}
    result = store.diagnose_custom(case)["result"]
    assert result["hypotheses"][0]["disease"] == "anticholinergic_toxicity"
    assert result["conflicts"]  # «отрицает» против аптеки / denial vs pharmacy


def test_store_parse_text_reports_undated_medication():
    parsed = store.parse_text("Fever. Uses atropine drops.", "2026-11-12")
    assert any("start date not found" in u for u in parsed["unknown"])


def test_llm_start_conversion():
    assert llm.llm_start({"days_before_onset": 2}, ONSET, TODAY) == "2026-11-10"
    assert llm.llm_start({"days_ago": 7}, ONSET, TODAY) == "2026-11-07"
    assert llm.llm_start({"date": "2026-01-05"}, ONSET, TODAY) == "2026-01-05"
    assert llm.llm_start({"days_before_onset": 2}, None, TODAY) is None
    assert llm.llm_start({}, ONSET, TODAY) is None


def test_llm_parse_medications_validated(llm_on, monkeypatch):
    reply = json.dumps({"findings": [], "medications": [
        {"name": "atropine_eye_drops", "days_before_onset": 2, "source": "pharmacy"},
        {"name": "made_up_drug", "days_ago": 1},
        {"name": "cigarette_smoking", "days_ago": 7300},
        {"name": "lisinopril"}]})
    monkeypatch.setattr(llm, "chat", lambda m, **kw: reply)
    r = llm.llm_parse_note("note", CODES, LABELS, known_diseases(KB), DRUGS, EXPOSURES, ONSET, TODAY)
    assert [(m["name"], m["start"], m["source"]) for m in r["medications"]] == [
        ("atropine_eye_drops", "2026-11-10", "pharmacy")]
    assert [e["name"] for e in r["exposures"]] == ["cigarette_smoking"]
    assert r["unresolved"] == ["Lisinopril"]


def test_rule_based_date_overrides_llm_date(llm_on, monkeypatch):
    reply = json.dumps({"findings": [{"code": "dry_cough"}],
                        "medications": [{"name": "lisinopril", "days_ago": 15}]})
    monkeypatch.setattr(llm, "chat", lambda m, **kw: reply)
    parsed = store.parse_text("Dry cough. Started lisinopril 4 weeks ago.", "2026-11-20", "2026-11-28")
    assert [(m["name"], m["start"]) for m in parsed["medications"]] == [("lisinopril", "2026-10-31")]


# --- якорь и лечение из записки / anchor and treatments from the note ---------------

from api import clinparse

DISEASES = known_diseases(KB)


@pytest.mark.parametrize("text, anchor, treatments", [
    ("Suspected viral infection, antibiotics didn't help.", "viral_infection",
     [("viral_infection", "antibiotics", "no_effect")]),
    ("Treated as arrhythmia with a beta blocker, no effect.", "arrhythmia",
     [("arrhythmia", "rate_control", "no_effect")]),
    ("Врачи думали, что это вирусная инфекция. Антибиотики не помогли.", "viral_infection",
     [("viral_infection", "antibiotics", "no_effect")]),
    ("Salt restriction helped.", None, [("hypertension", "salt_restriction", "improved")]),
    ("Fever and cough.", None, []),
])
def test_clinical_context(text, anchor, treatments):
    r = clinparse.parse_clinical_context(text, DISEASES)
    assert r["anchor_diagnosis"] == anchor
    assert [(t["for"], t["name"], t["outcome"]) for t in r["treatments"]] == treatments


def test_note_anchor_and_treatment_reach_engine():
    note = ("Racing heart, blurred vision, fever 37.9, dry flushed skin, confusion. "
            "Suspected viral infection, antibiotics didn't help.")
    parsed = store.parse_text(note, "2026-11-12")
    assert parsed["anchor_diagnosis"] == "viral_infection"
    case = {"id": "note", "symptom_onset": "2026-11-12", "findings": parsed["findings"],
            "anchor_diagnosis": parsed["anchor_diagnosis"], "treatments": parsed["treatments"]}
    anchor = store.diagnose_custom(case)["result"]["anchor"]
    assert anchor["disease"] == "viral_infection" and anchor["treatment_failed"] is True
    assert anchor["verdict"] in ("doubtful", "rejected")


def test_llm_anchor_and_treatments_validated(llm_on, monkeypatch):
    reply = json.dumps({"findings": [], "anchor_diagnosis": "viral_infection", "treatments": [
        {"for": "viral_infection", "name": "Antibiotics", "outcome": "no_effect"},
        {"for": "lyme_disease", "name": "doxycycline", "outcome": "no_effect"},
        {"for": "arrhythmia", "name": "rate control", "outcome": "maybe"}]})
    monkeypatch.setattr(llm, "chat", lambda m, **kw: reply)
    r = llm.llm_parse_note("note", CODES, LABELS, DISEASES)
    assert r["anchor_diagnosis"] == "viral_infection"
    assert r["treatments"] == [{"for": "viral_infection", "name": "antibiotics", "outcome": "no_effect"}]
    bad = json.dumps({"findings": [], "anchor_diagnosis": "lyme_disease"})
    monkeypatch.setattr(llm, "chat", lambda m, **kw: bad)
    assert llm.llm_parse_note("note", CODES, LABELS, DISEASES)["anchor_diagnosis"] is None
