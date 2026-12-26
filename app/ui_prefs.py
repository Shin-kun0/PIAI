"""Persistent UI theme preference store for Prompt Improver (PIAI).

Pure Python module (no Streamlit dependency). Stores {"theme": "system"|"dark"|"light"}
using atomic file writes and falls back safely to 'system' on missing/corrupt files.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile

DEFAULT_THEME = "system"
VALID_THEMES = ("system", "dark", "light")

DEFAULT_PREFS_DIR = Path(__file__).resolve().parent / ".ui_prefs"
DEFAULT_PREFS_FILE = DEFAULT_PREFS_DIR / "prefs.json"


def _resolve_prefs_path(path: Path | None) -> Path:
    """Resolve target prefs.json path."""
    return Path(path) if path is not None else DEFAULT_PREFS_FILE


def normalize_theme(theme: object) -> str:
    """Normalize a theme value to 'system', 'dark', or 'light' (defaulting to 'system')."""
    if isinstance(theme, str):
        cleaned = theme.strip().lower()
        if cleaned in VALID_THEMES:
            return cleaned
    return DEFAULT_THEME


def load_theme_pref(path: Path | None = None) -> str:
    """Load saved theme preference ('system'|'dark'|'light'), defaulting to 'system'."""
    target = _resolve_prefs_path(path)
    if not target.exists():
        return DEFAULT_THEME

    try:
        raw = target.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return DEFAULT_THEME

    if not isinstance(data, dict):
        return DEFAULT_THEME
    value = data.get("theme")
    if isinstance(value, str) and value.strip().lower() in VALID_THEMES:
        return value.strip().lower()
    return DEFAULT_THEME


def save_theme_pref(theme: str, path: Path | None = None) -> str:
    """Atomically persist {'theme': 'system'|'dark'|'light'} and return normalized mode."""
    target = _resolve_prefs_path(path)
    normalized = normalize_theme(theme)
    target.parent.mkdir(parents=True, exist_ok=True)

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=".prefs_",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            json.dump({"theme": normalized}, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
        tmp_path = None
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass

    return normalized
