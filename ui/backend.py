"""Откуда интерфейс берёт данные: напрямую из api/store.py или по HTTP с сервера C.
Where the UI gets its data: directly from api/store.py or over HTTP from C's server.

По умолчанию — напрямую (один процесс, ничего не нужно запускать отдельно).
Default is direct (one process, nothing else to start).
Чтобы ходить на сервер / To use the server:
    $env:DR_HOUSE_API_URL = "http://127.0.0.1:8000"
"""

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api.labels import label  # noqa: E402  (нужен ROOT в sys.path / needs ROOT on sys.path)

API_URL = os.environ.get("DR_HOUSE_API_URL", "").rstrip("/")
MODE = "http" if API_URL else "direct"

__all__ = ["MODE", "API_URL", "BackendError", "label", "list_cases", "board", "add_finding",
           "reset", "parse_text", "diagnose_custom"]


class BackendError(RuntimeError):
    """Сервер недоступен или вернул ошибку. / Server unreachable or returned an error."""


def _http(method, path, body=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(f"{API_URL}{path}", data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise BackendError(f"{method} {path}: HTTP {exc.code} {exc.read().decode('utf-8')}") from exc
    except urllib.error.URLError as exc:
        raise BackendError(f"Server {API_URL} is not reachable: {exc.reason}") from exc


if MODE == "direct":
    from api import store as _store

    def list_cases():
        return _store.list_cases()

    def board(case_id):
        return _store.board(case_id)

    def add_finding(case_id, ids=None):
        return _store.add_finding(case_id, ids)

    def reset(case_id):
        return _store.reset(case_id)
else:
    def list_cases():
        return _http("GET", "/cases")

    def board(case_id):
        return _http("GET", f"/cases/{case_id}/board")

    def add_finding(case_id, ids=None):
        return _http("POST", f"/cases/{case_id}/add-finding", {"ids": ids})

    def reset(case_id):
        return _http("POST", f"/cases/{case_id}/reset")


# Text-entry adapters use the same server contract as the existing case board.
# Адаптеры текстового ввода используют существующий контракт сервера.
def parse_text(text, onset=None):
    # onset — дата начала симптомов (ISO) для лекарств. / Symptom onset (ISO) for medications.
    if MODE == "http":
        body = {"text": text} if onset is None else {"text": text, "onset": onset}
        return _http("POST", "/parse-text", body)
    return _store.parse_text(text, onset)


def diagnose_custom(case, hypotheses=None):
    if MODE == "http":
        return _http("POST", "/diagnose/custom", {"case": case, "hypotheses": hypotheses})
    try:
        return _store.diagnose_custom(case, hypotheses)
    except _store.ValidationError as exc:
        raise BackendError(str(exc)) from exc
