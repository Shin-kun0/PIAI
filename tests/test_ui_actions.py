"""Tests for Phase 2 result actions (code copy, downloads, Compare, caption, Regenerate)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
import streamlit as st

from app.backend import ImproverResponse
from app.chat_composer import ComposerResult
from app.history_store import save_chat
from app.main import _build_download_payload

_APP_PATH = str(Path(__file__).resolve().parent.parent / "app" / "main.py")


def test_result_actions_compare_downloads_and_regenerate(tmp_path: Path) -> None:
    """Assistant replies render code, UTF-8 downloads, Compare columns, caption, and last-only Regenerate."""
    chats_file = tmp_path / "chats.json"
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
        idx = len(calls) + 1
        calls.append(
            {
                "request": request,
                "lang": lang,
                "thinking": thinking,
                "web_search": web_search,
            }
        )
        return ImproverResponse(
            stream=iter([f"Improved v{idx} ({model}/{lang}): {request} — café 🚀"]),
            sources=[],
            warnings=[],
            model_id="piai-tuned",
            lang=lang,
        )

    composer_queue: list[ComposerResult] = []
    composer_state = {"thinking": False, "web_search": False}

    def fake_composer(**kwargs: object) -> ComposerResult:
        if composer_queue:
            return composer_queue.pop(0)
        return ComposerResult(
            thinking=composer_state["thinking"],
            web_search=composer_state["web_search"],
            submitted=False,
        )

    with (
        patch("app.history_store.DEFAULT_CHATS_FILE", chats_file),
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
        patch.object(st, "download_button", wraps=st.download_button) as spy_dl,
    ):
        at = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        assert not at.exception

        # First turn via example card
        at.button(key="example_card_0").click().run()
        assert not at.exception
        assert len(calls) == 1

        # Second turn via unified chat composer
        composer_queue.append(ComposerResult(text="second prompt", submitted=True))
        at.run()
        assert not at.exception
        assert len(calls) == 2

        # Two user + two assistant messages -> indices 0, 1 (first assistant), 2, 3 (last assistant)
        assert len(at.session_state["messages"]) == 4

        # Generated prompt is shown ONCE in the separate Generated Prompt panel (latest turn selected)
        code_blocks = list(at.code)
        assert len(code_blocks) == 1
        assert code_blocks[0].language == "markdown"
        assert "Improved v2" in code_blocks[0].value
        # Chat shows short reply, NOT the full generated prompt duplicated in markdown
        assert not any("Improved v2" in m.value for m in at.markdown)
        assert any("Generated Prompt" in m.value for m in at.markdown)

        # Download buttons exist for the selected prompt in the panel with exact UTF-8 payloads
        downloads = list(at.get("download_button"))
        assert len(downloads) == 2
        md_last = at.get_by_key("download_md_3")
        txt_last = at.get_by_key("download_txt_3")
        assert md_last is not None and txt_last is not None
        assert md_last.proto.url
        assert txt_last.proto.url
        dl_calls = {c.kwargs["key"]: c.kwargs for c in spy_dl.call_args_list}
        assert dl_calls["download_md_3"]["file_name"].startswith("piai_prompt_")
        assert dl_calls["download_md_3"]["file_name"].endswith(".md")
        assert dl_calls["download_txt_3"]["file_name"].startswith("piai_prompt_")
        assert dl_calls["download_txt_3"]["file_name"].endswith(".txt")
        assert dl_calls["download_md_3"]["data"] == (
            "Improved v2 (tuned/en): second prompt — café 🚀".encode("utf-8")
        )
        assert dl_calls["download_txt_3"]["data"] == dl_calls["download_md_3"]["data"]
        payload_bytes, payload_name = _build_download_payload("café 🚀", "20261221_120000", "md")
        assert payload_name == "piai_prompt_20261221_120000.md"
        assert payload_bytes == "café 🚀".encode("utf-8")

        # Switching to the earlier assistant turn via "View prompt" updates the separate panel
        at.button(key="view_prompt_1").click().run()
        assert not at.exception
        assert len(at.code) == 1
        assert "Improved v1" in at.code[0].value
        assert [b.key for b in at.button if b.key and b.key.startswith("regenerate_btn_")] == []

        # Switch back to the latest turn (index 3)
        at.button(key="view_prompt_3").click().run()
        assert not at.exception
        assert len(at.code) == 1
        assert "Improved v2" in at.code[0].value

        # Compare toggle renders two columns (Original vs Improved)
        at.toggle(key="compare_toggle_3").set_value(True).run()
        assert not at.exception
        captions = [c.value for c in at.caption]
        assert "Original" in captions
        assert "Improved" in captions
        assert any("Original" in c and "Improved" in c for c in ["".join(captions)])
        assert any("second prompt" in m.value for m in at.markdown)

        # Info caption includes known model, language, and response time
        assert any(
            "Model:" in c and "Language:" in c and "Response time:" in c
            for c in captions
        )

        # Regenerate exists ONLY on the last assistant message (index 3), NOT on index 1
        regen_keys = [
            btn.key for btn in at.button if btn.key and btn.key.startswith("regenerate_btn_")
        ]
        assert regen_keys == ["regenerate_btn_3"]

        # Toggle Thinking on via composer state, then click Regenerate -> replaces ONLY last assistant answer
        composer_state["thinking"] = True
        at.run()
        calls_before_regen = len(calls)

        at.button(key="regenerate_btn_3").click().run()
        assert not at.exception
        assert len(calls) == calls_before_regen + 1
        assert calls[-1] == {
            "request": "second prompt",
            "lang": "en",
            "thinking": True,
            "web_search": False,
        }

        # First assistant answer (idx 1) is unchanged; last assistant answer (idx 3) is replaced
        assert "Improved v1" in at.session_state["messages"][1]["content"]
        assert "Improved v3 (tuned/en): second prompt" in at.session_state["messages"][3]["content"]

        # Subsequent rerun must NOT re-trigger Regenerate
        at.run()
        assert not at.exception
        assert len(calls) == calls_before_regen + 1


def test_reloaded_saved_chat_has_working_actions_and_known_metadata_only(tmp_path: Path) -> None:
    """Reloaded chats render copy/downloads/Compare/Regenerate and omit unknown response time."""
    chats_file = tmp_path / "chats.json"
    save_chat(
        {
            "id": "saved-1",
            "model": "tuned",
            "language": "tr",
            "messages": [
                {"role": "user", "content": "saved user prompt"},
                {"role": "assistant", "content": "saved improved prompt — Türkçe"},
            ],
        },
        path=chats_file,
    )

    sidebar_actions: list[dict[str, str]] = [{"type": "select", "id": "saved-1"}]

    def fake_sidebar_chats(*args: object, **kwargs: object) -> dict[str, str] | None:
        return sidebar_actions.pop(0) if sidebar_actions else None

    with (
        patch("app.history_store.DEFAULT_CHATS_FILE", chats_file),
        patch("app.sidebar_chats.render_sidebar_chats", side_effect=fake_sidebar_chats),
    ):
        at = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        assert not at.exception

        assert len(at.code) == 1
        assert at.code[0].value == "saved improved prompt — Türkçe"
        assert at.get_by_key("download_md_1") is not None
        assert at.get_by_key("download_txt_1") is not None
        assert at.toggle(key="compare_toggle_1") is not None
        assert at.button(key="regenerate_btn_1") is not None

        # Known model & language shown; unknown response time omitted
        info_captions = [c.value for c in at.caption if "Model:" in c.value]
        assert len(info_captions) == 1
        assert "Language: Türkçe" in info_captions[0]
        assert "Response time:" not in info_captions[0]
