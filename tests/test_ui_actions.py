"""Tests for Phase 2 result actions (code copy, downloads, Compare, caption, Regenerate)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
import streamlit as st

from app.accounts_db import save_user_chat
from app.backend import ImproverResponse
from app.chat_composer import ComposerResult
from app.main import _build_download_payload

_APP_PATH = str(Path(__file__).resolve().parent.parent / "app" / "main.py")


def test_result_actions_compare_downloads_and_regenerate(logged_in_session) -> None:
    """Assistant replies render code, UTF-8 downloads, Compare columns, caption, and last-only Regenerate."""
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
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
        patch.object(st, "download_button", wraps=st.download_button) as spy_dl,
    ):
        at = logged_in_session.open_app()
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

        # Chat area renders ONLY the actual response (no redirect text, no code block, no view_prompt buttons)
        assert len(at.code) == 0
        assert any("Improved v2" in m.value for m in at.markdown)
        assert not any("Your improved prompt is ready" in m.value for m in at.markdown)
        assert not any(b.key and b.key.startswith("view_prompt_") for b in at.button)

        # Open the Generated Prompt panel via the header icon button just left of the account icon
        nav_keys = [b.key for b in at.button if b.key in ("nav_prompt_button", "nav_account_button")]
        assert nav_keys == ["nav_prompt_button", "nav_account_button"]
        at.button(key="nav_prompt_button").click().run()
        assert not at.exception

        # Latest generated prompt is shown ONCE in the header panel as an editable text area
        editors = [ta for ta in at.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]
        assert len(editors) == 1
        assert "Improved v2" in editors[0].value

        # Download buttons exist for the selected prompt in the panel (plus sidebar Share chat .md)
        downloads = [d for d in at.get("download_button") if d.key and d.key.startswith("download_")]
        assert len(downloads) == 2
        assert at.get_by_key("share_chat_md_button") is not None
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

        # Compare toggle and Regenerate button are removed from the Generated Prompt panel
        compare_keys = [t.key for t in at.toggle if t.key and t.key.startswith("compare_toggle_")]
        regen_keys = [b.key for b in at.button if b.key and b.key.startswith("regenerate_btn_")]
        assert compare_keys == []
        assert regen_keys == []

        # Info caption includes known model, language, and response time
        captions = [c.value for c in at.caption]
        assert any(
            "Model:" in c and "Language:" in c and "Response time:" in c
            for c in captions
        )

        # Editing the prompt in the text area updates the message and downloads
        edited_text = "User-edited improved prompt — custom"
        at.text_area(key=editors[0].key).set_value(edited_text).run()
        assert not at.exception
        assert at.session_state["messages"][3]["content"] == edited_text
        dl_calls_after = {c.kwargs["key"]: c.kwargs for c in spy_dl.call_args_list}
        assert dl_calls_after["download_md_3"]["data"] == edited_text.encode("utf-8")
        assert dl_calls_after["download_txt_3"]["data"] == edited_text.encode("utf-8")


def test_reloaded_saved_chat_has_working_actions_and_known_metadata_only(logged_in_session) -> None:
    """Reloaded chats render copy/downloads/Compare/Regenerate and omit unknown response time."""
    save_user_chat(
        logged_in_session.user_id,
        {
            "id": "saved-1",
            "model": "tuned",
            "language": "tr",
            "messages": [
                {"role": "user", "content": "saved user prompt"},
                {"role": "assistant", "content": "saved improved prompt — Türkçe"},
            ],
        },
        db_path=logged_in_session.db_path,
    )

    sidebar_actions: list[dict[str, str]] = [{"type": "select", "id": "saved-1"}]

    def fake_sidebar_chats(*args: object, **kwargs: object) -> dict[str, str] | None:
        return sidebar_actions.pop(0) if sidebar_actions else None

    with patch("app.sidebar_chats.render_sidebar_chats", side_effect=fake_sidebar_chats):
        at = logged_in_session.open_app()
        assert not at.exception

        # Panel is closed by default in chat area; open it via header icon
        assert len([ta for ta in at.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]) == 0
        at.button(key="nav_prompt_button").click().run()
        assert not at.exception

        editors = [ta for ta in at.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]
        assert len(editors) == 1
        assert editors[0].value == "saved improved prompt — Türkçe"
        assert at.get_by_key("download_md_1") is not None
        assert at.get_by_key("download_txt_1") is not None
        assert [t.key for t in at.toggle if t.key and t.key.startswith("compare_toggle_")] == []
        assert [b.key for b in at.button if b.key and b.key.startswith("regenerate_btn_")] == []

        # Known model & language shown; unknown response time omitted
        info_captions = [c.value for c in at.caption if "Model:" in c.value]
        assert len(info_captions) == 1
        assert "Language: Türkçe" in info_captions[0]
        assert "Response time:" not in info_captions[0]


def test_prompt_panel_empty_state_chat_switch_and_model_defaults(logged_in_session) -> None:
    """Header icon shows empty state with no prompt, updates on chat switch, and Settings shows Model defaults."""
    save_user_chat(
        logged_in_session.user_id,
        {
            "id": "chat-a",
            "model": "piai-v2",
            "language": "en",
            "messages": [
                {"role": "user", "content": "prompt a"},
                {"role": "assistant", "content": "improved a"},
            ],
        },
        db_path=logged_in_session.db_path,
    )
    save_user_chat(
        logged_in_session.user_id,
        {
            "id": "chat-b",
            "model": "piai-v2",
            "language": "tr",
            "messages": [
                {"role": "user", "content": "prompt b"},
                {"role": "assistant", "content": "improved b"},
            ],
        },
        db_path=logged_in_session.db_path,
    )

    sidebar_actions: list[dict[str, str]] = []

    def fake_sidebar_chats(*args: object, **kwargs: object) -> dict[str, str] | None:
        return sidebar_actions.pop(0) if sidebar_actions else None

    with patch("app.sidebar_chats.render_sidebar_chats", side_effect=fake_sidebar_chats):
        at = logged_in_session.open_app()
        assert not at.exception

        # Empty state when no prompt exists yet
        at.button(key="nav_prompt_button").click().run()
        assert not at.exception
        assert len([ta for ta in at.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]) == 0
        assert any("No generated prompt yet" in i.value for i in at.info)

        # Switch to chat-a -> panel closes, then re-opening shows improved a
        sidebar_actions.append({"type": "select", "id": "chat-a"})
        at.run()
        assert not at.exception
        assert at.session_state["prompt_panel_open"] is False
        at.button(key="nav_prompt_button").click().run()
        editors_a = [ta for ta in at.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]
        assert len(editors_a) == 1
        assert editors_a[0].value == "improved a"

        # Switch to chat-b -> panel closes, re-opening shows improved b
        sidebar_actions.append({"type": "select", "id": "chat-b"})
        at.run()
        assert not at.exception
        assert at.session_state["prompt_panel_open"] is False
        at.button(key="nav_prompt_button").click().run()
        editors_b = [ta for ta in at.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]
        assert len(editors_b) == 1
        assert editors_b[0].value == "improved b"

        # Open Account & Settings -> read-only Model defaults section shows real defaults
        at.button(key="nav_account_button").click().run()
        assert not at.exception
        assert any("Model defaults" in s.value for s in at.subheader)
        defaults_md = "\n".join(m.value for m in at.markdown)
        assert "piai-v2" in defaults_md
        assert "Off (False)" in defaults_md
        assert "None (empty)" in defaults_md


def test_pure_greetings_en_tr_bypass_pipeline_and_preserve_prompt_panel(logged_in_session) -> None:
    """Pure EN/TR greetings reply instantly without calling run_improver or overwriting the prompt panel."""
    from app.main import _detect_pure_greeting

    # Pure greetings match with optional punctuation
    assert _detect_pure_greeting("Hi!")[0] == "en"
    assert _detect_pure_greeting("  Good morning... ")[0] == "en"
    assert _detect_pure_greeting("Merhaba!")[0] == "tr"
    assert _detect_pure_greeting("Günaydın")[0] == "tr"
    assert _detect_pure_greeting("naber?")[0] == "tr"

    # Greeting + task, or greeting with uploads/repo_url, must NOT bypass the pipeline
    assert _detect_pure_greeting("Hi, help me write a Python script") is None
    assert _detect_pure_greeting("Merhaba, bana bir Python betiği yaz") is None
    assert _detect_pure_greeting("hi", uploads=["doc.pdf"]) is None
    assert _detect_pure_greeting("merhaba", repo_url="https://github.com/o/r") is None

    calls: list[str] = []
    composer_queue: list[ComposerResult] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        return composer_queue.pop(0) if composer_queue else ComposerResult(submitted=False)

    def fake_run_improver(request: str, lang: str = "en", **_kwargs: object) -> ImproverResponse:
        calls.append(request)
        return ImproverResponse(
            stream=iter([f"Improved: {request}"]),
            sources=[],
            warnings=[],
            model_id="piai-v2",
            lang=lang,
        )

    with (
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
    ):
        at = logged_in_session.open_app()
        assert not at.exception

        # 1. Pure EN greeting -> no backend call, instant EN reply, panel stays empty
        composer_queue.append(ComposerResult(text="Hello!", submitted=True))
        at.run()
        assert not at.exception
        assert calls == []
        assert any("What request, document, or repository" in m.value for m in at.markdown)

        # 2. Greeting + real task -> calls backend normally
        composer_queue.append(ComposerResult(text="Hi, help me write a Python script", submitted=True))
        at.run()
        assert not at.exception
        assert calls == ["Hi, help me write a Python script"]

        # 3. Pure TR greeting after a generated prompt -> no backend call, panel still has previous prompt
        composer_queue.append(ComposerResult(text="Selam!", submitted=True))
        at.run()
        assert not at.exception
        assert len(calls) == 1
        assert any("Merhaba!" in m.value for m in at.markdown)

        at.button(key="nav_prompt_button").click().run()
        editors = [ta for ta in at.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]
        assert len(editors) == 1
        assert "Improved: Hi, help me write a Python script" in editors[0].value


def test_identity_and_help_en_tr_bypass_pipeline_without_catching_real_tasks(logged_in_session) -> None:
    """EN/TR identity and help questions return a fixed PIAI intro without calling the model, while real 'help me' tasks go through."""
    from app.main import _detect_identity_or_help

    # Identity & help questions match in EN and TR (with optional punctuation or leading greeting)
    assert _detect_identity_or_help("how can you help me")[0] == "en"
    assert _detect_identity_or_help("How can you help me?")[0] == "en"
    assert _detect_identity_or_help("who are you?")[0] == "en"
    assert _detect_identity_or_help("what can you do")[0] == "en"
    assert _detect_identity_or_help("Hi, how can you help me?")[0] == "en"
    assert _detect_identity_or_help("sen kimsin?")[0] == "tr"
    assert _detect_identity_or_help("ne yapabilirsin")[0] == "tr"
    assert _detect_identity_or_help("bana nasıl yardımcı olabilirsin?")[0] == "tr"
    assert _detect_identity_or_help("Merhaba, ne yapabilirsin?")[0] == "tr"

    # Real tasks containing "help me" or Turkish equivalents must NOT be caught
    assert _detect_identity_or_help("help me write a Python script") is None
    assert _detect_identity_or_help("can you help me debug my FastAPI app?") is None
    assert _detect_identity_or_help("how can you help me build a REST API") is None
    assert _detect_identity_or_help("bana bir Python betiği yazmamda yardımcı ol") is None

    # Identity/help with uploads or repo_url must NOT bypass the pipeline
    assert _detect_identity_or_help("how can you help me", uploads=["doc.pdf"]) is None
    assert _detect_identity_or_help("who are you", repo_url="https://github.com/o/r") is None

    calls: list[str] = []
    composer_queue: list[ComposerResult] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        return composer_queue.pop(0) if composer_queue else ComposerResult(submitted=False)

    def fake_run_improver(request: str, lang: str = "en", **_kwargs: object) -> ImproverResponse:
        calls.append(request)
        return ImproverResponse(
            stream=iter([f"Improved: {request}"]),
            sources=[],
            warnings=[],
            model_id="piai-v2",
            lang=lang,
        )

    with (
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
    ):
        at = logged_in_session.open_app()
        assert not at.exception

        # 1. EN help question -> no backend call, instant EN PIAI intro
        composer_queue.append(ComposerResult(text="how can you help me", submitted=True))
        at.run()
        assert not at.exception
        assert calls == []
        assert any("I'm PIAI, a prompt-improvement assistant." in m.value for m in at.markdown)

        # 2. TR identity question -> no backend call, instant TR PIAI intro
        composer_queue.append(ComposerResult(text="sen kimsin?", submitted=True))
        at.run()
        assert not at.exception
        assert calls == []
        assert any("Ben PIAI, bir istem (prompt) geliştirme asistanıyım." in m.value for m in at.markdown)

        # 3. Real task containing "help me" -> calls backend normally and populates prompt panel
        composer_queue.append(ComposerResult(text="help me write a Python script", submitted=True))
        at.run()
        assert not at.exception
        assert calls == ["help me write a Python script"]

        at.button(key="nav_prompt_button").click().run()
        editors = [ta for ta in at.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]
        assert len(editors) == 1
        assert "Improved: help me write a Python script" in editors[0].value


def test_background_generation_survives_navigation_and_persists(logged_in_session) -> None:
    """Background generation thread survives Account navigation and persists the reply on completion."""
    import threading
    from app.accounts_db import list_user_chats

    gate = threading.Event()
    started = threading.Event()

    def slow_run_improver(request: str, lang: str = "en", **_kwargs: object) -> ImproverResponse:
        started.set()
        gate.wait(timeout=5.0)
        return ImproverResponse(
            stream=iter([f"Background improved: {request}"]),
            sources=[],
            warnings=[],
            model_id="piai-v2",
            lang=lang,
        )

    composer_queue: list[ComposerResult] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        return composer_queue.pop(0) if composer_queue else ComposerResult(submitted=False)

    with (
        patch("app.backend.run_improver", side_effect=slow_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
    ):
        at = logged_in_session.open_app()
        assert not at.exception

        # Start generation -> thread stays running beyond the 50ms grace join
        composer_queue.append(ComposerResult(text="async task", submitted=True))
        at.run()
        assert not at.exception
        assert started.wait(timeout=2.0)
        assert at.session_state["active_job_id"] is not None
        assert at.session_state["is_generating"] is True

        # Navigate to Account mid-generation -> must NOT cancel or lose the job
        at.button(key="nav_account_button").click().run()
        assert not at.exception
        assert at.session_state["active_page"] == "account"
        assert at.session_state["active_job_id"] is not None

        # Release the background worker and return to chat -> completed reply appears & persists
        gate.set()
        import time

        time.sleep(0.1)
        at.button(key="account_back_button").click().run()
        assert not at.exception
        assert at.session_state["active_job_id"] is None
        assert at.session_state["is_generating"] is False
        assert any("Background improved: async task" in m.value for m in at.markdown)
        saved = list_user_chats(logged_in_session.user_id, db_path=logged_in_session.db_path)
        assert len(saved) == 1


def test_pure_thanks_goodbyes_and_greeting_variants_bypass_pipeline(logged_in_session) -> None:
    """Pure EN/TR thanks, goodbyes, and greeting variants reply instantly without overwriting the Generated Prompt; mixed tasks go to the model."""
    from app.main import _detect_pure_greeting

    # Greeting variants
    assert _detect_pure_greeting("hii")[0] == "en"
    assert _detect_pure_greeting("hello there")[0] == "en"
    assert _detect_pure_greeting("selam")[0] == "tr"

    # Pure thanks (EN & TR)
    for msg in ("thanks", "thank you!", "thanks a lot", "ok thanks"):
        res = _detect_pure_greeting(msg)
        assert res is not None and res[0] == "en", f"Expected EN thanks match for {msg!r}"
    for msg in ("teşekkürler", "sağ ol", "Teşekkür ederim!"):
        res = _detect_pure_greeting(msg)
        assert res is not None and res[0] == "tr", f"Expected TR thanks match for {msg!r}"

    # Pure goodbyes (EN & TR)
    assert _detect_pure_greeting("bye")[0] == "en"
    assert _detect_pure_greeting("Goodbye!")[0] == "en"
    assert _detect_pure_greeting("görüşürüz")[0] == "tr"

    # Mixed messages with a real task must NOT bypass the pipeline
    assert _detect_pure_greeting("thanks, now fix the login bug") is None
    assert _detect_pure_greeting("teşekkürler, şimdi giriş hatasını düzelt") is None
    assert _detect_pure_greeting("bye, also write a Dockerfile") is None
    assert _detect_pure_greeting("thanks", uploads=["doc.pdf"]) is None
    assert _detect_pure_greeting("bye", repo_url="https://github.com/o/r") is None

    calls: list[str] = []
    composer_queue: list[ComposerResult] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        return composer_queue.pop(0) if composer_queue else ComposerResult(submitted=False)

    def fake_run_improver(request: str, lang: str = "en", **_kwargs: object) -> ImproverResponse:
        calls.append(request)
        return ImproverResponse(
            stream=iter([f"Improved: {request}"]),
            sources=[],
            warnings=[],
            model_id="piai-v2",
            lang=lang,
        )

    with (
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
    ):
        at = logged_in_session.open_app()
        assert not at.exception

        # 1. Generate a real prompt first
        composer_queue.append(ComposerResult(text="Write a REST API in FastAPI", submitted=True))
        at.run()
        assert not at.exception
        assert calls == ["Write a REST API in FastAPI"]

        # 2. Send pure thanks & goodbyes -> no model call, short fixed reply, Generated Prompt stays unchanged
        for msg in ("thanks", "thank you!", "thanks a lot", "ok thanks", "teşekkürler", "görüşürüz"):
            composer_queue.append(ComposerResult(text=msg, submitted=True))
            at.run()
            assert not at.exception

        assert calls == ["Write a REST API in FastAPI"]
        assert any("You're welcome!" in m.value for m in at.markdown)
        assert any("Rica ederim!" in m.value for m in at.markdown)
        assert any("Görüşürüz!" in m.value for m in at.markdown)

        # Verify Generated Prompt panel is still the original prompt
        at.button(key="nav_prompt_button").click().run()
        editors = [ta for ta in at.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]
        assert len(editors) == 1
        assert "Improved: Write a REST API in FastAPI" in editors[0].value

        # 3. Return to chat and send mixed thanks + task -> must call model
        at.button(key="nav_prompt_button").click().run()
        composer_queue.append(ComposerResult(text="thanks, now fix the login bug", submitted=True))
        at.run()
        assert not at.exception
        assert calls == ["Write a REST API in FastAPI", "thanks, now fix the login bug"]


def test_background_generation_blocks_duplicates_and_isolates_chat(logged_in_session) -> None:
    """Duplicate runs are blocked while generating, and switching to a new chat saves the result only to the original chat."""
    import threading
    import time
    from app.accounts_db import list_user_chats

    started = threading.Event()
    gate = threading.Event()
    calls: list[str] = []

    def slow_run_improver(request: str, lang: str = "en", **_kwargs: object) -> ImproverResponse:
        calls.append(request)
        started.set()
        gate.wait(timeout=5.0)
        return ImproverResponse(
            stream=iter([f"Isolated result: {request}"]),
            sources=[],
            warnings=[],
            model_id="piai-v2",
            lang=lang,
        )

    composer_queue: list[ComposerResult] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        return composer_queue.pop(0) if composer_queue else ComposerResult(submitted=False)

    with (
        patch("app.backend.run_improver", side_effect=slow_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
    ):
        at = logged_in_session.open_app()
        assert not at.exception

        # Start generation
        composer_queue.append(ComposerResult(text="original task", submitted=True))
        at.run()
        assert not at.exception
        assert started.wait(timeout=2.0)
        assert len(calls) == 1

        # Attempt a duplicate submission while still running -> must be blocked
        composer_queue.append(ComposerResult(text="duplicate task", submitted=True))
        at.run()
        assert not at.exception
        assert len(calls) == 1

        # Finish generation and verify persistence
        gate.set()
        time.sleep(0.1)
        at.run()
        assert not at.exception
        assert at.session_state["is_generating"] is False
        assert any("Isolated result: original task" in m.value for m in at.markdown)
        saved = list_user_chats(logged_in_session.user_id, db_path=logged_in_session.db_path)
        assert len(saved) == 1


def test_small_talk_typo_punctuation_and_task_guard(logged_in_session) -> None:
    """Small talk with typos/punctuation bypasses the model and preserves Generated Prompt; real tasks and short commands still reach the model."""
    from app.main import _detect_pure_greeting

    # EN typos, abbreviations, punctuation, and appreciative phrases
    for msg in (
        "tthanks",
        "tthanks!!",
        "thnks",
        "thnks...",
        "ty",
        "ty!",
        "thanks for the prompt",
        "Thanks for the prompt!",
        "thnks for the prompt.",
        "hellooo!",
        "goodby!",
    ):
        res = _detect_pure_greeting(msg)
        assert res is not None and res[0] == "en", f"Expected EN small-talk match for {msg!r}"

    # TR equivalents with typos, abbreviations, punctuation, and appreciative phrases
    for msg in (
        "teşekkürlerr",
        "tesekurler!",
        "tşk",
        "tsk!",
        "sağolll",
        "prompt için teşekkürler",
        "prompt için teşekkürler!",
        "istem için çok teşekkür ederim",
        "eline sağlık!",
        "merhba!",
        "gorusurz!",
    ):
        res = _detect_pure_greeting(msg)
        assert res is not None and res[0] == "tr", f"Expected TR small-talk match for {msg!r}"

    # Real tasks and short commands must NOT be caught as small talk
    for msg in (
        "thanks, now add tests",
        "thanks,now add tests",
        "fix it",
        "teşekkürler, şimdi test ekle",
        "düzelt",
    ):
        assert _detect_pure_greeting(msg) is None, f"Must NOT catch real task {msg!r}"

    calls: list[str] = []
    composer_queue: list[ComposerResult] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        return composer_queue.pop(0) if composer_queue else ComposerResult(submitted=False)

    def fake_run_improver(request: str, lang: str = "en", **_kwargs: object) -> ImproverResponse:
        calls.append(request)
        return ImproverResponse(
            stream=iter([f"Improved: {request}"]),
            sources=[],
            warnings=[],
            model_id="piai-v2",
            lang=lang,
        )

    with (
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
    ):
        at = logged_in_session.open_app()
        assert not at.exception

        # 1. Generate an initial prompt
        composer_queue.append(ComposerResult(text="Build a CLI parser in Python", submitted=True))
        at.run()
        assert not at.exception
        assert calls == ["Build a CLI parser in Python"]

        # 2. Send typo/punctuation/phrase small talk -> must NOT call model or change Generated Prompt
        for msg in ("tthanks", "thnks", "ty", "thanks for the prompt", "prompt için teşekkürler"):
            composer_queue.append(ComposerResult(text=msg, submitted=True))
            at.run()
            assert not at.exception

        assert calls == ["Build a CLI parser in Python"]

        at.button(key="nav_prompt_button").click().run()
        editors = [ta for ta in at.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]
        assert len(editors) == 1
        assert "Improved: Build a CLI parser in Python" in editors[0].value

        # 3. Return to chat and send real tasks / short commands -> must reach the model
        at.button(key="nav_prompt_button").click().run()
        for msg in ("thanks, now add tests", "fix it"):
            composer_queue.append(ComposerResult(text=msg, submitted=True))
            at.run()
            assert not at.exception

        assert calls == [
            "Build a CLI parser in Python",
            "thanks, now add tests",
            "fix it",
        ]


def test_compositional_social_small_talk_and_reply_types(logged_in_session) -> None:
    """Compositional EN/TR social phrases (greetings, thanks, goodbyes, well-wishes, praise, acks) bypass the model with type- and language-specific replies; mixed tasks still reach the model."""
    from app.main import _detect_pure_greeting

    # Small talk -> (expected_lang, expected_reply_substring)
    small_talk_cases = [
        ("thank you have a good day", "en", "Goodbye!"),
        ("thanks a lot, you're great", "en", "You're welcome!"),
        ("ok cool thanks bye", "en", "Goodbye!"),
        ("good job", "en", "Glad that helped!"),
        ("nice, that helps", "en", "Glad that helped!"),
        ("tthanks man", "en", "You're welcome!"),
        ("teşekkürler iyi günler", "tr", "Rica ederim!"),
        ("eline sağlık", "tr", "Rica ederim!"),
    ]
    for msg, expected_lang, expected_snippet in small_talk_cases:
        res = _detect_pure_greeting(msg)
        assert res is not None, f"Expected small-talk match for {msg!r}"
        assert res[0] == expected_lang, f"Expected lang {expected_lang!r} for {msg!r}, got {res[0]!r}"
        assert expected_snippet in res[1], f"Expected {expected_snippet!r} in reply for {msg!r}, got {res[1]!r}"

    # Must still reach the model
    real_task_cases = [
        "thanks, now add tests",
        "good job, but make it shorter",
        "hi, fix my login bug",
        "fix it",
        "teşekkürler, şimdi Türkçe yaz",
    ]
    for msg in real_task_cases:
        assert _detect_pure_greeting(msg) is None, f"Must NOT catch real task {msg!r}"

    calls: list[str] = []
    composer_queue: list[ComposerResult] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        return composer_queue.pop(0) if composer_queue else ComposerResult(submitted=False)

    def fake_run_improver(request: str, lang: str = "en", **_kwargs: object) -> ImproverResponse:
        calls.append(request)
        return ImproverResponse(
            stream=iter([f"Improved: {request}"]),
            sources=[],
            warnings=[],
            model_id="piai-v2",
            lang=lang,
        )

    with (
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
    ):
        at = logged_in_session.open_app()
        assert not at.exception

        # 1. Generate an initial prompt
        composer_queue.append(ComposerResult(text="Create a FastAPI healthcheck", submitted=True))
        at.run()
        assert not at.exception
        assert calls == ["Create a FastAPI healthcheck"]

        # 2. Send all compositional small-talk examples -> zero model calls, Generated Prompt unchanged
        for msg, _lang, _snippet in small_talk_cases:
            composer_queue.append(ComposerResult(text=msg, submitted=True))
            at.run()
            assert not at.exception

        assert calls == ["Create a FastAPI healthcheck"]

        at.button(key="nav_prompt_button").click().run()
        editors = [ta for ta in at.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]
        assert len(editors) == 1
        assert "Improved: Create a FastAPI healthcheck" in editors[0].value

        # 3. Return to chat and send all real-task examples -> all must reach the model
        at.button(key="nav_prompt_button").click().run()
        for msg in real_task_cases:
            composer_queue.append(ComposerResult(text=msg, submitted=True))
            at.run()
            assert not at.exception

        assert calls == ["Create a FastAPI healthcheck"] + real_task_cases


def test_chat_copy_button_renders_for_agent_responses_only(logged_in_session) -> None:
    """Each non-greeting, non-error assistant response in chat renders a Copy prompt button with the full response text."""
    composer_queue: list[ComposerResult] = []
    copied_htmls: list[str] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        return composer_queue.pop(0) if composer_queue else ComposerResult(submitted=False)

    def fake_run_improver(request: str, lang: str = "en", **_kwargs: object) -> ImproverResponse:
        return ImproverResponse(
            stream=iter(["## Role\nSQL Engineer\n\n## Task\nWrite a query"]),
            sources=[],
            warnings=[],
            model_id="piai-v2",
            lang=lang,
        )

    real_html = __import__("streamlit.components.v1", fromlist=["html"]).html

    def spy_html(html_str: str, *args: object, **kwargs: object) -> object:
        if "pi-copy-btn-" in str(html_str):
            copied_htmls.append(str(html_str))
        return real_html(html_str, *args, **kwargs)

    with (
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
        patch("streamlit.components.v1.html", side_effect=spy_html),
    ):
        at = logged_in_session.open_app()
        assert not at.exception

        # 1. Greeting -> no copy button
        composer_queue.append(ComposerResult(text="hi", submitted=True))
        at.run()
        assert not at.exception
        assert copied_htmls == []

        # 2. Real prompt -> renders Copy prompt button with full agent response
        composer_queue.append(ComposerResult(text="write a sql query", submitted=True))
        at.run()
        assert not at.exception

    assert len(copied_htmls) == 1
    assert "Copy prompt" in copied_htmls[0]
    assert "## Role\\nSQL Engineer\\n\\n## Task\\nWrite a query" in copied_htmls[0]





