"""Minimal local SQLite accounts, settings, chats, and generated prompts store.

Pure Python module (no Streamlit dependency):
- Passwords hashed with hashlib.scrypt + random 16-byte salt per user.
- Every query filters strictly by user_id.
- Uploaded document bytes are never persisted to the database.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
from pathlib import Path
import secrets
import sqlite3
from typing import Any
import uuid

DEFAULT_ACCOUNTS_DIR = Path(__file__).resolve().parent / ".accounts"
DEFAULT_DB_PATH = DEFAULT_ACCOUNTS_DIR / "accounts.db"

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32
MAX_TITLE_CHARS = 60
MAX_CHATS_PER_USER = 50


class AccountError(ValueError):
    """User-facing validation or account error."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _resolve_db_path(db_path: Path | None) -> Path:
    return Path(db_path) if db_path is not None else DEFAULT_DB_PATH


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    target = _resolve_db_path(db_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path | None = None) -> None:
    """Create SQLite tables for users, settings, chats, and messages if absent."""
    with _connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS user_settings (
                user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                personality TEXT NOT NULL DEFAULT '',
                extra_constraints TEXT NOT NULL DEFAULT '',
                reply_structure TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chats (
                id TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                pinned INTEGER NOT NULL DEFAULT 0,
                model TEXT NOT NULL DEFAULT 'piai-v2',
                language TEXT NOT NULL DEFAULT 'en',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_chats_user_updated
                ON chats(user_id, pinned DESC, updated_at DESC);

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                position INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                generated_prompt TEXT NOT NULL DEFAULT '',
                sources_json TEXT NOT NULL DEFAULT '[]',
                warnings_json TEXT NOT NULL DEFAULT '[]',
                attachments_json TEXT NOT NULL DEFAULT '[]',
                model_id TEXT NOT NULL DEFAULT '',
                lang TEXT NOT NULL DEFAULT '',
                elapsed_seconds REAL,
                download_stamp TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_messages_chat_user_pos
                ON messages(chat_id, user_id, position ASC);

            CREATE TABLE IF NOT EXISTS user_sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL
            );
            """
        )


def _hash_password(password: str, salt: bytes) -> str:
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    return derived.hex()


def make_title(text: str, max_chars: int = MAX_TITLE_CHARS) -> str:
    cleaned = " ".join(str(text or "").split()).strip()
    if not cleaned:
        return "Untitled chat"
    if len(cleaned) <= max_chars:
        return cleaned
    return cleaned[: max_chars - 1].rstrip() + "…"


def create_user(
    username: str,
    password: str,
    *,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Register a new local user with a per-user random salt and scrypt hash."""
    clean_user = str(username or "").strip()
    if len(clean_user) < 2:
        raise AccountError("Username must be at least 2 characters.")
    if len(clean_user) > 64:
        raise AccountError("Username must be 64 characters or fewer.")
    if not password or len(password) < 4:
        raise AccountError("Password must be at least 4 characters.")

    init_db(db_path)
    salt_bytes = secrets.token_bytes(16)
    pw_hash = _hash_password(password, salt_bytes)
    now = _utc_now_iso()

    try:
        with _connect(db_path) as conn:
            cur = conn.execute(
                "INSERT INTO users (username, password_hash, salt, created_at) VALUES (?, ?, ?, ?)",
                (clean_user, pw_hash, salt_bytes.hex(), now),
            )
            user_id = int(cur.lastrowid)
            conn.execute(
                """
                INSERT INTO user_settings (user_id, personality, extra_constraints, reply_structure, updated_at)
                VALUES (?, '', '', '', ?)
                """,
                (user_id, now),
            )
            return {"id": user_id, "username": clean_user}
    except sqlite3.IntegrityError as exc:
        raise AccountError("That username is already taken.") from exc


def authenticate_user(
    username: str,
    password: str,
    *,
    db_path: Path | None = None,
) -> dict[str, Any] | None:
    """Verify username and password using scrypt + constant-time comparison."""
    clean_user = str(username or "").strip()
    if not clean_user or not password:
        return None

    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, salt FROM users WHERE username = ? COLLATE NOCASE",
            (clean_user,),
        ).fetchone()
    if row is None:
        return None

    try:
        salt_bytes = bytes.fromhex(str(row["salt"]))
    except ValueError:
        return None

    expected_hash = str(row["password_hash"])
    candidate_hash = _hash_password(password, salt_bytes)
    if not hmac.compare_digest(expected_hash, candidate_hash):
        return None
    return {"id": int(row["id"]), "username": str(row["username"])}


def load_user_settings(user_id: int, *, db_path: Path | None = None) -> dict[str, str]:
    """Load personality, extra_constraints, and reply_structure for user_id."""
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT personality, extra_constraints, reply_structure
            FROM user_settings
            WHERE user_id = ?
            """,
            (int(user_id),),
        ).fetchone()
    if row is None:
        return {"personality": "", "extra_constraints": "", "reply_structure": ""}
    return {
        "personality": str(row["personality"] or ""),
        "extra_constraints": str(row["extra_constraints"] or ""),
        "reply_structure": str(row["reply_structure"] or ""),
    }


def save_user_settings(
    user_id: int,
    *,
    personality: str = "",
    extra_constraints: str = "",
    reply_structure: str = "",
    db_path: Path | None = None,
) -> dict[str, str]:
    """Persist prompt settings for user_id."""
    init_db(db_path)
    cleaned = {
        "personality": str(personality or "").strip(),
        "extra_constraints": str(extra_constraints or "").strip(),
        "reply_structure": str(reply_structure or "").strip(),
    }
    now = _utc_now_iso()
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO user_settings (user_id, personality, extra_constraints, reply_structure, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                personality = excluded.personality,
                extra_constraints = excluded.extra_constraints,
                reply_structure = excluded.reply_structure,
                updated_at = excluded.updated_at
            """,
            (
                int(user_id),
                cleaned["personality"],
                cleaned["extra_constraints"],
                cleaned["reply_structure"],
                now,
            ),
        )
    return cleaned


def reset_user_settings(user_id: int, *, db_path: Path | None = None) -> dict[str, str]:
    """Reset prompt settings for user_id to empty defaults."""
    return save_user_settings(
        user_id,
        personality="",
        extra_constraints="",
        reply_structure="",
        db_path=db_path,
    )


def _load_chat_messages(conn: sqlite3.Connection, user_id: int, chat_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT role, content, generated_prompt, sources_json, warnings_json,
               attachments_json, model_id, lang, elapsed_seconds, download_stamp
        FROM messages
        WHERE chat_id = ? AND user_id = ?
        ORDER BY position ASC
        """,
        (chat_id, int(user_id)),
    ).fetchall()
    result: list[dict[str, Any]] = []
    for row in rows:
        entry: dict[str, Any] = {
            "role": str(row["role"]),
            "content": str(row["generated_prompt"] or row["content"]),
        }
        if row["role"] == "user":
            try:
                atts = json.loads(str(row["attachments_json"] or "[]"))
                if isinstance(atts, list) and atts:
                    entry["attachments"] = [str(a) for a in atts]
            except json.JSONDecodeError:
                pass
        else:
            try:
                srcs = json.loads(str(row["sources_json"] or "[]"))
                if isinstance(srcs, list) and srcs:
                    entry["sources"] = srcs
            except json.JSONDecodeError:
                pass
            try:
                warns = json.loads(str(row["warnings_json"] or "[]"))
                if isinstance(warns, list) and warns:
                    entry["warnings"] = warns
            except json.JSONDecodeError:
                pass
            if row["model_id"]:
                entry["model_id"] = str(row["model_id"])
            if row["lang"]:
                entry["lang"] = str(row["lang"])
            if row["elapsed_seconds"] is not None:
                entry["elapsed_seconds"] = float(row["elapsed_seconds"])
            if row["download_stamp"]:
                entry["download_stamp"] = str(row["download_stamp"])
        result.append(entry)
    return result


def list_user_chats(user_id: int, *, db_path: Path | None = None) -> list[dict[str, Any]]:
    """List saved chats belonging strictly to user_id, pinned first then newest."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, title, pinned, model, language, created_at, updated_at
            FROM chats
            WHERE user_id = ?
            ORDER BY pinned DESC, updated_at DESC
            LIMIT ?
            """,
            (int(user_id), MAX_CHATS_PER_USER),
        ).fetchall()
        return [
            {
                "id": str(row["id"]),
                "title": str(row["title"]),
                "pinned": bool(row["pinned"]),
                "model": str(row["model"]),
                "language": str(row["language"]),
                "created_at": str(row["created_at"]),
                "updated_at": str(row["updated_at"]),
            }
            for row in rows
        ]


def get_user_chat(user_id: int, chat_id: str, *, db_path: Path | None = None) -> dict[str, Any] | None:
    """Return a single chat + its messages ONLY if it belongs to user_id."""
    if not chat_id:
        return None
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, title, pinned, model, language, created_at, updated_at
            FROM chats
            WHERE id = ? AND user_id = ?
            """,
            (chat_id, int(user_id)),
        ).fetchone()
        if row is None:
            return None
        messages = _load_chat_messages(conn, user_id, chat_id)
        return {
            "id": str(row["id"]),
            "title": str(row["title"]),
            "pinned": bool(row["pinned"]),
            "model": str(row["model"]),
            "language": str(row["language"]),
            "created_at": str(row["created_at"]),
            "updated_at": str(row["updated_at"]),
            "messages": messages,
        }


def save_user_chat(
    user_id: int,
    chat: dict[str, Any],
    *,
    db_path: Path | None = None,
) -> dict[str, Any] | None:
    """Save or update a chat and its generated prompts strictly for user_id."""
    raw_messages = list(chat.get("messages") or [])
    valid_msgs = [
        m for m in raw_messages
        if isinstance(m, dict)
        and str(m.get("role") or "") in ("user", "assistant")
        and str(m.get("content") or "").strip()
    ]
    if not valid_msgs:
        return None

    init_db(db_path)
    chat_id = str(chat.get("id") or "").strip() or uuid.uuid4().hex[:12]
    now = _utc_now_iso()

    with _connect(db_path) as conn:
        existing = conn.execute(
            "SELECT id, user_id, title, pinned, created_at FROM chats WHERE id = ?",
            (chat_id,),
        ).fetchone()
        if existing is not None and int(existing["user_id"]) != int(user_id):
            # Never overwrite another user's chat ID; allocate a new ID for this user.
            chat_id = uuid.uuid4().hex[:12]
            existing = None

        first_user = next(
            (str(m["content"]) for m in valid_msgs if m.get("role") == "user"),
            str(valid_msgs[0]["content"]),
        )
        raw_title = str(chat.get("title") or "").strip()
        if raw_title:
            title = make_title(raw_title)
        elif existing is not None and str(existing["title"] or "").strip():
            title = str(existing["title"])
        else:
            title = make_title(first_user)

        pinned = (
            1
            if (bool(chat["pinned"]) if "pinned" in chat else bool(existing["pinned"] if existing else 0))
            else 0
        )
        created_at = str(existing["created_at"]) if existing is not None else now
        model = str(chat.get("model") or "piai-v2")
        language = str(chat.get("language") or "en")

        if existing is None:
            conn.execute(
                """
                INSERT INTO chats (id, user_id, title, pinned, model, language, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (chat_id, int(user_id), title, pinned, model, language, created_at, now),
            )
        else:
            conn.execute(
                """
                UPDATE chats
                SET title = ?, pinned = ?, model = ?, language = ?, updated_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (title, pinned, model, language, now, chat_id, int(user_id)),
            )

        conn.execute(
            "DELETE FROM messages WHERE chat_id = ? AND user_id = ?",
            (chat_id, int(user_id)),
        )
        for pos, msg in enumerate(valid_msgs):
            role = str(msg["role"])
            content = str(msg["content"])
            generated_prompt = content if role == "assistant" else ""
            sources_json = json.dumps(msg.get("sources") or [], ensure_ascii=False)
            warnings_json = json.dumps(msg.get("warnings") or [], ensure_ascii=False)
            # Only attachment filenames (never raw uploaded document bytes)
            atts = [Path(str(a)).name for a in (msg.get("attachments") or []) if str(a or "").strip()]
            attachments_json = json.dumps(atts, ensure_ascii=False)
            conn.execute(
                """
                INSERT INTO messages (
                    chat_id, user_id, position, role, content, generated_prompt,
                    sources_json, warnings_json, attachments_json,
                    model_id, lang, elapsed_seconds, download_stamp, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    chat_id,
                    int(user_id),
                    pos,
                    role,
                    content,
                    generated_prompt,
                    sources_json,
                    warnings_json,
                    attachments_json,
                    str(msg.get("model_id") or ""),
                    str(msg.get("lang") or ""),
                    float(msg["elapsed_seconds"]) if isinstance(msg.get("elapsed_seconds"), (int, float)) else None,
                    str(msg.get("download_stamp") or ""),
                    now,
                ),
            )

    return {
        "id": chat_id,
        "title": title,
        "pinned": bool(pinned),
        "model": model,
        "language": language,
        "created_at": created_at,
        "updated_at": now,
    }


def delete_user_chat(user_id: int, chat_id: str, *, db_path: Path | None = None) -> bool:
    """Delete a chat ONLY if it belongs to user_id."""
    if not chat_id:
        return False
    init_db(db_path)
    with _connect(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM chats WHERE id = ? AND user_id = ?",
            (chat_id, int(user_id)),
        )
        return cur.rowcount > 0


def rename_user_chat(
    user_id: int,
    chat_id: str,
    new_title: str,
    *,
    db_path: Path | None = None,
) -> bool:
    """Rename a chat ONLY if it belongs to user_id."""
    if not chat_id or not str(new_title or "").strip():
        return False
    init_db(db_path)
    with _connect(db_path) as conn:
        cur = conn.execute(
            "UPDATE chats SET title = ? WHERE id = ? AND user_id = ?",
            (make_title(new_title), chat_id, int(user_id)),
        )
        return cur.rowcount > 0


def toggle_pin_user_chat(
    user_id: int,
    chat_id: str,
    *,
    db_path: Path | None = None,
) -> bool | None:
    """Toggle pinned state ONLY if the chat belongs to user_id."""
    if not chat_id:
        return None
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT pinned FROM chats WHERE id = ? AND user_id = ?",
            (chat_id, int(user_id)),
        ).fetchone()
        if row is None:
            return None
        next_val = 0 if int(row["pinned"]) else 1
        conn.execute(
            "UPDATE chats SET pinned = ? WHERE id = ? AND user_id = ?",
            (next_val, chat_id, int(user_id)),
        )
        return bool(next_val)


def create_session_token(
    user_id: int,
    *,
    db_path: Path | None = None,
) -> str:
    """Create and persist a random session token for the given user."""
    init_db(db_path)
    token = secrets.token_urlsafe(32)
    now = _utc_now_iso()
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO user_sessions (token, user_id, created_at) VALUES (?, ?, ?)",
            (token, int(user_id), now),
        )
    return token


def get_user_by_session_token(
    token: str,
    *,
    db_path: Path | None = None,
) -> dict[str, Any] | None:
    """Look up an authenticated user by session token, or return None if invalid."""
    clean = str(token or "").strip()
    if not clean:
        return None
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT u.id, u.username
            FROM user_sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ?
            """,
            (clean,),
        ).fetchone()
    if row is None:
        return None
    return {"id": int(row["id"]), "username": str(row["username"])}


def delete_session_token(
    token: str,
    *,
    db_path: Path | None = None,
) -> None:
    """Revoke a session token from SQLite."""
    clean = str(token or "").strip()
    if not clean:
        return
    init_db(db_path)
    with _connect(db_path) as conn:
        conn.execute("DELETE FROM user_sessions WHERE token = ?", (clean,))
