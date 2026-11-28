"""Лекарства и воздействия из текста врача с датой начала (без LLM).
Medications and exposures from the doctor's note with a start date (no LLM).

«atropine eye drops started 2 days before the symptoms» → start = onset − 2 дня;
«started lisinopril 3 weeks ago» → start = сегодня − 21 день; «smoker for 20 years» →
start = сегодня − 20 лет; «since 2023» → 2023-01-01; ISO-дата → как есть.
Without a date the record cannot be used by the engine (time windows need a start),
so it is returned as unresolved.
"""

import re
from datetime import date, timedelta

# Синонимы названий (бренды, разговорные формы). / Name synonyms (brands, everyday words).
DRUG_SYNONYMS = {
    "atropine_eye_drops": ["atropine drops", "atropine eye drops", "eye drops with atropine",
                           "atropine", "атропин", "атропиновые капли"],
    "scopolamine": ["scopolamine patch", "motion sickness patch", "скополамин"],
    "diphenhydramine": ["benadryl", "димедрол"],
    "ibuprofen": ["nurofen", "advil", "ибупрофен", "нурофен"],
    "oral_contraceptives": ["birth control pills", "birth control pill", "contraceptive pills",
                            "the pill", "противозачаточные"],
    "prednisone": ["преднизон", "преднизолон", "prednisolone"],
    "lisinopril": ["лизиноприл"],
    "enalapril": ["эналаприл"],
    "captopril": ["каптоприл"],
    "azithromycin": ["азитромицин"],
    "pseudoephedrine": ["псевдоэфедрин"],
    "cigarette_smoking": ["smoker", "smokes", "smoking", "smoked", "cigarettes", "курит",
                          "курение", "курильщик"],
    "occupational_dust_exposure": ["dust exposure", "dusty workplace", "works in a mine",
                                   "works with dust", "пыль на работе"],
}
UNIT_DAYS = {"day": 1, "days": 1, "week": 7, "weeks": 7, "month": 30, "months": 30,
             "year": 365, "years": 365, "день": 1, "дня": 1, "дней": 1, "неделю": 7,
             "недели": 7, "недель": 7, "месяц": 30, "месяца": 30, "месяцев": 30,
             "год": 365, "года": 365, "лет": 365}
SENTENCE_SPLIT = re.compile(r"(?<!\d)[.;!?\n]|[.](?!\d)")
NEG = re.compile(r"\b(no|not|never|denies|without|non-smoker|nonsmoker|не|нет)\b")
ISO = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
RELATIVE = re.compile(r"(\d+|a|an|one|two|three)\s+(days?|weeks?|months?|years?|день|дня|дней|"
                      r"неделю|недели|недель|месяц|месяца|месяцев|год|года|лет)\s+"
                      r"(ago|before|назад|до)", re.IGNORECASE)
DURATION = re.compile(r"\bfor\s+(\d+|a|an|one|two|three)\s+(days?|weeks?|months?|years?)\b",
                      re.IGNORECASE)
SINCE_YEAR = re.compile(r"\bsince\s+((?:19|20)\d{2})\b|\bс\s+((?:19|20)\d{2})\b")
WORD_NUMBERS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3}


def build_drug_lexicon(drug_codes, labels):
    """Фраза → код лекарства/воздействия; длинные первыми. / Phrase → drug code; longest first."""
    lexicon = {}
    for code in drug_codes:
        phrases = {code.replace("_", " "), str(labels.get(code, "")).lower()}
        phrases.update(p.lower() for p in DRUG_SYNONYMS.get(code, []))
        for phrase in phrases:
            if len(phrase) >= 4:
                lexicon.setdefault(phrase, code)
    return dict(sorted(lexicon.items(), key=lambda kv: -len(kv[0])))


def _number(token):
    return WORD_NUMBERS.get(token.lower(), None) if not token.isdigit() else int(token)


def resolve_start(sentence, onset=None, today=None):
    """Дата начала по фразе; None, если её не понять. / Start date from the phrase; None if unclear."""
    today = today or date.today()
    low = sentence.lower()
    iso = ISO.search(low)
    if iso:
        return iso.group(1)
    rel = RELATIVE.search(low)
    if rel:
        days = (_number(rel.group(1)) or 0) * UNIT_DAYS[rel.group(2).lower()]
        before_onset = rel.group(3).lower() in ("before", "до") and re.search(
            r"before (the )?(symptoms|onset|symptom onset)|до (начала )?симптом", low)
        if before_onset:
            return (onset - timedelta(days=days)).isoformat() if onset else None
        return (today - timedelta(days=days)).isoformat()
    if re.search(r"\byesterday\b|\bвчера\b", low):
        return (today - timedelta(days=1)).isoformat()
    if re.search(r"\blast week\b|на прошлой неделе", low):
        return (today - timedelta(days=7)).isoformat()
    since = SINCE_YEAR.search(low)
    if since:
        return f"{since.group(1) or since.group(2)}-01-01"
    dur = DURATION.search(low)
    if dur:
        days = (_number(dur.group(1)) or 0) * UNIT_DAYS[dur.group(2).lower()]
        return (today - timedelta(days=days)).isoformat()
    return None


def _source(sentence):
    low = sentence.lower()
    if "pharmac" in low or "аптек" in low:
        return "pharmacy"
    if re.search(r"\b(record|records|ehr|chart)\b|карт", low):
        return "ehr"
    return "patient"


def _phrase_re(phrase):
    return re.compile(r"(?<!\w)" + re.escape(phrase) + (r"" if re.search(r"[а-яё]", phrase) else r"(?!\w)"))


def parse_medications(text, drug_codes, labels, exposure_codes=(), onset=None, today=None):
    """Лекарства и воздействия с датой начала. / Medications and exposures with a start date.

    Возвращает {"medications", "exposures", "unresolved", "sentences"}: unresolved —
    названия без даты; sentences — предложения, где нашлось лекарство (не «нераспознанное»).
    Returns {"medications", "exposures", "unresolved", "sentences"}: unresolved are names
    without a date; sentences are those that mentioned a drug (not "unrecognised").
    """
    lexicon = build_drug_lexicon(drug_codes, labels)
    meds, exposures, unresolved, sentences, seen = [], [], [], [], set()
    for raw in SENTENCE_SPLIT.split(text):
        sentence = raw.strip()
        low = sentence.lower()
        if not sentence:
            continue
        taken = []
        for phrase, code in lexicon.items():
            m = _phrase_re(phrase).search(low)
            if not m or any(m.start() < e and s < m.end() for s, e in taken) or code in seen:
                continue
            taken.append((m.start(), m.end()))
            if NEG.search(low[:m.start()]) or re.search(r"\bnon-?smoker\b|не курит", low):
                sentences.append(sentence)
                continue  # «не курит», «no ibuprofen» / negated mention
            seen.add(code)
            sentences.append(sentence)
            start = resolve_start(sentence, onset, today)
            name = labels.get(code, code.replace("_", " "))
            if start is None:
                unresolved.append(name)
                continue
            source = _source(sentence)
            is_exposure = code in exposure_codes
            record = {"id": f"{'e' if is_exposure else 'm'}{len(exposures if is_exposure else meds) + 1}",
                      "type": "exposure" if is_exposure else "medication", "name": code,
                      "label": name, "start": start, "source": source,
                      "reliability": 0.95 if source in ("pharmacy", "ehr") else 0.7}
            (exposures if is_exposure else meds).append(record)
    return {"medications": meds, "exposures": exposures, "unresolved": unresolved,
            "sentences": sentences}
