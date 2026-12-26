"""Site-wide reactive dot-grid canvas background (plain JS/CSS via CCv2, no React).

- Mounts a single fixed canvas behind all Streamlit content (`pointer-events: none`).
- Survives Streamlit reruns without stacking canvases or event listeners.
- Reads live CSS custom properties (`--border`, `--accent`, `--muted`) and updates
  automatically when the theme changes.
- Respects `prefers-reduced-motion: reduce` (renders a static grid with no rAF loop).
"""

from __future__ import annotations

import streamlit as st

_DOT_GRID_HTML = '<div id="piai-dot-grid-anchor" aria-hidden="true"></div>'

_DOT_GRID_CSS = """\
:host {
  display: block;
  height: 0 !important;
  overflow: hidden;
  pointer-events: none;
}
"""

_DOT_GRID_JS = """\
const CANVAS_ID = "piai-dot-grid-canvas";

function parseColorToRgb(raw, fallback) {
  const value = (raw || "").trim();
  if (!value) return fallback;
  if (value.startsWith("#")) {
    let hex = value.slice(1);
    if (hex.length === 3) {
      hex = hex.split("").map((c) => c + c).join("");
    }
    if (hex.length === 6) {
      const n = parseInt(hex, 16);
      if (!Number.isNaN(n)) {
        return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
      }
    }
  }
  const m = value.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/i);
  if (m) {
    return [Number(m[1]), Number(m[2]), Number(m[3])];
  }
  return fallback;
}

function readThemePalette() {
  const styles = getComputedStyle(document.documentElement);
  const baseRgb = parseColorToRgb(styles.getPropertyValue("--border"), [90, 86, 120]);
  const accentRgb = parseColorToRgb(styles.getPropertyValue("--accent"), [185, 167, 247]);
  return { baseRgb, accentRgb };
}

function ensureController() {
  if (window.__piaiDotGrid && window.__piaiDotGrid.canvas && document.body.contains(window.__piaiDotGrid.canvas)) {
    return window.__piaiDotGrid;
  }

  // Remove any stale canvas if present
  const stale = document.getElementById(CANVAS_ID);
  if (stale && stale.parentNode) {
    stale.parentNode.removeChild(stale);
  }

  const canvas = document.createElement("canvas");
  canvas.id = CANVAS_ID;
  canvas.setAttribute("aria-hidden", "true");
  Object.assign(canvas.style, {
    position: "fixed",
    inset: "0",
    width: "100vw",
    height: "100vh",
    pointerEvents: "none",
    zIndex: "-1",
    display: "block",
  });
  document.body.prepend(canvas);

  const ctx = canvas.getContext("2d");
  const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  const schemeQuery = window.matchMedia("(prefers-color-scheme: dark)");

  const ctrl = {
    canvas,
    ctx,
    width: 0,
    height: 0,
    dpr: 1,
    gap: 28,
    baseRadius: 1.3,
    activeRadius: 2.8,
    proximity: 130,
    mouseX: -9999,
    mouseY: -9999,
    rafId: null,
    palette: readThemePalette(),
    reducedMotion: motionQuery.matches,
  };

  const resize = () => {
    ctrl.dpr = Math.min(window.devicePixelRatio || 1, 2);
    ctrl.width = window.innerWidth;
    ctrl.height = window.innerHeight;
    canvas.width = Math.floor(ctrl.width * ctrl.dpr);
    canvas.height = Math.floor(ctrl.height * ctrl.dpr);
    if (ctx) {
      ctx.setTransform(ctrl.dpr, 0, 0, ctrl.dpr, 0, 0);
    }
    drawOnce();
  };

  const drawOnce = () => {
    if (!ctx) return;
    ctx.clearRect(0, 0, ctrl.width, ctrl.height);
    const { baseRgb, accentRgb } = ctrl.palette;
    const gap = ctrl.gap;
    const prox = ctrl.proximity;
    const proxSq = prox * prox;
    const mx = ctrl.reducedMotion ? -9999 : ctrl.mouseX;
    const my = ctrl.reducedMotion ? -9999 : ctrl.mouseY;

    const offsetX = (ctrl.width % gap) / 2;
    const offsetY = (ctrl.height % gap) / 2;

    for (let y = offsetY; y <= ctrl.height; y += gap) {
      for (let x = offsetX; x <= ctrl.width; x += gap) {
        const dx = x - mx;
        const dy = y - my;
        const distSq = dx * dx + dy * dy;

        if (distSq < proxSq) {
          const t = 1 - Math.sqrt(distSq) / prox;
          const ease = t * t;
          const r = ctrl.baseRadius + (ctrl.activeRadius - ctrl.baseRadius) * ease;
          const cr = Math.round(baseRgb[0] + (accentRgb[0] - baseRgb[0]) * ease);
          const cg = Math.round(baseRgb[1] + (accentRgb[1] - baseRgb[1]) * ease);
          const cb = Math.round(baseRgb[2] + (accentRgb[2] - baseRgb[2]) * ease);
          const alpha = 0.34 + 0.52 * ease;
          ctx.fillStyle = `rgba(${cr}, ${cg}, ${cb}, ${alpha.toFixed(3)})`;
          ctx.beginPath();
          ctx.arc(x, y, r, 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.fillStyle = `rgba(${baseRgb[0]}, ${baseRgb[1]}, ${baseRgb[2]}, 0.34)`;
          ctx.beginPath();
          ctx.arc(x, y, ctrl.baseRadius, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    }
  };

  const scheduleDraw = () => {
    if (ctrl.reducedMotion || ctrl.rafId !== null) return;
    ctrl.rafId = window.requestAnimationFrame(() => {
      ctrl.rafId = null;
      drawOnce();
    });
  };

  const refreshTheme = () => {
    ctrl.palette = readThemePalette();
    drawOnce();
  };

  const onMouseMove = (e) => {
    ctrl.mouseX = e.clientX;
    ctrl.mouseY = e.clientY;
    scheduleDraw();
  };

  const onMouseLeave = () => {
    ctrl.mouseX = -9999;
    ctrl.mouseY = -9999;
    scheduleDraw();
  };

  const onMotionChange = (e) => {
    ctrl.reducedMotion = e.matches;
    if (ctrl.reducedMotion && ctrl.rafId !== null) {
      window.cancelAnimationFrame(ctrl.rafId);
      ctrl.rafId = null;
    }
    drawOnce();
  };

  window.addEventListener("resize", resize, { passive: true });
  window.addEventListener("mousemove", onMouseMove, { passive: true });
  window.addEventListener("mouseleave", onMouseLeave, { passive: true });
  if (motionQuery.addEventListener) {
    motionQuery.addEventListener("change", onMotionChange);
  }
  if (schemeQuery.addEventListener) {
    schemeQuery.addEventListener("change", refreshTheme);
  }

  ctrl.refreshTheme = refreshTheme;
  resize();
  window.__piaiDotGrid = ctrl;
  return ctrl;
}

export default function (component) {
  const ctrl = ensureController();
  if (ctrl && typeof ctrl.refreshTheme === "function") {
    // Re-read theme variables after Streamlit applies updated <style> tags
    window.requestAnimationFrame(() => ctrl.refreshTheme());
  }
}
"""

_DOT_GRID_COMPONENT = st.components.v2.component(
    "piai_dot_grid_bg",
    html=_DOT_GRID_HTML,
    css=_DOT_GRID_CSS,
    js=_DOT_GRID_JS,
    isolate_styles=True,
)


def mount_dot_grid(theme_mode: str = "system") -> None:
    """Mount or refresh the singleton reactive dot-grid background for the active theme."""
    _DOT_GRID_COMPONENT(
        key="piai_dot_grid_bg",
        data={"themeMode": str(theme_mode or "system")},
    )
