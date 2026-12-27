"""Tests for persistent local chat history and sidebar Recent chats UI."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app.backend import ImproverResponse
from app.chat_composer import ComposerResult
from app.history_store import (
    MAX_CHATS,
    MAX_MESSAGE_CHARS,
    delete_chat,
    get_chat,
    load_chats,
    make_title,
    save_chat,
)

_APP_PATH = str(Path(__file__).resolve().parent.parent / "app" / "main.py")


def test_make_title_truncates_and_handles_empty() -> None:
    """make_title keeps first 40 normalized chars and defaults empty input."""
    assert make_title("") == "Untitled chat"
    assert make_title("   \n\t  ") == "Untitled chat"
    long_text = "  Build   a   comprehensive prompt for Python API testing and docs  "
    title = make_title(long_text)
    assert len(title) == 40
    assert title == "Build a comprehensive prompt for Python "


def test_save_load_get_delete_roundtrip_and_unicode(tmp_path: Path) -> None:
    """Roundtrip preserves UTF-8 unicode, model, language, and caps content."""
    chats_file = tmp_path / "chats.json"

    # Empty messages are never saved
    assert save_chat({"model": "base", "language": "en", "messages": []}, path=chats_file) is None
    assert not chats_file.exists()

    unicode_text = "Türkçe istem geliştirme 🚀 — café naïve 日本語"
    huge_text = "x" * (MAX_MESSAGE_CHARS + 500)
    saved = save_chat(
        {
            "id": "chat-1",
            "model": "tuned",
            "language": "tr",
            "messages": [
                {"role": "user", "content": unicode_text, "secret_token": "should-not-save"},
                {"role": "assistant", "content": huge_text},
            ],
        },
        path=chats_file,
    )
    assert saved is not None
    assert saved["id"] == "chat-1"
    assert saved["model"] == "tuned"
    assert saved["language"] == "tr"
    assert len(saved["messages"][1]["content"]) == MAX_MESSAGE_CHARS
    assert "secret_token" not in saved["messages"][0]

    loaded = load_chats(path=chats_file)
    assert len(loaded) == 1
    assert loaded[0]["messages"][0]["content"] == unicode_text

    fetched = get_chat("chat-1", path=chats_file)
    assert fetched is not None
    assert fetched["title"] == make_title(unicode_text)

    assert delete_chat("chat-1", path=chats_file) is True
    assert delete_chat("chat-1", path=chats_file) is False
    assert load_chats(path=chats_file) == []

    # No leftover temporary files
    leftover_tmps = list(tmp_path.glob("*.tmp"))
    assert leftover_tmps == []


def test_save_chat_enforces_50_chat_cap(tmp_path: Path) -> None:
    """Saving more than 50 chats keeps only the 50 newest entries."""
    chats_file = tmp_path / "chats.json"
    for idx in range(55):
        save_chat(
            {
                "id": f"c-{idx:03d}",
                "updated_at": f"2026-12-21T10:{idx:02d}:00Z",
                "model": "base",
                "language": "en",
                "messages": [
                    {"role": "user", "content": f"Prompt {idx}"},
                    {"role": "assistant", "content": f"Improved {idx}"},
                ],
            },
            path=chats_file,
        )

    chats = load_chats(path=chats_file)
    assert len(chats) == MAX_CHATS
    assert chats[0]["id"] == "c-054"
    assert chats[-1]["id"] == "c-005"
    assert list(tmp_path.glob("*.tmp")) == []


def test_corrupt_file_recovery(tmp_path: Path) -> None:
    """Corrupt JSON or invalid schema is quarantined and load_chats returns []."""
    chats_file = tmp_path / "chats.json"
    chats_file.write_text("{not valid json", encoding="utf-8")

    assert load_chats(path=chats_file) == []
    assert not chats_file.exists()
    quarantined = list(tmp_path.glob("chats.corrupt.*.json"))
    assert len(quarantined) == 1

    # Invalid schema version also quarantines safely
    chats_file.write_text(json.dumps({"version": 99, "chats": []}), encoding="utf-8")
    assert load_chats(path=chats_file) == []
    assert len(list(tmp_path.glob("chats.corrupt.*.json"))) == 2


def test_sidebar_recent_chats_load_and_two_click_delete_ui(logged_in_session) -> None:
    """AppTest verifies saving, reloading, pin/rename, delete, and error warning."""
    from app.accounts_db import list_user_chats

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
        return ImproverResponse(
            stream=iter([f"Improved ({model}/{lang}): {request}"]),
            sources=[],
            warnings=[],
            model_id="piai-tuned",
            lang=lang,
        )

    composer_queue: list[ComposerResult] = []
    sidebar_action_queue: list[dict[str, str]] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        if composer_queue:
            return composer_queue.pop(0)
        return ComposerResult(submitted=False)

    def fake_sidebar_chats(*args: object, **kwargs: object) -> dict[str, str] | None:
        if sidebar_action_queue:
            return sidebar_action_queue.pop(0)
        return None

    with (
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
        patch("app.sidebar_chats.render_sidebar_chats", side_effect=fake_sidebar_chats),
    ):
        at = logged_in_session.open_app()
        assert not at.exception

        # Submit a Turkish prompt -> uses default model, auto-detects 'tr', and saves
        assert len(at.sidebar.radio) == 0
        composer_queue.append(
            ComposerResult(text="bana güzel bir ejderha hikayesi yaz", submitted=True)
        )
        at.run()
        assert not at.exception

        saved = list_user_chats(logged_in_session.user_id, db_path=logged_in_session.db_path)
        assert len(saved) == 1
        chat_id = saved[0]["id"]
        assert saved[0]["model"] == "piai-v2"
        assert saved[0]["language"] == "tr"

        # Pin and rename via right-click context actions
        sidebar_action_queue.append({"type": "toggle_pin", "id": chat_id})
        at.run()
        assert not at.exception
        assert list_user_chats(logged_in_session.user_id, db_path=logged_in_session.db_path)[0]["pinned"] is True

        sidebar_action_queue.append({"type": "rename", "id": chat_id, "title": "Dragon Story"})
        at.run()
        assert not at.exception
        assert list_user_chats(logged_in_session.user_id, db_path=logged_in_session.db_path)[0]["title"] == "Dragon Story"

        # Start a new chat
        at.button(key="new_chat_button").click().run()
        assert at.session_state["messages"] == []

        # Reload saved chat from sidebar Recent chats -> restores messages
        sidebar_action_queue.append({"type": "select", "id": chat_id})
        at.run()
        assert not at.exception
        assert len(at.session_state["messages"]) == 2
        assert len(at.sidebar.selectbox) == 0
        assert len(at.sidebar.radio) == 0

        # Delete via confirmed right-click delete action
        sidebar_action_queue.append({"type": "delete", "id": chat_id})
        at.run()
        assert not at.exception
        assert list_user_chats(logged_in_session.user_id, db_path=logged_in_session.db_path) == []
        assert at.session_state["messages"] == []


def test_history_failure_shows_warning_without_crashing(logged_in_session) -> None:
    """If reading history fails, sidebar shows a warning and the app remains usable."""
    with patch("app.accounts_db.list_user_chats", side_effect=OSError("disk error")):
        at = logged_in_session.open_app()
        assert not at.exception
        assert any("Could not read saved chat history." in w.value for w in at.sidebar.warning)
