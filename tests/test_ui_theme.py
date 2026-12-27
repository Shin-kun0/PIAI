"""Tests for the cool-dark lavender theme system and welcome-screen UI interactions."""

from __future__ import annotations

from pathlib import Path
import re
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app.backend import ImproverResponse
from app.theme import (
    ACCENT,
    ACCENT_HOVER,
    ACCENT_PRESSED,
    BACKGROUND,
    ERROR,
    MUTED_TEXT,
    PALETTE,
    SIDEBAR,
    SUCCESS,
    SURFACE,
    SURFACE_HOVER,
    TEXT,
    TEXT_ON_ACCENT,
    WARNING,
)

_APP_PATH = str(Path(__file__).resolve().parent.parent / "app" / "main.py")
_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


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


def test_palette_values_are_valid_hex_colors() -> None:
    """Every color constant in app.theme.PALETTE is a valid 6-digit lavender-theme hex string."""
    assert PALETTE
    assert BACKGROUND == "#151420"
    assert SIDEBAR == "#1B1A28"
    assert SURFACE == "#232234"
    assert ACCENT == "#B9A7F7"
    assert TEXT == "#F1EFF8"
    for name, value in PALETTE.items():
        assert isinstance(value, str), f"{name} must be a string"
        assert _HEX_COLOR_RE.match(value), f"{name} ({value!r}) is not a valid #RRGGBB hex color"


def test_palette_wcag_aa_contrast_ratios() -> None:
    """All foreground/background pairs meet WCAG AA contrast thresholds."""
    body_pairs = [
        ("text on background", TEXT, BACKGROUND),
        ("text on sidebar", TEXT, SIDEBAR),
        ("text on surface", TEXT, SURFACE),
        ("text on surface_hover", TEXT, SURFACE_HOVER),
        ("muted_text on background", MUTED_TEXT, BACKGROUND),
        ("muted_text on sidebar", MUTED_TEXT, SIDEBAR),
        ("muted_text on surface", MUTED_TEXT, SURFACE),
        ("muted_text on surface_hover", MUTED_TEXT, SURFACE_HOVER),
        ("text_on_accent on accent", TEXT_ON_ACCENT, ACCENT),
        ("text_on_accent on accent_hover", TEXT_ON_ACCENT, ACCENT_HOVER),
        ("text_on_accent on accent_pressed", TEXT_ON_ACCENT, ACCENT_PRESSED),
        ("accent on background", ACCENT, BACKGROUND),
        ("accent on surface", ACCENT, SURFACE),
        ("success on background", SUCCESS, BACKGROUND),
        ("warning on background", WARNING, BACKGROUND),
        ("error on background", ERROR, BACKGROUND),
    ]
    for label, fg, bg in body_pairs:
        ratio = _contrast_ratio(fg, bg)
        assert ratio >= 4.5, f"{label} contrast {ratio:.2f}:1 is below 4.5:1"


def test_app_welcome_cards_submit_once_and_reset_on_new_chat(logged_in_session) -> None:
    """App loads cleanly, shows 4 example cards, submits once on click, and resets on New chat."""
    calls: list[dict[str, object]] = []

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
        calls.append(
            {
                "request": request,
                "lang": lang,
                "thinking": thinking,
                "web_search": web_search,
                "uploads": uploads,
                "repo_url": repo_url,
            }
        )
        return ImproverResponse(
            stream=iter(["**Role**\nStoryteller\n\n", "**Task**\nWrite a vivid dragon story."]),
            sources=[],
            warnings=[],
            model_id="piai-tuned",
            lang=lang,
        )

    with patch("app.backend.run_improver", side_effect=fake_run_improver):
        at = logged_in_session.open_app()
        assert not at.exception

        # Sidebar has no Model radio and no Language selectbox; Thinking & Web search default off
        assert len(at.sidebar.selectbox) == 0
        assert len(at.sidebar.radio) == 0
        assert at.session_state["toggle_thinking"] is False
        assert at.session_state["toggle_web_search"] is False
        assert at.get_by_key("ui_theme_mode") is not None

        # All 4 example cards appear on empty chat
        for idx in range(4):
            card_btn = at.button(key=f"example_card_{idx}")
            assert card_btn is not None

        # Clicking an example card sends exactly one message and removes the empty state
        at.button(key="example_card_0").click().run()
        assert not at.exception
        assert len(calls) == 1
        assert calls[0]["request"] == "write me a story about a dragon"
        assert len(at.session_state["messages"]) == 2
        assert at.session_state["messages"][0]["role"] == "user"
        assert at.session_state["messages"][1]["role"] == "assistant"

        # Empty-state cards are gone after submission
        remaining_card_keys = [
            btn.key for btn in at.button if btn.key and btn.key.startswith("example_card_")
        ]
        assert remaining_card_keys == []

        # An ordinary rerun must not re-trigger the example prompt
        at.run()
        assert not at.exception
        assert len(calls) == 1

        # Clicking "New chat" clears messages and brings the empty state back
        at.button(key="new_chat_button").click().run()
        assert not at.exception
        assert at.session_state["messages"] == []
        restored_card_keys = [
            btn.key for btn in at.button if btn.key and btn.key.startswith("example_card_")
        ]
        assert restored_card_keys == [f"example_card_{idx}" for idx in range(4)]


def test_light_mode_enforces_dark_text_and_whatsapp_alignment() -> None:
    """Light mode uses dark high-contrast text on light surfaces and WhatsApp-style left/right chat alignment."""
    from unittest.mock import patch
    from app.theme import LIGHT_PALETTE, apply_theme

    # Dark text on light background & surface
    assert LIGHT_PALETTE["text"] == "#1E1B2E"
    assert LIGHT_PALETTE["bg"] == "#F8F6FD"
    assert LIGHT_PALETTE["surface"] == "#FFFFFF"

    captured_css: list[str] = []
    with patch("app.theme.st.markdown", side_effect=lambda html, **_kw: captured_css.append(html)):
        apply_theme("light")

    css = "\n".join(captured_css)
    assert "color: var(--text) !important;" in css
    assert "margin-left: auto !important;" in css
    assert "margin-right: auto !important;" in css
    assert "max-width: 78% !important;" in css
