"""Dr. House — детерминированный движок рассуждений (без LLM и сети).
Dr. House — deterministic reasoning engine (no LLM, no network).

Принципы работы — см. docs/FEATURES.md, примеры ответа — docs/examples/.
How it works — see docs/FEATURES.md, example outputs — docs/examples/.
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
