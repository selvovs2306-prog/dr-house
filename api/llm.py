"""LLM-уровень (роль C): текст врача → коды и пересказ результата. Только стандартная библиотека.
LLM layer (role C): doctor's note → codes, and a plain-language summary. Standard library only.

Любой API, совместимый с OpenAI chat completions. Настройки — из окружения или .env:
Any OpenAI-compatible chat completions API. Settings come from the environment or .env:
    DR_HOUSE_LLM_BASE_URL, DR_HOUSE_LLM_MODEL, DR_HOUSE_LLM_API_KEY, DR_HOUSE_LLM_TIMEOUT,
    DR_HOUSE_LLM_REASONING (например "low" — быстрее / e.g. "low" — faster),
    DR_HOUSE_LLM_DISABLED=1 — выключить / turn off.

Правила / Rules:
- LLM только переводит текст в коды справочника и пересказывает результат движка.
  Диагноз, баллы и вердикты считает движок. / The engine decides; the LLM only translates.
- Ответ LLM проверяется: коды вне справочника отбрасываются. / Unknown codes are dropped.
- Любая ошибка → LLMError, вызывающий код переходит на запасной вариант без LLM.
  Any failure → LLMError; the caller falls back to the offline path.
- Под pytest LLM выключена (тесты без сети). / Disabled under pytest (no network in tests).
"""

import json
import os
import re
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FINDING_TYPES = {"symptom", "sign", "lab", "history"}


class LLMError(RuntimeError):
    """LLM недоступна или ответила не по формату. / LLM unavailable or answered off-format."""


def load_env(path=ROOT / ".env"):
    """Прочитать KEY=VALUE из .env, не перетирая уже заданные переменные.
    Read KEY=VALUE from .env without overriding variables that are already set.
    """
    if not Path(path).exists():
        return
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


load_env()

# Совместимость с другими именами переменных (C: OPENAI_*, шаблон хакатона: PERUN_*).
# Compatibility with other variable names (role C: OPENAI_*, hackathon template: PERUN_*).
ALIASES = {"DR_HOUSE_LLM_API_KEY": ("PERUN_API_KEY", "OPENAI_API_KEY"),
           "DR_HOUSE_LLM_BASE_URL": ("PERUN_BASE_URL", "OPENAI_BASE_URL")}


def _env(name, default=""):
    """Переменная окружения с запасными именами. / Environment variable with fallback names."""
    for key in (name,) + ALIASES.get(name, ()):
        if os.environ.get(key):
            return os.environ[key]
    return default


def settings():
    """Текущие настройки (ключ не возвращается). / Current settings (the key is not returned)."""
    return {"base_url": _env("DR_HOUSE_LLM_BASE_URL").rstrip("/"),
            "model": _env("DR_HOUSE_LLM_MODEL") or ("gpt-oss-120b" if _env("DR_HOUSE_LLM_BASE_URL") else ""),
            "timeout": float(os.environ.get("DR_HOUSE_LLM_TIMEOUT", "12") or 12),
            "reasoning": os.environ.get("DR_HOUSE_LLM_REASONING", "")}


def is_enabled():
    """LLM настроена и не выключена (под pytest — всегда выключена).
    LLM is configured and not disabled (always disabled under pytest).
    """
    if os.environ.get("DR_HOUSE_LLM_DISABLED", "0") == "1":
        return False
    if "PYTEST_CURRENT_TEST" in os.environ and os.environ.get("DR_HOUSE_LLM_IN_TESTS") != "1":
        return False
    s = settings()
    return bool(s["base_url"] and s["model"] and _env("DR_HOUSE_LLM_API_KEY"))


def chat(messages, max_tokens=800, opener=urllib.request.urlopen, json_mode=False):
    """Один запрос chat/completions → текст ответа. opener подменяется в тестах.
    One chat/completions request → reply text. opener is replaced in tests.
    """
    if not is_enabled():
        raise LLMError("LLM is not configured")
    s = settings()
    payload = {"model": s["model"], "messages": messages, "temperature": 0,
               "max_tokens": max_tokens}
    if s["reasoning"]:
        payload["reasoning_effort"] = s["reasoning"]  # меньше «раздумий» / less thinking
    if json_mode:
        # Ответ строго JSON-объектом (идея из кода C). / Strict JSON reply (idea from role C).
        payload["response_format"] = {"type": "json_object"}
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        f"{s['base_url']}/chat/completions", data=body, method="POST",
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {_env('DR_HOUSE_LLM_API_KEY')}"})
    try:
        with opener(req, timeout=s["timeout"]) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        if not isinstance(content, str) or not content.strip():
            # «Думающая» модель потратила лимит на раздумья. / A thinking model spent the budget.
            raise LLMError("LLM returned an empty answer")
        return content
    except urllib.error.HTTPError as exc:
        raise LLMError(f"LLM HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise LLMError(f"LLM unreachable: {exc}") from exc
    except (KeyError, IndexError, ValueError) as exc:
        raise LLMError("LLM answered in an unexpected format") from exc


def extract_json(text):
    """Первый JSON-объект в ответе (модели любят оборачивать его в текст или ```).
    The first JSON object in a reply (models like to wrap it in prose or ```).
    """
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    start = text.find("{")
    if start < 0:
        raise LLMError("no JSON in LLM reply")
    depth = 0
    for i in range(start, len(text)):
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        if depth == 0:
            try:
                return json.loads(text[start:i + 1])
            except ValueError as exc:
                raise LLMError("invalid JSON in LLM reply") from exc
    raise LLMError("unterminated JSON in LLM reply")


PARSE_PROMPT = """You convert a doctor's free-text note into structured findings.
Use ONLY these finding codes (code: meaning):
{codes}

Return ONLY a JSON object, no prose:
{{"patient": {{"age": <int or null>, "sex": "F" | "M" | null}},
  "findings": [{{"code": "<code from the list>", "type": "symptom" | "sign" | "lab" | "history",
                "present": true | false, "normal": true | false,
                "source": "patient" | "exam" | "lab", "evidence": "<exact words from the note>"}}],
  "medications": [{{"name": "<code from the drug/exposure list>",
                   "days_before_onset": <int or null>, "days_ago": <int or null>,
                   "date": "<YYYY-MM-DD or null>", "source": "patient" | "pharmacy" | "ehr"}}],
  "unknown": ["<fragments describing clinical facts that match no code>"],
  "suggested_diseases": ["<0-3 codes from: {diseases}>"],
  "anchor_diagnosis": "<the doctors' suspected / working diagnosis as a code from: {diseases}, or null>",
  "treatments": [{{"for": "<code from: {diseases}>", "name": "<short snake_case name>",
                  "outcome": "no_effect" | "improved"}}]}}
Medications and exposures — use ONLY these codes (code: meaning):
{drugs}
Rules:
- "present": false when the note says the sign is absent ("no sweating", "afebrile").
- "normal": true only for a test or measurement reported as normal ("normal ECG", "BP normal").
- "source": "exam" for examination findings, "lab" for test results, otherwise "patient".
- "Denies new medications" → code "denies_new_medications", type "history".
- Report EVERY clinical fact you can map, including absent ones ("no sputum" → sputum_production, present false).
- A cough lasting weeks → also persistent_cough.
- Medications/exposures: when it STARTED. "2 days before the symptoms" → days_before_onset 2;
  "3 weeks ago" → days_ago 21; "smoker for 20 years" → days_ago 7300; an exact date → date.
  "source": "pharmacy" if pharmacy records mention it, "ehr" for medical records, else "patient".
  Do not list a medication the note says is NOT taken.
- "anchor_diagnosis": only if the note says what doctors suspect or treated it as
  ("suspected viral infection", "treated as arrhythmia"); otherwise null.
- "treatments": only treatments already given with a stated result ("antibiotics didn't help"
  → no_effect); "for" is the disease the treatment targeted.
- Never invent codes. Never add findings that are not in the note."""


def llm_start(item, onset=None, today=None):
    """Дата начала из ответа LLM (дата / дни до онсета / дни назад) или None.
    Start date from the LLM item (date / days before onset / days ago) or None.
    """
    today = today or date.today()
    raw_date = item.get("date")
    if isinstance(raw_date, str):
        try:
            return date.fromisoformat(raw_date).isoformat()
        except ValueError:
            pass
    before, ago = item.get("days_before_onset"), item.get("days_ago")
    if isinstance(before, int) and before >= 0 and onset:
        return (onset - timedelta(days=before)).isoformat()
    if isinstance(ago, int) and ago >= 0:
        return (today - timedelta(days=ago)).isoformat()
    return None


def llm_parse_note(text, known_codes, labels, diseases, drugs=(), exposure_codes=(),
                   onset=None, today=None):
    """Текст → находки и лекарства через LLM, с проверкой кодов. Формат как у textparse.
    Text → findings and medications via the LLM, codes validated. Same format as textparse.
    """
    codes_text = "\n".join(f"- {c}: {labels.get(c, c)}" for c in known_codes)
    drugs_text = "\n".join(f"- {d}: {labels.get(d, d)}" for d in drugs) or "- (none)"
    reply = chat([{"role": "system", "content": PARSE_PROMPT.format(
                       codes=codes_text, diseases=", ".join(diseases), drugs=drugs_text)},
                  {"role": "user", "content": text}],
                 max_tokens=3000, json_mode=True)  # длинный JSON + «раздумья» / long JSON + thinking
    data = extract_json(reply)
    known = set(known_codes)
    findings, unknown, seen = [], list(data.get("unknown") or []), set()
    for item in data.get("findings") or []:
        code = str(item.get("code", "")).strip()
        if code not in known:
            unknown.append(item.get("evidence") or code)  # выдуманный код / invented code
            continue
        present = item.get("present", True) is not False
        if (code, present) in seen:
            continue
        seen.add((code, present))
        kind = item.get("type") if item.get("type") in FINDING_TYPES else "symptom"
        source = item.get("source") if item.get("source") in ("patient", "exam", "lab") else "patient"
        finding = {"id": f"f{len(findings) + 1}", "type": kind, "code": code,
                   "label": labels.get(code, code), "source": source,
                   "reliability": {"lab": 0.95, "exam": 0.85}.get(source, 0.7)}
        if not present:
            finding["present"] = False
        elif item.get("normal") is True:
            finding["normal"] = True
        findings.append(finding)
    patient = {}
    raw_patient = data.get("patient") or {}
    if isinstance(raw_patient.get("age"), int) and 0 < raw_patient["age"] < 120:
        patient["age"] = raw_patient["age"]
    if raw_patient.get("sex") in ("F", "M"):
        patient["sex"] = raw_patient["sex"]
    suggested = [d for d in data.get("suggested_diseases") or [] if d in set(diseases)][:3]
    meds, exposures, unresolved, seen_drugs = [], [], [], set()
    for item in data.get("medications") or []:
        name = str(item.get("name", "")).strip()
        if name not in set(drugs) or name in seen_drugs:
            continue  # выдуманное лекарство / invented drug
        seen_drugs.add(name)
        start = llm_start(item, onset, today)
        if start is None:
            unresolved.append(labels.get(name, name))
            continue
        source = item.get("source") if item.get("source") in ("patient", "pharmacy", "ehr") else "patient"
        is_exposure = name in set(exposure_codes)
        target = exposures if is_exposure else meds
        target.append({"id": f"{'e' if is_exposure else 'm'}{len(target) + 1}",
                       "type": "exposure" if is_exposure else "medication", "name": name,
                       "label": labels.get(name, name), "start": start, "source": source,
                       "reliability": 0.95 if source in ("pharmacy", "ehr") else 0.7})
    # Якорь и лечение — только коды справочника. / Anchor and treatments — KB codes only.
    disease_set = set(diseases)
    anchor = data.get("anchor_diagnosis") if data.get("anchor_diagnosis") in disease_set else None
    treatments, seen_tr = [], set()
    for t in data.get("treatments") or []:
        name = to_code(t.get("name", ""))
        if (t.get("for") in disease_set and t.get("outcome") in ("no_effect", "improved")
                and name and name not in seen_tr):
            seen_tr.add(name)
            treatments.append({"for": t["for"], "name": name, "outcome": t["outcome"]})
    return {"findings": findings, "unknown": [str(u) for u in unknown if str(u).strip()],
            "patient": patient, "suggested_diseases": suggested, "medications": meds,
            "exposures": exposures, "unresolved": unresolved,
            "anchor_diagnosis": anchor, "treatments": treatments}


EXPLAIN_PROMPT = """You explain the result of a deterministic diagnostic reasoning engine
to a doctor. Write 2-3 short sentences in English. Use ONLY the facts in the JSON below:
do not add diagnoses, numbers or advice that are not there, and NEVER change the ranking.
The first sentence MUST start with the leading hypothesis given in "leading_hypothesis".
Then say what happened to the initial diagnosis and the suggested next step.
Plain text, no markdown."""


def llm_explain(result, labels):
    """Пересказ результата движка 2–3 предложениями. / A 2–3 sentence summary of the result."""
    leader = labels.get(result["hypotheses"][0]["disease"], result["hypotheses"][0]["disease"])
    brief = {
        "leading_hypothesis": leader,
        "hypotheses": [{"rank": i + 1, "disease": labels.get(h["disease"], h["disease"]),
                        "score_percent": round(h["score"] * 100),
                        "evidence_chain": h["evidence_chain"]}
                       for i, h in enumerate(result["hypotheses"][:3])],
        "initial_diagnosis": result.get("anchor"),
        "conflicts": [c["note"] for c in result.get("conflicts", [])],
        "next_step": result.get("next_best_test"),
    }
    reply = chat([{"role": "system", "content": EXPLAIN_PROMPT},
                  {"role": "user", "content": json.dumps(brief, ensure_ascii=False)}],
                 max_tokens=300)
    text = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL).strip()
    if not text:
        raise LLMError("empty explanation")
    names = [labels.get(h["disease"], h["disease"]) for h in result["hypotheses"][:3]]
    if not leader_first(text, names):
        raise LLMError("LLM explanation contradicts the engine ranking")
    return text[:900]


def leader_first(text, names):
    """Из гипотез топ-3 первым в тексте должен упоминаться лидер (names[0]).
    Of the top-3 hypotheses, the leader (names[0]) must be mentioned first in the text.
    """
    low = text.lower()
    positions = {n: low.find(n.lower()) for n in names}
    found = {n: p for n, p in positions.items() if p >= 0}
    return bool(found) and min(found, key=found.get) == names[0]


SUGGEST_PROMPT = """You are a clinical reasoning assistant helping a doctor widen the differential.
Given the patient's findings, list up to 5 diseases or conditions that could explain them,
most likely first. Prefer conditions that are NOT obvious. Return ONLY JSON:
{{"diseases": [{{"name": "<English name>", "why": "<max 12 words, from the findings>"}}]}}
Known knowledge-base conditions (may appear too): {known}"""


def to_code(name):
    """«Lyme disease» → «lyme_disease». / "Lyme disease" → "lyme_disease"."""
    return re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")


def llm_suggest_diseases(findings_text, kb_labels, limit=3):
    """Болезни ВНЕ справочника, которые LLM считает возможными (до limit штук).
    Diseases OUTSIDE the KB that the LLM considers possible (up to limit).

    Болезни справочника отбрасываются: их и так оценивает движок.
    KB diseases are dropped: the engine already scores them.
    kb_labels — {код: название} болезней справочника. / {code: name} of KB diseases.
    Возвращает [{"disease", "label", "why"}]. / Returns [{"disease", "label", "why"}].
    """
    known_text = ", ".join(f"{name} ({code})" for code, name in kb_labels.items())
    reply = chat([{"role": "system", "content": SUGGEST_PROMPT.format(known=known_text)},
                  {"role": "user", "content": findings_text}], max_tokens=1500, json_mode=True)
    data = extract_json(reply)
    kb_keys = set(kb_labels) | {to_code(n) for n in kb_labels.values()}
    out, seen = [], set()
    for item in data.get("diseases") or []:
        name = str(item.get("name", "")).strip()
        code = to_code(name)
        if not (3 <= len(code) <= 60) or code in kb_keys or code in seen:
            continue
        seen.add(code)
        out.append({"disease": code, "label": name[:80],
                    "why": str(item.get("why", "")).strip()[:120]})
        if len(out) == limit:
            break
    return out
