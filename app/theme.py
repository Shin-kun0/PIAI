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

        /* App canvas, top header & readable reading width (~760px) */
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {{
            background-color: var(--bg);
            color: var(--text);
            font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
        }}
        [data-testid="stHeader"],
        [data-testid="stToolbar"] {{
            background-color: var(--bg) !important;
            color: var(--text) !important;
        }}
        [data-testid="stHeader"] button,
        [data-testid="stToolbar"] button,
        [data-testid="stAppDeployButton"] button,
        [data-testid="stMainMenuButton"],
        [data-testid="stToolbarActionButton"],
        [data-testid="stExpandSidebarButton"] button,
        [data-testid="stSidebarCollapseButton"] button,
        [data-testid="collapsedControl"] button {{
            color: var(--text) !important;
            background-color: transparent !important;
        }}
        [data-testid="stAppDeployButton"] button:hover,
        [data-testid="stMainMenuButton"]:hover,
        [data-testid="stToolbarActionButton"]:hover,
        [data-testid="stExpandSidebarButton"] button:hover,
        [data-testid="stSidebarCollapseButton"] button:hover {{
            background-color: var(--surface-hover) !important;
            color: var(--text) !important;
        }}
        [data-testid="stMainMenuPopover"],
        [data-testid="stMainMenuList"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
            box-shadow: none !important;
        }}
        [data-testid="stMainMenuList"] button,
        [data-testid="stMainMenuItemLabel"] {{
            color: var(--text) !important;
            background-color: transparent !important;
        }}
        [data-testid="stMainMenuList"] button:hover {{
            background-color: var(--surface-hover) !important;
        }}
        [data-testid="stMainMenuDivider"] {{
            border-color: var(--border) !important;
        }}

        .block-container,
        [data-testid="stMainBlockContainer"] {{
            max-width: 760px;
            padding-top: 2rem;
            padding-bottom: 5.5rem;
        }}

        /* Keep sidebar toggle; hide default footer */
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
            background-color: var(--sidebar) !important;
            color: var(--text) !important;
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

        /* Accessible keyboard focus rings (excluding inner chat textarea & selectbox input) */
        button:focus-visible,
        input:not([role="combobox"]):focus-visible,
        textarea:not([data-testid="stChatInputTextArea"]):focus-visible,
        select:focus-visible,
        [tabindex]:not([data-testid="stCode"]):focus-visible,
        [data-testid="stButtonGroup"] button:focus-visible {{
            outline: 2px solid var(--accent) !important;
            outline-offset: 2px !important;
            box-shadow: none !important;
        }}

        /* Buttons & download buttons */
        [data-testid="stButton"] button,
        [data-testid="stDownloadButton"] button,
        [data-testid="baseButton-secondary"],
        [data-testid="baseButton-primary"],
        [data-testid="stBaseButton-secondary"],
        [data-testid="stBaseButton-primary"] {{
            border-radius: var(--radius-input);
            transition: background-color var(--transition),
                        border-color var(--transition),
                        color var(--transition),
                        transform var(--transition);
        }}
        [data-testid="stButton"] button[kind="secondary"],
        [data-testid="stDownloadButton"] button,
        [data-testid="baseButton-secondary"],
        [data-testid="stBaseButton-secondary"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
        }}
        [data-testid="stButton"] button[kind="secondary"] p,
        [data-testid="stDownloadButton"] button p,
        [data-testid="stBaseButton-secondary"] p {{
            color: var(--text) !important;
        }}
        [data-testid="stButton"] button[kind="secondary"]:hover:not(:disabled),
        [data-testid="stDownloadButton"] button:hover:not(:disabled),
        [data-testid="baseButton-secondary"]:hover:not(:disabled),
        [data-testid="stBaseButton-secondary"]:hover:not(:disabled) {{
            background-color: var(--surface-hover) !important;
            border-color: var(--border-strong) !important;
            color: var(--text) !important;
        }}
        [data-testid="stButton"] button[kind="secondary"]:active:not(:disabled),
        [data-testid="stDownloadButton"] button:active:not(:disabled),
        [data-testid="baseButton-secondary"]:active:not(:disabled),
        [data-testid="stBaseButton-secondary"]:active:not(:disabled) {{
            background-color: var(--sidebar) !important;
            border-color: var(--accent) !important;
        }}
        [data-testid="stButton"] button[kind="primary"],
        [data-testid="baseButton-primary"],
        [data-testid="stBaseButton-primary"] {{
            background-color: var(--accent) !important;
            color: var(--on-accent) !important;
            border: 1px solid var(--accent) !important;
            font-weight: 600;
        }}
        [data-testid="stButton"] button[kind="primary"] p,
        [data-testid="stButton"] button[kind="primary"] span,
        [data-testid="baseButton-primary"] p,
        [data-testid="stBaseButton-primary"] p,
        [data-testid="stBaseButton-primary"] span {{
            color: var(--on-accent) !important;
        }}
        [data-testid="stButton"] button[kind="primary"]:hover:not(:disabled),
        [data-testid="baseButton-primary"]:hover:not(:disabled),
        [data-testid="stBaseButton-primary"]:hover:not(:disabled) {{
            background-color: var(--accent-hover) !important;
            border-color: var(--accent-hover) !important;
            color: var(--on-accent) !important;
        }}
        [data-testid="stButton"] button[kind="primary"]:active:not(:disabled),
        [data-testid="baseButton-primary"]:active:not(:disabled),
        [data-testid="stBaseButton-primary"]:active:not(:disabled) {{
            background-color: var(--accent-pressed) !important;
            border-color: var(--accent-pressed) !important;
            color: var(--on-accent) !important;
        }}

        /* Selectbox & Multiselect closed control (Streamlit 1.68 React Aria + BaseWeb fallback) */
        [data-testid="stSelectbox"] div:has(> input[role="combobox"]),
        [data-testid="stSelectbox"] div:has(> [role="combobox"]),
        [data-testid="stMultiSelect"] div:has(> [data-testid="stMultiSelectTagsContainer"]),
        [data-testid="stSelectbox"] [data-baseweb="select"] > div {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
            box-shadow: none !important;
            transition: border-color var(--transition), background-color var(--transition);
        }}
        [data-testid="stSelectbox"] div:has(> input[role="combobox"]):hover,
        [data-testid="stSelectbox"] div:has(> [role="combobox"]):hover,
        [data-testid="stMultiSelect"] div:has(> [data-testid="stMultiSelectTagsContainer"]):hover,
        [data-testid="stSelectbox"] [data-baseweb="select"] > div:hover {{
            border-color: var(--accent) !important;
        }}
        [data-testid="stSelectbox"] div:has(> input[role="combobox"])[data-focus-within],
        [data-testid="stSelectbox"] div:has(> input[role="combobox"]):focus-within,
        [data-testid="stSelectbox"] div:has(> [role="combobox"]):focus-within,
        [data-testid="stMultiSelect"] div:has(> [data-testid="stMultiSelectTagsContainer"]):focus-within {{
            border-color: var(--accent) !important;
            outline: 2px solid var(--accent) !important;
            outline-offset: 2px !important;
        }}
        [data-testid="stSelectbox"] input[role="combobox"],
        [data-testid="stSelectbox"] [role="combobox"],
        [data-testid="stSelectbox"] input {{
            background-color: transparent !important;
            color: var(--text) !important;
            border: none !important;
            outline: none !important;
            box-shadow: none !important;
        }}
        [data-testid="stSelectbox"] input::placeholder {{
            color: var(--muted) !important;
        }}
        [data-testid="stSelectbox"] button,
        [data-testid="stSelectbox"] button[aria-label="Open"],
        [data-testid="stSelectbox"] button[aria-label="Clear value"],
        [data-testid="stMultiSelect"] button {{
            background-color: transparent !important;
            color: var(--text) !important;
            border: none !important;
        }}
        [data-testid="stSelectbox"] svg,
        [data-testid="stMultiSelect"] svg {{
            color: var(--text) !important;
            fill: currentColor !important;
        }}

        /* Selectbox / Multiselect dropdown popup portal (attached to body) */
        [data-testid="stSelectboxVirtualDropdown"],
        [data-testid="stMultiSelectDropdown"],
        [data-baseweb="popover"],
        [data-baseweb="menu"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
            box-shadow: none !important;
        }}
        [data-testid="stSelectboxVirtualDropdown"] [role="listbox"],
        [data-testid="stMultiSelectDropdown"] [role="listbox"],
        [role="listbox"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
        }}
        [role="option"],
        [role="option"] [data-item-hl],
        [role="option"] span {{
            background-color: transparent !important;
            color: var(--text) !important;
        }}
        [role="option"]:hover,
        [role="option"][data-hovered="true"] [data-item-hl],
        [role="option"][data-focused="true"] [data-item-hl],
        [role="option"]:hover [data-item-hl] {{
            background-color: var(--surface-hover) !important;
            color: var(--text) !important;
        }}
        [role="option"][aria-selected="true"] [data-item-hl],
        [role="option"][data-selected="true"] [data-item-hl] {{
            border-left: 3px solid var(--accent) !important;
            background-color: var(--surface-hover) !important;
            color: var(--text) !important;
            font-weight: 600;
        }}
        [role="option"][aria-selected="true"] span,
        [role="option"][data-selected="true"] span {{
            color: var(--text) !important;
        }}

        /* Text inputs & text areas */
        [data-testid="stTextInputRootElement"],
        [data-testid="stTextInput"] > div > div,
        [data-testid="stTextArea"] > div > div {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
            box-shadow: none !important;
            transition: border-color var(--transition), background-color var(--transition);
        }}
        [data-testid="stTextInputRootElement"]:hover,
        [data-testid="stTextInput"] > div > div:hover,
        [data-testid="stTextArea"] > div > div:hover {{
            border-color: var(--accent) !important;
        }}
        [data-testid="stTextInputRootElement"]:focus-within,
        [data-testid="stTextInput"] > div > div:focus-within,
        [data-testid="stTextArea"] > div > div:focus-within {{
            border-color: var(--accent) !important;
        }}
        [data-testid="stTextInputField"],
        [data-testid="stTextInput"] input,
        [data-testid="stTextArea"] textarea {{
            background-color: transparent !important;
            color: var(--text) !important;
            caret-color: var(--accent) !important;
        }}
        [data-testid="stTextInput"] input::placeholder,
        [data-testid="stTextArea"] textarea::placeholder {{
            color: var(--muted) !important;
        }}
        [data-testid="stTextInputClearButton"] {{
            color: var(--muted) !important;
        }}

        /* File uploader dropzone & uploaded file chips */
        [data-testid="stFileUploaderDropzone"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
            transition: border-color var(--transition), background-color var(--transition);
        }}
        [data-testid="stFileUploaderDropzone"]:hover {{
            border-color: var(--accent) !important;
        }}
        [data-testid="stFileUploaderDropzone"] button {{
            background-color: var(--sidebar) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
        }}
        [data-testid="stFileUploaderDropzone"] button:hover {{
            background-color: var(--surface-hover) !important;
            border-color: var(--border-strong) !important;
        }}
        [data-testid="stFileUploaderDropzoneInstructions"],
        [data-testid="stFileUploaderDropzoneInstructions"] span,
        [data-testid="stFileUploaderDropzone"] small {{
            color: var(--muted) !important;
        }}
        [data-testid="stFileChip"] {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
            color: var(--text) !important;
        }}
        [data-testid="stFileChipName"],
        [data-testid="stFileChip"] small {{
            color: var(--text) !important;
        }}
        [data-testid="stFileChipDeleteBtn"] button {{
            background-color: transparent !important;
            color: var(--muted) !important;
            border: none !important;
        }}
        [data-testid="stFileChipDeleteBtn"] button:hover {{
            background-color: var(--surface-hover) !important;
            color: var(--accent) !important;
        }}

        /* Radio buttons (Streamlit 1.68 React Aria stRadioOption) */
        [data-testid="stRadio"] label[data-testid="stRadioOption"] {{
            border-radius: var(--radius-input);
            padding: 0.28rem 0.45rem;
            margin: 0.08rem -0.45rem;
            color: var(--text) !important;
            transition: background-color var(--transition);
        }}
        [data-testid="stRadio"] label[data-testid="stRadioOption"] p,
        [data-testid="stRadio"] label[data-testid="stRadioOption"] span {{
            color: var(--text) !important;
        }}
        [data-testid="stRadio"] [data-testid="stRadioCaption"] p {{
            color: var(--muted) !important;
        }}
        [data-testid="stRadio"] label[data-testid="stRadioOption"]:hover,
        [data-testid="stRadio"] label[data-testid="stRadioOption"][data-hovered="true"] {{
            background-color: var(--surface-hover) !important;
        }}
        [data-testid="stRadio"] label[data-testid="stRadioOption"][data-focus-visible="true"],
        [data-testid="stRadio"] label[data-testid="stRadioOption"]:has(input:focus-visible) {{
            outline: 2px solid var(--accent) !important;
            outline-offset: 2px !important;
            background-color: transparent !important;
        }}
        /* Unselected radio: empty ring (--surface fill, 2px --border-strong) */
        [data-testid="stRadio"] label[data-testid="stRadioOption"]:not([data-selected="true"]) > div > div:first-child {{
            background-color: var(--surface) !important;
            border: 2px solid var(--border-strong) !important;
        }}
        [data-testid="stRadio"] label[data-testid="stRadioOption"]:not([data-selected="true"]) > div > div:first-child > div {{
            background-color: transparent !important;
        }}
        [data-testid="stRadio"] label[data-testid="stRadioOption"]:hover > div > div:first-child {{
            border-color: var(--accent) !important;
        }}
        /* Selected radio: coral ring + coral inner dot */
        [data-testid="stRadio"] label[data-testid="stRadioOption"][data-selected="true"] > div > div:first-child {{
            background-color: var(--surface) !important;
            border: 2px solid var(--accent) !important;
        }}
        [data-testid="stRadio"] label[data-testid="stRadioOption"][data-selected="true"] > div > div:first-child > div {{
            background-color: var(--accent) !important;
            width: 8px !important;
            height: 8px !important;
        }}

        /* Checkboxes & Toggles (stCheckbox) */
        [data-testid="stCheckbox"] label {{
            color: var(--text) !important;
            border-radius: var(--radius-input);
        }}
        [data-testid="stCheckbox"] label p,
        [data-testid="stCheckbox"] label span {{
            color: var(--text) !important;
        }}
        [data-testid="stCheckbox"] label[data-focus-visible="true"],
        [data-testid="stCheckbox"] label:has(input:focus-visible) {{
            outline: 2px solid var(--accent) !important;
            outline-offset: 2px !important;
            background-color: transparent !important;
        }}
        [data-testid="stCheckbox"] label:not([data-selected="true"]):not(:has(svg)) > div:first-of-type:empty {{
            background-color: var(--surface) !important;
            border: 2px solid var(--border-strong) !important;
        }}
        [data-testid="stCheckbox"] label[data-selected="true"]:has(svg) > div:first-of-type {{
            background-color: var(--accent) !important;
            border: 2px solid var(--accent) !important;
        }}
        [data-testid="stCheckbox"] label[data-selected="true"]:has(svg) > div:first-of-type svg polyline {{
            stroke: var(--on-accent) !important;
        }}
        [data-testid="stCheckbox"] label:not([data-selected="true"]) > div:first-of-type:has(> div) {{
            background-color: var(--border-strong) !important;
        }}
        [data-testid="stCheckbox"] label:not([data-selected="true"]) > div:first-of-type:has(> div) > div {{
            background-color: var(--surface) !important;
        }}
        [data-testid="stCheckbox"] label[data-selected="true"] > div:first-of-type:has(> div) {{
            background-color: var(--accent) !important;
        }}
        [data-testid="stCheckbox"] label[data-selected="true"] > div:first-of-type:has(> div) > div {{
            background-color: var(--on-accent) !important;
        }}

        /* Segmented Control (Streamlit 1.68 stButtonGroup / button[data-variant="segmented_control"]) */
        [data-testid="stButtonGroup"] {{
            width: 100%;
            max-width: 100%;
        }}
        [data-testid="stButtonGroup"] > div:last-child {{
            display: flex;
            width: 100%;
            max-width: 100%;
            background-color: var(--surface);
            border: 1px solid var(--border);
            border-radius: var(--radius-input);
            padding: 2px;
            gap: 2px;
            box-sizing: border-box;
        }}
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"] {{
            flex: 1 1 0;
            min-width: 0;
            padding: 0.36rem 0.5rem !important;
            margin: 0 !important;
            border-radius: 8px !important;
            border: 1px solid transparent !important;
            background-color: transparent !important;
            color: var(--text) !important;
            white-space: nowrap !important;
            transition: background-color var(--transition), color var(--transition), border-color var(--transition);
        }}
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"] p,
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"] span,
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"] [data-testid="stMarkdownContainer"],
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"] [data-testid="stIconMaterial"] {{
            color: var(--text) !important;
            opacity: 1 !important;
            white-space: nowrap !important;
            overflow: visible !important;
            text-overflow: clip !important;
        }}
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"]:not([data-selected="true"]):hover {{
            background-color: var(--surface-hover) !important;
            border-color: var(--border) !important;
            color: var(--text) !important;
        }}
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-selected="true"],
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-selected="true"]:hover {{
            background-color: var(--accent) !important;
            border-color: var(--accent) !important;
            color: var(--on-accent) !important;
        }}
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-selected="true"] p,
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-selected="true"] span,
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-selected="true"] [data-testid="stMarkdownContainer"],
        [data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-selected="true"] [data-testid="stIconMaterial"] {{
            color: var(--on-accent) !important;
        }}

        /* Progress bars & spinners */
        [data-testid="stProgress"] > div > div > div > div {{
            background-color: var(--accent) !important;
        }}
        [data-testid="stSpinner"],
        [data-testid="stSpinner"] [data-testid="stSpinnerIcon"],
        [data-testid="stSpinner"] svg,
        [data-testid="stSpinner"] > div > i {{
            border-top-color: var(--accent) !important;
            color: var(--accent) !important;
        }}
        [data-testid="stSpinner"] p {{
            color: var(--muted) !important;
        }}

        /* Tooltips & help icons */
        [data-testid="stTooltipHoverTarget"],
        [data-testid="stTooltipHoverTarget"] svg {{
            color: var(--muted) !important;
            stroke: var(--muted) !important;
        }}
        [data-testid="stTooltipHoverTarget"]:hover svg {{
            color: var(--accent) !important;
            stroke: var(--accent) !important;
        }}
        [data-testid="stTooltipContent"],
        .stTooltipContent {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
            box-shadow: none !important;
        }}

        /* Bottom chat input: single outer border + focus ring, no inner textarea outline */
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div {{
            background-color: var(--bg) !important;
        }}
        [data-testid="stChatInput"] {{
            max-width: 760px;
            margin: 0 auto;
        }}
        [data-testid="stChatInput"] > div {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-card) !important;
            box-shadow: none !important;
            outline: none !important;
            transition: border-color var(--transition), outline-color var(--transition);
        }}
        [data-testid="stChatInput"] > div:focus-within {{
            border-color: var(--accent) !important;
            outline: 2px solid var(--accent) !important;
            outline-offset: 0 !important;
            box-shadow: none !important;
        }}
        [data-testid="stChatInput"] textarea,
        [data-testid="stChatInputTextArea"],
        [data-testid="stChatInput"] textarea:focus,
        [data-testid="stChatInput"] textarea:focus-visible,
        [data-testid="stChatInputTextArea"]:focus,
        [data-testid="stChatInputTextArea"]:focus-visible {{
            background-color: transparent !important;
            color: var(--text) !important;
            caret-color: var(--accent) !important;
            border: none !important;
            outline: none !important;
            box-shadow: none !important;
        }}
        [data-testid="stChatInput"] textarea::placeholder,
        [data-testid="stChatInputTextArea"]::placeholder {{
            color: var(--muted) !important;
        }}
        [data-testid="stChatInputSubmitButton"] {{
            background-color: var(--accent) !important;
            color: var(--on-accent) !important;
            border-radius: var(--radius-input) !important;
            border: none !important;
            transition: background-color var(--transition);
        }}
        [data-testid="stChatInputSubmitButton"] svg,
        [data-testid="stChatInputSubmitButton"] span {{
            color: var(--on-accent) !important;
            fill: currentColor !important;
        }}
        [data-testid="stChatInputSubmitButton"]:hover:not(:disabled) {{
            background-color: var(--accent-hover) !important;
            color: var(--on-accent) !important;
        }}
        [data-testid="stChatInputSubmitButton"]:active:not(:disabled) {{
            background-color: var(--accent-pressed) !important;
            color: var(--on-accent) !important;
        }}
        [data-testid="stChatInputSubmitButton"]:disabled {{
            background-color: var(--surface-hover) !important;
            color: var(--muted) !important;
        }}
        [data-testid="stChatInputSubmitButton"]:disabled svg,
        [data-testid="stChatInputSubmitButton"]:disabled span {{
            color: var(--muted) !important;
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

        /* 2x2 Example Prompt Cards (multi-line, equal height, no ellipsis on title) */
        .pi-examples-heading {{
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            color: var(--muted);
            margin-bottom: 0.65rem;
        }}
        .st-key-pi_example_grid [data-testid="stHorizontalBlock"] {{
            align-items: stretch;
        }}
        .st-key-pi_example_grid [data-testid="stColumn"],
        [class*="st-key-example_card_"],
        [class*="st-key-example_card_"] > div {{
            display: flex;
            flex-direction: column;
            flex: 1 1 auto;
            height: 100%;
        }}
        [class*="st-key-example_card_"] button {{
            flex: 1 1 auto;
            width: 100%;
            height: 100%;
            min-height: 6.5rem;
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-card) !important;
            padding: 1rem 1.1rem !important;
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
        [class*="st-key-example_card_"] button [data-testid="stMarkdownContainer"] {{
            width: 100%;
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;
            text-align: left !important;
        }}
        [class*="st-key-example_card_"] button p {{
            display: block !important;
            width: 100%;
            text-align: left !important;
            margin: 0 !important;
            white-space: normal !important;
        }}
        [class*="st-key-example_card_"] button p:first-child {{
            color: var(--text) !important;
            font-size: 0.95rem;
            font-weight: 600;
            margin-bottom: 0.35rem !important;
            overflow: visible !important;
            text-overflow: clip !important;
        }}
        [class*="st-key-example_card_"] button p:last-child {{
            color: var(--muted) !important;
            font-size: 0.85rem;
            line-height: 1.45;
            display: -webkit-box !important;
            -webkit-line-clamp: 3;
            -webkit-box-orient: vertical;
            overflow: hidden !important;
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
        [data-testid="stCode"] > div,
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
            background-color: transparent !important;
            opacity: 1 !important;
            transition: color var(--transition), background-color var(--transition) !important;
        }}
        [data-testid="stCode"] button:hover,
        [data-testid="stCodeCopyButton"]:hover {{
            color: var(--accent) !important;
            background-color: var(--surface-hover) !important;
        }}

        /* Sources expander */
        [data-testid="stExpander"] {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-card) !important;
            margin-top: 0.55rem;
            transition: border-color var(--transition);
        }}
        [data-testid="stExpander"]:hover {{
            border-color: var(--border-strong) !important;
        }}
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary p,
        [data-testid="stExpander"] summary svg,
        [data-testid="stExpanderDetails"] p {{
            color: var(--text) !important;
            fill: var(--text) !important;
        }}

        /* Semantic alerts */
        [data-testid="stAlert"],
        [data-testid="stAlert"] > div {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border-radius: var(--radius-input) !important;
            border: 1px solid var(--border) !important;
        }}
        [data-testid="stAlert"] p,
        [data-testid="stAlertTitle"] {{
            color: var(--text) !important;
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
