"""Запасной разбор текста врача без LLM: словарь из справочника + синонимы + отрицания.
Offline fallback parser for the doctor's note: KB-derived lexicon + synonyms + negation.

Детерминированный: одинаковый текст → одинаковые находки. Работает без сети.
Deterministic: same text → same findings. Works without network.

Словарь собирается автоматически из кодов справочника и их английских названий
(kb/labels.json), поэтому новые болезни от A подхватываются сами.
The lexicon is built automatically from KB codes and their English labels
(kb/labels.json), so new diseases from role A are picked up on their own.
"""

import re

# Синонимы, которых нет в названиях кодов (EN + RU/UA/SK). / Synonyms not in code labels.
SYNONYMS = {
    "tachycardia": ["racing heart", "fast heart rate", "rapid heart rate", "heart racing",
                    "fast pulse", "rapid pulse", "сердцебиен", "серцебитт", "тахикард",
                    "быстрый пульс", "zrýchlený tep"],
    "palpitations": ["heart pounding", "pounding heart", "heart is pounding", "fluttering",
                     "перебои в сердце"],
    "blurred_vision": ["blurry vision", "vision blurred", "blurred sight", "can't see clearly",
                       "cannot see clearly", "vision is blurry", "затуман",
                       "размыт", "нечітк", "нечетк", "rozmazan"],
    "fever": ["temperature", "febrile", "high temperature", "температур", "лихоман", "жар",
              "horúčk"],
    "dry_flushed_skin": ["dry skin", "flushed skin", "red dry skin", "dry red skin", "skin is red",
                         "red skin",
                         "сухая кожа", "сухая, красн", "суха шкіра", "красная кожа",
                         "покрасн", "suchá koža"],
    "confusion": ["confused", "disoriented", "disorientation", "спутан", "сплутан",
                  "дезориент", "zmäten"],
    "agitation": ["agitated", "restless", "возбужд"],
    "dry_mouth": ["mouth is dry", "сухость во рту", "сухо во рту"],
    "diaphoresis": ["sweating", "sweaty", "sweats", "sweat", "потливост", "потеет", "пот "],
    "mydriasis": ["dilated pupils", "pupils dilated", "pupils are dilated", "wide pupils",
                  "расширенные зрачки",
                  "зрачки расширены"],
    "miosis": ["pinpoint pupils", "constricted pupils", "узкие зрачки"],
    "urinary_retention": ["cannot urinate", "can't urinate", "unable to urinate",
                          "задержка мочи"],
    "polydipsia": ["thirst", "thirsty", "drinks a lot", "жажда"],
    "polyuria": ["urinating a lot", "frequent urination", "urinates often", "частое мочеиспускание"],
    "nocturia": ["urinating at night", "wakes up to urinate", "ночью в туалет"],
    "leg_edema": ["swollen legs", "leg swelling", "ankle swelling", "swollen ankles",
                  "отёки ног", "отеки ног"],
    "dyspnea": ["shortness of breath", "short of breath", "breathless", "одышк"],
    "exertional_dyspnea": ["short of breath on exertion", "breathless on exertion",
                           "одышка при нагрузке"],
    "wheezing": ["wheeze", "хрип"],
    "sputum_production": ["sputum", "phlegm", "productive cough", "мокрот"],
    "dry_cough": ["dry cough", "сухой кашель", "сухий кашель", "suchý kašeľ"],
    "persistent_cough": ["persistent cough", "cough for weeks", "долгий кашель"],
    "fatigue": ["tired", "tiredness", "exhausted", "weakness", "устал", "слабост"],
    "myalgia": ["muscle aches", "muscle pain", "aching muscles", "ломота", "боль в мышцах"],
    "headache_mild": ["headache", "головная боль", "болит голова"],
    "sore_throat": ["sore throat", "throat pain", "болит горло", "боль в горле"],
    "nausea": ["nauseous", "тошнот"],
    "vomiting": ["vomit", "рвот"],
    "dizziness": ["dizzy", "lightheaded", "головокруж"],
    "syncope": ["fainted", "fainting", "passed out", "обморок"],
    "chest_pain": ["chest pain", "боль в груди"],
    "foamy_urine": ["foamy urine", "frothy urine", "пенистая моча"],
    "pruritus": ["itching", "itchy", "зуд"],
    "elevated_bp": ["bp elevated", "high blood pressure", "blood pressure high", "hypertensive",
                    "raised blood pressure", "повышенное давление", "давление повышено"],
    "bp_measurement": ["blood pressure", "bp"],
}

# «Новых лекарств не принимаю» — это анамнез, а не отрицание признака.
# "No new medications" is history, not a negated sign.
DENIAL_PATTERNS = [r"\bno new med", r"\bdenies (taking )?(any )?new med", r"\bnot taking (any )?new med",
                   r"новых лекарств не", r"не принимает новых", r"no new drugs"]
NEGATION_CUES = [r"\bno\b", r"\bnot\b", r"\bwithout\b", r"\bdenies\b", r"\bnegative for\b",
                 r"\bdoesn'?t\b", r"\bdon'?t\b", r"\bdid not\b", r"\bdidn'?t\b", r"\bnever\b",
                 r"\babsent\b", r"\bнет\b", r"\bбез\b", r"\bне\b", r"\bžiadn", r"\bbez\b"]
SIGN_CODES = {"mydriasis", "miosis", "urinary_retention", "diaphoresis", "wheezing",
              "leg_edema", "dry_flushed_skin"}
# Точка и запятая между цифрами («37.9», «37,9») — не разделитель. / Not a separator between digits.
CLAUSE_SPLIT = re.compile(r"(?<!\d)[.,]|[.,](?!\d)|[;\n]|\s(?:and|but|и|а|та|a)\s",
                          re.IGNORECASE)
# Отрицание ПОСЛЕ слова («температуры нет»). / Negation AFTER the word ("температуры нет").
NEGATION_AFTER = [r"\bнет\b", r"\bне было\b", r"\bотсутств", r"\babsent\b", r"\bnegative\b",
                  r"\bnot present\b"]
NORMAL_CUES = [r"\bnormal\b", r"\bnormotensive\b", r"\bwithin normal\b", r"\bв норме\b",
               r"\bнорм", r"\bnormáln"]
AGE = re.compile(r"(\d{1,3})\s*[- ]?\s*(?:years?|y/?o\b|yo\b|year-old|лет|год|rok)", re.IGNORECASE)
TEMP = re.compile(r"(3[5-9](?:[.,]\d)?|4[0-2](?:[.,]\d)?)\s*°?\s*c?\b", re.IGNORECASE)


def build_lexicon(known_codes, labels):
    """Фраза → код: коды (dry_cough → «dry cough»), английские названия и синонимы.
    Phrase → code: codes ("dry_cough" → "dry cough"), English labels and synonyms.

    Только коды справочника (known_codes). Длинные фразы идут первыми.
    Only KB codes (known_codes). Longer phrases come first.
    """
    lexicon = {}
    for code in known_codes:
        phrases = {code.replace("_", " ")}
        label = labels.get(code)
        if label:
            phrases.add(label.lower())
        phrases.update(p.lower() for p in SYNONYMS.get(code, []))
        for phrase in phrases:
            if len(phrase) >= 3:
                lexicon.setdefault(phrase, code)
    return dict(sorted(lexicon.items(), key=lambda kv: -len(kv[0])))


def _is_negated(clause, start, end):
    """Отрицание перед фразой («no fever») или после неё («температуры нет»).
    Negation before the phrase ("no fever") or after it ("температуры нет").
    """
    before, after = clause[:start], clause[end:]
    return (any(re.search(cue, before) for cue in NEGATION_CUES)
            or any(re.search(cue, after) for cue in NEGATION_AFTER))


def _phrase_pattern(phrase):
    # Кириллические основы («сердцебиен») ищем как начало слова, остальное — целым словом.
    # Cyrillic stems are matched as word starts, everything else as whole words.
    if re.search(r"[а-яёіїєґ]", phrase):
        return re.compile(r"(?<!\w)" + re.escape(phrase))
    return re.compile(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)")


def match_clause(clause, lexicon):
    """Коды в одной клаузе: [(code, negated)]; фразы не перекрываются.
    Codes in one clause: [(code, negated)]; phrases do not overlap.
    """
    taken, found = [], []
    for phrase, code in lexicon.items():
        for m in _phrase_pattern(phrase).finditer(clause):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            found.append((m.start(), code, _is_negated(clause, m.start(), m.end())))
    return [(code, neg) for _, code, neg in sorted(found)]


def parse_patient(text):
    """Возраст и пол из текста. / Age and sex from the text."""
    patient = {}
    age = AGE.search(text)
    if age and 0 < int(age.group(1)) < 120:
        patient["age"] = int(age.group(1))
    low = text.lower()
    if re.search(r"\b(woman|female|girl|lady)\b|женщин|девушк|\bžena\b", low):
        patient["sex"] = "F"
    elif re.search(r"\b(man|male|boy|gentleman)\b|мужчин|парен|\bmuž\b", low):
        patient["sex"] = "M"
    return patient


def parse_note(text, known_codes, labels, test_codes=()):
    """Текст врача → находки (только коды справочника), нераспознанное, пациент.
    Doctor's note → findings (KB codes only), unrecognised fragments, patient.

    test_codes — коды анализов/измерений (confirm болезней): «normal ECG» → "normal": true.
    test_codes are tests/measurements (diseases' confirm): "normal ECG" → "normal": true.
    """
    lexicon = build_lexicon(known_codes, labels)
    findings, unknown, seen = [], [], set()
    patient = parse_patient(text)

    def add(code, **extra):
        key = (code, extra.get("present", True))
        if key in seen or (code, not key[1]) in seen:
            return  # первое упоминание побеждает / the first mention wins
        seen.add(key)
        kind = "lab" if code in test_codes else "sign" if code in SIGN_CODES else "symptom"
        finding = {"id": f"f{len(findings) + 1}", "type": kind,
                   "code": code, "label": labels.get(code, code.replace("_", " ")),
                   "source": "patient", "reliability": 0.7, **extra}
        findings.append(finding)

    for raw in CLAUSE_SPLIT.split(text):
        clause = raw.strip()
        if not clause:
            continue
        low = clause.lower()
        if any(re.search(p, low) for p in DENIAL_PATTERNS):
            if "denies_new_medications" in known_codes:
                add("denies_new_medications", type="history")
            continue
        matches = match_clause(low, lexicon)
        normal = any(re.search(cue, low) for cue in NORMAL_CUES)
        codes_here = {c for c, _ in matches}
        if "elevated_bp" in codes_here or not normal:
            # «blood pressure» само по себе — не находка. / A bare "blood pressure" is no finding.
            matches = [(c, n) for c, n in matches if c != "bp_measurement"]
        for code, negated in matches:
            extra = {"present": False} if negated else {}
            if normal and not negated and code in test_codes:
                extra = {"normal": True}
            if code == "fever" and not negated:
                temp = TEMP.search(low)
                if temp:
                    extra.update(value=float(temp.group(1).replace(",", ".")), unit="C")
            add(code, **extra)
        if not matches and not (AGE.search(clause) or parse_patient(clause)):
            unknown.append(clause)
    for f in findings:
        if f["code"] == "denies_new_medications":
            f["type"] = "history"
    return {"findings": findings, "unknown": unknown, "patient": patient}
