"""Tests for system/dark/light theme palettes, preference persistence, and top-right switcher UI."""

from __future__ import annotations

import json
from pathlib import Path
import re
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from app.backend import ImproverResponse
from app.theme import (
    DARK_PALETTE,
    LIGHT_PALETTE,
    THEMES,
    apply_theme,
    build_palette_variables,
    normalize_theme_mode,
)
from app.ui_prefs import load_theme_pref, save_theme_pref

_APP_PATH = str(Path(__file__).resolve().parent.parent / "app" / "main.py")
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _relative_luminance(hex_color: str) -> float:
    """Compute WCAG 2.1 relative luminance for a #RRGGBB hex color."""
    cleaned = hex_color.lstrip("#")
    channels = [int(cleaned[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    linear = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
        for c in channels
    ]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast_ratio(fg: str, bg: str) -> float:
    """Compute WCAG 2.1 contrast ratio between two #RRGGBB colors."""
    lum1 = _relative_luminance(fg)
    lum2 = _relative_luminance(bg)
    lighter, darker = max(lum1, lum2), min(lum1, lum2)
    return (lighter + 0.05) / (darker + 0.05)


def test_both_palettes_valid_hex_and_wcag_aa_contrast() -> None:
    """Both dark and light palettes have valid hex values and >= 4.5:1 text contrast."""
    assert set(THEMES.keys()) == {"dark", "light"}
    for mode, palette in THEMES.items():
        for name, value in palette.items():
            assert _HEX_RE.match(value), f"{mode}.{name}={value!r} invalid hex"

        pairs = [
            ("text on bg", palette["text"], palette["bg"]),
            ("text on sidebar", palette["text"], palette["sidebar"]),
            ("text on surface", palette["text"], palette["surface"]),
            ("text on surface_hover", palette["text"], palette["surface_hover"]),
            ("muted on bg", palette["muted"], palette["bg"]),
            ("muted on sidebar", palette["muted"], palette["sidebar"]),
            ("muted on surface", palette["muted"], palette["surface"]),
            ("muted on surface_hover", palette["muted"], palette["surface_hover"]),
            ("on_accent on accent", palette["on_accent"], palette["accent"]),
            ("on_accent on accent_hover", palette["on_accent"], palette["accent_hover"]),
            ("on_accent on accent_pressed", palette["on_accent"], palette["accent_pressed"]),
            ("accent on bg", palette["accent"], palette["bg"]),
            ("accent on surface", palette["accent"], palette["surface"]),
            ("success on bg", palette["success"], palette["bg"]),
            ("warning on bg", palette["warning"], palette["bg"]),
            ("error on bg", palette["error"], palette["bg"]),
        ]
        for label, fg, bg in pairs:
            ratio = _contrast_ratio(fg, bg)
            assert ratio >= 4.5, f"{mode} {label} contrast {ratio:.2f}:1 < 4.5:1"


def test_invalid_mode_fallback_and_system_css_from_single_source() -> None:
    """Invalid mode falls back to system; system CSS emits light base + dark media block."""
    assert normalize_theme_mode("system") == "system"
    assert normalize_theme_mode("light") == "light"
    assert normalize_theme_mode("DARK") == "dark"
    assert normalize_theme_mode("sepia") == "system"
    assert normalize_theme_mode(None) == "system"

    captured: list[str] = []
    with patch("streamlit.markdown", side_effect=lambda body, **kw: captured.append(body)):
        resolved = apply_theme("unknown-mode")
    assert resolved == "system"
    assert len(captured) == 1

    css_text = captured[0]
    assert "color-scheme: light dark;" in css_text
    assert "@media (prefers-color-scheme: dark)" in css_text
    assert build_palette_variables("light") in css_text
    assert build_palette_variables("dark") in css_text
    assert LIGHT_PALETTE["bg"] in css_text
    assert DARK_PALETTE["bg"] in css_text

    # Component CSS section after /* Component CSS */ must contain zero hard-coded hex values
    component_css = css_text.split("/* Component CSS */", 1)[1]
    assert not re.search(r"#[0-9A-Fa-f]{3,6}", component_css)
    for var_name in (
        "--bg:",
        "--sidebar:",
        "--surface:",
        "--surface-hover:",
        "--border:",
        "--text:",
        "--muted:",
        "--accent:",
        "--accent-hover:",
        "--accent-pressed:",
        "--on-accent:",
        "--success:",
        "--warning:",
        "--error:",
    ):
        assert var_name in css_text


def test_prefs_roundtrip_and_corrupt_recovery(tmp_path: Path) -> None:
    """Theme prefs roundtrip all three modes, support legacy 'dark', and recover cleanly."""
    prefs_file = tmp_path / "prefs.json"
    assert load_theme_pref(path=prefs_file) == "system"

    for mode in ("system", "dark", "light"):
        assert save_theme_pref(mode, path=prefs_file) == mode
        assert json.loads(prefs_file.read_text(encoding="utf-8")) == {"theme": mode}
        assert load_theme_pref(path=prefs_file) == mode
    assert list(tmp_path.glob("*.tmp")) == []

    # Legacy file containing "dark" still loads cleanly
    prefs_file.write_text('{"theme": "dark"}\n', encoding="utf-8")
    assert load_theme_pref(path=prefs_file) == "dark"

    # Corrupt/invalid contents fall back to system without crashing
    prefs_file.write_text("{corrupt", encoding="utf-8")
    assert load_theme_pref(path=prefs_file) == "system"

    prefs_file.write_text(json.dumps({"theme": "neon"}), encoding="utf-8")
    assert load_theme_pref(path=prefs_file) == "system"


def test_theme_switcher_keeps_chat_state_and_makes_zero_backend_calls(tmp_path: Path) -> None:
    """Switching system/dark/light preserves chat, model, repo URL, and never calls backend."""
    chats_file = tmp_path / "chats.json"
    prefs_file = tmp_path / "prefs.json"
    calls: list[str] = []

    def fake_run_improver(
        request: str,
        lang: str = "en",
        *,
        thinking: bool = False,
        web_search: bool = False,
        personality: str = "",
        extra_constraints: str = "",
        reply_structure: str = "",
        uploads: object = None,
        repo_url: str | None = None,
        model: str = "tuned",
    ) -> ImproverResponse:
        calls.append(request)
        return ImproverResponse(
            stream=iter([f"Improved: {request}"]),
            sources=[],
            warnings=[],
            model_id="piai-tuned",
            lang=lang,
        )

    with (
        patch("app.history_store.DEFAULT_CHATS_FILE", chats_file),
        patch("app.ui_prefs.DEFAULT_PREFS_FILE", prefs_file),
        patch("app.backend.run_improver", side_effect=fake_run_improver),
    ):
        at = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        assert not at.exception
        assert at.session_state["ui_theme_mode"] == "system"

        # Old bottom-left toggle is completely gone; new 3-option pill exists
        with pytest.raises(KeyError):
            at.get_by_key("ui_theme_toggle")
        switcher = at.get_by_key("ui_theme_mode")
        assert switcher is not None
        assert len(switcher.options) == 3

        # Configure sidebar + create a chat message
        at.sidebar.text_input(key="sidebar_repo_url").set_value("https://github.com/acme/repo").run()
        at.button(key="example_card_0").click().run()
        assert len(calls) == 1
        saved_messages = list(at.session_state["messages"])
        saved_chat_id = at.session_state["active_chat_id"]

        # Switch through light -> dark -> system: zero backend calls, state preserved
        for next_mode in ("light", "dark", "system"):
            at.get_by_key("ui_theme_mode").set_value(next_mode).run()
            assert not at.exception
            assert len(calls) == 1
            assert at.session_state["ui_theme_mode"] == next_mode
            assert at.session_state["messages"] == saved_messages
            assert at.session_state["active_chat_id"] == saved_chat_id
            assert at.sidebar.text_input(key="sidebar_repo_url").value == "https://github.com/acme/repo"
            assert load_theme_pref(path=prefs_file) == next_mode

        # Fresh session loads persisted pref on first render
        save_theme_pref("light", path=prefs_file)
        at_fresh = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        assert not at_fresh.exception
        assert at_fresh.session_state["ui_theme_mode"] == "light"
        assert at_fresh.get_by_key("ui_theme_mode").value == "light"
