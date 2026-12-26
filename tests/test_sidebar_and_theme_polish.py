"""Tests for sidebar chat list polish, search/sort, share export, and theme transitions."""

from __future__ import annotations

from app import sidebar_chats


def test_sidebar_chats_has_bullet_dot_in_css_and_js() -> None:
    """Every chat row in both Pinned and Chats renders a theme-colored bullet dot."""
    assert ".pi-chat-dot" in sidebar_chats._CHATS_CSS
    assert "pi-chat-dot" in sidebar_chats._CHATS_JS
    assert "var(--st-text-color" in sidebar_chats._CHATS_CSS
    assert "var(--st-primary-color" in sidebar_chats._CHATS_CSS


def test_sidebar_chats_has_collapsible_pinned_and_chats_sections() -> None:
    """Pinned and Chats sections are collapsible with aria-expanded and chevron rotation."""
    assert ".pi-section-toggle" in sidebar_chats._CHATS_CSS
    assert 'aria-expanded="false"' in sidebar_chats._CHATS_CSS
    assert 'label: "Pinned"' in sidebar_chats._CHATS_JS
    assert 'label: "Chats"' in sidebar_chats._CHATS_JS
    assert "state.collapsed" in sidebar_chats._CHATS_JS


def test_sidebar_chats_has_search_and_newest_oldest_sort() -> None:
    """Sidebar chat list includes name search input and Newest/Oldest sort toggle."""
    assert 'id="chats-search"' in sidebar_chats._CHATS_HTML
    assert 'id="chats-sort"' in sidebar_chats._CHATS_HTML
    assert "sortOrder" in sidebar_chats._CHATS_JS
    assert "No matching chats." in sidebar_chats._CHATS_JS


def test_share_chat_markdown_export_includes_prompts_and_excludes_tokens() -> None:
    """Share export outputs user turns and generated prompts in Markdown with no tokens."""
    from app.main import _build_chat_share_markdown

    messages = [
        {"role": "user", "content": "Write a FastAPI health check", "token": "ghp_secret123"},
        {
            "role": "assistant",
            "content": "## Role\nBackend Engineer\n## Task\nAdd /health",
            "is_greeting": False,
            "session_token": "sess_secret456",
        },
    ]
    md_bytes, filename = _build_chat_share_markdown(messages, title="FastAPI Health", stamp="20260101_000000")
    md_text = md_bytes.decode("utf-8")
    assert filename == "piai_chat_20260101_000000.md"
    assert "# FastAPI Health" in md_text
    assert "## User" in md_text
    assert "Write a FastAPI health check" in md_text
    assert "## PIAI — Generated Prompt" in md_text
    assert "## Role\nBackend Engineer" in md_text
    assert "ghp_secret123" not in md_text
    assert "sess_secret456" not in md_text


def test_theme_has_smooth_transition_and_reduced_motion_override() -> None:
    """Theme CSS defines smooth light/dark transitions and disables them for reduced motion."""
    from unittest.mock import patch
    from app import theme

    captured: list[str] = []
    with patch.object(theme.st, "markdown", side_effect=lambda s, **_k: captured.append(str(s))):
        theme.apply_theme("dark")
    css = "\n".join(captured)
    assert "--theme-transition:" in css
    assert "prefers-reduced-motion: reduce" in css
    assert "transition: none !important;" in css


def test_theme_enforces_readable_text_on_modals_menus_popovers_tabs_and_tables() -> None:
    """Dialogs, menus, popovers, tooltips, tabs, and markdown tables enforce theme text contrast."""
    from unittest.mock import patch
    from app import theme

    for mode in ("light", "dark"):
        captured: list[str] = []
        with patch.object(theme.st, "markdown", side_effect=lambda s, **_k: captured.append(str(s))):
            theme.apply_theme(mode)
        css = "\n".join(captured)
        assert '[data-testid="stDialog"] [role="dialog"] button[aria-label="Close"]' in css
        assert '[data-testid="stPopoverBody"]' in css
        assert '[role="menu"] [role="menuitem"]' in css
        assert '[data-testid="stTabs"] button' in css
        assert '[data-testid="stMarkdownContainer"] table' in css





