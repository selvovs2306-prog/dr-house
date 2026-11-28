"""Человеческие названия кодов из kb/labels.json (en / sk). Движок этот файл не читает.
Display names for codes from kb/labels.json (en / sk). The engine never reads this file.
"""

import json
from functools import lru_cache
from pathlib import Path

LABELS_PATH = Path(__file__).resolve().parent.parent / "kb" / "labels.json"


@lru_cache(maxsize=1)
def _labels():
    if not LABELS_PATH.exists():
        return {}
    return json.loads(LABELS_PATH.read_text(encoding="utf-8"))


def humanize(code):
    """Запасной вариант: "dry_cough" → "Dry cough". / Fallback: "dry_cough" → "Dry cough"."""
    text = str(code).replace("_", " ").strip()
    return text[:1].upper() + text[1:]


def label(code, lang="en"):
    """Название кода на языке lang; нет перевода → en → humanize(code).
    Label of a code in lang; missing → en → humanize(code).
    """
    if code is None:
        return ""
    table = _labels()
    return (table.get(lang, {}).get(code)
            or table.get("en", {}).get(code)
            or humanize(code))


def all_labels(lang="en"):
    """Весь словарь для языка (en + переводы поверх). / The whole table for a language (en + overrides)."""
    table = _labels()
    merged = dict(table.get("en", {}))
    if lang != "en":
        merged.update(table.get(lang, {}))
    return merged
