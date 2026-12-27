"""Claude-style borderless sidebar chat list with right-click context menu (CCv2).

Features:
- Borderless rows with smooth hover highlight and subtle active state (no boxed buttons).
- No inline delete button on the right; right-clicking any chat opens a floating context
  menu with Pin/Unpin, Rename (inline), and Delete (with Confirm / Cancel confirmation).
"""

from __future__ import annotations

import streamlit as st

_CHATS_HTML = """\
<div class="pi-chats-root" id="chats-root">
  <div class="pi-chats-controls" id="chats-controls">
    <input type="search" class="pi-chats-search" id="chats-search" placeholder="Search chats..." aria-label="Search chats" />
    <button type="button" class="pi-chats-sort" id="chats-sort" title="Sort chats" aria-label="Sort chats">Newest</button>
  </div>
  <div class="pi-chats-list" id="chats-list" role="list"></div>
  <div class="pi-ctx-menu" id="ctx-menu" role="menu" hidden>
    <button type="button" class="pi-ctx-item" id="ctx-pin" role="menuitem">
      <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M12 17v5M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/>
      </svg>
      <span id="ctx-pin-label">Pin</span>
    </button>
    <button type="button" class="pi-ctx-item" id="ctx-rename" role="menuitem">
      <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M12 20h9M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"/>
      </svg>
      <span>Rename</span>
    </button>
    <button type="button" class="pi-ctx-item pi-ctx-danger" id="ctx-delete" role="menuitem">
      <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
      </svg>
      <span>Delete</span>
    </button>
  </div>
</div>
"""

_CHATS_CSS = """\
:host {
  display: block;
  width: 100%;
  font-family: var(--st-font, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif);
}
* {
  box-sizing: border-box;
}
.pi-chats-root {
  position: relative;
  width: 100%;
}
.pi-chats-controls {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  margin-bottom: 0.45rem;
}
.pi-chats-search {
  flex: 1;
  min-width: 0;
  padding: 0.34rem 0.55rem;
  border-radius: 7px;
  border: 1px solid var(--border, var(--st-border-color, rgba(160, 155, 195, 0.28)));
  background: var(--surface, var(--st-secondary-background-color, #232234));
  color: var(--text, var(--st-text-color, #F1EFF8));
  font-family: inherit;
  font-size: 0.8rem;
  outline: none;
  transition: border-color 140ms ease, background-color 140ms ease, color 140ms ease;
}
.pi-chats-search:hover {
  border-color: var(--border-strong, var(--accent, #B9A7F7));
}
.pi-chats-search:focus {
  border-color: var(--accent, var(--st-primary-color, #B9A7F7));
  box-shadow: 0 0 0 1px var(--accent, var(--st-primary-color, #B9A7F7));
}
.pi-chats-search::placeholder {
  color: var(--muted, var(--st-text-color, #A9A6BF));
  opacity: 0.85;
}
.pi-chats-sort {
  flex-shrink: 0;
  padding: 0.34rem 0.5rem;
  border-radius: 7px;
  border: 1px solid var(--border, var(--st-border-color, rgba(160, 155, 195, 0.28)));
  background: var(--surface, transparent);
  color: var(--text, var(--st-text-color, #F1EFF8));
  font-family: inherit;
  font-size: 0.76rem;
  font-weight: 500;
  cursor: pointer;
  transition: background-color 140ms ease, border-color 140ms ease, color 140ms ease;
}
.pi-chats-sort:hover {
  background: var(--surface-hover, color-mix(in srgb, var(--text, #F1EFF8) 8%, transparent));
  border-color: var(--accent, var(--st-primary-color, #B9A7F7));
}
.pi-chats-sort:focus-visible {
  outline: 2px solid var(--accent, var(--st-primary-color, #B9A7F7));
  outline-offset: 1px;
}
.pi-chats-empty {
  font-size: 0.8rem;
  color: var(--muted, var(--st-text-color, #A9A6BF));
  padding: 0.45rem 0.5rem;
}
.pi-chats-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: 100%;
}
.pi-section-toggle {
  display: flex;
  align-items: center;
  gap: 0.3rem;
  width: 100%;
  border: none;
  border-radius: 6px;
  background: transparent;
  font-family: inherit;
  font-size: 0.72rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--muted, var(--st-text-color, #A9A6BF));
  padding: 0.42rem 0.5rem 0.22rem;
  cursor: pointer;
  user-select: none;
  text-align: left;
  transition: color 140ms ease, background-color 140ms ease;
}
.pi-section-toggle:first-child {
  padding-top: 0.15rem;
}
.pi-section-toggle:hover {
  color: var(--text, var(--st-text-color, #F1EFF8));
  background: var(--surface-hover, color-mix(in srgb, var(--text, #F1EFF8) 6%, transparent));
}
.pi-section-toggle:focus-visible {
  outline: 2px solid var(--accent, var(--st-primary-color, #B9A7F7));
  outline-offset: -2px;
}
.pi-section-chevron {
  display: inline-flex;
  align-items: center;
  transition: transform 160ms ease;
}
.pi-section-toggle[aria-expanded="false"] .pi-section-chevron {
  transform: rotate(-90deg);
}
.pi-chat-row {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  width: 100%;
  padding: 0.46rem 0.6rem;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: var(--text, var(--st-text-color, #F1EFF8));
  font-family: inherit;
  font-size: 0.87rem;
  line-height: 1.3;
  text-align: left;
  cursor: pointer;
  transition: background-color 140ms ease, color 140ms ease;
}
.pi-chat-row:hover {
  background: var(--surface-hover, color-mix(in srgb, var(--text, #F1EFF8) 9%, transparent));
}
.pi-chat-row.is-active {
  background: var(--accent-soft, color-mix(in srgb, var(--accent, #B9A7F7) 18%, transparent));
  color: var(--text, var(--st-text-color, #F1EFF8));
  font-weight: 500;
}
.pi-chat-row:focus-visible {
  outline: 2px solid var(--accent, var(--st-primary-color, #B9A7F7));
  outline-offset: -2px;
}
.pi-chat-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--muted, var(--st-text-color, #A9A6BF));
  opacity: 0.65;
  flex-shrink: 0;
  transition: background-color 140ms ease, opacity 140ms ease;
}
.pi-chat-row:hover .pi-chat-dot {
  background: var(--text, var(--st-text-color, #F1EFF8));
  opacity: 0.9;
}
.pi-chat-row.is-active .pi-chat-dot {
  background: var(--accent, var(--st-primary-color, #B9A7F7));
  opacity: 1;
}
.pi-chat-title {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.pi-pin-badge {
  display: inline-flex;
  align-items: center;
  color: var(--st-primary-color, #B9A7F7);
  opacity: 0.85;
  flex-shrink: 0;
}
.pi-rename-wrap {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.25rem 0.35rem;
}
.pi-rename-input {
  flex: 1;
  min-width: 0;
  padding: 0.32rem 0.5rem;
  border-radius: 7px;
  border: 1px solid var(--st-primary-color, #B9A7F7);
  background: var(--st-background-color, #151420);
  color: var(--st-text-color, #F1EFF8);
  font-family: inherit;
  font-size: 0.85rem;
  outline: none;
}
.pi-confirm-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.4rem;
  padding: 0.38rem 0.5rem;
  margin: 2px 0 4px;
  border-radius: 8px;
  background: color-mix(in srgb, #E5666A 14%, transparent);
  font-size: 0.8rem;
  color: var(--st-text-color, #F1EFF8);
}
.pi-confirm-actions {
  display: inline-flex;
  gap: 0.3rem;
}
.pi-confirm-btn {
  padding: 0.22rem 0.55rem;
  border-radius: 6px;
  border: none;
  font-family: inherit;
  font-size: 0.78rem;
  font-weight: 500;
  cursor: pointer;
}
.pi-confirm-yes {
  background: #E5666A;
  color: #ffffff;
}
.pi-confirm-yes:hover {
  filter: brightness(1.08);
}
.pi-confirm-no {
  background: color-mix(in srgb, var(--st-text-color, #F1EFF8) 12%, transparent);
  color: var(--st-text-color, #F1EFF8);
}
.pi-confirm-no:hover {
  background: color-mix(in srgb, var(--st-text-color, #F1EFF8) 20%, transparent);
}
.pi-ctx-menu {
  position: fixed;
  z-index: 1000050;
  min-width: 158px;
  padding: 0.32rem;
  border-radius: 10px;
  border: 1px solid var(--st-border-color, rgba(160, 155, 195, 0.32));
  background: var(--st-secondary-background-color, #232234);
  color: var(--st-text-color, #F1EFF8);
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.35);
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.pi-ctx-menu[hidden] {
  display: none;
}
.pi-ctx-item {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  width: 100%;
  padding: 0.45rem 0.6rem;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: var(--st-text-color, #F1EFF8);
  font-family: inherit;
  font-size: 0.84rem;
  text-align: left;
  cursor: pointer;
  transition: background-color 120ms ease;
}
.pi-ctx-item:hover {
  background: color-mix(in srgb, var(--st-text-color, #F1EFF8) 10%, transparent);
}
.pi-ctx-danger {
  color: var(--st-red-color, #D94348);
}
.pi-ctx-danger:hover {
  background: color-mix(in srgb, #E5666A 18%, transparent);
}
"""

_CHATS_JS = """\
const PIN_SVG = '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 17v5M9 10.76a2 2 0 0 1-1.11 1.79l-1.78.9A2 2 0 0 0 5 15.24V16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-.76a2 2 0 0 0-1.11-1.79l-1.78-.9A2 2 0 0 1 15 10.76V7a1 1 0 0 1 1-1 2 2 0 0 0 0-4H8a2 2 0 0 0 0 4 1 1 0 0 1 1 1z"/></svg>';
const CHEVRON_SVG = '<svg viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>';

const instances = new WeakMap();

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const searchEl = parentElement.querySelector("#chats-search");
  const sortBtn = parentElement.querySelector("#chats-sort");
  const listEl = parentElement.querySelector("#chats-list");
  const menuEl = parentElement.querySelector("#ctx-menu");
  const pinBtn = parentElement.querySelector("#ctx-pin");
  const pinLabel = parentElement.querySelector("#ctx-pin-label");
  const renameBtn = parentElement.querySelector("#ctx-rename");
  const deleteBtn = parentElement.querySelector("#ctx-delete");

  if (!listEl || !menuEl || !pinBtn || !renameBtn || !deleteBtn) return;

  let state = instances.get(parentElement);
  if (!state) {
    state = {
      contextChatId: null,
      renamingId: null,
      confirmDeleteId: null,
      collapsed: { Pinned: false, Chats: false },
      searchQuery: "",
      sortOrder: "newest",
      outsideHandler: null,
      keyHandler: null,
    };
    instances.set(parentElement, state);
  }

  const chats = Array.isArray(data && data.chats) ? data.chats : [];
  const activeId = (data && data.activeId) || null;

  if (searchEl) {
    searchEl.value = state.searchQuery || "";
    searchEl.oninput = () => {
      state.searchQuery = searchEl.value || "";
      renderList();
    };
  }
  if (sortBtn) {
    sortBtn.textContent = state.sortOrder === "oldest" ? "Oldest" : "Newest";
    sortBtn.onclick = () => {
      state.sortOrder = state.sortOrder === "oldest" ? "newest" : "oldest";
      sortBtn.textContent = state.sortOrder === "oldest" ? "Oldest" : "Newest";
      renderList();
    };
  }

  const closeMenu = () => {
    state.contextChatId = null;
    menuEl.hidden = true;
  };

  const sortChats = (items) => {
    const copy = items.slice();
    copy.sort((a, b) => {
      const ta = String(a.updated_at || a.created_at || "");
      const tb = String(b.updated_at || b.created_at || "");
      const cmp = ta.localeCompare(tb);
      return state.sortOrder === "oldest" ? cmp : -cmp;
    });
    return copy;
  };

  const renderList = () => {
    listEl.innerHTML = "";
    const query = (state.searchQuery || "").trim().toLowerCase();
    const filtered = query
      ? chats.filter((c) => String(c.title || "").toLowerCase().includes(query))
      : chats;

    if (filtered.length === 0) {
      const empty = document.createElement("div");
      empty.className = "pi-chats-empty";
      empty.textContent = query ? "No matching chats." : "No saved chats yet.";
      listEl.appendChild(empty);
      return;
    }

    const pinnedChats = sortChats(filtered.filter((c) => Boolean(c.pinned)));
    const recentChats = sortChats(filtered.filter((c) => !c.pinned));

    const sections = [];
    if (pinnedChats.length > 0) {
      sections.push({ key: "Pinned", label: "Pinned", items: pinnedChats });
      if (recentChats.length > 0) {
        sections.push({ key: "Chats", label: "Chats", items: recentChats });
      }
    } else if (recentChats.length > 0) {
      sections.push({ key: "Chats", label: "Chats", items: recentChats });
    }

    for (const section of sections) {
      const isCollapsed = Boolean(state.collapsed && state.collapsed[section.key]);
      const heading = document.createElement("button");
      heading.type = "button";
      heading.className = "pi-section-toggle";
      heading.setAttribute("aria-expanded", isCollapsed ? "false" : "true");

      const chevron = document.createElement("span");
      chevron.className = "pi-section-chevron";
      chevron.innerHTML = CHEVRON_SVG;
      heading.appendChild(chevron);

      const labelSpan = document.createElement("span");
      labelSpan.textContent = section.label;
      heading.appendChild(labelSpan);

      heading.onclick = () => {
        state.collapsed[section.key] = !isCollapsed;
        renderList();
      };
      listEl.appendChild(heading);

      if (isCollapsed) continue;

      for (const chat of section.items) {
      if (state.renamingId === chat.id) {
        const wrap = document.createElement("div");
        wrap.className = "pi-rename-wrap";
        const input = document.createElement("input");
        input.type = "text";
        input.className = "pi-rename-input";
        input.value = chat.title || "";
        input.setAttribute("aria-label", "Rename chat");

        const commitRename = () => {
          const next = input.value.trim();
          state.renamingId = null;
          if (next && next !== chat.title) {
            setTriggerValue("action", { type: "rename", id: chat.id, title: next });
          } else {
            renderList();
          }
        };

        input.onkeydown = (e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            commitRename();
          } else if (e.key === "Escape") {
            e.preventDefault();
            state.renamingId = null;
            renderList();
          }
        };
        input.onblur = () => commitRename();

        wrap.appendChild(input);
        listEl.appendChild(wrap);
        setTimeout(() => {
          input.focus();
          input.select();
        }, 0);
        continue;
      }

      const row = document.createElement("button");
      row.type = "button";
      row.className = "pi-chat-row" + (chat.id === activeId ? " is-active" : "");
      row.title = chat.title || "Untitled chat";
      row.setAttribute("role", "listitem");

      const dotSpan = document.createElement("span");
      dotSpan.className = "pi-chat-dot";
      dotSpan.setAttribute("aria-hidden", "true");
      row.appendChild(dotSpan);

      const titleSpan = document.createElement("span");
      titleSpan.className = "pi-chat-title";
      titleSpan.textContent = chat.title || "Untitled chat";
      row.appendChild(titleSpan);

      if (chat.pinned) {
        const pinSpan = document.createElement("span");
        pinSpan.className = "pi-pin-badge";
        pinSpan.innerHTML = PIN_SVG;
        pinSpan.title = "Pinned";
        row.appendChild(pinSpan);
      }

      row.onclick = () => {
        closeMenu();
        state.confirmDeleteId = null;
        setTriggerValue("action", { type: "select", id: chat.id });
      };

      row.oncontextmenu = (e) => {
        e.preventDefault();
        e.stopPropagation();
        state.contextChatId = chat.id;
        pinLabel.textContent = chat.pinned ? "Unpin" : "Pin";
        menuEl.hidden = false;
        const menuW = 165;
        const menuH = 120;
        const x = Math.min(e.clientX, window.innerWidth - menuW - 8);
        const y = Math.min(e.clientY, window.innerHeight - menuH - 8);
        menuEl.style.left = `${Math.max(8, x)}px`;
        menuEl.style.top = `${Math.max(8, y)}px`;
      };

      listEl.appendChild(row);

      if (state.confirmDeleteId === chat.id) {
        const bar = document.createElement("div");
        bar.className = "pi-confirm-bar";
        const msg = document.createElement("span");
        msg.textContent = "Delete chat?";
        const actions = document.createElement("div");
        actions.className = "pi-confirm-actions";

        const yesBtn = document.createElement("button");
        yesBtn.type = "button";
        yesBtn.className = "pi-confirm-btn pi-confirm-yes";
        yesBtn.textContent = "Confirm";
        yesBtn.onclick = () => {
          state.confirmDeleteId = null;
          setTriggerValue("action", { type: "delete", id: chat.id });
        };

        const noBtn = document.createElement("button");
        noBtn.type = "button";
        noBtn.className = "pi-confirm-btn pi-confirm-no";
        noBtn.textContent = "Cancel";
        noBtn.onclick = () => {
          state.confirmDeleteId = null;
          renderList();
        };

        actions.appendChild(yesBtn);
        actions.appendChild(noBtn);
        bar.appendChild(msg);
        bar.appendChild(actions);
        listEl.appendChild(bar);
      }
      }
    }
  };

  pinBtn.onclick = () => {
    const targetId = state.contextChatId;
    closeMenu();
    if (targetId) {
      setTriggerValue("action", { type: "toggle_pin", id: targetId });
    }
  };

  renameBtn.onclick = () => {
    const targetId = state.contextChatId;
    closeMenu();
    if (targetId) {
      state.confirmDeleteId = null;
      state.renamingId = targetId;
      renderList();
    }
  };

  deleteBtn.onclick = () => {
    const targetId = state.contextChatId;
    closeMenu();
    if (targetId) {
      state.renamingId = null;
      state.confirmDeleteId = targetId;
      renderList();
    }
  };

  if (state.outsideHandler) {
    document.removeEventListener("click", state.outsideHandler);
  }
  state.outsideHandler = (e) => {
    if (menuEl.hidden) return;
    const path = e.composedPath ? e.composedPath() : [];
    if (!path.includes(menuEl)) {
      closeMenu();
    }
  };
  document.addEventListener("click", state.outsideHandler);

  if (state.keyHandler) {
    document.removeEventListener("keydown", state.keyHandler);
  }
  state.keyHandler = (e) => {
    if (e.key === "Escape" && !menuEl.hidden) {
      closeMenu();
    }
  };
  document.addEventListener("keydown", state.keyHandler);

  renderList();

  return () => {
    const current = instances.get(parentElement);
    if (!current) return;
    if (current.outsideHandler) {
      document.removeEventListener("click", current.outsideHandler);
      current.outsideHandler = null;
    }
    if (current.keyHandler) {
      document.removeEventListener("keydown", current.keyHandler);
      current.keyHandler = null;
    }
  };
}
"""

_SIDEBAR_CHATS_COMPONENT = st.components.v2.component(
    "piai_sidebar_chats",
    html=_CHATS_HTML,
    css=_CHATS_CSS,
    js=_CHATS_JS,
    isolate_styles=True,
)


def render_sidebar_chats(
    chats: list[dict[str, object]],
    *,
    active_id: str | None = None,
    key: str = "sidebar_chat_list",
) -> dict[str, str] | None:
    """Render Claude-style borderless sidebar chats and return any triggered action dict."""
    items = [
        {
            "id": str(c.get("id") or ""),
            "title": str(c.get("title") or "Untitled chat"),
            "pinned": bool(c.get("pinned", False)),
            "updated_at": str(c.get("updated_at") or ""),
            "created_at": str(c.get("created_at") or ""),
        }
        for c in chats
        if str(c.get("id") or "").strip()
    ]
    result = _SIDEBAR_CHATS_COMPONENT(
        key=key,
        data={"chats": items, "activeId": active_id},
        on_action_change=lambda: None,
    )
    action = getattr(result, "action", None)
    if isinstance(action, dict) and action.get("type") and action.get("id"):
        return {str(k): str(v) for k, v in action.items()}
    return None
