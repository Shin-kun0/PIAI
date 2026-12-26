"""Claude-inspired minimal Streamlit chat UI for Prompt Improver.

UI-only module: all model/backend logic lives in `app/backend.py`, persistence
lives in `app/history_store.py`, language detection lives in `app/lang_detect.py`,
and styling lives in `app/theme.py`.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone
from html import escape
from pathlib import Path
import sys
import time
import uuid

import streamlit as st

# Ensure repository root is importable when launched via `streamlit run app/main.py`.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from app.accounts_db import (
    AccountError,
    authenticate_user,
    create_user,
    delete_user_chat,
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

# Pure-CSS chase-text loader displaying only "PIAI" while generating
CHASE_LOADER_HTML = (
    '<div class="pi-chase-loader" role="status" aria-live="polite" aria-label="PIAI">'
    '<span class="pi-chase-char" style="--i:0">P</span>'
    '<span class="pi-chase-char" style="--i:1">I</span>'
    '<span class="pi-chase-char" style="--i:2">A</span>'
    '<span class="pi-chase-char" style="--i:3">I</span>'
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
    if "active_chat_id" not in st.session_state:
        st.session_state.active_chat_id = None
    if "active_chat_lang" not in st.session_state:
        st.session_state.active_chat_lang = None
    if "selected_prompt_idx" not in st.session_state:
        st.session_state.selected_prompt_idx = None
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
    if "auth_user" not in st.session_state:
        st.session_state.auth_user = None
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


def _reset_chat() -> None:
    """Clear conversation history, active chat, and in-session uploads."""
    st.session_state.messages = []
    st.session_state.last_uploads = []
    st.session_state.pending_example_prompt = None
    st.session_state.pending_regenerate_idx = None
    st.session_state.is_generating = False
    st.session_state.active_chat_id = None
    st.session_state.active_chat_lang = None
    st.session_state.selected_prompt_idx = None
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
    """Clear all per-user session state (chats, uploads, settings) on login/logout."""
    _reset_chat()
    st.session_state.sidebar_repo_url = ""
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
    """Establish a clean authenticated session and load the user's SQLite settings."""
    _clear_user_session_data()
    st.session_state.auth_user = {"id": int(user["id"]), "username": str(user["username"])}
    try:
        st.session_state.prompt_settings = load_user_settings(int(user["id"]))
    except Exception:
        st.session_state.prompt_settings = {
            "personality": "",
            "extra_constraints": "",
            "reply_structure": "",
        }
    st.session_state.active_page = "chat"


def _logout_user() -> None:
    """Log out the current user and clear all session state (including uploads)."""
    _clear_user_session_data()
    st.session_state.auth_user = None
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
    """Switch between 'chat', 'settings', and 'account' views."""
    if page in ("chat", "settings", "account"):
        st.session_state.active_page = page
    else:
        st.session_state.active_page = "chat"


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


def _render_theme_switcher() -> None:
    """Render the single Account icon pill (left) and System/Dark/Light pill at the top-right."""
    user = st.session_state.get("auth_user")
    is_account = st.session_state.get("active_page") in ("account", "settings")
    with st.container(key="pi_theme_switcher", horizontal=True, vertical_alignment="center"):
        if isinstance(user, dict):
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


def _render_sidebar() -> str:
    """Render sidebar controls and return repo_url."""
    with st.sidebar:
        st.button(
            "＋ New chat",
            key="new_chat_button",
            width="stretch",
            on_click=_reset_chat,
        )

        _render_recent_chats()

        st.divider()

        repo_url = st.text_input(
            "Repository URL (optional)",
            placeholder="https://github.com/owner/repo",
            key="sidebar_repo_url",
            help="Optional GitHub repo URL fetched by the RAG pipeline.",
        )

    return repo_url.strip()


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
    """Return a concise chat reply pointing the user to the Generated Prompt panel."""
    lang = str(message.get("lang") or st.session_state.active_chat_lang or "en").lower()
    if lang == "tr":
        return "Geliştirilmiş isteminiz **Generated Prompt** panelinde hazır."
    return "Your improved prompt is ready in the **Generated Prompt** panel."


def _select_prompt_panel(msg_idx: int) -> None:
    """Select which assistant message's prompt is shown in the Generated Prompt panel."""
    st.session_state.selected_prompt_idx = msg_idx


def _render_generated_prompt_panel(
    message: dict[str, object],
    msg_idx: int,
    is_last_assistant: bool,
    original_prompt: str | None,
) -> None:
    """Render the generated prompt once in a dedicated panel with copy, downloads, Compare, and Regenerate."""
    content = str(message.get("content") or "")
    if not content:
        return

    with st.container(border=True, key="pi_generated_prompt_panel"):
        st.subheader("Generated Prompt")
        st.code(content, language="markdown")

        stamp = str(
            message.get("download_stamp")
            or datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        )
        md_bytes, md_name = _build_download_payload(content, stamp, "md")
        txt_bytes, txt_name = _build_download_payload(content, stamp, "txt")
        compare_key = f"compare_toggle_{msg_idx}"
        if compare_key not in st.session_state:
            st.session_state[compare_key] = False

        if is_last_assistant and original_prompt:
            c_md, c_txt, c_cmp, c_regen = st.columns([1, 1, 1, 1.2], gap="small")
        else:
            c_md, c_txt, c_cmp = st.columns([1, 1, 1], gap="small")
            c_regen = None

        with c_md:
            st.download_button(
                "Download .md",
                data=md_bytes,
                file_name=md_name,
                mime="text/markdown",
                key=f"download_md_{msg_idx}",
                width="stretch",
            )
        with c_txt:
            st.download_button(
                "Download .txt",
                data=txt_bytes,
                file_name=txt_name,
                mime="text/plain",
                key=f"download_txt_{msg_idx}",
                width="stretch",
            )
        with c_cmp:
            show_compare = st.toggle(
                "Compare",
                key=compare_key,
            )
        if c_regen is not None:
            with c_regen:
                st.button(
                    "Regenerate",
                    icon=":material/refresh:",
                    key=f"regenerate_btn_{msg_idx}",
                    width="stretch",
                    disabled=bool(st.session_state.is_generating),
                    on_click=_queue_regenerate,
                    args=(msg_idx,),
                )

        if show_compare:
            col_orig, col_imp = st.columns(2, gap="medium")
            with col_orig:
                st.caption("Original")
                st.markdown(original_prompt or "_Original prompt unavailable._")
            with col_imp:
                st.caption("Improved")
                st.markdown(content)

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
        return

    with st.container(border=True, key="pi_auth_card"):
        st.markdown(
            '<div class="pi-auth-title">Back to PIAI</div>'
            '<div class="pi-auth-sub">Sign in or create a local account to continue</div>',
            unsafe_allow_html=True,
        )

        tab_login, tab_signup = st.tabs(["Log in", "Sign up"])

        with tab_login:
            with st.form("login_form", border=False, enter_to_submit=False):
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
            with st.form("signup_form", border=False, enter_to_submit=False):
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


def _run_assistant_turn(
    prompt: str,
    thinking: bool,
    web_search: bool,
    repo_url: str,
    uploads: list[object],
    replace_idx: int | None = None,
) -> None:
    """Detect language, stream an assistant response, record metadata, persist, and rerun."""
    lang = detect_language(prompt)
    with st.chat_message("assistant", avatar=str(_LOGO_PATH)):
        sources: list[dict[str, str]] = []
        warnings: list[str] = []
        t0 = time.perf_counter()
        try:
            st.session_state.is_generating = True
            current_settings = st.session_state.get("prompt_settings") or {}
            loader_slot = st.empty()
            loader_slot.markdown(CHASE_LOADER_HTML, unsafe_allow_html=True)
            try:
                response = run_improver(
                    request=prompt,
                    lang=lang,
                    thinking=thinking,
                    web_search=web_search,
                    personality=str(current_settings.get("personality") or ""),
                    extra_constraints=str(current_settings.get("extra_constraints") or ""),
                    reply_structure=str(current_settings.get("reply_structure") or ""),
                    uploads=uploads or None,
                    repo_url=repo_url or None,
                )
                sources = list(response.sources or [])
                warnings = list(response.warnings or [])
                assistant_text = "".join(response.stream).strip()
            finally:
                loader_slot.empty()
            elapsed = time.perf_counter() - t0
            if not assistant_text:
                raise ImproverError(
                    f"Model `{response.model_id}` returned an empty response. Please try again."
                )

            assistant_msg: dict[str, object] = {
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
            if replace_idx is not None and 0 <= replace_idx < len(st.session_state.messages):
                st.session_state.messages[replace_idx] = assistant_msg
                st.session_state.selected_prompt_idx = replace_idx
            else:
                st.session_state.messages.append(assistant_msg)
                st.session_state.selected_prompt_idx = len(st.session_state.messages) - 1

            st.session_state.is_generating = False
            _persist_active_chat(lang=lang)
            st.rerun()
        except ImproverError as exc:
            st.session_state.is_generating = False
            error_msg = str(exc)
            st.error(error_msg)
            _render_sources_panel(sources=[])
            err_entry: dict[str, object] = {
                "role": "assistant",
                "content": "",
                "error": error_msg,
                "sources": [],
                "warnings": [],
                "lang": lang,
            }
            if replace_idx is not None and 0 <= replace_idx < len(st.session_state.messages):
                st.session_state.messages[replace_idx] = err_entry
            else:
                st.session_state.messages.append(err_entry)
        except Exception:
            st.session_state.is_generating = False
            error_msg = (
                "An unexpected error occurred while generating the response. "
                "Please verify the LLM server is running and try again."
            )
            st.error(error_msg)
            _render_sources_panel(sources=[])
            err_entry = {
                "role": "assistant",
                "content": "",
                "error": error_msg,
                "sources": [],
                "warnings": [],
                "lang": lang,
            }
            if replace_idx is not None and 0 <= replace_idx < len(st.session_state.messages):
                st.session_state.messages[replace_idx] = err_entry
            else:
                st.session_state.messages.append(err_entry)


def _submit_prompt(
    prompt: str,
    thinking: bool,
    web_search: bool,
    repo_url: str,
    uploads: list[object],
    welcome_slot: st.delta_generator.DeltaGenerator,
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
    apply_theme(st.session_state.ui_theme_mode)
    mount_dot_grid(st.session_state.ui_theme_mode)
    _render_theme_switcher()

    if st.session_state.prefs_warning:
        st.warning(st.session_state.prefs_warning)

    if _current_user_id() is None:
        _render_account_page()
        return

    repo_url = _render_sidebar()

    if st.session_state.active_page in ("account", "settings"):
        _render_account_page()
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
        if m.get("role") == "assistant" and not m.get("error") and str(m.get("content") or "").strip()
    ]
    last_assistant_idx = max(valid_assistant_indices, default=-1)

    selected_idx = st.session_state.selected_prompt_idx
    if selected_idx not in valid_assistant_indices:
        selected_idx = last_assistant_idx if last_assistant_idx >= 0 else None
        st.session_state.selected_prompt_idx = selected_idx

    has_prompt_panel = selected_idx is not None

    def _render_chat_history() -> bool:
        """Render user messages and short assistant replies. Returns True if regen ran."""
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
                        st.markdown(_short_assistant_reply(message))
                        if len(valid_assistant_indices) > 1:
                            st.button(
                                "Viewing in panel" if idx == selected_idx else "View prompt",
                                key=f"view_prompt_{idx}",
                                disabled=(idx == selected_idx),
                                on_click=_select_prompt_panel,
                                args=(idx,),
                            )
                    _render_warnings_panel(
                        warnings=list(message.get("warnings") or []),
                    )
                    _render_sources_panel(
                        sources=list(message.get("sources") or []),
                    )
        return False

    if has_prompt_panel and selected_idx is not None:
        col_chat, col_panel = st.columns([1.0, 1.15], gap="large")
        with col_chat:
            if _render_chat_history():
                return
        with col_panel:
            _render_generated_prompt_panel(
                message=messages[selected_idx],
                msg_idx=selected_idx,
                is_last_assistant=(selected_idx == last_assistant_idx),
                original_prompt=_find_preceding_user_prompt(messages, selected_idx),
            )
    else:
        if _render_chat_history():
            return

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
    )


if __name__ == "__main__":
    main()
