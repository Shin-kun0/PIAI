"""Tests for local SQLite accounts, scrypt hashing, per-user isolation, and restart persistence."""

from __future__ import annotations

from pathlib import Path
import sqlite3
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from app.accounts_db import (
    AccountError,
    authenticate_user,
    create_user,
    delete_user_chat,
    get_user_chat,
    list_user_chats,
    load_user_settings,
    rename_user_chat,
    save_user_chat,
    save_user_settings,
    toggle_pin_user_chat,
)
from app.backend import ImproverResponse
from app.chat_composer import ComposerResult

_APP_PATH = str(Path(__file__).resolve().parent.parent / "app" / "main.py")


def test_scrypt_hashing_uses_unique_random_salt_and_rejects_bad_password(tmp_path: Path) -> None:
    """Identical passwords get different random salts/hashes; auth verifies with scrypt."""
    db_file = tmp_path / "accounts.db"

    u1 = create_user("alice", "same-secret-pw", db_path=db_file)
    u2 = create_user("bob", "same-secret-pw", db_path=db_file)
    assert u1["id"] != u2["id"]

    # Duplicate username (case-insensitive) is rejected
    with pytest.raises(AccountError):
        create_user("ALICE", "another-pw", db_path=db_file)

    # Verify stored hashes & salts differ and plaintext password is never stored
    conn = sqlite3.connect(str(db_file))
    rows = conn.execute("SELECT username, password_hash, salt FROM users ORDER BY id").fetchall()
    conn.close()
    assert len(rows) == 2
    assert rows[0][1] != rows[1][1]
    assert rows[0][2] != rows[1][2]
    assert "same-secret-pw" not in rows[0][1]

    # Auth succeeds with right password and fails with wrong password
    assert authenticate_user("alice", "same-secret-pw", db_path=db_file) == u1
    assert authenticate_user("alice", "wrong-pw", db_path=db_file) is None
    assert authenticate_user("nobody", "same-secret-pw", db_path=db_file) is None


def test_strict_per_user_sql_isolation(tmp_path: Path) -> None:
    """Every query filters by user_id; user B cannot read, rename, pin, or delete user A's chats."""
    db_file = tmp_path / "accounts.db"
    alice = create_user("alice", "pw-alice", db_path=db_file)
    bob = create_user("bob", "pw-bob", db_path=db_file)

    save_user_settings(
        alice["id"],
        personality="Direct architect",
        extra_constraints="Max 100 words",
        reply_structure="Bullets",
        db_path=db_file,
    )
    saved = save_user_chat(
        alice["id"],
        {
            "id": "chat-alice-1",
            "language": "en",
            "model": "piai-v2",
            "messages": [
                {"role": "user", "content": "Alice private prompt", "attachments": ["secret.pdf"]},
                {"role": "assistant", "content": "## Role\nAlice generated prompt"},
            ],
        },
        db_path=db_file,
    )
    assert saved is not None

    # Bob sees empty settings and zero chats
    assert load_user_settings(bob["id"], db_path=db_file) == {
        "personality": "",
        "extra_constraints": "",
        "reply_structure": "",
    }
    assert list_user_chats(bob["id"], db_path=db_file) == []
    assert get_user_chat(bob["id"], "chat-alice-1", db_path=db_file) is None
    assert rename_user_chat(bob["id"], "chat-alice-1", "Hacked", db_path=db_file) is False
    assert toggle_pin_user_chat(bob["id"], "chat-alice-1", db_path=db_file) is None
    assert delete_user_chat(bob["id"], "chat-alice-1", db_path=db_file) is False

    # Alice's chat is completely untouched
    alice_chat = get_user_chat(alice["id"], "chat-alice-1", db_path=db_file)
    assert alice_chat is not None
    assert alice_chat["messages"][1]["content"] == "## Role\nAlice generated prompt"


def test_full_account_lifecycle_restart_persistence_and_second_user_isolation(tmp_path: Path) -> None:
    """Sign up -> settings -> chat + upload -> logout clears state -> restart -> log in -> still there; user 2 sees none."""
    db_file = tmp_path / "accounts.db"
    prefs_file = tmp_path / "prefs.json"
    composer_queue: list[ComposerResult] = []
    sidebar_queue: list[dict[str, str]] = []

    def fake_composer(**kwargs: object) -> ComposerResult:
        return composer_queue.pop(0) if composer_queue else ComposerResult(submitted=False)

    def fake_sidebar_chats(*args: object, **kwargs: object) -> dict[str, str] | None:
        return sidebar_queue.pop(0) if sidebar_queue else None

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
        return ImproverResponse(
            stream=iter([f"## Role\n{personality or 'Helper'}\n\n## Task\n{request}"]),
            sources=[],
            warnings=[],
            model_id="piai-v2",
            lang=lang,
        )

    with (
        patch("app.accounts_db.DEFAULT_DB_PATH", db_file),
        patch("app.ui_prefs.DEFAULT_PREFS_FILE", prefs_file),
        patch("app.backend.run_improver", side_effect=fake_run_improver),
        patch("app.chat_composer.render_chat_composer", side_effect=fake_composer),
        patch("app.sidebar_chats.render_sidebar_chats", side_effect=fake_sidebar_chats),
    ):
        # 1. App starts logged out on the Account page -> Sign up as Alice
        at1 = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        assert not at1.exception
        assert at1.session_state["auth_user"] is None

        at1.text_input(key="signup_username").set_value("alice")
        at1.text_input(key="signup_password").set_value("alice-pass-123")
        at1.button(key="signup_submit_button").click().run()
        assert not at1.exception
        assert at1.session_state["auth_user"]["username"] == "alice"

        # 2. Save Settings for Alice (merged into Account page via nav_account_button)
        at1.button(key="nav_account_button").click().run()
        at1.text_area(key="setting_personality").set_value("Concise mentor").run()
        at1.text_area(key="setting_extra_constraints").set_value("No fluff").run()
        at1.text_area(key="setting_reply_structure").set_value("Numbered list").run()
        at1.button(key="settings_back_button").click().run()
        assert not at1.exception

        # 3. Chat + upload as Alice
        composer_queue.append(
            ComposerResult(
                text="Help me design a REST API",
                files=[{"name": "alice_secret.txt", "content_b64": "c2VjcmV0"}],
                submitted=True,
            )
        )
        at1.run()
        assert not at1.exception
        assert len(at1.session_state["messages"]) == 2
        assert len(at1.session_state["last_uploads"]) == 1
        alice_chat_id = at1.session_state["active_chat_id"]
        assert alice_chat_id is not None

        # 4. Log out -> session state & uploads are completely cleared
        at1.button(key="nav_account_button").click().run()
        at1.button(key="logout_button").click().run()
        assert not at1.exception
        assert at1.session_state["auth_user"] is None
        assert at1.session_state["messages"] == []
        assert at1.session_state["last_uploads"] == []
        assert at1.session_state["prompt_settings"] == {
            "personality": "",
            "extra_constraints": "",
            "reply_structure": "",
        }

        # 5. Simulate app restart (brand new AppTest) -> Alice logs in again
        at2 = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        assert not at2.exception
        assert at2.session_state["auth_user"] is None

        at2.text_input(key="login_username").set_value("alice")
        at2.text_input(key="login_password").set_value("alice-pass-123")
        at2.button(key="login_submit_button").click().run()
        assert not at2.exception
        assert at2.session_state["auth_user"]["username"] == "alice"

        # Settings persisted across restart
        assert at2.session_state["prompt_settings"] == {
            "personality": "Concise mentor",
            "extra_constraints": "No fluff",
            "reply_structure": "Numbered list",
        }

        # Chat history & generated prompt persisted across restart (viewed via header icon)
        sidebar_queue.append({"type": "select", "id": alice_chat_id})
        at2.run()
        assert not at2.exception
        assert len(at2.session_state["messages"]) == 2
        assert len([ta for ta in at2.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]) == 0
        at2.button(key="nav_prompt_button").click().run()
        editors = [ta for ta in at2.text_area if ta.key and ta.key.startswith("generated_prompt_editor_")]
        assert len(editors) == 1
        assert "Help me design a REST API" in editors[0].value

        # 6. Second user (Bob) signs up in a fresh session -> cannot see Alice's chats or settings
        at3 = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        at3.text_input(key="signup_username").set_value("bob")
        at3.text_input(key="signup_password").set_value("bob-pass-456")
        at3.button(key="signup_submit_button").click().run()
        assert not at3.exception
        assert at3.session_state["auth_user"]["username"] == "bob"
        assert at3.session_state["prompt_settings"] == {
            "personality": "",
            "extra_constraints": "",
            "reply_structure": "",
        }
        assert list_user_chats(at3.session_state["auth_user"]["id"], db_path=db_file) == []


def test_session_persists_across_refresh_and_invalidates_on_logout(tmp_path: Path) -> None:
    """Login issues a SQLite session token in query_params; fresh AppTest restores user; logout revokes it."""
    from app.accounts_db import get_user_by_session_token

    db_file = tmp_path / "accounts.db"
    prefs_file = tmp_path / "prefs.json"

    with (
        patch("app.accounts_db.DEFAULT_DB_PATH", db_file),
        patch("app.ui_prefs.DEFAULT_PREFS_FILE", prefs_file),
        patch("app.chat_composer.render_chat_composer", return_value=ComposerResult(submitted=False)),
        patch("app.sidebar_chats.render_sidebar_chats", return_value=None),
    ):
        # 1. Sign up -> session token stored in query_params and SQLite
        at1 = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        at1.text_input(key="signup_username").set_value("refresher")
        at1.text_input(key="signup_password").set_value("refresh-pass-123")
        at1.button(key="signup_submit_button").click().run()
        assert not at1.exception
        assert at1.session_state["auth_user"]["username"] == "refresher"

        token = at1.session_state["auth_token"]
        assert token
        assert at1.query_params["session"] == token
        assert get_user_by_session_token(token, db_path=db_file)["username"] == "refresher"

        # 2. Simulate browser refresh (brand-new AppTest with the same query_params["session"])
        at2 = AppTest.from_file(_APP_PATH, default_timeout=10)
        at2.query_params["session"] = token
        at2.run()
        assert not at2.exception
        assert at2.session_state["auth_user"] is not None
        assert at2.session_state["auth_user"]["username"] == "refresher"

        # 3. Stale is_generating flag resets automatically on rerun
        at2.session_state["is_generating"] = True
        at2.run()
        assert not at2.exception
        assert at2.session_state["is_generating"] is False

        # 4. Log out -> token deleted from SQLite and query_params cleared
        at2.button(key="nav_account_button").click().run()
        at2.button(key="logout_button").click().run()
        assert not at2.exception
        assert at2.session_state["auth_user"] is None
        assert get_user_by_session_token(token, db_path=db_file) is None

        # 5. Refresh with the revoked token stays logged out
        at3 = AppTest.from_file(_APP_PATH, default_timeout=10)
        at3.query_params["session"] = token
        at3.run()
        assert not at3.exception
        assert at3.session_state["auth_user"] is None
