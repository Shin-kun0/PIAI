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


