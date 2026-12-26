"""Persistent local chat history store for Prompt Improver (PIAI).

Pure Python module (no Streamlit dependency). Stores sanitized chat transcripts
in JSON using atomic file writes and recovers safely from corrupt files.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from typing import Any
import uuid

SCHEMA_VERSION = 1
MAX_CHATS = 50
MAX_MESSAGE_CHARS = 20000
TITLE_MAX_CHARS = 40

DEFAULT_HISTORY_DIR = Path(__file__).resolve().parent / ".chat_history"
DEFAULT_CHATS_FILE = DEFAULT_HISTORY_DIR / "chats.json"


def _utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _resolve_path(path: Path | None) -> Path:
    """Resolve the chats.json target path."""
    return Path(path) if path is not None else DEFAULT_CHATS_FILE


def make_title(text: str) -> str:
    """Build a short chat title from the first 40 chars of text, or 'Untitled chat'."""
    normalized = " ".join((text or "").split())
    if not normalized:
        return "Untitled chat"
    return normalized[:TITLE_MAX_CHARS]


def _sanitize_attachments(raw: Any) -> list[str]:
    """Keep only safe filename strings; never persist file bytes or objects."""
    if not isinstance(raw, list):
        return []
    names: list[str] = []
    for item in raw[:20]:
        if isinstance(item, str):
            cleaned = Path(item.strip()).name[:255]
            if cleaned:
                names.append(cleaned)
    return names


def _sanitize_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep only role, capped content, and optional attachment filenames."""
    cleaned: list[dict[str, Any]] = []
    for msg in messages:
        if not isinstance(msg, dict):
            continue
        role = str(msg.get("role") or "").strip()
        content = msg.get("content")
        if role not in ("user", "assistant") or content is None:
            continue
        text = str(content)
        if not text.strip():
            continue
        entry: dict[str, Any] = {
            "role": role,
            "content": text[:MAX_MESSAGE_CHARS],
        }
        if role == "user":
            attachments = _sanitize_attachments(msg.get("attachments"))
            if attachments:
                entry["attachments"] = attachments
        elif role == "assistant":
            raw_sources = msg.get("sources")
            if isinstance(raw_sources, list):
                clean_sources: list[dict[str, str]] = []
                for src in raw_sources:
                    if not isinstance(src, dict):
                        continue
                    title = str(src.get("title") or src.get("id") or "").strip()
                    url = str(src.get("url") or "").strip()
                    summary = str(src.get("summary") or "").strip()
                    if title or url or summary:
                        src_entry: dict[str, str] = {"title": title or url, "url": url}
                        if summary:
                            src_entry["summary"] = summary[:400]
                        clean_sources.append(src_entry)
                if clean_sources:
                    entry["sources"] = clean_sources
            raw_warnings = msg.get("warnings")
            if isinstance(raw_warnings, list):
                clean_warnings = [
                    str(w).strip()[:400] for w in raw_warnings if str(w or "").strip()
                ]
                if clean_warnings:
                    entry["warnings"] = clean_warnings
        cleaned.append(entry)
    return cleaned


def _atomic_write_json(target: Path, payload: dict[str, Any]) -> None:
    """Atomically write JSON to target via a temporary file and os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=".chats_",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target)
        tmp_path = None
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _quarantine_corrupt_file(target: Path) -> None:
    """Rename a corrupt chats file to chats.corrupt.<timestamp>.json."""
    if not target.exists():
        return
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = target.with_name(f"chats.corrupt.{stamp}.json")
    counter = 1
    while backup.exists():
        backup = target.with_name(f"chats.corrupt.{stamp}.{counter}.json")
        counter += 1
    os.replace(target, backup)


def _is_valid_store_payload(data: Any) -> bool:
    """Check whether loaded JSON matches the expected v1 chat history schema."""
    if not isinstance(data, dict):
        return False
    if data.get("version") != SCHEMA_VERSION:
        return False
    chats = data.get("chats")
    if not isinstance(chats, list):
        return False
    for item in chats:
        if not isinstance(item, dict):
            return False
        if not isinstance(item.get("id"), str) or not item["id"].strip():
            return False
        if not isinstance(item.get("messages"), list):
            return False
    return True


def load_chats(path: Path | None = None) -> list[dict[str, Any]]:
    """Load saved chats sorted newest-first; quarantine corrupt files and return []."""
    target = _resolve_path(path)
    if not target.exists():
        return []

    try:
        raw = target.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        _quarantine_corrupt_file(target)
        return []

    if not _is_valid_store_payload(data):
        _quarantine_corrupt_file(target)
        return []

    normalized: list[dict[str, Any]] = []
    for item in data["chats"]:
        msgs = _sanitize_messages(item.get("messages", []))
        if not msgs:
            continue
        first_user = next(
            (m["content"] for m in msgs if m["role"] == "user"),
            msgs[0]["content"],
        )
        created_at = str(item.get("created_at") or _utc_now_iso())
        updated_at = str(item.get("updated_at") or created_at)
        normalized.append(
            {
                "id": str(item["id"]),
                "title": make_title(str(item.get("title") or first_user)),
                "created_at": created_at,
                "updated_at": updated_at,
                "pinned": bool(item.get("pinned", False)),
                "model": str(item.get("model") or "base"),
                "language": str(item.get("language") or "en"),
                "messages": msgs,
            }
        )

    normalized.sort(
        key=lambda c: (1 if c.get("pinned") else 0, c.get("updated_at", "")),
        reverse=True,
    )
    return normalized[:MAX_CHATS]


def save_chat(chat: dict[str, Any], path: Path | None = None) -> dict[str, Any] | None:
    """Save or update a chat entry atomically, capping at 50 chats.

    Returns None without writing if the chat has no non-empty messages.
    """
    target = _resolve_path(path)
    msgs = _sanitize_messages(list(chat.get("messages") or []))
    if not msgs:
        return None

    existing = load_chats(target)
    chat_id = str(chat.get("id") or "").strip() or uuid.uuid4().hex[:12]

    prior = next((c for c in existing if c["id"] == chat_id), None)
    now_iso = _utc_now_iso()
    created_at = str(chat.get("created_at") or (prior["created_at"] if prior else now_iso))
    updated_at = str(chat.get("updated_at") or now_iso)

    first_user = next((m["content"] for m in msgs if m["role"] == "user"), msgs[0]["content"])
    raw_title = str(chat.get("title") or "").strip()
    if raw_title:
        title = make_title(raw_title)
    elif prior is not None and str(prior.get("title") or "").strip():
        title = str(prior["title"])
    else:
        title = make_title(first_user)

    pinned = bool(chat["pinned"]) if "pinned" in chat else bool(prior.get("pinned", False) if prior else False)

    record: dict[str, Any] = {
        "id": chat_id,
        "title": title,
        "created_at": created_at,
        "updated_at": updated_at,
        "pinned": pinned,
        "model": str(chat.get("model") or "base"),
        "language": str(chat.get("language") or "en"),
        "messages": msgs,
    }

    remaining = [c for c in existing if c["id"] != chat_id]
    updated_list = [record, *remaining]
    updated_list.sort(
        key=lambda c: (1 if c.get("pinned") else 0, c.get("updated_at", "")),
        reverse=True,
    )
    updated_list = updated_list[:MAX_CHATS]

    _atomic_write_json(
        target,
        {
            "version": SCHEMA_VERSION,
            "chats": updated_list,
        },
    )
    return record


def get_chat(chat_id: str, path: Path | None = None) -> dict[str, Any] | None:
    """Return a single saved chat by ID, or None if not found."""
    if not chat_id:
        return None
    for chat in load_chats(path):
        if chat["id"] == chat_id:
            return chat
    return None


def delete_chat(chat_id: str, path: Path | None = None) -> bool:
    """Delete a saved chat by ID atomically. Returns True if removed."""
    if not chat_id:
        return False
    target = _resolve_path(path)
    existing = load_chats(target)
    filtered = [c for c in existing if c["id"] != chat_id]
    if len(filtered) == len(existing):
        return False
    _atomic_write_json(
        target,
        {
            "version": SCHEMA_VERSION,
            "chats": filtered,
        },
    )
    return True


def rename_chat(chat_id: str, new_title: str, path: Path | None = None) -> bool:
    """Rename a saved chat by ID atomically. Returns True if updated."""
    cleaned = make_title(new_title)
    if not chat_id or not str(new_title or "").strip():
        return False
    target = _resolve_path(path)
    existing = load_chats(target)
    updated = False
    for chat in existing:
        if chat["id"] == chat_id:
            chat["title"] = cleaned
            updated = True
            break
    if not updated:
        return False
    _atomic_write_json(
        target,
        {
            "version": SCHEMA_VERSION,
            "chats": existing,
        },
    )
    return True


def toggle_pin_chat(chat_id: str, path: Path | None = None) -> bool | None:
    """Toggle pinned state for a saved chat by ID. Returns new pinned bool or None if not found."""
    if not chat_id:
        return None
    target = _resolve_path(path)
    existing = load_chats(target)
    new_state: bool | None = None
    for chat in existing:
        if chat["id"] == chat_id:
            new_state = not bool(chat.get("pinned", False))
            chat["pinned"] = new_state
            break
    if new_state is None:
        return None
    existing.sort(
        key=lambda c: (1 if c.get("pinned") else 0, c.get("updated_at", "")),
        reverse=True,
    )
    _atomic_write_json(
        target,
        {
            "version": SCHEMA_VERSION,
            "chats": existing,
        },
    )
    return new_state
