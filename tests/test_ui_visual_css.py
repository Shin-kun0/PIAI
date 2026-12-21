"""Static CSS and AppTest verification for light-mode widget fixes and example cards."""

from __future__ import annotations

from pathlib import Path
import re
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app.backend import ImproverResponse
from app.theme import THEMES, apply_theme
from app.ui_prefs import save_theme_pref

_APP_PATH = str(Path(__file__).resolve().parent.parent / "app" / "main.py")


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


def _capture_css(mode: str) -> str:
    """Capture the CSS string emitted by apply_theme(mode)."""
    captured: list[str] = []
    with patch("streamlit.markdown", side_effect=lambda body, **kw: captured.append(body)):
        resolved = apply_theme(mode)
    assert resolved == mode
    assert len(captured) == 1
    return captured[0]


def test_light_css_contains_required_widget_selectors_and_no_hardcoded_hex() -> None:
    """Light CSS defines rules for all fixed widgets using CSS variables only."""
    css = _capture_css("light")
    assert "color-scheme: light;" in css

    required_selectors = [
        '[data-testid="stSelectbox"]',
        '[data-testid="stSelectboxVirtualDropdown"]',
        '[data-baseweb="popover"]',
        '[role="listbox"]',
        '[role="option"]',
        'label[data-testid="stRadioOption"]',
        '[data-testid="stButtonGroup"] button[data-variant="segmented_control"]',
        '[data-testid="stChatInput"] > div',
        '[data-testid="stChatInput"] > div:focus-within',
        '[data-testid="stChatInputTextArea"]',
        '[class*="st-key-example_card_"] button',
    ]
    for selector in required_selectors:
        assert selector in css, f"Missing expected selector: {selector}"

    # No hard-coded hex colors in component rules outside :root
    after_root = css.split("}", 1)[1]
    assert not re.search(r"#[0-9A-Fa-f]{3,6}", after_root)


def test_chat_input_textarea_disables_outline_and_box_shadow() -> None:
    """Inner chat textarea explicitly disables outline and box-shadow to avoid double borders."""
    css = _capture_css("light")
    match = re.search(
        r'^\s*\[data-testid="stChatInput"\] textarea,[^{]*\{([^}]+)\}',
        css,
        flags=re.MULTILINE,
    )
    assert match is not None
    block = match.group(1)
    assert "outline: none" in block
    assert "box-shadow: none" in block
    assert "border: none" in block
    assert "background-color: transparent" in block


def test_widget_contrast_ratios_pass_wcag_aa_in_both_themes() -> None:
    """Control text/background pairs pass >= 4.5:1 WCAG AA in both dark and light palettes."""
    for mode, p in THEMES.items():
        text_pairs = [
            ("selectbox / text input text on surface", p["text"], p["surface"]),
            ("selectbox / text input placeholder on surface", p["muted"], p["surface"]),
            ("popover hovered/selected option text on surface_hover", p["text"], p["surface_hover"]),
            ("radio / sidebar label text on sidebar", p["text"], p["sidebar"]),
            ("inactive toggle segment text on surface", p["text"], p["surface"]),
            ("active toggle segment on_accent on accent", p["on_accent"], p["accent"]),
            ("chat assistant text on sidebar", p["text"], p["sidebar"]),
            ("chat user text on surface", p["text"], p["surface"]),
            ("example card title on surface", p["text"], p["surface"]),
            ("example card description on surface", p["muted"], p["surface"]),
        ]
        for label, fg, bg in text_pairs:
            ratio = _contrast_ratio(fg, bg)
            assert ratio >= 4.5, f"{mode} {label}: {ratio:.2f}:1 < 4.5:1"

        non_text_pairs = [
            ("popover selected accent marker on surface_hover", p["accent"], p["surface_hover"]),
            ("radio selected accent ring on surface", p["accent"], p["surface"]),
        ]
        for label, fg, bg in non_text_pairs:
            ratio = _contrast_ratio(fg, bg)
            assert ratio >= 3.0, f"{mode} {label}: {ratio:.2f}:1 < 3.0:1"


def test_apptest_loads_in_both_themes_and_example_cards_submit_once(tmp_path: Path) -> None:
    """App loads cleanly in dark and light modes, and clicking an example card calls backend once."""
    chats_file = tmp_path / "chats.json"
    prefs_file = tmp_path / "prefs.json"

    for mode in ("dark", "light"):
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
                stream=iter([f"Improved ({mode}): {request}"]),
                sources=[],
                model_id=model,
                lang=lang,
            )

        save_theme_pref(mode, path=prefs_file)
        if chats_file.exists():
            chats_file.unlink()

        with (
            patch("app.history_store.DEFAULT_CHATS_FILE", chats_file),
            patch("app.ui_prefs.DEFAULT_PREFS_FILE", prefs_file),
            patch("app.backend.run_improver", side_effect=fake_run_improver),
        ):
            at = AppTest.from_file(_APP_PATH, default_timeout=10).run()
            assert not at.exception
            assert at.session_state["ui_theme_mode"] == mode

            # All 4 example cards exist on empty chat
            for idx in range(4):
                assert at.button(key=f"example_card_{idx}") is not None

            # Clicking an example card submits exactly once
            at.button(key="example_card_1").click().run()
            assert not at.exception
            assert len(calls) == 1
            assert len(at.session_state["messages"]) == 2
