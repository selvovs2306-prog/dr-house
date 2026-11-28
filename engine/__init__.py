"""Dr. House — детерминированный движок рассуждений (без LLM и сети).
Dr. House — deterministic reasoning engine (no LLM, no network).

Публичное API для роли C — см. docs/ENGINE_API.md.
Public API for role C — see docs/ENGINE_API.md.
"""

from engine.diagnose import diagnose
from engine.loader import (ValidationError, load_case, load_kb, prepare_case, public_case,
                           reveal_hidden)
from engine.vocab import (known_codes, known_diseases, known_exposures, unknown_codes,
                          unknown_exposures)

__all__ = [
    "diagnose",
    "ValidationError", "load_case", "load_kb", "prepare_case", "public_case", "reveal_hidden",
    "known_codes", "known_diseases", "known_exposures", "unknown_codes", "unknown_exposures",
]
