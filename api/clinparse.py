"""Предполагаемый диагноз врачей и прошлое лечение из текста записки (без LLM).
Doctors' suspected diagnosis and previous treatment from the note text (no LLM).

«suspected viral infection» → anchor_diagnosis = viral_infection;
«antibiotics didn't help» → treatments: [{"for": ..., "name": "antibiotics", "outcome": "no_effect"}].
Движок использует это так же, как у демо-пациентов: вердикт якоря и штраф за неудачное
лечение. / The engine uses this as for demo cases: anchor verdict and failed-treatment penalty.
"""

import re

# Как в тексте называют болезни справочника. / How KB diseases are named in text.
DISEASE_SYNONYMS = {
    "viral_infection": ["viral infection", "virus", "viral illness", "flu", "influenza",
                        "common cold", "a cold", "вирусная инфекция", "вирус", "орви", "грипп"],
    "arrhythmia": ["arrhythmia", "atrial fibrillation", "afib", "аритмия"],
    "hypertension": ["hypertension", "high blood pressure", "гипертония"],
    "type_2_diabetes_mellitus": ["diabetes", "type 2 diabetes", "диабет"],
    "chronic_kidney_disease": ["chronic kidney disease", "kidney disease", "ckd",
                               "болезнь почек", "почечная недостаточность"],
    "chronic_obstructive_pulmonary_disease": ["copd", "chronic obstructive pulmonary disease",
                                              "хобл"],
    "anticholinergic_toxicity": ["anticholinergic toxicity", "anticholinergic poisoning",
                                 "антихолинергическое отравление"],
    "ace_inhibitor_cough": ["ace inhibitor cough", "кашель от иапф"],
}
# Подозрение / рабочий диагноз. / Suspicion / working diagnosis.
SUSPECT_CUES = [r"\bsuspect(ed)?\b", r"\bpresum(ed|ptive)\b", r"\bprobabl[ey]\b",
                r"\bthought to (be|have)\b", r"\btreated (as|for)\b", r"\bdiagnosed (as|with)\b",
                r"\bworking diagnosis\b", r"\binitial diagnosis\b", r"\blooks like\b",
                r"\bподозрен", r"\bдумали\b", r"\bлечили (как|от)\b", r"\bдиагноз\b"]
# Лечение → болезнь, которую им лечили (если болезнь не названа в предложении).
# Treatment → the disease it targets (when the sentence does not name the disease).
TREATMENTS = {
    "antibiotics": ("viral_infection", ["antibiotics", "antibiotic", "amoxicillin", "антибиотик"]),
    "symptomatic": ("viral_infection", ["symptomatic treatment", "symptomatic", "antipyretics",
                                        "paracetamol", "симптоматическ", "жаропонижающ"]),
    "rate_control": ("arrhythmia", ["rate control", "beta blocker", "beta-blocker", "metoprolol",
                                    "бета-блокатор"]),
    "inhaled_bronchodilator": ("chronic_obstructive_pulmonary_disease",
                               ["inhaler", "bronchodilator", "ингалятор"]),
    "salt_restriction": ("hypertension", ["salt restriction", "low-salt diet", "antihypertensive",
                                          "ограничение соли"]),
    "diet_and_exercise_plan": ("type_2_diabetes_mellitus", ["diet and exercise", "metformin",
                                                            "диета"]),
}
NO_EFFECT = [r"\bdid(n'?t| not) help\b", r"\bdoes(n'?t| not) help\b", r"\bno effect\b",
             r"\bno improvement\b", r"\bwithout (any )?improvement\b", r"\bdid(n'?t| not) work\b",
             r"\bfailed\b", r"\bnot effective\b", r"\bineffective\b", r"\bdespite\b",
             r"не помог", r"без эффекта", r"без улучшен"]
IMPROVED = [r"\bimproved\b", r"\bhelped\b", r"\bgot better\b", r"\bresolved\b", r"помог", r"улучшен"]
SENTENCE_SPLIT = re.compile(r"(?<!\d)[.;!?\n]|[.](?!\d)")


def _find_disease(text, diseases):
    """Первая болезнь справочника, названная в тексте (самая длинная фраза побеждает).
    The first KB disease named in the text (the longest phrase wins).
    """
    low = text.lower()
    best = None
    for code in diseases:
        for phrase in [code.replace("_", " ")] + DISEASE_SYNONYMS.get(code, []):
            m = re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", low)
            if m and (best is None or (m.start(), -len(phrase)) < (best[0], -best[2])):
                best = (m.start(), code, len(phrase))
    return best[1] if best else None


def parse_clinical_context(text, diseases):
    """Якорь (предполагаемый диагноз) и лечение с исходом из записки.
    Anchor (suspected diagnosis) and treatments with outcome from the note.

    Возвращает {"anchor_diagnosis": код | None, "treatments": [...]}.
    Returns {"anchor_diagnosis": code | None, "treatments": [...]}.
    """
    anchor, treatments, seen = None, [], set()
    for raw in SENTENCE_SPLIT.split(text):
        sentence = raw.strip()
        low = sentence.lower()
        if not sentence:
            continue
        named = _find_disease(sentence, diseases)
        if anchor is None and named and any(re.search(c, low) for c in SUSPECT_CUES):
            anchor = named
        outcome = ("no_effect" if any(re.search(p, low) for p in NO_EFFECT)
                   else "improved" if any(re.search(p, low) for p in IMPROVED) else None)
        if outcome is None:
            continue
        for name, (target, phrases) in TREATMENTS.items():
            if name in seen or not any(p in low for p in phrases):
                continue
            seen.add(name)
            disease = named or (target if target in diseases else None) or anchor
            if disease:
                treatments.append({"for": disease, "name": name, "outcome": outcome})
    return {"anchor_diagnosis": anchor, "treatments": treatments}
