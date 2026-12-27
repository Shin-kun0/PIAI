"""Teacher output validator for dataset generation.

Wraps `src.safety.validator.validate_output` (7 headers, cited IDs, language match,
leaked EN/TR meta terms, bare API# IDs, and repeated adjacent words) and adds
truncation (`done_reason == 'length'`) and short-request word-count checks.
"""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.safety.validator import (
    BARE_API_ID_RE,
    LEAKED_META_TERMS,
    MALFORMED_CITE_ID_RE,
    REPEATED_WORD_RE,
    citation_metrics,
    validate_output,
)

DEFAULT_MAX_SHORT_WORDS = 250

_SHORT_REQUEST_PATTERNS = (
    "keep it short",
    "keep short",
    "short answer",
    "brief",
    "concise",
    "cok uzatma",
    "çok uzatma",
    "kisa tut",
    "kısa tut",
    "kisa olsun",
    "kısa olsun",
)


def is_short_request(text: str) -> bool:
    """Return True if the user request explicitly asks for a short/concise output."""
    lower = (text or "").lower()
    return any(pat in lower for pat in _SHORT_REQUEST_PATTERNS)


def validate_teacher_output(
    text: str,
    expected_lang: str,
    allowed_ids: set[str] | list[str] | None = None,
    *,
    seed_request: str = "",
    done_reason: str = "",
    max_short_words: int = DEFAULT_MAX_SHORT_WORDS,
) -> list[str]:
    """Validate teacher-generated output and return a list of failure reasons."""
    reasons: list[str] = []
    if not text or not text.strip():
        return ["empty_output"]

    if done_reason == "length":
        reasons.append("truncated_done_reason_length")

    reasons.extend(validate_output(text, expected_lang, allowed_ids=allowed_ids))

    word_count = len(text.split())
    if is_short_request(seed_request) and word_count >= max_short_words:
        reasons.append(f"too_long_for_short_request: {word_count} words >= {max_short_words}")

    return reasons


__all__ = [
    "BARE_API_ID_RE",
    "DEFAULT_MAX_SHORT_WORDS",
    "LEAKED_META_TERMS",
    "REPEATED_WORD_RE",
    "is_short_request",
    "validate_output",
    "validate_teacher_output",
]
