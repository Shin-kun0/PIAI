"""Claude-inspired minimal Streamlit chat UI for Prompt Improver.

UI-only module: all model/backend logic lives in `app/backend.py` so this file
can be freely restyled without changing backend behavior.
"""

from __future__ import annotations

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

UI_COPY: dict[str, dict[str, str]] = {
    "en": {
        "welcome_title": "What prompt would you like to improve?",
        "welcome_subtitle": (
            "Share a rough task or draft below and I will rewrite it into a clear, "
            "structured prompt ready for any LLM."
        ),
        "chat_placeholder": "Describe your task or paste a draft prompt…",
        "sources_label": "Sources",
        "sources_empty": (
            "No sources attached yet. Grounded citations (D#, DB#, API#) will appear "
            "here once the RAG pipeline is connected."
        ),
    },
    "tr": {
        "welcome_title": "Hangi istemi geliştirmek istersiniz?",
        "welcome_subtitle": (
            "Taslak isteğinizi aşağıya yazın; net, yapılandırılmış ve doğrudan "
            "kullanıma hazır bir isteme dönüştüreyim."
        ),
        "chat_placeholder": "Görevinizi anlatın veya taslak isteminizi yapıştırın…",
        "sources_label": "Sources",
        "sources_empty": (
            "Henüz kaynak eklenmedi. RAG hattı bağlandığında dayanak atıfları "
            "(D#, DB#, API#) burada görünecektir."
        ),
    },
}


def _inject_styles() -> None:
    """Apply clean, Claude-inspired minimal styling compatible with light & dark themes."""
    st.markdown(
        """
        <style>
        /* Centered editorial reading width */
        .block-container {
            max-width: 48rem;
            padding-top: 2rem;
            padding-bottom: 5rem;
        }

        /* Hide noisy default Streamlit chrome */
        #MainMenu { visibility: hidden; }
        footer { visibility: hidden; }

        /* Sidebar typography & spacing */
        [data-testid="stSidebar"] {
            border-right: 1px solid rgba(128, 128, 128, 0.16);
        }
        .pi-sidebar-brand {
            font-family: Georgia, "Times New Roman", serif;
            font-size: 1.35rem;
            font-weight: 600;
            letter-spacing: -0.01em;
            margin-bottom: 0.15rem;
        }
        .pi-sidebar-brand span {
            color: #D97757;
        }
        .pi-sidebar-tagline {
            font-size: 0.82rem;
            opacity: 0.68;
            margin-bottom: 1rem;
        }

        /* Empty-state welcome block */
        .pi-welcome {
            text-align: center;
            margin: 14vh auto 2rem auto;
            max-width: 34rem;
        }
        .pi-welcome-mark {
            font-size: 2rem;
            color: #D97757;
            margin-bottom: 0.5rem;
        }
        .pi-welcome-title {
            font-family: Georgia, "Times New Roman", serif;
            font-size: 1.9rem;
            font-weight: 500;
            line-height: 1.25;
            margin-bottom: 0.65rem;
        }
        .pi-welcome-sub {
            font-size: 0.96rem;
            opacity: 0.72;
            line-height: 1.55;
            margin-bottom: 1.1rem;
        }
        .pi-pill-row {
            display: inline-flex;
            gap: 0.5rem;
            flex-wrap: wrap;
            justify-content: center;
        }
        .pi-pill {
            font-size: 0.78rem;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            border: 1px solid rgba(128, 128, 128, 0.26);
            opacity: 0.8;
        }

        /* Subtle chat bubble polish */
        [data-testid="stChatMessage"] {
            padding: 0.95rem 1.1rem;
            border-radius: 0.9rem;
            margin-bottom: 0.65rem;
            border: 1px solid rgba(128, 128, 128, 0.14);
        }

        /* Quiet Sources expander */
        [data-testid="stExpander"] {
            border: 1px solid rgba(128, 128, 128, 0.18);
            border-radius: 0.65rem;
            margin-top: 0.5rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _init_session_state() -> None:
    """Initialize Streamlit session state keys once per session."""
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "uploader_key" not in st.session_state:
        st.session_state.uploader_key = 0


def _reset_chat() -> None:
    """Clear conversation history and uploaded-file widget state."""
    st.session_state.messages = []
    st.session_state.uploader_key += 1


def _render_sidebar() -> tuple[str, str, str, list[object]]:
    """Render sidebar controls and return (lang, model, repo_url, uploads)."""
    with st.sidebar:
        st.markdown(
            '<div class="pi-sidebar-brand"><span>✦</span> Prompt Improver</div>'
            '<div class="pi-sidebar-tagline">PIAI · Local &amp; OpenAI-compatible</div>',
            unsafe_allow_html=True,
        )

        if st.button("＋ New chat", use_container_width=True):
            _reset_chat()
            st.rerun()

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
    with st.expander(copy["sources_label"], expanded=False):
        if sources:
            for item in sources:
                eid = item.get("id", "SRC")
                summary = item.get("summary", "")
                st.markdown(f"- **{eid}**: {summary}")
        else:
            st.caption(copy["sources_empty"])


def _render_welcome(lang: str, model: str) -> None:
    """Render centered Claude-like empty state before the first message."""
    copy = UI_COPY[lang]
    st.markdown(
        f"""
        <div class="pi-welcome">
            <div class="pi-welcome-mark">✦</div>
            <div class="pi-welcome-title">{copy["welcome_title"]}</div>
            <div class="pi-welcome-sub">{copy["welcome_subtitle"]}</div>
            <div class="pi-pill-row">
                <span class="pi-pill">{MODEL_OPTIONS[model]}</span>
                <span class="pi-pill">{LANGUAGE_OPTIONS[lang]}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    """Entry point for `streamlit run app/main.py`."""
    st.set_page_config(
        page_title="Prompt Improver",
        page_icon="✨",
        layout="centered",
        initial_sidebar_state="expanded",
    )
    _inject_styles()
    _init_session_state()

    lang, model, repo_url, uploads = _render_sidebar()

    welcome_slot = st.empty()
    if not st.session_state.messages:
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

    # Bottom chat input
    prompt = st.chat_input(UI_COPY[lang]["chat_placeholder"])
    if not prompt:
        return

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


if __name__ == "__main__":
    main()
