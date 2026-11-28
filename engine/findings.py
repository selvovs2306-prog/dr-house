"""Находки: что считать отклонением, онсет, надёжность источников.
Findings: what counts as abnormal, onset, source reliability.
"""

from datetime import date

# Типы находок, которые являются отклонениями и требуют объяснения.
# Finding types that are abnormalities and need an explanation.
ABNORMAL_TYPES = frozenset({"symptom", "sign", "lab"})
NORMAL_PREFIX = "normal_"


def is_normal(finding):
    """Нормальный результат: флаг "normal": true или код вида "normal_hba1c".
    Normal result: "normal": true flag or a code like "normal_hba1c".
    """
    return bool(finding.get("normal")) or finding.get("code", "").startswith(NORMAL_PREFIX)


def is_absent(finding):
    """Признак проверен и его НЕТ: "present": false («нет потливости»).
    The sign was checked and is ABSENT: "present": false ("no sweating").
    """
    return finding.get("present") is False


def base_code(finding):
    """Код без префикса normal_: "normal_hba1c" → "hba1c".
    Code without the normal_ prefix: "normal_hba1c" → "hba1c".
    """
    code = finding.get("code", "")
    return code[len(NORMAL_PREFIX):] if code.startswith(NORMAL_PREFIX) else code


def is_abnormal(finding):
    """Отклонение ли это (симптом/признак/анализ не в норме)?
    Is this an abnormality (symptom/sign/lab out of range)?

    Нормальный результат — не отклонение. / A normal result is not an abnormality.
    """
    return (finding.get("type") in ABNORMAL_TYPES and not is_normal(finding)
            and not is_absent(finding))


def abnormal_findings(findings):
    """Отфильтровать отклонения, порядок сохраняется. / Filter abnormalities, keeping order."""
    return [f for f in findings if is_abnormal(f)]


def onset_date(case):
    """Дата начала симптомов. / Symptom onset date."""
    return date.fromisoformat(case["symptom_onset"])


def effective_reliability(finding, source_multipliers):
    """Надёжность с учётом штрафов источнику (после противоречий).
    Reliability adjusted by per-source penalties (after conflicts).
    """
    mult = source_multipliers.get(finding.get("source"), 1.0)
    return float(finding.get("reliability", 1.0)) * mult


def observed_codes(findings):
    """Множество уже наблюдавшихся кодов. / Set of already observed codes."""
    codes = set()
    for f in findings:
        if "code" in f:
            codes |= {f["code"], base_code(f)}
    return codes


def describe(finding):
    """Короткое описание находки для evidence_chain: код и значение.
    Short finding label for evidence_chain: code and value.
    """
    label = finding["code"]
    if is_absent(finding):
        return f"no {label}"
    if "value" in finding:
        label += f" {finding['value']}{finding.get('unit', '')}"
    if finding.get("normal") and not label.startswith(NORMAL_PREFIX):
        label += " (normal)"
    return label
