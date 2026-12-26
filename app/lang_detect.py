"""Lightweight, zero-dependency language detection for Prompt Improver (PIAI).

Pure Python module (no Streamlit dependency). Detects whether a user prompt is
Turkish ('tr') or English ('en'), adapting to the keys in app.backend.LANGUAGE_OPTIONS.
"""

from __future__ import annotations

import re

from app.backend import LANGUAGE_OPTIONS

_TURKISH_CHARS = frozenset("çğıöşüÇĞİÖŞÜ")
_TURKISH_WORDS = frozenset(
    {
        "ve",
        "bir",
        "bu",
        "için",
        "ile",
        "bana",
        "yaz",
        "nasıl",
        "değil",
        "ama",
        "çok",
        "gibi",
        "mi",
        "mı",
    }
)
_WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


def _resolve_default(default: str) -> str:
    """Return a valid language key from LANGUAGE_OPTIONS."""
    if default in LANGUAGE_OPTIONS:
        return default
    if "en" in LANGUAGE_OPTIONS:
        return "en"
    if LANGUAGE_OPTIONS:
        return next(iter(LANGUAGE_OPTIONS.keys()))
    return "en"


def detect_language(text: str, default: str = "en") -> str:
    """Detect prompt language and return a valid key from LANGUAGE_OPTIONS.

    Returns 'tr' (if supported) when text contains Turkish-specific letters
    (ç ğ ı ö ş ü İ) or two or more common Turkish words; otherwise 'en'
    (or the resolved default). Never raises.
    """
    fallback = _resolve_default(default)
    try:
        if not isinstance(text, str) or not text.strip():
            return fallback

        if "tr" in LANGUAGE_OPTIONS:
            if any(ch in _TURKISH_CHARS for ch in text):
                return "tr"

            tokens = [tok.lower() for tok in _WORD_RE.findall(text)]
            turkish_hits = sum(1 for tok in tokens if tok in _TURKISH_WORDS)
            if turkish_hits >= 2:
                return "tr"

        if "en" in LANGUAGE_OPTIONS:
            return "en"
        return fallback
    except Exception:
        return fallback
