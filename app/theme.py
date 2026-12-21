"""Warm-dark coral theme system for the Prompt Improver Streamlit UI.

Contains palette constants and CSS injection only (no business logic).
"""

from __future__ import annotations

import streamlit as st

BACKGROUND = "#171614"
SIDEBAR = "#1E1C1A"
SURFACE = "#25221F"
SURFACE_HOVER = "#2E2A27"
BORDER = "#3A3633"
BORDER_STRONG = "#4A4541"
TEXT = "#F2EEE8"
MUTED_TEXT = "#A8A29A"
ACCENT = "#E8704F"
ACCENT_HOVER = "#F08467"
ACCENT_PRESSED = "#CF5D3E"
TEXT_ON_ACCENT = "#1A0F0B"
SUCCESS = "#6FBF8B"
WARNING = "#E3B35A"
ERROR = "#E5666A"

PALETTE: dict[str, str] = {
    "background": BACKGROUND,
    "sidebar": SIDEBAR,
    "surface": SURFACE,
    "surface_hover": SURFACE_HOVER,
    "border": BORDER,
    "border_strong": BORDER_STRONG,
    "text": TEXT,
    "muted_text": MUTED_TEXT,
    "accent": ACCENT,
    "accent_hover": ACCENT_HOVER,
    "accent_pressed": ACCENT_PRESSED,
    "text_on_accent": TEXT_ON_ACCENT,
    "success": SUCCESS,
    "warning": WARNING,
    "error": ERROR,
}


def inject_theme_css() -> None:
    """Inject the warm-dark coral design system CSS once per rerun."""
    css = f"""
        <style>
        :root {{
            --pi-bg: {BACKGROUND};
            --pi-sidebar: {SIDEBAR};
            --pi-surface: {SURFACE};
            --pi-surface-hover: {SURFACE_HOVER};
            --pi-border: {BORDER};
            --pi-border-strong: {BORDER_STRONG};
            --pi-text: {TEXT};
            --pi-muted: {MUTED_TEXT};
            --pi-accent: {ACCENT};
            --pi-accent-hover: {ACCENT_HOVER};
            --pi-accent-pressed: {ACCENT_PRESSED};
            --pi-on-accent: {TEXT_ON_ACCENT};
            --pi-success: {SUCCESS};
            --pi-warning: {WARNING};
            --pi-error: {ERROR};
            --pi-radius-card: 12px;
            --pi-radius-input: 10px;
            --pi-transition: 150ms cubic-bezier(0.22, 1, 0.36, 1);
            accent-color: {ACCENT};
        }}

        /* App canvas & readable reading width (~760px) */
        [data-testid="stAppViewContainer"] {{
            background-color: var(--pi-bg);
            color: var(--pi-text);
            font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
        }}
        .block-container {{
            max-width: 760px;
            padding-top: 2rem;
            padding-bottom: 5.5rem;
        }}

        /* Hide noisy default Streamlit chrome while keeping sidebar toggle */
        #MainMenu {{ visibility: hidden; }}
        footer {{ visibility: hidden; }}

        /* Text selection & links */
        ::selection {{
            background-color: var(--pi-accent);
            color: var(--pi-on-accent);
        }}
        a, a:visited {{
            color: var(--pi-accent);
            transition: color var(--pi-transition);
        }}
        a:hover {{
            color: var(--pi-accent-hover);
        }}

        /* Subtle thin scrollbars */
        * {{
            scrollbar-width: thin;
            scrollbar-color: var(--pi-border) var(--pi-bg);
        }}
        ::-webkit-scrollbar {{
            width: 6px;
            height: 6px;
        }}
        ::-webkit-scrollbar-track {{
            background: var(--pi-bg);
        }}
        ::-webkit-scrollbar-thumb {{
            background: var(--pi-border);
            border-radius: 999px;
        }}
        ::-webkit-scrollbar-thumb:hover {{
            background: var(--pi-border-strong);
        }}

        /* Sidebar surface, brand & controls */
        [data-testid="stSidebar"] {{
            background-color: var(--pi-sidebar);
            border-right: 1px solid var(--pi-border);
        }}
        .pi-sidebar-brand {{
            font-family: Georgia, "Times New Roman", serif;
            font-size: 1.32rem;
            font-weight: 600;
            letter-spacing: -0.01em;
            color: var(--pi-text);
            margin-bottom: 0.15rem;
        }}
        .pi-sidebar-brand span {{
            color: var(--pi-accent);
        }}
        .pi-sidebar-tagline {{
            font-size: 0.82rem;
            color: var(--pi-muted);
            margin-bottom: 1rem;
        }}

        /* Accessible keyboard focus rings */
        button:focus-visible,
        input:focus-visible,
        textarea:focus-visible,
        select:focus-visible,
        [tabindex]:focus-visible,
        [data-testid="stSelectbox"] [role="combobox"]:focus-visible,
        [data-testid="stChatInput"] textarea:focus-visible {{
            outline: 2px solid var(--pi-accent) !important;
            outline-offset: 2px !important;
            box-shadow: none !important;
        }}

        /* Buttons (global secondary & primary) */
        [data-testid="stButton"] button,
        [data-testid="baseButton-secondary"],
        [data-testid="baseButton-primary"] {{
            border-radius: var(--pi-radius-input);
            transition: background-color var(--pi-transition),
                        border-color var(--pi-transition),
                        color var(--pi-transition),
                        transform var(--pi-transition);
        }}
        [data-testid="stButton"] button[kind="secondary"],
        [data-testid="baseButton-secondary"] {{
            background-color: var(--pi-surface);
            color: var(--pi-text);
            border: 1px solid var(--pi-border);
        }}
        [data-testid="stButton"] button[kind="secondary"]:hover,
        [data-testid="baseButton-secondary"]:hover {{
            background-color: var(--pi-surface-hover);
            border-color: var(--pi-border-strong);
            color: var(--pi-text);
        }}
        [data-testid="stButton"] button[kind="secondary"]:active,
        [data-testid="baseButton-secondary"]:active {{
            background-color: var(--pi-sidebar);
            border-color: var(--pi-accent);
        }}
        [data-testid="stButton"] button[kind="primary"],
        [data-testid="baseButton-primary"] {{
            background-color: var(--pi-accent);
            color: var(--pi-on-accent);
            border: 1px solid var(--pi-accent);
            font-weight: 600;
        }}
        [data-testid="stButton"] button[kind="primary"]:hover,
        [data-testid="baseButton-primary"]:hover {{
            background-color: var(--pi-accent-hover);
            border-color: var(--pi-accent-hover);
            color: var(--pi-on-accent);
        }}
        [data-testid="stButton"] button[kind="primary"]:active,
        [data-testid="baseButton-primary"]:active {{
            background-color: var(--pi-accent-pressed);
            border-color: var(--pi-accent-pressed);
            color: var(--pi-on-accent);
        }}

        /* Inputs, selectboxes, file uploader, and chat input */
        [data-testid="stTextInput"] input,
        [data-testid="stSelectbox"] > div > div,
        [data-testid="stFileUploaderDropzone"] {{
            background-color: var(--pi-surface);
            color: var(--pi-text);
            border: 1px solid var(--pi-border);
            border-radius: var(--pi-radius-input);
            transition: border-color var(--pi-transition), background-color var(--pi-transition);
        }}
        [data-testid="stTextInput"] input:hover,
        [data-testid="stSelectbox"] > div > div:hover,
        [data-testid="stFileUploaderDropzone"]:hover {{
            border-color: var(--pi-border-strong);
        }}
        [data-testid="stTextInput"] input:focus {{
            border-color: var(--pi-accent);
        }}

        /* Radio buttons: replace Streamlit red with coral accent + hover feedback */
        [data-testid="stRadio"] label {{
            border-radius: var(--pi-radius-input);
            padding: 0.28rem 0.45rem;
            margin: 0.08rem -0.45rem;
            transition: background-color var(--pi-transition);
        }}
        [data-testid="stRadio"] label:hover {{
            background-color: var(--pi-surface);
        }}
        [data-testid="stRadio"] input[type="radio"] {{
            accent-color: var(--pi-accent);
        }}
        [data-testid="stRadio"] [role="radiogroup"] > label > div:first-child {{
            border-color: var(--pi-border-strong);
        }}
        [data-testid="stRadio"] label:has(input:checked) > div:first-child {{
            border-color: var(--pi-accent) !important;
            background-color: var(--pi-accent) !important;
        }}
        [data-testid="stRadio"] label:has(input:checked) > div:first-child > div {{
            background-color: var(--pi-on-accent) !important;
        }}

        /* Progress bars & spinners */
        [data-testid="stProgress"] > div > div > div > div {{
            background-color: var(--pi-accent);
        }}
        [data-testid="stSpinner"] svg,
        [data-testid="stSpinner"] > div > i {{
            border-top-color: var(--pi-accent) !important;
            color: var(--pi-accent) !important;
        }}

        /* Bottom chat input container */
        [data-testid="stBottom"] {{
            background: linear-gradient(to top, var(--pi-bg) 78%, transparent);
        }}
        [data-testid="stChatInput"] {{
            max-width: 760px;
            margin: 0 auto;
        }}
        [data-testid="stChatInput"] > div {{
            background-color: var(--pi-surface);
            border: 1px solid var(--pi-border);
            border-radius: var(--pi-radius-card);
            transition: border-color var(--pi-transition), background-color var(--pi-transition);
        }}
        [data-testid="stChatInput"] > div:focus-within {{
            border-color: var(--pi-accent);
        }}
        [data-testid="stChatInput"] textarea {{
            color: var(--pi-text);
        }}
        [data-testid="stChatInput"] textarea::placeholder {{
            color: var(--pi-muted);
        }}
        [data-testid="stChatInputSubmitButton"] {{
            background-color: var(--pi-accent);
            color: var(--pi-on-accent);
            border-radius: var(--pi-radius-input);
            transition: background-color var(--pi-transition);
        }}
        [data-testid="stChatInputSubmitButton"]:hover:not(:disabled) {{
            background-color: var(--pi-accent-hover);
        }}
        [data-testid="stChatInputSubmitButton"]:active:not(:disabled) {{
            background-color: var(--pi-accent-pressed);
        }}
        [data-testid="stChatInputSubmitButton"]:disabled {{
            background-color: var(--pi-surface-hover);
            color: var(--pi-muted);
        }}

        /* Welcome entrance animation */
        @keyframes piFadeRise {{
            from {{
                opacity: 0;
                transform: translateY(10px);
            }}
            to {{
                opacity: 1;
                transform: translateY(0);
            }}
        }}
        .pi-welcome {{
            text-align: center;
            margin: 4vh auto 1.75rem auto;
            max-width: 36rem;
            animation: piFadeRise 400ms cubic-bezier(0.22, 1, 0.36, 1) both;
        }}
        .pi-welcome-mark {{
            font-size: 2rem;
            color: var(--pi-accent);
            margin-bottom: 0.45rem;
            line-height: 1;
        }}
        .pi-welcome-title {{
            font-family: Georgia, "Times New Roman", serif;
            font-size: 1.95rem;
            font-weight: 500;
            line-height: 1.25;
            color: var(--pi-text);
            margin-bottom: 0.65rem;
        }}
        .pi-welcome-sub {{
            font-size: 0.98rem;
            color: var(--pi-muted);
            line-height: 1.55;
            margin-bottom: 1.15rem;
        }}

        /* Non-clickable status pills (explicitly distinct from buttons) */
        .pi-pill-row {{
            display: inline-flex;
            gap: 0.5rem;
            flex-wrap: wrap;
            justify-content: center;
        }}
        .pi-pill {{
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            font-size: 0.75rem;
            font-weight: 500;
            line-height: 1.2;
            padding: 0.22rem 0.62rem;
            border-radius: 999px;
            background-color: var(--pi-sidebar);
            border: 1px solid var(--pi-border);
            color: var(--pi-muted);
            cursor: default;
            user-select: none;
            pointer-events: none;
        }}
        .pi-pill-dot {{
            width: 6px;
            height: 6px;
            border-radius: 50%;
            display: inline-block;
            flex-shrink: 0;
        }}
        .pi-pill-dot--model {{
            background-color: var(--pi-accent);
        }}
        .pi-pill-dot--lang {{
            background-color: var(--pi-success);
        }}

        /* 2x2 Example Prompt Cards */
        .pi-examples-heading {{
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            color: var(--pi-muted);
            margin-bottom: 0.65rem;
        }}
        [class*="st-key-example_card_"] button {{
            background-color: var(--pi-surface) !important;
            color: var(--pi-text) !important;
            border: 1px solid var(--pi-border) !important;
            border-radius: var(--pi-radius-card) !important;
            padding: 0.9rem 1.05rem !important;
            min-height: 5.25rem;
            text-align: left !important;
            justify-content: flex-start !important;
            align-items: flex-start !important;
            white-space: normal !important;
            line-height: 1.45 !important;
            transition: transform var(--pi-transition),
                        background-color var(--pi-transition),
                        border-color var(--pi-transition) !important;
        }}
        [class*="st-key-example_card_"] button:hover {{
            transform: translateY(-2px);
            background-color: var(--pi-surface-hover) !important;
            border-color: var(--pi-accent) !important;
            color: var(--pi-text) !important;
        }}
        [class*="st-key-example_card_"] button:active {{
            transform: translateY(0);
            background-color: var(--pi-sidebar) !important;
            border-color: var(--pi-accent-pressed) !important;
        }}
        [class*="st-key-example_card_"] button p {{
            text-align: left;
            margin: 0;
            color: var(--pi-muted);
            font-size: 0.86rem;
            line-height: 1.4;
        }}
        [class*="st-key-example_card_"] button p:first-child {{
            color: var(--pi-text);
            font-size: 0.95rem;
            font-weight: 600;
            margin-bottom: 0.25rem;
        }}

        /* Keyboard shortcut hint on empty state */
        .pi-input-hint {{
            text-align: center;
            font-size: 0.78rem;
            color: var(--pi-muted);
            margin-top: 0.75rem;
        }}

        /* Chat bubbles: user vs assistant distinction */
        [data-testid="stChatMessage"] {{
            padding: 1rem 1.15rem;
            border-radius: var(--pi-radius-card);
            margin-bottom: 0.75rem;
            border: 1px solid var(--pi-border);
            background-color: var(--pi-sidebar);
            line-height: 1.6;
        }}
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
            background-color: var(--pi-surface);
            border-color: var(--pi-border-strong);
        }}
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {{
            background-color: var(--pi-sidebar);
            border-color: var(--pi-border);
            border-left: 3px solid var(--pi-accent);
        }}
        [data-testid="stChatMessage"] p,
        [data-testid="stChatMessage"] li {{
            color: var(--pi-text);
            line-height: 1.65;
        }}

        /* Code blocks inside chat & copy button */
        [data-testid="stCode"],
        [data-testid="stChatMessage"] pre {{
            background-color: var(--pi-surface) !important;
            border: 1px solid var(--pi-border) !important;
            border-radius: var(--pi-radius-input) !important;
            font-family: ui-monospace, "Cascadia Code", Consolas, "Courier New", monospace;
        }}
        [data-testid="stCode"] button,
        [data-testid="stCodeCopyButton"] {{
            color: var(--pi-muted) !important;
            opacity: 0.9 !important;
            transition: color var(--pi-transition), background-color var(--pi-transition) !important;
        }}
        [data-testid="stCode"] button:hover,
        [data-testid="stCodeCopyButton"]:hover {{
            color: var(--pi-accent) !important;
            background-color: var(--pi-surface-hover) !important;
        }}

        /* Sources expander */
        [data-testid="stExpander"] {{
            background-color: var(--pi-surface);
            border: 1px solid var(--pi-border);
            border-radius: var(--pi-radius-card);
            margin-top: 0.55rem;
            transition: border-color var(--pi-transition);
        }}
        [data-testid="stExpander"]:hover {{
            border-color: var(--pi-border-strong);
        }}

        /* Semantic alerts */
        [data-testid="stAlert"] {{
            border-radius: var(--pi-radius-input);
            border: 1px solid var(--pi-border);
        }}

        /* Stack 2x2 example grid cleanly on narrow viewports */
        @media (max-width: 640px) {{
            .st-key-pi_example_grid [data-testid="stHorizontalBlock"] {{
                flex-direction: column;
                gap: 0.55rem;
            }}
        }}

        /* Respect reduced motion preferences */
        @media (prefers-reduced-motion: reduce) {{
            *, *::before, *::after {{
                animation: none !important;
                transition: none !important;
            }}
            [class*="st-key-example_card_"] button:hover {{
                transform: none !important;
            }}
        }}
        </style>
    """
    st.markdown(css, unsafe_allow_html=True)
