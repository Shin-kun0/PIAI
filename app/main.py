"""Claude-inspired minimal Streamlit chat UI for Prompt Improver.

UI-only module: all model/backend logic lives in `app/backend.py`, persistence
lives in `app/history_store.py`, language detection lives in `app/lang_detect.py`,
and styling lives in `app/theme.py`.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import re
import sys
import threading
import time
import uuid

import streamlit as st
import streamlit.components.v1 as components

# Ensure repository root is importable when launched via `streamlit run app/main.py`.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from app.accounts_db import (
    AccountError,
    authenticate_user,
    create_session_token,
    create_user,
    delete_session_token,
    delete_user_chat,
    get_user_by_session_token,
    get_user_chat,
    list_user_chats,
    load_user_settings,
    rename_user_chat,
    reset_user_settings,
    save_user_chat,
    save_user_settings,
    toggle_pin_user_chat,
)
from app.backend import (
    DEFAULT_MODEL,
    DEFAULT_MODEL_ID,
    LANGUAGE_OPTIONS,
    MODEL_OPTIONS,
    ImproverError,
    get_configured_model_id,
    run_improver,
)
from app.chat_composer import render_chat_composer
from app.dot_grid import mount_dot_grid
from app.lang_detect import detect_language
from app.sidebar_chats import render_sidebar_chats
from app.theme import apply_theme, normalize_theme_mode
from app.ui_prefs import load_theme_pref, save_theme_pref
from app.whisper_stt import TranscriptionError, transcribe_base64_audio

MAX_RECENT_CHATS = 15

_LOGO_PATH = Path(__file__).resolve().parent / "assets" / "logo.svg"

# Hugeicons AiClothesIcon (24x24 stroke-rounded, inherits currentColor)
LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="1em" height="1em" '
    'viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<g fill="none" stroke="currentColor" stroke-linecap="round" '
    'stroke-linejoin="round" stroke-width="1.5">'
    '<path d="M21 13.5V10c0-.93 0-1.395-.102-1.776a3 3 0 0 0-2.122-2.122'
    'C18.396 6 17.93 6 17 6m-3.5 15H9c-2.828 0-4.243 0-5.121-.879'
    'C3 19.243 3 17.828 3 15v-5c0-.93 0-1.395.102-1.776a3 3 0 0 1 '
    '2.122-2.122C5.605 6 6.07 6 7 6"/>'
    '<path d="M14.224 9.89L12 9l-2.224.89a1.54 1.54 0 0 1-2.068-1.057'
    'L7 6l.772-2.316A1 1 0 0 1 8.721 3h6.558a1 1 0 0 1 .949.684L17 6'
    'l-.708 2.833a1.54 1.54 0 0 1-2.068 1.057M12 9l4-5.5M12 9L8 3.5'
    'M12 9v5m7.5 3.938V19.5m0 0v1.563m0-1.563h-1.25m1.25 0h1.25'
    'm1.25 0l-1.084-.361a1.67 1.67 0 0 1-1.055-1.055L19.5 17l-.361 1.084'
    'a1.67 1.67 0 0 1-1.055 1.055L17 19.5l1.084.361c.498.166.889.557 '
    '1.055 1.055L19.5 22l.361-1.084a1.67 1.67 0 0 1 1.055-1.055z"/>'
    "</g></svg>"
)

# Hugeicons AlertCircleIcon (24x24 stroke-rounded, inherits currentColor)
ALERT_CIRCLE_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="1em" height="1em" '
    'viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
    '<g fill="none" stroke="currentColor" stroke-linecap="round" '
    'stroke-linejoin="round" stroke-width="1.5">'
    '<circle cx="12" cy="12" r="10"/>'
    '<path d="M12 8v4"/>'
    '<path d="M12 16h.01"/>'
    "</g></svg>"
)

# Pure-CSS 3-dots loading indicator while generating a reply
LOADING_DOTS_HTML = (
    '<div class="pi-dots-loader" role="status" aria-live="polite" aria-label="Loading">'
    "<span></span><span></span><span></span>"
    "</div>"
)

THEME_ICONS: dict[str, str] = {
    "system": ":material/desktop_windows:",
    "dark": ":material/dark_mode:",
    "light": ":material/light_mode:",
}

UI_COPY: dict[str, dict[str, object]] = {
    "en": {
        "welcome_title": "Improve your prompt",
        "disclaimer": (
            "This model was designed for a university project. "
            "It could be not as accurate as you expect."
        ),
        "examples_heading": "Try an example",
        "chat_placeholder": "Describe your task or paste a draft prompt…",
        "sources_label": "Sources",
        "sources_empty": (
            "No sources attached for this response."
        ),
        "examples": [
            {
                "title": "Write a story",
                "description": "Turn 'write me a story about a dragon' into a rich prompt",
                "prompt": "write me a story about a dragon",
            },
            {
                "title": "Code help",
                "description": "Shape a vague bug report into a clear debugging prompt",
                "prompt": "help me debug why my Python API endpoint is returning 500 errors",
            },
            {
                "title": "Business email",
                "description": "Turn a quick note into a structured client follow-up prompt",
                "prompt": "write a polite follow-up email to a client after a product demo",
            },
            {
                "title": "Study plan",
                "description": "Expand a learning goal into a structured weekly study prompt",
                "prompt": "create a 4-week study plan to learn SQL and data modeling",
            },
        ],
    },
}


def _clear_compare_toggles() -> None:
    """Reset per-message Compare toggle keys before widgets are instantiated."""
    for key in list(st.session_state.keys()):
        if isinstance(key, str) and key.startswith("compare_toggle_"):
            del st.session_state[key]


def _init_session_state() -> None:
    """Initialize Streamlit session state keys once per session."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "last_uploads" not in st.session_state:
        st.session_state.last_uploads = []
    if "pending_example_prompt" not in st.session_state:
        st.session_state.pending_example_prompt = None
    if "pending_regenerate_idx" not in st.session_state:
        st.session_state.pending_regenerate_idx = None
    if "is_generating" not in st.session_state:
        st.session_state.is_generating = False
    if "active_job_id" not in st.session_state:
        st.session_state.active_job_id = None
    if "active_chat_id" not in st.session_state:
        st.session_state.active_chat_id = None
    if "active_chat_lang" not in st.session_state:
        st.session_state.active_chat_lang = None
    if "selected_prompt_idx" not in st.session_state:
        st.session_state.selected_prompt_idx = None
    if "prompt_panel_open" not in st.session_state:
        st.session_state.prompt_panel_open = False
    if "confirm_delete_chat_id" not in st.session_state:
        st.session_state.confirm_delete_chat_id = None
    if "history_warning" not in st.session_state:
        st.session_state.history_warning = None
    if "prefs_warning" not in st.session_state:
        st.session_state.prefs_warning = None
    if "toggle_thinking" not in st.session_state:
        st.session_state.toggle_thinking = False
    if "toggle_web_search" not in st.session_state:
        st.session_state.toggle_web_search = False
    if "pending_voice_transcript" not in st.session_state:
        st.session_state.pending_voice_transcript = None
    if "voice_error" not in st.session_state:
        st.session_state.voice_error = None
    if "sidebar_repo_url" not in st.session_state:
        st.session_state.sidebar_repo_url = ""
    if "sidebar_github_token" not in st.session_state:
        st.session_state.sidebar_github_token = ""
    if "_pending_cookie_js" not in st.session_state:
        st.session_state._pending_cookie_js = None
    if "auth_user" not in st.session_state:
        st.session_state.auth_user = None
    if "auth_token" not in st.session_state:
        st.session_state.auth_token = None
    if "active_page" not in st.session_state:
        st.session_state.active_page = "chat"
    if "prompt_settings" not in st.session_state:
        st.session_state.prompt_settings = {
            "personality": "",
            "extra_constraints": "",
            "reply_structure": "",
        }
    if "ui_theme_mode" not in st.session_state:
        try:
            saved_theme = load_theme_pref()
        except Exception:
            saved_theme = "system"
        st.session_state.ui_theme_mode = normalize_theme_mode(saved_theme)

    # Sync generating flag with active background job (never leave stale lock)
    active_job_id = st.session_state.get("active_job_id")
    if active_job_id:
        job = _get_generation_jobs().get(str(active_job_id))
        if job is None:
            st.session_state.active_job_id = None
            st.session_state.is_generating = False
        elif job.get("status") == "running":
            st.session_state.is_generating = True
        else:
            st.session_state.is_generating = False
    elif st.session_state.is_generating and st.session_state.pending_regenerate_idx is None:
        st.session_state.is_generating = False

    # Restore authenticated session across browser refreshes via browser cookie (or query_params fallback)
    if st.session_state.auth_user is None:
        cookie_token = ""
        try:
            raw_cookie = st.context.cookies.get("piai_session")
            if isinstance(raw_cookie, str):
                cookie_token = raw_cookie.strip()
        except Exception:
            cookie_token = ""
        qp_token = cookie_token or str(st.query_params.get("session") or "").strip()
        if qp_token:
            try:
                restored = get_user_by_session_token(qp_token)
            except Exception:
                restored = None
            if restored is not None:
                st.session_state.auth_user = {
                    "id": int(restored["id"]),
                    "username": str(restored["username"]),
                }
                st.session_state.auth_token = qp_token
                try:
                    st.session_state.prompt_settings = load_user_settings(int(restored["id"]))
                except Exception:
                    st.session_state.prompt_settings = {
                        "personality": "",
                        "extra_constraints": "",
                        "reply_structure": "",
                    }
            else:
                st.query_params.pop("session", None)


def _reset_chat() -> None:
    """Clear conversation history, active chat, and in-session uploads."""
    st.session_state.messages = []
    st.session_state.last_uploads = []
    st.session_state.pending_example_prompt = None
    st.session_state.pending_regenerate_idx = None
    st.session_state.is_generating = False
    st.session_state.active_job_id = None
    st.session_state.active_chat_id = None
    st.session_state.active_chat_lang = None
    st.session_state.selected_prompt_idx = None
    st.session_state.prompt_panel_open = False
    st.session_state.confirm_delete_chat_id = None
    _clear_compare_toggles()


def _queue_example_prompt(example_prompt: str) -> None:
    """Stage an example prompt to run once on the current rerun."""
    st.session_state.pending_example_prompt = example_prompt


def _queue_regenerate(msg_idx: int) -> None:
    """Stage regeneration for the specified assistant message index."""
    st.session_state.pending_regenerate_idx = msg_idx
    st.session_state.is_generating = True


def _on_theme_change() -> None:
    """Persist the selected System/Dark/Light theme preference without backend calls."""
    selected = normalize_theme_mode(st.session_state.get("ui_theme_mode"))
    try:
        save_theme_pref(selected)
        st.session_state.prefs_warning = None
    except Exception:
        st.session_state.prefs_warning = "Could not save theme preference."


def _current_user_id() -> int | None:
    """Return the logged-in user's integer ID, or None if logged out."""
    user = st.session_state.get("auth_user")
    if isinstance(user, dict) and user.get("id") is not None:
        return int(user["id"])
    return None


def _clear_user_session_data() -> None:
    """Clear all per-user session state (chats, uploads, settings, tokens) on login/logout."""
    _reset_chat()
    st.session_state.sidebar_repo_url = ""
    st.session_state.sidebar_github_token = ""
    st.session_state.history_warning = None
    st.session_state.prefs_warning = None
    st.session_state.prompt_settings = {
        "personality": "",
        "extra_constraints": "",
        "reply_structure": "",
    }
    for key in ("setting_personality", "setting_extra_constraints", "setting_reply_structure"):
        st.session_state.pop(key, None)


def _complete_login(user: dict[str, object]) -> None:
    """Establish a clean authenticated session, persist a refresh token, and load SQLite settings."""
    _clear_user_session_data()
    user_id = int(user["id"])
    st.session_state.auth_user = {"id": user_id, "username": str(user["username"])}
    try:
        token = create_session_token(user_id)
        st.session_state.auth_token = token
        st.query_params["session"] = token
        st.session_state._pending_cookie_js = (
            f"<script>document.cookie='piai_session={token}; path=/; max-age=2592000; SameSite=Lax';</script>"
        )
    except Exception:
        st.session_state.auth_token = None
    try:
        st.session_state.prompt_settings = load_user_settings(user_id)
    except Exception:
        st.session_state.prompt_settings = {
            "personality": "",
            "extra_constraints": "",
            "reply_structure": "",
        }
    st.session_state.active_page = "chat"


def _logout_user() -> None:
    """Log out the current user, revoke session token, and clear all session state."""
    token = str(st.session_state.get("auth_token") or st.query_params.get("session") or "").strip()
    if token:
        try:
            delete_session_token(token)
        except Exception:
            pass
    st.query_params.pop("session", None)
    st.session_state._pending_cookie_js = (
        "<script>document.cookie='piai_session=; path=/; max-age=0; SameSite=Lax';</script>"
    )
    _clear_user_session_data()
    st.session_state.auth_user = None
    st.session_state.auth_token = None
    st.session_state.active_page = "account"


def _on_settings_change() -> None:
    """Persist prompt settings (personality, extra_constraints, reply_structure) for the logged-in user."""
    user_id = _current_user_id()
    updated = {
        "personality": str(st.session_state.get("setting_personality") or "").strip(),
        "extra_constraints": str(st.session_state.get("setting_extra_constraints") or "").strip(),
        "reply_structure": str(st.session_state.get("setting_reply_structure") or "").strip(),
    }
    st.session_state.prompt_settings = updated
    if user_id is None:
        return
    try:
        save_user_settings(
            user_id,
            personality=updated["personality"],
            extra_constraints=updated["extra_constraints"],
            reply_structure=updated["reply_structure"],
        )
        st.session_state.prefs_warning = None
    except Exception:
        st.session_state.prefs_warning = "Could not save prompt settings."


def _reset_prompt_settings() -> None:
    """Reset personality, extra_constraints, and reply_structure to defaults for the logged-in user."""
    user_id = _current_user_id()
    st.session_state.prompt_settings = {
        "personality": "",
        "extra_constraints": "",
        "reply_structure": "",
    }
    st.session_state.setting_personality = ""
    st.session_state.setting_extra_constraints = ""
    st.session_state.setting_reply_structure = ""
    if user_id is None:
        return
    try:
        reset_user_settings(user_id)
        st.session_state.prefs_warning = None
    except Exception:
        st.session_state.prefs_warning = "Could not reset prompt settings."


def _open_page(page: str) -> None:
    """Switch between 'chat', 'settings', and 'account' views without cancelling background jobs."""
    st.session_state.prompt_panel_open = False
    if page in ("chat", "settings", "account"):
        st.session_state.active_page = page
    else:
        st.session_state.active_page = "chat"


def _toggle_prompt_panel() -> None:
    """Toggle the Generated Prompt header panel without cancelling background jobs."""
    st.session_state.prompt_panel_open = not bool(st.session_state.get("prompt_panel_open", False))


def _close_prompt_panel() -> None:
    """Close the Generated Prompt header panel."""
    st.session_state.prompt_panel_open = False


def _generated_prompt_tooltip() -> str:
    """Return the localized tooltip for the Generated Prompt header icon."""
    lang = str(st.session_state.get("active_chat_lang") or "en").strip().lower()
    if lang == "tr":
        return "Oluşturulan istem"
    return "Generated prompt"


def _load_saved_chat(chat_id: str) -> None:
    """Load a saved chat belonging to the logged-in user into session_state."""
    user_id = _current_user_id()
    if user_id is None:
        return
    try:
        chat = get_user_chat(user_id, chat_id)
    except Exception:
        st.session_state.history_warning = "Could not load the selected chat."
        return

    if chat is None:
        st.session_state.history_warning = "Selected chat is no longer available."
        return

    _clear_compare_toggles()
    st.session_state.active_page = "chat"
    st.session_state.history_warning = None
    st.session_state.messages = [dict(msg) for msg in chat.get("messages", [])]
    st.session_state.last_uploads = []
    st.session_state.active_chat_id = chat["id"]
    st.session_state.pending_example_prompt = None
    st.session_state.pending_regenerate_idx = None
    st.session_state.is_generating = False
    st.session_state.selected_prompt_idx = None
    st.session_state.prompt_panel_open = False
    st.session_state.confirm_delete_chat_id = None

    saved_lang = str(chat.get("language") or "")
    st.session_state.active_chat_lang = saved_lang or None


def _request_delete_chat(chat_id: str) -> None:
    """Stage a two-click delete confirmation for the given chat."""
    st.session_state.confirm_delete_chat_id = chat_id


def _cancel_delete_chat() -> None:
    """Cancel pending chat deletion."""
    st.session_state.confirm_delete_chat_id = None


def _confirm_delete_chat(chat_id: str) -> None:
    """Delete the confirmed chat for the logged-in user and reset active state if open."""
    user_id = _current_user_id()
    if user_id is None:
        return
    try:
        delete_user_chat(user_id, chat_id)
        st.session_state.history_warning = None
    except Exception:
        st.session_state.history_warning = "Could not delete chat history entry."
        return

    if st.session_state.active_chat_id == chat_id:
        _reset_chat()
    else:
        st.session_state.confirm_delete_chat_id = None


def _render_recent_chats() -> None:
    """Render Claude-style borderless Pinned & Recents chat list for the logged-in user."""
    user_id = _current_user_id()
    if user_id is None:
        return

    recent_chats: list[dict[str, object]] = []
    try:
        recent_chats = list_user_chats(user_id)[:MAX_RECENT_CHATS]
    except Exception:
        st.session_state.history_warning = "Could not read saved chat history."

    if st.session_state.history_warning:
        st.warning(st.session_state.history_warning)

    if not recent_chats:
        st.caption("No saved chats yet.")
        return

    action = render_sidebar_chats(
        recent_chats,
        active_id=st.session_state.active_chat_id,
        key="sidebar_chat_list",
    )
    if not action:
        return

    act_type = action.get("type")
    chat_id = action.get("id", "")
    if act_type == "select":
        _load_saved_chat(chat_id)
        st.rerun()
    elif act_type == "toggle_pin":
        try:
            toggle_pin_user_chat(user_id, chat_id)
            st.session_state.history_warning = None
        except Exception:
            st.session_state.history_warning = "Could not update pinned state."
        st.rerun()
    elif act_type == "rename":
        new_title = action.get("title", "").strip()
        if new_title:
            try:
                rename_user_chat(user_id, chat_id, new_title)
                st.session_state.history_warning = None
            except Exception:
                st.session_state.history_warning = "Could not rename chat."
        st.rerun()
    elif act_type == "delete":
        _confirm_delete_chat(chat_id)
        st.rerun()


def _latest_assistant_has_warnings() -> bool:
    """Return True if the latest non-greeting assistant message has any warnings."""
    messages = st.session_state.get("messages") or []
    for msg in reversed(messages):
        if msg.get("role") == "assistant" and not msg.get("is_greeting"):
            return bool(msg.get("warnings"))
    return False


def _render_theme_switcher() -> None:
    """Render the Generated Prompt icon, Account icon, and System/Dark/Light pill at the top-right."""
    user = st.session_state.get("auth_user")
    is_account = st.session_state.get("active_page") in ("account", "settings")
    is_prompt_open = bool(st.session_state.get("prompt_panel_open", False))
    is_generating = bool(st.session_state.get("is_generating", False))
    has_warnings = _latest_assistant_has_warnings()
    if has_warnings:
        st.markdown(
            "<style>.st-key-nav_prompt_button button::after{"
            'content:"";position:absolute;top:4px;right:4px;width:8px;height:8px;'
            "border-radius:999px;background-color:var(--warning);"
            "border:1.5px solid var(--surface);pointer-events:none;}</style>",
            unsafe_allow_html=True,
        )
    with st.container(key="pi_theme_switcher", horizontal=True, vertical_alignment="center"):
        if isinstance(user, dict):
            st.button(
                "",
                key="nav_prompt_button",
                type="primary" if is_prompt_open else "secondary",
                help=_generated_prompt_tooltip(),
                on_click=_toggle_prompt_panel,
            )
            st.button(
                "",
                icon=":material/person:",
                key="nav_account_button",
                type="primary" if is_account else "secondary",
                help=f"Account & Settings ({user.get('username', '')})",
                on_click=_open_page,
                args=("chat" if is_account else "account",),
            )
        st.segmented_control(
            "Theme",
            options=["system", "dark", "light"],
            format_func=lambda mode: THEME_ICONS[mode],
            selection_mode="single",
            required=True,
            key="ui_theme_mode",
            label_visibility="collapsed",
            width="content",
            on_change=_on_theme_change,
        )


def _build_chat_share_markdown(
    messages: Sequence[dict[str, object]],
    *,
    title: str = "PIAI Chat",
    stamp: str | None = None,
) -> tuple[bytes, str]:
    """Export the logged-in user's current chat (with generated prompts) as Markdown; never includes tokens."""
    safe_title = (title or "PIAI Chat").strip() or "PIAI Chat"
    lines: list[str] = [f"# {safe_title}", ""]
    for msg in messages:
        role = str(msg.get("role") or "").strip().lower()
        content = str(msg.get("content") or "").strip()
        if not content or msg.get("error"):
            continue
        if role == "user":
            lines.extend(["## User", "", content, ""])
        elif role == "assistant":
            if msg.get("is_greeting"):
                lines.extend(["## PIAI", "", content, ""])
            else:
                lines.extend(["## PIAI — Generated Prompt", "", content, ""])
    ts = stamp or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return "\n".join(lines).strip().encode("utf-8"), f"piai_chat_{ts}.md"


def _render_sidebar() -> tuple[str, str]:
    """Render sidebar controls and return (repo_url, github_token)."""
    with st.sidebar:
        st.button(
            "＋ New chat",
            key="new_chat_button",
            width="stretch",
            on_click=_reset_chat,
        )

        if _current_user_id() is not None and st.session_state.get("messages"):
            first_user = next(
                (
                    str(m.get("content") or "").strip()
                    for m in st.session_state.messages
                    if m.get("role") == "user" and str(m.get("content") or "").strip()
                ),
                "PIAI Chat",
            )
            share_bytes, share_name = _build_chat_share_markdown(
                st.session_state.messages,
                title=first_user[:80],
            )
            st.download_button(
                "Share chat (.md)",
                data=share_bytes,
                file_name=share_name,
                mime="text/markdown",
                key="share_chat_md_button",
                width="stretch",
            )

        _render_recent_chats()

        st.divider()

        repo_url = st.text_input(
            "Repository URL (optional)",
            placeholder="https://github.com/owner/repo",
            key="sidebar_repo_url",
            help="Optional GitHub repo URL fetched by the RAG pipeline.",
        )
        github_token = st.text_input(
            "GitHub Token (optional, read-only)",
            type="password",
            placeholder="ghp_...",
            key="sidebar_github_token",
            help="Optional read-only GitHub token for private repos or higher rate limits. Kept in memory only (never saved to SQLite).",
        )

    return repo_url.strip(), github_token.strip()


def _is_http_url(value: str) -> bool:
    """Return True when value is an http:// or https:// URL."""
    cleaned = value.strip().lower()
    return cleaned.startswith("http://") or cleaned.startswith("https://")


def _render_sources_panel(sources: list[dict[str, str]]) -> None:
    """Render collapsible Sources panel with clickable links beneath an assistant answer."""
    copy = UI_COPY["en"]
    with st.expander(str(copy["sources_label"]), expanded=False):
        if sources:
            for item in sources:
                title = str(item.get("title") or item.get("id") or "Source").strip()
                url = str(item.get("url") or "").strip()
                summary = str(item.get("summary") or "").strip()
                if _is_http_url(url):
                    line = f"- [{title}]({url})"
                else:
                    line = f"- **{title}**"
                if summary:
                    line = f"{line} — {summary}"
                st.markdown(line)
        else:
            st.caption(str(copy["sources_empty"]))


def _render_warnings_panel(warnings: list[str]) -> None:
    """Render any backend warnings beneath an assistant reply."""
    for warning in warnings:
        text = str(warning or "").strip()
        if text:
            st.warning(text)


def _find_preceding_user_prompt(messages: list[dict[str, object]], idx: int) -> str | None:
    """Find the nearest preceding user message content for assistant index idx."""
    for pos in range(idx - 1, -1, -1):
        msg = messages[pos]
        if msg.get("role") == "user" and str(msg.get("content") or "").strip():
            return str(msg["content"])
    return None


def _extract_chat_submission(value: object) -> tuple[str, list[object]]:
    """Extract (text, files) from st.chat_input return value (None, str, or ChatInputValue)."""
    if value is None:
        return "", []
    if isinstance(value, str):
        return value.strip(), []

    raw_text = getattr(value, "text", None)
    if raw_text is None and isinstance(value, dict):
        raw_text = value.get("text", "")
    text = str(raw_text or "").strip()

    raw_files = getattr(value, "files", None)
    if raw_files is None and isinstance(value, dict):
        raw_files = value.get("files")
    files = list(raw_files) if raw_files else []
    return text, files


def _extract_file_names(files: Sequence[object] | None) -> list[str]:
    """Extract displayable filenames from uploaded file objects/dicts (never file bytes)."""
    if not files:
        return []
    names: list[str] = []
    for item in files:
        if isinstance(item, dict):
            name = item.get("name")
            if isinstance(name, str) and name.strip():
                names.append(Path(name.strip()).name)
            continue
        name = getattr(item, "name", None)
        if isinstance(name, str) and name.strip():
            names.append(Path(name.strip()).name)
        elif isinstance(item, str) and item.strip():
            names.append(Path(item.strip()).name)
    return names


def _build_download_payload(content: str, stamp: str, ext: str) -> tuple[bytes, str]:
    """Return UTF-8 encoded download bytes and standardized filename."""
    clean_ext = ext.lstrip(".")
    return content.encode("utf-8"), f"piai_prompt_{stamp}.{clean_ext}"


def _short_assistant_reply(message: dict[str, object]) -> str:
    """Return a concise chat reply pointing the user to the Generated Prompt header icon."""
    lang = str(message.get("lang") or st.session_state.active_chat_lang or "en").lower()
    if lang == "tr":
        return "Geliştirilmiş isteminiz hazır. Görüntülemek için sağ üstteki **Oluşturulan istem** simgesine tıklayın."
    return "Your improved prompt is ready. Click the **Generated prompt** icon in the top-right bar to view it."


def _select_prompt_panel(msg_idx: int) -> None:
    """Select which assistant message's prompt is shown in the Generated Prompt panel."""
    st.session_state.selected_prompt_idx = msg_idx


def _render_copy_button(text: str, *, key_suffix: str) -> None:
    """Render a compact one-click Copy button for an assistant response prompt."""
    payload = json.dumps(text).replace("</", "<\\/")
    btn_id = f"pi-copy-btn-{key_suffix}"
    html = f"""
    <style>html,body{{margin:0;padding:0;overflow:hidden;background:transparent;}}</style>
    <div style="display:flex;align-items:center;margin:0;padding:2px 0 0 0;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
      <button id="{btn_id}" type="button"
        style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:8px;
               border:1px solid rgba(148,163,184,0.35);background:transparent;color:rgba(148,163,184,0.95);
               font-size:12px;font-weight:500;cursor:pointer;transition:all 120ms ease;">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
          <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
          <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
        </svg>
        <span class="label">Copy prompt</span>
      </button>
    </div>
    <script>
      (function() {{
        const btn = document.getElementById({json.dumps(btn_id)});
        if (!btn) return;
        const text = {payload};
        const label = btn.querySelector('.label');
        btn.addEventListener('click', async () => {{
          let ok = false;
          try {{
            if (navigator.clipboard && navigator.clipboard.writeText) {{
              await navigator.clipboard.writeText(text);
              ok = true;
            }}
          }} catch (e) {{}}
          if (!ok) {{
            try {{
              const ta = document.createElement('textarea');
              ta.value = text;
              ta.style.position = 'fixed';
              ta.style.opacity = '0';
              document.body.appendChild(ta);
              ta.select();
              ok = document.execCommand('copy');
              document.body.removeChild(ta);
            }} catch (e) {{}}
          }}
          if (label) {{
            label.textContent = ok ? 'Copied!' : 'Copy failed';
            setTimeout(() => {{ label.textContent = 'Copy prompt'; }}, 1500);
          }}
        }});
      }})();
    </script>
    """
    if hasattr(st, "iframe"):
        st.iframe(html, height=34)
    else:
        components.html(html, height=34)


def _render_generated_prompt_panel(
    message: dict[str, object] | None,
    msg_idx: int | None,
    is_last_assistant: bool,
    original_prompt: str | None,
) -> None:
    """Render the latest generated prompt in the header panel as an editable field with downloads."""
    del is_last_assistant, original_prompt
    lang = str(st.session_state.get("active_chat_lang") or "en").strip().lower()
    content = str(message.get("content") or "") if isinstance(message, dict) else ""

    with st.container(border=False, key="pi_generated_prompt_panel"):
        if not content or msg_idx is None:
            empty_msg = (
                "Henüz oluşturulmuş bir istem yok. Geliştirilmiş bir istem oluşturmak için sohbete bir mesaj gönderin."
                if lang == "tr"
                else "No generated prompt yet. Send a message in this chat to generate an improved prompt."
            )
            st.info(empty_msg)
            return

        chat_scope = str(st.session_state.get("active_chat_id") or "draft")
        editor_key = f"generated_prompt_editor_{chat_scope}_{msg_idx}"
        edited_content = st.text_area(
            "Generated Prompt",
            value=content,
            height=360,
            key=editor_key,
            label_visibility="collapsed",
        )
        if edited_content != content and 0 <= msg_idx < len(st.session_state.messages):
            st.session_state.messages[msg_idx]["content"] = edited_content
            _persist_active_chat(lang=str(message.get("lang") or lang))
            content = edited_content

        stamp = str(
            message.get("download_stamp")
            or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        )
        md_bytes, md_name = _build_download_payload(content, stamp, "md")
        txt_bytes, txt_name = _build_download_payload(content, stamp, "txt")

        with st.container(key="pi_prompt_actions", horizontal=True, vertical_alignment="center", gap="small"):
            st.download_button(
                "Download .md",
                data=md_bytes,
                file_name=md_name,
                mime="text/markdown",
                key=f"download_md_{msg_idx}",
                width="content",
            )
            st.download_button(
                "Download .txt",
                data=txt_bytes,
                file_name=txt_name,
                mime="text/plain",
                key=f"download_txt_{msg_idx}",
                width="content",
            )

        # Info caption: display only values that are genuinely known
        msg_model = message.get("model_id") or message.get("model") or DEFAULT_MODEL_ID
        msg_lang = message.get("lang") or st.session_state.active_chat_lang
        elapsed = message.get("elapsed_seconds")

        meta_parts: list[str] = []
        if msg_model:
            model_display = MODEL_OPTIONS.get(str(msg_model), str(msg_model))
            meta_parts.append(f"Model: {model_display}")
        if msg_lang:
            lang_display = LANGUAGE_OPTIONS.get(str(msg_lang), str(msg_lang))
            meta_parts.append(f"Language: {lang_display}")
        if isinstance(elapsed, (int, float)):
            meta_parts.append(f"Response time: {elapsed:.2f}s")
        if meta_parts:
            st.caption(" · ".join(meta_parts))

        _render_warnings_panel(warnings=list(message.get("warnings") or []))
        _render_sources_panel(sources=list(message.get("sources") or []))


@st.dialog("Generated Prompt", width="large", on_dismiss=_close_prompt_panel)
def _show_generated_prompt_dialog(
    message: dict[str, object] | None,
    msg_idx: int | None,
    is_last_assistant: bool,
    original_prompt: str | None,
) -> None:
    """Modal panel opened from the top-right Generated Prompt icon."""
    _render_generated_prompt_panel(
        message=message,
        msg_idx=msg_idx,
        is_last_assistant=is_last_assistant,
        original_prompt=original_prompt,
    )


def _get_model_defaults() -> list[tuple[str, str]]:
    """Return the real default configuration values from code (read-only)."""
    return [
        ("Model", get_configured_model_id()),
        ("Personality", "None (empty)"),
        ("Constraints", "None (empty)"),
        ("Reply structure", "None (empty)"),
        ("Thinking", "Off (False)"),
        ("Web search", "Off (False)"),
    ]


def _render_model_defaults_section() -> None:
    """Render the read-only Model defaults section in Settings."""
    st.subheader("Model defaults")
    st.caption("Built-in default values used when no overrides are active.")
    with st.container(border=True, key="pi_model_defaults_panel"):
        rows = "\n".join(f"| **{label}** | `{value}` |" for label, value in _get_model_defaults())
        st.markdown(f"| Setting | Default |\n| --- | --- |\n{rows}")


def _render_account_page() -> None:
    """Render the Account page: Sign up / Log in card when logged out, or Account + Settings when logged in."""
    user = st.session_state.get("auth_user")

    if isinstance(user, dict):
        st.header("Account & Settings")
        with st.container(border=True, key="pi_account_panel"):
            st.markdown(f"Signed in as **{escape(str(user.get('username') or ''))}**")
            st.caption("Your chat history, generated prompts, and settings are stored privately for this account.")
            c_logout, c_back = st.columns([1, 1], gap="small")
            with c_logout:
                st.button(
                    "Log out",
                    icon=":material/logout:",
                    key="logout_button",
                    type="primary",
                    width="stretch",
                    on_click=_logout_user,
                )
            with c_back:
                st.button(
                    "Back to chat",
                    icon=":material/chat:",
                    key="account_back_button",
                    width="stretch",
                    on_click=_open_page,
                    args=("chat",),
                )

        st.subheader("Prompt Settings")
        st.caption(
            "Customize how prompts are generated. These preferences are sent with every request "
            "as personality, extra_constraints, and reply_structure."
        )
        current_settings = st.session_state.prompt_settings
        if "setting_personality" not in st.session_state:
            st.session_state.setting_personality = current_settings["personality"]
        if "setting_extra_constraints" not in st.session_state:
            st.session_state.setting_extra_constraints = current_settings["extra_constraints"]
        if "setting_reply_structure" not in st.session_state:
            st.session_state.setting_reply_structure = current_settings["reply_structure"]

        with st.container(border=True, key="pi_settings_panel"):
            st.text_area(
                "Personality",
                key="setting_personality",
                placeholder="e.g., Concise senior software architect, direct and pragmatic",
                help="Tone or persona guidance for the generated prompt.",
                on_change=_on_settings_change,
            )
            st.text_area(
                "Constraints",
                key="setting_extra_constraints",
                placeholder="e.g., Avoid jargon; require concrete examples; stay under 300 words",
                help="Extra rules or boundaries to include in generated prompts.",
                on_change=_on_settings_change,
            )
            st.text_area(
                "Reply structure",
                key="setting_reply_structure",
                placeholder="e.g., Start with a 2-sentence summary, then numbered steps and a checklist",
                help="Preferred formatting or section structure for replies.",
                on_change=_on_settings_change,
            )

            c_reset, c_chat = st.columns([1, 1], gap="small")
            with c_reset:
                st.button(
                    "Reset to defaults",
                    icon=":material/restart_alt:",
                    key="settings_reset_button",
                    width="stretch",
                    on_click=_reset_prompt_settings,
                )
            with c_chat:
                st.button(
                    "Back to chat",
                    icon=":material/chat:",
                    key="settings_back_button",
                    type="primary",
                    width="stretch",
                    on_click=_open_page,
                    args=("chat",),
                )

        _render_model_defaults_section()
        return

    with st.container(border=True, key="pi_auth_card"):
        st.markdown(
            '<div class="pi-auth-title">Back to PIAI</div>'
            '<div class="pi-auth-sub">Sign in or create a local account to continue</div>',
            unsafe_allow_html=True,
        )

        tab_login, tab_signup = st.tabs(["Log in", "Sign up"])

        with tab_login:
            with st.form("login_form", border=False, enter_to_submit=True):
                login_user = st.text_input(
                    "Username",
                    key="login_username",
                    placeholder="Username",
                    label_visibility="collapsed",
                    autocomplete="username",
                )
                login_pass = st.text_input(
                    "Password",
                    type="password",
                    key="login_password",
                    placeholder="Password",
                    label_visibility="collapsed",
                    autocomplete="current-password",
                )
                st.markdown('<div class="pi-auth-oauth-spacer" aria-hidden="true"></div>', unsafe_allow_html=True)
                submitted = st.form_submit_button(
                    "Log in", key="login_submit_button", type="primary", width="stretch"
                )
                if submitted:
                    authed = authenticate_user(login_user, login_pass)
                    if authed is None:
                        st.error("Invalid username or password.")
                    else:
                        _complete_login(authed)
                        st.rerun()

        with tab_signup:
            with st.form("signup_form", border=False, enter_to_submit=True):
                signup_user = st.text_input(
                    "Username",
                    key="signup_username",
                    placeholder="Username",
                    label_visibility="collapsed",
                    autocomplete="username",
                )
                signup_pass = st.text_input(
                    "Password",
                    type="password",
                    key="signup_password",
                    placeholder="Password",
                    label_visibility="collapsed",
                    autocomplete="new-password",
                )
                st.markdown('<div class="pi-auth-oauth-spacer" aria-hidden="true"></div>', unsafe_allow_html=True)
                submitted = st.form_submit_button(
                    "Create account", key="signup_submit_button", type="primary", width="stretch"
                )
                if submitted:
                    try:
                        created = create_user(signup_user, signup_pass)
                    except AccountError as exc:
                        st.error(str(exc))
                    else:
                        _complete_login(created)
                        st.rerun()


def _render_settings_page() -> None:
    """Render the dedicated Settings page for personality, constraints, and reply structure."""
    st.header("Settings")
    st.caption(
        "Customize how prompts are generated. These preferences are sent with every request "
        "as personality, extra_constraints, and reply_structure."
    )

    current_settings = st.session_state.prompt_settings
    if "setting_personality" not in st.session_state:
        st.session_state.setting_personality = current_settings["personality"]
    if "setting_extra_constraints" not in st.session_state:
        st.session_state.setting_extra_constraints = current_settings["extra_constraints"]
    if "setting_reply_structure" not in st.session_state:
        st.session_state.setting_reply_structure = current_settings["reply_structure"]

    with st.container(border=True, key="pi_settings_panel"):
        st.text_area(
            "Personality",
            key="setting_personality",
            placeholder="e.g., Concise senior software architect, direct and pragmatic",
            help="Tone or persona guidance for the generated prompt.",
            on_change=_on_settings_change,
        )
        st.text_area(
            "Constraints",
            key="setting_extra_constraints",
            placeholder="e.g., Avoid jargon; require concrete examples; stay under 300 words",
            help="Extra rules or boundaries to include in generated prompts.",
            on_change=_on_settings_change,
        )
        st.text_area(
            "Reply structure",
            key="setting_reply_structure",
            placeholder="e.g., Start with a 2-sentence summary, then numbered steps and a checklist",
            help="Preferred formatting or section structure for replies.",
            on_change=_on_settings_change,
        )

        c_reset, c_back = st.columns([1, 1], gap="small")
        with c_reset:
            st.button(
                "Reset to defaults",
                icon=":material/restart_alt:",
                key="settings_reset_button",
                width="stretch",
                on_click=_reset_prompt_settings,
            )
        with c_back:
            st.button(
                "Back to chat",
                icon=":material/chat:",
                key="settings_back_button",
                type="primary",
                width="stretch",
                on_click=_open_page,
                args=("chat",),
            )

    _render_model_defaults_section()


def _render_welcome() -> None:
    """Render centered empty-state welcome hero, active model pill, and 2x2 example cards."""
    copy = UI_COPY["en"]
    model_label = escape(get_configured_model_id())
    welcome_title = escape(str(copy["welcome_title"]))
    examples_heading = escape(str(copy["examples_heading"]))

    st.markdown(
        f"""
        <div class="pi-welcome">
            <div class="pi-welcome-mark" aria-hidden="true">{LOGO_SVG}</div>
            <div class="pi-welcome-title">{welcome_title}</div>
            <div class="pi-pill-row" aria-label="Active configuration">
                <span class="pi-pill">
                    <span class="pi-pill-dot pi-pill-dot--model" aria-hidden="true"></span>
                    {model_label}
                </span>
            </div>
        </div>
        <div class="pi-examples-heading">{examples_heading}</div>
        """,
        unsafe_allow_html=True,
    )

    examples = list(copy["examples"])
    with st.container(key="pi_example_grid"):
        for row_start in range(0, len(examples), 2):
            cols = st.columns(2, gap="small")
            for offset, col in enumerate(cols):
                idx = row_start + offset
                if idx >= len(examples):
                    continue
                card = examples[idx]
                with col:
                    st.button(
                        f"**{card['title']}**\n\n{card['description']}",
                        key=f"example_card_{idx}",
                        width="stretch",
                        wrap=True,
                        on_click=_queue_example_prompt,
                        args=(card["prompt"],),
                    )


def _persist_active_chat(lang: str) -> None:
    """Save the active conversation to SQLite strictly for the logged-in user."""
    user_id = _current_user_id()
    messages = st.session_state.messages
    if user_id is None or not messages:
        return

    chat_id = st.session_state.active_chat_id or uuid.uuid4().hex[:12]
    try:
        saved = save_user_chat(
            user_id,
            {
                "id": chat_id,
                "model": DEFAULT_MODEL,
                "language": lang,
                "messages": messages,
            },
        )
        if saved is not None:
            st.session_state.active_chat_id = saved["id"]
            st.session_state.active_chat_lang = lang
            st.session_state.history_warning = None
    except Exception:
        st.session_state.history_warning = "Could not save chat history."


_EN_GREETINGS = {
    "hi",
    "hi there",
    "hello",
    "hello there",
    "hey",
    "hey there",
    "yo",
    "greetings",
    "good morning",
    "good afternoon",
    "good evening",
}
_TR_GREETINGS = {
    "merhaba",
    "merhabalar",
    "selam",
    "selamlar",
    "günaydın",
    "gunaydin",
    "tünaydın",
    "tunaydin",
    "iyi akşamlar",
    "iyi aksamlar",
    "iyi günler",
    "iyi gunler",
    "naber",
    "ne haber",
}
_EN_THANKS = {
    "thanks",
    "thank you",
    "thank you so much",
    "thank you very much",
    "thanks a lot",
    "thanks so much",
    "many thanks",
    "thx",
    "ty",
    "ok thanks",
    "okay thanks",
    "ok thank you",
    "okay thank you",
    "great thanks",
    "awesome thanks",
    "cheers",
    "appreciated",
    "much appreciated",
}
_TR_THANKS = {
    "teşekkürler",
    "tesekkurler",
    "teşekkür ederim",
    "tesekkur ederim",
    "çok teşekkürler",
    "cok tesekkurler",
    "çok teşekkür ederim",
    "cok tesekkur ederim",
    "sağ ol",
    "sag ol",
    "sağol",
    "sagol",
    "sağ olun",
    "sag olun",
    "sağolun",
    "sagolun",
    "eyvallah",
    "tamam teşekkürler",
    "tamam tesekkurler",
    "tamam sağ ol",
    "tamam sag ol",
    "tamam sağol",
    "tamam sagol",
}
_EN_GOODBYES = {
    "bye",
    "bye bye",
    "byebye",
    "goodbye",
    "good bye",
    "see you",
    "see ya",
    "see you later",
    "take care",
    "good night",
    "goodnight",
    "cya",
}
_TR_GOODBYES = {
    "görüşürüz",
    "gorusuruz",
    "hoşça kal",
    "hosca kal",
    "hoşçakal",
    "hoscakal",
    "güle güle",
    "gule gule",
    "iyi geceler",
    "kendine iyi bak",
    "bay bay",
    "baybay",
    "bb",
}
_TR_ASCII_TABLE = str.maketrans("çğıöşü", "cgiosu")
_GREETING_APOSTROPHE_RE = re.compile(r"['’]")
_GREETING_STRIP_RE = re.compile(r"[^a-zA-ZçğıöşüÇĞİÖŞÜ\s]", re.UNICODE)

# Compositional social-phrase tables (ASCII-folded for matching; language tracked per phrase).
# Each phrase is a tuple of lowercase ASCII-folded words.
_SOCIAL_PHRASES: dict[tuple[str, str], tuple[tuple[str, ...], ...]] = {
    ("en", "greeting"): (
        ("good", "morning"),
        ("good", "afternoon"),
        ("good", "evening"),
        ("hi", "there"),
        ("hello", "there"),
        ("hey", "there"),
        ("hi",),
        ("hello",),
        ("hey",),
        ("yo",),
        ("greetings",),
        ("helo",),
        ("hllo",),
    ),
    ("tr", "greeting"): (
        ("iyi", "aksamlar"),
        ("iyi", "gunler"),
        ("ne", "haber"),
        ("merhaba",),
        ("merhabalar",),
        ("selam",),
        ("selamlar",),
        ("gunaydin",),
        ("tunaydin",),
        ("naber",),
        ("mrb",),
        ("slm",),
        ("gnydn",),
        ("selm",),
    ),
    ("en", "thanks"): (
        ("thank", "you", "so", "much"),
        ("thank", "you", "very", "much"),
        ("thanks", "so", "much"),
        ("thanks", "a", "lot"),
        ("thanks", "a", "ton"),
        ("thanks", "a", "bunch"),
        ("many", "thanks"),
        ("thank", "you"),
        ("thank", "u"),
        ("much", "appreciated"),
        ("i", "appreciate", "it"),
        ("appreciate", "it"),
        ("thanks",),
        ("thank",),
        ("thx",),
        ("ty",),
        ("tysm",),
        ("tyvm",),
        ("tnx",),
        ("thanx",),
        ("thks",),
        ("thnks",),
        ("thaks",),
        ("thankyou",),
        ("thanku",),
        ("cheers",),
        ("appreciated",),
    ),
    ("tr", "thanks"): (
        ("cok", "tesekkur", "ederim"),
        ("cok", "tesekkur", "ediyorum"),
        ("tesekkur", "ederim"),
        ("tesekkur", "ediyorum"),
        ("cok", "tesekkurler"),
        ("eline", "saglik"),
        ("ellerine", "saglik"),
        ("emegine", "saglik"),
        ("sag", "ol"),
        ("sag", "olun"),
        ("tesekkurler",),
        ("tesekkur",),
        ("tsk",),
        ("tskr",),
        ("tsklr",),
        ("tskler",),
        ("sagol",),
        ("sagolun",),
        ("sgl",),
        ("eyvallah",),
        ("eyv",),
        ("eyw",),
        ("mersi",),
    ),
    ("en", "goodbye"): (
        ("have", "a", "good", "day"),
        ("have", "a", "nice", "day"),
        ("have", "a", "great", "day"),
        ("have", "a", "good", "one"),
        ("have", "a", "nice", "evening"),
        ("have", "a", "good", "weekend"),
        ("see", "you", "later"),
        ("see", "you"),
        ("see", "ya"),
        ("take", "care"),
        ("good", "night"),
        ("good", "bye"),
        ("good", "day"),
        ("bye", "bye"),
        ("byebye",),
        ("goodbye",),
        ("goodnight",),
        ("bye",),
        ("cya",),
        ("gdbye",),
        ("gudbye",),
    ),
    ("tr", "goodbye"): (
        ("kendine", "iyi", "bak"),
        ("hosca", "kal"),
        ("gule", "gule"),
        ("iyi", "geceler"),
        ("iyi", "calismalar"),
        ("kolay", "gelsin"),
        ("bay", "bay"),
        ("gorusuruz",),
        ("hoscakal",),
        ("baybay",),
        ("bb",),
        ("grsrz",),
    ),
    ("en", "praise"): (
        ("you", "are", "the", "best"),
        ("youre", "the", "best"),
        ("you", "are", "great"),
        ("youre", "great"),
        ("you", "are", "awesome"),
        ("youre", "awesome"),
        ("you", "rock"),
        ("good", "job"),
        ("great", "job"),
        ("nice", "job"),
        ("awesome", "job"),
        ("well", "done"),
        ("nicely", "done"),
        ("nice", "work"),
        ("great", "work"),
        ("good", "work"),
        ("that", "helps"),
        ("that", "helped"),
        ("very", "helpful"),
        ("so", "helpful"),
        ("super", "helpful"),
        ("love", "it"),
        ("loved", "it"),
        ("spot", "on"),
        ("helpful",),
        ("awesome",),
        ("amazing",),
        ("brilliant",),
        ("perfect",),
        ("fantastic",),
        ("wonderful",),
    ),
    ("tr", "praise"): (
        ("cok", "isime", "yaradi"),
        ("isime", "yaradi"),
        ("helal", "olsun"),
        ("guzel", "oldu"),
        ("super", "oldu"),
        ("harika", "oldu"),
        ("cok", "guzel"),
        ("cok", "iyi"),
        ("harika",),
        ("super",),
        ("mukemmel",),
        ("aferin",),
        ("bravo",),
        ("helal",),
    ),
    ("en", "ack"): (
        ("sounds", "good"),
        ("all", "good"),
        ("got", "it"),
        ("no", "problem"),
        ("for", "the", "prompt"),
        ("for", "this", "prompt"),
        ("for", "the", "help"),
        ("for", "your", "help"),
        ("for", "the", "answer"),
        ("for", "the", "response"),
        ("for", "the", "reply"),
        ("for", "everything"),
        ("for", "this"),
        ("for", "that"),
        ("so", "much"),
        ("very", "much"),
        ("a", "lot"),
        ("a", "ton"),
        ("a", "bunch"),
        ("ok",),
        ("okay",),
        ("k",),
        ("alright",),
        ("cool",),
        ("nice",),
        ("great",),
        ("gotcha",),
        ("np",),
        ("sure",),
        ("yep",),
        ("yup",),
        ("yeah",),
        ("man",),
        ("bro",),
        ("mate",),
        ("buddy",),
        ("dude",),
        ("friend",),
        ("piai",),
        ("bot",),
        ("assistant",),
        ("again",),
    ),
    ("tr", "ack"): (
        ("her", "sey", "icin"),
        ("prompt", "icin"),
        ("istem", "icin"),
        ("yardim", "icin"),
        ("yardimin", "icin"),
        ("yardiminiz", "icin"),
        ("cevap", "icin"),
        ("yanit", "icin"),
        ("bunun", "icin"),
        ("tamam",),
        ("tamamdir",),
        ("peki",),
        ("oldu",),
        ("anladim",),
        ("guzel",),
        ("dostum",),
        ("hocam",),
        ("abi",),
        ("kardesim",),
        ("arkadasim",),
        ("piai",),
        ("asistan",),
        ("tekrar",),
        ("cok",),
    ),
}

# Canonical words eligible for 1-edit typo tolerance (length >= 5 to avoid matching short commands).
_SOCIAL_FUZZY_WORDS = {
    "hello",
    "greetings",
    "thanks",
    "thank",
    "cheers",
    "appreciated",
    "goodbye",
    "goodnight",
    "awesome",
    "amazing",
    "brilliant",
    "perfect",
    "fantastic",
    "wonderful",
    "helpful",
    "merhaba",
    "merhabalar",
    "selam",
    "selamlar",
    "gunaydin",
    "tunaydin",
    "naber",
    "tesekkur",
    "tesekkurler",
    "sagol",
    "sagolun",
    "eyvallah",
    "gorusuruz",
    "hoscakal",
    "harika",
    "mukemmel",
}

_SMALL_TALK_REPLIES: dict[tuple[str, str], str] = {
    ("en", "greeting"): "Hi! What request, document, or repository would you like PIAI to turn into a structured prompt?",
    ("tr", "greeting"): "Merhaba! PIAI'nin yapılandırılmış bir isteme dönüştürmesini istediğiniz görev, belge veya depo nedir?",
    ("en", "thanks"): "You're welcome! Let me know if you'd like to improve another prompt.",
    ("tr", "thanks"): "Rica ederim! Başka bir istemi geliştirmek isterseniz buradayım.",
    ("en", "goodbye"): "Goodbye! Come back anytime you need help crafting a prompt.",
    ("tr", "goodbye"): "Görüşürüz! Başka bir istem hazırlamak istediğinizde tekrar beklerim.",
    ("en", "praise"): "Glad that helped! Let me know if you'd like to improve another prompt.",
    ("tr", "praise"): "Yardımcı olmasına sevindim! Başka bir istemi geliştirmek isterseniz buradayım.",
}


def _is_non_prompt_assistant_message(message: dict[str, object]) -> bool:
    """Return True if an assistant message is a greeting/small-talk/intro reply rather than a generated prompt."""
    if message.get("is_greeting"):
        return True
    content = str(message.get("content") or "").strip()
    if not content:
        return True
    return content in _SMALL_TALK_REPLIES.values() or content in (_EN_INTRO_REPLY, _TR_INTRO_REPLY)

# Flattened phrase index sorted longest-first for greedy compositional matching.
_SORTED_SOCIAL_PHRASES: tuple[tuple[tuple[str, ...], str, str], ...] = tuple(
    sorted(
        (
            (phrase, lang, kind)
            for (lang, kind), phrases in _SOCIAL_PHRASES.items()
            for phrase in phrases
        ),
        key=lambda item: len(item[0]),
        reverse=True,
    )
)

_EN_IDENTITY_HELP = {
    "who are you",
    "what are you",
    "what is piai",
    "whats piai",
    "what can you do",
    "what do you do",
    "how can you help",
    "how can you help me",
    "how do you help",
    "how do you help me",
    "how does this work",
    "how does piai work",
    "what can you help with",
    "what can you help me with",
    "can you help me",
    "help",
    "help me",
    "introduce yourself",
    "tell me about yourself",
}
_TR_IDENTITY_HELP = {
    "sen kimsin",
    "kimsin",
    "kimsin sen",
    "nesin",
    "sen nesin",
    "piai nedir",
    "piai ne",
    "piai ne yapar",
    "ne yapabilirsin",
    "neler yapabilirsin",
    "ne yapıyorsun",
    "ne yapiyorsun",
    "nasıl yardımcı olabilirsin",
    "nasil yardimci olabilirsin",
    "bana nasıl yardımcı olabilirsin",
    "bana nasil yardimci olabilirsin",
    "nasıl yardım edebilirsin",
    "nasil yardim edebilirsin",
    "bana nasıl yardım edebilirsin",
    "bana nasil yardim edebilirsin",
    "ne konuda yardımcı olabilirsin",
    "ne konuda yardimci olabilirsin",
    "yardım",
    "yardim",
    "kendini tanıt",
    "kendini tanit",
    "kendinden bahset",
}

_EN_INTRO_REPLY = (
    "I'm PIAI, a prompt-improvement assistant. Share a rough task, upload a document, "
    "or attach a GitHub repository, and I'll turn it into a clear, structured prompt "
    "you can use with any coding agent."
)
_TR_INTRO_REPLY = (
    "Ben PIAI, bir istem (prompt) geliştirme asistanıyım. Ham görevinizi yazın, "
    "bir belge yükleyin veya bir GitHub deposu ekleyin; herhangi bir kodlama ajanıyla "
    "kullanabileceğiniz net ve yapılandırılmış bir isteme dönüştüreyim."
)


def _normalize_instant_query(prompt: str) -> str:
    raw = _GREETING_APOSTROPHE_RE.sub("", (prompt or "").strip().lower())
    cleaned = _GREETING_STRIP_RE.sub(" ", raw)
    return " ".join(cleaned.split())


def _fold_tr(text: str) -> str:
    return text.translate(_TR_ASCII_TABLE)


def _collapse_repeats(token: str) -> str:
    return re.sub(r"(.)\1+", r"\1", token)


def _is_edit_distance_at_most_one(a: str, b: str) -> bool:
    """Return True if Levenshtein distance between ``a`` and ``b`` is <= 1."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la == lb:
        return sum(ca != cb for ca, cb in zip(a, b)) <= 1
    # Ensure a is the shorter string
    if la > lb:
        a, b = b, a
        la, lb = lb, la
    i = j = diffs = 0
    while i < la and j < lb:
        if a[i] == b[j]:
            i += 1
            j += 1
        else:
            diffs += 1
            if diffs > 1:
                return False
            j += 1
    return True


def _social_word_matches(token: str, target: str) -> bool:
    """Return True if an ASCII-folded token matches a target social word (exact, repeat-collapsed, or 1-edit typo)."""
    if token == target:
        return True
    collapsed_tok = _collapse_repeats(token)
    collapsed_tgt = _collapse_repeats(target)
    if collapsed_tok == collapsed_tgt:
        return True
    if target in _SOCIAL_FUZZY_WORDS and len(token) >= 4:
        if _is_edit_distance_at_most_one(token, target) or _is_edit_distance_at_most_one(
            collapsed_tok, collapsed_tgt
        ):
            return True
    return False


def _match_social_phrases(tokens: list[str]) -> list[tuple[str, str]] | None:
    """Return list of (lang, kind) segments if ALL tokens are covered by social phrases, else None."""
    if not tokens or len(tokens) > 12:
        return None
    n = len(tokens)
    pos = 0
    matched: list[tuple[str, str]] = []
    while pos < n:
        found: tuple[int, str, str] | None = None
        for phrase, lang, kind in _SORTED_SOCIAL_PHRASES:
            plen = len(phrase)
            if pos + plen > n:
                continue
            if all(_social_word_matches(tokens[pos + i], phrase[i]) for i in range(plen)):
                found = (plen, lang, kind)
                break
        if found is None:
            return None
        plen, lang, kind = found
        matched.append((lang, kind))
        pos += plen
    return matched


def _detect_pure_greeting(
    prompt: str,
    *,
    uploads: Sequence[object] | None = None,
    repo_url: str | None = None,
) -> tuple[str, str] | None:
    """Return (lang, reply) when the entire message consists of EN/TR social phrases (greetings, thanks, goodbyes, well-wishes, praise, acknowledgements) with no uploads/repo, else None."""
    if uploads or (repo_url or "").strip():
        return None
    normalized = _normalize_instant_query(prompt)
    if not normalized:
        return None
    folded = _fold_tr(normalized)
    tokens = folded.split()

    segments = _match_social_phrases(tokens)
    if not segments:
        return None

    # Require at least one primary social intent (not bare acknowledgements/address words alone)
    primary_kinds = {kind for _lang, kind in segments if kind != "ack"}
    if not primary_kinds:
        return None

    # Pick language: prefer TR if any primary segment is TR or original text has Turkish characters
    has_tr_segment = any(lang == "tr" for lang, kind in segments if kind != "ack") or any(
        ch in "çğıöşü" for ch in normalized
    )
    reply_lang = "tr" if has_tr_segment else "en"

    # Pick reply type by priority: goodbye > thanks > praise > greeting
    for candidate_kind in ("goodbye", "thanks", "praise", "greeting"):
        if candidate_kind in primary_kinds:
            return (reply_lang, _SMALL_TALK_REPLIES[(reply_lang, candidate_kind)])
    return None


def _detect_identity_or_help(
    prompt: str,
    *,
    uploads: Sequence[object] | None = None,
    repo_url: str | None = None,
) -> tuple[str, str] | None:
    """Return (lang, reply) for pure EN/TR identity/help questions with no uploads or repo URL."""
    if uploads or (repo_url or "").strip():
        return None
    normalized = _normalize_instant_query(prompt)
    if not normalized:
        return None
    candidates = [normalized]
    for prefix in sorted(_EN_GREETINGS | _TR_GREETINGS, key=len, reverse=True):
        if normalized.startswith(prefix + " "):
            candidates.append(normalized[len(prefix) + 1 :].strip())
            break
    for cand in candidates:
        if cand in _EN_IDENTITY_HELP:
            return ("en", _EN_INTRO_REPLY)
        if cand in _TR_IDENTITY_HELP:
            return ("tr", _TR_INTRO_REPLY)
    return None


@st.cache_resource
def _get_generation_jobs() -> dict[str, dict[str, object]]:
    """Process-wide registry of background generation jobs that survive reruns/navigation."""
    return {}


@st.cache_resource
def _get_generation_lock() -> threading.Lock:
    """Lock protecting access to `_get_generation_jobs()`."""
    return threading.Lock()


def _consume_completed_job() -> bool:
    """If the active background job has finished, apply its result ONLY to the user and chat that started it."""
    job_id = st.session_state.get("active_job_id")
    if not job_id:
        return False
    current_user = st.session_state.get("current_user")
    current_user_id = current_user.get("id") if isinstance(current_user, dict) else None
    current_chat_id = st.session_state.get("active_chat_id")

    jobs = _get_generation_jobs()
    lock = _get_generation_lock()
    with lock:
        job = jobs.get(str(job_id))
        if job is None:
            st.session_state.active_job_id = None
            st.session_state.is_generating = False
            return False
        if job.get("user_id") != current_user_id:
            # Never leak a job across users
            st.session_state.active_job_id = None
            st.session_state.is_generating = False
            return False
        if job.get("status") == "running":
            st.session_state.is_generating = True
            return False
        finished_job = jobs.pop(str(job_id), None)

    st.session_state.active_job_id = None
    st.session_state.is_generating = False
    if not finished_job:
        return False

    result_msg = finished_job.get("result")
    replace_idx = finished_job.get("replace_idx")
    lang = str(finished_job.get("lang") or "en")
    job_user_id = finished_job.get("user_id")
    job_chat_id = finished_job.get("chat_id")
    if isinstance(result_msg, dict):
        if job_chat_id == current_chat_id:
            if isinstance(replace_idx, int) and 0 <= replace_idx < len(st.session_state.messages):
                st.session_state.messages[replace_idx] = result_msg
                st.session_state.selected_prompt_idx = replace_idx
            else:
                st.session_state.messages.append(result_msg)
                st.session_state.selected_prompt_idx = len(st.session_state.messages) - 1
            if not result_msg.get("error"):
                _persist_active_chat(lang=lang)
        elif job_user_id is not None and not result_msg.get("error"):
            # User switched chats mid-generation: save ONLY to the originating user & chat
            base_messages = list(finished_job.get("base_messages") or [])
            if isinstance(replace_idx, int) and 0 <= replace_idx < len(base_messages):
                base_messages[replace_idx] = result_msg
            else:
                base_messages.append(result_msg)
            try:
                save_user_chat(
                    int(job_user_id),
                    {
                        "id": job_chat_id,
                        "model": DEFAULT_MODEL,
                        "language": lang,
                        "messages": base_messages,
                    },
                )
            except Exception:
                pass
    return True


@st.fragment(run_every="0.5s")
def _poll_active_generation() -> None:
    """Poll the active background job every 0.5s, show 3-dot loader, and rerun app when done."""
    job_id = st.session_state.get("active_job_id")
    if not job_id:
        return
    job = _get_generation_jobs().get(str(job_id))
    if job is None or job.get("status") != "running":
        st.rerun(scope="app")
        return
    st.markdown(LOADING_DOTS_HTML, unsafe_allow_html=True)


def _run_assistant_turn(
    prompt: str,
    thinking: bool,
    web_search: bool,
    repo_url: str,
    uploads: list[object],
    replace_idx: int | None = None,
    github_token: str = "",
) -> None:
    """Detect pure greetings or identity/help questions instantly, else launch background generation job."""
    instant = _detect_pure_greeting(
        prompt, uploads=uploads, repo_url=repo_url
    ) or _detect_identity_or_help(prompt, uploads=uploads, repo_url=repo_url)
    if instant is not None and replace_idx is None:
        greet_lang, greet_reply = instant
        st.session_state.messages.append(
            {
                "role": "assistant",
                "content": greet_reply,
                "is_greeting": True,
                "sources": [],
                "warnings": [],
                "lang": greet_lang,
            }
        )
        st.session_state.is_generating = False
        _persist_active_chat(lang=greet_lang)
        st.rerun()
        return

    lang = detect_language(prompt)
    current_settings = dict(st.session_state.get("prompt_settings") or {})
    improver_kwargs: dict[str, object] = {
        "request": prompt,
        "lang": lang,
        "thinking": thinking,
        "web_search": web_search,
        "personality": str(current_settings.get("personality") or ""),
        "extra_constraints": str(current_settings.get("extra_constraints") or ""),
        "reply_structure": str(current_settings.get("reply_structure") or ""),
        "uploads": list(uploads) if uploads else None,
        "repo_url": repo_url or None,
    }
    if github_token:
        improver_kwargs["github_token"] = github_token

    current_user = st.session_state.get("current_user")
    user_id = current_user.get("id") if isinstance(current_user, dict) else None
    chat_id = st.session_state.get("active_chat_id")
    base_messages = [dict(m) for m in st.session_state.get("messages", [])]

    jobs = _get_generation_jobs()
    lock = _get_generation_lock()
    with lock:
        # Block duplicate concurrent runs for the same session or (user_id, chat_id)
        existing_id = st.session_state.get("active_job_id")
        if existing_id and jobs.get(str(existing_id), {}).get("status") == "running":
            st.session_state.is_generating = True
            return
        for existing_job in jobs.values():
            if (
                existing_job.get("status") == "running"
                and existing_job.get("user_id") == user_id
                and existing_job.get("chat_id") == chat_id
            ):
                st.session_state.is_generating = True
                return

        job_id = uuid.uuid4().hex
        jobs[job_id] = {
            "status": "running",
            "user_id": user_id,
            "chat_id": chat_id,
            "base_messages": base_messages,
            "replace_idx": replace_idx,
            "lang": lang,
            "result": None,
        }

    st.session_state.active_job_id = job_id
    st.session_state.is_generating = True

    def _worker() -> None:
        t0 = time.perf_counter()
        try:
            response = run_improver(**improver_kwargs)
            sources = list(response.sources or [])
            warnings = list(response.warnings or [])
            assistant_text = "".join(response.stream).strip()
            elapsed = time.perf_counter() - t0
            if not assistant_text:
                raise ImproverError(
                    f"Model `{response.model_id}` returned an empty response. Please try again."
                )
            msg: dict[str, object] = {
                "role": "assistant",
                "content": assistant_text,
                "sources": sources,
                "warnings": warnings,
                "lang": lang,
                "model": DEFAULT_MODEL,
                "model_id": response.model_id,
                "elapsed_seconds": elapsed,
                "download_stamp": datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S"),
            }
        except ImproverError as exc:
            msg = {
                "role": "assistant",
                "content": "",
                "error": str(exc),
                "sources": [],
                "warnings": [],
                "lang": lang,
            }
        except Exception:
            msg = {
                "role": "assistant",
                "content": "",
                "error": (
                    "An unexpected error occurred while generating the response. "
                    "Please verify the LLM server is running and try again."
                ),
                "sources": [],
                "warnings": [],
                "lang": lang,
            }
        with lock:
            if job_id in jobs:
                jobs[job_id]["result"] = msg
                jobs[job_id]["status"] = "done"

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()
    # Short grace join so fast/mocked calls finish immediately without an extra poll cycle
    thread.join(timeout=0.05)
    if _consume_completed_job():
        st.rerun()
        return
    st.rerun()


def _submit_prompt(
    prompt: str,
    thinking: bool,
    web_search: bool,
    repo_url: str,
    uploads: list[object],
    welcome_slot: st.delta_generator.DeltaGenerator,
    github_token: str = "",
) -> None:
    """Submit a user prompt (typed or example card) through the shared backend path."""
    welcome_slot.empty()

    attachment_names = _extract_file_names(uploads)
    st.session_state.last_uploads = list(uploads)

    user_msg: dict[str, object] = {"role": "user", "content": prompt}
    if attachment_names:
        user_msg["attachments"] = attachment_names
    st.session_state.messages.append(user_msg)

    with st.chat_message("user"):
        st.markdown(prompt)
        if attachment_names:
            st.caption(f"Attached: {', '.join(attachment_names)}")

    _run_assistant_turn(
        prompt=prompt,
        thinking=thinking,
        web_search=web_search,
        repo_url=repo_url,
        uploads=uploads,
        replace_idx=None,
        github_token=github_token,
    )


def main() -> None:
    """Entry point for `streamlit run app/main.py`."""
    st.set_page_config(
        page_title="PIAI",
        page_icon=str(_LOGO_PATH),
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _init_session_state()
    _consume_completed_job()
    pending_cookie_js = st.session_state.pop("_pending_cookie_js", None)
    if pending_cookie_js:
        if hasattr(st, "iframe"):
            st.iframe(pending_cookie_js, height=1)
        else:
            components.html(pending_cookie_js, height=0)
    apply_theme(st.session_state.ui_theme_mode)
    mount_dot_grid(st.session_state.ui_theme_mode)
    _render_theme_switcher()

    if st.session_state.prefs_warning:
        st.warning(st.session_state.prefs_warning)

    if _current_user_id() is None:
        _render_account_page()
        return

    repo_url, github_token = _render_sidebar()

    if st.session_state.active_page in ("account", "settings"):
        _render_account_page()
        if st.session_state.get("prompt_panel_open"):
            _show_generated_prompt_dialog(
                message=None,
                msg_idx=None,
                is_last_assistant=False,
                original_prompt=None,
            )
        return

    # Read current Thinking / Web search states from the composer (off by default)
    composer_state = st.session_state.get("chat_composer")
    if isinstance(composer_state, dict):
        st.session_state.toggle_thinking = bool(composer_state.get("thinking", False))
        st.session_state.toggle_web_search = bool(composer_state.get("web_search", False))
    thinking = bool(st.session_state.toggle_thinking)
    web_search = bool(st.session_state.toggle_web_search)

    pending_prompt: str | None = st.session_state.pending_example_prompt
    st.session_state.pending_example_prompt = None

    pending_regen_idx: int | None = st.session_state.pending_regenerate_idx
    st.session_state.pending_regenerate_idx = None

    welcome_slot = st.empty()
    if not st.session_state.messages and not pending_prompt:
        with welcome_slot.container():
            _render_welcome()

    messages: list[dict[str, object]] = st.session_state.messages
    valid_assistant_indices = [
        idx
        for idx, m in enumerate(messages)
        if (
            m.get("role") == "assistant"
            and not m.get("error")
            and not _is_non_prompt_assistant_message(m)
        )
    ]
    last_assistant_idx = max(valid_assistant_indices, default=-1)

    selected_idx = last_assistant_idx if last_assistant_idx >= 0 else None
    st.session_state.selected_prompt_idx = selected_idx

    def _render_chat_history() -> bool:
        """Render user messages, short assistant replies, and Sources. Returns True if regen ran."""
        for idx, message in enumerate(messages):
            if pending_regen_idx is not None and idx == pending_regen_idx:
                regen_prompt = _find_preceding_user_prompt(messages, idx)
                if regen_prompt:
                    _run_assistant_turn(
                        prompt=regen_prompt,
                        thinking=thinking,
                        web_search=web_search,
                        repo_url=repo_url,
                        uploads=list(st.session_state.last_uploads),
                        replace_idx=idx,
                        github_token=github_token,
                    )
                    return True

            role = str(message.get("role") or "assistant")
            avatar = str(_LOGO_PATH) if role == "assistant" else None
            with st.chat_message(role, avatar=avatar):
                if role == "user":
                    st.markdown(str(message.get("content") or ""))
                    attachments = message.get("attachments")
                    if isinstance(attachments, list) and attachments:
                        st.caption(f"Attached: {', '.join(str(a) for a in attachments)}")
                else:
                    if message.get("error"):
                        st.error(str(message["error"]))
                    else:
                        assistant_content = str(message.get("content") or "")
                        st.markdown(assistant_content)
                        if assistant_content and not _is_non_prompt_assistant_message(message):
                            _render_copy_button(assistant_content, key_suffix=str(idx))
        return False

    if _render_chat_history():
        return

    if st.session_state.get("active_job_id"):
        _poll_active_generation()

    if st.session_state.get("prompt_panel_open"):
        latest_msg = messages[selected_idx] if selected_idx is not None else None
        latest_orig = (
            _find_preceding_user_prompt(messages, selected_idx)
            if selected_idx is not None
            else None
        )
        _show_generated_prompt_dialog(
            message=latest_msg,
            msg_idx=selected_idx,
            is_last_assistant=(selected_idx is not None and selected_idx == last_assistant_idx),
            original_prompt=latest_orig,
        )

    # Unified bottom chat composer (+ menu for upload/web search/thinking, mic left of send)
    pending_transcript = st.session_state.pop("pending_voice_transcript", None)
    with st.bottom:
        if st.session_state.voice_error:
            st.error(st.session_state.voice_error)
            st.session_state.voice_error = None
        composer = render_chat_composer(
            placeholder=str(UI_COPY["en"]["chat_placeholder"]),
            ui_lang=st.session_state.active_chat_lang or "en",
            thinking=thinking,
            web_search=web_search,
            disabled=bool(st.session_state.is_generating),
            injected_transcript=pending_transcript if isinstance(pending_transcript, dict) else None,
            key="chat_composer",
        )
        st.markdown(
            f'<div class="pi-disclaimer">{escape(str(UI_COPY["en"]["disclaimer"]))}</div>',
            unsafe_allow_html=True,
        )
    thinking = composer.thinking
    web_search = composer.web_search
    st.session_state.toggle_thinking = thinking
    st.session_state.toggle_web_search = web_search

    # Handle local faster-whisper fallback audio -> populate input box for review (never auto-send)
    if composer.audio_fallback:
        try:
            transcript = transcribe_base64_audio(
                composer.audio_fallback["audio_b64"],
                lang=composer.audio_fallback.get("lang") or (st.session_state.active_chat_lang or "en"),
                mime_type=composer.audio_fallback.get("mime_type") or "audio/webm",
            )
            st.session_state.pending_voice_transcript = {
                "id": uuid.uuid4().hex,
                "text": transcript,
            }
            st.session_state.voice_error = None
        except TranscriptionError as exc:
            st.session_state.voice_error = str(exc)
        st.rerun()

    typed_text = composer.text if composer.submitted else ""
    typed_files = composer.files if composer.submitted else []

    if pending_prompt:
        _submit_prompt(
            prompt=pending_prompt,
            thinking=thinking,
            web_search=web_search,
            repo_url=repo_url,
            uploads=[],
            welcome_slot=welcome_slot,
            github_token=github_token,
        )
        return

    if typed_files and not typed_text:
        st.warning("Please enter a short instruction along with your attached file(s).")
        return

    if not typed_text:
        return

    _submit_prompt(
        prompt=typed_text,
        thinking=thinking,
        web_search=web_search,
        repo_url=repo_url,
        uploads=typed_files,
        welcome_slot=welcome_slot,
        github_token=github_token,
    )


if __name__ == "__main__":
    main()
