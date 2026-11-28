"""Словарь справочника: какие коды, болезни и воздействия движок знает.
KB vocabulary: which codes, diseases and exposures the engine knows.

Нужно C: передать списки LLM («выбирай только из этого») и поймать опечатки.
For role C: give the lists to the LLM ("pick only from these") and catch typos.
"""

from engine.conflicts import DENIAL_CODE
from engine.findings import base_code

# Коды, которые движок понимает сам, без справочника. / Codes the engine knows natively.
ENGINE_CODES = (DENIAL_CODE,)


def known_diseases(kb):
    """Все болезни справочника, по алфавиту. / All KB diseases, sorted."""
    return sorted(kb["diseases"])


def known_exposures(kb):
    """Все лекарства и воздействия справочника, по алфавиту. / All KB drugs and exposures, sorted."""
    return sorted(kb["drugs"])


def known_codes(kb):
    """Все коды находок, которые встречаются в справочнике, по алфавиту.
    All finding codes used anywhere in the KB, sorted.

    Префикс normal_ снимается: "normal_hba1c" → "hba1c" (нормальный результат
    передаётся флагом "normal": true).
    The normal_ prefix is stripped: "normal_hba1c" → "hba1c" (a normal result is
    passed with the "normal": true flag).
    """
    codes = set(ENGINE_CODES)
    for entry in kb["diseases"].values():
        for code in entry["typical"] + entry["against"] + entry["confirm"]:
            codes.add(base_code({"code": code}))
    return sorted(codes)


def unknown_codes(case, kb):
    """Коды находок пациента, которых нет в справочнике (вероятно, опечатка или синоним).
    The case's finding codes missing from the KB (likely a typo or a synonym).

    Такие находки движок не сможет ни объяснить, ни учесть против болезни.
    The engine can neither explain such findings nor count them against a disease.
    """
    known = set(known_codes(kb))
    seen, out = set(), []
    for f in case.get("findings", []) + [
            h for h in case.get("hidden_findings", []) if "code" in h]:
        code = base_code(f)
        if code and code not in known and code not in seen:
            seen.add(code)
            out.append(code)
    return out


def unknown_exposures(case, kb):
    """Лекарства / воздействия пациента, которых нет в drugs.json.
    The case's medications / exposures missing from drugs.json.
    """
    known = set(kb["drugs"])
    records = case.get("medications", []) + case.get("exposures", []) + [
        h for h in case.get("hidden_findings", []) if h.get("type") in ("medication", "exposure")]
    out = []
    for r in records:
        name = r.get("name")
        if name and name not in known and name not in out:
            out.append(name)
    return out
