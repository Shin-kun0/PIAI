"""System-aware light and cool-dark lavender theme system for Prompt Improver UI.

Contains palette constants and CSS injection only (no business logic).
"""

from __future__ import annotations

import streamlit as st

# Backward-compatible dark palette constants (consumed by tests/test_ui_theme.py)
BACKGROUND = "#151420"
SIDEBAR = "#1B1A28"
SURFACE = "#232234"
SURFACE_HOVER = "#2D2B42"
BORDER = "#3A3852"
BORDER_STRONG = "#4C4968"
TEXT = "#F1EFF8"
MUTED_TEXT = "#A9A6BF"
ACCENT = "#B9A7F7"
ACCENT_HOVER = "#CABBFA"
ACCENT_PRESSED = "#A28FEA"
ACCENT_SOFT = "#2E2750"
TEXT_ON_ACCENT = "#1A1230"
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
    "accent_soft": ACCENT_SOFT,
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
    "accent_soft": ACCENT_SOFT,
    "on_accent": TEXT_ON_ACCENT,
    "success": SUCCESS,
    "warning": WARNING,
    "error": ERROR,
}

LIGHT_PALETTE: dict[str, str] = {
    "bg": "#F8F6FD",
    "sidebar": "#EFEBF9",
    "surface": "#FFFFFF",
    "surface_hover": "#E9E2FA",
    "border": "#C4BAE0",
    "border_strong": "#9587C2",
    "text": "#1E1B2E",
    "muted": "#464160",
    "accent": "#6B4FD8",
    "accent_hover": "#4D32B5",
    "accent_pressed": "#3F2699",
    "accent_soft": "#E2D9F8",
    "on_accent": "#FFFFFF",
    "success": "#246B42",
    "warning": "#7A4E00",
    "error": "#A61E17",
}

THEMES: dict[str, dict[str, str]] = {
    "dark": DARK_PALETTE,
    "light": LIGHT_PALETTE,
}

VALID_THEME_MODES = ("system", "dark", "light")

_POPOVER_SHADOWS: dict[str, str] = {
    "dark": "0 8px 24px rgba(0, 0, 0, 0.25)",
    "light": "0 8px 24px rgba(30, 27, 46, 0.12)",
}


def normalize_theme_mode(mode: str | None) -> str:
    """Normalize a requested theme mode to 'system', 'dark', or 'light'."""
    if isinstance(mode, str):
        cleaned = mode.strip().lower()
        if cleaned in VALID_THEME_MODES:
            return cleaned
    return "system"


def build_palette_variables(mode: str) -> str:
    """Generate CSS custom-property declarations for 'dark' or 'light' from one source."""
    palette = THEMES[mode]
    shadow = _POPOVER_SHADOWS[mode]
    return "\n            ".join(
        [
            f"--bg: {palette['bg']};",
            f"--sidebar: {palette['sidebar']};",
            f"--surface: {palette['surface']};",
            f"--surface-hover: {palette['surface_hover']};",
            f"--border: {palette['border']};",
            f"--border-strong: {palette['border_strong']};",
            f"--text: {palette['text']};",
            f"--muted: {palette['muted']};",
            f"--accent: {palette['accent']};",
            f"--accent-hover: {palette['accent_hover']};",
            f"--accent-pressed: {palette['accent_pressed']};",
            f"--accent-soft: {palette['accent_soft']};",
            f"--on-accent: {palette['on_accent']};",
            f"--success: {palette['success']};",
            f"--warning: {palette['warning']};",
            f"--error: {palette['error']};",
            f"--popover-shadow: {shadow};",
            f"--st-background-color: {palette['bg']};",
            f"--st-secondary-background-color: {palette['surface']};",
            f"--st-text-color: {palette['text']};",
            f"--st-border-color: {palette['border']};",
            f"--st-primary-color: {palette['accent']};",
        ]
    )


def _build_root_theme_block(resolved: str) -> str:
    """Build the :root (and optional @media dark override) variable block for a mode."""
    if resolved == "system":
        light_vars = build_palette_variables("light")
        dark_vars = build_palette_variables("dark")
        return f"""        :root {{
            color-scheme: light dark;
            {light_vars}
            --radius-card: 12px;
            --radius-input: 10px;
            --transition: 150ms cubic-bezier(0.22, 1, 0.36, 1);
            --theme-transition: 220ms ease;
            accent-color: var(--accent);
        }}
        @media (prefers-color-scheme: dark) {{
            :root {{
            {dark_vars}
            }}
        }}"""

    mode_vars = build_palette_variables(resolved)
    return f"""        :root {{
            color-scheme: {resolved};
            {mode_vars}
            --radius-card: 12px;
            --radius-input: 10px;
            --transition: 150ms cubic-bezier(0.22, 1, 0.36, 1);
            --theme-transition: 220ms ease;
            accent-color: var(--accent);
        }}"""


def apply_theme(mode: str = "system") -> str:
    """Inject CSS variables and component styles for 'system', 'dark', or 'light' mode."""
    resolved = normalize_theme_mode(mode)
    root_block = _build_root_theme_block(resolved)

    css = f"""
        <style>
{root_block}

        /* Smooth light/dark theme transition (disabled under prefers-reduced-motion) */
        html,
        body,
        .stApp,
        [data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stSidebar"],
        [data-testid="stChatMessage"],
        [data-testid="stDialog"] [role="dialog"],
        [data-testid="stExpander"],
        [data-testid="stAlert"],
        [data-testid="stCode"] {{
            transition: background-color var(--theme-transition), color var(--theme-transition), border-color var(--theme-transition);
        }}

        /* Component CSS */
        /* App canvas, top header & readable reading width (~760px) */
        html {{
            background-color: var(--bg) !important;
            color: var(--text);
        }}
        body,
        #root,
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {{
            background-color: transparent !important;
            color: var(--text);
            font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
        }}
        [data-testid="stHeader"],
        [data-testid="stToolbar"] {{
            background-color: var(--bg) !important;
            color: var(--text) !important;
        }}
        /* Hide Deploy button while preserving Main Menu (three dots) */
        [data-testid="stAppDeployButton"] {{
            display: none !important;
        }}
        footer {{
            visibility: hidden;
        }}
        [data-testid="stHeader"] button,
        [data-testid="stToolbar"] button,
        [data-testid="stMainMenuButton"],
        [data-testid="stToolbarActionButton"],
        button[data-testid="stExpandSidebarButton"],
        button[data-testid="stSidebarCollapseButton"],
        button[data-testid="collapsedControl"] {{
            color: var(--text) !important;
            background-color: transparent !important;
            border: 1px solid transparent !important;
            border-radius: 10px !important;
            opacity: 1 !important;
            visibility: visible !important;
        }}
        [data-testid="stHeader"] button:hover,
        [data-testid="stToolbar"] button:hover,
        [data-testid="stMainMenuButton"]:hover,
        [data-testid="stToolbarActionButton"]:hover,
        button[data-testid="stExpandSidebarButton"]:hover,
        button[data-testid="stSidebarCollapseButton"]:hover,
        button[data-testid="collapsedControl"]:hover {{
            background-color: var(--surface-hover) !important;
            border-color: var(--border-strong) !important;
            color: var(--accent) !important;
        }}
        [data-testid="stHeader"] button svg,
        [data-testid="stHeader"] button span,
        [data-testid="stToolbar"] button svg,
        [data-testid="stToolbar"] button span,
        [data-testid="stExpandSidebarButton"] svg,
        [data-testid="stExpandSidebarButton"] span,
        [data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"],
        [data-testid="stSidebarCollapseButton"] svg,
        [data-testid="stSidebarCollapseButton"] span,
        [data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"],
        [data-testid="collapsedControl"] svg,
        [data-testid="collapsedControl"] span,
        [data-testid="collapsedControl"] [data-testid="stIconMaterial"] {{
            color: var(--text) !important;
            fill: currentColor !important;
            opacity: 1 !important;
        }}
        hr {{
            border-color: var(--border-strong) !important;
            opacity: 0.85 !important;
        }}
        /* Sidebar open header: show "PIAI" on the left and permanent logo toggle on the right */
        [data-testid="stSidebarHeader"] {{
            display: flex !important;
            align-items: center !important;
            justify-content: space-between !important;
            padding: 0.75rem 0.9rem 0.45rem !important;
        }}
        [data-testid="stSidebarHeader"]::before {{
            content: "PIAI";
            font-family: Georgia, "Times New Roman", serif;
            font-size: 1.28rem;
            font-weight: 600;
            letter-spacing: 0.02em;
            color: var(--text);
            margin-right: auto;
        }}
        [data-testid="stSidebarCollapseButton"],
        [data-testid="stExpandSidebarButton"],
        [data-testid="collapsedControl"] {{
            opacity: 1 !important;
            visibility: visible !important;
            display: inline-flex !important;
            align-items: center !important;
        }}
        [data-testid="stExpandSidebarButton"] button,
        [data-testid="stSidebarCollapseButton"] button,
        [data-testid="collapsedControl"] button {{
            position: relative;
            width: 36px !important;
            height: 36px !important;
            min-width: 36px !important;
            min-height: 36px !important;
            padding: 0 !important;
            border-radius: 10px !important;
            color: var(--accent) !important;
            background-color: transparent !important;
            opacity: 1 !important;
            visibility: visible !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
        }}
        [data-testid="stExpandSidebarButton"] button > *,
        [data-testid="stSidebarCollapseButton"] button > *,
        [data-testid="collapsedControl"] button > * {{
            display: none !important;
        }}
        [data-testid="stExpandSidebarButton"] button::before,
        [data-testid="stSidebarCollapseButton"] button::before,
        [data-testid="collapsedControl"] button::before {{
            content: "";
            display: block;
            width: 22px;
            height: 22px;
            background-color: var(--accent);
            -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cg fill='none' stroke='%23000' stroke-linecap='round' stroke-linejoin='round' stroke-width='1.7'%3E%3Cpath d='M21 13.5V10c0-.93 0-1.395-.102-1.776a3 3 0 0 0-2.122-2.122C18.396 6 17.93 6 17 6m-3.5 15H9c-2.828 0-4.243 0-5.121-.879C3 19.243 3 17.828 3 15v-5c0-.93 0-1.395.102-1.776a3 3 0 0 1 2.122-2.122C5.605 6 6.07 6 7 6'/%3E%3Cpath d='M14.224 9.89L12 9l-2.224.89a1.54 1.54 0 0 1-2.068-1.057L7 6l.772-2.316A1 1 0 0 1 8.721 3h6.558a1 1 0 0 1 .949.684L17 6l-.708 2.833a1.54 1.54 0 0 1-2.068 1.057M12 9l4-5.5M12 9L8 3.5M12 9v5m7.5 3.938V19.5m0 0v1.563m0-1.563h-1.25m1.25 0h1.25m1.25 0l-1.084-.361a1.67 1.67 0 0 1-1.055-1.055L19.5 17l-.361 1.084a1.67 1.67 0 0 1-1.055 1.055L17 19.5l1.084.361c.498.166.889.557 1.055 1.055L19.5 22l.361-1.084a1.67 1.67 0 0 1 1.055-1.055z'/%3E%3C/g%3E%3C/svg%3E") no-repeat center / contain;
            mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cg fill='none' stroke='%23000' stroke-linecap='round' stroke-linejoin='round' stroke-width='1.7'%3E%3Cpath d='M21 13.5V10c0-.93 0-1.395-.102-1.776a3 3 0 0 0-2.122-2.122C18.396 6 17.93 6 17 6m-3.5 15H9c-2.828 0-4.243 0-5.121-.879C3 19.243 3 17.828 3 15v-5c0-.93 0-1.395.102-1.776a3 3 0 0 1 2.122-2.122C5.605 6 6.07 6 7 6'/%3E%3Cpath d='M14.224 9.89L12 9l-2.224.89a1.54 1.54 0 0 1-2.068-1.057L7 6l.772-2.316A1 1 0 0 1 8.721 3h6.558a1 1 0 0 1 .949.684L17 6l-.708 2.833a1.54 1.54 0 0 1-2.068 1.057M12 9l4-5.5M12 9L8 3.5M12 9v5m7.5 3.938V19.5m0 0v1.563m0-1.563h-1.25m1.25 0h1.25m1.25 0l-1.084-.361a1.67 1.67 0 0 1-1.055-1.055L19.5 17l-.361 1.084a1.67 1.67 0 0 1-1.055 1.055L17 19.5l1.084.361c.498.166.889.557 1.055 1.055L19.5 22l.361-1.084a1.67 1.67 0 0 1 1.055-1.055z'/%3E%3C/g%3E%3C/svg%3E") no-repeat center / contain;
        }}
        [data-testid="stExpandSidebarButton"] button:hover,
        [data-testid="stSidebarCollapseButton"] button:hover,
        [data-testid="collapsedControl"] button:hover {{
            background-color: var(--surface-hover) !important;
        }}
        [data-testid="stMainMenuPopover"],
        [data-testid="stMainMenuList"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
            box-shadow: var(--popover-shadow) !important;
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

        /* Top-right controls: Prompt icon + Account icon + three-way theme switcher pill */
        .st-key-pi_theme_switcher {{
            position: fixed;
            top: 10px;
            right: 56px;
            z-index: 1000010;
            width: fit-content !important;
            max-width: calc(100vw - 72px);
            flex-wrap: nowrap !important;
            gap: 8px !important;
        }}
        .st-key-nav_prompt_button,
        .st-key-nav_settings_button,
        .st-key-nav_account_button {{
            width: fit-content !important;
        }}
        .st-key-nav_prompt_button button,
        .st-key-nav_settings_button button,
        .st-key-nav_account_button button {{
            position: relative !important;
            width: 38px !important;
            height: 38px !important;
            min-width: 38px !important;
            min-height: 38px !important;
            padding: 0 !important;
            border-radius: 999px !important;
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            color: var(--muted) !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            transition: background-color var(--transition), color var(--transition), border-color var(--transition);
        }}
        .st-key-pi_nav_prompt_has_warnings,
        .st-key-pi_nav_prompt_wrap {{
            width: fit-content !important;
        }}
        .st-key-pi_nav_prompt_has_warnings button::after {{
            content: "";
            position: absolute;
            top: 4px;
            right: 4px;
            width: 8px;
            height: 8px;
            border-radius: 999px;
            background-color: var(--warning);
            border: 1.5px solid var(--surface);
            pointer-events: none;
        }}
        .st-key-nav_prompt_button button > * {{
            display: none !important;
        }}
        .st-key-nav_prompt_button button::before {{
            content: "";
            display: block;
            width: 20px;
            height: 20px;
            background-color: currentColor;
            -webkit-mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cg fill='none' stroke='%23000' stroke-linecap='round' stroke-linejoin='round' stroke-width='1.5'%3E%3Ccircle cx='12' cy='12' r='10'/%3E%3Cpath d='M12 8v4'/%3E%3Cpath d='M12 16h.01'/%3E%3C/g%3E%3C/svg%3E") no-repeat center / contain;
            mask: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Cg fill='none' stroke='%23000' stroke-linecap='round' stroke-linejoin='round' stroke-width='1.5'%3E%3Ccircle cx='12' cy='12' r='10'/%3E%3Cpath d='M12 8v4'/%3E%3Cpath d='M12 16h.01'/%3E%3C/g%3E%3C/svg%3E") no-repeat center / contain;
        }}
        .st-key-nav_prompt_button button:hover,
        .st-key-nav_settings_button button:hover,
        .st-key-nav_account_button button:hover {{
            background-color: var(--surface-hover) !important;
            border-color: var(--border-strong) !important;
            color: var(--text) !important;
        }}
        .st-key-nav_prompt_button button[kind="primary"],
        .st-key-nav_settings_button button[kind="primary"],
        .st-key-nav_account_button button[kind="primary"] {{
            background-color: var(--accent) !important;
            border-color: var(--accent) !important;
            color: var(--on-accent) !important;
        }}
        .st-key-pi_disclaimer_box {{
            max-width: 760px;
            margin: 0 auto;
        }}
        .pi-disclaimer {{
            text-align: center;
            font-size: 0.76rem;
            color: var(--muted);
            margin-top: 0.25rem;
            margin-bottom: 0.1rem;
            line-height: 1.35;
        }}
        .st-key-ui_theme_mode,
        .st-key-ui_theme_mode [data-testid="stButtonGroup"] {{
            width: fit-content !important;
            max-width: 100%;
        }}
        .st-key-ui_theme_mode [data-testid="stButtonGroup"] > div:last-child {{
            display: inline-flex;
            align-items: center;
            width: fit-content !important;
            background-color: var(--surface);
            border: 1px solid var(--border);
            border-radius: var(--radius-card);
            padding: 3px;
            gap: 2px;
            box-shadow: none;
            box-sizing: border-box;
        }}
        .st-key-ui_theme_mode [data-testid="stButtonGroup"] button[data-variant="segmented_control"] {{
            flex: 0 0 auto;
            width: 32px;
            height: 32px;
            min-width: 32px;
            min-height: 32px;
            padding: 0 !important;
            margin: 0 !important;
            border-radius: 8px !important;
            border: none !important;
            background-color: transparent !important;
            color: var(--muted) !important;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            transition: background-color var(--transition), color var(--transition);
        }}
        .st-key-ui_theme_mode [data-testid="stButtonGroup"] button[data-variant="segmented_control"] [data-testid="stIconMaterial"],
        .st-key-ui_theme_mode [data-testid="stButtonGroup"] button[data-variant="segmented_control"] span {{
            color: inherit !important;
            margin: 0 !important;
        }}
        .st-key-ui_theme_mode [data-testid="stButtonGroup"] button[data-variant="segmented_control"]:not([data-selected]):hover {{
            background-color: var(--surface-hover) !important;
            color: var(--text) !important;
        }}
        .st-key-ui_theme_mode [data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-selected],
        .st-key-ui_theme_mode [data-testid="stButtonGroup"] button[data-variant="segmented_control"][data-selected]:hover {{
            background-color: var(--accent) !important;
            color: var(--on-accent) !important;
        }}

        .block-container,
        [data-testid="stMainBlockContainer"] {{
            max-width: 760px;
            padding-top: 3.5rem;
            padding-bottom: 5.5rem;
        }}

        /* Typography & captions (high-contrast in both light & dark modes) */
        .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6,
        .stApp p, .stApp li, .stApp label, .stApp strong, .stApp em,
        .stApp td, .stApp th, .stApp blockquote,
        [data-testid="stMarkdownContainer"],
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li,
        [data-testid="stMarkdownContainer"] h1,
        [data-testid="stMarkdownContainer"] h2,
        [data-testid="stMarkdownContainer"] h3,
        [data-testid="stMarkdownContainer"] h4,
        [data-testid="stMarkdownContainer"] strong,
        [data-testid="stMarkdownContainer"] td,
        [data-testid="stMarkdownContainer"] th,
        [data-testid="stDialog"] [role="dialog"] h1,
        [data-testid="stDialog"] [role="dialog"] h2,
        [data-testid="stDialog"] [role="dialog"] h3,
        [data-testid="stDialog"] [role="dialog"] p,
        [data-testid="stDialog"] [role="dialog"] li,
        [data-testid="stDialog"] [role="dialog"] label {{
            color: var(--text) !important;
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
        [data-testid="stSidebar"] hr {{
            border-color: var(--border);
        }}
        .pi-sidebar-brand {{
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            font-family: Georgia, "Times New Roman", serif;
            font-size: 1.32rem;
            font-weight: 600;
            letter-spacing: -0.01em;
            color: var(--text);
            margin-bottom: 0.15rem;
        }}
        .pi-sidebar-brand span {{
            display: inline-flex;
            align-items: center;
            color: var(--accent);
            fill: currentColor;
        }}
        .pi-sidebar-tagline {{
            font-size: 0.82rem;
            color: var(--muted);
            margin-bottom: 1rem;
        }}

        /* Accessible keyboard focus rings (excluding inner inputs/buttons inside composite controls) */
        button:not([data-testid="stSelectbox"] button):not([data-testid="stMultiSelect"] button):focus-visible,
        input:not([role="combobox"]):not([data-testid="stTextInputField"]):focus-visible,
        textarea:not([data-testid="stChatInputTextArea"]):not([data-testid="stTextArea"] textarea):focus-visible,
        select:focus-visible,
        [tabindex]:not([data-testid="stCode"]):not([role="combobox"]):focus-visible,
        [data-testid="stButtonGroup"] button:focus-visible {{
            outline: 2px solid var(--accent) !important;
            outline-offset: 2px !important;
            box-shadow: none !important;
        }}

        /* Buttons, link buttons & download buttons */
        [data-testid="stButton"] button,
        [data-testid="stDownloadButton"] button,
        [data-testid="stLinkButton"] a,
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
        [data-testid="stLinkButton"] a[kind="secondary"],
        [data-testid="baseButton-secondary"],
        [data-testid="stBaseButton-secondary"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
        }}
        [data-testid="stButton"] button[kind="secondary"] p,
        [data-testid="stDownloadButton"] button p,
        [data-testid="stLinkButton"] a[kind="secondary"] p,
        [data-testid="stBaseButton-secondary"] p {{
            color: var(--text) !important;
        }}
        [data-testid="stButton"] button[kind="secondary"]:hover:not(:disabled),
        [data-testid="stDownloadButton"] button:hover:not(:disabled),
        [data-testid="stLinkButton"] a[kind="secondary"]:hover,
        [data-testid="baseButton-secondary"]:hover:not(:disabled),
        [data-testid="stBaseButton-secondary"]:hover:not(:disabled) {{
            background-color: var(--surface-hover) !important;
            border-color: var(--border-strong) !important;
            color: var(--text) !important;
        }}
        [data-testid="stButton"] button[kind="secondary"]:active:not(:disabled),
        [data-testid="stDownloadButton"] button:active:not(:disabled),
        [data-testid="stLinkButton"] a[kind="secondary"]:active,
        [data-testid="baseButton-secondary"]:active:not(:disabled),
        [data-testid="stBaseButton-secondary"]:active:not(:disabled) {{
            background-color: var(--sidebar) !important;
            border-color: var(--accent) !important;
        }}
        [data-testid="stButton"] button[kind="primary"],
        [data-testid="stLinkButton"] a[kind="primary"],
        [data-testid="baseButton-primary"],
        [data-testid="stBaseButton-primary"] {{
            background-color: var(--accent) !important;
            color: var(--on-accent) !important;
            border: 1px solid var(--accent) !important;
            font-weight: 600;
        }}
        [data-testid="stButton"] button[kind="primary"] p,
        [data-testid="stButton"] button[kind="primary"] span,
        [data-testid="stLinkButton"] a[kind="primary"] p,
        [data-testid="baseButton-primary"] p,
        [data-testid="stBaseButton-primary"] p,
        [data-testid="stBaseButton-primary"] span {{
            color: var(--on-accent) !important;
        }}
        [data-testid="stButton"] button[kind="primary"]:hover:not(:disabled),
        [data-testid="stLinkButton"] a[kind="primary"]:hover,
        [data-testid="baseButton-primary"]:hover:not(:disabled),
        [data-testid="stBaseButton-primary"]:hover:not(:disabled) {{
            background-color: var(--accent-hover) !important;
            border-color: var(--accent-hover) !important;
            color: var(--on-accent) !important;
        }}
        [data-testid="stButton"] button[kind="primary"]:active:not(:disabled),
        [data-testid="stLinkButton"] a[kind="primary"]:active,
        [data-testid="baseButton-primary"]:active:not(:disabled),
        [data-testid="stBaseButton-primary"]:active:not(:disabled) {{
            background-color: var(--accent-pressed) !important;
            border-color: var(--accent-pressed) !important;
            color: var(--on-accent) !important;
        }}

        /* Selectbox & Multiselect closed control: SINGLE outer border, clean inner layers, unboxed chevron */
        [data-testid="stSelectbox"] [role="group"],
        [data-testid="stSelectbox"] div:has(> input[role="combobox"]),
        [data-testid="stMultiSelect"] [role="group"],
        [data-testid="stMultiSelect"] div:has(> [data-testid="stMultiSelectTagsContainer"]),
        [data-testid="stSelectbox"] [data-baseweb="select"] > div {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
            outline: none !important;
            box-shadow: none !important;
            transition: border-color var(--transition), box-shadow var(--transition), background-color var(--transition);
        }}
        [data-testid="stSelectbox"] [role="group"]:hover,
        [data-testid="stSelectbox"] div:has(> input[role="combobox"]):hover,
        [data-testid="stMultiSelect"] [role="group"]:hover,
        [data-testid="stMultiSelect"] div:has(> [data-testid="stMultiSelectTagsContainer"]):hover,
        [data-testid="stSelectbox"] [data-baseweb="select"] > div:hover {{
            border-color: var(--border-strong) !important;
        }}
        [data-testid="stSelectbox"] [role="group"][data-focus-within],
        [data-testid="stSelectbox"] [role="group"]:focus-within,
        [data-testid="stSelectbox"] [role="group"]:has([aria-expanded="true"]),
        [data-testid="stSelectbox"] div:has(> input[role="combobox"])[data-focus-within],
        [data-testid="stSelectbox"] div:has(> input[role="combobox"]):focus-within,
        [data-testid="stMultiSelect"] [role="group"]:focus-within,
        [data-testid="stMultiSelect"] [role="group"]:has([aria-expanded="true"]) {{
            border-color: var(--accent) !important;
            box-shadow: 0 0 0 1px var(--accent) !important;
            outline: none !important;
        }}
        [data-testid="stSelectbox"] [role="group"] > div,
        [data-testid="stSelectbox"] [role="group"] input,
        [data-testid="stSelectbox"] [role="group"] input:focus,
        [data-testid="stSelectbox"] [role="group"] input:focus-visible,
        [data-testid="stSelectbox"] [role="combobox"],
        [data-testid="stSelectbox"] [role="combobox"]:focus,
        [data-testid="stSelectbox"] [role="combobox"]:focus-visible,
        [data-testid="stSelectbox"] [data-baseweb="select"] > div > div,
        [data-testid="stMultiSelect"] [role="group"] > div,
        [data-testid="stMultiSelect"] [role="group"] input,
        [data-testid="stMultiSelect"] [role="group"] input:focus,
        [data-testid="stMultiSelect"] [role="group"] input:focus-visible {{
            background-color: transparent !important;
            color: var(--text) !important;
            border: none !important;
            outline: none !important;
            box-shadow: none !important;
        }}
        [data-testid="stSelectbox"] input::placeholder,
        [data-testid="stMultiSelect"] input::placeholder {{
            color: var(--muted) !important;
        }}
        [data-testid="stSelectbox"] [role="group"] button,
        [data-testid="stSelectbox"] button[aria-label="Open"],
        [data-testid="stSelectbox"] button[aria-label="Clear value"],
        [data-testid="stMultiSelect"] [role="group"] button {{
            background-color: transparent !important;
            color: var(--muted) !important;
            border: none !important;
            border-left: none !important;
            outline: none !important;
            box-shadow: none !important;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            padding-right: 0.6rem !important;
            padding-left: 0.25rem !important;
        }}
        [data-testid="stSelectbox"] [role="group"]:hover button[aria-label="Open"],
        [data-testid="stSelectbox"] [role="group"]:has([aria-expanded="true"]) button[aria-label="Open"],
        [data-testid="stSelectbox"] button[aria-label="Open"]:hover,
        [data-testid="stMultiSelect"] [role="group"]:hover button {{
            color: var(--accent) !important;
        }}
        [data-testid="stSelectbox"] svg,
        [data-testid="stMultiSelect"] svg {{
            color: inherit !important;
            fill: currentColor !important;
        }}

        /* Selectbox / Multiselect dropdown popup portal (opaque, 6px gap, 12px radius, soft shadow) */
        [data-testid="stSelectboxVirtualDropdown"],
        [data-testid="stMultiSelectDropdown"],
        [data-baseweb="popover"],
        [data-baseweb="menu"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-card) !important;
            margin-top: 6px !important;
            box-shadow: var(--popover-shadow) !important;
            overflow: hidden !important;
            z-index: 999999 !important;
        }}
        [data-testid="stSelectboxVirtualDropdown"] [role="listbox"],
        [data-testid="stMultiSelectDropdown"] [role="listbox"],
        [role="listbox"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            padding: 4px 0 !important;
        }}
        [role="option"] {{
            background-color: transparent !important;
            color: var(--text) !important;
            padding: 10px 12px !important;
            height: auto !important;
            min-height: 2.5rem !important;
            transition: background-color var(--transition);
        }}
        [role="option"] [data-item-hl],
        [role="option"] span {{
            background-color: transparent !important;
            color: var(--text) !important;
        }}
        [role="option"]:hover,
        [role="option"][data-hovered="true"],
        [role="option"][data-focused="true"] {{
            background-color: var(--surface-hover) !important;
            color: var(--text) !important;
        }}
        [role="option"][data-focused="true"] {{
            outline: 2px solid var(--accent) !important;
            outline-offset: -2px !important;
        }}
        [role="option"]:hover [data-item-hl],
        [role="option"][data-hovered="true"] [data-item-hl],
        [role="option"][data-focused="true"] [data-item-hl] {{
            background-color: transparent !important;
            color: var(--text) !important;
        }}
        [role="option"][aria-selected="true"],
        [role="option"][data-selected="true"] {{
            background-color: var(--accent-soft) !important;
            border-left: 3px solid var(--accent) !important;
            color: var(--text) !important;
            font-weight: 600 !important;
        }}
        [role="option"][aria-selected="true"] [data-item-hl],
        [role="option"][data-selected="true"] [data-item-hl],
        [role="option"][aria-selected="true"] span,
        [role="option"][data-selected="true"] span {{
            background-color: transparent !important;
            color: var(--text) !important;
            font-weight: 600 !important;
        }}

        /* Text inputs & text areas: single-border treatment */
        [data-testid="stTextInputRootElement"],
        [data-testid="stTextInput"] > div > div,
        [data-testid="stTextArea"] > div > div {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
            outline: none !important;
            box-shadow: none !important;
            transition: border-color var(--transition), box-shadow var(--transition), background-color var(--transition);
        }}
        [data-testid="stTextInputRootElement"]:hover,
        [data-testid="stTextInput"] > div > div:hover,
        [data-testid="stTextArea"] > div > div:hover {{
            border-color: var(--border-strong) !important;
        }}
        [data-testid="stTextInputRootElement"]:focus-within,
        [data-testid="stTextInput"] > div > div:focus-within,
        [data-testid="stTextArea"] > div > div:focus-within {{
            border-color: var(--accent) !important;
            box-shadow: 0 0 0 1px var(--accent) !important;
            outline: none !important;
        }}
        [data-testid="stTextInputField"],
        [data-testid="stTextInput"] input,
        [data-testid="stTextArea"] textarea,
        [data-testid="stTextInputField"]:focus,
        [data-testid="stTextInputField"]:focus-visible,
        [data-testid="stTextArea"] textarea:focus,
        [data-testid="stTextArea"] textarea:focus-visible {{
            background-color: transparent !important;
            color: var(--text) !important;
            caret-color: var(--accent) !important;
            border: none !important;
            outline: none !important;
            box-shadow: none !important;
        }}
        [data-testid="stTextInput"] input::placeholder,
        [data-testid="stTextArea"] textarea::placeholder {{
            color: var(--muted) !important;
        }}
        [data-testid="stTextInputClearButton"],
        [data-testid="stTextInputRootElement"] button,
        [data-testid="stTextInput"] button {{
            color: var(--muted) !important;
            background-color: transparent !important;
        }}
        [data-testid="stTextInputClearButton"] svg,
        [data-testid="stTextInputRootElement"] button svg,
        [data-testid="stTextInput"] button svg {{
            color: var(--muted) !important;
            fill: currentColor !important;
        }}
        [data-testid="stTextInputClearButton"]:hover,
        [data-testid="stTextInputRootElement"] button:hover,
        [data-testid="stTextInput"] button:hover,
        [data-testid="stTextInputRootElement"] button:focus-visible,
        [data-testid="stTextInput"] button:focus-visible {{
            color: var(--accent) !important;
            background-color: var(--surface-hover) !important;
        }}
        [data-testid="stTextInputClearButton"]:hover svg,
        [data-testid="stTextInputRootElement"] button:hover svg,
        [data-testid="stTextInput"] button:hover svg {{
            color: var(--accent) !important;
            fill: currentColor !important;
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
            border-color: var(--accent) !important;
            color: var(--text) !important;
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

        /* Pills (st.pills via stButtonGroup) */
        [data-testid="stButtonGroup"] button[data-variant="pills"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
        }}
        [data-testid="stButtonGroup"] button[data-variant="pills"]:not([data-selected="true"]):hover {{
            background-color: var(--surface-hover) !important;
            border-color: var(--border-strong) !important;
        }}
        [data-testid="stButtonGroup"] button[data-variant="pills"][data-selected="true"] {{
            background-color: var(--accent) !important;
            border-color: var(--accent) !important;
            color: var(--on-accent) !important;
        }}

        /* Sliders, Tabs, Dataframes, Progress bars & Spinners */
        [data-testid="stSlider"] [role="slider"] {{
            background-color: var(--accent) !important;
            border-color: var(--accent) !important;
        }}
        [data-testid="stSlider"] [data-testid="stSliderTickBar"],
        [data-testid="stSlider"] [data-testid="stThumbValue"] {{
            color: var(--accent) !important;
        }}
        [data-testid="stTabs"] [data-baseweb="tab-highlight"] {{
            background-color: var(--accent) !important;
        }}
        [data-testid="stTabs"] button[role="tab"][aria-selected="true"],
        [data-testid="stTabs"] button[role="tab"][aria-selected="true"] p {{
            color: var(--accent) !important;
        }}
        [data-testid="stDataFrame"],
        [data-testid="stDataEditor"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-input) !important;
        }}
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
            box-shadow: var(--popover-shadow) !important;
        }}

        /* Bottom chat input & unified composer: allow floating + menu to overflow cleanly */
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div,
        [data-testid="stBottomBlockContainer"],
        .st-key-chat_composer,
        .st-key-chat_composer > div {{
            background-color: var(--bg) !important;
            overflow: visible !important;
        }}
        .st-key-chat_composer {{
            max-width: 760px;
            margin: 0 auto;
            width: 100%;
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
            transition: border-color var(--transition), box-shadow var(--transition);
        }}
        [data-testid="stChatInput"] > div:focus-within {{
            border-color: var(--accent) !important;
            box-shadow: 0 0 0 1px var(--accent) !important;
            outline: none !important;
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
        [data-testid="stChatInputFileUploadButton"],
        [data-testid="stChatInputFileUploadButton"] *,
        button[data-testid="stChatInputFileUploadButton"],
        [data-testid="stChatInputFileUploadButton"] button,
        button[data-testid="stChatInputFileUploadButton"]:hover,
        button[data-testid="stChatInputFileUploadButton"]:active,
        button[data-testid="stChatInputFileUploadButton"]:focus,
        button[data-testid="stChatInputFileUploadButton"]:disabled,
        [data-testid="stChatInputFileUploadButton"] button:hover,
        [data-testid="stChatInputFileUploadButton"] button:active,
        [data-testid="stChatInputFileUploadButton"] button:focus,
        [data-testid="stChatInputFileUploadButton"] button:disabled {{
            border: none !important;
            background: transparent !important;
            background-color: transparent !important;
            box-shadow: none !important;
            outline: none !important;
            border-radius: 0 !important;
        }}
        button[data-testid="stChatInputFileUploadButton"],
        [data-testid="stChatInputFileUploadButton"] button {{
            position: relative;
            width: 32px;
            height: 32px;
            min-width: 32px;
            min-height: 32px;
            padding: 0 !important;
            margin: 0 !important;
            font-size: 0 !important;
            line-height: 0 !important;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            color: var(--muted) !important;
            transition: color var(--transition);
        }}
        button[data-testid="stChatInputFileUploadButton"] svg,
        button[data-testid="stChatInputFileUploadButton"] img,
        button[data-testid="stChatInputFileUploadButton"] span,
        button[data-testid="stChatInputFileUploadButton"] i,
        [data-testid="stChatInputFileUploadButton"] button svg,
        [data-testid="stChatInputFileUploadButton"] button img,
        [data-testid="stChatInputFileUploadButton"] button span,
        [data-testid="stChatInputFileUploadButton"] button i {{
            display: none !important;
        }}
        button[data-testid="stChatInputFileUploadButton"]::before,
        [data-testid="stChatInputFileUploadButton"] button::before {{
            content: "";
            display: block;
            width: 16px;
            height: 16px;
            background-image:
                linear-gradient(currentColor, currentColor),
                linear-gradient(currentColor, currentColor);
            background-size: 16px 2px, 2px 16px;
            background-position: center;
            background-repeat: no-repeat;
        }}
        button[data-testid="stChatInputFileUploadButton"]:hover:not(:disabled),
        [data-testid="stChatInputFileUploadButton"] button:hover:not(:disabled) {{
            color: var(--accent) !important;
        }}
        button[data-testid="stChatInputFileUploadButton"]:focus-visible,
        [data-testid="stChatInputFileUploadButton"] button:focus-visible {{
            outline: 2px solid var(--accent) !important;
            outline-offset: 2px !important;
            border-radius: 6px !important;
        }}
        [data-testid="stChatInput"] [data-testid="stFileChip"] {{
            background-color: var(--surface-hover) !important;
            border: 1px solid var(--border) !important;
            border-radius: 8px !important;
            color: var(--text) !important;
        }}

        /* Hide Streamlit's "Press Enter to submit form" / "Press Ctrl+Enter to apply" input hint pills */
        [data-testid="InputInstructions"] {{
            display: none !important;
        }}

        /* Login / Sign up template card */
        .st-key-pi_auth_card {{
            max-width: 440px;
            margin: 3.2rem auto 1.5rem;
            padding: 2.2rem 2rem 2rem !important;
            border-radius: 16px !important;
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            box-shadow: var(--popover-shadow);
        }}
        .pi-auth-title {{
            font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
            font-size: 1.65rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: var(--text);
            margin-bottom: 0.25rem;
        }}
        .pi-auth-sub {{
            font-family: Georgia, "Times New Roman", serif;
            font-size: 0.96rem;
            color: var(--muted);
            margin-bottom: 1.35rem;
        }}
        .pi-auth-oauth-spacer {{
            height: 64px;
            width: 100%;
        }}

        /* 3-dots chat loading indicator */
        @keyframes piDotBounce {{
            0%, 80%, 100% {{
                transform: translateY(0);
                opacity: 0.35;
            }}
            40% {{
                transform: translateY(-5px);
                opacity: 1;
            }}
        }}
        .pi-dots-loader {{
            display: inline-flex;
            align-items: center;
            gap: 0.42rem;
            padding: 0.65rem 0.25rem;
        }}
        .pi-dots-loader span {{
            width: 8px;
            height: 8px;
            border-radius: 999px;
            background-color: var(--accent);
            display: inline-block;
            animation: piDotBounce 1.2s ease-in-out infinite;
        }}
        .pi-dots-loader span:nth-child(2) {{
            animation-delay: 0.16s;
        }}
        .pi-dots-loader span:nth-child(3) {{
            animation-delay: 0.32s;
        }}
        @media (prefers-reduced-motion: reduce) {{
            .pi-dots-loader span {{
                animation: none !important;
                transform: none !important;
                opacity: 0.85 !important;
            }}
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
            margin: 3vh auto 1.75rem auto;
            max-width: 36rem;
            animation: piFadeRise 400ms cubic-bezier(0.22, 1, 0.36, 1) both;
        }}
        .pi-welcome-mark {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 2.25rem;
            color: var(--accent);
            fill: currentColor;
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

        /* WhatsApp-style left/right chat bubbles with generous spacing */
        [data-testid="stChatMessage"] {{
            padding: 1rem 1.2rem;
            border-radius: var(--radius-card);
            margin-bottom: 1.35rem !important;
            border: 1px solid var(--border);
            background-color: var(--sidebar);
            line-height: 1.6;
            gap: 0.75rem;
        }}
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {{
            flex-direction: row-reverse !important;
            margin-left: auto !important;
            margin-right: 0 !important;
            max-width: 78% !important;
            width: fit-content !important;
            background-color: var(--accent-soft) !important;
            border-color: var(--border-strong) !important;
            border-radius: 16px 16px 4px 16px !important;
        }}
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {{
            margin-left: 0 !important;
            margin-right: auto !important;
            max-width: 88% !important;
            background-color: var(--sidebar) !important;
            border-color: var(--border) !important;
            border-left: 3px solid var(--accent) !important;
            border-radius: 16px 16px 16px 4px !important;
        }}
        [data-testid="stChatMessage"] p,
        [data-testid="stChatMessage"] li,
        [data-testid="stChatMessage"] h1,
        [data-testid="stChatMessage"] h2,
        [data-testid="stChatMessage"] h3,
        [data-testid="stChatMessage"] h4,
        [data-testid="stChatMessage"] strong,
        [data-testid="stChatMessage"] em {{
            color: var(--text) !important;
            line-height: 1.65;
        }}
        [data-testid="stChatMessage"] h1 {{
            font-size: 1.15rem !important;
            font-weight: 600 !important;
            margin: 0.65rem 0 0.35rem !important;
        }}
        [data-testid="stChatMessage"] h2 {{
            font-size: 1.02rem !important;
            font-weight: 600 !important;
            margin: 0.6rem 0 0.3rem !important;
        }}
        [data-testid="stChatMessage"] h3,
        [data-testid="stChatMessage"] h4 {{
            font-size: 0.94rem !important;
            font-weight: 600 !important;
            margin: 0.5rem 0 0.25rem !important;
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

        /* Generated Prompt modal dialog, wrapped code lines, and non-truncating action buttons */
        [data-testid="stDialog"] [role="dialog"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: var(--radius-card) !important;
            box-shadow: var(--popover-shadow) !important;
        }}
        [data-testid="stDialog"] [role="dialog"] span,
        [data-testid="stDialog"] [role="dialog"] [data-testid="stCaptionContainer"],
        [data-testid="stDialog"] [role="dialog"] button[aria-label="Close"],
        [data-testid="stDialog"] [role="dialog"] button[aria-label="Close"] svg {{
            color: var(--text) !important;
            fill: var(--text) !important;
        }}

        /* Popovers, BaseWeb menus, tooltips, tabs, and markdown tables contrast in both themes */
        [data-testid="stPopoverBody"],
        [data-baseweb="popover"] > div,
        [data-baseweb="menu"],
        [role="menu"],
        [data-testid="stTooltipContent"] {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
        }}
        [data-baseweb="menu"] li,
        [role="menu"] [role="menuitem"],
        [role="menu"] [role="menuitem"] span,
        [data-testid="stTooltipContent"] p,
        [data-testid="stTooltipContent"] span,
        [data-testid="stTabs"] button,
        [data-testid="stTabs"] button p,
        [data-testid="stMarkdownContainer"] table,
        [data-testid="stMarkdownContainer"] th,
        [data-testid="stMarkdownContainer"] td {{
            color: var(--text) !important;
            border-color: var(--border) !important;
        }}
        [role="menu"] [role="menuitem"]:hover,
        [data-baseweb="menu"] li:hover {{
            background-color: var(--surface-hover) !important;
        }}
        .st-key-pi_generated_prompt_panel [data-testid="stCode"] pre,
        .st-key-pi_generated_prompt_panel [data-testid="stCode"] code {{
            white-space: pre-wrap !important;
            overflow-wrap: anywhere !important;
            word-break: break-word !important;
        }}
        .st-key-pi_prompt_actions {{
            flex-wrap: wrap !important;
        }}
        .st-key-pi_prompt_actions button {{
            white-space: nowrap !important;
            overflow: visible !important;
            text-overflow: clip !important;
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
            border-color: var(--accent) !important;
        }}
        [data-testid="stExpander"] summary:hover p {{
            color: var(--accent) !important;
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

        /* Narrow screens: tighten top-right theme pill & stack 2x2 example grid */
        @media (max-width: 640px) {{
            .st-key-pi_theme_switcher {{
                top: 8px;
                right: 48px;
                max-width: calc(100vw - 60px);
            }}
            .st-key-ui_theme_mode [data-testid="stButtonGroup"] > div:last-child {{
                padding: 2px;
            }}
            .st-key-ui_theme_mode [data-testid="stButtonGroup"] button[data-variant="segmented_control"] {{
                width: 28px;
                height: 28px;
                min-width: 28px;
                min-height: 28px;
            }}
            .block-container,
            [data-testid="stMainBlockContainer"] {{
                padding-top: 3.75rem;
            }}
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
    """Backward-compatible wrapper applying the default system theme."""
    apply_theme("system")
