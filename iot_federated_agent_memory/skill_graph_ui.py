"""TinCan Mesh OS: Aeonik Celadon & Ink Skill Graph Loop (#win-sgl) UI.

Exports:
- ``AEONIK_SGL_PALETTE``: Aeonik Celadon & Ink light + monochrome dark tokens.
- ``render_sgl_styles() -> str``: raw CSS (no ``<style>`` tags), strictly scoped
  to ``#win-sgl`` with separated light and ``html[data-theme="dark"]`` /
  ``body.tc-dark`` dark-mode rules.
- ``render_sgl_window_html() -> str``: standalone ``#win-sgl`` window markup
  with ``data-zen-window="true"``, single-line ``<!--TC_TITLEBAR {...}-->``,
  3-column Aeonik layout, 5-layer SVG edge stack, and ``#sglImportModal``.
- ``render_sgl_script() -> str``: raw JS (no ``<script>`` tags) implementing
  ``buildRoundedOrthogonalPath(points, radius = 12)``, 5-layer SVG halo/edge
  rendering, ``24px``-snapped drag & double-click waypoint rerouting, Focus-and-Ghost
  hover tracing, Wireless Portals, Command Island parser, and ``/api/sgl/*`` +
  ``/api/skills*`` wiring with deterministic seed fallback.
- ``render_sgl_html() -> str``: optional standalone HTML5 wrapper for isolated
  preview and browser testing.
"""

from __future__ import annotations

import json

from iot_federated_agent_memory.window_chrome import apply_window_chrome

AEONIK_SGL_PALETTE = {
    "bg": "#ecf1e6",
    "card": "#f4f8f0",
    "paper": "#ffffff",
    "ink": "#111111",
    "muted": "#525252",
    "faint": "#737373",
    "green": "#16a34a",
    "amber": "#d97706",
    "amber_text": "#b45309",
    "amber_bg": "#fffbeb",
    "danger": "#dc2626",
    "dark_bg": "#080808",
    "dark_card": "#0e0e0e",
    "dark_paper": "#151515",
    "dark_elevated": "#1a1a1a",
    "dark_term": "#000000",
    "dark_ink": "#f5f5f5",
    "dark_muted": "#a3a3a3",
    "dark_faint": "#737373",
    "dark_border": "#2e2e2e",
    "dark_halo": "#0e0e0e",
}

_SGL_TITLEBAR_SPEC = json.dumps(
    {
        "id": "win-sgl",
        "title": "TinCan Skill Graph Loop",
        "badge": "tincan.sgl/v1",
    }
)


def render_sgl_styles() -> str:
    """Return raw CSS (no <style> tags) strictly scoped to #win-sgl."""
    return r"""
    /* =====================================================================
       TinCan Skill Graph Loop (#win-sgl) — Aeonik Celadon & Ink
       ===================================================================== */
    #win-sgl {
      --sgl-bg: var(--tc-bg, #ecf1e6);
      --sgl-card: var(--tc-card, #f4f8f0);
      --sgl-paper: var(--tc-paper, #ffffff);
      --sgl-ink: var(--tc-ink, #111111);
      --sgl-muted: #525252;
      --sgl-faint: #737373;
      --sgl-green: #16a34a;
      --sgl-amber: #d97706;
      --sgl-amber-text: #b45309;
      --sgl-amber-bg: #fffbeb;
      --sgl-danger: #dc2626;
      --sgl-hair: 1px solid #111111;
      --sgl-hair-thick: 1.5px solid #111111;
      --sgl-hair-soft: 1px solid rgba(17, 17, 17, 0.16);
      --sgl-halo: #f4f8f0;
      --sgl-wire-ink: #111111;
      --sgl-btn-ink-bg: #111111;
      --sgl-btn-ink-fg: #ecf1e6;
      --sgl-cmd-bg: #ffffff;
      --sgl-cmd-fg: #111111;
      --sgl-dot-color: rgba(17, 17, 17, 0.24);
      --sgl-font: var(--tc-font, "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif);
      --sgl-mono: var(--tc-mono, "JetBrains Mono", ui-monospace, "SF Mono", Menlo, Consolas, monospace);
      --sgl-r-sm: 8px;
      --sgl-r-md: 12px;
      --sgl-r-lg: 16px;
      --sgl-r-shell: 24px;
      --sgl-r-pill: 9999px;
      font-family: var(--sgl-font);
      color: var(--sgl-ink);
    }

    #win-sgl.mesh-window.tc-sgl-host {
      border-radius: var(--sgl-r-shell) !important;
      background: var(--sgl-bg) !important;
      border: var(--sgl-hair-thick) !important;
    }

    #win-sgl.tc-sgl-host .tc-titlebar {
      min-height: 46px;
      background: var(--sgl-bg) !important;
      border-bottom: var(--sgl-hair) !important;
    }

    #win-sgl.tc-sgl-host .window-body,
    #win-sgl.tc-sgl-host.maximized .window-body,
    #win-sgl.tc-sgl-host.popout-fullscreen .window-body {
      padding: 0 !important;
      overflow: hidden !important;
      background: var(--sgl-bg) !important;
      color: var(--sgl-ink) !important;
      display: flex;
      flex-direction: column;
    }

    #win-sgl.tc-sgl-host .window-body {
      height: min(760px, calc(100vh - 140px));
    }

    body.tc-single #win-sgl.tc-sgl-host.popout-fullscreen .window-body {
      height: calc(100vh - 62px) !important;
      max-height: calc(100vh - 62px) !important;
    }

    body.tc-embed #win-sgl.tc-sgl-host.popout-fullscreen .window-body {
      height: 100vh !important;
      max-height: 100vh !important;
    }

    #win-sgl.tc-sgl-host .sgl-stage {
      height: 100% !important;
      min-height: 0 !important;
      flex: 1 1 auto;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      background: var(--sgl-bg);
      color: var(--sgl-ink);
      font-family: var(--sgl-font);
    }

    /* Internal Topbar */
    #win-sgl .sgl-topbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 10px 16px;
      min-height: 52px;
      flex: 0 0 auto;
      background: var(--sgl-bg);
      border-bottom: var(--sgl-hair);
      box-sizing: border-box;
    }

    #win-sgl .sgl-topbar-left {
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
      flex-wrap: wrap;
    }

    #win-sgl .sgl-topbar-title {
      font-size: 15px;
      font-weight: 600;
      letter-spacing: -0.01em;
      color: var(--sgl-ink);
      white-space: nowrap;
    }

    #win-sgl .sgl-topbar-sep {
      color: var(--sgl-faint);
      font-weight: 600;
    }

    #win-sgl .sgl-topbar-graph {
      font-family: var(--sgl-mono);
      font-size: 13px;
      font-weight: 600;
      color: var(--sgl-ink);
      white-space: nowrap;
    }

    #win-sgl .sgl-graph-select {
      height: 28px;
      padding: 0 10px;
      border-radius: var(--sgl-r-pill);
      border: var(--sgl-hair);
      background: var(--sgl-paper);
      color: var(--sgl-ink);
      font-family: var(--sgl-mono);
      font-size: 11px;
      font-weight: 500;
      cursor: pointer;
    }

    #win-sgl .sgl-merkle-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      height: 26px;
      padding: 0 11px;
      border-radius: var(--sgl-r-pill);
      background: var(--sgl-btn-ink-bg);
      color: var(--sgl-btn-ink-fg);
      border: var(--sgl-hair);
      font-family: var(--sgl-mono);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.04em;
      white-space: nowrap;
    }

    #win-sgl .sgl-dot {
      width: 6px;
      height: 6px;
      border-radius: var(--sgl-r-pill);
      display: inline-block;
      flex: 0 0 6px;
    }

    #win-sgl .sgl-dot--green {
      background: var(--sgl-green);
    }

    #win-sgl .sgl-dot--amber {
      background: var(--sgl-amber);
    }

    #win-sgl .sgl-topbar-actions {
      display: flex;
      align-items: center;
      gap: 8px;
      flex: 0 0 auto;
    }

    /* Shared Buttons */
    #win-sgl .sgl-btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      height: 32px;
      padding: 0 14px;
      border-radius: var(--sgl-r-pill);
      border: var(--sgl-hair);
      font-family: var(--sgl-mono);
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
      white-space: nowrap;
      transition: transform 90ms ease, opacity 120ms ease;
    }

    #win-sgl .sgl-btn:hover {
      opacity: 0.9;
    }

    #win-sgl .sgl-btn:active {
      transform: translateY(1px);
    }

    #win-sgl .sgl-btn:disabled {
      opacity: 0.45;
      cursor: not-allowed;
    }

    #win-sgl .sgl-btn--paper {
      background: var(--sgl-paper);
      color: var(--sgl-ink);
    }

    #win-sgl .sgl-btn--card {
      background: var(--sgl-card);
      color: var(--sgl-ink);
    }

    #win-sgl .sgl-btn--ink {
      background: var(--sgl-btn-ink-bg);
      color: var(--sgl-btn-ink-fg);
      border-color: var(--sgl-btn-ink-bg);
    }

    #win-sgl .sgl-btn--sm {
      height: 28px;
      padding: 0 11px;
      font-size: 10px;
    }

    /* 3-Column Main Layout */
    #win-sgl .sgl-main {
      display: flex;
      flex: 1 1 auto;
      min-height: 0;
      gap: 16px;
      padding: 16px;
      box-sizing: border-box;
      overflow: hidden;
    }

    #win-sgl .sgl-card {
      background: var(--sgl-card);
      border: var(--sgl-hair);
      border-radius: var(--sgl-r-lg);
      padding: 12px;
      box-sizing: border-box;
    }

    #win-sgl .sgl-card--paper {
      background: var(--sgl-paper);
      border: var(--sgl-hair-thick);
    }

    #win-sgl .sgl-card-head {
      font-family: var(--sgl-mono);
      font-size: 10px;
      font-weight: 700;
      letter-spacing: 0.08em;
      color: var(--sgl-muted);
      text-transform: uppercase;
    }

    /* Left Rail */
    #win-sgl .sgl-left-rail {
      width: 244px;
      flex: 0 0 244px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      min-height: 0;
    }

    #win-sgl .sgl-palette-card {
      flex: 1 1 auto;
      min-height: 0;
      display: flex;
      flex-direction: column;
      gap: 9px;
      overflow: hidden;
    }

    #win-sgl .sgl-search-input,
    #win-sgl .sgl-input,
    #win-sgl .sgl-textarea {
      width: 100%;
      box-sizing: border-box;
      background: var(--sgl-paper);
      color: var(--sgl-ink);
      border: var(--sgl-hair);
      border-radius: var(--sgl-r-sm);
      padding: 7px 10px;
      font-family: var(--sgl-mono);
      font-size: 11px;
      outline: none;
    }

    #win-sgl .sgl-search-input::placeholder,
    #win-sgl .sgl-input::placeholder,
    #win-sgl .sgl-textarea::placeholder {
      color: var(--sgl-faint);
    }

    #win-sgl .sgl-skill-list {
      flex: 1 1 auto;
      min-height: 0;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 7px;
      padding-right: 2px;
    }

    #win-sgl .sgl-skill-card {
      background: var(--sgl-paper);
      border: var(--sgl-hair);
      border-radius: var(--sgl-r-md);
      padding: 8px 10px;
      display: flex;
      flex-direction: column;
      gap: 3px;
      cursor: pointer;
      text-align: left;
      transition: transform 90ms ease;
    }

    #win-sgl .sgl-skill-card:hover {
      transform: translateY(-1px);
    }

    #win-sgl .sgl-skill-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
    }

    #win-sgl .sgl-skill-name {
      font-size: 12px;
      font-weight: 700;
      color: var(--sgl-ink);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    #win-sgl .sgl-skill-desc {
      font-family: var(--sgl-mono);
      font-size: 9.5px;
      color: var(--sgl-muted);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    #win-sgl .sgl-risk-badge {
      display: inline-flex;
      align-items: center;
      height: 18px;
      padding: 0 7px;
      border-radius: var(--sgl-r-pill);
      font-family: var(--sgl-mono);
      font-size: 8.5px;
      font-weight: 700;
      letter-spacing: 0.04em;
      flex: 0 0 auto;
    }

    #win-sgl .sgl-risk-badge--safe {
      background: var(--sgl-green);
      color: #ffffff;
    }

    #win-sgl .sgl-risk-badge--review {
      background: var(--sgl-amber);
      color: #ffffff;
    }

    #win-sgl .sgl-risk-badge--gated {
      background: var(--sgl-btn-ink-bg);
      color: var(--sgl-btn-ink-fg);
    }

    #win-sgl .sgl-section-label {
      font-family: var(--sgl-mono);
      font-size: 9.5px;
      font-weight: 700;
      letter-spacing: 0.08em;
      color: var(--sgl-muted);
      margin-top: 2px;
    }

    #win-sgl .sgl-ctrl-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 6px;
    }

    #win-sgl .sgl-ctrl-pill {
      height: 28px;
      border-radius: var(--sgl-r-pill);
      border: var(--sgl-hair);
      background: var(--sgl-bg);
      color: var(--sgl-ink);
      font-family: var(--sgl-mono);
      font-size: 10px;
      font-weight: 600;
      cursor: pointer;
    }

    #win-sgl .sgl-ctrl-pill--ink {
      background: var(--sgl-btn-ink-bg);
      color: var(--sgl-btn-ink-fg);
      border-color: var(--sgl-btn-ink-bg);
    }

    #win-sgl .sgl-import-btn {
      width: 100%;
      height: 32px;
      border-radius: var(--sgl-r-pill);
      border: var(--sgl-hair-thick);
      background: var(--sgl-paper);
      color: var(--sgl-ink);
      font-family: var(--sgl-mono);
      font-size: 10.5px;
      font-weight: 700;
      cursor: pointer;
    }

    /* Blast Radius & Budget Card */
    #win-sgl .sgl-blast-card {
      flex: 0 0 auto;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }

    #win-sgl .sgl-kv-list {
      display: flex;
      flex-direction: column;
      gap: 5px;
      font-family: var(--sgl-mono);
      font-size: 11px;
    }

    #win-sgl .sgl-kv-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }

    #win-sgl .sgl-kv-key {
      color: var(--sgl-muted);
    }

    #win-sgl .sgl-kv-val {
      font-weight: 700;
      color: var(--sgl-ink);
    }

    #win-sgl .sgl-val--green {
      color: var(--sgl-green);
    }

    #win-sgl .sgl-val--amber {
      color: var(--sgl-amber-text);
    }

    #win-sgl .sgl-budget-track {
      width: 100%;
      height: 8px;
      border-radius: var(--sgl-r-pill);
      background: var(--sgl-bg);
      border: var(--sgl-hair);
      overflow: hidden;
      margin-top: 2px;
    }

    #win-sgl .sgl-budget-fill {
      height: 100%;
      background: var(--sgl-btn-ink-bg);
      border-radius: var(--sgl-r-pill);
      transition: width 180ms ease;
    }

    /* Center Pane */
    #win-sgl .sgl-center-pane {
      flex: 1 1 auto;
      min-width: 0;
      min-height: 0;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }

    #win-sgl .sgl-telemetry {
      height: 44px;
      flex: 0 0 44px;
      background: var(--sgl-card);
      border: var(--sgl-hair);
      border-radius: var(--sgl-r-lg);
      padding: 0 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      font-family: var(--sgl-mono);
      font-size: 10.5px;
      box-sizing: border-box;
    }

    #win-sgl .sgl-tel-item {
      color: var(--sgl-muted);
      font-weight: 600;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    #win-sgl .sgl-loop-guard-pill {
      display: inline-flex;
      align-items: center;
      height: 24px;
      padding: 0 12px;
      border-radius: var(--sgl-r-pill);
      background: var(--sgl-btn-ink-bg);
      color: var(--sgl-btn-ink-fg);
      font-family: var(--sgl-mono);
      font-size: 9.5px;
      font-weight: 700;
      letter-spacing: 0.04em;
      white-space: nowrap;
    }

    /* DotGridCanvas */
    #win-sgl .sgl-canvas {
      position: relative;
      flex: 1 1 auto;
      min-height: 240px;
      background-color: var(--sgl-card);
      background-image: radial-gradient(var(--sgl-dot-color) 1px, transparent 1px);
      background-size: 24px 24px;
      border: var(--sgl-hair);
      border-radius: var(--sgl-r-lg);
      overflow: hidden;
      user-select: none;
    }

    #win-sgl .sgl-viewport {
      position: absolute;
      inset: 0;
      transform-origin: 0 0;
    }

    #win-sgl .sgl-edges-svg {
      position: absolute;
      top: 0;
      left: 0;
      width: 1600px;
      height: 1200px;
      overflow: visible;
      pointer-events: none;
    }

    #win-sgl .sgl-edge-halo {
      fill: none;
      stroke: var(--sgl-halo);
      stroke-width: 6;
      stroke-linecap: round;
      stroke-linejoin: round;
      pointer-events: none;
    }

    #win-sgl .sgl-edge-wire {
      fill: none;
      stroke: var(--sgl-wire-ink);
      stroke-width: 1.5;
      stroke-linecap: round;
      stroke-linejoin: round;
      transition: opacity 120ms ease, stroke-width 120ms ease;
    }

    #win-sgl .sgl-edge-wire--data {
      stroke: var(--sgl-wire-ink);
      stroke-width: 1.75;
    }

    #win-sgl .sgl-edge-wire--cache {
      stroke: var(--sgl-green);
      stroke-width: 2;
    }

    #win-sgl .sgl-edge-wire--repair {
      stroke: var(--sgl-amber);
      stroke-width: 2.25;
      stroke-dasharray: 6 4;
    }

    #win-sgl .sgl-edge-wire--hitl {
      stroke: var(--sgl-wire-ink);
      stroke-width: 1.75;
      stroke-dasharray: 2 4;
    }

    #win-sgl .sgl-edge-wire.sgl-is-selected {
      stroke-width: 2.75;
    }

    #win-sgl .sgl-edge-wire.sgl-is-provenance {
      stroke: var(--sgl-wire-ink);
      stroke-width: 2.5;
      opacity: 1;
    }

    #win-sgl .sgl-edge-wire.sgl-is-blast {
      stroke: var(--sgl-amber);
      stroke-width: 2.5;
      opacity: 1;
    }

    #win-sgl .sgl-edge-wire.sgl-is-ghosted,
    #win-sgl .sgl-edge-halo.sgl-is-ghosted,
    #win-sgl .sgl-edge-active.sgl-is-ghosted,
    #win-sgl .sgl-edge-label.sgl-is-ghosted {
      opacity: 0.14;
    }

    #win-sgl .sgl-edge-active {
      fill: none;
      stroke: var(--sgl-wire-ink);
      stroke-width: 2.25;
      stroke-dasharray: 8 6;
      stroke-linecap: round;
      animation: sglEdgePulse 0.85s linear infinite;
      pointer-events: none;
    }

    #win-sgl .sgl-edge-active--repair {
      stroke: var(--sgl-amber);
    }

    #win-sgl .sgl-edge-active--cache {
      stroke: var(--sgl-green);
    }

    @keyframes sglEdgePulse {
      from {
        stroke-dashoffset: 28;
      }
      to {
        stroke-dashoffset: 0;
      }
    }

    #win-sgl .sgl-edge-hit {
      fill: none;
      stroke: transparent;
      stroke-width: 14;
      pointer-events: stroke;
      cursor: pointer;
    }

    #win-sgl .sgl-edge-pill-rect {
      fill: var(--sgl-paper);
      stroke: var(--sgl-wire-ink);
      stroke-width: 1;
    }

    #win-sgl .sgl-edge-pill-rect--repair {
      fill: var(--sgl-amber-bg);
      stroke: var(--sgl-amber);
    }

    #win-sgl .sgl-edge-pill-rect--cache {
      fill: var(--sgl-paper);
      stroke: var(--sgl-green);
    }

    #win-sgl .sgl-edge-pill-text {
      fill: var(--sgl-ink);
      font-family: var(--sgl-mono);
      font-size: 9px;
      font-weight: 700;
      text-anchor: middle;
      dominant-baseline: central;
      pointer-events: none;
    }

    #win-sgl .sgl-edge-pill-text--repair {
      fill: var(--sgl-amber-text);
    }

    #win-sgl .sgl-edge-pill-text--cache {
      fill: var(--sgl-green);
    }

    #win-sgl .sgl-wp-handle {
      fill: var(--sgl-paper);
      stroke: var(--sgl-amber);
      stroke-width: 2;
      cursor: grab;
      pointer-events: all;
    }

    /* Nodes Layer */
    #win-sgl .sgl-nodes-layer,
    #win-sgl .sgl-portals-layer {
      position: absolute;
      inset: 0;
      pointer-events: none;
    }

    #win-sgl .sgl-node {
      position: absolute;
      box-sizing: border-box;
      background: var(--sgl-paper);
      border: 1.5px solid var(--sgl-ink);
      border-radius: var(--sgl-r-lg);
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 8px;
      pointer-events: auto;
      cursor: grab;
      transition: opacity 120ms ease, box-shadow 120ms ease;
    }

    #win-sgl .sgl-node:active {
      cursor: grabbing;
    }

    #win-sgl .sgl-node--cache {
      border: 2px solid var(--sgl-green);
    }

    #win-sgl .sgl-node--verify-fail {
      border: 2px solid var(--sgl-amber);
    }

    #win-sgl .sgl-node--repair {
      background: var(--sgl-amber-bg);
      border: 2px solid var(--sgl-amber);
    }

    #win-sgl .sgl-node--hitl {
      border: 2.5px solid var(--sgl-ink);
    }

    #win-sgl .sgl-node.sgl-node--selected {
      box-shadow: 0 0 0 2px var(--sgl-ink);
    }

    #win-sgl .sgl-node.sgl-is-ghosted {
      opacity: 0.14;
    }

    #win-sgl .sgl-node.sgl-is-provenance {
      box-shadow: 0 0 0 2px var(--sgl-wire-ink);
    }

    #win-sgl .sgl-node.sgl-is-blast {
      box-shadow: 0 0 0 2px var(--sgl-amber);
    }

    #win-sgl .sgl-node-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
    }

    #win-sgl .sgl-node-kind {
      display: inline-flex;
      align-items: center;
      height: 20px;
      padding: 0 9px;
      border-radius: var(--sgl-r-pill);
      font-family: var(--sgl-mono);
      font-size: 9px;
      font-weight: 700;
      letter-spacing: 0.04em;
      border: var(--sgl-hair);
      background: var(--sgl-bg);
      color: var(--sgl-ink);
    }

    #win-sgl .sgl-node-kind--ink {
      background: var(--sgl-btn-ink-bg);
      color: var(--sgl-btn-ink-fg);
      border-color: var(--sgl-btn-ink-bg);
    }

    #win-sgl .sgl-node-kind--amber {
      background: var(--sgl-amber);
      color: #ffffff;
      border-color: var(--sgl-amber);
    }

    #win-sgl .sgl-node-status {
      display: inline-flex;
      align-items: center;
      height: 20px;
      padding: 0 9px;
      border-radius: var(--sgl-r-pill);
      font-family: var(--sgl-mono);
      font-size: 9px;
      font-weight: 700;
    }

    #win-sgl .sgl-node-status--green {
      background: var(--sgl-green);
      color: #ffffff;
    }

    #win-sgl .sgl-node-status--amber {
      background: var(--sgl-amber);
      color: #ffffff;
    }

    #win-sgl .sgl-node-status--muted {
      background: var(--sgl-bg);
      color: var(--sgl-ink);
      border: var(--sgl-hair);
    }

    #win-sgl .sgl-node-status--faint {
      font-family: var(--sgl-mono);
      font-size: 10px;
      font-weight: 600;
      color: var(--sgl-faint);
    }

    #win-sgl .sgl-node-status--amber-text {
      font-family: var(--sgl-mono);
      font-size: 10px;
      font-weight: 600;
      color: var(--sgl-amber-text);
    }

    #win-sgl .sgl-node-title {
      font-size: 14px;
      font-weight: 700;
      color: var(--sgl-ink);
      line-height: 1.2;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    #win-sgl .sgl-node-sub {
      font-family: var(--sgl-mono);
      font-size: 10px;
      color: var(--sgl-muted);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    /* Wireless Portals */
    #win-sgl .sgl-portal-pill {
      position: absolute;
      pointer-events: auto;
      height: 24px;
      padding: 0 11px;
      border-radius: var(--sgl-r-pill);
      border: var(--sgl-hair);
      font-family: var(--sgl-mono);
      font-size: 10px;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 4px;
      white-space: nowrap;
    }

    #win-sgl .sgl-portal-pill--emit {
      background: var(--sgl-paper);
      color: var(--sgl-ink);
    }

    #win-sgl .sgl-portal-pill--recv {
      background: var(--sgl-bg);
      color: var(--sgl-ink);
    }

    #win-sgl .sgl-portal-pill.sgl-is-ghosted {
      opacity: 0.14;
    }

    /* Zoom HUD & Bottom Edge Legend */
    #win-sgl .sgl-zoom-hud {
      position: absolute;
      top: 10px;
      right: 10px;
      z-index: 6;
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 3px;
      border-radius: var(--sgl-r-pill);
      background: var(--sgl-paper);
      border: var(--sgl-hair);
    }

    #win-sgl .sgl-zoom-btn {
      width: 22px;
      height: 22px;
      border-radius: var(--sgl-r-pill);
      border: none;
      background: transparent;
      color: var(--sgl-ink);
      font-family: var(--sgl-mono);
      font-size: 11px;
      font-weight: 700;
      cursor: pointer;
    }

    #win-sgl .sgl-edge-legend {
      position: absolute;
      left: 14px;
      right: 14px;
      bottom: 12px;
      z-index: 5;
      padding: 6px 12px;
      border-radius: var(--sgl-r-pill);
      background: var(--sgl-bg);
      border: var(--sgl-hair);
      font-family: var(--sgl-mono);
      font-size: 9.5px;
      font-weight: 600;
      color: var(--sgl-muted);
      letter-spacing: 0.04em;
      text-align: center;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
      pointer-events: none;
    }

    /* Command Island */
    #win-sgl .sgl-cmd-island {
      height: 58px;
      flex: 0 0 58px;
      background: var(--sgl-cmd-bg);
      color: var(--sgl-cmd-fg);
      border: var(--sgl-hair-thick);
      border-radius: var(--sgl-r-lg);
      padding: 0 12px;
      display: flex;
      align-items: center;
      gap: 8px;
      box-sizing: border-box;
    }

    #win-sgl .sgl-cmd-input {
      flex: 1 1 auto;
      min-width: 0;
      background: transparent;
      color: var(--sgl-cmd-fg);
      border: none;
      outline: none;
      font-family: var(--sgl-mono);
      font-size: 12px;
      font-weight: 500;
    }

    #win-sgl .sgl-error-banner {
      padding: 6px 12px;
      border-radius: var(--sgl-r-md);
      border: 1.5px solid var(--sgl-danger);
      background: var(--sgl-paper);
      color: var(--sgl-danger);
      font-family: var(--sgl-mono);
      font-size: 10.5px;
      font-weight: 600;
      flex: 0 0 auto;
    }

    #win-sgl .sgl-error-banner.hidden {
      display: none;
    }

    /* Right Inspector */
    #win-sgl .sgl-inspector {
      width: 280px;
      flex: 0 0 280px;
      background: var(--sgl-card);
      border: var(--sgl-hair);
      border-radius: var(--sgl-r-lg);
      padding: 12px;
      display: flex;
      flex-direction: column;
      gap: 10px;
      min-height: 0;
      overflow-y: auto;
      box-sizing: border-box;
    }

    #win-sgl .sgl-inspector.hidden {
      display: none;
    }

    #win-sgl .sgl-insp-topbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding-bottom: 8px;
      border-bottom: var(--sgl-hair);
    }

    #win-sgl .sgl-insp-close {
      width: 24px;
      height: 24px;
      border-radius: var(--sgl-r-pill);
      border: var(--sgl-hair);
      background: var(--sgl-paper);
      color: var(--sgl-ink);
      font-size: 12px;
      line-height: 1;
      cursor: pointer;
    }

    #win-sgl .sgl-insp-head {
      display: flex;
      flex-direction: column;
      gap: 3px;
    }

    #win-sgl .sgl-insp-title {
      font-size: 16px;
      font-weight: 700;
      color: var(--sgl-ink);
    }

    #win-sgl .sgl-insp-sub {
      font-family: var(--sgl-mono);
      font-size: 10px;
      color: var(--sgl-muted);
    }

    #win-sgl .sgl-insp-card {
      background: var(--sgl-paper);
      border: var(--sgl-hair);
      border-radius: var(--sgl-r-md);
      padding: 10px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }

    #win-sgl .sgl-insp-card--thick {
      border: var(--sgl-hair-thick);
    }

    #win-sgl .sgl-insp-card--bg {
      background: var(--sgl-bg);
      margin-top: auto;
    }

    #win-sgl .sgl-insp-card-title {
      font-family: var(--sgl-mono);
      font-size: 9.5px;
      font-weight: 700;
      letter-spacing: 0.06em;
      color: var(--sgl-muted);
    }

    #win-sgl .sgl-insp-mono {
      font-family: var(--sgl-mono);
      font-size: 10.5px;
      color: var(--sgl-ink);
      word-break: break-all;
    }

    #win-sgl .sgl-insp-green {
      font-family: var(--sgl-mono);
      font-size: 10.5px;
      font-weight: 600;
      color: var(--sgl-green);
    }

    #win-sgl .sgl-insp-row {
      font-family: var(--sgl-mono);
      font-size: 10.5px;
      color: var(--sgl-ink);
    }

    #win-sgl .sgl-insp-body-txt {
      font-size: 12px;
      color: var(--sgl-muted);
      line-height: 1.4;
    }

    #win-sgl .sgl-insp-btn-row {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }

    #win-sgl .sgl-insp-savings {
      font-family: var(--sgl-mono);
      font-size: 13px;
      font-weight: 700;
      color: var(--sgl-green);
    }

    #win-sgl .sgl-insp-edge-ir {
      font-family: var(--sgl-mono);
      font-size: 10px;
      color: var(--sgl-muted);
      border-top: var(--sgl-hair-soft);
      padding-top: 6px;
      white-space: pre-wrap;
    }

    #win-sgl .sgl-insp-edge-ir.hidden {
      display: none;
    }

    /* Import Modal */
    #win-sgl .sgl-modal-backdrop {
      position: absolute;
      inset: 0;
      z-index: 40;
      background: rgba(17, 17, 17, 0.42);
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 16px;
    }

    #win-sgl .sgl-modal-backdrop.hidden {
      display: none;
    }

    #win-sgl .sgl-modal {
      width: 460px;
      max-width: 100%;
      background: var(--sgl-paper);
      color: var(--sgl-ink);
      border: var(--sgl-hair-thick);
      border-radius: var(--sgl-r-lg);
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      box-sizing: border-box;
    }

    #win-sgl .sgl-modal-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 4px;
    }

    #win-sgl .sgl-field-label {
      font-family: var(--sgl-mono);
      font-size: 10px;
      font-weight: 700;
      color: var(--sgl-muted);
    }

    #win-sgl .sgl-import-error {
      padding: 6px 10px;
      border-radius: var(--sgl-r-sm);
      border: 1px solid var(--sgl-danger);
      color: var(--sgl-danger);
      font-family: var(--sgl-mono);
      font-size: 10.5px;
    }

    #win-sgl .sgl-import-error.hidden {
      display: none;
    }

    #win-sgl .sgl-modal-foot {
      display: flex;
      align-items: center;
      justify-content: flex-end;
      gap: 8px;
      margin-top: 6px;
    }

    #win-sgl .sgl-palette-actions {
      display: flex;
      flex-direction: column;
      gap: 6px;
      margin-top: 4px;
    }

    #win-sgl .sgl-scan-btn {
      width: 100%;
      padding: 7px 10px;
      border-radius: var(--sgl-r-sm);
      border: 1.5px solid var(--sgl-ink);
      background: var(--sgl-ink);
      color: var(--sgl-paper);
      font-family: var(--sgl-mono);
      font-size: 10.5px;
      font-weight: 700;
      letter-spacing: 0.03em;
      cursor: pointer;
      text-align: center;
    }

    #win-sgl .sgl-scan-btn:hover {
      opacity: 0.9;
    }

    #win-sgl .sgl-modal--wide {
      width: 720px;
      max-height: 86%;
      overflow: hidden;
    }

    #win-sgl .sgl-scan-controls {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }

    #win-sgl .sgl-scan-controls .sgl-input {
      flex: 1 1 160px;
      min-width: 140px;
    }

    #win-sgl .sgl-scan-checks {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      font-family: var(--sgl-mono);
      font-size: 10.5px;
      color: var(--sgl-ink);
    }

    #win-sgl .sgl-scan-checks label {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      cursor: pointer;
    }

    #win-sgl .sgl-harness-pills {
      display: flex;
      flex-wrap: wrap;
      gap: 5px;
      max-height: 62px;
      overflow-y: auto;
      padding: 2px 0;
    }

    #win-sgl .sgl-harness-pill {
      padding: 3px 8px;
      border-radius: 999px;
      border: 1px solid var(--sgl-border);
      background: var(--sgl-card);
      color: var(--sgl-ink);
      font-family: var(--sgl-mono);
      font-size: 10px;
      font-weight: 600;
      cursor: pointer;
    }

    #win-sgl .sgl-harness-pill.active {
      background: var(--sgl-ink);
      color: var(--sgl-paper);
      border-color: var(--sgl-ink);
    }

    #win-sgl .sgl-scan-toolbar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
      font-family: var(--sgl-mono);
      font-size: 10.5px;
      color: var(--sgl-muted);
    }

    #win-sgl .sgl-scan-toolbar-btns {
      display: flex;
      align-items: center;
      gap: 6px;
    }

    #win-sgl .sgl-scan-list {
      flex: 1 1 auto;
      min-height: 180px;
      max-height: 320px;
      overflow-y: auto;
      border: 1px solid var(--sgl-border);
      border-radius: var(--sgl-r-sm);
      background: var(--sgl-bg);
      padding: 6px;
      display: flex;
      flex-direction: column;
      gap: 5px;
    }

    #win-sgl .sgl-scan-row {
      display: flex;
      align-items: flex-start;
      gap: 8px;
      padding: 7px 9px;
      border-radius: var(--sgl-r-sm);
      border: 1px solid var(--sgl-border);
      background: var(--sgl-paper);
      cursor: pointer;
    }

    #win-sgl .sgl-scan-row:hover {
      border-color: var(--sgl-ink);
    }

    #win-sgl .sgl-scan-row-body {
      flex: 1 1 auto;
      min-width: 0;
    }

    #win-sgl .sgl-scan-row-top {
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
    }

    #win-sgl .sgl-scan-row-name {
      font-family: var(--sgl-mono);
      font-size: 11.5px;
      font-weight: 700;
      color: var(--sgl-ink);
    }

    #win-sgl .sgl-scan-badge {
      padding: 1px 6px;
      border-radius: 999px;
      border: 1px solid var(--sgl-border);
      background: var(--sgl-card);
      color: var(--sgl-ink);
      font-family: var(--sgl-mono);
      font-size: 9.5px;
      font-weight: 600;
    }

    #win-sgl .sgl-scan-badge--space {
      background: rgba(22, 163, 74, 0.14);
      border-color: #16a34a;
      color: #15803d;
    }

    #win-sgl .sgl-scan-badge--warn {
      background: rgba(217, 119, 6, 0.14);
      border-color: #d97706;
      color: #b45309;
    }

    #win-sgl .sgl-scan-row-desc {
      font-size: 11px;
      color: var(--sgl-muted);
      margin-top: 2px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    #win-sgl .sgl-scan-row-path {
      font-family: var(--sgl-mono);
      font-size: 9.5px;
      color: var(--sgl-muted);
      margin-top: 2px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }

    #win-sgl .sgl-scan-success {
      padding: 6px 10px;
      border-radius: var(--sgl-r-sm);
      border: 1px solid #16a34a;
      color: #15803d;
      background: rgba(22, 163, 74, 0.10);
      font-family: var(--sgl-mono);
      font-size: 10.5px;
    }

    #win-sgl .sgl-scan-success.hidden {
      display: none;
    }

    /* Responsive Narrow Viewport */
    @media (max-width: 980px) {
      #win-sgl .sgl-main {
        flex-direction: column;
        overflow-y: auto;
      }
      #win-sgl .sgl-left-rail,
      #win-sgl .sgl-inspector {
        width: 100%;
        flex: 0 0 auto;
      }
      #win-sgl .sgl-canvas {
        min-height: 360px;
      }
    }

    /* =====================================================================
       Dark Mode Overrides (Monochrome B&W + Pitch-Black #000000 Command Bar)
       ===================================================================== */
    html[data-theme="dark"] #win-sgl,
    body.tc-dark #win-sgl {
      --sgl-bg: #080808;
      --sgl-card: #0e0e0e;
      --sgl-paper: #151515;
      --sgl-ink: #f5f5f5;
      --sgl-muted: #a3a3a3;
      --sgl-faint: #737373;
      --sgl-amber-bg: #1a1a1a;
      --sgl-amber-text: #d97706;
      --sgl-hair: 1px solid #2e2e2e;
      --sgl-hair-thick: 1.5px solid #ffffff;
      --sgl-hair-soft: 1px solid #2e2e2e;
      --sgl-halo: #0e0e0e;
      --sgl-wire-ink: #ffffff;
      --sgl-btn-ink-bg: #ffffff;
      --sgl-btn-ink-fg: #000000;
      --sgl-cmd-bg: #000000;
      --sgl-cmd-fg: #f5f5f5;
      --sgl-dot-color: rgba(255, 255, 255, 0.22);
    }

    html[data-theme="dark"] #win-sgl.mesh-window.tc-sgl-host,
    body.tc-dark #win-sgl.mesh-window.tc-sgl-host {
      background: #080808 !important;
      border-color: #2e2e2e !important;
    }

    html[data-theme="dark"] #win-sgl.tc-sgl-host .tc-titlebar,
    body.tc-dark #win-sgl.tc-sgl-host .tc-titlebar {
      background: #080808 !important;
      border-bottom-color: #2e2e2e !important;
    }

    html[data-theme="dark"] #win-sgl .sgl-canvas,
    body.tc-dark #win-sgl .sgl-canvas {
      background-color: #0e0e0e;
      background-image: radial-gradient(rgba(255, 255, 255, 0.22) 1px, transparent 1px);
      border-color: #2e2e2e;
    }

    html[data-theme="dark"] #win-sgl .sgl-node,
    body.tc-dark #win-sgl .sgl-node {
      background: #151515;
      border-color: #2e2e2e;
    }

    html[data-theme="dark"] #win-sgl .sgl-node--cache,
    body.tc-dark #win-sgl .sgl-node--cache {
      border: 2px solid var(--sgl-green);
      border-color: #16a34a;
    }

    html[data-theme="dark"] #win-sgl .sgl-node--verify-fail,
    body.tc-dark #win-sgl .sgl-node--verify-fail {
      border: 2px solid var(--sgl-amber);
      border-color: #d97706;
    }

    html[data-theme="dark"] #win-sgl .sgl-node--repair,
    body.tc-dark #win-sgl .sgl-node--repair {
      background: #1a1a1a;
      border-color: #d97706;
    }

    html[data-theme="dark"] #win-sgl .sgl-node--hitl,
    body.tc-dark #win-sgl .sgl-node--hitl,
    html[data-theme="dark"] #win-sgl .sgl-node.sgl-node--selected,
    body.tc-dark #win-sgl .sgl-node.sgl-node--selected {
      border-color: #ffffff;
    }

    html[data-theme="dark"] #win-sgl .sgl-cmd-island,
    body.tc-dark #win-sgl .sgl-cmd-island {
      background: #000000 !important;
      color: #f5f5f5 !important;
      border: 1.5px solid #ffffff !important;
    }

    html[data-theme="dark"] #win-sgl .sgl-cmd-input,
    body.tc-dark #win-sgl .sgl-cmd-input {
      background: transparent !important;
      background-color: transparent !important;
      color: #f5f5f5 !important;
      border-color: transparent !important;
    }

    html[data-theme="dark"] #win-sgl .sgl-error-banner,
    body.tc-dark #win-sgl .sgl-error-banner {
      background: #151515;
      color: #f87171;
      border-color: #dc2626;
    }

    html[data-theme="dark"] #win-sgl .sgl-edge-pill-rect,
    body.tc-dark #win-sgl .sgl-edge-pill-rect {
      fill: #151515;
      stroke: #ffffff;
    }

    html[data-theme="dark"] #win-sgl .sgl-edge-pill-rect--cache,
    body.tc-dark #win-sgl .sgl-edge-pill-rect--cache {
      fill: #151515;
      stroke: #16a34a;
    }

    html[data-theme="dark"] #win-sgl .sgl-edge-pill-rect--repair,
    body.tc-dark #win-sgl .sgl-edge-pill-rect--repair {
      fill: #1a1a1a;
      stroke: #d97706;
    }
    """


def render_sgl_window_html() -> str:
    """Return raw HTML markup for the standalone #win-sgl Mesh OS window."""
    return f"""
    <div id="win-sgl" class="mesh-window w-[1240px] max-w-full hidden tc-sgl-host" data-zen-window="true" data-window-id="win-sgl" style="top: 52px; left: 64px; z-index: 39;">
      <!--TC_TITLEBAR {_SGL_TITLEBAR_SPEC}-->
      <div class="window-body sgl-body aeonik-scope" data-sgl-root="true">
        <div class="sgl-stage">
          <div class="sgl-topbar">
            <div class="sgl-topbar-left">
              <span class="sgl-topbar-title">TinCan Skill Graph Loop</span>
              <span class="sgl-topbar-sep">·</span>
              <span id="sglGraphTitle" class="sgl-topbar-graph">loop:talk-feature-ship</span>
              <select id="sglGraphSelect" class="sgl-graph-select" aria-label="Select Skill Graph">
                <option value="loop:talk-feature-ship">loop:talk-feature-ship</option>
              </select>
              <span id="sglMerklePill" class="sgl-merkle-pill">
                <span id="sglMerkleDot" class="sgl-dot sgl-dot--green"></span>
                <span id="sglMerklePillText">MERKLE SYNCED</span>
              </span>
            </div>
            <div class="sgl-topbar-actions">
              <button type="button" id="sglPlanBtn" class="sgl-btn sgl-btn--paper" data-sgl-action="plan">Plan Dry-Run</button>
              <button type="button" id="sglRunBtn" class="sgl-btn sgl-btn--ink" data-sgl-action="run">&#x25B6; Run Loop</button>
            </div>
          </div>

          <div class="sgl-main">
            <aside id="sglLeftRail" class="sgl-left-rail">
              <section id="sglPaletteCard" class="sgl-card sgl-palette-card">
                <div class="sgl-card-head">SKILLS PALETTE (TOFU)</div>
                <input id="sglSkillSearch" type="search" class="sgl-search-input" placeholder="Filter SKILL.md or skills.sh..." aria-label="Filter skills">
                <div id="sglSkillList" class="sgl-skill-list"></div>
                <div class="sgl-section-label">CONTROL NODES</div>
                <div class="sgl-ctrl-grid">
                  <button type="button" id="sglAddVerifyBtn" class="sgl-ctrl-pill" data-sgl-action="add-control" data-kind="verify">+ Verify</button>
                  <button type="button" id="sglAddRepairBtn" class="sgl-ctrl-pill" data-sgl-action="add-control" data-kind="repair">+ Repair</button>
                  <button type="button" id="sglAddHitlBtn" class="sgl-ctrl-pill sgl-ctrl-pill--ink" data-sgl-action="add-control" data-kind="hitl_gate">+ HITL Gate</button>
                  <button type="button" id="sglAddFanInBtn" class="sgl-ctrl-pill" data-sgl-action="add-control" data-kind="fan_in">+ Fan-In</button>
                </div>
                <div class="sgl-palette-actions">
                  <button type="button" id="sglScanDriveBtn" class="sgl-scan-btn" data-sgl-action="open-scan">&#x2315; Scan Hard Drive (All Harnesses)</button>
                  <button type="button" id="sglOpenImportBtn" class="sgl-import-btn" data-sgl-action="open-import">+ Import SKILL.md / skills.sh</button>
                </div>
              </section>

              <section id="sglBlastCard" class="sgl-card sgl-card--paper sgl-blast-card">
                <div class="sgl-card-head">BLAST RADIUS &amp; BUDGET</div>
                <div class="sgl-kv-list">
                  <div class="sgl-kv-row"><span class="sgl-kv-key">Dirty Nodes:</span><span id="sglBlastDirty" class="sgl-kv-val">3 / 3 (GATED)</span></div>
                  <div class="sgl-kv-row"><span class="sgl-kv-key">Cache Hits:</span><span id="sglBlastCache" class="sgl-kv-val sgl-val--green">2 ($0.00)</span></div>
                  <div class="sgl-kv-row"><span class="sgl-kv-key">Est. Spend:</span><span id="sglBlastSpend" class="sgl-kv-val">4.2 $TINCAN</span></div>
                  <div class="sgl-kv-row"><span class="sgl-kv-key">Budget Cap:</span><span id="sglBlastCap" class="sgl-kv-val">25.0 $TINCAN</span></div>
                </div>
                <div class="sgl-budget-track">
                  <div id="sglBudgetBarFill" class="sgl-budget-fill" style="width: 17%;"></div>
                </div>
              </section>
            </aside>

            <section id="sglCenterPane" class="sgl-center-pane">
              <div id="sglTelemetryStrip" class="sgl-telemetry">
                <span id="sglSchemaTag" class="sgl-tel-item">SCHEMA: tincan.sgl/v1</span>
                <span id="sglMerkleRootTag" class="sgl-tel-item">MERKLE ROOT: #9f2c8a</span>
                <span id="sglLoopGuardPill" class="sgl-loop-guard-pill">LOOP GUARD: 1/3 · NO OSCILLATION</span>
              </div>
              <div id="sglErrorBanner" class="sgl-error-banner hidden" role="alert"></div>

              <div id="sglCanvasWrap" class="sgl-canvas">
                <div id="sglViewport" class="sgl-viewport">
                  <svg id="sglEdgesSvg" class="sgl-edges-svg" viewBox="0 0 1600 1200" width="1600" height="1200">
                    <defs id="sglEdgeDefs">
                      <marker id="sglArrowInk" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                        <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="currentColor" style="color: var(--sgl-wire-ink);"></path>
                      </marker>
                      <marker id="sglArrowGreen" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                        <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#16a34a"></path>
                      </marker>
                      <marker id="sglArrowAmber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                        <path d="M 0 1.5 L 8 5 L 0 8.5 z" fill="#d97706"></path>
                      </marker>
                    </defs>
                    <g id="edges-halo"></g>
                    <g id="edges-idle"></g>
                    <g id="edges-active"></g>
                    <g id="edges-hit"></g>
                    <g id="edges-labels"></g>
                    <g id="edges-waypoints"></g>
                  </svg>
                  <div id="sglNodesLayer" class="sgl-nodes-layer"></div>
                  <div id="sglPortalsLayer" class="sgl-portals-layer"></div>
                </div>
                <div class="sgl-zoom-hud">
                  <button type="button" id="sglZoomOutBtn" class="sgl-zoom-btn" data-sgl-action="zoom-out" title="Zoom out">-</button>
                  <button type="button" id="sglZoomFitBtn" class="sgl-zoom-btn" data-sgl-action="zoom-fit" title="Reset view">1:1</button>
                  <button type="button" id="sglZoomInBtn" class="sgl-zoom-btn" data-sgl-action="zoom-in" title="Zoom in">+</button>
                </div>
                <div id="sglEdgeLegend" class="sgl-edge-legend">EDGE IR: SMOOTHSTEP r=12 &nbsp;·&nbsp; 6PX HALO BRIDGES &nbsp;·&nbsp; AMBER CYCLIC CORRIDOR &nbsp;·&nbsp; PORTAL JUMP &nbsp;·&nbsp; DBL-CLICK: + WAYPOINT</div>
              </div>

              <div id="sglCommandIsland" class="sgl-cmd-island">
                <input id="sglCommandInput" type="text" class="sgl-cmd-input" value="/loop run loop:talk-feature-ship --budget 25 --hitl #architecture" aria-label="Loop command input">
                <button type="button" id="sglCmdPlanBtn" class="sgl-btn sgl-btn--card" data-sgl-action="cmd-plan">Plan</button>
                <button type="button" id="sglCmdRunBtn" class="sgl-btn sgl-btn--ink" data-sgl-action="cmd-run">Run &#x21B5;</button>
              </div>
            </section>

            <aside id="sglInspector" class="sgl-inspector">
              <div class="sgl-insp-topbar">
                <span class="sgl-card-head">NODE INSPECTOR</span>
                <button type="button" id="sglInspectorCloseBtn" class="sgl-insp-close" data-sgl-action="close-inspector" aria-label="Close inspector">&#x2715;</button>
              </div>
              <div class="sgl-insp-head">
                <div id="sglInspTitle" class="sgl-insp-title">human_signoff</div>
                <div id="sglInspSubtitle" class="sgl-insp-sub">HITL GATE · .space/runs/r-042.json</div>
              </div>
              <div id="sglInspMerkleCard" class="sgl-insp-card">
                <div class="sgl-insp-card-title">MERKLE SIGNATURE (SHA-256)</div>
                <div id="sglInspSig" class="sgl-insp-mono">sig: 9f2c8a14e7b03d91...</div>
                <div id="sglInspCrdt" class="sgl-insp-green">CRDT Sync: Peer-Verified OK</div>
              </div>
              <div id="sglInspAuditCard" class="sgl-insp-card">
                <div class="sgl-insp-card-title">SKILL TRUST &amp; STATIC AUDIT</div>
                <div id="sglInspTrust" class="sgl-insp-row">&#x25CF; SKILL.sig: ED25519 VERIFIED</div>
                <div id="sglInspFlags" class="sgl-insp-row">&#x25CF; Prompt Injection: 0 flags</div>
                <div id="sglInspShellGate" class="sgl-insp-row">&#x25CF; Downstream Shell: HITL Gated</div>
                <div id="sglInspEdgeIr" class="sgl-insp-edge-ir hidden"></div>
              </div>
              <div id="sglInspHitlCard" class="sgl-insp-card sgl-insp-card--thick">
                <div class="sgl-insp-card-title">LIVE HITL CHECKPOINT</div>
                <div id="sglInspHitlChannel" class="sgl-insp-body-txt">Mirrored to Talk #architecture.</div>
                <div class="sgl-insp-btn-row">
                  <button type="button" id="sglHitlApproveBtn" class="sgl-btn sgl-btn--ink sgl-btn--sm" data-sgl-action="hitl-approve">Approve &amp; Resume</button>
                  <button type="button" id="sglHitlAbortBtn" class="sgl-btn sgl-btn--card sgl-btn--sm" data-sgl-action="hitl-abort">Abort</button>
                </div>
              </div>
              <div id="sglInspSavingsCard" class="sgl-insp-card sgl-insp-card--bg">
                <div class="sgl-insp-card-title">$TINCAN MERKLE SAVINGS</div>
                <div id="sglInspSavingsVal" class="sgl-insp-savings">6.8 $TINCAN saved (61%)</div>
              </div>
            </aside>
          </div>
        </div>

        <div id="sglImportModal" class="sgl-modal-backdrop hidden" role="dialog" aria-modal="true" aria-labelledby="sglImportModalTitle">
          <div class="sgl-modal">
            <div class="sgl-modal-head">
              <span id="sglImportModalTitle" class="sgl-card-head">IMPORT SKILL.MD / SKILLS.SH</span>
              <button type="button" id="sglImportCloseBtn" class="sgl-insp-close" data-sgl-action="close-import" aria-label="Close modal">&#x2715;</button>
            </div>
            <label class="sgl-field-label" for="sglImportName">Skill Name</label>
            <input id="sglImportName" type="text" class="sgl-input" placeholder="e.g. figcraft-aeonik">
            <label class="sgl-field-label" for="sglImportContent">SKILL.md Content (YAML frontmatter + markdown)</label>
            <textarea id="sglImportContent" class="sgl-textarea" rows="7" placeholder="---&#10;name: my-skill&#10;description: Skill description&#10;---&#10;# Instructions"></textarea>
            <label class="sgl-field-label" for="sglImportSig">Optional Ed25519 Signature (sig_b64)</label>
            <input id="sglImportSig" type="text" class="sgl-input" placeholder="Base64 Ed25519 signature (optional)">
            <div id="sglImportError" class="sgl-import-error hidden"></div>
            <div class="sgl-modal-foot">
              <button type="button" id="sglImportCancelBtn" class="sgl-btn sgl-btn--card" data-sgl-action="close-import">Cancel</button>
              <button type="button" id="sglImportSubmitBtn" class="sgl-btn sgl-btn--ink" data-sgl-action="submit-import">Import Skill</button>
            </div>
          </div>
        </div>
        <div id="sglScanModal" class="sgl-modal-backdrop hidden" role="dialog" aria-modal="true" aria-labelledby="sglScanModalTitle">
          <div class="sgl-modal sgl-modal--wide">
            <div class="sgl-modal-head">
              <span id="sglScanModalTitle" class="sgl-card-head">SCAN HARD DRIVE &amp; IMPORT TO TINCAN SPACE</span>
              <button type="button" id="sglScanCloseBtn" class="sgl-insp-close" data-sgl-action="close-scan" aria-label="Close scanner modal">&#x2715;</button>
            </div>
            <div class="sgl-scan-controls">
              <input id="sglScanFilter" type="search" class="sgl-input" placeholder="Filter discovered skills by name, harness, or description..." aria-label="Filter scanned skills">
              <input id="sglScanRootInput" type="text" class="sgl-input" placeholder="Optional custom folder (e.g. ~/dev)" aria-label="Custom scan folder">
              <button type="button" id="sglScanRunBtn" class="sgl-btn sgl-btn--ink sgl-btn--sm" data-sgl-action="run-scan">Rescan</button>
            </div>
            <div class="sgl-scan-checks">
              <label><input id="sglScanDeep" type="checkbox"> Deep Scan (~/dev)</label>
              <label><input id="sglScanBuiltin" type="checkbox"> Include Plugins &amp; Built-ins</label>
              <label><input id="sglScanOverwrite" type="checkbox"> Overwrite existing in Space</label>
            </div>
            <div id="sglScanHarnessPills" class="sgl-harness-pills"></div>
            <div class="sgl-scan-toolbar">
              <span id="sglScanSummary">Ready to scan local AI harness folders...</span>
              <div class="sgl-scan-toolbar-btns">
                <button type="button" id="sglScanSelectNewBtn" class="sgl-btn sgl-btn--card sgl-btn--sm" data-sgl-action="scan-select-new">Select All New</button>
                <button type="button" id="sglScanSelectNoneBtn" class="sgl-btn sgl-btn--card sgl-btn--sm" data-sgl-action="scan-select-none">Select None</button>
              </div>
            </div>
            <div id="sglScanResults" class="sgl-scan-list"></div>
            <div id="sglScanError" class="sgl-import-error hidden"></div>
            <div id="sglScanSuccess" class="sgl-scan-success hidden"></div>
            <div class="sgl-modal-foot">
              <button type="button" id="sglScanCancelBtn" class="sgl-btn sgl-btn--card" data-sgl-action="close-scan">Close</button>
              <button type="button" id="sglScanImportBtn" class="sgl-btn sgl-btn--ink" data-sgl-action="submit-scan-import">Import Selected to Space</button>
            </div>
          </div>
        </div>
      </div>
    </div>
    """


def render_sgl_script() -> str:
    """Return raw JS (no <script> tags) for #win-sgl and the Programmable Edge Engine."""
    return r"""
    (function () {
      'use strict';
      if (typeof window !== 'undefined' && window.__tcSglInit) return;
      if (typeof window !== 'undefined') window.__tcSglInit = true;

      var SVG_NS = 'http://www.w3.org/2000/svg';
      var SGL_GRID = 24;

      function _sglEsc(val) {
        if (val === null || val === undefined) return '';
        var str;
        if (typeof val === 'object') {
          try {
            str = JSON.stringify(val);
          } catch (err) {
            str = String(val);
          }
        } else {
          str = String(val);
        }
        return str
          .replace(/&/g, '&amp;')
          .replace(/</g, '&lt;')
          .replace(/>/g, '&gt;')
          .replace(/"/g, '&quot;')
          .replace(/'/g, '&#39;');
      }

      function _sglSnap(val) {
        var n = Number(val);
        if (!Number.isFinite(n)) return 0;
        return Math.round(n / SGL_GRID) * SGL_GRID;
      }

      function _sglRound2(n) {
        return Math.round(n * 100) / 100;
      }

      function _sglNormPoint(pt) {
        if (!pt) return { x: 0, y: 0 };
        if (Array.isArray(pt)) {
          return { x: Number(pt[0] || 0), y: Number(pt[1] || 0) };
        }
        return { x: Number(pt.x || 0), y: Number(pt.y || 0) };
      }

      function buildRoundedOrthogonalPath(points, radius) {
        if (radius === undefined || radius === null) radius = 12;
        if (!Array.isArray(points) || points.length < 2) return '';

        var norm = [];
        for (var k = 0; k < points.length; k++) {
          var p = _sglNormPoint(points[k]);
          if (norm.length > 0) {
            var lastP = norm[norm.length - 1];
            if (Math.abs(p.x - lastP.x) < 1e-6 && Math.abs(p.y - lastP.y) < 1e-6) {
              continue;
            }
          }
          norm.push(p);
        }
        if (norm.length < 2) return '';

        var collapsed = [norm[0]];
        for (var c = 1; c < norm.length - 1; c++) {
          var a = collapsed[collapsed.length - 1];
          var b = norm[c];
          var dPt = norm[c + 1];
          var dx1 = b.x - a.x;
          var dy1 = b.y - a.y;
          var dx2 = dPt.x - b.x;
          var dy2 = dPt.y - b.y;
          var cross = dx1 * dy2 - dy1 * dx2;
          var dot = dx1 * dx2 + dy1 * dy2;
          if (Math.abs(cross) < 1e-6 && dot >= 0) {
            continue;
          }
          collapsed.push(b);
        }
        collapsed.push(norm[norm.length - 1]);
        if (collapsed.length < 2) return '';

        var d = 'M ' + _sglRound2(collapsed[0].x) + ' ' + _sglRound2(collapsed[0].y);
        for (var i = 1; i < collapsed.length - 1; i++) {
          var prev = collapsed[i - 1];
          var curr = collapsed[i];
          var next = collapsed[i + 1];
          var v1x = curr.x - prev.x;
          var v1y = curr.y - prev.y;
          var v2x = next.x - curr.x;
          var v2y = next.y - curr.y;
          var len1 = Math.hypot(v1x, v1y);
          var len2 = Math.hypot(v2x, v2y);
          if (len1 === 0 || len2 === 0) continue;
          var r = Math.max(0, Math.min(Number(radius) || 0, len1 / 2, len2 / 2));
          if (r <= 0.01) {
            d += ' L ' + _sglRound2(curr.x) + ' ' + _sglRound2(curr.y);
            continue;
          }
          var p1x = curr.x - (v1x / len1) * r;
          var p1y = curr.y - (v1y / len1) * r;
          var p2x = curr.x + (v2x / len2) * r;
          var p2y = curr.y + (v2y / len2) * r;
          d += ' L ' + _sglRound2(p1x) + ' ' + _sglRound2(p1y) +
               ' Q ' + _sglRound2(curr.x) + ' ' + _sglRound2(curr.y) +
               ' ' + _sglRound2(p2x) + ' ' + _sglRound2(p2y);
        }
        var last = collapsed[collapsed.length - 1];
        return d + ' L ' + _sglRound2(last.x) + ' ' + _sglRound2(last.y);
      }

      if (typeof window !== 'undefined') {
        window.buildRoundedOrthogonalPath = buildRoundedOrthogonalPath;
      }
      if (typeof globalThis !== 'undefined') {
        globalThis.buildRoundedOrthogonalPath = buildRoundedOrthogonalPath;
      }

      var DEFAULT_SEED_SKILLS = [
        {
          name: 'figcraft-aeonik',
          description: 'tc:rbxc... · ED25519 OK',
          risk: 'SAFE',
          trust: 'VERIFIED',
          version: '1.2.0',
          author_tc: 'tc:rbxc7f2a',
          allowed_tools: ['figcraft', 'read_file'],
          audit_flags: []
        },
        {
          name: 'figcraft-repair',
          description: 'Cyclic lint patcher',
          risk: 'SAFE',
          trust: 'TOFU_PINNED',
          version: '1.0.4',
          author_tc: 'tc:rbxc7f2a',
          allowed_tools: ['figcraft', 'edit_file'],
          audit_flags: []
        },
        {
          name: 'tincan-coder',
          description: 'Write + pytest · HITL',
          risk: 'GATED',
          trust: 'TOFU_PINNED',
          version: '2.1.0',
          author_tc: 'tc:a8910e4c',
          allowed_tools: ['write_file', 'run_command', 'pytest'],
          audit_flags: ['shell_execution_gated']
        },
        {
          name: 'tincan-talk-huddle',
          description: 'Notify #architecture',
          risk: 'SAFE',
          trust: 'VERIFIED',
          version: '1.0.0',
          author_tc: 'tc:rbxc7f2a',
          allowed_tools: ['talk_post'],
          audit_flags: []
        }
      ];

      function _createDefaultSeedGraph() {
        return {
          schema: 'tincan.sgl/v1',
          id: 'loop:talk-feature-ship',
          title: 'loop:talk-feature-ship',
          merkle_root: '#9f2c8a',
          budget_cap: 25.0,
          blast_threshold: 2,
          nodes: [
            {
              id: 'spec',
              kind: 'authored',
              title: 'spec',
              subtitle: '.space/docs/spec.md',
              tag: 'AUTHORED',
              badge_right: '#a14f',
              status: 'AUTHORED',
              sig: 'a14f92c810d4e219...',
              trust: 'AUTHORED',
              audit_flags: [],
              shell_gate: 'None',
              ui: { x: 24, y: 48, width: 204, height: 112 }
            },
            {
              id: 'design',
              kind: 'skill',
              skill: 'figcraft-aeonik',
              title: 'design (figcraft)',
              subtitle: 'gemini-brain · #9f2c',
              tag: 'SKILL',
              badge_right: 'CACHE HIT · $0',
              status: 'CACHE_HIT',
              sig: '9f2c8a14e7b03d91...',
              trust: 'ED25519 VERIFIED',
              audit_flags: [],
              shell_gate: 'Read-Only',
              saved_tincan: 3.4,
              ui: { x: 288, y: 48, width: 214, height: 112 }
            },
            {
              id: 'lint_design',
              kind: 'verify',
              title: 'lint_design',
              subtitle: 'R1..R3 Visual Lint',
              tag: 'VERIFY',
              badge_right: 'FAIL 1/3',
              status: 'FAIL',
              iter: 1,
              max_iters: 3,
              sig: '7d31e5b2c409aa18...',
              trust: 'VERIFIED',
              audit_flags: [],
              shell_gate: 'None',
              ui: { x: 552, y: 48, width: 200, height: 112 }
            },
            {
              id: 'repair_design',
              kind: 'repair',
              skill: 'figcraft-repair',
              title: 'repair_design (figcraft-repair)',
              subtitle: 'Auto-patching R2 glyph + spacing diff',
              tag: 'CYCLIC REPAIR LOOP',
              badge_right: 'iter 1/3 → design',
              status: 'REPAIRING',
              iter: 1,
              max_iters: 3,
              sig: '4e8b19c0a21177df...',
              trust: 'TOFU_PINNED',
              audit_flags: [],
              shell_gate: 'Bounded Repair',
              ui: { x: 336, y: 232, width: 320, height: 108 }
            },
            {
              id: 'human_signoff',
              kind: 'hitl_gate',
              title: 'human_signoff',
              subtitle: 'Approve mockup before codegen?',
              tag: 'HITL GATE',
              badge_right: 'PAUSED IN #architecture',
              status: 'PAUSED_HITL',
              channel: '#architecture',
              checkpoint: '.space/runs/r-042.json',
              sig: '9f2c8a14e7b03d91...',
              trust: 'ED25519 VERIFIED',
              audit_flags: [],
              shell_gate: 'HITL Gated',
              ui: { x: 72, y: 408, width: 288, height: 120 }
            },
            {
              id: 'implement',
              kind: 'skill',
              skill: 'tincan-coder',
              title: 'implement (tincan-coder)',
              subtitle: 'claude-sonnet · est 4.2 $TINCAN',
              tag: 'SKILL',
              badge_right: 'WAITING',
              status: 'WAITING',
              est_spend_tincan: 4.2,
              sig: 'c209d44f81aa6e30...',
              trust: 'GATED',
              audit_flags: ['shell_execution_gated'],
              shell_gate: 'HITL Gated',
              ui: { x: 432, y: 408, width: 280, height: 120 }
            }
          ],
          edges: [
            {
              id: 'e_spec_to_design',
              from: { node: 'spec', port: 'out' },
              to: { node: 'design', port: 'in' },
              kind: 'cache',
              routing: { mode: 'smoothstep', radius: 12, corridor: 'inline', lane: 0, waypoints: [] },
              program: { condition: null, transform: 'spec.markdown', on_traverse: null },
              label: 'CACHE $0'
            },
            {
              id: 'e_design_to_lint',
              from: { node: 'design', port: 'out' },
              to: { node: 'lint_design', port: 'in' },
              kind: 'data',
              routing: { mode: 'smoothstep', radius: 12, corridor: 'inline', lane: 0, waypoints: [] },
              program: { condition: null, transform: 'figcraft.artboards', on_traverse: null },
              label: null
            },
            {
              id: 'e_lint_to_human',
              from: { node: 'lint_design', port: 'on_pass' },
              to: { node: 'human_signoff', port: 'in' },
              kind: 'data',
              routing: { mode: 'smoothstep', radius: 12, corridor: 'middle', lane: 0, waypoints: [] },
              program: { condition: "verify.status == 'PASS'", transform: 'approved_spec', on_traverse: null },
              label: 'on_pass OK'
            },
            {
              id: 'e_lint_to_repair',
              from: { node: 'lint_design', port: 'on_fail' },
              to: { node: 'repair_design', port: 'in' },
              kind: 'repair',
              routing: { mode: 'smoothstep', radius: 12, corridor: 'bottom', lane: 0, waypoints: [] },
              program: { condition: "verify.status == 'FAIL' && iter < 3", transform: "pick(diagnostics, ['rule','fix_hint'])", on_traverse: 'increment_iter' },
              label: 'on_fail · 1/3'
            },
            {
              id: 'e_repair_to_design',
              from: { node: 'repair_design', port: 'out' },
              to: { node: 'design', port: 'repair_in' },
              kind: 'repair',
              routing: { mode: 'smoothstep', radius: 12, corridor: 'bottom', lane: 0, waypoints: [] },
              program: { condition: 'iter <= 3', transform: 'patch_diff', on_traverse: null },
              label: ''
            },
            {
              id: 'e_human_to_implement',
              from: { node: 'human_signoff', port: 'approved' },
              to: { node: 'implement', port: 'in' },
              kind: 'hitl',
              routing: { mode: 'smoothstep', radius: 12, corridor: 'inline', lane: 0, waypoints: [] },
              program: { condition: "hitl.decision == 'approve'", transform: 'signed_plan', on_traverse: null },
              label: 'HITL PAUSED'
            },
            {
              id: 'e_spec_to_implement',
              from: { node: 'spec', port: 'portal_out' },
              to: { node: 'implement', port: 'portal_in' },
              kind: 'portal',
              routing: { mode: 'portal', radius: 12, corridor: 'portal', lane: 0, waypoints: [] },
              program: { condition: null, transform: 'spec.contracts', on_traverse: null },
              label: 'PORTAL'
            }
          ]
        };
      }

      var state = {
        skills: DEFAULT_SEED_SKILLS.slice(),
        graphs: [_createDefaultSeedGraph()],
        activeGraphId: 'loop:talk-feature-ship',
        graph: _createDefaultSeedGraph(),
        selectedNodeId: 'human_signoff',
        selectedEdgeId: null,
        hoveredNodeId: null,
        hoveredEdgeId: null,
        planResult: {
          graph_id: 'loop:talk-feature-ship',
          merkle_root: '#9f2c8a',
          dirty_nodes: ['lint_design', 'human_signoff', 'implement'],
          cache_hits: ['spec', 'design'],
          blast_radius: 3,
          blast_threshold: 2,
          requires_hitl: true,
          est_spend_tincan: 4.2,
          saved_tincan: 6.8,
          budget_cap: 25.0
        },
        runResult: {
          run_id: 'r-042',
          graph_id: 'loop:talk-feature-ship',
          status: 'PAUSED_HITL',
          merkle_root: '#9f2c8a',
          paused_at_node: 'human_signoff',
          hitl_action_id: 'act-r042',
          checkpoint_path: '.space/runs/r-042.json',
          total_spend_tincan: 0.0,
          saved_tincan: 6.8,
          node_states: {},
          edge_states: {},
          iterations: { lint_design: 1 }
        },
        mutatedIds: [],
        activeRunId: 'r-042',
        usingSeedState: true,
        lastError: null,
        scanSkills: [],
        scanHarnesses: {},
        scanSelectedPaths: {},
        scanHarnessFilter: 'all',
        scanFilterText: '',
        scanBusy: false,
        scanElapsedMs: 0,
        panX: 0,
        panY: 0,
        zoom: 1,
        dragNodeId: null,
        dragNodeOffsetX: 0,
        dragNodeOffsetY: 0,
        dragWp: null,
        isPanning: false,
        panStartX: 0,
        panStartY: 0,
        filterText: ''
      };

      function _sglFormatScalar(val, fallback) {
        if (val === null || val === undefined) return fallback != null ? String(fallback) : '';
        if (typeof val === 'object') {
          if (typeof val.text === 'string') return val.text;
          if (typeof val.label === 'string') return val.label;
          try {
            return JSON.stringify(val);
          } catch (e) {
            return fallback != null ? String(fallback) : '';
          }
        }
        return String(val);
      }

      function _el(id) {
        return typeof document !== 'undefined' ? document.getElementById(id) : null;
      }

      function _createSvgEl(tag) {
        if (typeof document === 'undefined') return null;
        if (typeof document.createElementNS === 'function') {
          return document.createElementNS(SVG_NS, tag);
        }
        if (typeof document.createElement === 'function') {
          return document.createElement(tag);
        }
        return null;
      }

      function _setAttrs(el, attrs) {
        if (!el || !attrs) return;
        var keys = Object.keys(attrs);
        for (var i = 0; i < keys.length; i++) {
          var k = keys[i];
          if (attrs[k] === null || attrs[k] === undefined) continue;
          if (typeof el.setAttribute === 'function') {
            el.setAttribute(k, String(attrs[k]));
          } else if (el.attributes) {
            el.attributes[k] = String(attrs[k]);
          }
        }
      }

      function _isDomCollection(col) {
        return Boolean(col && typeof col.length === 'number');
      }

      function _removeDomNode(node, parentEl) {
        if (!node) return false;
        if (typeof node.remove === 'function') {
          node.remove();
          return true;
        }
        if (node.parentNode && typeof node.parentNode.removeChild === 'function') {
          node.parentNode.removeChild(node);
          return true;
        }
        if (parentEl && typeof parentEl.removeChild === 'function') {
          parentEl.removeChild(node);
          return true;
        }
        return false;
      }

      function _clearChildren(el) {
        if (!el) return;
        if (_isDomCollection(el.children) && el.children.length > 0) {
          var snap = Array.prototype.slice.call(el.children);
          var removedViaDom = false;
          for (var i = snap.length - 1; i >= 0; i--) {
            if (_removeDomNode(snap[i], el)) {
              removedViaDom = true;
            }
          }
          if (!removedViaDom && Array.isArray(el.children)) {
            el.children.length = 0;
          }
        } else if (Array.isArray(el.children)) {
          el.children.length = 0;
        }
        if (typeof el.innerHTML === 'string') el.innerHTML = '';
      }

      function _nodesMap() {
        var map = {};
        var nodes = (state.graph && state.graph.nodes) || [];
        for (var i = 0; i < nodes.length; i++) {
          map[nodes[i].id] = nodes[i];
        }
        return map;
      }

      function _normalizeNode(n, idx) {
        if (!n || typeof n !== 'object') return n;
        var pos = (n.position && typeof n.position === 'object') ? n.position : null;
        var ui = (n.ui && typeof n.ui === 'object') ? n.ui : null;
        var defX = 48 + ((idx || 0) % 4) * 288;
        var defY = 120 + Math.floor((idx || 0) / 4) * 180;
        var x = (ui && ui.x != null) ? Number(ui.x) : ((pos && pos.x != null) ? Number(pos.x) : (n.x != null ? Number(n.x) : defX));
        var y = (ui && ui.y != null) ? Number(ui.y) : ((pos && pos.y != null) ? Number(pos.y) : (n.y != null ? Number(n.y) : defY));
        var w = (ui && ui.width != null) ? Number(ui.width) : (n.kind === 'repair' ? 280 : 220);
        var h = (ui && ui.height != null) ? Number(ui.height) : 112;
        n.ui = { x: x, y: y, width: w, height: h };
        if (pos) {
          pos.x = x;
          pos.y = y;
        }
        if (!n.title && n.label) n.title = n.label;
        if (!n.subtitle) {
          n.subtitle = n.model || n.source || n.prompt || n.skill_ref || '';
        }
        return n;
      }

      function _normalizeGraph(g) {
        if (!g || typeof g !== 'object') return g;
        if (!g.id && g.graph_id) g.id = g.graph_id;
        if (!g.graph_id && g.id) g.graph_id = g.id;
        if (!g.title && g.name) g.title = g.name;
        if (g.budget_cap == null && g.max_budget_tincan != null) {
          g.budget_cap = Number(g.max_budget_tincan);
        }
        if (!Array.isArray(g.nodes)) g.nodes = [];
        if (!Array.isArray(g.edges)) g.edges = [];
        for (var i = 0; i < g.nodes.length; i++) {
          _normalizeNode(g.nodes[i], i);
        }
        return g;
      }

      function _nodeRect(n) {
        var ui = (n && n.ui) || {};
        var pos = (n && n.position) || {};
        return {
          x: Number(ui.x != null ? ui.x : (pos.x != null ? pos.x : (n && n.x != null ? n.x : 48))),
          y: Number(ui.y != null ? ui.y : (pos.y != null ? pos.y : (n && n.y != null ? n.y : 48))),
          width: Number(ui.width != null ? ui.width : 220),
          height: Number(ui.height != null ? ui.height : 112)
        };
      }

      function _isPortalEdge(edge) {
        if (!edge) return false;
        if (edge.kind === 'portal') return true;
        if (edge.routing && edge.routing.mode === 'portal') return true;
        return false;
      }

      function _isEdgeActive(edge) {
        if (!edge) return false;
        if (edge.active === true || edge.status === 'ACTIVE' || edge.status === 'RUNNING') return true;
        var es = state.runResult && state.runResult.edge_states && state.runResult.edge_states[edge.id];
        if (es && (es.status === 'ACTIVE' || es.status === 'RUNNING' || es.active === true)) return true;
        return false;
      }

      function _edgeEffectiveKind(edge) {
        if (!edge) return 'data';
        var es = state.runResult && state.runResult.edge_states && state.runResult.edge_states[edge.id];
        if (es && es.kind) return es.kind;
        return edge.kind || 'data';
      }

      function _computeEdgePoints(edge, nodesById) {
        var fromId = edge.from && edge.from.node;
        var toId = edge.to && edge.to.node;
        var src = nodesById[fromId];
        var dst = nodesById[toId];
        if (!src || !dst) return [];

        var sr = _nodeRect(src);
        var dr = _nodeRect(dst);
        var lane = (edge.routing && Number(edge.routing.lane)) || 0;
        var laneOffset = lane * 10;

        var startPt;
        var endPt;
        var pts = [];
        var waypoints = (edge.routing && Array.isArray(edge.routing.waypoints)) ? edge.routing.waypoints : [];
        var verticalPortEdge = false;

        // Specific readable ports matching Aeonik reference geometry with dynamic dr anchoring
        if (edge.from && edge.from.port === 'on_pass') {
          verticalPortEdge = true;
          startPt = { x: sr.x + Math.round(sr.width * 0.25), y: sr.y + sr.height };
          endPt = { x: dr.x + Math.round(dr.width * 0.5), y: dr.y };
        } else if (edge.from && edge.from.port === 'on_fail') {
          verticalPortEdge = true;
          if (dr.y + dr.height <= sr.y) {
            startPt = { x: sr.x + Math.round(sr.width * 0.72), y: sr.y };
            endPt = { x: dr.x + Math.round(dr.width * 0.8), y: dr.y + dr.height };
          } else {
            startPt = { x: sr.x + Math.round(sr.width * 0.72), y: sr.y + sr.height };
            endPt = { x: dr.x + Math.round(dr.width * 0.8), y: dr.y };
          }
        } else if (edge.to && edge.to.port === 'repair_in') {
          verticalPortEdge = true;
          if (dr.y >= sr.y + sr.height) {
            startPt = { x: sr.x + Math.round(sr.width * 0.15), y: sr.y + sr.height };
            endPt = { x: dr.x + Math.round(dr.width * 0.5), y: dr.y };
          } else {
            startPt = { x: sr.x + Math.round(sr.width * 0.15), y: sr.y };
            endPt = { x: dr.x + Math.round(dr.width * 0.5), y: dr.y + dr.height };
          }
        } else if (dr.x >= sr.x + sr.width - 12) {
          startPt = { x: sr.x + sr.width, y: sr.y + Math.round(sr.height / 2) + laneOffset };
          endPt = { x: dr.x, y: dr.y + Math.round(dr.height / 2) + laneOffset };
        } else if (sr.x >= dr.x + dr.width - 12) {
          startPt = { x: sr.x, y: sr.y + Math.round(sr.height / 2) + laneOffset };
          endPt = { x: dr.x + dr.width, y: dr.y + Math.round(dr.height / 2) + laneOffset };
        } else if (dr.y >= sr.y + sr.height) {
          verticalPortEdge = true;
          startPt = { x: sr.x + Math.round(sr.width / 2) + laneOffset, y: sr.y + sr.height };
          endPt = { x: dr.x + Math.round(dr.width / 2) + laneOffset, y: dr.y };
        } else {
          verticalPortEdge = true;
          startPt = { x: sr.x + Math.round(sr.width / 2) + laneOffset, y: sr.y };
          endPt = { x: dr.x + Math.round(dr.width / 2) + laneOffset, y: dr.y + dr.height };
        }

        pts.push(startPt);

        if (waypoints.length > 0) {
          var cursor = startPt;
          for (var w = 0; w < waypoints.length; w++) {
            var wp = _sglNormPoint(waypoints[w]);
            if (Math.abs(cursor.x - wp.x) > 1 && Math.abs(cursor.y - wp.y) > 1) {
              pts.push({ x: wp.x, y: cursor.y });
            }
            pts.push(wp);
            cursor = wp;
          }
          if (Math.abs(cursor.x - endPt.x) > 1 && Math.abs(cursor.y - endPt.y) > 1) {
            pts.push({ x: cursor.x, y: endPt.y });
          }
        } else if (Math.abs(startPt.x - endPt.x) > 1 && Math.abs(startPt.y - endPt.y) > 1) {
          if (edge.from && edge.from.port === 'on_pass') {
            var gutterY = Math.round(startPt.y + 36 + laneOffset);
            pts.push({ x: startPt.x, y: gutterY });
            pts.push({ x: endPt.x, y: gutterY });
          } else if (verticalPortEdge || Math.abs(endPt.y - startPt.y) > Math.abs(endPt.x - startPt.x)) {
            var midY = Math.round((startPt.y + endPt.y) / 2);
            pts.push({ x: startPt.x, y: midY });
            pts.push({ x: endPt.x, y: midY });
          } else {
            var midX = Math.round((startPt.x + endPt.x) / 2);
            pts.push({ x: midX, y: startPt.y });
            pts.push({ x: midX, y: endPt.y });
          }
        } else if (verticalPortEdge && Math.abs(startPt.x - endPt.x) > 1) {
          var stubDir = (edge.to && edge.to.port === 'repair_in') ? -24 : 24;
          var stubY = startPt.y + stubDir;
          pts.push({ x: startPt.x, y: stubY });
          pts.push({ x: endPt.x, y: stubY });
        }

        pts.push(endPt);
        return pts;
      }

      function _pathMidpoint(pts) {
        if (!pts || pts.length === 0) return { x: 0, y: 0 };
        if (pts.length === 1) return pts[0];
        var total = 0;
        var segs = [];
        for (var i = 0; i < pts.length - 1; i++) {
          var len = Math.hypot(pts[i + 1].x - pts[i].x, pts[i + 1].y - pts[i].y);
          segs.push(len);
          total += len;
        }
        if (total === 0) return pts[0];
        var half = total / 2;
        var acc = 0;
        for (var j = 0; j < segs.length; j++) {
          if (acc + segs[j] >= half && segs[j] > 0) {
            var t = (half - acc) / segs[j];
            return {
              x: Math.round(pts[j].x + (pts[j + 1].x - pts[j].x) * t),
              y: Math.round(pts[j].y + (pts[j + 1].y - pts[j].y) * t)
            };
          }
          acc += segs[j];
        }
        return pts[Math.floor(pts.length / 2)];
      }

      function _computeFocusSets() {
        var hNode = state.hoveredNodeId;
        var hEdge = state.hoveredEdgeId;
        if (!hNode && !hEdge) return null;

        var edges = (state.graph && state.graph.edges) || [];
        var upNodes = {};
        var upEdges = {};
        var downNodes = {};
        var downEdges = {};
        var focusNodes = {};

        function bfsUp(seedNode) {
          var visited = {};
          visited[seedNode] = true;
          var q = [seedNode];
          while (q.length > 0) {
            var cur = q.shift();
            for (var i = 0; i < edges.length; i++) {
              var e = edges[i];
              if (e.to && e.to.node === cur && e.from && e.from.node) {
                if (e.from.node === seedNode) continue;
                upEdges[e.id] = true;
                if (!visited[e.from.node]) {
                  visited[e.from.node] = true;
                  upNodes[e.from.node] = true;
                  q.push(e.from.node);
                }
              }
            }
          }
        }

        function bfsDown(seedNode) {
          var visited = {};
          visited[seedNode] = true;
          var q = [seedNode];
          while (q.length > 0) {
            var cur = q.shift();
            for (var i = 0; i < edges.length; i++) {
              var e = edges[i];
              if (e.from && e.from.node === cur && e.to && e.to.node) {
                if (e.to.node === seedNode) continue;
                downEdges[e.id] = true;
                if (!visited[e.to.node]) {
                  visited[e.to.node] = true;
                  downNodes[e.to.node] = true;
                  q.push(e.to.node);
                }
              }
            }
          }
        }

        if (hNode) {
          focusNodes[hNode] = true;
          bfsUp(hNode);
          bfsDown(hNode);
        } else if (hEdge) {
          for (var i = 0; i < edges.length; i++) {
            if (edges[i].id === hEdge) {
              var ed = edges[i];
              if (ed.from && ed.from.node) {
                upNodes[ed.from.node] = true;
                focusNodes[ed.from.node] = true;
                bfsUp(ed.from.node);
              }
              if (ed.to && ed.to.node) {
                downNodes[ed.to.node] = true;
                focusNodes[ed.to.node] = true;
                bfsDown(ed.to.node);
              }
              upEdges[ed.id] = true;
              break;
            }
          }
        }

        return {
          focusNodes: focusNodes,
          upNodes: upNodes,
          upEdges: upEdges,
          downNodes: downNodes,
          downEdges: downEdges
        };
      }

      function _applyHoverClasses() {
        var focus = _computeFocusSets();
        var nodesLayer = _el('sglNodesLayer');
        if (nodesLayer && _isDomCollection(nodesLayer.children)) {
          var nodeEls = Array.prototype.slice.call(nodesLayer.children);
          for (var i = 0; i < nodeEls.length; i++) {
            var nel = nodeEls[i];
            var nid = (nel.dataset && nel.dataset.nodeId) || (nel.getAttribute ? nel.getAttribute('data-node-id') : '');
            if (!nel.classList) continue;
            nel.classList.remove('sgl-is-ghosted', 'sgl-is-provenance', 'sgl-is-blast');
            if (focus && nid) {
              if (focus.focusNodes[nid]) {
                // focused node remains crisp
              } else if (focus.upNodes[nid]) {
                nel.classList.add('sgl-is-provenance');
              } else if (focus.downNodes[nid]) {
                nel.classList.add('sgl-is-blast');
              } else {
                nel.classList.add('sgl-is-ghosted');
              }
            }
          }
        }

        var portalsLayer = _el('sglPortalsLayer');
        if (portalsLayer && _isDomCollection(portalsLayer.children)) {
          var portalEls = Array.prototype.slice.call(portalsLayer.children);
          for (var p = 0; p < portalEls.length; p++) {
            var pel = portalEls[p];
            var eid = (pel.dataset && pel.dataset.edgeId) || (pel.getAttribute ? pel.getAttribute('data-edge-id') : '');
            if (!pel.classList) continue;
            pel.classList.remove('sgl-is-ghosted');
            if (focus && eid && !focus.upEdges[eid] && !focus.downEdges[eid]) {
              pel.classList.add('sgl-is-ghosted');
            }
          }
        }

        var layers = ['edges-halo', 'edges-idle', 'edges-active', 'edges-labels'];
        for (var l = 0; l < layers.length; l++) {
          var g = _el(layers[l]);
          if (!g || !_isDomCollection(g.children)) continue;
          var layerChildren = Array.prototype.slice.call(g.children);
          for (var c = 0; c < layerChildren.length; c++) {
            var child = layerChildren[c];
            var ceid = (child.dataset && child.dataset.edgeId) || (child.getAttribute && child.getAttribute('data-edge-id'));
            if (!child.classList) continue;
            child.classList.remove('sgl-is-ghosted', 'sgl-is-provenance', 'sgl-is-blast');
            if (focus && ceid) {
              if (focus.upEdges[ceid]) {
                if (layers[l] === 'edges-idle') child.classList.add('sgl-is-provenance');
              } else if (focus.downEdges[ceid]) {
                if (layers[l] === 'edges-idle') child.classList.add('sgl-is-blast');
              } else {
                child.classList.add('sgl-is-ghosted');
              }
            }
          }
        }
      }

      function renderEdges() {
        var haloG = _el('edges-halo');
        var idleG = _el('edges-idle');
        var activeG = _el('edges-active');
        var hitG = _el('edges-hit');
        var labelsG = _el('edges-labels');
        var wpG = _el('edges-waypoints');
        var defsEl = _el('sglEdgeDefs');
        if (!haloG || !idleG || !activeG || !hitG || !labelsG) return;

        _clearChildren(haloG);
        _clearChildren(idleG);
        _clearChildren(activeG);
        _clearChildren(hitG);
        _clearChildren(labelsG);
        if (wpG) _clearChildren(wpG);

        if (defsEl && _isDomCollection(defsEl.children)) {
          var defsSnap = Array.prototype.slice.call(defsEl.children);
          for (var dm = defsSnap.length - 1; dm >= 0; dm--) {
            var dChild = defsSnap[dm];
            var did = dChild && (dChild.getAttribute ? dChild.getAttribute('id') : (dChild.id || ''));
            if (did && did.indexOf('sglCutout-') === 0) {
              if (!_removeDomNode(dChild, defsEl) && Array.isArray(defsEl.children)) {
                var idxInArr = defsEl.children.indexOf(dChild);
                if (idxInArr !== -1) defsEl.children.splice(idxInArr, 1);
              }
            }
          }
        }

        var nodesById = _nodesMap();
        var edges = (state.graph && state.graph.edges) || [];
        var computed = [];

        for (var i = 0; i < edges.length; i++) {
          var edge = edges[i];
          if (_isPortalEdge(edge)) continue;
          var pts = _computeEdgePoints(edge, nodesById);
          if (pts.length < 2) continue;
          var radius = (edge.routing && edge.routing.radius != null) ? Number(edge.routing.radius) : 12;
          var d = buildRoundedOrthogonalPath(pts, radius);
          computed.push({ edge: edge, pts: pts, d: d });
        }

        // Compute dynamic canvas & SVG mask bounds from active node/edge extents
        var minX = 0;
        var minY = 0;
        var maxX = 1600;
        var maxY = 1200;
        var allNodes = (state.graph && state.graph.nodes) || [];
        for (var nIdx = 0; nIdx < allNodes.length; nIdx++) {
          var nr = _nodeRect(allNodes[nIdx]);
          if (nr.x < minX) minX = nr.x;
          if (nr.y < minY) minY = nr.y;
          if (nr.x + nr.width > maxX) maxX = nr.x + nr.width;
          if (nr.y + nr.height > maxY) maxY = nr.y + nr.height;
        }
        for (var cIdx = 0; cIdx < computed.length; cIdx++) {
          var cPts = computed[cIdx].pts;
          for (var pIdx = 0; pIdx < cPts.length; pIdx++) {
            if (cPts[pIdx].x < minX) minX = cPts[pIdx].x;
            if (cPts[pIdx].y < minY) minY = cPts[pIdx].y;
            if (cPts[pIdx].x > maxX) maxX = cPts[pIdx].x;
            if (cPts[pIdx].y > maxY) maxY = cPts[pIdx].y;
          }
        }
        var maskX = Math.floor(minX - 200);
        var maskY = Math.floor(minY - 200);
        var maskW = Math.max(2400, Math.ceil(maxX - maskX + 400));
        var maskH = Math.max(1800, Math.ceil(maxY - maskY + 400));
        var svgEl = _el('sglEdgesSvg');
        if (svgEl) {
          var svgW = Math.max(1600, Math.ceil(maxX + 400));
          var svgH = Math.max(1200, Math.ceil(maxY + 400));
          _setAttrs(svgEl, {
            viewBox: '0 0 ' + svgW + ' ' + svgH,
            width: String(svgW),
            height: String(svgH)
          });
          if (svgEl.style) {
            svgEl.style.width = svgW + 'px';
            svgEl.style.height = svgH + 'px';
          }
        }

        for (var j = 0; j < computed.length; j++) {
          (function (item, idx) {
            var edge = item.edge;
            var pts = item.pts;
            var d = item.d;
            var kind = _edgeEffectiveKind(edge);

            // 1. Halo layer (6px knockout stroke)
            var haloPath = _createSvgEl('path');
            if (haloPath) {
              _setAttrs(haloPath, {
                'd': d,
                'class': 'sgl-edge-halo',
                'stroke': 'var(--sgl-halo)',
                'stroke-width': '6',
                'stroke-linecap': 'round',
                'fill': 'none',
                'data-edge-id': edge.id
              });
              haloG.appendChild(haloPath);
            }

            // Optional SVG bridge mask for wires crossing under subsequent wires
            var maskId = null;
            if (defsEl && idx < computed.length - 1) {
              maskId = 'sglCutout-' + edge.id;
              var maskEl = _createSvgEl('mask');
              if (maskEl) {
                _setAttrs(maskEl, {
                  id: maskId,
                  maskUnits: 'userSpaceOnUse',
                  x: String(maskX),
                  y: String(maskY),
                  width: String(maskW),
                  height: String(maskH)
                });
                var bgRect = _createSvgEl('rect');
                if (bgRect) {
                  _setAttrs(bgRect, {
                    x: String(maskX),
                    y: String(maskY),
                    width: String(maskW),
                    height: String(maskH),
                    fill: 'white'
                  });
                  maskEl.appendChild(bgRect);
                }
                for (var upper = idx + 1; upper < computed.length; upper++) {
                  var cutPath = _createSvgEl('path');
                  if (cutPath) {
                    _setAttrs(cutPath, {
                      d: computed[upper].d,
                      stroke: 'black',
                      'stroke-width': '7',
                      'stroke-linecap': 'round',
                      fill: 'none'
                    });
                    maskEl.appendChild(cutPath);
                  }
                }
                defsEl.appendChild(maskEl);
              }
            }

            // 2. Idle semantic layer
            var wireCls = 'sgl-edge-wire sgl-edge-wire--' + kind;
            if (state.selectedEdgeId === edge.id) wireCls += ' sgl-is-selected';
            var markerUrl = kind === 'cache' ? 'url(#sglArrowGreen)' : (kind === 'repair' ? 'url(#sglArrowAmber)' : 'url(#sglArrowInk)');
            var idlePath = _createSvgEl('path');
            if (idlePath) {
              var idleAttrs = {
                'd': d,
                'class': wireCls,
                'fill': 'none',
                'marker-end': markerUrl,
                'data-edge-id': edge.id,
                'data-edge-kind': kind
              };
              if (maskId) idleAttrs.mask = 'url(#' + maskId + ')';
              _setAttrs(idlePath, idleAttrs);
              idleG.appendChild(idlePath);
            }

            // 3. Active animated flow pulse layer (active edges ONLY)
            if (_isEdgeActive(edge)) {
              var activePath = _createSvgEl('path');
              if (activePath) {
                _setAttrs(activePath, {
                  'd': d,
                  'class': 'sgl-edge-active sgl-edge-active--' + kind,
                  'fill': 'none',
                  'data-edge-id': edge.id
                });
                activeG.appendChild(activePath);
              }
            }

            // 4. 14px invisible hit-target layer
            var hitPath = _createSvgEl('path');
            if (hitPath) {
              _setAttrs(hitPath, {
                'd': d,
                'class': 'sgl-edge-hit',
                'stroke': 'transparent',
                'stroke-width': '14',
                'fill': 'none',
                'pointer-events': 'stroke',
                'data-edge-id': edge.id
              });
              if (typeof hitPath.addEventListener === 'function') {
                hitPath.addEventListener('mouseenter', function () {
                  state.hoveredEdgeId = edge.id;
                  state.hoveredNodeId = null;
                  _applyHoverClasses();
                });
                hitPath.addEventListener('mouseleave', function () {
                  state.hoveredEdgeId = null;
                  _applyHoverClasses();
                });
                hitPath.addEventListener('click', function (ev) {
                  if (ev && ev.stopPropagation) ev.stopPropagation();
                  selectEdge(edge.id);
                });
                hitPath.addEventListener('dblclick', function (ev) {
                  if (ev && ev.stopPropagation) ev.stopPropagation();
                  if (ev && ev.preventDefault) ev.preventDefault();
                  var coords = _clientToCanvas(ev, _pathMidpoint(pts));
                  insertWaypoint(edge.id, coords.x, coords.y);
                });
              }
              hitG.appendChild(hitPath);
            }

            // 5. Labels midpoint pill layer
            var pillText = _edgeLabelText(edge, kind);
            if (pillText) {
              var mid = _pathMidpoint(pts);
              var pillW = Math.max(54, pillText.length * 6.6 + 16);
              var pillH = 20;
              var lblGroup = _createSvgEl('g');
              if (lblGroup) {
                _setAttrs(lblGroup, {
                  'class': 'sgl-edge-label',
                  'data-edge-id': edge.id,
                  'transform': 'translate(' + mid.x + ',' + mid.y + ')'
                });
                var rect = _createSvgEl('rect');
                if (rect) {
                  _setAttrs(rect, {
                    x: String(-Math.round(pillW / 2)),
                    y: String(-Math.round(pillH / 2)),
                    width: String(Math.round(pillW)),
                    height: String(pillH),
                    rx: '10',
                    'class': 'sgl-edge-pill-rect sgl-edge-pill-rect--' + kind
                  });
                  lblGroup.appendChild(rect);
                }
                var txt = _createSvgEl('text');
                if (txt) {
                  _setAttrs(txt, {
                    x: '0',
                    y: '0',
                    'class': 'sgl-edge-pill-text sgl-edge-pill-text--' + kind
                  });
                  txt.textContent = pillText;
                  lblGroup.appendChild(txt);
                }
                labelsG.appendChild(lblGroup);
              }
            }

            // Draggable waypoint knobs
            if (wpG && edge.routing && Array.isArray(edge.routing.waypoints)) {
              for (var w = 0; w < edge.routing.waypoints.length; w++) {
                (function (wpIdx) {
                  var wp = _sglNormPoint(edge.routing.waypoints[wpIdx]);
                  var knob = _createSvgEl('circle');
                  if (knob) {
                    _setAttrs(knob, {
                      cx: String(wp.x),
                      cy: String(wp.y),
                      r: '5',
                      'class': 'sgl-wp-handle',
                      'data-edge-id': edge.id,
                      'data-wp-index': String(wpIdx)
                    });
                    if (typeof knob.addEventListener === 'function') {
                      knob.addEventListener('mousedown', function (ev) {
                        if (ev && ev.stopPropagation) ev.stopPropagation();
                        if (ev && ev.altKey) {
                          edge.routing.waypoints.splice(wpIdx, 1);
                          renderEdges();
                          if (state.selectedEdgeId === edge.id) renderInspector();
                          return;
                        }
                        state.dragWp = { edgeId: edge.id, index: wpIdx };
                      });
                    }
                    wpG.appendChild(knob);
                  }
                })(w);
              }
            }
          })(computed[j], j);
        }

        _applyHoverClasses();
      }

      function _edgeLabelText(edge, kind) {
        if (edge.label === '') return '';
        if (edge.label !== null && edge.label !== undefined) {
          return _sglFormatScalar(edge.label, '');
        }
        if (_isEdgeActive(edge)) return 'RUNNING';
        if (kind === 'cache') return 'CACHE $0';
        if (kind === 'hitl') return 'HITL PAUSED';
        if (kind === 'repair') return 'on_fail · 1/3';
        return '';
      }

      function _clientToCanvas(ev, fallbackPt) {
        var wrap = _el('sglCanvasWrap');
        if (!ev || ev.clientX == null || ev.clientY == null || !wrap || typeof wrap.getBoundingClientRect !== 'function') {
          return fallbackPt || { x: 240, y: 192 };
        }
        var rect = wrap.getBoundingClientRect();
        if (!rect || (rect.width === 0 && rect.height === 0)) {
          return fallbackPt || { x: 240, y: 192 };
        }
        return {
          x: (ev.clientX - rect.left - state.panX) / (state.zoom || 1),
          y: (ev.clientY - rect.top - state.panY) / (state.zoom || 1)
        };
      }

      function insertWaypoint(edgeId, rawX, rawY) {
        var edges = (state.graph && state.graph.edges) || [];
        var wx = _sglSnap(rawX);
        var wy = _sglSnap(rawY);
        for (var i = 0; i < edges.length; i++) {
          if (edges[i].id === edgeId) {
            if (!edges[i].routing) edges[i].routing = { mode: 'smoothstep', radius: 12, corridor: 'inline', lane: 0, waypoints: [] };
            if (!Array.isArray(edges[i].routing.waypoints)) edges[i].routing.waypoints = [];
            edges[i].routing.waypoints.push({ x: wx, y: wy });
            state.selectedEdgeId = edgeId;
            state.selectedNodeId = null;
            renderEdges();
            renderInspector();
            return { x: wx, y: wy };
          }
        }
        return null;
      }

      function renderNodes() {
        var layer = _el('sglNodesLayer');
        if (!layer) return;
        _clearChildren(layer);
        var nodes = (state.graph && state.graph.nodes) || [];

        for (var i = 0; i < nodes.length; i++) {
          (function (node) {
            var r = _nodeRect(node);
            var cls = 'sgl-node';
            var st = String(node.status || '').toUpperCase();
            if (node.kind === 'repair') cls += ' sgl-node--repair';
            else if (node.kind === 'hitl_gate') cls += ' sgl-node--hitl';
            else if (st === 'CACHE_HIT') cls += ' sgl-node--cache';
            else if (st === 'FAIL') cls += ' sgl-node--verify-fail';
            if (state.selectedNodeId === node.id) cls += ' sgl-node--selected';

            var kindCls = 'sgl-node-kind';
            if (node.kind === 'skill' || node.kind === 'hitl_gate') kindCls += ' sgl-node-kind--ink';
            else if (node.kind === 'repair') kindCls += ' sgl-node-kind--amber';

            var rightCls = 'sgl-node-status--faint';
            if (st === 'CACHE_HIT') rightCls = 'sgl-node-status sgl-node-status--green';
            else if (st === 'FAIL') rightCls = 'sgl-node-status sgl-node-status--amber';
            else if (node.kind === 'repair') rightCls = 'sgl-node-status--amber-text';
            else if (st === 'PAUSED_HITL' || st === 'WAITING' || st === 'REBUILT') rightCls = 'sgl-node-status sgl-node-status--muted';

            var tagTxt = node.tag || String(node.kind || 'node').toUpperCase();
            var rightTxt = node.badge_right || node.status || '';

            var div = typeof document !== 'undefined' && typeof document.createElement === 'function'
              ? document.createElement('div')
              : null;
            if (!div) return;

            div.className = cls;
            _setAttrs(div, {
              'data-node-id': node.id,
              'data-kind': node.kind || 'skill'
            });
            if (div.dataset) {
              div.dataset.nodeId = node.id;
              div.dataset.kind = node.kind || 'skill';
            }
            if (div.style) {
              div.style.left = r.x + 'px';
              div.style.top = r.y + 'px';
              div.style.width = r.width + 'px';
              div.style.minHeight = r.height + 'px';
            }
            div.innerHTML =
              '<div class="sgl-node-top">' +
                '<span class="' + kindCls + '">' + _sglEsc(tagTxt) + '</span>' +
                '<span class="' + rightCls + '">' + _sglEsc(rightTxt) + '</span>' +
              '</div>' +
              '<div>' +
                '<div class="sgl-node-title">' + _sglEsc(node.title || node.id) + '</div>' +
                '<div class="sgl-node-sub">' + _sglEsc(node.subtitle || '') + '</div>' +
              '</div>';

            if (typeof div.addEventListener === 'function') {
              div.addEventListener('mouseenter', function () {
                state.hoveredNodeId = node.id;
                state.hoveredEdgeId = null;
                _applyHoverClasses();
              });
              div.addEventListener('mouseleave', function () {
                state.hoveredNodeId = null;
                _applyHoverClasses();
              });
              div.addEventListener('mousedown', function (ev) {
                if (ev && ev.stopPropagation) ev.stopPropagation();
                var t = ev && ev.target;
                if (t && typeof t.closest === 'function' && t.closest('button, input, select, textarea, a')) {
                  selectNode(node.id);
                  return;
                }
                selectNode(node.id);
                var z = state.zoom || 1;
                state.dragNodeId = node.id;
                state.dragNodeOffsetX = ((ev && ev.clientX) || 0) / z - r.x;
                state.dragNodeOffsetY = ((ev && ev.clientY) || 0) / z - r.y;
              });
              div.addEventListener('click', function (ev) {
                if (ev && ev.stopPropagation) ev.stopPropagation();
                selectNode(node.id);
              });
            }

            layer.appendChild(div);
          })(nodes[i]);
        }
      }

      function renderPortals() {
        var layer = _el('sglPortalsLayer');
        if (!layer) return;
        _clearChildren(layer);
        var nodesById = _nodesMap();
        var edges = (state.graph && state.graph.edges) || [];

        for (var i = 0; i < edges.length; i++) {
          (function (edge) {
            if (!_isPortalEdge(edge)) return;
            var fromId = edge.from && edge.from.node;
            var toId = edge.to && edge.to.node;
            var src = nodesById[fromId];
            var dst = nodesById[toId];
            if (!src || !dst || typeof document === 'undefined' || typeof document.createElement !== 'function') return;

            var sr = _nodeRect(src);
            var dr = _nodeRect(dst);

            var emitBtn = document.createElement('button');
            emitBtn.type = 'button';
            emitBtn.className = 'sgl-portal-pill sgl-portal-pill--emit';
            _setAttrs(emitBtn, {
              'data-sgl-action': 'jump-portal',
              'data-portal-target': toId,
              'data-edge-id': edge.id
            });
            if (emitBtn.dataset) {
              emitBtn.dataset.sglAction = 'jump-portal';
              emitBtn.dataset.portalTarget = toId;
              emitBtn.dataset.edgeId = edge.id;
            }
            if (emitBtn.style) {
              emitBtn.style.left = sr.x + 'px';
              emitBtn.style.top = (sr.y + sr.height + 10) + 'px';
            }
            emitBtn.innerHTML = '&#x2197; PORTAL: ' + _sglEsc(toId);
            if (typeof emitBtn.addEventListener === 'function') {
              emitBtn.addEventListener('click', function (ev) {
                if (ev && ev.stopPropagation) ev.stopPropagation();
                jumpToPortalTarget(toId, edge.id);
              });
            }
            layer.appendChild(emitBtn);

            var recvBtn = document.createElement('button');
            recvBtn.type = 'button';
            recvBtn.className = 'sgl-portal-pill sgl-portal-pill--recv';
            _setAttrs(recvBtn, {
              'data-sgl-action': 'jump-portal',
              'data-portal-target': fromId,
              'data-edge-id': edge.id
            });
            if (recvBtn.dataset) {
              recvBtn.dataset.sglAction = 'jump-portal';
              recvBtn.dataset.portalTarget = fromId;
              recvBtn.dataset.edgeId = edge.id;
            }
            if (recvBtn.style) {
              recvBtn.style.left = (dr.x + dr.width - 128) + 'px';
              recvBtn.style.top = Math.max(8, dr.y - 32) + 'px';
            }
            recvBtn.innerHTML = '&#x2198; FROM: ' + _sglEsc(fromId);
            if (typeof recvBtn.addEventListener === 'function') {
              recvBtn.addEventListener('click', function (ev) {
                if (ev && ev.stopPropagation) ev.stopPropagation();
                jumpToPortalTarget(fromId, edge.id);
              });
            }
            layer.appendChild(recvBtn);
          })(edges[i]);
        }
      }

      function renderSkillsPalette() {
        var list = _el('sglSkillList');
        if (!list) return;
        _clearChildren(list);

        var q = String(state.filterText || '').trim().toLowerCase();
        for (var i = 0; i < state.skills.length; i++) {
          (function (sk) {
            var name = String(sk.name || '');
            var desc = String(sk.description || '');
            if (q && name.toLowerCase().indexOf(q) === -1 && desc.toLowerCase().indexOf(q) === -1) {
              return;
            }
            var risk = String(sk.risk || 'SAFE').toUpperCase();
            var badgeCls = risk === 'GATED' ? 'sgl-risk-badge--gated' : (risk === 'REVIEW' ? 'sgl-risk-badge--review' : 'sgl-risk-badge--safe');
            if (typeof document === 'undefined' || typeof document.createElement !== 'function') return;
            var btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'sgl-skill-card';
            _setAttrs(btn, {
              'data-skill-name': name,
              'data-sgl-action': 'insert-skill'
            });
            if (btn.dataset) {
              btn.dataset.skillName = name;
              btn.dataset.sglAction = 'insert-skill';
            }
            btn.innerHTML =
              '<div class="sgl-skill-row">' +
                '<span class="sgl-skill-name">' + _sglEsc(name) + '</span>' +
                '<span class="sgl-risk-badge ' + badgeCls + '">' + _sglEsc(risk) + '</span>' +
              '</div>' +
              '<div class="sgl-skill-desc">' + _sglEsc(desc) + '</div>';
            if (typeof btn.addEventListener === 'function') {
              btn.addEventListener('click', function () {
                insertSkillNode(sk);
              });
            }
            list.appendChild(btn);
          })(state.skills[i]);
        }
      }

      function renderTelemetryAndBudget() {
        var titleEl = _el('sglGraphTitle');
        if (titleEl) titleEl.textContent = (state.graph && state.graph.id) || state.activeGraphId;

        var selEl = _el('sglGraphSelect');
        if (selEl && state.graphs.length > 0 && typeof document !== 'undefined' && typeof document.createElement === 'function') {
          _clearChildren(selEl);
          for (var g = 0; g < state.graphs.length; g++) {
            var opt = document.createElement('option');
            opt.value = state.graphs[g].id;
            opt.textContent = state.graphs[g].id;
            if (state.graphs[g].id === state.activeGraphId) opt.selected = true;
            selEl.appendChild(opt);
          }
          selEl.value = state.activeGraphId;
        }

        var plan = state.planResult || {};
        var run = state.runResult || {};
        var totalNodes = (state.graph && state.graph.nodes) ? state.graph.nodes.length : 0;
        var dirtyCount = Array.isArray(plan.dirty_nodes) ? plan.dirty_nodes.length : 0;
        var cacheCount = Array.isArray(plan.cache_hits) ? plan.cache_hits.length : 0;
        var estSpend = Number(plan.est_spend_tincan != null ? plan.est_spend_tincan : 0);
        var budgetCap = Number(plan.budget_cap != null ? plan.budget_cap : ((state.graph && state.graph.budget_cap != null) ? state.graph.budget_cap : 25.0));
        var saved = Number(plan.saved_tincan != null ? plan.saved_tincan : (run.saved_tincan != null ? run.saved_tincan : 0));

        var errText = _sglFormatScalar(state.lastError || run.error || '', '');
        var errBanner = _el('sglErrorBanner');
        if (errBanner) {
          errBanner.textContent = errText;
          if (errBanner.classList) {
            errBanner.classList.toggle('hidden', !errText);
          }
        }

        var rootVal = _sglFormatScalar(
          plan.merkle_root || run.merkle_root || (state.graph && state.graph.merkle_root) || 'unplanned',
          'unplanned'
        );
        var merkleRootEl = _el('sglMerkleRootTag');
        if (merkleRootEl) merkleRootEl.textContent = 'MERKLE ROOT: ' + rootVal;

        var pillText = _el('sglMerklePillText');
        var dotEl = _el('sglMerkleDot');
        if (pillText) {
          if (errText || run.status === 'ERROR') pillText.textContent = 'ERROR';
          else if (run.status === 'PAUSED_HITL') pillText.textContent = 'MERKLE SYNCED';
          else if (run.status === 'ABORTED') pillText.textContent = 'RUN ABORTED';
          else pillText.textContent = 'MERKLE SYNCED';
        }
        if (dotEl && dotEl.classList) {
          dotEl.classList.remove('sgl-dot--green', 'sgl-dot--amber');
          dotEl.classList.add((errText || run.status === 'ABORTED' || run.status === 'ERROR') ? 'sgl-dot--amber' : 'sgl-dot--green');
        }

        var guardEl = _el('sglLoopGuardPill');
        if (guardEl) {
          var iterN = state.runResult ? 1 : 0;
          if (run.iterations && typeof run.iterations === 'object') {
            var vals = Object.values(run.iterations);
            if (vals.length > 0) iterN = Math.max.apply(null, vals);
          }
          guardEl.textContent = 'LOOP GUARD: ' + iterN + '/3 · NO OSCILLATION';
        }

        var dirtyEl = _el('sglBlastDirty');
        if (dirtyEl) {
          var gatedTxt = plan.requires_hitl ? ' (GATED)' : '';
          dirtyEl.textContent = dirtyCount + ' / ' + Math.max(dirtyCount, totalNodes ? Math.min(totalNodes, dirtyCount || 3) : 3) + gatedTxt;
        }
        var cacheEl = _el('sglBlastCache');
        if (cacheEl) cacheEl.textContent = cacheCount + ' ($0.00)';
        var spendEl = _el('sglBlastSpend');
        if (spendEl) spendEl.textContent = estSpend.toFixed(1) + ' $TINCAN';
        var capEl = _el('sglBlastCap');
        if (capEl) capEl.textContent = budgetCap.toFixed(1) + ' $TINCAN';

        var barFill = _el('sglBudgetBarFill');
        if (barFill && barFill.style) {
          var pct = budgetCap > 0 ? Math.min(100, Math.max(estSpend > 0 ? 4 : 0, Math.round((estSpend / budgetCap) * 100))) : 0;
          barFill.style.width = pct + '%';
        }

        var savingsEl = _el('sglInspSavingsVal');
        if (savingsEl) {
          var denom = saved + estSpend;
          var savePct = denom > 0 ? Math.round((saved / denom) * 100) : 0;
          savingsEl.textContent = saved.toFixed(1) + ' $TINCAN saved (' + savePct + '%)';
        }
      }

      function renderInspector() {
        var inspEl = _el('sglInspector');
        var titleEl = _el('sglInspTitle');
        var subEl = _el('sglInspSubtitle');
        var sigEl = _el('sglInspSig');
        var trustEl = _el('sglInspTrust');
        var flagsEl = _el('sglInspFlags');
        var shellEl = _el('sglInspShellGate');
        var edgeIrEl = _el('sglInspEdgeIr');
        var hitlCard = _el('sglInspHitlCard');
        var hitlChan = _el('sglInspHitlChannel');
        var approveBtn = _el('sglHitlApproveBtn');
        var abortBtn = _el('sglHitlAbortBtn');

        if (inspEl && inspEl.classList) inspEl.classList.remove('hidden');

        var run = state.runResult || {};
        var errText = _sglFormatScalar(state.lastError || run.error || '', '');
        if (hitlChan) {
          var ch = (state.graph && state.graph.channel) || '#architecture';
          if (run.error || (errText && run.status !== 'PAUSED_HITL')) {
            hitlChan.textContent = 'Error: ' + (run.error ? _sglFormatScalar(run.error, '') : errText);
          } else if (run.status === 'COMPLETED') {
            hitlChan.textContent = 'Approved & completed in Talk ' + ch + '.';
          } else if (run.status === 'ABORTED') {
            hitlChan.textContent = 'Aborted in Talk ' + ch + '.';
          } else {
            hitlChan.textContent = 'Mirrored to Talk ' + ch + '.';
          }
        }
        var canResume = run.status === 'PAUSED_HITL' && !run.error;
        if (approveBtn) approveBtn.disabled = !canResume;
        if (abortBtn) abortBtn.disabled = !canResume;
        if (hitlCard && hitlCard.classList) {
          hitlCard.classList.toggle('sgl-insp-card--thick', canResume);
        }

        if (state.selectedEdgeId) {
          var edges = (state.graph && state.graph.edges) || [];
          var selEdge = null;
          for (var e = 0; e < edges.length; e++) {
            if (edges[e].id === state.selectedEdgeId) { selEdge = edges[e]; break; }
          }
          if (selEdge) {
            if (titleEl) titleEl.textContent = selEdge.id;
            if (subEl) subEl.textContent = 'EDGE IR · ' + (selEdge.from ? selEdge.from.node : '') + ' -> ' + (selEdge.to ? selEdge.to.node : '');
            if (sigEl) sigEl.textContent = 'kind: ' + (selEdge.kind || 'data') + ' · mode: ' + ((selEdge.routing && selEdge.routing.mode) || 'smoothstep');
            if (trustEl) {
              trustEl.textContent = '';
              if (trustEl.classList) trustEl.classList.add('hidden');
            }
            if (flagsEl) {
              flagsEl.textContent = '';
              if (flagsEl.classList) flagsEl.classList.add('hidden');
            }
            if (shellEl) {
              shellEl.textContent = '';
              if (shellEl.classList) shellEl.classList.add('hidden');
            }
            if (hitlCard && hitlCard.classList && !errText && !canResume) {
              hitlCard.classList.add('hidden');
            }
            if (edgeIrEl) {
              edgeIrEl.textContent = JSON.stringify({
                kind: selEdge.kind,
                routing: selEdge.routing || {},
                program: selEdge.program || {}
              }, null, 2);
              if (edgeIrEl.classList) edgeIrEl.classList.remove('hidden');
            }
            return;
          }
        }

        if (edgeIrEl && edgeIrEl.classList) edgeIrEl.classList.add('hidden');
        if (trustEl && trustEl.classList) trustEl.classList.remove('hidden');
        if (flagsEl && flagsEl.classList) flagsEl.classList.remove('hidden');
        if (shellEl && shellEl.classList) shellEl.classList.remove('hidden');
        if (hitlCard && hitlCard.classList) hitlCard.classList.remove('hidden');

        var nodesById = _nodesMap();
        var node = nodesById[state.selectedNodeId] || (state.graph && state.graph.nodes && state.graph.nodes[0]);
        if (!node) {
          if (titleEl) titleEl.textContent = '';
          if (subEl) subEl.textContent = '';
          if (sigEl) sigEl.textContent = 'sig: —';
          if (trustEl) trustEl.textContent = '● SKILL.sig: —';
          if (flagsEl) flagsEl.textContent = '● Prompt Injection: 0 flags';
          if (shellEl) shellEl.textContent = '● Downstream Shell: None';
          return;
        }

        if (titleEl) titleEl.textContent = _sglFormatScalar(node.id || node.title, '');
        if (subEl) {
          var subPart = _sglFormatScalar(node.checkpoint || node.subtitle || node.skill || '', '');
          subEl.textContent = String(node.kind || 'skill').toUpperCase().replace('_', ' ') + (subPart ? ' · ' + subPart : '');
        }
        if (sigEl) sigEl.textContent = 'sig: ' + _sglFormatScalar(node.sig, '9f2c8a14e7b03d91...');
        if (trustEl) trustEl.textContent = '● SKILL.sig: ' + _sglFormatScalar(node.trust, 'ED25519 VERIFIED');
        var fCount = Array.isArray(node.audit_flags) ? node.audit_flags.length : 0;
        if (flagsEl) flagsEl.textContent = '● Prompt Injection: ' + fCount + ' flags';
        if (shellEl) shellEl.textContent = '● Downstream Shell: ' + _sglFormatScalar(node.shell_gate, 'HITL Gated');
      }

      function renderAll() {
        for (var gi = 0; gi < state.graphs.length; gi++) {
          _normalizeGraph(state.graphs[gi]);
        }
        if (state.graph) _normalizeGraph(state.graph);
        renderSkillsPalette();
        renderTelemetryAndBudget();
        renderNodes();
        renderPortals();
        renderEdges();
        renderInspector();
      }

      function selectNode(nodeId) {
        state.selectedNodeId = nodeId;
        state.selectedEdgeId = null;
        renderNodes();
        renderEdges();
        renderInspector();
      }

      function selectEdge(edgeId) {
        state.selectedEdgeId = edgeId;
        state.selectedNodeId = null;
        renderNodes();
        renderEdges();
        renderInspector();
      }

      function jumpToPortalTarget(nodeId, edgeId) {
        state.selectedNodeId = nodeId;
        state.selectedEdgeId = null;
        var nodesById = _nodesMap();
        var targetNode = nodesById[nodeId];
        if (targetNode) {
          var r = _nodeRect(targetNode);
          var wrap = _el('sglCanvasWrap');
          var vw = 760;
          var vh = 580;
          if (wrap && typeof wrap.getBoundingClientRect === 'function') {
            var rect = wrap.getBoundingClientRect();
            if (rect && rect.width > 0 && rect.height > 0) {
              vw = rect.width;
              vh = rect.height;
            }
          }
          var z = state.zoom || 1;
          var cx = r.x + r.width / 2;
          var cy = r.y + r.height / 2;
          state.panX = Math.round(vw / 2 - cx * z);
          state.panY = Math.round(vh / 2 - cy * z);
          _applyViewportTransform();
        }
        renderNodes();
        renderEdges();
        renderInspector();
      }

      function selectGraph(chosen) {
        for (var i = 0; i < state.graphs.length; i++) {
          var gCandidate = _normalizeGraph(state.graphs[i]);
          if (gCandidate && gCandidate.id === chosen) {
            var prevId = state.activeGraphId;
            state.activeGraphId = chosen;
            state.graph = gCandidate;
            state.planResult = null;
            state.runResult = null;
            state.activeRunId = null;
            state.lastError = null;
            state.mutatedIds = [];
            state.selectedEdgeId = null;
            state.hoveredNodeId = null;
            state.hoveredEdgeId = null;
            var gNodes = (state.graph && state.graph.nodes) || [];
            state.selectedNodeId = gNodes.length > 0 ? gNodes[0].id : null;
            var selEl = _el('sglGraphSelect');
            if (selEl) selEl.value = chosen;
            var cmdEl = _el('sglCommandInput');
            if (cmdEl && typeof cmdEl.value === 'string' && prevId) {
              var trimmedCmd = cmdEl.value.trim();
              var escapedPrev = prevId.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
              var stdRe = new RegExp('^(/loop\\s+(?:run|plan)\\s+)' + escapedPrev + '(\\s|$)');
              if (stdRe.test(trimmedCmd)) {
                cmdEl.value = trimmedCmd.replace(stdRe, '$1' + chosen + '$2');
              }
            }
            renderAll();
            return state.graph;
          }
        }
        return null;
      }

      function insertSkillNode(skill) {
        if (!state.graph) return null;
        var skName = (skill && skill.name) || 'custom-skill';
        var baseId = skName.replace(/[^a-zA-Z0-9_]+/g, '_');
        var count = (state.graph.nodes || []).length;
        var newId = baseId + '_' + (count + 1);
        var x = _sglSnap(120 + (count % 3) * 240);
        var y = _sglSnap(168 + Math.floor(count / 3) * 144);
        var newNode = {
          id: newId,
          kind: 'skill',
          skill: skName,
          title: newId + ' (' + skName + ')',
          subtitle: (skill && skill.description) || skName,
          tag: 'SKILL',
          badge_right: 'REBUILT',
          status: 'REBUILT',
          trust: (skill && skill.trust) || 'TOFU_PINNED',
          audit_flags: (skill && skill.audit_flags) || [],
          shell_gate: (skill && skill.risk === 'GATED') ? 'HITL Gated' : 'None',
          sig: 'new_' + newId,
          ui: { x: x, y: y, width: 220, height: 112 }
        };
        state.graph.nodes.push(newNode);
        if (state.selectedNodeId) {
          state.graph.edges.push({
            id: 'e_' + state.selectedNodeId + '_to_' + newId,
            from: { node: state.selectedNodeId, port: 'out' },
            to: { node: newId, port: 'in' },
            kind: 'data',
            routing: { mode: 'smoothstep', radius: 12, corridor: 'inline', lane: 0, waypoints: [] },
            program: { condition: null, transform: null, on_traverse: null },
            label: null
          });
        }
        state.mutatedIds.push(newId);
        state.selectedNodeId = newId;
        renderAll();
        return newNode;
      }

      function addControlNode(kind) {
        if (!state.graph) return null;
        var count = (state.graph.nodes || []).length;
        var labelMap = {
          verify: { prefix: 'verify', tag: 'VERIFY', sub: 'Assertion check', badge: 'READY' },
          repair: { prefix: 'repair', tag: 'CYCLIC REPAIR LOOP', sub: 'Bounded patcher', badge: 'iter 0/3' },
          hitl_gate: { prefix: 'hitl_gate', tag: 'HITL GATE', sub: 'Approve before continue?', badge: 'GATED' },
          fan_in: { prefix: 'fan_in', tag: 'FAN-IN', sub: 'Join upstream branches', badge: 'SYNC' }
        };
        var meta = labelMap[kind] || labelMap.verify;
        var newId = meta.prefix + '_' + (count + 1);
        var x = _sglSnap(144 + (count % 3) * 240);
        var y = _sglSnap(192 + Math.floor(count / 3) * 144);
        var node = {
          id: newId,
          kind: kind,
          title: newId,
          subtitle: meta.sub,
          tag: meta.tag,
          badge_right: meta.badge,
          status: 'READY',
          sig: 'ctrl_' + newId,
          trust: 'BUILTIN',
          audit_flags: [],
          shell_gate: kind === 'hitl_gate' ? 'HITL Gated' : 'None',
          ui: { x: x, y: y, width: 224, height: 112 }
        };
        state.graph.nodes.push(node);
        if (state.selectedNodeId) {
          state.graph.edges.push({
            id: 'e_' + state.selectedNodeId + '_to_' + newId,
            from: { node: state.selectedNodeId, port: 'out' },
            to: { node: newId, port: 'in' },
            kind: kind === 'hitl_gate' ? 'hitl' : (kind === 'repair' ? 'repair' : 'data'),
            routing: { mode: 'smoothstep', radius: 12, corridor: 'inline', lane: 0, waypoints: [] },
            program: { condition: null, transform: null, on_traverse: null },
            label: null
          });
        }
        state.mutatedIds.push(newId);
        state.selectedNodeId = newId;
        renderAll();
        return node;
      }

      function _applyPlanResult(plan) {
        if (!plan || typeof plan !== 'object') return;
        state.planResult = plan;
        var nodes = (state.graph && state.graph.nodes) || [];
        var planNodes = plan.nodes || {};
        for (var i = 0; i < nodes.length; i++) {
          var pn = planNodes[nodes[i].id];
          if (pn) {
            if (pn.sig) nodes[i].sig = pn.sig;
            if (pn.status) {
              nodes[i].status = pn.status;
              nodes[i].badge_right = pn.status === 'CACHE_HIT' ? 'CACHE HIT · $0' : 'REBUILT';
            }
          }
        }
        renderAll();
      }

      function _applyRunResult(run) {
        if (!run || typeof run !== 'object') return;
        state.runResult = run;
        if (run.run_id) state.activeRunId = run.run_id;
        var nodes = (state.graph && state.graph.nodes) || [];
        var ns = run.node_states || {};
        for (var i = 0; i < nodes.length; i++) {
          var st = ns[nodes[i].id];
          if (st && st.status) {
            nodes[i].status = st.status;
            nodes[i].badge_right = st.badge || st.status;
          } else if (run.status === 'COMPLETED' && nodes[i].kind === 'hitl_gate') {
            nodes[i].status = 'APPROVED';
            nodes[i].badge_right = 'APPROVED';
          } else if (run.status === 'ABORTED' && nodes[i].kind === 'hitl_gate') {
            nodes[i].status = 'ABORTED';
            nodes[i].badge_right = 'ABORTED';
          }
        }
        if (run.status === 'PAUSED_HITL' && run.paused_at_node) {
          state.selectedNodeId = run.paused_at_node;
          state.selectedEdgeId = null;
        }
        renderAll();
      }

      function parseCommandInput(raw) {
        var text = String(raw || '').trim();
        if (!text) {
          return { action: 'noop', error: 'Empty command' };
        }
        var tokens = text.split(/\s+/);
        var action = 'run';
        var graphId = state.activeGraphId;
        var budgetCap = (state.graph && state.graph.budget_cap != null) ? Number(state.graph.budget_cap) : 25.0;
        var channel = '#architecture';

        for (var i = 0; i < tokens.length; i++) {
          var tok = tokens[i];
          if (tok === 'plan') action = 'plan';
          else if (tok === 'run') action = 'run';
          else if (tok === '--budget' && i + 1 < tokens.length) {
            var b = parseFloat(tokens[++i]);
            if (Number.isFinite(b) && b >= 0) budgetCap = b;
          } else if (tok === '--hitl' && i + 1 < tokens.length) {
            channel = tokens[++i];
          } else if (tok.indexOf('loop:') === 0 || _hasLoadedGraph(tok)) {
            graphId = tok;
          }
        }
        return { action: action, graphId: graphId, budgetCap: budgetCap, channel: channel };
      }

      function _hasLoadedGraph(graphId) {
        if (!graphId || !Array.isArray(state.graphs)) return false;
        for (var i = 0; i < state.graphs.length; i++) {
          if (state.graphs[i] && state.graphs[i].id === graphId) return true;
        }
        return false;
      }

      function _resolveTargetGraphId(explicitId) {
        var targetId = explicitId || state.activeGraphId;
        if (targetId && targetId !== state.activeGraphId && _hasLoadedGraph(targetId)) {
          selectGraph(targetId);
        }
        return targetId;
      }

      function _isOfflineFallbackStatus(status) {
        return status === 404 || status === 405 || status === 501;
      }

      function _isNonJsonPayload(data) {
        if (!data || typeof data !== 'object' || Array.isArray(data)) return true;
        return typeof data._rawText === 'string';
      }

      async function _parseResponseSafe(res) {
        if (!res) return { _rawText: '', _emptyBody: true };
        if (typeof res.text === 'function') {
          var rawText = '';
          try {
            rawText = await res.text();
          } catch (readErr) {
            return { _rawText: '', _readError: true };
          }
          if (!rawText || !String(rawText).trim()) {
            return { _rawText: String(rawText || ''), _emptyBody: true };
          }
          try {
            return JSON.parse(rawText);
          } catch (parseErr) {
            return { _rawText: rawText };
          }
        }
        if (typeof res.json === 'function') {
          try {
            var parsed = await res.json();
            if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
              return { _rawText: '', _emptyBody: true };
            }
            return parsed;
          } catch (jsonErr) {
            return { _rawText: '' };
          }
        }
        return { _rawText: '', _emptyBody: true };
      }

      function _surfaceError(errMsg, opts) {
        var msg = _sglFormatScalar(errMsg, 'Request failed');
        state.lastError = msg;
        if (opts && opts.isRunError) {
          if (state.runResult && typeof state.runResult === 'object') {
            state.runResult = Object.assign({}, state.runResult, { error: msg, status: 'ERROR' });
          } else {
            state.runResult = { status: 'ERROR', error: msg };
          }
        }
        renderTelemetryAndBudget();
        renderInspector();
        return { ok: false, error: msg };
      }

      function _localPlanFallback() {
        var nodes = (state.graph && state.graph.nodes) || [];
        var dirty = [];
        var hits = [];
        for (var i = 0; i < nodes.length; i++) {
          var n = nodes[i];
          if (state.mutatedIds.indexOf(n.id) !== -1 || n.status !== 'CACHE_HIT') {
            dirty.push(n.id);
          } else {
            hits.push(n.id);
          }
        }
        return {
          graph_id: state.activeGraphId,
          merkle_root: (state.graph && state.graph.merkle_root) || '#9f2c8a',
          dirty_nodes: dirty,
          cache_hits: hits,
          blast_radius: dirty.length,
          blast_threshold: (state.graph && state.graph.blast_threshold) || 2,
          requires_hitl: dirty.length > ((state.graph && state.graph.blast_threshold) || 2),
          est_spend_tincan: 4.2,
          saved_tincan: 6.8,
          budget_cap: (state.graph && state.graph.budget_cap != null) ? Number(state.graph.budget_cap) : 25.0
        };
      }

      async function planGraph(mutatedIds, opts) {
        var mut = Array.isArray(mutatedIds) ? mutatedIds : state.mutatedIds;
        var targetGraphId = _resolveTargetGraphId(opts && opts.graph_id);
        var payload = {
          graph_id: targetGraphId,
          mutated_ids: mut
        };
        if (targetGraphId === state.activeGraphId) {
          payload.graph = state.graph;
        }
        var shouldFallback = typeof fetch !== 'function';
        if (typeof fetch === 'function') {
          var res = null;
          try {
            res = await fetch('/api/sgl/plan', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify(payload)
            });
          } catch (err) {
            shouldFallback = true;
          }
          if (res) {
            if (_isOfflineFallbackStatus(res.status)) {
              shouldFallback = true;
            } else {
              var data = await _parseResponseSafe(res);
              if (res.ok && _isNonJsonPayload(data)) {
                return _surfaceError('Invalid non-JSON server response');
              }
              if (res.ok && data && data.ok !== false) {
                state.usingSeedState = false;
                state.lastError = null;
                if (state.runResult && state.runResult.status === 'ERROR') {
                  state.runResult = null;
                }
                var plan = (data && data.plan) || data;
                _applyPlanResult(plan);
                return plan;
              }
              var errMsg = (data && data.error) ? _sglFormatScalar(data.error, 'Plan failed') : ('HTTP ' + (res.status || 500));
              return _surfaceError(errMsg);
            }
          }
        }
        if (shouldFallback) {
          state.lastError = null;
          if (state.runResult && state.runResult.status === 'ERROR') {
            state.runResult = null;
          }
          var fallback = _localPlanFallback();
          _applyPlanResult(fallback);
          return fallback;
        }
        return _surfaceError('Plan failed');
      }

      async function runGraph(opts) {
        var targetGraphId = _resolveTargetGraphId(opts && opts.graph_id);
        var budgetCap = (opts && opts.budget_cap != null)
          ? opts.budget_cap
          : ((state.graph && state.graph.budget_cap != null) ? Number(state.graph.budget_cap) : 25.0);
        var channel = (opts && opts.channel) || (state.graph && state.graph.channel) || '#architecture';
        if (state.graph) state.graph.channel = channel;

        var payload = {
          graph_id: targetGraphId,
          budget_cap: budgetCap,
          mutated_ids: state.mutatedIds,
          channel: channel
        };
        if (targetGraphId === state.activeGraphId) {
          payload.graph = state.graph;
        }

        var shouldFallback = typeof fetch !== 'function';
        if (typeof fetch === 'function') {
          var res = null;
          try {
            res = await fetch('/api/sgl/run', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify(payload)
            });
          } catch (err) {
            shouldFallback = true;
          }
          if (res) {
            if (_isOfflineFallbackStatus(res.status)) {
              shouldFallback = true;
            } else {
              var data = await _parseResponseSafe(res);
              if (res.ok && _isNonJsonPayload(data)) {
                return _surfaceError('Invalid non-JSON server response', { isRunError: true });
              }
              if (res.ok && data && data.ok !== false) {
                state.usingSeedState = false;
                state.lastError = null;
                var run = (data && data.run) || data;
                _applyRunResult(run);
                return run;
              }
              var errMsg = (data && data.error) ? _sglFormatScalar(data.error, 'Run failed') : ('HTTP ' + (res.status || 500));
              return _surfaceError(errMsg, { isRunError: true });
            }
          }
        }
        if (shouldFallback) {
          state.lastError = null;
          var fallbackRun = {
            run_id: 'r-042',
            graph_id: targetGraphId,
            status: 'PAUSED_HITL',
            merkle_root: (state.graph && state.graph.merkle_root) || '#9f2c8a',
            paused_at_node: 'human_signoff',
            checkpoint_path: '.space/runs/r-042.json',
            total_spend_tincan: 0.0,
            saved_tincan: 6.8,
            node_states: {},
            edge_states: {},
            iterations: { lint_design: 1 }
          };
          _applyRunResult(fallbackRun);
          return fallbackRun;
        }
        return _surfaceError('Run failed', { isRunError: true });
      }

      async function resumeRun(decision) {
        var runId = (state.runResult && state.runResult.run_id) || state.activeRunId || 'r-042';
        var dec = decision === 'abort' ? 'abort' : 'approve';
        var shouldFallback = typeof fetch !== 'function';
        if (typeof fetch === 'function') {
          var res = null;
          try {
            res = await fetch('/api/sgl/runs/' + encodeURIComponent(runId) + '/resume', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ decision: dec })
            });
          } catch (err) {
            if (!state.usingSeedState && state.runResult && state.runResult.status === 'PAUSED_HITL') {
              return _surfaceError((err && err.message) ? err.message : 'Network error during resume', { isRunError: false });
            }
            shouldFallback = true;
          }
          if (res) {
            if (_isOfflineFallbackStatus(res.status)) {
              shouldFallback = true;
            } else {
              var data = await _parseResponseSafe(res);
              var preservePaused = Boolean(state.runResult && state.runResult.status === 'PAUSED_HITL');
              if (res.ok && _isNonJsonPayload(data)) {
                return _surfaceError('Invalid non-JSON server response', { isRunError: !preservePaused });
              }
              if (res.ok && data && data.ok !== false) {
                state.usingSeedState = false;
                state.lastError = null;
                var run = (data && data.run) || data;
                _applyRunResult(run);
                return run;
              }
              var errMsg = (data && data.error) ? _sglFormatScalar(data.error, 'Resume failed') : ('HTTP ' + (res.status || 500));
              return _surfaceError(errMsg, { isRunError: !preservePaused });
            }
          }
        }
        if (shouldFallback) {
          state.lastError = null;
          var nextStatus = dec === 'abort' ? 'ABORTED' : 'COMPLETED';
          var fallbackResumed = Object.assign({}, state.runResult || {}, {
            run_id: runId,
            status: nextStatus,
            paused_at_node: null
          });
          _applyRunResult(fallbackResumed);
          return fallbackResumed;
        }
        return _surfaceError('Resume failed', { isRunError: true });
      }

      async function refreshData() {
        if (typeof fetch !== 'function') {
          renderAll();
          return;
        }
        try {
          var skRes = await fetch('/api/skills');
          if (skRes && skRes.ok) {
            var skData = await _parseResponseSafe(skRes);
            if (skData && !_isNonJsonPayload(skData) && skData.ok !== false && Array.isArray(skData.skills) && skData.skills.length > 0) {
              state.skills = skData.skills;
            }
          }
        } catch (err1) {}
        try {
          var grRes = await fetch('/api/sgl/graphs');
          if (grRes && grRes.ok) {
            var grData = await _parseResponseSafe(grRes);
            if (grData && !_isNonJsonPayload(grData) && grData.ok !== false && Array.isArray(grData.graphs) && grData.graphs.length > 0) {
              var prevActiveId = state.activeGraphId;
              for (var gn = 0; gn < grData.graphs.length; gn++) {
                _normalizeGraph(grData.graphs[gn]);
              }
              state.graphs = grData.graphs;
              var firstId = grData.graphs[0] && grData.graphs[0].id;
              var chosenId = (prevActiveId && _hasLoadedGraph(prevActiveId)) ? prevActiveId : firstId;
              var shouldResetSeed = Boolean(
                !state.activeRunId ||
                state.activeRunId === 'r-042' ||
                (state.runResult && state.runResult.run_id === 'r-042') ||
                state.usingSeedState ||
                (chosenId && chosenId !== prevActiveId)
              );
              state.usingSeedState = false;
              if (chosenId && shouldResetSeed) {
                selectGraph(chosenId);
                return;
              }
              if (chosenId) {
                for (var gc = 0; gc < state.graphs.length; gc++) {
                  if (state.graphs[gc] && state.graphs[gc].id === chosenId) {
                    state.graph = state.graphs[gc];
                    state.activeGraphId = chosenId;
                    break;
                  }
                }
              } else {
                state.graph = grData.graphs[0];
                state.activeGraphId = firstId || prevActiveId;
              }
              var curNodes = (state.graph && state.graph.nodes) || [];
              var foundSel = false;
              for (var sn = 0; sn < curNodes.length; sn++) {
                if (curNodes[sn] && curNodes[sn].id === state.selectedNodeId) {
                  foundSel = true;
                  break;
                }
              }
              if (!foundSel) {
                state.selectedNodeId = curNodes.length > 0 ? curNodes[0].id : null;
              }
            }
          }
        } catch (err2) {}
        renderAll();
      }

      function openScanModal() {
        var modal = _el('sglScanModal');
        var errEl = _el('sglScanError');
        var okEl = _el('sglScanSuccess');
        if (errEl && errEl.classList) errEl.classList.add('hidden');
        if (okEl && okEl.classList) okEl.classList.add('hidden');
        if (modal && modal.classList) modal.classList.remove('hidden');
        return runDriveScan();
      }

      function closeScanModal() {
        var modal = _el('sglScanModal');
        if (modal && modal.classList) modal.classList.add('hidden');
      }

      function _filteredScanSkills() {
        var q = String(state.scanFilterText || '').trim().toLowerCase();
        var h = String(state.scanHarnessFilter || 'all');
        var out = [];
        for (var i = 0; i < state.scanSkills.length; i++) {
          var sk = state.scanSkills[i];
          if (!sk) continue;
          if (h !== 'all' && String(sk.source || '') !== h) continue;
          if (q) {
            var hay = (
              String(sk.name || '') + ' ' +
              String(sk.description || '') + ' ' +
              String(sk.source || '') + ' ' +
              String(sk.path || '')
            ).toLowerCase();
            if (hay.indexOf(q) === -1) continue;
          }
          out.push(sk);
        }
        return out;
      }

      function _selectedScanPathsList() {
        var paths = [];
        var map = state.scanSelectedPaths || {};
        for (var k in map) {
          if (Object.prototype.hasOwnProperty.call(map, k) && map[k]) {
            paths.push(k);
          }
        }
        return paths;
      }

      function renderScanModal() {
        var pillsEl = _el('sglScanHarnessPills');
        var listEl = _el('sglScanResults');
        var sumEl = _el('sglScanSummary');
        var importBtn = _el('sglScanImportBtn');
        var filtered = _filteredScanSkills();
        var selCount = _selectedScanPathsList().length;

        if (pillsEl) {
          var harnesses = state.scanHarnesses || {};
          var keys = Object.keys(harnesses).sort();
          var pillHtml = '<button type="button" class="sgl-harness-pill' +
            (state.scanHarnessFilter === 'all' ? ' active' : '') +
            '" data-sgl-action="scan-harness" data-harness="all">All (' + state.scanSkills.length + ')</button>';
          for (var i = 0; i < keys.length; i++) {
            var hk = keys[i];
            pillHtml += '<button type="button" class="sgl-harness-pill' +
              (state.scanHarnessFilter === hk ? ' active' : '') +
              '" data-sgl-action="scan-harness" data-harness="' + _sglEsc(hk) + '">' +
              _sglEsc(hk) + ' (' + harnesses[hk] + ')</button>';
          }
          pillsEl.innerHTML = pillHtml;
        }

        if (sumEl) {
          if (state.scanBusy) {
            sumEl.textContent = 'Scanning local AI harness folders...';
          } else {
            var inSpaceCount = 0;
            for (var s = 0; s < state.scanSkills.length; s++) {
              if (state.scanSkills[s] && state.scanSkills[s].in_space) inSpaceCount++;
            }
            sumEl.textContent =
              'Showing ' + filtered.length + ' of ' + state.scanSkills.length +
              ' skills (' + inSpaceCount + ' already in Space · ' + selCount + ' selected · ' +
              state.scanElapsedMs + ' ms)';
          }
        }

        if (importBtn) {
          importBtn.disabled = state.scanBusy || selCount === 0;
          importBtn.textContent = selCount > 0
            ? ('Import ' + selCount + ' to Space')
            : 'Import Selected to Space';
        }

        if (listEl) {
          if (state.scanBusy && state.scanSkills.length === 0) {
            listEl.innerHTML = '<div class="sgl-scan-row-desc" style="padding:12px;">Scanning hard drive for harness skills...</div>';
            return;
          }
          if (filtered.length === 0) {
            listEl.innerHTML = '<div class="sgl-scan-row-desc" style="padding:12px;">No matching skills found. Try enabling Deep Scan (~/dev) or Include Plugins &amp; Built-ins.</div>';
            return;
          }
          var rowsHtml = '';
          for (var j = 0; j < filtered.length; j++) {
            var sk = filtered[j];
            var p = String(sk.path || '');
            var checked = Boolean(state.scanSelectedPaths && state.scanSelectedPaths[p]);
            var warnCount = Array.isArray(sk.warnings) ? sk.warnings.length : 0;
            rowsHtml +=
              '<label class="sgl-scan-row" data-sgl-scan-path="' + _sglEsc(p) + '">' +
                '<input type="checkbox" class="sgl-scan-cb" data-sgl-action="scan-toggle" data-path="' + _sglEsc(p) + '"' + (checked ? ' checked' : '') + '>' +
                '<div class="sgl-scan-row-body">' +
                  '<div class="sgl-scan-row-top">' +
                    '<span class="sgl-scan-row-name">' + _sglEsc(sk.name || 'unnamed') + '</span>' +
                    '<span class="sgl-scan-badge">' + _sglEsc(sk.source || 'local') + '</span>' +
                    (sk.in_space ? '<span class="sgl-scan-badge sgl-scan-badge--space">IN SPACE</span>' : '') +
                    (warnCount > 0 ? '<span class="sgl-scan-badge sgl-scan-badge--warn">' + warnCount + ' warning' + (warnCount === 1 ? '' : 's') + '</span>' : '') +
                    '<span class="sgl-scan-badge">' + _sglEsc(String(sk.file_count || 1)) + ' files</span>' +
                  '</div>' +
                  '<div class="sgl-scan-row-desc">' + _sglEsc(sk.description || 'No description') + '</div>' +
                  '<div class="sgl-scan-row-path">' + _sglEsc(p) + '</div>' +
                '</div>' +
              '</label>';
          }
          listEl.innerHTML = rowsHtml;
        }
      }

      async function runDriveScan() {
        var errEl = _el('sglScanError');
        var okEl = _el('sglScanSuccess');
        if (errEl && errEl.classList) errEl.classList.add('hidden');
        if (okEl && okEl.classList) okEl.classList.add('hidden');

        state.scanBusy = true;
        renderScanModal();

        var deepEl = _el('sglScanDeep');
        var builtinEl = _el('sglScanBuiltin');
        var rootEl = _el('sglScanRootInput');
        var params = [];
        if (deepEl && deepEl.checked) params.push('deep=1');
        if (builtinEl && builtinEl.checked) params.push('include_builtin=1');
        var customRoot = String((rootEl && rootEl.value) || '').trim();
        if (customRoot) params.push('root=' + encodeURIComponent(customRoot));

        if (typeof fetch !== 'function') {
          state.scanBusy = false;
          renderScanModal();
          return null;
        }
        try {
          var url = '/api/skills/scan' + (params.length ? ('?' + params.join('&')) : '');
          var res = await fetch(url);
          var data = await _parseResponseSafe(res);
          state.scanBusy = false;
          if (!res || !res.ok || !data || _isNonJsonPayload(data)) {
            var msg = (data && data.error) ? _sglFormatScalar(data.error, 'Hard-drive skill scan failed.') : ('HTTP ' + (res ? res.status : 'ERROR') + ' scan failed.');
            if (res && res.status === 403) {
              msg += ' Run `tincan skills import-drive --remote` on your computer to scan all local AI harnesses and sync them into this Space.';
            }
            if (errEl) {
              errEl.textContent = msg;
              if (errEl.classList) errEl.classList.remove('hidden');
            }
            renderScanModal();
            return null;
          }
          state.scanSkills = Array.isArray(data.skills) ? data.skills : [];
          state.scanHarnesses = (data.harnesses && typeof data.harnesses === 'object') ? data.harnesses : {};
          state.scanElapsedMs = Number(data.elapsed_ms || 0);
          state.scanHarnessFilter = 'all';
          state.scanSelectedPaths = {};
          renderScanModal();
          return data;
        } catch (err) {
          state.scanBusy = false;
          if (errEl) {
            errEl.textContent = String(err && err.message ? err.message : err);
            if (errEl.classList) errEl.classList.remove('hidden');
          }
          renderScanModal();
          return null;
        }
      }

      function selectAllNewScanSkills() {
        var filtered = _filteredScanSkills();
        for (var i = 0; i < filtered.length; i++) {
          var sk = filtered[i];
          if (sk && sk.path && !sk.in_space) {
            state.scanSelectedPaths[sk.path] = true;
          }
        }
        renderScanModal();
      }

      function clearScanSelection() {
        state.scanSelectedPaths = {};
        renderScanModal();
      }

      async function importSelectedDriveSkills() {
        var errEl = _el('sglScanError');
        var okEl = _el('sglScanSuccess');
        if (errEl && errEl.classList) errEl.classList.add('hidden');
        if (okEl && okEl.classList) okEl.classList.add('hidden');

        var paths = _selectedScanPathsList();
        if (paths.length === 0) {
          if (errEl) {
            errEl.textContent = 'Select at least one discovered skill to import.';
            if (errEl.classList) errEl.classList.remove('hidden');
          }
          return null;
        }

        var sources = {};
        for (var i = 0; i < state.scanSkills.length; i++) {
          var sk = state.scanSkills[i];
          if (sk && sk.path && state.scanSelectedPaths[sk.path]) {
            sources[sk.path] = String(sk.source || 'local');
          }
        }
        var overwriteEl = _el('sglScanOverwrite');
        var overwrite = Boolean(overwriteEl && overwriteEl.checked);

        if (typeof fetch !== 'function') return null;

        state.scanBusy = true;
        renderScanModal();
        try {
          var res = await fetch('/api/skills/import-local', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ paths: paths, overwrite: overwrite, sources: sources })
          });
          var data = await _parseResponseSafe(res);
          state.scanBusy = false;
          if (!res || !res.ok || !data || _isNonJsonPayload(data) || data.ok === false) {
            var errMsg = (data && data.error) ? _sglFormatScalar(data.error, 'Local skill import failed.') : ('HTTP ' + (res ? res.status : 'ERROR') + ' import failed.');
            if (errEl) {
              errEl.textContent = errMsg;
              if (errEl.classList) errEl.classList.remove('hidden');
            }
            renderScanModal();
            return null;
          }

          if (Array.isArray(data.skills) && data.skills.length > 0) {
            state.skills = data.skills;
            renderSkillsPalette();
          }

          var importedNames = {};
          var impList = Array.isArray(data.imported) ? data.imported : [];
          for (var m = 0; m < impList.length; m++) {
            if (impList[m] && impList[m].name) {
              importedNames[String(impList[m].name).toLowerCase()] = true;
            }
          }
          for (var n = 0; n < state.scanSkills.length; n++) {
            var item = state.scanSkills[n];
            if (item && state.scanSelectedPaths[item.path]) {
              if (importedNames[String(item.name || '').toLowerCase()] || data.imported_count > 0) {
                item.in_space = true;
              }
              delete state.scanSelectedPaths[item.path];
            }
          }

          if (okEl) {
            var summary = 'Imported ' + (data.imported_count || 0) + ' skill(s) into TinCan Space';
            if (data.skipped_count) summary += ' · ' + data.skipped_count + ' skipped (already in Space)';
            if (data.error_count) summary += ' · ' + data.error_count + ' error(s)';
            okEl.textContent = summary;
            if (okEl.classList) okEl.classList.remove('hidden');
          }
          renderScanModal();
          return data;
        } catch (err) {
          state.scanBusy = false;
          if (errEl) {
            errEl.textContent = String(err && err.message ? err.message : err);
            if (errEl.classList) errEl.classList.remove('hidden');
          }
          renderScanModal();
          return null;
        }
      }

      function openImportModal() {
        var modal = _el('sglImportModal');
        var errEl = _el('sglImportError');
        if (errEl && errEl.classList) errEl.classList.add('hidden');
        if (modal && modal.classList) modal.classList.remove('hidden');
      }

      function closeImportModal() {
        var modal = _el('sglImportModal');
        if (modal && modal.classList) modal.classList.add('hidden');
      }

      async function submitImportModal() {
        var nameEl = _el('sglImportName');
        var contentEl = _el('sglImportContent');
        var sigEl = _el('sglImportSig');
        var errEl = _el('sglImportError');
        var name = String((nameEl && nameEl.value) || '').trim();
        var content = String((contentEl && contentEl.value) || '').trim();
        var sig = String((sigEl && sigEl.value) || '').trim();

        if (!name || !content) {
          if (errEl) {
            errEl.textContent = 'Skill name and SKILL.md content are required.';
            if (errEl.classList) errEl.classList.remove('hidden');
          }
          return null;
        }

        if (typeof fetch === 'function') {
          try {
            var res = await fetch('/api/skills/import', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ name: name, content: content, sig_b64: sig || null })
            });
            var data = await _parseResponseSafe(res);
            if (res && res.ok && _isNonJsonPayload(data)) {
              if (errEl) {
                errEl.textContent = 'Invalid non-JSON server response';
                if (errEl.classList) errEl.classList.remove('hidden');
              }
              return null;
            }
            if (!res || !res.ok || !data || data.ok === false) {
              var errMsg = (data && data.error) ? _sglFormatScalar(data.error, 'Skill import failed.') : ('HTTP ' + (res ? res.status : 'ERROR') + ' skill import failed.');
              if (errEl) {
                errEl.textContent = errMsg;
                if (errEl.classList) errEl.classList.remove('hidden');
              }
              return null;
            }
            var newSkill = (data && data.skill) || { name: name, description: 'Imported SKILL.md', risk: 'REVIEW', trust: 'UNVERIFIED' };
            state.skills.push(newSkill);
            closeImportModal();
            renderSkillsPalette();
            return newSkill;
          } catch (err) {
            if (errEl) {
              errEl.textContent = String(err && err.message ? err.message : err);
              if (errEl.classList) errEl.classList.remove('hidden');
            }
            return null;
          }
        }
        var localSkill = { name: name, description: 'Imported SKILL.md', risk: 'REVIEW', trust: 'UNVERIFIED' };
        state.skills.push(localSkill);
        closeImportModal();
        renderSkillsPalette();
        return localSkill;
      }

      function _applyViewportTransform() {
        var vp = _el('sglViewport');
        if (vp && vp.style) {
          vp.style.transform = 'translate(' + state.panX + 'px, ' + state.panY + 'px) scale(' + state.zoom + ')';
        }
      }

      function _dispatchCommandBar(forcedAction) {
        var raw = (_el('sglCommandInput') && _el('sglCommandInput').value) || '';
        var parsed = parseCommandInput(raw);
        if (!parsed || parsed.action === 'noop') {
          _surfaceError((parsed && parsed.error) || 'Empty command');
          return null;
        }
        var targetAction = forcedAction || parsed.action;
        if (targetAction === 'plan') {
          return planGraph(state.mutatedIds, { graph_id: parsed.graphId });
        }
        return runGraph({
          graph_id: parsed.graphId,
          budget_cap: parsed.budgetCap,
          channel: parsed.channel
        });
      }

      var _SGL_ID_ACTION_MAP = {
        sglPlanBtn: 'plan',
        sglRunBtn: 'run',
        sglCmdPlanBtn: 'cmd-plan',
        sglCmdRunBtn: 'cmd-run',
        sglAddVerifyBtn: 'add-control',
        sglAddRepairBtn: 'add-control',
        sglAddHitlBtn: 'add-control',
        sglAddFanInBtn: 'add-control',
        sglOpenImportBtn: 'open-import',
        sglImportCloseBtn: 'close-import',
        sglImportCancelBtn: 'close-import',
        sglImportSubmitBtn: 'submit-import',
        sglScanDriveBtn: 'open-scan',
        sglScanCloseBtn: 'close-scan',
        sglScanCancelBtn: 'close-scan',
        sglScanRunBtn: 'run-scan',
        sglScanSelectNewBtn: 'scan-select-new',
        sglScanSelectNoneBtn: 'scan-select-none',
        sglScanImportBtn: 'submit-scan-import',
        sglHitlApproveBtn: 'hitl-approve',
        sglHitlAbortBtn: 'hitl-abort',
        sglInspectorCloseBtn: 'close-inspector',
        sglZoomInBtn: 'zoom-in',
        sglZoomOutBtn: 'zoom-out',
        sglZoomFitBtn: 'zoom-fit'
      };

      function _sglElAction(el, ev) {
        if (!el) return;
        var action = el.dataset ? el.dataset.sglAction : (el.getAttribute ? el.getAttribute('data-sgl-action') : '');
        if (!action && el.id && _SGL_ID_ACTION_MAP[el.id]) {
          action = _SGL_ID_ACTION_MAP[el.id];
        }
        if (!action) return;
        if (action === 'plan') {
          planGraph();
        } else if (action === 'run') {
          runGraph();
        } else if (action === 'cmd-plan') {
          _dispatchCommandBar('plan');
        } else if (action === 'cmd-run') {
          _dispatchCommandBar(null);
        } else if (action === 'add-control') {
          var kind = el.dataset ? el.dataset.kind : (el.getAttribute ? el.getAttribute('data-kind') : 'verify');
          addControlNode(kind);
        } else if (action === 'open-import') {
          openImportModal();
        } else if (action === 'close-import') {
          closeImportModal();
        } else if (action === 'submit-import') {
          submitImportModal();
        } else if (action === 'open-scan') {
          openScanModal();
        } else if (action === 'close-scan') {
          closeScanModal();
        } else if (action === 'run-scan') {
          runDriveScan();
        } else if (action === 'scan-select-new') {
          selectAllNewScanSkills();
        } else if (action === 'scan-select-none') {
          clearScanSelection();
        } else if (action === 'submit-scan-import') {
          importSelectedDriveSkills();
        } else if (action === 'scan-harness') {
          var h = el.dataset ? el.dataset.harness : (el.getAttribute ? el.getAttribute('data-harness') : 'all');
          state.scanHarnessFilter = h || 'all';
          renderScanModal();
        } else if (action === 'scan-toggle') {
          var p = el.dataset ? el.dataset.path : (el.getAttribute ? el.getAttribute('data-path') : '');
          if (p) {
            if (el.checked) state.scanSelectedPaths[p] = true;
            else delete state.scanSelectedPaths[p];
            renderScanModal();
          }
        } else if (action === 'hitl-approve') {
          resumeRun('approve');
        } else if (action === 'hitl-abort') {
          resumeRun('abort');
        } else if (action === 'close-inspector') {
          var insp = _el('sglInspector');
          if (insp && insp.classList) insp.classList.add('hidden');
        } else if (action === 'zoom-in') {
          state.zoom = Math.min(1.75, Math.round((state.zoom + 0.12) * 100) / 100);
          _applyViewportTransform();
        } else if (action === 'zoom-out') {
          state.zoom = Math.max(0.55, Math.round((state.zoom - 0.12) * 100) / 100);
          _applyViewportTransform();
        } else if (action === 'zoom-fit') {
          state.zoom = 1;
          state.panX = 0;
          state.panY = 0;
          _applyViewportTransform();
        } else if (action === 'jump-portal') {
          var targetId = el.dataset ? el.dataset.portalTarget : (el.getAttribute ? el.getAttribute('data-portal-target') : '');
          var edgeId = el.dataset ? el.dataset.edgeId : (el.getAttribute ? el.getAttribute('data-edge-id') : '');
          if (targetId) jumpToPortalTarget(targetId, edgeId);
        }
      }

      function _isCanvasControlTarget(t) {
        if (!t) return false;
        if (typeof t.closest === 'function') {
          if (t.closest('button, input, select, textarea, a')) return true;
          if (t.closest('.sgl-zoom-hud')) return true;
          if (t.closest('.sgl-edge-legend')) return true;
          if (t.closest('.sgl-portal-pill')) return true;
          if (t.closest('.sgl-node')) return true;
        }
        var cur = t;
        while (cur) {
          var tag = String(cur.tagName || '').toUpperCase();
          if (tag === 'BUTTON' || tag === 'INPUT' || tag === 'SELECT' || tag === 'TEXTAREA' || tag === 'A') {
            return true;
          }
          if (cur.classList && typeof cur.classList.contains === 'function') {
            if (cur.classList.contains('sgl-zoom-hud') ||
                cur.classList.contains('sgl-zoom-btn') ||
                cur.classList.contains('sgl-edge-legend') ||
                cur.classList.contains('sgl-portal-pill') ||
                cur.classList.contains('sgl-node')) {
              return true;
            }
          }
          cur = cur.parentNode || null;
        }
        return false;
      }

      function _bindDomEvents() {
        var winEl = _el('win-sgl');
        if (winEl && typeof winEl.addEventListener === 'function') {
          winEl.addEventListener('click', function (ev) {
            var t = ev && ev.target;
            var btn = t && typeof t.closest === 'function' ? t.closest('[data-sgl-action]') : (t && t.dataset && t.dataset.sglAction ? t : null);
            if (btn) _sglElAction(btn, ev);
          });
        }

        var searchEl = _el('sglSkillSearch');
        if (searchEl && typeof searchEl.addEventListener === 'function') {
          searchEl.addEventListener('input', function () {
            state.filterText = searchEl.value || '';
            renderSkillsPalette();
          });
        }

        var scanFilterEl = _el('sglScanFilter');
        if (scanFilterEl && typeof scanFilterEl.addEventListener === 'function') {
          scanFilterEl.addEventListener('input', function () {
            state.scanFilterText = scanFilterEl.value || '';
            renderScanModal();
          });
        }

        var scanDeepEl = _el('sglScanDeep');
        if (scanDeepEl && typeof scanDeepEl.addEventListener === 'function') {
          scanDeepEl.addEventListener('change', function () {
            runDriveScan();
          });
        }

        var scanBuiltinEl = _el('sglScanBuiltin');
        if (scanBuiltinEl && typeof scanBuiltinEl.addEventListener === 'function') {
          scanBuiltinEl.addEventListener('change', function () {
            runDriveScan();
          });
        }

        var graphSel = _el('sglGraphSelect');
        if (graphSel && typeof graphSel.addEventListener === 'function') {
          graphSel.addEventListener('change', function () {
            selectGraph(graphSel.value);
          });
        }

        var cmdInput = _el('sglCommandInput');
        if (cmdInput && typeof cmdInput.addEventListener === 'function') {
          cmdInput.addEventListener('keydown', function (ev) {
            if (ev && ev.key === 'Enter') {
              if (ev.preventDefault) ev.preventDefault();
              _dispatchCommandBar(null);
            }
          });
        }

        var canvasEl = _el('sglCanvasWrap');
        if (canvasEl && typeof canvasEl.addEventListener === 'function') {
          canvasEl.addEventListener('mousedown', function (ev) {
            if (_isCanvasControlTarget(ev && ev.target)) return;
            state.isPanning = true;
            state.panStartX = ((ev && ev.clientX) || 0) - state.panX;
            state.panStartY = ((ev && ev.clientY) || 0) - state.panY;
          });
        }

        if (typeof document !== 'undefined' && typeof document.addEventListener === 'function') {
          document.addEventListener('mousemove', function (ev) {
            if (state.dragNodeId) {
              var z = state.zoom || 1;
              var nx = _sglSnap(((ev && ev.clientX) || 0) / z - state.dragNodeOffsetX);
              var ny = _sglSnap(((ev && ev.clientY) || 0) / z - state.dragNodeOffsetY);
              var nodes = (state.graph && state.graph.nodes) || [];
              for (var i = 0; i < nodes.length; i++) {
                if (nodes[i].id === state.dragNodeId) {
                  if (!nodes[i].ui) nodes[i].ui = {};
                  nodes[i].ui.x = nx;
                  nodes[i].ui.y = ny;
                  if (nodes[i].position && typeof nodes[i].position === 'object') {
                    nodes[i].position.x = nx;
                    nodes[i].position.y = ny;
                  }
                  break;
                }
              }
              renderNodes();
              renderPortals();
              renderEdges();
            } else if (state.dragWp) {
              var wpCoords = _clientToCanvas(ev, { x: 240, y: 192 });
              var edges = (state.graph && state.graph.edges) || [];
              for (var e = 0; e < edges.length; e++) {
                if (edges[e].id === state.dragWp.edgeId && edges[e].routing && Array.isArray(edges[e].routing.waypoints)) {
                  edges[e].routing.waypoints[state.dragWp.index] = {
                    x: _sglSnap(wpCoords.x),
                    y: _sglSnap(wpCoords.y)
                  };
                  renderEdges();
                  if (state.selectedEdgeId === edges[e].id) {
                    renderInspector();
                  }
                  break;
                }
              }
            } else if (state.isPanning) {
              state.panX = ((ev && ev.clientX) || 0) - state.panStartX;
              state.panY = ((ev && ev.clientY) || 0) - state.panStartY;
              _applyViewportTransform();
            }
          });

          document.addEventListener('mouseup', function () {
            var finishedDragWp = state.dragWp;
            state.dragNodeId = null;
            state.dragWp = null;
            state.isPanning = false;
            if (finishedDragWp && state.selectedEdgeId === finishedDragWp.edgeId) {
              renderInspector();
            }
          });
        }

        if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
          window.addEventListener('tincan:theme-changed', function () {
            renderEdges();
          });
        }
      }

      var api = {
        state: state,
        buildRoundedOrthogonalPath: buildRoundedOrthogonalPath,
        renderAll: renderAll,
        renderEdges: renderEdges,
        renderNodes: renderNodes,
        renderPortals: renderPortals,
        renderSkillsPalette: renderSkillsPalette,
        renderInspector: renderInspector,
        selectNode: selectNode,
        selectEdge: selectEdge,
        selectGraph: selectGraph,
        jumpToPortalTarget: jumpToPortalTarget,
        insertWaypoint: insertWaypoint,
        insertSkillNode: insertSkillNode,
        addControlNode: addControlNode,
        parseCommandInput: parseCommandInput,
        planGraph: planGraph,
        runGraph: runGraph,
        resumeRun: resumeRun,
        refreshData: refreshData,
        openImportModal: openImportModal,
        closeImportModal: closeImportModal,
        submitImportModal: submitImportModal,
        openScanModal: openScanModal,
        closeScanModal: closeScanModal,
        runDriveScan: runDriveScan,
        importSelectedDriveSkills: importSelectedDriveSkills,
        hoverNode: function (nodeId) {
          state.hoveredNodeId = nodeId;
          state.hoveredEdgeId = null;
          _applyHoverClasses();
        },
        hoverEdge: function (edgeId) {
          state.hoveredEdgeId = edgeId;
          state.hoveredNodeId = null;
          _applyHoverClasses();
        },
        clearHover: function () {
          state.hoveredNodeId = null;
          state.hoveredEdgeId = null;
          _applyHoverClasses();
        }
      };

      if (typeof window !== 'undefined') {
        window.TinCanSGL = api;
        window._sglElAction = _sglElAction;
      }

      _bindDomEvents();
      renderAll();

      if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
        setTimeout(function () {
          refreshData();
        }, 400);
      }
    })();
    """


def render_sgl_html() -> str:
    """Return a standalone HTML5 page embedding #win-sgl with shared Celadon chrome."""
    win_html = render_sgl_window_html().replace(
        'class="mesh-window w-[1240px] max-w-full hidden tc-sgl-host"',
        'class="mesh-window w-[1240px] max-w-full tc-sgl-host"',
        1,
    )
    doc = (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "  <title>TinCan Skill Graph Loop</title>\n"
        f"  <style>{render_sgl_styles()}</style>\n"
        "</head>\n"
        '<body class="tc-single">\n'
        f"  {win_html}\n"
        f"  <script>{render_sgl_script()}</script>\n"
        "</body>\n"
        "</html>\n"
    )
    return apply_window_chrome(doc)
