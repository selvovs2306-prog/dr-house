"""Общие фикстуры для тестов. / Shared test fixtures."""

from pathlib import Path

import pytest

from engine.loader import load_case, load_kb

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def kb():
    """Замороженный справочник для unit-тестов (не зависит от правок A в kb/).
    Frozen KB for unit tests (independent of role A's edits in kb/).
    """
    return load_kb(ROOT / "tests" / "fixtures" / "kb")


@pytest.fixture
def real_kb():
    """Настоящий справочник от A — для приёмочных демо-тестов.
    Role A's real KB — for the acceptance demo tests.
    """
    return load_kb(ROOT / "kb")


@pytest.fixture
def atropine_case():
    """Эталонный пациент без аптечных данных. / Reference case without pharmacy data."""
    return load_case(ROOT / "cases" / "atropine_01.json")
