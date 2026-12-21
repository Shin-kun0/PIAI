"""Light and warm-dark coral theme system for the Prompt Improver Streamlit UI.

Contains palette constants and CSS injection only (no business logic).
"""

from __future__ import annotations

import streamlit as st

# Backward-compatible dark palette constants (consumed by tests/test_ui_theme.py)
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

DARK_PALETTE: dict[str, str] = {
    "bg": BACKGROUND,
    "sidebar": SIDEBAR,
    "surface": SURFACE,
    "surface_hover": SURFACE_HOVER,
    "border": BORDER,
    "border_strong": BORDER_STRONG,
    "text": TEXT,
    "muted": MUTED_TEXT,
    "accent": ACCENT,
    "accent_hover": ACCENT_HOVER,
    "accent_pressed": ACCENT_PRESSED,
    "on_accent": TEXT_ON_ACCENT,
    "success": SUCCESS,
    "warning": WARNING,
    "error": ERROR,
}

LIGHT_PALETTE: dict[str, str] = {
    "bg": "#FAF7F2",
    "sidebar": "#F1ECE4",
    "surface": "#FFFFFF",
    "surface_hover": "#F5EFE6",
    "border": "#E0D8CC",
    "border_strong": "#C8BEB0",
    "text": "#1F1B17",
    "muted": "#5F5850",
    "accent": "#BF4524",
    "accent_hover": "#A93C1E",
    "accent_pressed": "#923319",
    "on_accent": "#FFFFFF",
    "success": "#2F7D4F",
    "warning": "#8A5A00",
    "error": "#B3261E",
}

THEMES: dict[str, dict[str, str]] = {
    "dark": DARK_PALETTE,
    "light": LIGHT_PALETTE,
}


def normalize_theme_mode(mode: str | None) -> str:
    """Normalize a requested theme mode to 'dark' or 'light' (invalid falls back to 'dark')."""
    if isinstance(mode, str) and mode.strip().lower() == "light":
        return "light"
    return "dark"


def apply_theme(mode: str = "dark") -> str:
    """Inject CSS variables and component styles for 'dark' or 'light' mode."""
    resolved = normalize_theme_mode(mode)
    p = THEMES[resolved]

    css = f"""
        <style>
        :root {{
            color-scheme: {resolved};
            --bg: {p["bg"]};
            --sidebar: {p["sidebar"]};
            --surface: {p["surface"]};
            --surface-hover: {p["surface_hover"]};
            --border: {p["border"]};
            --border-strong: {p["border_strong"]};
            --text: {p["text"]};
            --muted: {p["muted"]};
            --accent: {p["accent"]};
            --accent-hover: {p["accent_hover"]};
            --accent-pressed: {p["accent_pressed"]};
            --on-accent: {p["on_accent"]};
            --success: {p["success"]};
            --warning: {p["warning"]};
            --error: {p["error"]};
            --radius-card: 12px;
            --radius-input: 10px;
            --transition: 150ms cubic-bezier(0.22, 1, 0.36, 1);
            accent-color: var(--accent);
        }}

        /* App canvas, header & readable reading width (~760px) */
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {{
            background-color: var(--bg);
            color: var(--text);
            font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
        }}
        [data-testid="stHeader"] {{
            background-color: var(--bg);
            color: var(--text);
        }}
        [data-testid="stHeader"] button,
        [data-testid="stToolbar"] button,
        [data-testid="stSidebarCollapseButton"] button,
        [data-testid="collapsedControl"] button {{
            color: var(--text);
        }}
        .block-container,
        [data-testid="stMainBlockContainer"] {{
            max-width: 760px;
            padding-top: 2rem;
            padding-bottom: 5.5rem;
        }}

        /* Hide noisy default Streamlit chrome while keeping sidebar toggle */
        #MainMenu {{ visibility: hidden; }}
        footer {{ visibility: hidden; }}

        /* Typography & captions */
        .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6,
        .stApp p, .stApp li, .stApp label {{
            color: var(--text);
        }}
        [data-testid="stCaptionContainer"],
        [data-testid="stCaptionContainer"] p {{
            color: var(--muted) !important;
        }}

        /* Text selection & links */
        ::selection {{
            background-color: var(--accent);
            color: var(--on-accent);
        }}
        a, a:visited {{
            color: var(--accent);
            transition: color var(--transition);
        }}
        a:hover {{
            color: var(--accent-hover);
        }}

        /* Subtle thin scrollbars */
        * {{
            scrollbar-width: thin;
            scrollbar-color: var(--border) var(--bg);
        }}
        ::-webkit-scrollbar {{
            width: 6px;
            height: 6px;
        }}
        ::-webkit-scrollbar-track {{
            background: var(--bg);
        }}
        ::-webkit-scrollbar-thumb {{
            background: var(--border);
            border-radius: 999px;
        }}
        ::-webkit-scrollbar-thumb:hover {{
            background: var(--border-strong);
        }}

        /* Sidebar surface, brand & controls */
        [data-testid="stSidebar"],
        [data-testid="stSidebarContent"] {{
            background-color: var(--sidebar);
            color: var(--text);
            border-right: 1px solid var(--border);
        }}
        [data-testid="stSidebarUserContent"] {{
            padding-bottom: 1rem;
        }}
        [data-testid="stSidebar"] hr {{
            border-color: var(--border);
        }}
        .pi-sidebar-brand {{
            font-family: Georgia, "Times New Roman", serif;
            font-size: 1.32rem;
            font-weight: 600;
            letter-spacing: -0.01em;
            color: var(--text);
            margin-bottom: 0.15rem;
        }}
        .pi-sidebar-brand span {{
            color: var(--accent);
        }}
        .pi-sidebar-tagline {{
            font-size: 0.82rem;
            color: var(--muted);
            margin-bottom: 1rem;
        }}

        /* Sticky bottom theme toggle inside sidebar */
        .st-key-pi_sidebar_theme_footer {{
            position: sticky;
            bottom: 0;
            z-index: 2;
            background-color: var(--sidebar);
            border-top: 1px solid var(--border);
            padding-top: 0.75rem;
            padding-bottom: 0.35rem;
            margin-top: 1rem;
        }}

        /* Accessible keyboard focus rings */
        button:focus-visible,
        input:focus-visible,
        textarea:focus-visible,
        select:focus-visible,
        [tabindex]:focus-visible,
        [data-testid="stSelectbox"] [role="combobox"]:focus-visible,
        [data-testid="stChatInput"] textarea:focus-visible,
        [data-testid="stSegmentedControl"] button:focus-visible {{
            outline: 2px solid var(--accent) !important;
            outline-offset: 2px !important;
            box-shadow: none !important;
        }}

        /* Buttons & download buttons */
        [data-testid="stButton"] button,
        [data-testid="stDownloadButton"] button,
        [data-testid="baseButton-secondary"],
        [data-testid="baseButton-primary"] {{
            border-radius: var(--radius-input);
            transition: background-color var(--transition),
                        border-color var(--transition),
                        color var(--transition),
                        transform var(--transition);
        }}
        [data-testid="stButton"] button[kind="secondary"],
        [data-testid="stDownloadButton"] button,
        [data-testid="baseButton-secondary"] {{
            background-color: var(--surface);
            color: var(--text);
            border: 1px solid var(--border);
        }}
        [data-testid="stButton"] button[kind="secondary"]:hover:not(:disabled),
        [data-testid="stDownloadButton"] button:hover:not(:disabled),
        [data-testid="baseButton-secondary"]:hover:not(:disabled) {{
            background-color: var(--surface-hover);
            border-color: var(--border-strong);
            color: var(--text);
        }}
        [data-testid="stButton"] button[kind="secondary"]:active:not(:disabled),
        [data-testid="stDownloadButton"] button:active:not(:disabled),
        [data-testid="baseButton-secondary"]:active:not(:disabled) {{
            background-color: var(--sidebar);
            border-color: var(--accent);
        }}
        [data-testid="stButton"] button[kind="primary"],
        [data-testid="baseButton-primary"] {{
            background-color: var(--accent);
            color: var(--on-accent);
            border: 1px solid var(--accent);
            font-weight: 600;
        }}
        [data-testid="stButton"] button[kind="primary"] p,
        [data-testid="stButton"] button[kind="primary"] span,
        [data-testid="baseButton-primary"] p {{
            color: var(--on-accent);
        }}
        [data-testid="stButton"] button[kind="primary"]:hover:not(:disabled),
        [data-testid="baseButton-primary"]:hover:not(:disabled) {{
            background-color: var(--accent-hover);
            border-color: var(--accent-hover);
            color: var(--on-accent);
        }}
        [data-testid="stButton"] button[kind="primary"]:active:not(:disabled),
        [data-testid="baseButton-primary"]:active:not(:disabled) {{
            background-color: var(--accent-pressed);
            border-color: var(--accent-pressed);
            color: var(--on-accent);
        }}

        /* Inputs, text areas, selectboxes, dropdown popovers & file uploader */
        [data-testid="stTextInput"] > div > div,
        [data-testid="stTextInput"] input,
        [data-testid="stTextArea"] > div > div,
        [data-testid="stTextArea"] textarea,
        [data-testid="stSelectbox"] [data-baseweb="select"] > div,
        [data-testid="stFileUploaderDropzone"] {{
            background-color: var(--surface);
            color: var(--text);
            border-color: var(--border);
            border-radius: var(--radius-input);
            transition: border-color var(--transition), background-color var(--transition);
        }}
        [data-testid="stTextInput"] input::placeholder,
        [data-testid="stTextArea"] textarea::placeholder {{
            color: var(--muted);
        }}
        [data-testid="stSelectbox"] [data-baseweb="select"] span,
        [data-testid="stSelectbox"] svg {{
            color: var(--text);
            fill: var(--text);
        }}
        [data-baseweb="popover"],
        [data-baseweb="menu"],
        [role="listbox"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
        }}
        [role="option"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
        }}
        [role="option"]:hover,
        [role="option"][aria-selected="true"] {{
            background-color: var(--surface-hover) !important;
            color: var(--text) !important;
        }}
        [data-testid="stTextInput"] > div > div:hover,
        [data-testid="stTextArea"] > div > div:hover,
        [data-testid="stSelectbox"] [data-baseweb="select"] > div:hover,
        [data-testid="stFileUploaderDropzone"]:hover {{
            border-color: var(--border-strong);
        }}
        [data-testid="stTextInput"] > div > div:focus-within,
        [data-testid="stTextArea"] > div > div:focus-within {{
            border-color: var(--accent);
        }}
        [data-testid="stFileUploaderDropzone"] button {{
            background-color: var(--sidebar);
            color: var(--text);
            border: 1px solid var(--border);
            border-radius: var(--radius-input);
        }}
        [data-testid="stFileUploaderDropzone"] small,
        [data-testid="stFileUploaderDropzoneInstructions"] span {{
            color: var(--muted);
        }}

        /* Radio buttons & toggles */
        [data-testid="stRadio"] label {{
            border-radius: var(--radius-input);
            padding: 0.28rem 0.45rem;
            margin: 0.08rem -0.45rem;
            color: var(--text);
            transition: background-color var(--transition);
        }}
        [data-testid="stRadio"] label:hover {{
            background-color: var(--surface);
        }}
        [data-testid="stRadio"] input[type="radio"] {{
            accent-color: var(--accent);
        }}
        [data-testid="stRadio"] [role="radiogroup"] > label > div:first-child {{
            border-color: var(--border-strong);
        }}
        [data-testid="stRadio"] label:has(input:checked) > div:first-child {{
            border-color: var(--accent) !important;
            background-color: var(--accent) !important;
        }}
        [data-testid="stRadio"] label:has(input:checked) > div:first-child > div {{
            background-color: var(--on-accent) !important;
        }}
        [data-testid="stCheckbox"] label,
        [data-testid="stCheckbox"] label p {{
            color: var(--text);
        }}
        [data-testid="stCheckbox"] input:checked + div,
        [role="switch"][aria-checked="true"] {{
            background-color: var(--accent) !important;
        }}

        /* Segmented control (Light / Dark theme toggle) */
        [data-testid="stSegmentedControl"] [data-baseweb="button-group"] {{
            background-color: var(--surface);
            border: 1px solid var(--border);
            border-radius: var(--radius-input);
            padding: 2px;
        }}
        [data-testid="stSegmentedControl"] button {{
            background-color: transparent;
            color: var(--muted);
            border-radius: 8px;
            border: none;
            transition: background-color var(--transition), color var(--transition);
        }}
        [data-testid="stSegmentedControl"] button:hover {{
            color: var(--text);
            background-color: var(--surface-hover);
        }}
        [data-testid="stSegmentedControl"] button[aria-pressed="true"],
        [data-testid="stSegmentedControl"] button[aria-checked="true"],
        [data-testid="stSegmentedControl"] button[kind="segmented_controlActive"],
        [data-testid="stSegmentedControl"] button[kind="pillsActive"] {{
            background-color: var(--accent) !important;
            color: var(--on-accent) !important;
        }}
        [data-testid="stSegmentedControl"] button[aria-pressed="true"] p,
        [data-testid="stSegmentedControl"] button[aria-pressed="true"] span,
        [data-testid="stSegmentedControl"] button[aria-checked="true"] p,
        [data-testid="stSegmentedControl"] button[aria-checked="true"] span,
        [data-testid="stSegmentedControl"] button[kind="segmented_controlActive"] p,
        [data-testid="stSegmentedControl"] button[kind="segmented_controlActive"] span {{
            color: var(--on-accent) !important;
        }}

        /* Progress bars & spinners */
        [data-testid="stProgress"] > div > div > div > div {{
            background-color: var(--accent);
        }}
        [data-testid="stSpinner"] svg,
        [data-testid="stSpinner"] > div > i {{
            border-top-color: var(--accent) !important;
            color: var(--accent) !important;
        }}

        /* Bottom chat input container */
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div {{
            background-color: var(--bg);
        }}
        [data-testid="stChatInput"] {{
            max-width: 760px;
            margin: 0 auto;
        }}
        [data-testid="stChatInput"] > div {{
            background-color: var(--surface);
            border: 1px solid var(--border);
            border-radius: var(--radius-card);
            transition: border-color var(--transition), background-color var(--transition);
        }}
        [data-testid="stChatInput"] > div:focus-within {{
            border-color: var(--accent);
        }}
        [data-testid="stChatInput"] textarea {{
            color: var(--text);
            caret-color: var(--accent);
        }}
        [data-testid="stChatInput"] textarea::placeholder {{
            color: var(--muted);
        }}
        [data-testid="stChatInputSubmitButton"] {{
            background-color: var(--accent);
            color: var(--on-accent);
            border-radius: var(--radius-input);
            transition: background-color var(--transition);
        }}
        [data-testid="stChatInputSubmitButton"]:hover:not(:disabled) {{
            background-color: var(--accent-hover);
        }}
        [data-testid="stChatInputSubmitButton"]:active:not(:disabled) {{
            background-color: var(--accent-pressed);
        }}
        [data-testid="stChatInputSubmitButton"]:disabled {{
            background-color: var(--surface-hover);
            color: var(--muted);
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
            color: var(--accent);
            margin-bottom: 0.45rem;
            line-height: 1;
        }}
        .pi-welcome-title {{
            font-family: Georgia, "Times New Roman", serif;
            font-size: 1.95rem;
            font-weight: 500;
            line-height: 1.25;
            color: var(--text);
            margin-bottom: 0.65rem;
        }}
        .pi-welcome-sub {{
            font-size: 0.98rem;
            color: var(--muted);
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
            background-color: var(--sidebar);
            border: 1px solid var(--border);
            color: var(--muted);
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
            background-color: var(--accent);
        }}
        .pi-pill-dot--lang {{
            background-color: var(--success);
        }}

        /* 2x2 Example Prompt Cards */
        .pi-examples-heading {{
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            color: var(--muted);
            margin-bottom: 0.65rem;
        }}
        [class*="st-key-example_card_"] button {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-card) !important;
            padding: 0.9rem 1.05rem !important;
            min-height: 5.25rem;
            text-align: left !important;
            justify-content: flex-start !important;
            align-items: flex-start !important;
            white-space: normal !important;
            line-height: 1.45 !important;
            transition: transform var(--transition),
                        background-color var(--transition),
                        border-color var(--transition) !important;
        }}
        [class*="st-key-example_card_"] button:hover {{
            transform: translateY(-2px);
            background-color: var(--surface-hover) !important;
            border-color: var(--accent) !important;
            color: var(--text) !important;
        }}
        [class*="st-key-example_card_"] button:active {{
            transform: translateY(0);
            background-color: var(--sidebar) !important;
            border-color: var(--accent-pressed) !important;
        }}
        [class*="st-key-example_card_"] button p {{
            text-align: left;
            margin: 0;
            color: var(--muted);
            font-size: 0.86rem;
            line-height: 1.4;
        }}
        [class*="st-key-example_card_"] button p:first-child {{
            color: var(--text);
            font-size: 0.95rem;
            font-weight: 600;
            margin-bottom: 0.25rem;
        }}

        /* Keyboard shortcut hint on empty state */
        .pi-input-hint {{
            text-align: center;
            font-size: 0.78rem;
            color: var(--muted);
            margin-top: 0.75rem;
        }}

        /* Chat bubbles: user vs assistant distinction */
        [data-testid="stChatMessage"] {{
            padding: 1rem 1.15rem;
            border-radius: var(--radius-card);
            margin-bottom: 0.75rem;
            border: 1px solid var(--border);
            background-color: var(--sidebar);
            line-height: 1.6;
        }}
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
            background-color: var(--surface);
            border-color: var(--border-strong);
        }}
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {{
            background-color: var(--sidebar);
            border-color: var(--border);
            border-left: 3px solid var(--accent);
        }}
        [data-testid="stChatMessage"] p,
        [data-testid="stChatMessage"] li {{
            color: var(--text);
            line-height: 1.65;
        }}

        /* Code blocks & copy button */
        [data-testid="stCode"],
        [data-testid="stCode"] pre,
        [data-testid="stCode"] code,
        [data-testid="stChatMessage"] pre {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border-color: var(--border) !important;
            border-radius: var(--radius-input) !important;
            font-family: ui-monospace, "Cascadia Code", Consolas, "Courier New", monospace;
        }}
        [data-testid="stCode"] {{
            border: 1px solid var(--border) !important;
        }}
        [data-testid="stCode"] code span,
        [data-testid="stChatMessage"] pre code span {{
            color: var(--text) !important;
        }}
        [data-testid="stChatMessage"] :not(pre) > code {{
            background-color: var(--surface-hover);
            color: var(--text);
            border: 1px solid var(--border);
            border-radius: 6px;
            padding: 0.1rem 0.35rem;
        }}
        [data-testid="stCode"] button,
        [data-testid="stCodeCopyButton"] {{
            color: var(--muted) !important;
            opacity: 0.9 !important;
            transition: color var(--transition), background-color var(--transition) !important;
        }}
        [data-testid="stCode"] button:hover,
        [data-testid="stCodeCopyButton"]:hover {{
            color: var(--accent) !important;
            background-color: var(--surface-hover) !important;
        }}

        /* Sources expander */
        [data-testid="stExpander"] {{
            background-color: var(--surface);
            border: 1px solid var(--border);
            border-radius: var(--radius-card);
            margin-top: 0.55rem;
            transition: border-color var(--transition);
        }}
        [data-testid="stExpander"]:hover {{
            border-color: var(--border-strong);
        }}
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary p,
        [data-testid="stExpander"] summary svg {{
            color: var(--text);
            fill: var(--text);
        }}

        /* Semantic alerts */
        [data-testid="stAlert"] {{
            background-color: var(--surface);
            color: var(--text);
            border-radius: var(--radius-input);
            border: 1px solid var(--border);
        }}
        [data-testid="stAlert"] p {{
            color: var(--text);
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
    return resolved


def inject_theme_css() -> None:
    """Backward-compatible wrapper applying the default dark theme."""
    apply_theme("dark")
