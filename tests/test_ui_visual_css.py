"""Static CSS and AppTest verification for selectbox fix, lavender palettes, and contrast."""

from __future__ import annotations

from pathlib import Path
import re
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app.backend import ImproverResponse
from app.theme import THEMES, apply_theme
from app.ui_prefs import save_theme_pref

_REPO_ROOT = Path(__file__).resolve().parent.parent
_APP_PATH = str(_REPO_ROOT / "app" / "main.py")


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
        '[data-testid="stSelectbox"] [role="group"]',
        '[data-testid="stSelectboxVirtualDropdown"]',
        '[data-baseweb="popover"]',
        '[role="listbox"]',
        '[role="option"]',
        'label[data-testid="stRadioOption"]',
        '[data-testid="stButtonGroup"] button[data-variant="segmented_control"]',
        '.st-key-pi_theme_switcher',
        '[data-testid="stAppDeployButton"]',
        '[data-testid="stChatInput"] > div',
        '[data-testid="stChatInput"] > div:focus-within',
        '[data-testid="stChatInputTextArea"]',
        '[data-testid="stChatInputFileUploadButton"] button',
        '[class*="st-key-example_card_"] button',
        "--accent-soft:",
        "--border-strong:",
        "--popover-shadow:",
    ]
    for selector in required_selectors:
        assert selector in css, f"Missing expected selector/var: {selector}"

    # No hard-coded hex or rgba colors in component rules outside :root
    after_root = css.split("}", 1)[1]
    assert not re.search(r"#[0-9A-Fa-f]{3,6}", after_root)
    assert "rgba(" not in after_root


def test_selectbox_single_border_and_opaque_popover_rules() -> None:
    """Selectbox inner elements disable border/outline/box-shadow and popover uses opaque var(--surface)."""
    for mode in ("dark", "light"):
        css = _capture_css(mode)

        outer_match = re.search(
            r'^\s*\[data-testid="stSelectbox"\] \[role="group"\][^{]*\{([^}]+)\}',
            css,
            flags=re.MULTILINE,
        )
        assert outer_match is not None
        outer_block = outer_match.group(1)
        assert "border: 1px solid var(--border)" in outer_block
        assert "outline: none" in outer_block
        assert "box-shadow: none" in outer_block

        inner_match = re.search(
            r'^\s*\[data-testid="stSelectbox"\] \[role="group"\] > div,[^{]*\{([^}]+)\}',
            css,
            flags=re.MULTILINE,
        )
        assert inner_match is not None
        inner_block = inner_match.group(1)
        assert "background-color: transparent" in inner_block
        assert "border: none" in inner_block
        assert "outline: none" in inner_block
        assert "box-shadow: none" in inner_block

        popover_match = re.search(
            r'^\s*\[data-testid="stSelectboxVirtualDropdown"\],[^{]*\{([^}]+)\}',
            css,
            flags=re.MULTILINE,
        )
        assert popover_match is not None
        popover_block = popover_match.group(1)
        assert "background-color: var(--surface)" in popover_block
        assert "margin-top: 6px" in popover_block
        assert "box-shadow: var(--popover-shadow)" in popover_block
        assert "overflow: hidden" in popover_block

        selected_match = re.search(
            r'^\s*\[role="option"\]\[aria-selected="true"\],[^{]*\{([^}]+)\}',
            css,
            flags=re.MULTILINE,
        )
        assert selected_match is not None
        selected_block = selected_match.group(1)
        assert "background-color: var(--accent-soft)" in selected_block
        assert "border-left: 3px solid var(--accent)" in selected_block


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


def test_chat_input_attach_button_is_plain_plus_and_removed_rules_absent() -> None:
    """Attach button is frameless with a CSS ::before gradient plus, chips themed, no hex."""
    for mode in ("system", "dark", "light"):
        css = _capture_css(mode)
        match = re.search(
            r'^\s*\[data-testid="stChatInputFileUploadButton"\],[^{]*\{([^}]+)\}',
            css,
            flags=re.MULTILINE,
        )
        assert match is not None
        block = match.group(1)
        assert "border: none" in block
        assert "background: transparent" in block
        assert "background-color: transparent" in block
        assert "box-shadow: none" in block
        assert "outline: none" in block

        before_match = re.search(
            r'\[data-testid="stChatInputFileUploadButton"\] button::before\s*\{([^}]+)\}',
            css,
        )
        assert before_match is not None
        before_block = before_match.group(1)
        assert "linear-gradient(currentColor, currentColor)" in before_block
        assert "background-size: 16px 2px, 2px 16px" in before_block

        assert '[data-testid="stChatInput"] [data-testid="stFileChip"]' in css
        assert ".pi-input-hint" not in css
        assert ".pi-pill-dot--lang" not in css

        component_css = css.split("/* Component CSS */", 1)[1]
        assert not re.search(r"#[0-9A-Fa-f]{3,6}", component_css)


def test_no_coral_or_orange_remains_in_app_or_streamlit_config() -> None:
    """No leftover coral/orange hexes or color names exist in app/ or .streamlit/."""
    forbidden = (
        "#E8704F",
        "#F08467",
        "#CF5D3E",
        "#BF4524",
        "#A93C1E",
        "#923319",
        "#1A0F0B",
        "#171614",
        "#1E1C1A",
        "#25221F",
        "#2E2A27",
        "#3A3633",
        "#4A4541",
        "#F2EEE8",
        "#A8A29A",
        "#D97757",
        "coral",
        "orange",
        "232,112,79",
        "232, 112, 79",
    )
    for folder in (_REPO_ROOT / "app", _REPO_ROOT / ".streamlit"):
        for path in sorted(folder.rglob("*")):
            if path.is_file() and path.suffix in (".py", ".toml"):
                text_lower = path.read_text(encoding="utf-8").lower()
                for token in forbidden:
                    assert token.lower() not in text_lower, (
                        f"Leftover token {token!r} found in {path}"
                    )


def test_lavender_palette_contrast_ratios_pass_wcag_aa_in_both_themes() -> None:
    """All required WCAG AA text and UI contrast thresholds pass in both palettes."""
    assert THEMES["dark"]["accent"] == "#B9A7F7"
    assert THEMES["light"]["accent"] == "#6B4FD8"

    for mode, p in THEMES.items():
        text_pairs = [
            ("text / bg", p["text"], p["bg"]),
            ("text / sidebar", p["text"], p["sidebar"]),
            ("text / surface", p["text"], p["surface"]),
            ("text / accent_soft", p["text"], p["accent_soft"]),
            ("muted / bg", p["muted"], p["bg"]),
            ("muted / sidebar", p["muted"], p["sidebar"]),
            ("muted / surface", p["muted"], p["surface"]),
            ("on_accent / accent", p["on_accent"], p["accent"]),
            ("on_accent / accent_hover", p["on_accent"], p["accent_hover"]),
            ("on_accent / accent_pressed", p["on_accent"], p["accent_pressed"]),
            ("success / bg", p["success"], p["bg"]),
            ("warning / bg", p["warning"], p["bg"]),
            ("error / bg", p["error"], p["bg"]),
        ]
        for label, fg, bg in text_pairs:
            ratio = _contrast_ratio(fg, bg)
            assert ratio >= 4.5, f"{mode} {label}: {ratio:.2f}:1 < 4.5:1"

        ui_pairs = [
            ("accent / bg", p["accent"], p["bg"]),
            ("accent / surface", p["accent"], p["surface"]),
        ]
        for label, fg, bg in ui_pairs:
            ratio = _contrast_ratio(fg, bg)
            assert ratio >= 3.0, f"{mode} {label}: {ratio:.2f}:1 < 3.0:1"


def test_apptest_loads_in_both_themes_and_example_cards_submit_once(tmp_path: Path) -> None:
    """App loads cleanly in system/dark/light modes, and clicking an example card calls backend once."""
    chats_file = tmp_path / "chats.json"
    prefs_file = tmp_path / "prefs.json"

    for mode in ("system", "dark", "light"):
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


def test_hugeicons_brand_icon_markup_stylesheet_and_vendored_assets(tmp_path: Path) -> None:
    """Verify vendored Hugeicons assets, single stylesheet injection, CSS vars, and AppTest markup."""
    hugeicons_dir = _REPO_ROOT / "app" / "static" / "hugeicons"
    css_file = hugeicons_dir / "hgi-stroke-rounded.css"
    woff2_file = hugeicons_dir / "hgi-stroke-rounded.woff2"
    assert css_file.is_file(), "Vendored hgi-stroke-rounded.css missing"
    assert woff2_file.is_file(), "Vendored hgi-stroke-rounded.woff2 missing"
    assert 0 < css_file.stat().st_size < 1_000_000
    assert 0 < woff2_file.stat().st_size < 1_000_000

    vendored_css = css_file.read_text(encoding="utf-8")
    assert 'url("/app/static/hugeicons/hgi-stroke-rounded.woff2")' in vendored_css
    assert ".hgi-ai-innovation-01:before" in vendored_css

    config_toml = (_REPO_ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert "[server]" in config_toml
    assert "enableStaticServing = true" in config_toml

    link_tag = '<link rel="stylesheet" href="/app/static/hugeicons/hgi-stroke-rounded.css" />'
    for mode in ("system", "dark", "light"):
        css = _capture_css(mode)
        assert css.count(link_tag) == 1
        assert ".pi-sidebar-brand-icon" in css
        assert ".pi-welcome-mark" in css
        assert 'content: "\\2726";' in css
        component_css = css.split("/* Component CSS */", 1)[1]
        assert "color: var(--accent);" in component_css
        assert not re.search(r"#[0-9A-Fa-f]{3,6}", component_css)

    chats_file = tmp_path / "chats.json"
    prefs_file = tmp_path / "prefs.json"
    with (
        patch("app.history_store.DEFAULT_CHATS_FILE", chats_file),
        patch("app.ui_prefs.DEFAULT_PREFS_FILE", prefs_file),
    ):
        at = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        assert not at.exception

        expected_icon = '<i class="hgi hgi-stroke hgi-rounded hgi-ai-innovation-01"></i>'
        sidebar_md = "\n".join(m.value for m in at.sidebar.markdown)
        main_md = "\n".join(m.value for m in at.markdown)

        assert (
            f'<span class="pi-sidebar-brand-icon" aria-hidden="true">{expected_icon}</span>'
            in sidebar_md
        )
        assert f'<div class="pi-welcome-mark" aria-hidden="true">{expected_icon}</div>' in main_md
        assert main_md.count(link_tag) == 1

