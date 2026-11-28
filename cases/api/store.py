"""All server logic as plain functions (main.py only exposes them). Patient state lives in memory."""
import copy, glob, json, re
from pathlib import Path

from .mock_engine import diagnose as engine_diagnose   # step 6: replace with: from engine.diagnose import diagnose as engine_diagnose

ROOT = Path(__file__).resolve().parent.parent
CODES = json.loads((ROOT / "kb" / "codes.json").read_text(encoding="utf-8"))
BASE = {}
for _p in sorted(glob.glob(str(ROOT / "cases" / "*.json"))):   # not recursive: cases/blind/ is never served
    _c = json.loads(Path(_p).read_text(encoding="utf-8"))
    BASE[_c["id"]] = _c
ADDED = {}   # case_id -> [ids of hidden findings already added]


def label(code):
    return CODES.get(code, code)


def _need(case_id):
    if case_id not in BASE:
        raise KeyError(case_id)


def list_cases():
    return [{"id": c["id"], "anchor_diagnosis": c["anchor_diagnosis"], "patient": c["patient"]} for c in BASE.values()]


def current_case(case_id):
    """(case without ground_truth/hidden_findings, [hidden findings still available])."""
    _need(case_id)
    case = copy.deepcopy(BASE[case_id])
    case.pop("ground_truth", None)
    hidden = case.pop("hidden_findings", [])
    case.setdefault("medications", []); case.setdefault("findings", [])
    for h in hidden:
        if h["id"] in ADDED.get(case_id, []):
            (case["medications"] if h["type"] == "medication" else case["findings"]).append(h)
    return case, [h for h in hidden if h["id"] not in ADDED.get(case_id, [])]


def get_case(case_id):
    case, avail = current_case(case_id)
    case["available_findings"] = [{"id": h["id"], "label": label(h.get("name") or h.get("code"))} for h in avail]
    return case


def diagnose(case_id):
    case, _ = current_case(case_id)
    res = engine_diagnose(case, None, None)
    nbt = res.get("next_best_test")
    if nbt and "label" not in nbt:
        nbt["label"] = label(nbt["code"])
    top = res["hypotheses"][0]
    res["explanation_text"] = " ".join(top["evidence_chain"][:3])   # step 5 replaces this with the LLM explanation
    return res


def add_finding(case_id, finding_id):
    case, avail = current_case(case_id)
    if finding_id not in {h["id"] for h in avail}:
        if finding_id in ADDED.get(case_id, []):
            return diagnose(case_id)          # already added: harmless repeat
        raise LookupError(finding_id)
    ADDED.setdefault(case_id, []).append(finding_id)
    return diagnose(case_id)


def reset(case_id):
    _need(case_id)
    ADDED.pop(case_id, None)
    return get_case(case_id)


# --- /parse-text: keyword version for now; step 3 swaps in the LLM (same output format) ---
STEMS = {
    "tachycardia": ["сердцебиен", "серцебитт", "пульс", "racing heart", "tachycard"],
    "blurred_vision": ["затуман", "размыт", "нечітк", "нечетк", "blurred"],
    "fever": ["температур", "лихоман", "жар", "fever"],
    "dry_skin": ["сухая кожа", "сухая, красн", "суха шкіра", "сухість шкіри", "dry skin", "красная кожа", "покрасн"],
    "confusion": ["спутан", "сплутан", "confus"],
}


def parse_text(text):
    findings, unknown, seen = [], [], set()
    for frag in re.split(r"[,;.\n]|\sи\s|\sта\s|\sand\s", text):
        frag = frag.strip()
        if not frag:
            continue
        code = next((c for c, stems in STEMS.items() if c in CODES and any(s in frag.lower() for s in stems)), None)
        if code is None:
            unknown.append(frag)
        elif code not in seen:
            seen.add(code)
            findings.append({"id": f"f{len(findings) + 1}", "type": "symptom", "code": code, "source": "patient", "reliability": 0.7})
    return {"findings": findings, "unknown": unknown}
