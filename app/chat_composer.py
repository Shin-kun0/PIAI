"""Unified Claude/ChatGPT-style chat composer built with Streamlit Custom Components v2.

Features:
- Multi-line auto-growing prompt box (Enter to send, Shift+Enter for newline).
- Bottom-left `+` button opening a popover menu with:
  - Upload document (.pdf, .docx, .txt)
  - Web search toggle (Hugeicons NoInternetIcon / InternetIcon)
  - Thinking toggle (Hugeicons AiBrain01Icon / AiBrain03Icon)
- Active pills next to `+` when Thinking or Web search is enabled.
- Bottom-right Web Speech API mic button (en-US / tr-TR) placed inside the box
  directly to the left of the Send button; hidden if unsupported, inserts
  transcript into the input without auto-sending, never speaks replies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import streamlit as st

# Official Hugeicons SVGs (24x24, stroke/fill currentColor)
NO_INTERNET_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
    '<g fill="none">'
    '<path stroke="currentColor" stroke-width="1.5" d="M5 5a9.85 9.85 0 0 0-3 7.083C2 17.56 6.477 22 12 22a10 10 0 0 0 7-2.835"/>'
    '<path stroke="currentColor" stroke-linecap="round" stroke-width="1.5" d="M15.5 16c-.617 3.532-1.86 6-3.5 6c-2.21 0-4-4.477-4-10c0-1.231.089-2.41.252-3.5"/>'
    '<path stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M2 12h10"/>'
    '<path fill="currentColor" d="M7.162 2.398a.75.75 0 0 0 .676 1.339zm13.1 13.764a.75.75 0 0 0 1.34.676zM16 12h-.75c0 .414.336.75.75.75zM8.303 4.726a.75.75 0 0 0 1.396.548zM12 2.75A9.25 9.25 0 0 1 21.25 12h1.5c0-5.937-4.813-10.75-10.75-10.75zm-4.162.987A9.2 9.2 0 0 1 12 2.75v-1.5a10.7 10.7 0 0 0-4.838 1.148zM21.25 12a9.2 9.2 0 0 1-.987 4.162l1.339.676A10.7 10.7 0 0 0 22.75 12zM12 2.75c.28 0 .622.139 1.012.551c.392.414.78 1.054 1.12 1.906c.68 1.701 1.118 4.103 1.118 6.793h1.5c0-2.832-.458-5.431-1.225-7.35c-.383-.957-.858-1.782-1.423-2.38c-.567-.599-1.277-1.02-2.102-1.02zM9.7 5.274c.335-.855.755-1.51 1.183-1.938c.433-.432.822-.586 1.117-.586v-1.5c-.824 0-1.572.42-2.177 1.025c-.61.61-1.13 1.455-1.52 2.451zM16 12.75h6v-1.5h-6z"/>'
    '<path stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="m2 2l20 20"/>'
    "</g></svg>"
)

INTERNET_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
    '<g fill="none" stroke="currentColor" stroke-width="1.5">'
    '<circle cx="12" cy="12" r="10"/>'
    '<ellipse cx="12" cy="12" rx="4" ry="10"/>'
    '<path stroke-linecap="round" stroke-linejoin="round" d="M2 12h20"/>'
    "</g></svg>"
)

AI_BRAIN_01_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
    '<g fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5">'
    '<path d="M9 2a3 3 0 0 1 3 3v14a3 3 0 0 1-5.959.498C5.998 19.239 5.764 19 5.5 19a3.5 3.5 0 0 1-2.395-6.053c.452-.424.591-1.262.301-1.81A3.5 3.5 0 0 1 5.177 6.26C5.662 6.063 6 5.525 6 5a3 3 0 0 1 3-3"/>'
    '<path d="M15 2a3 3 0 0 0-3 3v14a3 3 0 0 0 5.959.498c.043-.26.277-.498.541-.498a3.5 3.5 0 0 0 2.395-6.053c-.452-.424-.591-1.262-.301-1.81a3.5 3.5 0 0 0-1.771-4.878C18.338 6.063 18 5.525 18 5a3 3 0 0 0-3-3"/>'
    '<path d="M12 10a2 2 0 1 1-4 0m8 5a2 2 0 0 0-4 0"/>'
    "</g></svg>"
)

AI_BRAIN_03_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" aria-hidden="true">'
    '<g fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5">'
    '<path d="M12 19v-1.343c0-.818 0-1.227-.152-1.594c-.153-.367-.442-.657-1.02-1.235L9 13m3-8v1.343c0 .818 0 1.226.152 1.594c.153.367.442.656 1.02 1.235L15 11"/>'
    '<path d="M15 10.5v1m1-.5a1 1 0 1 1-2 0a1 1 0 0 1 2 0m-7 1.5v1m1-.5a1 1 0 1 1-2 0a1 1 0 0 1 2 0"/>'
    '<path d="M12 5a3 3 0 1 0-6 0c0 .524-.338 1.062-.823 1.26a3.5 3.5 0 0 0-1.771 4.877c.29.548.151 1.386-.3 1.81A3.5 3.5 0 0 0 5.5 19c.263 0 .497.238.54.498A3 3 0 0 0 12 19"/>'
    '<path d="M12 5a3 3 0 1 1 6 0c0 .524.338 1.062.823 1.26a3.5 3.5 0 0 1 1.771 4.877c-.29.548-.151 1.386.3 1.81A3.5 3.5 0 0 1 18.5 19c-.263 0-.497.238-.54.498A3 3 0 0 1 12 19"/>'
    "</g></svg>"
)

_COMPOSER_HTML = f"""\
<div class="pi-composer-root" id="composer-root">
  <div class="pi-menu" id="plus-menu" role="menu" aria-label="Prompt options" hidden>
    <button type="button" class="pi-menu-item" id="menu-upload" role="menuitem">
      <span class="pi-menu-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
          <path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48"/>
        </svg>
      </span>
      <span class="pi-menu-text">Upload document</span>
    </button>

    <button type="button" class="pi-menu-item" id="menu-web-search" role="menuitemcheckbox" aria-checked="false">
      <span class="pi-menu-icon" id="menu-web-icon">{NO_INTERNET_SVG}</span>
      <span class="pi-menu-text">Web search</span>
      <span class="pi-menu-state" id="menu-web-state">Off</span>
    </button>

    <button type="button" class="pi-menu-item" id="menu-thinking" role="menuitemcheckbox" aria-checked="false">
      <span class="pi-menu-icon" id="menu-think-icon">{AI_BRAIN_01_SVG}</span>
      <span class="pi-menu-text">Thinking</span>
      <span class="pi-menu-state" id="menu-think-state">Off</span>
    </button>
  </div>

  <input
    type="file"
    id="file-input"
    accept=".pdf,.docx,.txt"
    multiple
    hidden
  />

  <div class="pi-composer-box" id="composer-box">
    <div class="pi-mic-error" id="mic-error" role="alert" hidden>
      <span id="mic-error-text"></span>
      <button type="button" id="mic-error-close" class="pi-mic-error-close" aria-label="Dismiss microphone error">×</button>
    </div>

    <div class="pi-files-row" id="files-row" hidden></div>

    <textarea
      id="composer-input"
      class="pi-textarea"
      rows="1"
      placeholder="Describe your task or paste a draft prompt…"
      aria-label="Prompt input"
    ></textarea>

    <div class="pi-toolbar">
      <div class="pi-toolbar-left">
        <button
          type="button"
          id="plus-btn"
          class="pi-icon-btn pi-plus-btn"
          aria-label="Add documents or toggle tools"
          aria-haspopup="menu"
          aria-expanded="false"
          title="Add documents or toggle tools"
        >
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 5v14M5 12h14"/>
          </svg>
        </button>

        <button type="button" id="pill-web" class="pi-active-pill" hidden title="Disable Web search">
          <span class="pi-pill-svg">{INTERNET_SVG}</span>
          <span>Web search</span>
        </button>

        <button type="button" id="pill-think" class="pi-active-pill" hidden title="Disable Thinking">
          <span class="pi-pill-svg">{AI_BRAIN_03_SVG}</span>
          <span>Thinking</span>
        </button>
      </div>

      <div class="pi-toolbar-right">
        <span id="mic-status" class="pi-mic-status" role="status" aria-live="polite"></span>

        <button
          type="button"
          id="mic-lang-btn"
          class="pi-lang-btn"
          aria-label="Switch voice language"
          title="Voice language (click to switch EN / TR)"
        >EN</button>

        <button
          type="button"
          id="mic-btn"
          class="pi-icon-btn pi-mic-btn"
          aria-label="Voice input"
          aria-pressed="false"
          title="Voice input"
        >
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 15a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3Zm7-3a7 7 0 0 1-14 0m7 7v3m-4 0h8"/>
          </svg>
        </button>

        <button
          type="button"
          id="send-btn"
          class="pi-send-btn"
          aria-label="Send prompt"
          title="Send prompt"
          disabled
        >
          <svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 19V5m-6 6 6-6 6 6"/>
          </svg>
        </button>
      </div>
    </div>
  </div>
</div>
"""

_COMPOSER_CSS = """\
:host {
  display: block;
  width: 100%;
  overflow: visible;
  font-family: var(--st-font, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif);
}
* {
  box-sizing: border-box;
}
.pi-composer-root {
  position: relative;
  width: 100%;
  padding-top: 2px;
}
.pi-composer-box {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  width: 100%;
  padding: 0.75rem 0.85rem 0.6rem 0.9rem;
  border-radius: 18px;
  border: 1px solid var(--border, var(--st-border-color, rgba(160, 155, 195, 0.28)));
  background: var(--surface, var(--st-secondary-background-color, #232234));
  color: var(--text, var(--st-text-color, #F1EFF8));
  transition: border-color 150ms ease, box-shadow 150ms ease, background-color 150ms ease, color 150ms ease;
}
.pi-composer-box:hover {
  border-color: var(--border-strong, var(--accent, #B9A7F7));
}
.pi-composer-box:focus-within {
  border-color: var(--accent, var(--st-primary-color, #B9A7F7));
  box-shadow: 0 0 0 1px color-mix(in srgb, var(--accent, var(--st-primary-color, #B9A7F7)) 45%, transparent);
}
.pi-files-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}
.pi-files-row[hidden] {
  display: none;
}
.pi-file-chip {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.2rem 0.55rem;
  border-radius: 999px;
  border: 1px solid var(--border, var(--st-border-color, rgba(160, 155, 195, 0.35)));
  background: var(--bg, var(--st-background-color, rgba(0, 0, 0, 0.14)));
  color: var(--text, var(--st-text-color, inherit));
  font-size: 0.76rem;
}
.pi-file-remove {
  border: none;
  background: transparent;
  color: inherit;
  opacity: 0.72;
  cursor: pointer;
  padding: 0;
  font-size: 0.85rem;
  line-height: 1;
}
.pi-file-remove:hover {
  opacity: 1;
}
.pi-textarea {
  width: 100%;
  min-height: 28px;
  max-height: 180px;
  resize: none;
  border: none;
  outline: none;
  background: transparent;
  color: var(--text, var(--st-text-color, #F1EFF8));
  caret-color: var(--accent, var(--st-primary-color, #B9A7F7));
  font-family: inherit;
  font-size: 0.96rem;
  line-height: 1.45;
  padding: 0.1rem 0.15rem;
  overflow-y: auto;
}
.pi-textarea::placeholder {
  color: var(--muted, var(--st-text-color, #A9A6BF));
  opacity: 0.82;
}
.pi-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding-top: 0.1rem;
}
.pi-toolbar-left,
.pi-toolbar-right {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
}
.pi-icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  border: none;
  background: transparent;
  color: var(--text, var(--st-text-color, #F1EFF8));
  opacity: 0.8;
  cursor: pointer;
  transition: background-color 140ms ease, color 140ms ease, opacity 140ms ease;
}
.pi-icon-btn:hover {
  opacity: 1;
  background: var(--surface-hover, color-mix(in srgb, var(--text, #F1EFF8) 10%, transparent));
}
.pi-icon-btn:focus-visible {
  outline: 2px solid var(--accent, var(--st-primary-color, #B9A7F7));
  outline-offset: 2px;
}
.pi-mic-btn.is-hidden {
  display: none !important;
}
.pi-mic-btn.is-listening {
  opacity: 1;
  background: var(--accent-soft, color-mix(in srgb, var(--accent, #B9A7F7) 22%, transparent));
  color: var(--accent, var(--st-primary-color, #B9A7F7));
}
.pi-mic-status {
  font-size: 0.75rem;
  color: var(--muted, var(--st-text-color, inherit));
  margin-right: 0.1rem;
}
.pi-lang-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 26px;
  min-width: 32px;
  padding: 0 0.42rem;
  border-radius: 7px;
  border: 1px solid var(--border, var(--st-border-color, rgba(160, 155, 195, 0.35)));
  background: transparent;
  color: var(--text, var(--st-text-color, #F1EFF8));
  font-family: inherit;
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.03em;
  opacity: 0.8;
  cursor: pointer;
  transition: background-color 140ms ease, border-color 140ms ease, color 140ms ease, opacity 140ms ease;
}
.pi-lang-btn:hover {
  opacity: 1;
  border-color: var(--st-primary-color, #B9A7F7);
  color: var(--st-primary-color, #B9A7F7);
}
.pi-lang-btn:focus-visible {
  outline: 2px solid var(--st-primary-color, #B9A7F7);
  outline-offset: 2px;
}
.pi-mic-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.4rem 0.65rem;
  border-radius: 10px;
  border: 1px solid rgba(229, 102, 106, 0.45);
  background: rgba(229, 102, 106, 0.14);
  color: #f48b8e;
  font-size: 0.8rem;
  line-height: 1.35;
}
.pi-mic-error[hidden] {
  display: none;
}
.pi-mic-error-close {
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  font-size: 1rem;
  line-height: 1;
  padding: 0 0.2rem;
  opacity: 0.8;
}
.pi-mic-error-close:hover {
  opacity: 1;
}
.pi-active-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.25rem 0.6rem;
  border-radius: 999px;
  border: 1px solid color-mix(in srgb, var(--st-primary-color, #B9A7F7) 55%, transparent);
  background: color-mix(in srgb, var(--st-primary-color, #B9A7F7) 16%, transparent);
  color: var(--st-primary-color, #B9A7F7);
  font-size: 0.78rem;
  font-weight: 500;
  cursor: pointer;
  transition: background-color 140ms ease;
}
.pi-active-pill[hidden] {
  display: none;
}
.pi-active-pill:hover {
  background: color-mix(in srgb, var(--st-primary-color, #B9A7F7) 25%, transparent);
}
.pi-pill-svg {
  display: inline-flex;
  align-items: center;
}
.pi-pill-svg svg {
  width: 14px;
  height: 14px;
}
.pi-send-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  border: none;
  background: var(--st-primary-color, #B9A7F7);
  color: #1A1230;
  cursor: pointer;
  transition: opacity 140ms ease, transform 120ms ease, filter 140ms ease;
}
.pi-send-btn:hover:not(:disabled) {
  filter: brightness(1.07);
}
.pi-send-btn:active:not(:disabled) {
  transform: scale(0.96);
}
.pi-send-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}
.pi-send-btn:focus-visible {
  outline: 2px solid var(--st-primary-color, #B9A7F7);
  outline-offset: 2px;
}
.pi-menu {
  position: absolute;
  bottom: calc(100% + 8px);
  left: 0;
  z-index: 1000;
  min-width: 230px;
  padding: 0.4rem;
  border-radius: 14px;
  border: 1px solid var(--st-border-color, rgba(160, 155, 195, 0.32));
  background: var(--st-secondary-background-color, #232234);
  color: var(--st-text-color, #F1EFF8);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.34);
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
}
.pi-menu[hidden] {
  display: none;
}
.pi-menu-item {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  width: 100%;
  padding: 0.55rem 0.7rem;
  border-radius: 10px;
  border: none;
  background: transparent;
  color: var(--st-text-color, #F1EFF8);
  font-family: inherit;
  font-size: 0.88rem;
  text-align: left;
  cursor: pointer;
  transition: background-color 120ms ease, color 120ms ease;
}
.pi-menu-item:hover {
  background: color-mix(in srgb, var(--st-text-color, #F1EFF8) 9%, transparent);
}
.pi-menu-item.is-active {
  color: var(--st-primary-color, #B9A7F7);
  background: color-mix(in srgb, var(--st-primary-color, #B9A7F7) 14%, transparent);
}
.pi-menu-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.pi-menu-text {
  flex: 1;
}
.pi-menu-state {
  font-size: 0.74rem;
  font-weight: 600;
  opacity: 0.7;
}
.pi-menu-item.is-active .pi-menu-state {
  opacity: 1;
}
"""

_COMPOSER_JS = f"""\
const ICONS = {{
  webOff: {NO_INTERNET_SVG!r},
  webOn: {INTERNET_SVG!r},
  thinkOff: {AI_BRAIN_01_SVG!r},
  thinkOn: {AI_BRAIN_03_SVG!r},
}};

const instances = new WeakMap();

export default function (component) {{
  const {{ data, parentElement, setStateValue, setTriggerValue }} = component;

  const root = parentElement.querySelector("#composer-root");
  const textarea = parentElement.querySelector("#composer-input");
  const plusBtn = parentElement.querySelector("#plus-btn");
  const plusMenu = parentElement.querySelector("#plus-menu");
  const menuUpload = parentElement.querySelector("#menu-upload");
  const menuWeb = parentElement.querySelector("#menu-web-search");
  const menuWebIcon = parentElement.querySelector("#menu-web-icon");
  const menuWebState = parentElement.querySelector("#menu-web-state");
  const menuThink = parentElement.querySelector("#menu-thinking");
  const menuThinkIcon = parentElement.querySelector("#menu-think-icon");
  const menuThinkState = parentElement.querySelector("#menu-think-state");
  const pillWeb = parentElement.querySelector("#pill-web");
  const pillThink = parentElement.querySelector("#pill-think");
  const fileInput = parentElement.querySelector("#file-input");
  const filesRow = parentElement.querySelector("#files-row");
  const micBtn = parentElement.querySelector("#mic-btn");
  const micLangBtn = parentElement.querySelector("#mic-lang-btn");
  const micStatus = parentElement.querySelector("#mic-status");
  const micErrorBox = parentElement.querySelector("#mic-error");
  const micErrorText = parentElement.querySelector("#mic-error-text");
  const micErrorClose = parentElement.querySelector("#mic-error-close");
  const sendBtn = parentElement.querySelector("#send-btn");

  if (!root || !textarea || !plusBtn || !plusMenu || !sendBtn) return;

  let state = instances.get(parentElement);
  if (!state) {{
    state = {{
      menuOpen: false,
      thinking: Boolean(data && data.thinking),
      webSearch: Boolean(data && data.webSearch),
      files: [],
      listening: false,
      recognition: null,
      mediaRecorder: null,
      mediaStream: null,
      audioChunks: [],
      useLocalFallback: false,
      lastInjectedId: null,
      outsideHandler: null,
      keyHandler: null,
    }};
    instances.set(parentElement, state);
  }} else {{
    if (data && typeof data.thinking === "boolean") state.thinking = data.thinking;
    if (data && typeof data.webSearch === "boolean") state.webSearch = data.webSearch;
  }}

  if (data && data.placeholder) {{
    textarea.placeholder = data.placeholder;
  }}

  const defaultLang = data && data.lang === "tr-TR" ? "tr-TR" : "en-US";
  if (!state.voiceLang) {{
    state.voiceLang = defaultLang;
  }}
  const getVoiceLang = () => state.voiceLang || defaultLang;
  const syncLangBtn = () => {{
    if (!micLangBtn) return;
    const cur = getVoiceLang();
    const isTr = cur === "tr-TR";
    micLangBtn.textContent = isTr ? "TR" : "EN";
    micLangBtn.title = isTr
      ? "Sesli giriş dili: Türkçe (TR) — EN için tıkla"
      : "Voice language: English (EN) — click for TR";
    micBtn.title = isTr ? "Sesli giriş (tr-TR)" : "Voice input (en-US)";
  }};
  if (micLangBtn) {{
    micLangBtn.onclick = () => {{
      state.voiceLang = getVoiceLang() === "tr-TR" ? "en-US" : "tr-TR";
      syncLangBtn();
    }};
  }}
  syncLangBtn();
  const isDisabled = Boolean(data && data.disabled);

  // Inject local Whisper transcript into the input box for review (never auto-send)
  if (
    data &&
    data.injectedTranscript &&
    data.injectedTranscript.id &&
    data.injectedTranscript.id !== state.lastInjectedId
  ) {{
    state.lastInjectedId = data.injectedTranscript.id;
    const incoming = String(data.injectedTranscript.text || "").trim();
    if (incoming) {{
      const current = textarea.value.trim();
      textarea.value = current ? `${{current}} ${{incoming}}` : incoming;
      textarea.focus();
    }}
  }}

  const autoResize = () => {{
    textarea.style.height = "auto";
    textarea.style.height = `${{Math.min(textarea.scrollHeight, 180)}}px`;
  }};

  const syncSendState = () => {{
    const hasContent = textarea.value.trim().length > 0 || state.files.length > 0;
    sendBtn.disabled = isDisabled || !hasContent;
  }};

  const renderFiles = () => {{
    filesRow.innerHTML = "";
    if (!state.files.length) {{
      filesRow.hidden = true;
      syncSendState();
      return;
    }}
    filesRow.hidden = false;
    state.files.forEach((item, idx) => {{
      const chip = document.createElement("span");
      chip.className = "pi-file-chip";
      const label = document.createElement("span");
      label.textContent = typeof item === "string" ? item : item.name;
      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "pi-file-remove";
      removeBtn.setAttribute("aria-label", `Remove ${{label.textContent}}`);
      removeBtn.textContent = "×";
      removeBtn.onclick = () => {{
        state.files.splice(idx, 1);
        renderFiles();
      }};
      chip.appendChild(label);
      chip.appendChild(removeBtn);
      filesRow.appendChild(chip);
    }});
    syncSendState();
  }};

  const renderToggles = () => {{
    menuWebIcon.innerHTML = state.webSearch ? ICONS.webOn : ICONS.webOff;
    menuWebState.textContent = state.webSearch ? "On" : "Off";
    menuWeb.classList.toggle("is-active", state.webSearch);
    menuWeb.setAttribute("aria-checked", state.webSearch ? "true" : "false");
    pillWeb.hidden = !state.webSearch;

    menuThinkIcon.innerHTML = state.thinking ? ICONS.thinkOn : ICONS.thinkOff;
    menuThinkState.textContent = state.thinking ? "On" : "Off";
    menuThink.classList.toggle("is-active", state.thinking);
    menuThink.setAttribute("aria-checked", state.thinking ? "true" : "false");
    pillThink.hidden = !state.thinking;
  }};

  const setMenuOpen = (open) => {{
    state.menuOpen = open;
    plusMenu.hidden = !open;
    plusBtn.setAttribute("aria-expanded", open ? "true" : "false");
  }};

  const toggleWebSearch = () => {{
    state.webSearch = !state.webSearch;
    renderToggles();
    setStateValue("web_search", state.webSearch);
  }};

  const toggleThinking = () => {{
    state.thinking = !state.thinking;
    renderToggles();
    setStateValue("thinking", state.thinking);
  }};

  const submitPrompt = () => {{
    if (isDisabled) return;
    const text = textarea.value.trim();
    const files = [...state.files];
    if (!text && !files.length) return;
    setMenuOpen(false);
    textarea.value = "";
    state.files = [];
    autoResize();
    renderFiles();
    setTriggerValue("submission", {{
      text,
      files,
      thinking: state.thinking,
      web_search: state.webSearch,
    }});
  }};

  // Plus menu interactions
  plusBtn.onclick = (e) => {{
    e.stopPropagation();
    setMenuOpen(!state.menuOpen);
  }};

  menuUpload.onclick = () => {{
    setMenuOpen(false);
    fileInput.click();
  }};

  fileInput.onchange = (e) => {{
    const selected = Array.from(e.target.files || []);
    const MAX_BYTES = 5 * 1024 * 1024;
    for (const file of selected) {{
      if (!file || !file.name) continue;
      if (state.files.some((f) => f.name === file.name)) continue;
      if (file.size > MAX_BYTES) {{
        state.files.push({{ name: file.name, content_b64: "", oversized: true }});
        renderFiles();
        continue;
      }}
      const reader = new FileReader();
      reader.onload = () => {{
        const dataUrl = typeof reader.result === "string" ? reader.result : "";
        const commaIdx = dataUrl.indexOf(",");
        const b64 = commaIdx >= 0 ? dataUrl.slice(commaIdx + 1) : "";
        state.files.push({{ name: file.name, content_b64: b64, oversized: false }});
        renderFiles();
      }};
      reader.readAsDataURL(file);
    }}
    fileInput.value = "";
  }};

  menuWeb.onclick = () => toggleWebSearch();
  menuThink.onclick = () => toggleThinking();
  pillWeb.onclick = () => toggleWebSearch();
  pillThink.onclick = () => toggleThinking();

  // Textarea & send interactions
  textarea.oninput = () => {{
    autoResize();
    syncSendState();
  }};

  textarea.onkeydown = (e) => {{
    if (e.key === "Enter" && !e.shiftKey) {{
      e.preventDefault();
      submitPrompt();
    }}
  }};

  sendBtn.onclick = () => submitPrompt();

  // Close menu on outside click or Escape
  if (state.outsideHandler) {{
    document.removeEventListener("click", state.outsideHandler);
  }}
  state.outsideHandler = (e) => {{
    if (!state.menuOpen) return;
    const path = e.composedPath ? e.composedPath() : [];
    if (!path.includes(plusMenu) && !path.includes(plusBtn)) {{
      setMenuOpen(false);
    }}
  }};
  document.addEventListener("click", state.outsideHandler);

  if (state.keyHandler) {{
    document.removeEventListener("keydown", state.keyHandler);
  }}
  state.keyHandler = (e) => {{
    if (e.key === "Escape" && state.menuOpen) {{
      setMenuOpen(false);
    }}
  }};
  document.addEventListener("keydown", state.keyHandler);

  // Web Speech API mic button with local faster-whisper MediaRecorder fallback
  // Always stays visible even when Web Speech API is unsupported.
  const SpeechRecognition =
    typeof window !== "undefined"
      ? window.SpeechRecognition || window.webkitSpeechRecognition
      : null;

  if (!SpeechRecognition) {{
    state.useLocalFallback = true;
  }}

  const detectBrowser = () => {{
    const ua = (typeof navigator !== "undefined" && navigator.userAgent) || "unknown";
    if (navigator && navigator.brave) return `Brave (${{ua}})`;
    if (/Edg\//.test(ua)) return `Edge (${{ua}})`;
    if (/OPR\//.test(ua)) return `Opera (${{ua}})`;
    if (/Chrome\//.test(ua)) return `Chrome (${{ua}})`;
    if (/Safari\//.test(ua)) return `Safari (${{ua}})`;
    if (/Firefox\//.test(ua)) return `Firefox (${{ua}})`;
    return ua;
  }};

  const showMicError = (code, userMessage, rawError = null) => {{
    const inIframe = (() => {{
      try {{
        return window.self !== window.top;
      }} catch (_e) {{
        return true;
      }}
    }})();
    const diag = {{
      method: state.useLocalFallback ? "MediaRecorder + local faster-whisper" : "Web Speech API (SpeechRecognition)",
      error: code,
      message: userMessage,
      browser: detectBrowser(),
      isSecureContext: Boolean(window.isSecureContext),
      origin: window.location ? window.location.origin : "unknown",
      inIframe,
      lang: getVoiceLang(),
      rawError: rawError ? String(rawError) : undefined,
    }};
    console.error("[PIAI Mic]", diag);
    if (micErrorBox && micErrorText) {{
      micErrorText.textContent = userMessage;
      micErrorBox.hidden = false;
    }}
  }};

  const clearMicError = () => {{
    if (micErrorBox && micErrorText) {{
      micErrorText.textContent = "";
      micErrorBox.hidden = true;
    }}
  }};

  if (micErrorClose) {{
    micErrorClose.onclick = () => clearMicError();
  }}

  micBtn.classList.remove("is-hidden");
  syncLangBtn();

  const updateMicUI = (listening, statusText = "") => {{
    state.listening = listening;
    micBtn.classList.toggle("is-listening", listening);
    micBtn.setAttribute("aria-pressed", listening ? "true" : "false");
    micStatus.textContent = statusText;
  }};

  const describeSpeechError = (code) => {{
    const inIframe = (() => {{
      try {{ return window.self !== window.top; }} catch (_e) {{ return true; }}
    }})();
    switch (code) {{
      case "not-allowed":
      case "service-not-allowed":
        if (!window.isSecureContext) {{
          return `Mic blocked: open the app on http://localhost or HTTPS (current: ${{window.location.origin}}).`;
        }}
        if (inIframe) {{
          return "Mic blocked inside iframe (missing allow=microphone permission). Open directly on localhost.";
        }}
        return "Microphone permission denied or speech service blocked in browser settings.";
      case "audio-capture":
        return "No working microphone found. Check your system audio input device.";
      case "network":
        return "Web Speech API network error — switched to local Whisper recording. Click mic to stop and transcribe.";
      case "no-speech":
        return "No speech detected. Click the mic and speak clearly.";
      case "language-not-supported":
        return `Browser does not support speech recognition for ${{getVoiceLang()}}.`;
      case "aborted":
        return "Voice input was stopped.";
      default:
        return `Voice input error: ${{code}}.`;
    }}
  }};

  const startLocalRecording = async (noticeText = "") => {{
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || typeof MediaRecorder === "undefined") {{
      showMicError(
        "mediarecorder-unsupported",
        "Neither Web Speech API nor MediaRecorder audio recording is supported in this browser."
      );
      return;
    }}
    try {{
      const stream = await navigator.mediaDevices.getUserMedia({{ audio: true }});
      state.mediaStream = stream;
      state.audioChunks = [];
      const preferredMime =
        typeof MediaRecorder.isTypeSupported === "function" && MediaRecorder.isTypeSupported("audio/webm")
          ? "audio/webm"
          : "";
      const recorder = preferredMime
        ? new MediaRecorder(stream, {{ mimeType: preferredMime }})
        : new MediaRecorder(stream);
      state.mediaRecorder = recorder;

      recorder.ondataavailable = (ev) => {{
        if (ev.data && ev.data.size > 0) {{
          state.audioChunks.push(ev.data);
        }}
      }};

      recorder.onstop = () => {{
        if (state.mediaStream) {{
          state.mediaStream.getTracks().forEach((t) => t.stop());
          state.mediaStream = null;
        }}
        const mimeType = recorder.mimeType || preferredMime || "audio/webm";
        const blob = new Blob(state.audioChunks, {{ type: mimeType }});
        state.audioChunks = [];
        state.mediaRecorder = null;
        if (blob.size === 0) {{
          updateMicUI(false, "");
          return;
        }}
        const activeLang = getVoiceLang();
        updateMicUI(false, activeLang === "tr-TR" ? "Yerel Whisper ile çevriliyor…" : "Transcribing locally…");
        const reader = new FileReader();
        reader.onloadend = () => {{
          const dataUrl = typeof reader.result === "string" ? reader.result : "";
          const idx = dataUrl.indexOf(",");
          const b64 = idx >= 0 ? dataUrl.slice(idx + 1) : "";
          if (b64) {{
            setTriggerValue("audio_fallback", {{
              audio_b64: b64,
              mime_type: mimeType,
              lang: activeLang === "tr-TR" ? "tr" : "en",
            }});
          }}
        }};
        reader.readAsDataURL(blob);
      }};

      recorder.start();
      const activeLang = getVoiceLang();
      const label = noticeText || (activeLang === "tr-TR" ? "Yerel kayıt…" : "Recording (local)…");
      updateMicUI(true, label);
    }} catch (permErr) {{
      const errName = (permErr && permErr.name) || "PermissionError";
      if (errName === "NotAllowedError" || errName === "SecurityError") {{
        showMicError(errName, describeSpeechError("not-allowed"), permErr);
      }} else if (errName === "NotFoundError" || errName === "DevicesNotFoundError") {{
        showMicError(errName, describeSpeechError("audio-capture"), permErr);
      }} else {{
        showMicError(errName, `Microphone unavailable (${{errName}})`, permErr);
      }}
    }}
  }};

  micBtn.onclick = async () => {{
    // Stop active local MediaRecorder recording
    if (state.listening && state.mediaRecorder) {{
      try {{
        state.mediaRecorder.stop();
      }} catch (_err) {{}}
      return;
    }}

    // Stop active Web Speech recognition
    if (state.listening && state.recognition) {{
      state.manualStop = true;
      try {{
        state.recognition.stop();
      }} catch (_err) {{}}
      return;
    }}

    clearMicError();

    if (!window.isSecureContext) {{
      showMicError(
        "insecure-context",
        `Mic requires http://localhost or HTTPS (current: ${{window.location.origin}}).`
      );
      return;
    }}

    // Use local faster-whisper recording if Web Speech is unsupported or previously hit network error
    const activeLang = getVoiceLang();
    if (state.useLocalFallback || !SpeechRecognition) {{
      const notice = !SpeechRecognition
        ? (activeLang === "tr-TR" ? "Yerel Whisper kaydı…" : "Local Whisper recording…")
        : (activeLang === "tr-TR" ? "Yerel kayıt…" : "Recording (local)…");
      await startLocalRecording(notice);
      return;
    }}

    // Pre-flight microphone permission check
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {{
      try {{
        const stream = await navigator.mediaDevices.getUserMedia({{ audio: true }});
        stream.getTracks().forEach((track) => track.stop());
      }} catch (permErr) {{
        const errName = (permErr && permErr.name) || "PermissionError";
        if (errName === "NotAllowedError" || errName === "SecurityError") {{
          showMicError(errName, describeSpeechError("not-allowed"), permErr);
        }} else if (errName === "NotFoundError" || errName === "DevicesNotFoundError") {{
          showMicError(errName, describeSpeechError("audio-capture"), permErr);
        }} else {{
          showMicError(errName, `Microphone unavailable (${{errName}}): ${{permErr && permErr.message ? permErr.message : ""}}`, permErr);
        }}
        return;
      }}
    }}

    const recognition = new SpeechRecognition();
    recognition.lang = activeLang;
    recognition.interimResults = true;
    recognition.continuous = true;
    recognition.maxAlternatives = 1;
    state.recognition = recognition;
    state.manualStop = false;
    state.hadError = false;

    const baseText = textarea.value.trim();
    let finalTranscript = "";

    recognition.onstart = () => {{
      updateMicUI(true, activeLang === "tr-TR" ? "Dinleniyor…" : "Listening…");
    }};

    recognition.onresult = (event) => {{
      let interim = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {{
        const res = event.results[i];
        const text = res && res[0] && res[0].transcript ? res[0].transcript.trim() : "";
        if (!text) continue;
        if (res.isFinal) {{
          finalTranscript = finalTranscript ? `${{finalTranscript}} ${{text}}` : text;
        }} else {{
          interim = interim ? `${{interim}} ${{text}}` : text;
        }}
      }}
      const combined = [baseText, finalTranscript, interim].filter(Boolean).join(" ").trim();
      textarea.value = combined;
      autoResize();
      syncSendState();
    }};

    recognition.onerror = (event) => {{
      const code = event && event.error ? String(event.error) : "unknown";
      state.hadError = true;
      state.recognition = null;
      if (code === "network") {{
        // Automatically switch to local faster-whisper recording and inform the user
        state.useLocalFallback = true;
        showMicError(code, describeSpeechError("network"), event && event.message);
        startLocalRecording(activeLang === "tr-TR" ? "Yerel Whisper kaydı…" : "Local Whisper recording…");
        return;
      }}
      if (code !== "aborted" || !state.manualStop) {{
        showMicError(code, describeSpeechError(code), event && event.message);
      }}
      updateMicUI(false, "");
    }};

    recognition.onend = () => {{
      state.recognition = null;
      if (!state.mediaRecorder) {{
        updateMicUI(false, "");
      }}
      if (!state.hadError && finalTranscript) {{
        const combined = [baseText, finalTranscript].filter(Boolean).join(" ").trim();
        textarea.value = combined;
        autoResize();
        syncSendState();
        textarea.focus();
      }}
    }};

    try {{
      recognition.start();
    }} catch (startErr) {{
      state.recognition = null;
      updateMicUI(false, "");
      showMicError("start-failed", `Could not start voice input: ${{startErr && startErr.message ? startErr.message : startErr}}`, startErr);
    }}
  }};

  renderToggles();
  renderFiles();
  autoResize();
  syncSendState();

  return () => {{
    const current = instances.get(parentElement);
    if (!current) return;
    if (current.outsideHandler) {{
      document.removeEventListener("click", current.outsideHandler);
      current.outsideHandler = null;
    }}
    if (current.keyHandler) {{
      document.removeEventListener("keydown", current.keyHandler);
      current.keyHandler = null;
    }}
    if (current.recognition) {{
      try {{
        current.recognition.abort();
      }} catch (_err) {{}}
      current.recognition = null;
      current.listening = false;
    }}
  }};
}}
"""

_COMPOSER_COMPONENT = st.components.v2.component(
    "piai_chat_composer",
    html=_COMPOSER_HTML,
    css=_COMPOSER_CSS,
    js=_COMPOSER_JS,
    isolate_styles=True,
)


@dataclass
class ComposerResult:
    """Normalized state and optional one-shot submission or audio fallback from the chat composer."""

    text: str = ""
    files: list[object] = field(default_factory=list)
    thinking: bool = False
    web_search: bool = False
    submitted: bool = False
    audio_fallback: dict[str, str] | None = None


def speech_locale_for_lang(ui_lang: str | None) -> str:
    """Return BCP-47 speech locale ('tr-TR' or 'en-US') for the UI language."""
    cleaned = (ui_lang or "en").strip().lower()
    if cleaned.startswith("tr"):
        return "tr-TR"
    return "en-US"


def render_chat_composer(
    *,
    placeholder: str,
    ui_lang: str | None = "en",
    thinking: bool = False,
    web_search: bool = False,
    disabled: bool = False,
    injected_transcript: dict[str, str] | None = None,
    key: str = "chat_composer",
) -> ComposerResult:
    """Render the unified bottom chat composer and return current toggle states + submission."""
    locale = speech_locale_for_lang(ui_lang)
    result = _COMPOSER_COMPONENT(
        key=key,
        data={
            "placeholder": placeholder,
            "lang": locale,
            "thinking": bool(thinking),
            "webSearch": bool(web_search),
            "disabled": bool(disabled),
            "injectedTranscript": injected_transcript,
        },
        default={
            "thinking": bool(thinking),
            "web_search": bool(web_search),
        },
        on_thinking_change=lambda: None,
        on_web_search_change=lambda: None,
        on_submission_change=lambda: None,
        on_audio_fallback_change=lambda: None,
    )

    cur_thinking = bool(getattr(result, "thinking", thinking))
    cur_web_search = bool(getattr(result, "web_search", web_search))
    raw_audio = getattr(result, "audio_fallback", None)
    audio_payload: dict[str, str] | None = None
    if isinstance(raw_audio, dict) and str(raw_audio.get("audio_b64") or "").strip():
        audio_payload = {
            "audio_b64": str(raw_audio["audio_b64"]),
            "mime_type": str(raw_audio.get("mime_type") or "audio/webm"),
            "lang": str(raw_audio.get("lang") or ("tr" if locale == "tr-TR" else "en")),
        }

    raw_sub = getattr(result, "submission", None)

    if isinstance(raw_sub, dict):
        text = str(raw_sub.get("text") or "").strip()
        raw_files = raw_sub.get("files") or []
        files: list[object] = []
        for item in raw_files:
            if isinstance(item, dict) and str(item.get("name") or "").strip():
                files.append(item)
            elif isinstance(item, str) and item.strip():
                files.append(item.strip())
        sub_thinking = bool(raw_sub.get("thinking", cur_thinking))
        sub_web_search = bool(raw_sub.get("web_search", cur_web_search))
        return ComposerResult(
            text=text,
            files=files,
            thinking=sub_thinking,
            web_search=sub_web_search,
            submitted=True,
            audio_fallback=audio_payload,
        )

    return ComposerResult(
        thinking=cur_thinking,
        web_search=cur_web_search,
        submitted=False,
        audio_fallback=audio_payload,
    )
