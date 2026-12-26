"""Shared pytest fixtures for logging into the Streamlit UI with a temporary SQLite DB."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from app.accounts_db import create_user

_APP_PATH = str(Path(__file__).resolve().parent.parent / "app" / "main.py")


@dataclass
class TestAccountSession:
    """Temporary SQLite DB + pre-registered user + real UI login helper."""

    db_path: Path
    user_id: int
    username: str
    password: str
    open_app: Callable[[], AppTest]


@pytest.fixture
def logged_in_session(tmp_path: Path) -> Iterator[TestAccountSession]:
    """Patch DEFAULT_DB_PATH to a temp SQLite DB, create a user, and log in via the real UI form."""
    db_path = tmp_path / "accounts.db"
    username = "testuser"
    password = "test-password-123"
    user = create_user(username, password, db_path=db_path)

    def _open_and_login() -> AppTest:
        at = AppTest.from_file(_APP_PATH, default_timeout=10).run()
        assert not at.exception
        at.text_input(key="login_username").set_value(username)
        at.text_input(key="login_password").set_value(password)
        at.button(key="login_submit_button").click().run()
        assert not at.exception
        assert at.session_state["auth_user"]["id"] == user["id"]
        assert at.session_state["auth_user"]["username"] == username
        return at

    with patch("app.accounts_db.DEFAULT_DB_PATH", db_path):
        yield TestAccountSession(
            db_path=db_path,
            user_id=user["id"],
            username=username,
            password=password,
            open_app=_open_and_login,
        )
