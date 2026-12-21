"""Claude-inspired minimal Streamlit chat UI for Prompt Improver.

UI-only module: all model/backend logic lives in `app/backend.py`, persistence
lives in `app/history_store.py`, and styling lives in `app/theme.py`.
"""

from __future__ import annotations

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

from app.backend import (
    LANGUAGE_OPTIONS,
    MODEL_OPTIONS,
    ImproverError,
    run_improver,
)
from app.history_store import (
    delete_chat,
    get_chat,
    load_chats,
    save_chat,
)
from app.theme import apply_theme, normalize_theme_mode
from app.ui_prefs import load_theme_pref, save_theme_pref

MAX_RECENT_CHATS = 15

UI_COPY: dict[str, dict[str, object]] = {
    "en": {
        "welcome_title": "What prompt would you like to improve?",
        "welcome_subtitle": (
            "Share a rough task or draft below and I will rewrite it into a clear, "
            "structured prompt ready for any LLM."
        ),
        "examples_heading": "Try an example",
        "chat_placeholder": "Describe your task or paste a draft prompt…",
        "input_hint": "Press Enter to send, Shift+Enter for a new line",
        "sources_label": "Sources",
        "sources_empty": (
            "No sources attached yet. Grounded citations (D#, DB#, API#) will appear "
            "here once the RAG pipeline is connected."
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
    "tr": {
        "welcome_title": "Hangi istemi geliştirmek istersiniz?",
        "welcome_subtitle": (
            "Taslak isteğinizi aşağıya yazın; net, yapılandırılmış ve doğrudan "
            "kullanıma hazır bir isteme dönüştüreyim."
        ),
        "examples_heading": "Bir örnek deneyin",
        "chat_placeholder": "Görevinizi anlatın veya taslak isteminizi yapıştırın…",
        "input_hint": "Göndermek için Enter, yeni satır için Shift+Enter tuşlarına basın",
        "sources_label": "Sources",
        "sources_empty": (
            "Henüz kaynak eklenmedi. RAG hattı bağlandığında dayanak atıfları "
            "(D#, DB#, API#) burada görünecektir."
        ),
        "examples": [
            {
                "title": "Hikaye yaz",
                "description": "'Bana bir ejderha hikayesi yaz' isteğini zengin bir isteme dönüştür",
                "prompt": "bana bir ejderha hakkında hikaye yaz",
            },
            {
                "title": "Kod yardımı",
                "description": "Belirsiz bir hata notunu net bir hata ayıklama istemine çevir",
                "prompt": "Python API uç noktam neden 500 hatası veriyor bulmama yardım et",
            },
            {
                "title": "İş e-postası",
                "description": "Kısa bir notu profesyonel müşteri takip istemine dönüştür",
                "prompt": "ürün demosundan sonra müşteriye nazik bir takip e-postası yaz",
            },
            {
                "title": "Çalışma planı",
                "description": "Öğrenme hedefini yapılandırılmış haftalık çalışma istemine çevir",
                "prompt": "SQL ve veri modelleme öğrenmek için 4 haftalık çalışma planı oluştur",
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
    if "uploader_key" not in st.session_state:
        st.session_state.uploader_key = 0
    if "pending_example_prompt" not in st.session_state:
        st.session_state.pending_example_prompt = None
    if "pending_regenerate_idx" not in st.session_state:
        st.session_state.pending_regenerate_idx = None
    if "is_generating" not in st.session_state:
        st.session_state.is_generating = False
    if "active_chat_id" not in st.session_state:
        st.session_state.active_chat_id = None
    if "active_chat_model" not in st.session_state:
        st.session_state.active_chat_model = None
    if "active_chat_lang" not in st.session_state:
        st.session_state.active_chat_lang = None
    if "confirm_delete_chat_id" not in st.session_state:
        st.session_state.confirm_delete_chat_id = None
    if "history_warning" not in st.session_state:
        st.session_state.history_warning = None
    if "sidebar_language" not in st.session_state:
        st.session_state.sidebar_language = next(iter(LANGUAGE_OPTIONS.keys()))
    if "sidebar_model" not in st.session_state:
        st.session_state.sidebar_model = next(iter(MODEL_OPTIONS.keys()))
    if "sidebar_repo_url" not in st.session_state:
        st.session_state.sidebar_repo_url = ""
    if "ui_theme_mode" not in st.session_state:
        try:
            saved_theme = load_theme_pref()
        except Exception:
            saved_theme = "dark"
        st.session_state.ui_theme_mode = normalize_theme_mode(saved_theme)
    if "ui_theme_toggle" not in st.session_state:
        st.session_state.ui_theme_toggle = st.session_state.ui_theme_mode


def _reset_chat() -> None:
    """Clear conversation history, active chat, and uploaded-file state."""
    st.session_state.messages = []
    st.session_state.uploader_key += 1
    st.session_state.pending_example_prompt = None
    st.session_state.pending_regenerate_idx = None
    st.session_state.is_generating = False
    st.session_state.active_chat_id = None
    st.session_state.active_chat_model = None
    st.session_state.active_chat_lang = None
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
    """Persist Light/Dark selection and update active theme without side effects."""
    selected = normalize_theme_mode(st.session_state.get("ui_theme_toggle"))
    st.session_state.ui_theme_mode = selected
    try:
        save_theme_pref(selected)
    except Exception:
        pass


def _load_saved_chat(chat_id: str) -> None:
    """Load a saved chat's messages, model, and language into session_state."""
    try:
        chat = get_chat(chat_id)
    except Exception:
        st.session_state.history_warning = "Could not load the selected chat."
        return

    if chat is None:
        st.session_state.history_warning = "Selected chat is no longer available."
        return

    _clear_compare_toggles()
    st.session_state.history_warning = None
    st.session_state.messages = [dict(msg) for msg in chat.get("messages", [])]
    st.session_state.active_chat_id = chat["id"]
    st.session_state.pending_example_prompt = None
    st.session_state.pending_regenerate_idx = None
    st.session_state.is_generating = False
    st.session_state.confirm_delete_chat_id = None

    saved_lang = str(chat.get("language") or "")
    if saved_lang in LANGUAGE_OPTIONS:
        st.session_state.sidebar_language = saved_lang
        st.session_state.active_chat_lang = saved_lang
    else:
        st.session_state.active_chat_lang = saved_lang or None

    saved_model = str(chat.get("model") or "")
    if saved_model in MODEL_OPTIONS:
        st.session_state.sidebar_model = saved_model
        st.session_state.active_chat_model = saved_model
    else:
        st.session_state.active_chat_model = saved_model or None


def _request_delete_chat(chat_id: str) -> None:
    """Stage a two-click delete confirmation for the given chat."""
    st.session_state.confirm_delete_chat_id = chat_id


def _cancel_delete_chat() -> None:
    """Cancel pending chat deletion."""
    st.session_state.confirm_delete_chat_id = None


def _confirm_delete_chat(chat_id: str) -> None:
    """Delete the confirmed chat and reset active state if it was open."""
    try:
        delete_chat(chat_id)
        st.session_state.history_warning = None
    except Exception:
        st.session_state.history_warning = "Could not delete chat history entry."
        return

    if st.session_state.active_chat_id == chat_id:
        _reset_chat()
    else:
        st.session_state.confirm_delete_chat_id = None


def _render_recent_chats() -> None:
    """Render the Recent chats list in the sidebar under New chat."""
    st.caption("Recent chats")

    recent_chats: list[dict[str, object]] = []
    try:
        recent_chats = load_chats()[:MAX_RECENT_CHATS]
    except Exception:
        st.session_state.history_warning = "Could not read saved chat history."

    if st.session_state.history_warning:
        st.warning(st.session_state.history_warning)

    if not recent_chats:
        st.caption("No saved chats yet.")
        return

    active_id = st.session_state.active_chat_id
    confirm_id = st.session_state.confirm_delete_chat_id

    for chat in recent_chats:
        chat_id = str(chat["id"])
        title = str(chat.get("title") or "Untitled chat")
        is_active = chat_id == active_id

        col_select, col_del = st.columns([5, 1], gap="small")
        with col_select:
            st.button(
                title,
                key=f"history_select_{chat_id}",
                type="primary" if is_active else "secondary",
                width="stretch",
                on_click=_load_saved_chat,
                args=(chat_id,),
            )
        with col_del:
            st.button(
                "",
                icon=":material/delete:",
                key=f"history_delete_{chat_id}",
                help="Delete chat",
                width="stretch",
                on_click=_request_delete_chat,
                args=(chat_id,),
            )

        if confirm_id == chat_id:
            c_confirm, c_cancel = st.columns(2, gap="small")
            with c_confirm:
                st.button(
                    "Confirm",
                    key=f"history_confirm_delete_{chat_id}",
                    type="primary",
                    width="stretch",
                    on_click=_confirm_delete_chat,
                    args=(chat_id,),
                )
            with c_cancel:
                st.button(
                    "Cancel",
                    key=f"history_cancel_delete_{chat_id}",
                    width="stretch",
                    on_click=_cancel_delete_chat,
                )


def _render_sidebar() -> tuple[str, str, str, list[object]]:
    """Render sidebar controls and return (lang, model, repo_url, uploads)."""
    with st.sidebar:
        st.markdown(
            '<div class="pi-sidebar-brand"><span>✦</span> Prompt Improver</div>'
            '<div class="pi-sidebar-tagline">PIAI · Local &amp; OpenAI-compatible</div>',
            unsafe_allow_html=True,
        )

        st.button(
            "＋ New chat",
            key="new_chat_button",
            width="stretch",
            on_click=_reset_chat,
        )

        _render_recent_chats()

        st.divider()

        lang_keys = list(LANGUAGE_OPTIONS.keys())
        lang = st.selectbox(
            "Language",
            options=lang_keys,
            format_func=lambda code: LANGUAGE_OPTIONS[code],
            key="sidebar_language",
        )

        model_keys = list(MODEL_OPTIONS.keys())
        model = st.radio(
            "Model",
            options=model_keys,
            format_func=lambda key: MODEL_OPTIONS[key],
            key="sidebar_model",
        )

        st.divider()

        repo_url = st.text_input(
            "Repository URL (optional)",
            placeholder="https://github.com/owner/repo",
            key="sidebar_repo_url",
            help="Optional GitHub repo URL (passed to the backend; fetched once RAG is wired in).",
        )

        uploads = st.file_uploader(
            "Upload reference files (optional)",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=True,
            key=f"uploads_{st.session_state.uploader_key}",
            help="Accepted as a placeholder for now; file ingestion will be connected later.",
        )
        if uploads:
            st.caption(
                f"{len(uploads)} file(s) attached (placeholder — not processed yet)."
            )

        with st.container(key="pi_sidebar_theme_footer"):
            st.segmented_control(
                "Theme",
                options=["dark", "light"],
                format_func=lambda mode: (
                    ":material/dark_mode: Dark"
                    if mode == "dark"
                    else ":material/light_mode: Light"
                ),
                selection_mode="single",
                required=True,
                key="ui_theme_toggle",
                label_visibility="collapsed",
                width="stretch",
                on_change=_on_theme_change,
            )

    return lang, model, repo_url.strip(), list(uploads or [])


def _render_sources_panel(sources: list[dict[str, str]], lang: str) -> None:
    """Render collapsible Sources panel beneath an assistant answer."""
    copy = UI_COPY[lang]
    with st.expander(str(copy["sources_label"]), expanded=False):
        if sources:
            for item in sources:
                eid = item.get("id", "SRC")
                summary = item.get("summary", "")
                st.markdown(f"- **{eid}**: {summary}")
        else:
            st.caption(str(copy["sources_empty"]))


def _find_preceding_user_prompt(messages: list[dict[str, object]], idx: int) -> str | None:
    """Find the nearest preceding user message content for assistant index idx."""
    for pos in range(idx - 1, -1, -1):
        msg = messages[pos]
        if msg.get("role") == "user" and str(msg.get("content") or "").strip():
            return str(msg["content"])
    return None


def _build_download_payload(content: str, stamp: str, ext: str) -> tuple[bytes, str]:
    """Return UTF-8 encoded download bytes and standardized filename."""
    clean_ext = ext.lstrip(".")
    return content.encode("utf-8"), f"piai_prompt_{stamp}.{clean_ext}"


def _render_assistant_actions(
    message: dict[str, object],
    msg_idx: int,
    is_last_assistant: bool,
    original_prompt: str | None,
) -> None:
    """Render copyable code block, downloads, Compare toggle, caption, and Regenerate."""
    content = str(message.get("content") or "")
    if not content:
        return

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
    msg_model = message.get("model_id") or message.get("model") or st.session_state.active_chat_model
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


def _render_welcome(lang: str, model: str) -> None:
    """Render centered empty-state welcome hero, status pills, and 2x2 example cards."""
    copy = UI_COPY[lang]
    model_label = escape(MODEL_OPTIONS[model])
    lang_label = escape(LANGUAGE_OPTIONS[lang])
    welcome_title = escape(str(copy["welcome_title"]))
    welcome_subtitle = escape(str(copy["welcome_subtitle"]))
    examples_heading = escape(str(copy["examples_heading"]))
    input_hint = escape(str(copy["input_hint"]))

    st.markdown(
        f"""
        <div class="pi-welcome">
            <div class="pi-welcome-mark" aria-hidden="true">✦</div>
            <div class="pi-welcome-title">{welcome_title}</div>
            <div class="pi-welcome-sub">{welcome_subtitle}</div>
            <div class="pi-pill-row" aria-label="Active configuration">
                <span class="pi-pill">
                    <span class="pi-pill-dot pi-pill-dot--model" aria-hidden="true"></span>
                    {model_label}
                </span>
                <span class="pi-pill">
                    <span class="pi-pill-dot pi-pill-dot--lang" aria-hidden="true"></span>
                    {lang_label}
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

    st.markdown(
        f'<div class="pi-input-hint">{input_hint}</div>',
        unsafe_allow_html=True,
    )


def _persist_active_chat(lang: str, model: str) -> None:
    """Save the active conversation to local chat history if it has messages."""
    messages = st.session_state.messages
    if not messages:
        return

    chat_id = st.session_state.active_chat_id or uuid.uuid4().hex[:12]
    try:
        saved = save_chat(
            {
                "id": chat_id,
                "model": model,
                "language": lang,
                "messages": messages,
            }
        )
        if saved is not None:
            st.session_state.active_chat_id = saved["id"]
            st.session_state.active_chat_model = model
            st.session_state.active_chat_lang = lang
            st.session_state.history_warning = None
    except Exception:
        st.session_state.history_warning = "Could not save chat history."


def _run_assistant_turn(
    prompt: str,
    lang: str,
    model: str,
    repo_url: str,
    uploads: list[object],
    replace_idx: int | None = None,
) -> None:
    """Stream an assistant response, record timing/metadata, persist, and rerun on success."""
    with st.chat_message("assistant", avatar="✨"):
        sources: list[dict[str, str]] = []
        t0 = time.perf_counter()
        try:
            st.session_state.is_generating = True
            response = run_improver(
                request=prompt,
                lang=lang,
                model=model,
                uploads=uploads or None,
                repo_url=repo_url or None,
            )
            sources = response.sources
            streamed = st.write_stream(response.stream)
            elapsed = time.perf_counter() - t0
            assistant_text = str(streamed or "").strip()
            if not assistant_text:
                raise ImproverError(
                    f"Model `{response.model_id}` returned an empty response. Please try again."
                )

            assistant_msg: dict[str, object] = {
                "role": "assistant",
                "content": assistant_text,
                "sources": sources,
                "lang": lang,
                "model": model,
                "model_id": response.model_id,
                "elapsed_seconds": elapsed,
                "download_stamp": datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S"),
            }
            if replace_idx is not None and 0 <= replace_idx < len(st.session_state.messages):
                st.session_state.messages[replace_idx] = assistant_msg
            else:
                st.session_state.messages.append(assistant_msg)

            st.session_state.is_generating = False
            _persist_active_chat(lang=lang, model=model)
            st.rerun()
        except ImproverError as exc:
            st.session_state.is_generating = False
            error_msg = str(exc)
            st.error(error_msg)
            _render_sources_panel(sources=[], lang=lang)
            err_entry: dict[str, object] = {
                "role": "assistant",
                "content": "",
                "error": error_msg,
                "sources": [],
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
            _render_sources_panel(sources=[], lang=lang)
            err_entry = {
                "role": "assistant",
                "content": "",
                "error": error_msg,
                "sources": [],
                "lang": lang,
            }
            if replace_idx is not None and 0 <= replace_idx < len(st.session_state.messages):
                st.session_state.messages[replace_idx] = err_entry
            else:
                st.session_state.messages.append(err_entry)


def _submit_prompt(
    prompt: str,
    lang: str,
    model: str,
    repo_url: str,
    uploads: list[object],
    welcome_slot: st.delta_generator.DeltaGenerator,
) -> None:
    """Submit a user prompt through the shared backend execution and rendering path."""
    welcome_slot.empty()

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    _run_assistant_turn(
        prompt=prompt,
        lang=lang,
        model=model,
        repo_url=repo_url,
        uploads=uploads,
        replace_idx=None,
    )


def main() -> None:
    """Entry point for `streamlit run app/main.py`."""
    st.set_page_config(
        page_title="Prompt Improver",
        page_icon="✨",
        layout="centered",
        initial_sidebar_state="expanded",
    )
    _init_session_state()
    apply_theme(st.session_state.ui_theme_mode)

    lang, model, repo_url, uploads = _render_sidebar()

    pending_prompt: str | None = st.session_state.pending_example_prompt
    st.session_state.pending_example_prompt = None

    pending_regen_idx: int | None = st.session_state.pending_regenerate_idx
    st.session_state.pending_regenerate_idx = None

    welcome_slot = st.empty()
    if not st.session_state.messages and not pending_prompt:
        with welcome_slot.container():
            _render_welcome(lang=lang, model=model)

    messages: list[dict[str, object]] = st.session_state.messages
    last_assistant_idx = max(
        (idx for idx, m in enumerate(messages) if m.get("role") == "assistant"),
        default=-1,
    )

    # Render conversation history
    for idx, message in enumerate(messages):
        if pending_regen_idx is not None and idx == pending_regen_idx:
            regen_prompt = _find_preceding_user_prompt(messages, idx)
            if regen_prompt:
                _run_assistant_turn(
                    prompt=regen_prompt,
                    lang=lang,
                    model=model,
                    repo_url=repo_url,
                    uploads=uploads,
                    replace_idx=idx,
                )
                return

        role = str(message.get("role") or "assistant")
        avatar = "✨" if role == "assistant" else None
        with st.chat_message(role, avatar=avatar):
            if message.get("error"):
                st.error(str(message["error"]))
            else:
                st.markdown(str(message.get("content") or ""))
            if role == "assistant":
                if not message.get("error"):
                    _render_assistant_actions(
                        message=message,
                        msg_idx=idx,
                        is_last_assistant=(idx == last_assistant_idx),
                        original_prompt=_find_preceding_user_prompt(messages, idx),
                    )
                _render_sources_panel(
                    sources=list(message.get("sources") or []),
                    lang=str(message.get("lang") or lang),
                )

    # Bottom chat input (plus one-shot example card trigger)
    typed_prompt = st.chat_input(
        str(UI_COPY[lang]["chat_placeholder"]),
        key="chat_prompt_input",
    )
    prompt = pending_prompt or typed_prompt
    if not prompt:
        return

    _submit_prompt(
        prompt=prompt,
        lang=lang,
        model=model,
        repo_url=repo_url,
        uploads=uploads,
        welcome_slot=welcome_slot,
    )


if __name__ == "__main__":
    main()
