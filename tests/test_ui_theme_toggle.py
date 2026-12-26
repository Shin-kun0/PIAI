"""Tests for Phase 3 light/dark theme palettes, preference persistence, and toggle UI."""

from __future__ import annotations

import json
from pathlib import Path
import re
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app.backend import ImproverResponse
from app.theme import (
    DARK_PALETTE,
    LIGHT_PALETTE,
    THEMES,
    apply_theme,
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


def test_invalid_mode_fallback_and_no_hardcoded_component_colors() -> None:
    """Invalid mode falls back to dark; component CSS uses CSS vars rather than hex literals."""
    assert normalize_theme_mode("light") == "light"
    assert normalize_theme_mode("DARK") == "dark"
    assert normalize_theme_mode("sepia") == "dark"
    assert normalize_theme_mode(None) == "dark"

    captured: list[str] = []
    with patch("streamlit.markdown", side_effect=lambda body, **kw: captured.append(body)):
        resolved = apply_theme("unknown-mode")
    assert resolved == "dark"
    assert len(captured) == 1

    css_text = captured[0]
    assert "color-scheme: dark;" in css_text
    # Split off the :root variable block and verify component rules contain no hex colors
    after_root = css_text.split("}", 1)[1]
    assert not re.search(r"#[0-9A-Fa-f]{3,6}", after_root)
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
    """Theme prefs save atomically, reload cleanly, and recover from corrupt files."""
    prefs_file = tmp_path / "prefs.json"
    assert load_theme_pref(path=prefs_file) == "dark"

    assert save_theme_pref("light", path=prefs_file) == "light"
    assert json.loads(prefs_file.read_text(encoding="utf-8")) == {"theme": "light"}
    assert load_theme_pref(path=prefs_file) == "light"
    assert list(tmp_path.glob("*.tmp")) == []

    # Invalid/corrupt contents fall back to dark without crashing
    prefs_file.write_text("{corrupt", encoding="utf-8")
    assert load_theme_pref(path=prefs_file) == "dark"

    prefs_file.write_text(json.dumps({"theme": "neon"}), encoding="utf-8")
    assert load_theme_pref(path=prefs_file) == "dark"


def test_theme_toggle_keeps_chat_state_and_makes_zero_backend_calls(tmp_path: Path) -> None:
    """Toggling dark/light preserves messages, model, language, repo URL, and never calls backend."""
    chats_file = tmp_path / "chats.json"
    prefs_file = tmp_path / "prefs.json"
    calls: list[str] = []

    def fake_run_improver(
        request: str,
        lang: str = "en",
        model: str = "base",
        uploads: object = None,
        repo_url: str | None = None,
    ) -> ImproverResponse:
        calls.append(request)
        return ImproverResponse(
            stream=iter([f"Improved: {request}"]),
            sources=[],
            model_id=model,
            lang=lang,
        )

    with (
        patch("app.history_store.DEFAULT_CHATS_FILE", chats_file),
        patch("app.ui_prefs.DEFAULT_PREFS_FILE", prefs_file),
        patch("app.backend.run_improver", side_effect=fake_run_improver),
    ):
        at = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        assert not at.exception
        assert at.session_state["ui_theme_mode"] == "dark"

        # Configure sidebar + create a chat message
        at.sidebar.selectbox(key="sidebar_language").select("tr").run()
        at.sidebar.radio(key="sidebar_model").set_value("tuned").run()
        at.sidebar.text_input(key="sidebar_repo_url").set_value("https://github.com/acme/repo").run()
        at.button(key="example_card_0").click().run()
        assert len(calls) == 1
        saved_messages = list(at.session_state["messages"])
        saved_chat_id = at.session_state["active_chat_id"]

        # Switch to light mode -> zero backend calls, state preserved, pref persisted
        at.get_by_key("ui_theme_toggle").set_value("light").run()
        assert not at.exception
        assert len(calls) == 1
        assert at.session_state["ui_theme_mode"] == "light"
        assert at.session_state["messages"] == saved_messages
        assert at.session_state["active_chat_id"] == saved_chat_id
        assert at.sidebar.selectbox(key="sidebar_language").value == "tr"
        assert at.sidebar.radio(key="sidebar_model").value == "tuned"
        assert at.sidebar.text_input(key="sidebar_repo_url").value == "https://github.com/acme/repo"
        assert load_theme_pref(path=prefs_file) == "light"

        # Switch back to dark mode -> still zero extra backend calls
        at.get_by_key("ui_theme_toggle").set_value("dark").run()
        assert not at.exception
        assert len(calls) == 1
        assert at.session_state["ui_theme_mode"] == "dark"
        assert at.session_state["messages"] == saved_messages
        assert load_theme_pref(path=prefs_file) == "dark"

        # Fresh session loads persisted pref on first render
        save_theme_pref("light", path=prefs_file)
        at_fresh = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        assert not at_fresh.exception
        assert at_fresh.session_state["ui_theme_mode"] == "light"
        assert at_fresh.get_by_key("ui_theme_toggle").value == "light"
