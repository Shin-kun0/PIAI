"""Tests for single tuned model, unified + menu composer (Hugeicons), source links, warnings, and mic."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app.backend import (
    DEFAULT_MODEL,
    DEFAULT_MODEL_ID,
    ImproverResponse,
    run_improver,
)
from app.chat_composer import (
    AI_BRAIN_01_SVG,
    AI_BRAIN_03_SVG,
    INTERNET_SVG,
    NO_INTERNET_SVG,
    ComposerResult,
    _COMPOSER_HTML,
    _COMPOSER_JS,
    speech_locale_for_lang,
)
from app.history_store import load_chats
from src.types import ImprovedPrompt

_APP_PATH = str(Path(__file__).resolve().parent.parent / "app" / "main.py")


def test_backend_bridge_calls_real_lead_core_with_config_and_uploads() -> None:
    """run_improver passes thinking, web_search, repo_url, uploads, and .env model to improve_prompt."""
    import base64

    captured: dict[str, object] = {}

    def fake_improve_prompt(
        request: str,
        lang: str,
        uploads: list[str] | None = None,
        repo_url: str | None = None,
        model: str = "base",
        *,
        thinking: bool = False,
        web_search: bool = False,
    ) -> ImprovedPrompt:
        captured.update(
            {
                "request": request,
                "lang": lang,
                "uploads": uploads,
                "repo_url": repo_url,
                "model": model,
                "thinking": thinking,
                "web_search": web_search,
            }
        )
        return ImprovedPrompt(
            role="Senior Python Engineer",
            context="Debugging an API 500 error.",
            task="Diagnose and fix the failing endpoint.",
            constraints=["Preserve API contract"],
            output_format="Markdown checklist",
            acceptance_criteria=["All tests pass"],
            assumptions=["FastAPI backend"],
            evidence={
                "D1": "guide.pdf (p.2) — Check server logs first",
                "API1": "github:acme/api — FastAPI service",
            },
            limitations=["Sample backend limitation warning"],
            sources=[
                {"title": "acme/api", "url": "https://github.com/acme/api"},
                {"title": "FastAPI 500 Guide", "url": "https://example.com/fastapi-500"},
            ],
            warnings=["Sample backend limitation warning"],
        )

    txt_b64 = base64.b64encode(b"Endpoint /health returns 500 on timeout.").decode("ascii")
    with patch("app.backend.improve_prompt", side_effect=fake_improve_prompt):
        resp = run_improver(
            request="fix my api 500 error",
            lang="en",
            thinking=True,
            web_search=True,
            uploads=[{"name": "notes.txt", "content_b64": txt_b64}],
            repo_url="https://github.com/acme/api",
        )
        content = "".join(resp.stream)

    assert captured["model"] == DEFAULT_MODEL == "piai-v2"
    assert captured["thinking"] is True
    assert captured["web_search"] is True
    assert captured["uploads"] == ["notes.txt"]
    assert "Endpoint /health returns 500 on timeout." in str(captured["request"])
    assert resp.model_id == DEFAULT_MODEL_ID == "piai-v2"
    assert "## Role" in content
    assert "Senior Python Engineer" in content

    # Sources include real GitHub + web links from result.sources and non-URL D1 citation
    assert any(s["url"] == "https://github.com/acme/api" for s in resp.sources)
    assert any(s["url"] == "https://example.com/fastapi-500" for s in resp.sources)
    assert any(s["title"].startswith("D1:") for s in resp.sources)

    # Warnings come directly from backend (zero mock warnings)
    assert resp.warnings == ["Sample backend limitation warning"]


def test_ui_composer_toggles_sources_links_warnings_and_no_model_selector(logged_in_session) -> None:
    """UI has no model selector, Thinking/Web search default off, renders source links & warnings."""
    from app.accounts_db import get_user_chat, list_user_chats

    calls: list[dict[str, object]] = []
    composer_queue: list[ComposerResult] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        if composer_queue:
            return composer_queue.pop(0)
        return ComposerResult(
            thinking=bool(kwargs.get("thinking", False)),
            web_search=bool(kwargs.get("web_search", False)),
            submitted=False,
        )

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
            }
        )
        return ImproverResponse(
            stream=iter(["## Role\nPrompt Engineer\n\n## Task\nRefine the prompt."]),
            sources=[
                {"title": "Prompt Guide", "url": "https://example.com/guide"},
                {"title": "D1: local.pdf", "url": ""},
            ],
            warnings=["Backend notice: web search mocked."],
            model_id="piai-tuned",
            lang=lang,
        )

    with (
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
    ):
        at = logged_in_session.open_app()
        assert not at.exception

        # No model selector radio in sidebar
        assert len(at.sidebar.radio) == 0

        # Thinking and Web search default off
        assert at.session_state["toggle_thinking"] is False
        assert at.session_state["toggle_web_search"] is False

        # Submit prompt via unified composer with both toggles enabled and an attached file
        composer_queue.append(
            ComposerResult(
                text="improve this prompt",
                files=["spec.pdf"],
                thinking=True,
                web_search=True,
                submitted=True,
            )
        )
        at.run()
        assert not at.exception

        assert len(calls) == 1
        assert calls[0]["thinking"] is True
        assert calls[0]["web_search"] is True
        assert calls[0]["uploads"] == ["spec.pdf"]

        # Chat bubble is clean (no warnings or sources in chat); opening top-right details modal shows them
        assert not any("Backend notice: web search mocked." in w.value for w in at.warning)
        at.button(key="nav_prompt_button").click().run()
        assert not at.exception
        assert any("[Prompt Guide](https://example.com/guide)" in m.value for m in at.markdown)
        assert any("D1: local.pdf" in m.value for m in at.markdown)
        assert any("Backend notice: web search mocked." in w.value for w in at.warning)

        # Persisted in SQLite chat history for logged-in user
        saved = list_user_chats(logged_in_session.user_id, db_path=logged_in_session.db_path)
        assert len(saved) == 1
        full_chat = get_user_chat(
            logged_in_session.user_id,
            saved[0]["id"],
            db_path=logged_in_session.db_path,
        )
        assert full_chat is not None
        assistant_saved = full_chat["messages"][1]
        assert assistant_saved["sources"][0]["url"] == "https://example.com/guide"
        assert assistant_saved["warnings"] == ["Backend notice: web search mocked."]


def test_composer_hugeicons_and_mic_layout_contracts() -> None:
    """Composer embeds all 4 Hugeicons SVGs, places mic left of send, and maps en/tr speech locales."""
    assert speech_locale_for_lang("en") == "en-US"
    assert speech_locale_for_lang("tr") == "tr-TR"
    assert speech_locale_for_lang("tr-TR") == "tr-TR"
    assert speech_locale_for_lang(None) == "en-US"

    # All 4 official Hugeicons SVGs are present in the composer
    assert NO_INTERNET_SVG in _COMPOSER_HTML
    assert INTERNET_SVG in _COMPOSER_HTML
    assert AI_BRAIN_01_SVG in _COMPOSER_HTML
    assert AI_BRAIN_03_SVG in _COMPOSER_HTML

    # Mic button is inside the composer toolbar directly to the left of the send button
    mic_pos = _COMPOSER_HTML.index('id="mic-btn"')
    send_pos = _COMPOSER_HTML.index('id="send-btn"')
    assert mic_pos < send_pos

    # Mic hides when unsupported, uses continuous+interim, checks secure context & permissions, logs errors, shows UI error
    assert "SpeechRecognition" in _COMPOSER_JS
    assert "is-hidden" in _COMPOSER_JS
    assert "speechSynthesis" not in _COMPOSER_JS
    assert "recognition.continuous = true" in _COMPOSER_JS
    assert "recognition.interimResults = true" in _COMPOSER_JS
    assert "window.isSecureContext" in _COMPOSER_JS
    assert "getUserMedia" in _COMPOSER_JS
    assert "console.error" in _COMPOSER_JS
    assert 'id="mic-error"' in _COMPOSER_HTML


def test_settings_page_sends_personality_constraints_structure_and_resets(logged_in_session) -> None:
    """Settings page persists personality, extra_constraints, reply_structure, sends them, and resets."""
    from app.accounts_db import load_user_settings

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
        model: str = "piai-v2",
    ) -> ImproverResponse:
        calls.append(
            {
                "request": request,
                "personality": personality,
                "extra_constraints": extra_constraints,
                "reply_structure": reply_structure,
            }
        )
        return ImproverResponse(
            stream=iter(["## Role\nArchitect\n\n## Task\nDeliver concise plan."]),
            sources=[],
            warnings=[],
            model_id="piai-v2",
            lang=lang,
        )

    with patch("app.backend.run_improver", side_effect=fake_run_improver):
        at = logged_in_session.open_app()
        assert not at.exception

        # Open Account & Settings page from single top-right Account icon (no separate Settings icon)
        assert not any(b.key == "nav_settings_button" for b in at.button)
        at.button(key="nav_account_button").click().run()
        assert not at.exception
        assert at.session_state["active_page"] == "account"

        # Fill Personality, Constraints, Reply structure
        at.text_area(key="setting_personality").set_value("Direct senior architect").run()
        at.text_area(key="setting_extra_constraints").set_value("Under 200 words; no jargon").run()
        at.text_area(key="setting_reply_structure").set_value("Summary then numbered steps").run()
        assert not at.exception

        saved = load_user_settings(logged_in_session.user_id, db_path=logged_in_session.db_path)
        assert saved == {
            "personality": "Direct senior architect",
            "extra_constraints": "Under 200 words; no jargon",
            "reply_structure": "Summary then numbered steps",
        }

        # Go back to chat and submit an example card -> settings sent to backend
        at.button(key="settings_back_button").click().run()
        assert not at.exception
        at.button(key="example_card_0").click().run()
        assert not at.exception
        assert len(calls) == 1
        assert calls[0]["personality"] == "Direct senior architect"
        assert calls[0]["extra_constraints"] == "Under 200 words; no jargon"
        assert calls[0]["reply_structure"] == "Summary then numbered steps"

        # Open Account & Settings and click Reset -> clears all 3 fields and persists reset
        at.button(key="nav_account_button").click().run()
        at.button(key="settings_reset_button").click().run()
        assert not at.exception
        assert at.text_area(key="setting_personality").value == ""
        assert at.text_area(key="setting_extra_constraints").value == ""
        assert at.text_area(key="setting_reply_structure").value == ""
        assert load_user_settings(logged_in_session.user_id, db_path=logged_in_session.db_path) == {
            "personality": "",
            "extra_constraints": "",
            "reply_structure": "",
        }


def test_welcome_copy_disclaimer_and_claude_sidebar_contracts(logged_in_session) -> None:
    """Welcome title is simplified, subtitle removed, disclaimer shown under input, and right-click menu exists."""
    from app.sidebar_chats import _CHATS_HTML, _CHATS_JS

    at = logged_in_session.open_app()
    assert not at.exception

    all_md = "\n".join(m.value for m in at.markdown)
    assert "Improve your prompt" in all_md
    assert "What prompt would you like to improve" not in all_md
    assert 'class="pi-welcome-sub"' not in all_md
    assert "Share a rough task or draft below" not in all_md
    assert "This model was designed for a university project. It could be not as accurate as you expect." in all_md

    # Right-click context menu has Pin, Rename, Delete with Confirm/Cancel confirmation
    assert 'id="ctx-pin"' in _CHATS_HTML
    assert 'id="ctx-rename"' in _CHATS_HTML
    assert 'id="ctx-delete"' in _CHATS_HTML
    assert "oncontextmenu" in _CHATS_JS
    assert "Delete chat?" in _CHATS_JS


def test_piai_branding_chase_loader_and_dot_grid_contracts(logged_in_session) -> None:
    """User-visible branding is PIAI, 3-dots loader uses pure CSS, dot-grid is singleton + non-blocking."""
    from app.dot_grid import _DOT_GRID_JS
    from app.main import LOADING_DOTS_HTML

    at = logged_in_session.open_app()
    assert not at.exception
    all_md = "\n".join(m.value for m in at.markdown)
    assert "Prompt Improver" not in all_md
    assert 'content: "PIAI"' in all_md
    assert "pi-sidebar-brand" not in all_md.split("</style>", 1)[-1]

    # 3-dots loader renders 3 dots + reduced motion CSS
    assert "pi-dots-loader" in LOADING_DOTS_HTML
    assert LOADING_DOTS_HTML.count("<span></span>") == 3
    assert "@keyframes piDotBounce" in all_md
    assert "prefers-reduced-motion: reduce" in all_md

    # Dot grid is singleton across reruns, non-blocking, theme-aware, and respects reduced motion
    assert "window.__piaiDotGrid" in _DOT_GRID_JS
    assert 'pointerEvents: "none"' in _DOT_GRID_JS
    assert "prefers-reduced-motion: reduce" in _DOT_GRID_JS
    assert "getComputedStyle(document.documentElement)" in _DOT_GRID_JS
