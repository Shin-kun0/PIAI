"""Persistent UI preferences store (theme + prompt settings) for Prompt Improver (PIAI).

Pure Python module (no Streamlit dependency). Stores theme and prompt settings
in `prefs.json` using atomic file writes and falls back safely on missing/corrupt files.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile

DEFAULT_THEME = "system"
VALID_THEMES = ("system", "dark", "light")

DEFAULT_PROMPT_SETTINGS: dict[str, str] = {
    "personality": "",
    "extra_constraints": "",
    "reply_structure": "",
}

DEFAULT_PREFS_DIR = Path(__file__).resolve().parent / ".ui_prefs"
DEFAULT_PREFS_FILE = DEFAULT_PREFS_DIR / "prefs.json"


def _resolve_prefs_path(path: Path | None) -> Path:
    """Resolve target prefs.json path."""
    return Path(path) if path is not None else DEFAULT_PREFS_FILE


def _read_prefs_dict(path: Path | None = None) -> dict[str, object]:
    """Read raw prefs.json dict safely, returning {} on missing/corrupt files."""
    target = _resolve_prefs_path(path)
    if not target.exists():
        return {}
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}


def _write_prefs_dict(payload: dict[str, object], path: Path | None = None) -> None:
    """Atomically write prefs.json."""
    target = _resolve_prefs_path(path)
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
            json.dump(payload, handle, ensure_ascii=False, indent=2)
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


def normalize_theme(theme: object) -> str:
    """Normalize a theme value to 'system', 'dark', or 'light' (defaulting to 'system')."""
    if isinstance(theme, str):
        cleaned = theme.strip().lower()
        if cleaned in VALID_THEMES:
            return cleaned
    return DEFAULT_THEME


def load_theme_pref(path: Path | None = None) -> str:
    """Load saved theme preference ('system'|'dark'|'light'), defaulting to 'system'."""
    data = _read_prefs_dict(path)
    value = data.get("theme")
    if isinstance(value, str) and value.strip().lower() in VALID_THEMES:
        return value.strip().lower()
    return DEFAULT_THEME


def save_theme_pref(theme: str, path: Path | None = None) -> str:
    """Atomically persist {'theme': 'system'|'dark'|'light'} while preserving other prefs."""
    normalized = normalize_theme(theme)
    data = _read_prefs_dict(path)
    data["theme"] = normalized
    _write_prefs_dict(data, path)
    return normalized


def load_prompt_settings(path: Path | None = None) -> dict[str, str]:
    """Load saved personality, extra_constraints, and reply_structure settings."""
    data = _read_prefs_dict(path)
    raw = data.get("prompt_settings")
    if not isinstance(raw, dict):
        return dict(DEFAULT_PROMPT_SETTINGS)
    return {
        "personality": str(raw.get("personality") or "").strip(),
        "extra_constraints": str(raw.get("extra_constraints") or "").strip(),
        "reply_structure": str(raw.get("reply_structure") or "").strip(),
    }


def save_prompt_settings(
    *,
    personality: str = "",
    extra_constraints: str = "",
    reply_structure: str = "",
    path: Path | None = None,
) -> dict[str, str]:
    """Atomically persist prompt settings while preserving theme preference."""
    cleaned = {
        "personality": str(personality or "").strip(),
        "extra_constraints": str(extra_constraints or "").strip(),
        "reply_structure": str(reply_structure or "").strip(),
    }
    data = _read_prefs_dict(path)
    data["prompt_settings"] = cleaned
    _write_prefs_dict(data, path)
    return cleaned


def reset_prompt_settings(path: Path | None = None) -> dict[str, str]:
    """Reset personality, extra_constraints, and reply_structure to defaults."""
    return save_prompt_settings(
        personality="",
        extra_constraints="",
        reply_structure="",
        path=path,
    )
