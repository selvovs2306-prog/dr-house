"""Тесты серверной логики (api/store.py), словаря названий и HTTP-адресов.
Tests of the server logic (api/store.py), labels and HTTP routes.
"""

import pytest

from api import labels, store


@pytest.fixture(autouse=True)
def clean_state():
    """Каждый тест начинает демо с нуля. / Every test starts the demo fresh."""
    store.REVEALED.clear()
    yield
    store.REVEALED.clear()


# --- labels ----------------------------------------------------------------

def test_label_languages_and_fallbacks():
    assert labels.label("tachycardia", "sk") == "Zrýchlený srdcový tep"
    assert labels.label("tachycardia") == "Tachycardia"
    assert labels.label("hypertension", "sk") == "Hypertension"      # нет sk → en / no sk → en
    assert labels.label("some_new_code") == "Some new code"          # нет нигде → humanize
    assert labels.label(None) == ""


def test_labels_cover_every_kb_code():
    vocab = store.vocabulary()
    table = labels.all_labels("en")
    missing = [c for c in vocab["codes"] + vocab["diseases"] + vocab["exposures"] if c not in table]
    assert missing == [], f"add to kb/labels.json: {missing}"


# --- demo flow -------------------------------------------------------------

def test_list_cases_hides_blind_and_answers():
    cases = store.list_cases()
    ids = [c["id"] for c in cases]
    assert "atropine_01" in ids and not any(i.startswith("blind_") for i in ids)
    assert ids[0] == "atropine_01"  # главный демо-пациент первым / main demo case first
    assert all(c["has_hidden"] for c in cases[:3])  # затем другие демо / then other demos
    assert all("ground_truth" not in c for c in cases)


def test_board_before_and_after_pharmacy():
    before = store.board("atropine_01")
    assert "ground_truth" not in before["case"] and "hidden_findings" not in before["case"]
    assert before["case"]["hidden_available"][0]["id"] == "m1"
    assert before["case"]["hidden_available"][0]["label"]
    assert before["result"]["hypotheses"][0]["disease"] != "anticholinergic_toxicity"
    assert before["result"]["next_best_test"]["kind"] == "records"
    assert before["previous_scores"] == {}
    assert before["explanation_text"]

    after = store.add_finding("atropine_01", "m1")
    assert after["result"]["hypotheses"][0]["disease"] == "anticholinergic_toxicity"
    assert after["case"]["revealed"] == ["m1"] and after["case"]["hidden_available"] == []
    assert [m["name"] for m in after["case"]["medications"]] == ["atropine_eye_drops"]
    assert "anticholinergic_toxicity" in after["previous_scores"]
    assert after["result"]["next_best_test"]["label"]


def test_add_finding_all_repeat_and_reset():
    data = store.add_finding("atropine_01")  # None — раскрыть всё / reveal all
    assert data["case"]["revealed"] == ["m1"]
    assert store.add_finding("atropine_01", ["m1"])["case"]["revealed"] == ["m1"]
    assert store.reset("atropine_01")["case"]["revealed"] == []


def test_not_found_errors():
    with pytest.raises(store.NotFound):
        store.board("nope")
    with pytest.raises(store.NotFound):
        store.add_finding("atropine_01", ["zzz"])


def test_diagnose_custom_and_validation():
    parsed = store.parse_text("Сердцебиение, затуманенное зрение и сухая кожа, болит нога")
    assert [f["code"] for f in parsed["findings"]] == ["tachycardia", "blurred_vision",
                                                       "dry_flushed_skin"]
    assert parsed["unknown"] == ["болит нога"]
    case = {"id": "t1", "symptom_onset": "2026-11-12", "findings": parsed["findings"]}
    data = store.diagnose_custom(case, ["viral_infection", "lyme_disease"])
    assert [h["disease"] for h in data["result"]["hypotheses"]] == ["viral_infection"]
    assert data["result"]["unscored"][0]["disease"] == "lyme_disease"
    with pytest.raises(store.ValidationError):
        store.diagnose_custom({"id": "bad"})


def test_explain_handles_empty_result():
    assert "No hypothesis" in store.explain({"hypotheses": [], "anchor": None})


# --- HTTP (только если установлен FastAPI) / HTTP (only if FastAPI is installed) ---

def test_http_routes():
    testclient = pytest.importorskip("fastapi.testclient")
    from api.main import app
    client = testclient.TestClient(app)
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/cases/atropine_01/board").status_code == 200
    assert client.post("/diagnose", json={"case_id": "nope"}).status_code == 404
    after = client.post("/cases/atropine_01/add-finding", json={"finding_id": "m1"}).json()
    assert after["case"]["revealed"] == ["m1"]
    assert client.post("/cases/atropine_01/reset").json()["case"]["revealed"] == []
    assert client.post("/diagnose/custom", json={"case": {"id": "x"}}).status_code == 422
    assert "codes" in client.get("/vocabulary").json()


# --- ui/backend (прямой режим) / ui/backend (direct mode) ---------------------

def test_ui_backend_direct_mode(monkeypatch):
    import importlib
    import sys
    from pathlib import Path
    monkeypatch.delenv("DR_HOUSE_API_URL", raising=False)
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parent.parent / "ui"))
    sys.modules.pop("backend", None)
    backend = importlib.import_module("backend")
    assert backend.MODE == "direct"
    assert backend.board("atropine_01")["case"]["id"] == "atropine_01"
    assert backend.add_finding("atropine_01", ["m1"])["case"]["revealed"] == ["m1"]
    assert backend.reset("atropine_01")["case"]["revealed"] == []
