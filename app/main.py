"""Claude-inspired minimal Streamlit chat UI for Prompt Improver.

UI-only module: all model/backend logic lives in `app/backend.py` and styling
lives in `app/theme.py` so this file stays focused on layout and interaction.
"""

from __future__ import annotations

from html import escape
from pathlib import Path
import sys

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
from app.theme import inject_theme_css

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


def _init_session_state() -> None:
    """Initialize Streamlit session state keys once per session."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "uploader_key" not in st.session_state:
        st.session_state.uploader_key = 0
    if "pending_example_prompt" not in st.session_state:
        st.session_state.pending_example_prompt = None


def _reset_chat() -> None:
    """Clear conversation history, pending example prompt, and uploaded-file state."""
    st.session_state.messages = []
    st.session_state.uploader_key += 1
    st.session_state.pending_example_prompt = None


def _queue_example_prompt(example_prompt: str) -> None:
    """Stage an example prompt to run once on the current rerun."""
    st.session_state.pending_example_prompt = example_prompt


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

        st.divider()

        lang_keys = list(LANGUAGE_OPTIONS.keys())
        lang = st.selectbox(
            "Language",
            options=lang_keys,
            format_func=lambda code: LANGUAGE_OPTIONS[code],
            index=0,
        )

        model_keys = list(MODEL_OPTIONS.keys())
        model = st.radio(
            "Model",
            options=model_keys,
            format_func=lambda key: MODEL_OPTIONS[key],
            index=0,
        )

        st.divider()

        repo_url = st.text_input(
            "Repository URL (optional)",
            placeholder="https://github.com/owner/repo",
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
                        on_click=_queue_example_prompt,
                        args=(card["prompt"],),
                    )

    st.markdown(
        f'<div class="pi-input-hint">{input_hint}</div>',
        unsafe_allow_html=True,
    )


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

    with st.chat_message("assistant", avatar="✨"):
        sources: list[dict[str, str]] = []
        try:
            response = run_improver(
                request=prompt,
                lang=lang,
                model=model,
                uploads=uploads or None,
                repo_url=repo_url or None,
            )
            sources = response.sources
            streamed = st.write_stream(response.stream)
            assistant_text = str(streamed or "").strip()
            if not assistant_text:
                raise ImproverError(
                    f"Model `{response.model_id}` returned an empty response. Please try again."
                )
            _render_sources_panel(sources=sources, lang=lang)
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": assistant_text,
                    "sources": sources,
                    "lang": lang,
                    "model_id": response.model_id,
                }
            )
        except ImproverError as exc:
            error_msg = str(exc)
            st.error(error_msg)
            _render_sources_panel(sources=[], lang=lang)
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": "",
                    "error": error_msg,
                    "sources": [],
                    "lang": lang,
                }
            )
        except Exception:
            error_msg = (
                "An unexpected error occurred while generating the response. "
                "Please verify the LLM server is running and try again."
            )
            st.error(error_msg)
            _render_sources_panel(sources=[], lang=lang)
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": "",
                    "error": error_msg,
                    "sources": [],
                    "lang": lang,
                }
            )


def main() -> None:
    """Entry point for `streamlit run app/main.py`."""
    st.set_page_config(
        page_title="Prompt Improver",
        page_icon="✨",
        layout="centered",
        initial_sidebar_state="expanded",
    )
    inject_theme_css()
    _init_session_state()

    lang, model, repo_url, uploads = _render_sidebar()

    pending_prompt: str | None = st.session_state.pending_example_prompt
    st.session_state.pending_example_prompt = None

    welcome_slot = st.empty()
    if not st.session_state.messages and not pending_prompt:
        with welcome_slot.container():
            _render_welcome(lang=lang, model=model)

    # Render conversation history
    for message in st.session_state.messages:
        role = message["role"]
        avatar = "✨" if role == "assistant" else None
        with st.chat_message(role, avatar=avatar):
            if message.get("error"):
                st.error(message["error"])
            else:
                st.markdown(message["content"])
            if role == "assistant":
                _render_sources_panel(
                    sources=message.get("sources", []),
                    lang=message.get("lang", lang),
                )

    # Bottom chat input (plus one-shot example card trigger)
    typed_prompt = st.chat_input(str(UI_COPY[lang]["chat_placeholder"]))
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
