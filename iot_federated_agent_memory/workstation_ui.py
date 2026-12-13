"""TinCan Mesh OS: Aeonik Celadon & Ink 3-Pane Workstation Studio window.

Exports ``render_workstation_window_html() -> str`` for ``#win-workstation``,
combining multi-gateway AI routing (NanoGPT TEE Private, NanoGPT Heretic,
OpenRouter), Hyper3D Rodin 3D GLB generation + lazy ``<model-viewer>`` with
isometric SVG wireframe fallback, Space Notes TEE Audit & Diff (propose /
commit / revert), inline @-mention Arena duels, and live telemetry/handoff.

All styling is scoped under ``#win-workstation`` using the Aeonik Celadon & Ink
palette (``#ecf1e6``, ``#f4f8f0``, ``#ffffff``, ``#111111``, ``#107a47``,
``#8a1c1c``) with zero legacy dark slate or neon utility classes.
"""

from __future__ import annotations

import html as _html
import json
import re as _re
from typing import Any, Dict, List, Tuple

from .arena_mentions import render_arena_mentions_js

# (key, label, badge_text, badge_kind, privacy_mode_label)
GATEWAY_DEFS: Tuple[Tuple[str, str, str, str, str], ...] = (
    ("atlas", "Atlas v2", "SPATIAL", "attested", "World Labs Atlas v2"),
    ("tee", "TEE Private", "ATTESTED", "attested", "TEE Hardware Enclave"),
    ("heretic", "Heretic", "UNCENSORED", "uncensored", "Heretic Uncensored"),
    ("openrouter", "OpenRouter", "POOLED", "pooled", "OpenRouter Pooled"),
)

# (key, label, default_target_hint)
MODE_DEFS: Tuple[Tuple[str, str, str], ...] = (
    ("atlas", "Atlas World & Splat", "/worlds/"),
    ("3d", "3D Rodin Stage", "/models3d/studio_mesh.glb"),
    ("audit", "TEE Audit & Diff", "/notes/tee_audit.patch"),
)

# (task_id, label, price_usd)
ATLAS_TASK_TIERS: Tuple[Tuple[str, str, float], ...] = (
    ("images2PosedRGBD", "Pose RGBD", 0.05),
    ("atlasGenerate", "24fps Path", 0.25),
    ("posedImages2Splats", "Splat + GLB", 0.50),
)

# (tier_id, price_usd)
RODIN_TIERS: Tuple[Tuple[str, float], ...] = (
    ("Sketch", 0.25),
    ("Regular", 0.50),
    ("Smooth", 0.75),
    ("Detail", 1.00),
)

COST_CAP_OPTIONS: Tuple[float, ...] = (0.25, 0.50, 0.75, 1.00, 1.50)

FALLBACK_MODELS: Dict[str, List[Dict[str, Any]]] = {
    "atlas": [
        {
            "id": "worldlabs/images2PosedRGBD",
            "name": "World Labs Atlas v2 images2PosedRGBD (1280x720 RUB Cam + .EXR Depth)",
            "context_length": 14000,
            "pricing": {"prompt": "0.05 / pose RGBD (50 CR)"},
            "category": "Spatial World",
        },
        {
            "id": "worldlabs/posedImages2Splats",
            "name": "World Labs Atlas v2 posedImages2Splats (2.0M Gaussian Splats .SPZ)",
            "context_length": 2000000,
            "pricing": {"prompt": "0.50 / 2.0M splat (500 CR)"},
            "category": "Spatial World",
        },
        {
            "id": "worldlabs/atlasGenerate",
            "name": "World Labs Atlas v2 atlasGenerate (24fps Trajectory Flythrough)",
            "context_length": 24000,
            "pricing": {"prompt": "0.25 / 24fps path (250 CR)"},
            "category": "Spatial World",
        },
        {
            "id": "worldlabs/splats2Mesh",
            "name": "World Labs Atlas v2 splats2Mesh (.SPZ -> Collider .GLB Mesh)",
            "context_length": 500000,
            "pricing": {"prompt": "0.25 / collider .glb (250 CR)"},
            "category": "Spatial World",
        },
    ],
    "tee": [
        {
            "id": "nanogpt/TEE/deepseek-v4.1-flash",
            "name": "NanoGPT Private/TEE DeepSeek V4.1 Flash",
            "context_length": 1048576,
            "pricing": {"prompt_per_1m": 0.375, "completion_per_1m": 1.50},
            "category": "Private/TEE",
        },
        {
            "id": "nanogpt/TEE/gemma-4-26b-a4b-uncensored",
            "name": "NanoGPT Private/TEE Gemma 4 26B Uncensored",
            "context_length": 65536,
            "pricing": {"prompt_per_1m": 0.15, "completion_per_1m": 0.70},
            "category": "Private/TEE",
        },
    ],
    "heretic": [
        {
            "id": "nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic",
            "name": "NanoGPT DeepSeek V4.1 Flash Heretic",
            "context_length": 512000,
            "pricing": {"prompt_per_1m": 0.198, "completion_per_1m": 0.792},
            "category": "Uncensored",
        },
        {
            "id": "nanogpt/Gemma-4-31B-Gembrain-uncensored-heretic",
            "name": "NanoGPT Gemma 4 31B Gembrain Heretic",
            "context_length": 262144,
            "pricing": {"prompt_per_1m": 0.306, "completion_per_1m": 0.306},
            "category": "Uncensored",
        },
        {
            "id": "nanogpt/abliteration-ai/abliterated-model-large-v2",
            "name": "NanoGPT Abliterated Large V2",
            "context_length": 1000000,
            "pricing": {"prompt_per_1m": 3.00, "completion_per_1m": 5.00},
            "category": "Uncensored",
        },
    ],
    "openrouter": [
        {
            "id": "anthropic/claude-3.7-sonnet",
            "name": "Anthropic Claude 3.7 Sonnet",
            "context_length": 200000,
            "pricing": {"prompt": "0.000003", "completion": "0.000015"},
            "category": "Advanced Reasoning",
        },
        {
            "id": "google/gemini-2.5-flash",
            "name": "Google Gemini 2.5 Flash",
            "context_length": 1048576,
            "pricing": {"prompt": "0.00000015", "completion": "0.0000006"},
            "category": "Fast Reasoning",
        },
        {
            "id": "deepseek/deepseek-r1",
            "name": "DeepSeek R1",
            "context_length": 128000,
            "pricing": {"prompt": "0.00000055", "completion": "0.00000219"},
            "category": "Deep Reasoning",
        },
    ],
}


def _safe_json_for_script(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=True).replace("</", "<\\/")


def _render_gateway_tabs() -> str:
    parts = []
    for idx, (gw_id, label, _badge, _kind, _priv) in enumerate(GATEWAY_DEFS):
        active = " is-active" if idx == 0 else ""
        selected = "true" if idx == 0 else "false"
        parts.append(
            f'<button id="wsGwBtn-{gw_id}" type="button" role="tab" aria-selected="{selected}" '
            f'data-ws-gateway="{gw_id}" class="ws-seg-btn{active}" '
            f'onclick="window.TinCanWorkstation && window.TinCanWorkstation.switchGateway(\'{gw_id}\')">'
            f"{_html.escape(label)}</button>"
        )
    return "".join(parts)


def _render_cost_options() -> str:
    parts = []
    for cap in COST_CAP_OPTIONS:
        val = f"{cap:.2f}"
        sel = " selected" if abs(cap - 0.50) < 1e-6 else ""
        parts.append(f'<option value="{val}"{sel}>${val}</option>')
    return "".join(parts)


def _render_mode_tabs() -> str:
    parts = []
    for idx, (mode_id, label, _hint) in enumerate(MODE_DEFS):
        active = " is-active" if idx == 0 else ""
        selected = "true" if idx == 0 else "false"
        parts.append(
            f'<button id="wsModeBtn-{mode_id}" type="button" role="tab" aria-selected="{selected}" '
            f'data-ws-mode="{mode_id}" class="ws-seg-btn{active}" '
            f'onclick="window.TinCanWorkstation && window.TinCanWorkstation.switchMode(\'{mode_id}\')">'
            f"{_html.escape(label)}</button>"
        )
    return "".join(parts)


def _render_rodin_tiers() -> str:
    parts = []
    for tier_id, price in RODIN_TIERS:
        active = " is-active" if tier_id == "Regular" else ""
        checked = "true" if tier_id == "Regular" else "false"
        p_str = f"{price:.2f}"
        parts.append(
            f'<button id="wsTierBtn-{tier_id}" type="button" role="radio" aria-checked="{checked}" '
            f'data-ws-tier="{tier_id}" data-price="{p_str}" class="ws-pill ws-tier-pill{active}">'
            f"{_html.escape(tier_id)} ${p_str}</button>"
        )
    return "".join(parts)


def _render_atlas_task_tiers() -> str:
    parts = []
    for task_id, label, price in ATLAS_TASK_TIERS:
        active = " is-active" if task_id == "posedImages2Splats" else ""
        checked = "true" if task_id == "posedImages2Splats" else "false"
        p_str = f"{price:.2f}"
        parts.append(
            f'<button id="wsAtlasTaskBtn-{task_id}" type="button" role="radio" aria-checked="{checked}" '
            f'data-ws-atlas-task="{task_id}" data-price="{p_str}" class="ws-pill ws-atlas-task-pill{active}">'
            f"{_html.escape(label)} ${p_str}</button>"
        )
    return "".join(parts)


def _workstation_css() -> str:
    raw = r"""      <style id="workstationUiCss">
        /* TinCan 3D Studio: Aeonik Celadon & Ink (#ecf1e6 / #f4f8f0 / #ffffff / #111111) */
        #win-workstation {
          --ws-bg: #ecf1e6;
          --ws-card: #f4f8f0;
          --ws-paper: #ffffff;
          --ws-ink: #111111;
          --ws-muted: #4a4a4a;
          --ws-faint: #5c5c5c;
          --ws-pos: #107a47;
          --ws-pos-bg: rgba(16, 122, 71, 0.09);
          --ws-danger: #8a1c1c;
          --ws-danger-bg: rgba(138, 28, 28, 0.08);
          --ws-hair: 1px solid #111111;
          --ws-hair-soft: 1px solid rgba(17, 17, 17, 0.16);
          --ws-font: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          --ws-mono: "JetBrains Mono", ui-monospace, "SF Mono", Menlo, Consolas, monospace;
        }
        #win-workstation .hidden { display: none !important; }
        #win-workstation .ws-body {
          display: flex;
          flex-direction: column;
          flex: 1 1 auto;
          height: min(740px, calc(100vh - 140px));
          min-height: 340px;
          overflow: hidden;
          padding: 0;
          background: var(--ws-bg);
          color: var(--ws-ink);
          font-family: var(--ws-font);
          font-size: 12px;
          container-type: inline-size;
          container-name: wsbody;
        }
        #win-workstation.maximized .ws-body,
        #win-workstation.popout-fullscreen .ws-body,
        #win-workstation[data-resized="true"] .ws-body,
        #finderTab-3dstudio .ws-body {
          height: 100%;
          max-height: none;
          flex: 1 1 auto;
        }
        #win-workstation .ws-topbar {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 8px 12px;
          padding: 7px 12px;
          background: var(--ws-card);
          border-bottom: var(--ws-hair);
          flex: 0 0 auto;
        }
        #win-workstation .ws-top-group {
          display: inline-flex;
          flex-wrap: wrap;
          align-items: center;
          gap: 6px;
          min-width: 0;
        }
        #win-workstation .ws-kicker {
          font-size: 10px;
          font-weight: 700;
          letter-spacing: 0.08em;
          text-transform: uppercase;
          color: var(--ws-ink);
        }
        #win-workstation .ws-mono { font-family: var(--ws-mono); }
        #win-workstation .ws-mono-xs { font-family: var(--ws-mono); font-size: 10px; line-height: 1.4; }
        #win-workstation .ws-muted { color: var(--ws-muted); }
        #win-workstation .ws-muted-xs { font-size: 10px; color: var(--ws-faint); }
        #win-workstation .ws-truncate {
          min-width: 0;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }

        /* Pills, buttons, segments */
        #win-workstation .ws-pill {
          display: inline-flex;
          align-items: center;
          gap: 5px;
          padding: 2px 10px;
          border: var(--ws-hair);
          border-radius: 9999px;
          background: var(--ws-paper);
          color: var(--ws-ink);
          font-family: var(--ws-mono);
          font-size: 10px;
          font-weight: 600;
          line-height: 1.45;
          white-space: nowrap;
          cursor: pointer;
          transition: background 120ms ease, color 120ms ease, opacity 120ms ease;
        }
        #win-workstation button.ws-pill:hover { background: rgba(17, 17, 17, 0.08); }
        #win-workstation button.ws-pill.is-active { background: var(--ws-ink); color: var(--ws-bg); }
        #win-workstation .ws-badge {
          display: inline-flex;
          align-items: center;
          gap: 4px;
          padding: 1px 8px;
          border: var(--ws-hair);
          border-radius: 9999px;
          background: var(--ws-paper);
          color: var(--ws-ink);
          font-family: var(--ws-mono);
          font-size: 10px;
          font-weight: 600;
          letter-spacing: 0.03em;
          white-space: nowrap;
        }
        #win-workstation .ws-badge--pos {
          border-color: var(--ws-pos);
          background: var(--ws-pos-bg);
          color: var(--ws-pos);
        }
        #win-workstation .ws-badge--ink {
          border-color: var(--ws-ink);
          background: var(--ws-ink);
          color: var(--ws-bg);
        }
        #win-workstation .ws-badge--danger {
          border-color: var(--ws-danger);
          background: var(--ws-danger-bg);
          color: var(--ws-danger);
        }
        #win-workstation .ws-seg {
          display: inline-flex;
          align-items: stretch;
          width: 100%;
          border: var(--ws-hair);
          border-radius: 9999px;
          overflow: hidden;
          background: var(--ws-paper);
        }
        #win-workstation .ws-seg--auto { width: auto; }
        #win-workstation .ws-seg-btn {
          flex: 1 1 0;
          padding: 4px 10px;
          border: 0;
          background: transparent;
          color: var(--ws-ink);
          font-family: var(--ws-font);
          font-size: 11px;
          font-weight: 600;
          white-space: nowrap;
          cursor: pointer;
          transition: background 120ms ease, color 120ms ease;
        }
        #win-workstation .ws-seg--auto .ws-seg-btn { flex: 0 0 auto; }
        #win-workstation .ws-seg-btn:hover { background: rgba(17, 17, 17, 0.07); }
        #win-workstation .ws-seg-btn.is-active { background: var(--ws-ink); color: var(--ws-bg); }

        #win-workstation .ws-btn {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 6px;
          padding: 5px 12px;
          border: var(--ws-hair);
          border-radius: 9999px;
          background: var(--ws-paper);
          color: var(--ws-ink);
          font-family: var(--ws-font);
          font-size: 11px;
          font-weight: 600;
          line-height: 1.3;
          white-space: nowrap;
          cursor: pointer;
          transition: background 120ms ease, color 120ms ease, opacity 120ms ease;
        }
        #win-workstation .ws-btn:hover { background: var(--ws-ink); color: var(--ws-bg); }
        #win-workstation .ws-btn:disabled { opacity: 0.45; cursor: not-allowed; }
        #win-workstation .ws-btn--solid { background: var(--ws-ink); color: var(--ws-bg); }
        #win-workstation .ws-btn--solid:hover { opacity: 0.86; }
        #win-workstation .ws-btn--pos { border-color: var(--ws-pos); color: var(--ws-pos); background: var(--ws-paper); }
        #win-workstation .ws-btn--pos:hover { background: var(--ws-pos); color: var(--ws-paper); }
        #win-workstation .ws-btn--danger { border-color: var(--ws-danger); color: var(--ws-danger); background: var(--ws-paper); }
        #win-workstation .ws-btn--danger:hover { background: var(--ws-danger); color: var(--ws-paper); }
        #win-workstation .ws-btn--sm { padding: 3px 9px; font-size: 10px; }
        #win-workstation .ws-btn--full { width: 100%; padding: 7px 14px; font-size: 12px; }

        /* 3-pane studio grid with draggable splitters */
        #win-workstation .ws-grid {
          --ws-left-w: 310px;
          --ws-right-w: 310px;
          flex: 1 1 auto;
          min-height: 0;
          display: grid;
          grid-template-columns: minmax(190px, var(--ws-left-w, 310px)) 6px minmax(260px, 1fr) 6px minmax(190px, var(--ws-right-w, 310px));
          overflow: hidden;
        }
        #win-workstation .ws-grid.is-left-collapsed {
          grid-template-columns: 0px 0px minmax(260px, 1fr) 6px minmax(190px, var(--ws-right-w, 310px));
        }
        #win-workstation .ws-grid.is-right-collapsed {
          grid-template-columns: minmax(190px, var(--ws-left-w, 310px)) 6px minmax(260px, 1fr) 0px 0px;
        }
        #win-workstation .ws-grid.is-left-collapsed.is-right-collapsed {
          grid-template-columns: 0px 0px minmax(260px, 1fr) 0px 0px;
        }
        #win-workstation .ws-grid.is-left-collapsed .ws-pane--left,
        #win-workstation .ws-grid.is-left-collapsed #wsSplitterLeft,
        #win-workstation .ws-grid.is-right-collapsed .ws-pane--right,
        #win-workstation .ws-grid.is-right-collapsed #wsSplitterRight {
          display: none;
        }
        #win-workstation .ws-pane {
          min-width: 0;
          min-height: 0;
          overflow-y: auto;
          padding: 10px;
          display: flex;
          flex-direction: column;
          gap: 10px;
        }
        #win-workstation .ws-splitter {
          position: relative;
          background: transparent;
          touch-action: none;
          user-select: none;
          z-index: 4;
          transition: background 120ms ease;
        }
        #win-workstation .ws-splitter--v {
          cursor: col-resize;
          border-left: var(--ws-hair-soft);
          border-right: var(--ws-hair-soft);
          width: 6px;
        }
        #win-workstation .ws-splitter--h {
          cursor: row-resize;
          height: 8px;
          flex: 0 0 auto;
          display: flex;
          align-items: center;
          justify-content: center;
        }
        #win-workstation .ws-splitter--h::before {
          content: "";
          width: 44px;
          height: 3px;
          border-radius: 9999px;
          background: rgba(17, 17, 17, 0.25);
          transition: background 120ms ease, width 120ms ease;
        }
        #win-workstation .ws-splitter:hover,
        #win-workstation .ws-splitter.is-dragging {
          background: rgba(17, 17, 17, 0.08);
        }
        #win-workstation .ws-splitter--h:hover::before,
        #win-workstation .ws-splitter--h.is-dragging::before {
          background: var(--ws-ink);
          width: 64px;
        }
        #win-workstation .ws-pane--left {
          background: var(--ws-card);
        }
        #win-workstation .ws-pane--center {
          background: var(--ws-bg);
          overflow-y: auto;
        }
        #win-workstation .ws-pane--right {
          background: var(--ws-card);
        }

        /* Cards & inputs */
        #win-workstation .ws-card {
          background: var(--ws-paper);
          border: var(--ws-hair);
          border-radius: 12px;
          padding: 9px 10px;
          display: flex;
          flex-direction: column;
          gap: 7px;
          min-width: 0;
        }
        #win-workstation .ws-card--celadon { background: var(--ws-card); }
        #win-workstation .ws-sec-head {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
        }
        #win-workstation .ws-sec-title {
          font-size: 10px;
          font-weight: 700;
          letter-spacing: 0.08em;
          text-transform: uppercase;
          color: var(--ws-faint);
        }
        #win-workstation .ws-input,
        #win-workstation .ws-select,
        #win-workstation .ws-textarea {
          width: 100%;
          max-width: 100%;
          min-width: 0;
          box-sizing: border-box;
          background: var(--ws-paper);
          color: var(--ws-ink);
          border: var(--ws-hair);
          border-radius: 8px;
          padding: 5px 8px;
          font-family: var(--ws-mono);
          font-size: 11px;
          line-height: 1.45;
          outline: none;
        }
        #win-workstation .ws-select {
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        #win-workstation .ws-textarea { resize: vertical; min-height: 66px; }
        #win-workstation .ws-input:focus,
        #win-workstation .ws-select:focus,
        #win-workstation .ws-textarea:focus {
          box-shadow: 0 0 0 2px rgba(17, 17, 17, 0.16);
        }

        /* Active model card */
        #win-workstation .ws-model-card {
          background: var(--ws-card);
          border: var(--ws-hair-soft);
          border-radius: 8px;
          padding: 7px 8px;
          display: flex;
          flex-direction: column;
          gap: 4px;
        }
        #win-workstation .ws-model-name {
          font-size: 11px;
          font-weight: 600;
          color: var(--ws-ink);
          min-width: 0;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        #win-workstation .ws-model-meta {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
          font-family: var(--ws-mono);
          font-size: 10px;
          color: var(--ws-muted);
          border-top: var(--ws-hair-soft);
          padding-top: 4px;
        }

        /* Context picker */
        #win-workstation .ws-ctx-list {
          min-height: 92px;
          height: 152px;
          max-height: 45vh;
          resize: vertical;
          overflow-y: auto;
          border: var(--ws-hair-soft);
          border-radius: 8px;
          background: var(--ws-paper);
          display: flex;
          flex-direction: column;
        }
        #win-workstation .ws-ctx-row {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
          width: 100%;
          text-align: left;
          padding: 4px 8px;
          border: 0;
          border-bottom: var(--ws-hair-soft);
          background: transparent;
          color: var(--ws-ink);
          font-family: var(--ws-mono);
          font-size: 10px;
          cursor: pointer;
        }
        #win-workstation .ws-ctx-row-main {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          min-width: 0;
          flex: 1 1 auto;
        }
        #win-workstation .ws-ctx-thumb {
          width: 24px;
          height: 24px;
          object-fit: cover;
          border-radius: 4px;
          border: var(--ws-hair-soft);
          background: var(--ws-card);
          flex: 0 0 auto;
        }
        #win-workstation .ws-dropzone {
          position: relative;
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
          padding: 6px 8px;
          border: 1px dashed rgba(17, 17, 17, 0.42);
          border-radius: 8px;
          background: var(--ws-card);
          color: var(--ws-ink);
          cursor: pointer;
          transition: border-color 120ms ease, background 120ms ease;
        }
        #win-workstation .ws-dropzone:hover {
          border-color: var(--ws-ink);
        }
        #win-workstation .ws-dropzone.is-dragover {
          border-color: var(--ws-pos);
          background: var(--ws-pos-bg);
        }
        #win-workstation .ws-file-input-hidden {
          position: absolute;
          width: 1px;
          height: 1px;
          opacity: 0;
          overflow: hidden;
          pointer-events: none;
        }
        #win-workstation .ws-ctx-row:last-child { border-bottom: 0; }
        #win-workstation .ws-ctx-row:hover { background: var(--ws-card); }
        #win-workstation .ws-ctx-row.is-cursor:not(.is-selected) {
          background: rgba(16, 122, 71, 0.12);
          outline: 1px solid var(--ws-pos);
        }
        #win-workstation .ws-crumb-trail {
          display: inline-flex;
          align-items: center;
          flex-wrap: wrap;
          gap: 3px;
          min-width: 0;
        }
        #win-workstation .ws-crumb-btn {
          border: 0;
          background: transparent;
          color: var(--ws-ink);
          font-family: var(--ws-mono);
          font-size: 10px;
          font-weight: 700;
          padding: 1px 4px;
          border-radius: 4px;
          cursor: pointer;
        }
        #win-workstation .ws-crumb-btn:hover {
          background: var(--ws-ink);
          color: var(--ws-bg);
        }
        #win-workstation .ws-ctx-row.is-selected {
          background: var(--ws-ink);
          color: var(--ws-bg);
          font-weight: 600;
        }
        #win-workstation .ws-ctx-row.is-selected .ws-ctx-src { color: var(--ws-bg); opacity: 0.85; }
        #win-workstation .ws-ctx-src {
          flex: 0 0 auto;
          font-size: 9px;
          text-transform: uppercase;
          color: var(--ws-faint);
        }

        /* Center stage header & viewports */
        #win-workstation .ws-stage-head {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
        }
        #win-workstation .ws-stage-panel {
          display: flex;
          flex-direction: column;
          gap: 8px;
          flex: 1 1 auto;
          min-height: 220px;
        }
        #win-workstation .ws-3d-viewport {
          position: relative;
          flex: 1 1 auto;
          min-height: 200px;
          resize: vertical;
          background: var(--ws-paper);
          background-image:
            linear-gradient(to right, rgba(17, 17, 17, 0.05) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(17, 17, 17, 0.05) 1px, transparent 1px);
          background-size: 24px 24px;
          border: var(--ws-hair);
          border-radius: 12px;
          overflow: hidden;
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
        }
        #win-workstation #wsModelViewerStage {
          position: absolute;
          inset: 0;
          z-index: 2;
        }
        #win-workstation #wsWireframeFallback {
          position: relative;
          z-index: 1;
          display: flex;
          flex-direction: column;
          align-items: center;
          justify-content: center;
          text-align: center;
          gap: 6px;
          padding: 14px;
          max-width: 92%;
        }
        #win-workstation .ws-wire-svg {
          width: 144px;
          height: 112px;
          stroke: var(--ws-ink);
          fill: none;
        }
        #win-workstation .ws-3d-controls {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
        }
        #win-workstation .ws-tier-row {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          gap: 4px;
        }
        #win-workstation .ws-atlas-viewport {
          align-items: stretch;
          justify-content: space-between;
          padding: 10px 12px;
          background: var(--ws-card);
          gap: 8px;
          min-height: 224px;
        }
        #win-workstation .ws-atlas-top-row,
        #win-workstation .ws-atlas-foot-row {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
        }
        #win-workstation .ws-atlas-frustum-stage {
          border: var(--ws-hair-soft);
          border-radius: 10px;
          background: var(--ws-paper);
          padding: 10px 12px;
          font-family: var(--ws-mono);
          font-size: 10.5px;
          line-height: 1.5;
          display: flex;
          flex-direction: column;
          gap: 6px;
        }
        #win-workstation .ws-atlas-subject-box {
          border: var(--ws-hair);
          border-radius: 8px;
          background: var(--ws-card);
          padding: 7px 10px;
          display: flex;
          flex-direction: column;
          gap: 2px;
        }
        #win-workstation .ws-atlas-empty {
          border: 1px dashed rgba(17, 17, 17, 0.28);
          border-radius: 10px;
          background: var(--ws-paper);
          color: var(--ws-muted);
          padding: 18px 14px;
          text-align: center;
          font-family: var(--ws-mono);
          font-size: 11px;
          line-height: 1.45;
        }
        #win-workstation .ws-atlas-empty.is-error {
          border-color: var(--ws-danger);
          background: var(--ws-danger-bg);
          color: var(--ws-danger);
          font-weight: 600;
        }
        #win-workstation #wsAtlasStatusNote.is-error {
          color: var(--ws-danger);
          font-weight: 600;
        }
        #win-workstation .ws-slash-hint-box {
          background: var(--ws-card);
          border: var(--ws-hair-soft);
          border-radius: 8px;
          padding: 6px 8px;
          font-family: var(--ws-mono);
          font-size: 10px;
          line-height: 1.45;
          display: flex;
          flex-direction: column;
          gap: 4px;
        }
        #win-workstation .ws-omni-terminal {
          background: #000000;
          color: #f5f5f5;
          border: 1.5px solid #111111;
          border-radius: 12px;
          padding: 8px 10px;
          font-family: var(--ws-mono);
          font-size: 10.5px;
          line-height: 1.48;
          display: flex;
          flex-direction: column;
          gap: 5px;
          flex: 0 0 auto;
        }
        #win-workstation .ws-omni-terminal-head {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding-bottom: 4px;
          border-bottom: 1px solid #2e2e2e;
          color: #a3a3a3;
          font-size: 9.5px;
          font-weight: 700;
          letter-spacing: 0.06em;
          text-transform: uppercase;
        }
        #win-workstation .ws-omni-terminal-head-right {
          display: inline-flex;
          flex-wrap: wrap;
          align-items: center;
          gap: 8px;
          min-width: 0;
        }
        #win-workstation .ws-omni-term-btn {
          appearance: none;
          background: #0c0c0c;
          color: #f5f5f5;
          border: 1px solid #3a3a3a;
          border-radius: 6px;
          padding: 2px 8px;
          font-family: var(--ws-mono);
          font-size: 9.5px;
          font-weight: 700;
          letter-spacing: 0.03em;
          line-height: 1.4;
          text-transform: none;
          cursor: pointer;
          transition: background 0.12s ease, color 0.12s ease, border-color 0.12s ease;
        }
        #win-workstation .ws-omni-term-btn:hover {
          background: #ffffff;
          color: #000000;
          border-color: #ffffff;
        }
        #win-workstation .ws-omni-term-btn:focus-visible {
          outline: 2px solid #ffffff;
          outline-offset: 2px;
        }
        #win-workstation .ws-omni-terminal-hint {
          color: #a3a3a3;
          font-family: var(--ws-mono);
          font-size: 10px;
          line-height: 1.4;
          padding-bottom: 4px;
          border-bottom: 1px dashed #242424;
        }
        #win-workstation .ws-omni-terminal-hint code {
          background: #171717;
          color: #f5f5f5;
          border: 1px solid #2e2e2e;
          border-radius: 4px;
          padding: 0 4px;
          font-family: var(--ws-mono);
          font-size: 9.5px;
        }
        #win-workstation .ws-omni-terminal-log {
          margin: 0;
          max-height: 92px;
          overflow-y: auto;
          white-space: pre-wrap;
          word-break: break-word;
          color: #f5f5f5;
          font-family: var(--ws-mono);
          font-size: 10.5px;
        }

        /* Shared Media Stage & Transform Bar */
        #win-workstation .ws-media-stage {
          background: var(--ws-paper);
          border: var(--ws-hair);
          border-radius: 12px;
          padding: 9px 10px;
          display: flex;
          flex-direction: column;
          gap: 8px;
          flex: 0 0 auto;
          min-width: 0;
        }
        #win-workstation .ws-media-viewport {
          position: relative;
          min-height: 170px;
          max-height: 340px;
          border: var(--ws-hair-soft);
          border-radius: 10px;
          background: var(--ws-card);
          background-image:
            linear-gradient(to right, rgba(17, 17, 17, 0.04) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(17, 17, 17, 0.04) 1px, transparent 1px);
          background-size: 20px 20px;
          display: flex;
          align-items: center;
          justify-content: center;
          overflow: hidden;
          padding: 8px;
        }
        #win-workstation .ws-media-frame {
          position: relative;
          display: inline-flex;
          align-items: center;
          justify-content: center;
          max-width: 100%;
          max-height: 310px;
        }
        #win-workstation #wsMediaImg {
          display: block;
          max-width: 100%;
          max-height: 300px;
          object-fit: contain;
          border-radius: 6px;
          user-select: none;
        }
        #win-workstation #wsMediaVideo {
          display: block;
          width: 100%;
          max-height: 300px;
          border-radius: 6px;
          background: #000000;
          object-fit: contain;
        }
        #win-workstation .ws-audio-stage {
          width: 100%;
          display: flex;
          flex-direction: column;
          gap: 6px;
          align-items: stretch;
          padding: 4px;
        }
        #win-workstation #wsMediaAudio {
          width: 100%;
          height: 36px;
        }
        #win-workstation #wsMediaWaveformCanvas {
          width: 100%;
          height: 68px;
          display: block;
          border: var(--ws-hair-soft);
          border-radius: 8px;
          background: var(--ws-paper);
        }
        #win-workstation #wsMediaModelViewer {
          width: 100%;
          height: 240px;
          display: block;
          border-radius: 8px;
          background: var(--ws-paper);
        }
        #win-workstation #wsMediaMeshCanvas {
          width: 100%;
          height: 220px;
          display: block;
          border-radius: 8px;
          border: var(--ws-hair-soft);
          background: var(--ws-paper);
        }
        #win-workstation #wsCropOverlay {
          position: absolute;
          border: 1.5px solid #107a47;
          box-shadow: 0 0 0 9999px rgba(17, 17, 17, 0.28);
          box-sizing: border-box;
          touch-action: none;
          pointer-events: auto;
          cursor: move;
          z-index: 4;
        }
        #win-workstation .ws-crop-handle {
          position: absolute;
          width: 10px;
          height: 10px;
          background: #ffffff;
          border: 1.5px solid #111111;
          border-radius: 2px;
          box-sizing: border-box;
          touch-action: none;
        }
        #win-workstation .ws-transform-bar {
          display: flex;
          flex-direction: column;
          gap: 6px;
          padding: 8px 9px;
          border: var(--ws-hair-soft);
          border-radius: 10px;
          background: var(--ws-card);
          min-width: 0;
        }
        #win-workstation .ws-transform-row {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          gap: 6px;
        }
        #win-workstation .ws-transform-field {
          display: inline-flex;
          align-items: center;
          gap: 4px;
          font-family: var(--ws-mono);
          font-size: 10px;
          color: var(--ws-ink);
          white-space: nowrap;
        }
        #win-workstation .ws-input--num {
          width: 66px;
          padding: 3px 6px;
          font-size: 10.5px;
        }
        #win-workstation .ws-select--compact {
          width: auto;
          min-width: 78px;
          padding: 3px 6px;
          font-size: 10.5px;
        }
        body.tc-dragging-window #win-workstation iframe,
        body.tc-dragging-window #win-workstation model-viewer,
        body.tc-dragging-window #win-workstation webview {
          pointer-events: none !important;
        }

        /* Diff & patch preview boxes */
        #win-workstation .ws-diff-box {
          background: var(--ws-paper);
          border: var(--ws-hair);
          border-radius: 8px;
          padding: 8px 10px;
          font-family: var(--ws-mono);
          font-size: 11px;
          line-height: 1.5;
          overflow: auto;
          min-height: 120px;
          height: 220px;
          max-height: 60vh;
          resize: vertical;
          white-space: pre;
        }
        #win-workstation .ws-diff-box--compact {
          min-height: 60px;
          height: auto;
          max-height: none;
          resize: none;
          flex: 1 1 auto;
        }
        #win-workstation .ws-diff-line { display: block; padding: 0 4px; border-radius: 2px; }
        #win-workstation .ws-diff-add { color: var(--ws-pos); background: var(--ws-pos-bg); }
        #win-workstation .ws-diff-del { color: var(--ws-danger); background: var(--ws-danger-bg); }
        #win-workstation .ws-diff-hunk { color: var(--ws-faint); font-weight: 600; }
        #win-workstation .ws-diff-file { color: var(--ws-ink); font-weight: 700; border-bottom: var(--ws-hair-soft); margin: 4px 0 2px; }
        #win-workstation .ws-diff-ctx { color: var(--ws-ink); }
        #win-workstation .ws-patch-frame {
          background: var(--ws-card);
          border: var(--ws-hair);
          border-radius: 12px;
          padding: 8px 10px;
          display: flex;
          flex-direction: column;
          gap: 6px;
          flex: 0 0 auto;
          height: var(--ws-patch-h, 148px);
          min-height: 38px;
          max-height: 55vh;
          overflow: hidden;
        }
        #win-workstation .ws-patch-frame.is-collapsed {
          height: auto !important;
        }
        #win-workstation .ws-patch-frame.is-collapsed #wsPatchPreviewDiff {
          display: none;
        }

        /* Right pane stats, queue, trace, handoff */
        #win-workstation .ws-stats-2up {
          display: grid;
          grid-template-columns: repeat(2, minmax(0, 1fr));
          gap: 8px;
        }
        #win-workstation .ws-stat-card {
          background: var(--ws-paper);
          border: var(--ws-hair);
          border-radius: 12px;
          padding: 8px 9px;
          display: flex;
          flex-direction: column;
          gap: 2px;
          min-width: 0;
        }
        #win-workstation .ws-stat-label {
          font-size: 9px;
          font-weight: 700;
          letter-spacing: 0.08em;
          text-transform: uppercase;
          color: var(--ws-faint);
        }
        #win-workstation .ws-stat-val {
          font-family: var(--ws-mono);
          font-size: 16px;
          font-weight: 700;
          color: var(--ws-ink);
          font-variant-numeric: tabular-nums;
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        #win-workstation .ws-stat-sub {
          font-family: var(--ws-mono);
          font-size: 10px;
          color: var(--ws-muted);
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        #win-workstation .ws-queue-list,
        #win-workstation .ws-staged-list {
          display: flex;
          flex-direction: column;
          gap: 5px;
          min-height: 68px;
          max-height: 40vh;
          resize: vertical;
          overflow-y: auto;
        }
        #win-workstation .ws-queue-item {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
          padding: 4px 7px;
          background: var(--ws-card);
          border: var(--ws-hair-soft);
          border-radius: 8px;
          font-family: var(--ws-mono);
          font-size: 10px;
        }
        #win-workstation .ws-trace-dl {
          display: grid;
          grid-template-columns: auto minmax(0, 1fr);
          gap: 4px 10px;
          margin: 0;
          font-family: var(--ws-mono);
          font-size: 10px;
        }
        #win-workstation .ws-trace-dl dt { color: var(--ws-faint); white-space: nowrap; }
        #win-workstation .ws-trace-dl dd {
          margin: 0;
          color: var(--ws-ink);
          font-weight: 600;
          text-align: right;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        #win-workstation .ws-guardrail-row {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
        }
        #win-workstation .ws-check-label {
          display: inline-flex;
          align-items: center;
          gap: 5px;
          font-family: var(--ws-mono);
          font-size: 10px;
          color: var(--ws-ink);
          cursor: pointer;
          white-space: nowrap;
        }

        /* Responsive collapse (< 980px viewport or narrow container when tiled) */
        @media (max-width: 980px) {
          #win-workstation .ws-body {
            height: auto;
            max-height: calc(100vh - 120px);
            overflow-y: auto;
          }
          #win-workstation .ws-grid,
          #win-workstation .ws-grid.is-left-collapsed,
          #win-workstation .ws-grid.is-right-collapsed {
            grid-template-columns: 1fr;
            overflow: visible;
          }
          #win-workstation .ws-splitter { display: none; }
          #win-workstation .ws-pane { overflow-y: visible; }
          #win-workstation .ws-pane--left { border-right: 0; border-bottom: var(--ws-hair); }
          #win-workstation .ws-pane--right { border-left: 0; border-top: var(--ws-hair); }
        }
        @container wsbody (max-width: 920px) {
          #win-workstation .ws-body {
            overflow-y: auto;
          }
          #win-workstation .ws-grid,
          #win-workstation .ws-grid.is-left-collapsed,
          #win-workstation .ws-grid.is-right-collapsed {
            grid-template-columns: 1fr;
            overflow: visible;
          }
          #win-workstation .ws-splitter { display: none; }
          #win-workstation .ws-pane { overflow-y: visible; }
          #win-workstation .ws-pane--left { border-right: 0; border-bottom: var(--ws-hair); }
          #win-workstation .ws-pane--right { border-left: 0; border-top: var(--ws-hair); }
          #win-workstation #wsMediaStage {
            padding: 7px 8px;
            gap: 6px;
          }
          #win-workstation #wsMediaStage .ws-media-viewport {
            min-height: 150px;
            max-height: 260px;
          }
          #win-workstation #wsTransformBar {
            padding: 6px 8px;
          }
          #win-workstation #wsTransformBar .ws-transform-row {
            gap: 5px;
          }
        }
        @container wsbody (max-width: 680px) {
          #win-workstation #wsMediaStage {
            padding: 6px;
          }
          #win-workstation #wsMediaStage .ws-media-viewport {
            min-height: 130px;
            max-height: 210px;
            padding: 4px;
          }
          #win-workstation #wsTransformBar .ws-transform-row {
            flex-direction: column;
            align-items: stretch;
          }
          #win-workstation #wsTransformBar .ws-transform-field {
            justify-content: space-between;
            width: 100%;
          }
          #win-workstation #wsTransformBar .ws-btn {
            flex: 1 1 auto;
          }
        }

        /* Dark Mode: Pure Monochrome Black & White (Artboards 05 & 06 · #win-workstation-dark & /3dstudio) */
        html[data-theme="dark"],
        body.tc-dark,
        html[data-theme="dark"] #win-workstation,
        body.tc-dark #win-workstation,
        html[data-theme="dark"] [data-window-id="win-workstation"],
        body.tc-dark [data-window-id="win-workstation"],
        html[data-theme="dark"] #finderTab-3dstudio,
        body.tc-dark #finderTab-3dstudio {
          --ws-bg: #0e0e0e;
          --ws-card: #151515;
          --ws-paper: #1a1a1a;
          --ws-ink: #f5f5f5;
          --ws-muted: #a3a3a3;
          --ws-faint: #737373;
          --ws-line: #2e2e2e;
          --ws-pos: #ffffff;
          --ws-pos-bg: rgba(255, 255, 255, 0.12);
          --ws-danger: #d4d4d4;
          --ws-danger-bg: rgba(255, 255, 255, 0.08);
          --ws-hair: 1px solid #2e2e2e;
          --ws-hair-soft: 1px solid rgba(255, 255, 255, 0.16);
        }

        html[data-theme="dark"] #win-workstation .ws-body,
        body.tc-dark #win-workstation .ws-body,
        html[data-theme="dark"] #win-workstation .ws-pane--center,
        body.tc-dark #win-workstation .ws-pane--center {
          background: #0e0e0e;
          color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-topbar,
        body.tc-dark #win-workstation .ws-topbar,
        html[data-theme="dark"] #win-workstation .ws-pane--left,
        body.tc-dark #win-workstation .ws-pane--left,
        html[data-theme="dark"] #win-workstation .ws-pane--right,
        body.tc-dark #win-workstation .ws-pane--right,
        html[data-theme="dark"] #win-workstation .ws-card--celadon,
        body.tc-dark #win-workstation .ws-card--celadon,
        html[data-theme="dark"] #win-workstation .ws-model-card,
        body.tc-dark #win-workstation .ws-model-card,
        html[data-theme="dark"] #win-workstation .ws-queue-item,
        body.tc-dark #win-workstation .ws-queue-item {
          background: #151515;
          border-color: #2e2e2e;
          color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-card,
        body.tc-dark #win-workstation .ws-card,
        html[data-theme="dark"] #win-workstation .ws-stat-card,
        body.tc-dark #win-workstation .ws-stat-card,
        html[data-theme="dark"] #win-workstation .ws-ctx-list,
        body.tc-dark #win-workstation .ws-ctx-list,
        html[data-theme="dark"] #win-workstation .ws-input,
        body.tc-dark #win-workstation .ws-input,
        html[data-theme="dark"] #win-workstation .ws-select,
        body.tc-dark #win-workstation .ws-select,
        html[data-theme="dark"] #win-workstation .ws-textarea,
        body.tc-dark #win-workstation .ws-textarea {
          background: #1a1a1a;
          color: #f5f5f5;
          border-color: #2e2e2e;
        }
        html[data-theme="dark"] #win-workstation .ws-input:focus,
        body.tc-dark #win-workstation .ws-input:focus,
        html[data-theme="dark"] #win-workstation .ws-select:focus,
        body.tc-dark #win-workstation .ws-select:focus,
        html[data-theme="dark"] #win-workstation .ws-textarea:focus,
        body.tc-dark #win-workstation .ws-textarea:focus {
          border-color: #ffffff;
          box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.2);
        }

        /* Pitch-Black 3D Rodin Viewport Stage & TEE Audit / Space Notes Patch / Code Diff Console */
        html[data-theme="dark"] #win-workstation .ws-3d-viewport,
        body.tc-dark #win-workstation .ws-3d-viewport,
        html[data-theme="dark"] #win-workstation #wsModelViewerStage,
        body.tc-dark #win-workstation #wsModelViewerStage,
        html[data-theme="dark"] #win-workstation .ws-diff-box,
        body.tc-dark #win-workstation .ws-diff-box,
        html[data-theme="dark"] #win-workstation #wsAuditDiffBox,
        body.tc-dark #win-workstation #wsAuditDiffBox,
        html[data-theme="dark"] #win-workstation #wsPatchPreviewDiff,
        body.tc-dark #win-workstation #wsPatchPreviewDiff {
          background: #000000 !important;
          color: #f5f5f5 !important;
          border: 1.5px solid #ffffff !important;
        }
        html[data-theme="dark"] #win-workstation .ws-3d-viewport,
        body.tc-dark #win-workstation .ws-3d-viewport {
          background-image:
            linear-gradient(to right, rgba(255, 255, 255, 0.08) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(255, 255, 255, 0.08) 1px, transparent 1px) !important;
        }
        html[data-theme="dark"] #win-workstation .ws-patch-frame,
        body.tc-dark #win-workstation .ws-patch-frame {
          background: #0c0c0c;
          border-color: #2e2e2e;
          color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-diff-add,
        body.tc-dark #win-workstation .ws-diff-add {
          color: #ffffff;
          background: rgba(255, 255, 255, 0.14);
        }
        html[data-theme="dark"] #win-workstation .ws-diff-del,
        body.tc-dark #win-workstation .ws-diff-del {
          color: #a3a3a3;
          background: rgba(255, 255, 255, 0.06);
        }
        html[data-theme="dark"] #win-workstation .ws-diff-hunk,
        body.tc-dark #win-workstation .ws-diff-hunk {
          color: #a3a3a3;
        }
        html[data-theme="dark"] #win-workstation .ws-diff-file,
        body.tc-dark #win-workstation .ws-diff-file {
          color: #ffffff;
          border-bottom-color: #2e2e2e;
        }
        html[data-theme="dark"] #win-workstation .ws-diff-ctx,
        body.tc-dark #win-workstation .ws-diff-ctx {
          color: #f5f5f5;
        }

        /* Active Provider Pills, Mode Tabs, Tier Pills & Primary Dispatch / Commit Buttons */
        html[data-theme="dark"] #win-workstation .ws-seg-btn.is-active,
        body.tc-dark #win-workstation .ws-seg-btn.is-active,
        html[data-theme="dark"] #win-workstation button.ws-pill.is-active,
        body.tc-dark #win-workstation button.ws-pill.is-active,
        html[data-theme="dark"] #win-workstation .ws-pill.is-active,
        body.tc-dark #win-workstation .ws-pill.is-active,
        html[data-theme="dark"] #win-workstation .ws-tier-pill.is-active,
        body.tc-dark #win-workstation .ws-tier-pill.is-active,
        html[data-theme="dark"] #win-workstation .ws-ctx-row.is-selected,
        body.tc-dark #win-workstation .ws-ctx-row.is-selected,
        html[data-theme="dark"] #win-workstation .ws-btn--solid,
        body.tc-dark #win-workstation .ws-btn--solid,
        html[data-theme="dark"] #win-workstation #wsDispatchBtn,
        body.tc-dark #win-workstation #wsDispatchBtn,
        html[data-theme="dark"] #win-workstation #wsAuditProposeBtn,
        body.tc-dark #win-workstation #wsAuditProposeBtn,
        html[data-theme="dark"] #win-workstation #wsAuditCommitBtn,
        body.tc-dark #win-workstation #wsAuditCommitBtn,
        html[data-theme="dark"] #win-workstation #wsPreviewCommitBtn,
        body.tc-dark #win-workstation #wsPreviewCommitBtn,
        html[data-theme="dark"] #win-workstation #wsHandoffCommitBtn,
        body.tc-dark #win-workstation #wsHandoffCommitBtn,
        html[data-theme="dark"] #win-workstation #wsSaveGlbBtn,
        body.tc-dark #win-workstation #wsSaveGlbBtn,
        html[data-theme="dark"] #win-workstation .ws-badge--ink,
        body.tc-dark #win-workstation .ws-badge--ink {
          background: #ffffff !important;
          color: #000000 !important;
          border-color: #ffffff !important;
        }
        html[data-theme="dark"] #win-workstation .ws-ctx-row.is-selected .ws-ctx-src,
        body.tc-dark #win-workstation .ws-ctx-row.is-selected .ws-ctx-src {
          color: #000000 !important;
        }
        html[data-theme="dark"] #win-workstation button.ws-pill:hover,
        body.tc-dark #win-workstation button.ws-pill:hover,
        html[data-theme="dark"] #win-workstation .ws-seg-btn:hover,
        body.tc-dark #win-workstation .ws-seg-btn:hover,
        html[data-theme="dark"] #win-workstation .ws-splitter:hover,
        body.tc-dark #win-workstation .ws-splitter:hover,
        html[data-theme="dark"] #win-workstation .ws-splitter.is-dragging,
        body.tc-dark #win-workstation .ws-splitter.is-dragging {
          background: rgba(255, 255, 255, 0.1);
        }
        html[data-theme="dark"] #win-workstation .ws-splitter--h::before,
        body.tc-dark #win-workstation .ws-splitter--h::before {
          background: rgba(255, 255, 255, 0.28);
        }
        html[data-theme="dark"] #win-workstation .ws-omni-terminal,
        body.tc-dark #win-workstation .ws-omni-terminal,
        html[data-theme="dark"] #win-workstation .ws-atlas-frustum-stage,
        body.tc-dark #win-workstation .ws-atlas-frustum-stage {
          background: #000000 !important;
          color: #f5f5f5 !important;
          border: 1.5px solid #ffffff !important;
        }
        html[data-theme="dark"] #win-workstation .ws-omni-terminal-head,
        body.tc-dark #win-workstation .ws-omni-terminal-head {
          border-bottom-color: #2e2e2e !important;
          color: #a3a3a3 !important;
        }
        html[data-theme="dark"] #win-workstation .ws-omni-term-btn,
        body.tc-dark #win-workstation .ws-omni-term-btn {
          background: #0c0c0c !important;
          color: #f5f5f5 !important;
          border-color: #3a3a3a !important;
        }
        html[data-theme="dark"] #win-workstation .ws-omni-term-btn:hover,
        body.tc-dark #win-workstation .ws-omni-term-btn:hover {
          background: #ffffff !important;
          color: #000000 !important;
          border-color: #ffffff !important;
        }
        html[data-theme="dark"] #win-workstation .ws-omni-term-btn:focus-visible,
        body.tc-dark #win-workstation .ws-omni-term-btn:focus-visible {
          outline: 2px solid #ffffff !important;
          outline-offset: 2px;
        }
        html[data-theme="dark"] #win-workstation .ws-omni-terminal-hint,
        body.tc-dark #win-workstation .ws-omni-terminal-hint {
          color: #a3a3a3 !important;
          border-bottom-color: #242424 !important;
        }
        html[data-theme="dark"] #win-workstation .ws-omni-terminal-hint code,
        body.tc-dark #win-workstation .ws-omni-terminal-hint code {
          background: #171717 !important;
          color: #f5f5f5 !important;
          border-color: #2e2e2e !important;
        }
        html[data-theme="dark"] #win-workstation .ws-atlas-subject-box,
        body.tc-dark #win-workstation .ws-atlas-subject-box,
        html[data-theme="dark"] #win-workstation .ws-slash-hint-box,
        body.tc-dark #win-workstation .ws-slash-hint-box {
          background: #151515 !important;
          color: #f5f5f5 !important;
          border-color: #2e2e2e !important;
        }
        html[data-theme="dark"] #win-workstation .ws-atlas-empty,
        body.tc-dark #win-workstation .ws-atlas-empty {
          background: #151515;
          border-color: #2e2e2e;
          color: #a3a3a3;
        }
        html[data-theme="dark"] #win-workstation .ws-atlas-empty.is-error,
        body.tc-dark #win-workstation .ws-atlas-empty.is-error {
          background: rgba(255, 255, 255, 0.08);
          border-color: #d4d4d4;
          color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-atlas-task-pill.is-active,
        body.tc-dark #win-workstation .ws-atlas-task-pill.is-active,
        html[data-theme="dark"] #win-workstation #wsAtlasSaveBtn,
        body.tc-dark #win-workstation #wsAtlasSaveBtn {
          background: #ffffff !important;
          color: #000000 !important;
          border-color: #ffffff !important;
        }
        html[data-theme="dark"] #win-workstation #wsMediaStage,
        body.tc-dark #win-workstation #wsMediaStage,
        html[data-theme="dark"] #win-workstation #wsTransformBar,
        body.tc-dark #win-workstation #wsTransformBar,
        html[data-theme="dark"] #win-workstation #wsDropzone,
        body.tc-dark #win-workstation #wsDropzone {
          background: #151515;
          border-color: #2e2e2e;
          color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-media-viewport,
        body.tc-dark #win-workstation .ws-media-viewport,
        html[data-theme="dark"] #win-workstation #wsMediaWaveformCanvas,
        body.tc-dark #win-workstation #wsMediaWaveformCanvas,
        html[data-theme="dark"] #win-workstation #wsMediaMeshCanvas,
        body.tc-dark #win-workstation #wsMediaMeshCanvas,
        html[data-theme="dark"] #win-workstation #wsMediaModelViewer,
        body.tc-dark #win-workstation #wsMediaModelViewer {
          background: #000000;
          border-color: #2e2e2e;
          color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation #wsCropOverlay,
        body.tc-dark #win-workstation #wsCropOverlay {
          border-color: #ffffff;
        }
        html[data-theme="dark"] #win-workstation .ws-crop-handle,
        body.tc-dark #win-workstation .ws-crop-handle {
          background: #000000;
          border-color: #ffffff;
        }
        /* @-Mention Autocomplete, Chips, Validation & Inline Arena Cards */
        #win-workstation .ws-mention-wrap {
          position: relative;
        }
        #win-workstation .ws-mention-popover {
          position: absolute;
          left: 0;
          right: 0;
          bottom: calc(100% + 4px);
          z-index: 40;
          max-height: 220px;
          overflow-y: auto;
          background: var(--ws-paper);
          border: 1px solid var(--ws-ink);
          border-radius: 12px;
          box-shadow: 0 10px 28px rgba(17, 17, 17, 0.16);
          padding: 4px;
          display: flex;
          flex-direction: column;
          gap: 2px;
        }
        #win-workstation .ws-composer-tip {
          margin-top: 4px;
          font-family: var(--ws-mono);
          font-size: 10px;
          color: var(--ws-faint);
          line-height: 1.35;
        }
        #win-workstation .ws-mention-item {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          width: 100%;
          text-align: left;
          background: transparent;
          border: 1px solid transparent;
          border-radius: 8px;
          padding: 6px 8px;
          cursor: pointer;
          color: var(--ws-ink);
          font-size: 11px;
        }
        #win-workstation .ws-mention-item:hover,
        #win-workstation .ws-mention-item.is-active {
          background: #107a47;
          color: #ffffff;
          border-color: #107a47;
        }
        #win-workstation .ws-mention-item-main {
          display: flex;
          flex-direction: column;
          min-width: 0;
        }
        #win-workstation .ws-mention-item-short {
          font-family: var(--ws-mono);
          font-weight: 700;
          font-size: 11px;
        }
        #win-workstation .ws-mention-item-id {
          font-family: var(--ws-mono);
          font-size: 10px;
          opacity: 0.78;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }
        #win-workstation .ws-mention-gw {
          font-family: var(--ws-mono);
          font-size: 9px;
          font-weight: 700;
          padding: 1px 6px;
          border-radius: 9999px;
          border: 1px solid currentColor;
          flex-shrink: 0;
        }
        #win-workstation .ws-mention-chips {
          display: flex;
          flex-wrap: wrap;
          gap: 4px;
          margin-top: 6px;
        }
        #win-workstation .ws-mention-chip {
          display: inline-flex;
          align-items: center;
          gap: 4px;
          padding: 2px 8px;
          border-radius: 9999px;
          background: var(--ws-card);
          border: 1px solid var(--ws-pos);
          color: var(--ws-ink);
          font-family: var(--ws-mono);
          font-size: 10px;
          font-weight: 600;
        }
        #win-workstation .ws-mention-chip-rm {
          border: none;
          background: transparent;
          color: var(--ws-ink);
          cursor: pointer;
          font-size: 11px;
          line-height: 1;
          padding: 0 2px;
        }
        #win-workstation .ws-mention-validation {
          margin-top: 6px;
          padding: 6px 8px;
          border-radius: 10px;
          border: 1px solid var(--ws-danger);
          background: rgba(138, 28, 28, 0.06);
          color: var(--ws-ink);
          font-family: var(--ws-mono);
          font-size: 10px;
          display: flex;
          flex-direction: column;
          gap: 4px;
        }
        #win-workstation .ws-mention-validation.is-warning {
          border-color: var(--ws-ink);
          background: var(--ws-card);
        }
        #win-workstation .ws-mention-bad-tok {
          text-decoration: underline wavy var(--ws-danger);
          text-underline-offset: 2px;
          color: var(--ws-danger);
          font-weight: 700;
        }
        #win-workstation .ws-mention-cand-row {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          gap: 4px;
        }
        #win-workstation .ws-mention-cand-btn {
          padding: 2px 8px;
          border-radius: 9999px;
          border: 1px solid var(--ws-ink);
          background: var(--ws-paper);
          color: var(--ws-ink);
          font-family: var(--ws-mono);
          font-size: 10px;
          font-weight: 600;
          cursor: pointer;
        }
        #win-workstation .ws-mention-cand-btn:hover {
          background: var(--ws-pos);
          border-color: var(--ws-pos);
          color: #ffffff;
        }
        #win-workstation .ws-inline-arena-thread {
          display: flex;
          flex-direction: column;
          gap: 10px;
          margin-bottom: 10px;
        }
        #win-workstation .ws-inline-arena-card {
          background: var(--ws-paper);
          border: 1px solid var(--ws-ink);
          border-radius: 16px;
          padding: 12px;
          display: flex;
          flex-direction: column;
          gap: 10px;
        }
        #win-workstation .ws-inline-arena-hdr {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding-bottom: 8px;
          border-bottom: var(--ws-hair-soft);
        }
        #win-workstation .ws-inline-arena-prompt {
          font-size: 12px;
          font-weight: 600;
          color: var(--ws-ink);
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
          max-width: 360px;
        }
        #win-workstation .ws-inline-arena-controls {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          gap: 6px;
        }
        #win-workstation .ws-inline-arena-grid {
          display: grid;
          grid-template-columns: repeat(var(--ws-arena-cols, 2), minmax(0, 1fr));
          gap: 8px;
        }
        @media (max-width: 680px) {
          #win-workstation .ws-inline-arena-grid {
            grid-template-columns: 1fr;
          }
        }
        @container wsbody (max-width: 680px) {
          #win-workstation .ws-inline-arena-grid {
            grid-template-columns: 1fr;
          }
        }
        #win-workstation .ws-inline-arena-col {
          background: var(--ws-card);
          border: var(--ws-hair);
          border-radius: 12px;
          padding: 10px;
          display: flex;
          flex-direction: column;
          gap: 8px;
          min-width: 0;
        }
        #win-workstation .ws-inline-arena-col.is-winner {
          border: 2px solid var(--ws-pos);
          background: rgba(16, 122, 71, 0.08);
        }
        #win-workstation .ws-inline-arena-col-hdr {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
          font-family: var(--ws-mono);
          font-size: 11px;
          font-weight: 700;
          color: var(--ws-ink);
        }
        #win-workstation .ws-inline-arena-col-body {
          font-size: 12px;
          line-height: 1.5;
          color: var(--ws-ink);
          white-space: pre-wrap;
          word-break: break-word;
          min-height: 54px;
        }
        #win-workstation .ws-inline-arena-col-body.is-error {
          color: var(--ws-danger);
        }
        #win-workstation .ws-inline-arena-col-foot {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
          padding-top: 6px;
          border-top: var(--ws-hair-soft);
          font-family: var(--ws-mono);
          font-size: 10px;
          color: var(--ws-muted);
        }
        #win-workstation .ws-inline-arena-errbar {
          padding: 8px 10px;
          border-radius: 10px;
          border: 1px solid var(--ws-danger);
          background: rgba(138, 28, 28, 0.08);
          color: var(--ws-danger);
          font-family: var(--ws-mono);
          font-size: 11px;
        }
        #win-workstation .ws-inline-arena-swap {
          max-width: 150px;
          font-family: var(--ws-mono);
          font-size: 10px;
          padding: 2px 6px;
          border-radius: 9999px;
          border: var(--ws-hair);
          background: var(--ws-paper);
          color: var(--ws-ink);
        }
        html[data-theme="dark"] #win-workstation .ws-mention-popover,
        body.tc-dark #win-workstation .ws-mention-popover,
        html[data-theme="dark"] #win-workstation .ws-inline-arena-card,
        body.tc-dark #win-workstation .ws-inline-arena-card {
          background: #151515;
          border-color: #2e2e2e;
          color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-mention-item,
        body.tc-dark #win-workstation .ws-mention-item,
        html[data-theme="dark"] #win-workstation .ws-mention-cand-btn,
        body.tc-dark #win-workstation .ws-mention-cand-btn,
        html[data-theme="dark"] #win-workstation .ws-inline-arena-swap,
        body.tc-dark #win-workstation .ws-inline-arena-swap {
          background: #1a1a1a;
          color: #f5f5f5;
          border-color: #2e2e2e;
        }
        html[data-theme="dark"] #win-workstation .ws-mention-item:hover,
        body.tc-dark #win-workstation .ws-mention-item:hover,
        html[data-theme="dark"] #win-workstation .ws-mention-item.is-active,
        body.tc-dark #win-workstation .ws-mention-item.is-active,
        html[data-theme="dark"] #win-workstation .ws-mention-cand-btn:hover,
        body.tc-dark #win-workstation .ws-mention-cand-btn:hover {
          background: #ffffff;
          color: #000000;
          border-color: #ffffff;
        }
        html[data-theme="dark"] #win-workstation .ws-mention-chip,
        body.tc-dark #win-workstation .ws-mention-chip,
        html[data-theme="dark"] #win-workstation .ws-inline-arena-col,
        body.tc-dark #win-workstation .ws-inline-arena-col {
          background: #1a1a1a;
          border-color: #2e2e2e;
          color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-mention-chip-rm,
        body.tc-dark #win-workstation .ws-mention-chip-rm,
        html[data-theme="dark"] #win-workstation .ws-inline-arena-prompt,
        body.tc-dark #win-workstation .ws-inline-arena-prompt,
        html[data-theme="dark"] #win-workstation .ws-inline-arena-col-hdr,
        body.tc-dark #win-workstation .ws-inline-arena-col-hdr,
        html[data-theme="dark"] #win-workstation .ws-inline-arena-col-body,
        body.tc-dark #win-workstation .ws-inline-arena-col-body {
          color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-inline-arena-col.is-winner,
        body.tc-dark #win-workstation .ws-inline-arena-col.is-winner {
          border-color: #ffffff;
          background: rgba(255, 255, 255, 0.08);
        }
        html[data-theme="dark"] #win-workstation .ws-mention-validation,
        body.tc-dark #win-workstation .ws-mention-validation,
        html[data-theme="dark"] #win-workstation .ws-inline-arena-errbar,
        body.tc-dark #win-workstation .ws-inline-arena-errbar {
          background: #1a1a1a;
          border-color: #d4d4d4;
          color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-mention-bad-tok,
        body.tc-dark #win-workstation .ws-mention-bad-tok {
          color: #f5f5f5;
          text-decoration-color: #ffffff;
        }
        html[data-theme="dark"] #win-workstation .ws-composer-tip,
        body.tc-dark #win-workstation .ws-composer-tip,
        html[data-theme="dark"] #win-workstation .ws-inline-arena-col-foot,
        body.tc-dark #win-workstation .ws-inline-arena-col-foot {
          color: #a3a3a3;
        }
        html[data-theme="dark"] #win-workstation .ws-inline-arena-col-body.is-error,
        body.tc-dark #win-workstation .ws-inline-arena-col-body.is-error {
          color: #d4d4d4;
        }
      </style>"""
    return _re.sub(r"#win-workstation(?![A-Za-z0-9_-])", ".tc-ws-host", raw)


def _workstation_js() -> str:
    gateways_json = _safe_json_for_script(
        {g[0]: {"label": g[1], "badge": g[2], "kind": g[3], "privacy": g[4]} for g in GATEWAY_DEFS}
    )
    modes_json = _safe_json_for_script({m[0]: {"label": m[1], "hint": m[2]} for m in MODE_DEFS})
    tiers_json = _safe_json_for_script({t[0]: t[1] for t in RODIN_TIERS})
    atlas_tasks_json = _safe_json_for_script({t[0]: {"label": t[1], "price": t[2]} for t in ATLAS_TASK_TIERS})
    fallback_json = _safe_json_for_script(FALLBACK_MODELS)
    mentions_js = render_arena_mentions_js()

    template = r"""      <script id="workstationUiScript">
__ARENA_MENTIONS_JS__
      (function () {
        if (typeof window === 'undefined' || typeof document === 'undefined') return;

        const GATEWAYS = __GATEWAYS_JSON__;
        const MODES = __MODES_JSON__;
        const RODIN_TIERS = __TIERS_JSON__;
        const ATLAS_TASKS = __ATLAS_TASKS_JSON__;
        const FALLBACK_MODELS = __FALLBACK_JSON__;
        const SLASH_VERBS = ['atlas', 'image', 'video', 'audio', '3d', 'rig', 'text', 'mux'];

        const state = {
          initialized: false,
          gateway: 'atlas',
          mode: 'atlas',
          scope: 'user',
          ownerId: 'default_user',
          rodinTier: 'Regular',
          atlasTask: 'posedImages2Splats',
          maxCostUsd: 0.50,
          activeModelId: 'worldlabs/posedImages2Splats',
          modelsByGateway: {
            atlas: (FALLBACK_MODELS.atlas || []).slice(),
            tee: FALLBACK_MODELS.tee.slice(),
            heretic: FALLBACK_MODELS.heretic.slice(),
            openrouter: FALLBACK_MODELS.openrouter.slice(),
          },
          spaceFiles: [],
          spacePath: '/',
          rangerCursor: 0,
          drivePath: '/',
          driveDirs: [],
          driveFiles: [],
          driveAvailable: null,
          ctxFilter: 'all',
          selectedSource: 'space',
          selectedPath: '/src/main.py',
          selectedSha256: '',
          selectedMime: '',
          selectedProbe: null,
          selectedMediaUrl: '',
          selectedContent: null,
          attachedImageRefs: [],
          transform: {
            aspectLocked: true,
            aspectRatio: 'original',
            targetWidth: null,
            targetHeight: null,
            fitMode: 'contain',
            cropEnabled: false,
            cropNorm: { x: 0.0, y: 0.0, w: 1.0, h: 1.0 },
            outputFormat: '',
            quality: 90,
            meshScale: 1.0,
            meshMaxTex: '',
            audioSampleRate: '',
            audioLufs: false,
          },
          merkleRoot: '',
          lastGlbB64: '',
          lastGlbUrl: '',
          lastGlbPath: '/models3d/studio_mesh.glb',
          lastRodinUuid: '',
          lastAtlasOpId: '',
          lastAtlasPath: '',
          lastAtlasRubCam: null,
          lastAtlasSimulated: false,
          lastAtlasDepthConfidence: null,
          lastSlashRoute: null,
          stagedPlan: null,
          stagedPlanCommitted: false,
          lastVersionId: '',
          pendingNotesCount: 0,
          sessionSpendUsd: 0.0,
          jobs: [],
          stagedOutputs: [],
          arenaModelsCatalog: [],
          mentionBindings: Object.create(null),
          mentionPopoverItems: [],
          mentionActiveIdx: 0,
          mentionActiveRange: null,
          inlineArenaCards: [],
          statusData: null,
        };

        const controllers = {};
        let refreshTimer = null;
        let modelViewerLoader = null;
        let wasVisible = false;
        let visObserver = null;

        const el = (id) => document.getElementById(id);
        const esc = (v) => String(v == null ? '' : v).replace(/[&<>"']/g, (c) => (
          { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
        ));

        function safeStorageGet(key) {
          try { return window.localStorage ? window.localStorage.getItem(key) : null; }
          catch (e) { return null; }
        }

        function resolvePeerId() {
          if (typeof window.myPeerId !== 'undefined' && window.myPeerId) return String(window.myPeerId);
          return safeStorageGet('tincan_peer_id') || 'default_user';
        }

        function resolveSpaceCtx() {
          let qScope = '';
          let qOwner = '';
          try {
            if (typeof window !== 'undefined' && window.location && window.location.search) {
              const qp = new URLSearchParams(window.location.search);
              qScope = qp.get('scope') || '';
              qOwner = qp.get('owner') || '';
            }
          } catch (e) {}
          const domOwner = (el('spaceOwnerInput') && el('spaceOwnerInput').value) ? String(el('spaceOwnerInput').value).trim() : '';
          const scope = qScope || ((typeof window.currentSpaceScope !== 'undefined' && window.currentSpaceScope)
            ? String(window.currentSpaceScope) : state.scope);
          const owner = qOwner || ((typeof window.currentSpaceOwner !== 'undefined' && window.currentSpaceOwner)
            ? String(window.currentSpaceOwner) : (domOwner || resolvePeerId()));
          return { scope: scope || 'user', ownerId: owner || 'default_user' };
        }

        function notify(msg, isError) {
          const noteEl = el('wsTraceNote');
          if (noteEl) {
            noteEl.textContent = msg;
            noteEl.title = msg;
            noteEl.style.color = isError ? 'var(--ws-danger)' : 'var(--ws-ink)';
          }
          if (typeof window.showQuickNotification === 'function') {
            try { window.showQuickNotification(msg); } catch (e) {}
          }
        }

        function isWindowVisible(winEl) {
          if (!winEl) return false;
          if (winEl.classList.contains('hidden') || winEl.classList.contains('minimized')) return false;
          if (winEl.style && winEl.style.display === 'none') return false;
          return true;
        }

        function openWindowSafe(winId) {
          if (typeof window.toggleWindow === 'function') {
            const target = el(winId);
            if (target && !isWindowVisible(target)) {
              window.toggleWindow(winId);
              return;
            }
            if (target && typeof window.bringToFront === 'function') {
              window.bringToFront(target);
              return;
            }
          }
          const target = el(winId);
          if (!target) return;
          target.classList.remove('hidden', 'minimized');
          target.style.display = 'flex';
          if (typeof window.bringToFront === 'function') {
            try { window.bringToFront(target); } catch (e) {}
          }
        }

        function abortChannel(name) {
          if (controllers[name]) {
            try { controllers[name].abort(); } catch (e) {}
          }
          if (typeof AbortController !== 'undefined') {
            controllers[name] = new AbortController();
            return controllers[name].signal;
          }
          return undefined;
        }

        async function apiJson(url, opts) {
          opts = opts || {};
          if (typeof fetch !== 'function') throw new Error('fetch unavailable');
          const signal = opts.channel ? abortChannel(opts.channel) : undefined;
          const headers = opts.body ? { 'Content-Type': 'application/json' } : {};
          const res = await fetch(url, {
            method: opts.method || (opts.body ? 'POST' : 'GET'),
            headers,
            body: opts.body ? JSON.stringify(opts.body) : undefined,
            credentials: 'same-origin',
            cache: 'no-store',
            signal,
          });
          let data = {};
          try { data = await res.json(); } catch (e) { data = {}; }
          if (!res.ok) {
            const err = new Error(data.error || ('HTTP ' + res.status));
            err.status = res.status;
            err.data = data;
            throw err;
          }
          return data;
        }

        function slugifyDirective(text) {
          const clean = String(text || '')
            .toLowerCase()
            .replace(/[^a-z0-9]+/g, '_')
            .replace(/^_+|_+$/g, '')
            .slice(0, 24);
          return clean || 'studio_mesh';
        }

        function formatCtxLen(n) {
          const v = Number(n || 0);
          if (!v) return '128K ctx';
          if (v >= 1000000) return (v / 1048576).toFixed(1).replace(/\.0$/, '') + 'M ctx';
          if (v >= 1000) return Math.round(v / 1000) + 'K ctx';
          return v + ' ctx';
        }

        function formatModelPrice(p) {
          if (!p || typeof p !== 'object') return 'Pooled rate';
          if (p.prompt_per_1m != null) {
            return '$' + Number(p.prompt_per_1m).toFixed(2) + ' / $' + Number(p.completion_per_1m || 0).toFixed(2) + ' per 1M';
          }
          if (typeof p.prompt === 'string' && p.prompt.indexOf('/') !== -1) {
            return '$' + p.prompt;
          }
          const pin = Number(p.prompt || 0);
          const pout = Number(p.completion || 0);
          if (!pin && !pout) return 'Included';
          if (pin < 0.01 && pout < 0.01) {
            return '$' + (pin * 1e6).toFixed(2) + ' / $' + (pout * 1e6).toFixed(2) + ' per 1M';
          }
          return '$' + pin.toFixed(2) + ' / $' + pout.toFixed(2);
        }

        function addJob(id, kind, label, status, detail) {
          state.jobs.unshift({
            id: String(id || (kind + '-' + Math.random().toString(16).slice(2, 7))),
            kind,
            label,
            status,
            detail: detail || '',
            ts: new Date().toLocaleTimeString([], { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' }),
          });
          if (state.jobs.length > 14) state.jobs.length = 14;
          renderJobQueue();
        }

        function renderJobQueue() {
          const box = el('wsJobQueueList');
          if (!box) return;
          if (!state.jobs.length) {
            box.innerHTML = '<div class="ws-muted-xs">No jobs dispatched yet. Select a directive and run 3D, TEE Audit, or Arena.</div>';
            return;
          }
          box.innerHTML = state.jobs.map((j) => {
            const cls = j.status === 'ERROR' || j.status === 'FAILED' || j.status === 'BLOCKED'
              ? 'ws-badge--danger'
              : (j.status === 'DONE' || j.status === 'COMMITTED' ? 'ws-badge--pos' : 'ws-badge--ink');
            return '<div class="ws-queue-item">' +
              '<div class="ws-truncate"><strong>' + esc(j.id) + '</strong> · ' + esc(j.label) +
              (j.detail ? ' <span class="ws-muted">(' + esc(j.detail) + ')</span>' : '') + '</div>' +
              '<span class="ws-badge ' + cls + '">' + esc(j.status) + '</span>' +
              '</div>';
          }).join('');
        }

        function recordStagedOutput(item) {
          state.stagedOutputs = state.stagedOutputs.filter((x) => x.key !== item.key);
          state.stagedOutputs.unshift(item);
          if (state.stagedOutputs.length > 8) state.stagedOutputs.length = 8;
          renderStagedOutputs();
        }

        function renderStagedOutputs() {
          const box = el('wsStagedList');
          if (!box) return;
          if (!state.stagedOutputs.length) {
            box.innerHTML = '<div class="ws-muted-xs">No staged .glb or Space patch artifacts yet.</div>';
            return;
          }
          box.innerHTML = state.stagedOutputs.map((o) => {
            const cls = o.committed ? 'ws-badge--pos' : 'ws-badge--ink';
            return '<div class="ws-queue-item">' +
              '<span class="ws-truncate" title="' + esc(o.label) + '">' + esc(o.label) + '</span>' +
              '<span class="ws-badge ' + cls + '">' + esc(o.status) + '</span>' +
              '</div>';
          }).join('');
        }

        function renderTrace() {
          const spendEl = el('wsTraceSpend');
          const privEl = el('wsTracePrivacy');
          const merkleEl = el('wsTraceMerkle');
          const merkleBadge = el('wsMerkleBadge');
          const scopeBadge = el('wsSpaceScopeBadge');

          const cap = Number((el('wsMaxCostSelect') && el('wsMaxCostSelect').value) || state.maxCostUsd || 0.50);
          if (spendEl) spendEl.textContent = '$' + state.sessionSpendUsd.toFixed(4) + ' / $' + cap.toFixed(2) + ' cap';
          if (privEl) {
            const gwMeta = GATEWAYS[state.gateway] || GATEWAYS.tee;
            const encl = el('wsEnclaveGuardToggle');
            privEl.textContent = gwMeta.privacy + (encl && encl.checked && state.gateway === 'tee' ? ' · Zero-Retention' : '');
          }
          const shortMerkle = state.merkleRoot ? state.merkleRoot.slice(0, 12) : '--';
          if (merkleEl) {
            merkleEl.textContent = shortMerkle;
            merkleEl.title = state.merkleRoot || 'Space Merkle Root';
          }
          if (merkleBadge) {
            merkleBadge.textContent = 'merkle: ' + shortMerkle;
            merkleBadge.title = state.merkleRoot || 'Space Merkle Root';
          }
          if (scopeBadge) {
            scopeBadge.textContent = state.scope + ':' + state.ownerId;
          }
        }

        function renderActiveModelCard() {
          const list = state.modelsByGateway[state.gateway] || [];
          const sel = el('wsModelSelect');
          const wantedId = (sel && sel.value) || state.activeModelId;
          const m = list.find((x) => x.id === wantedId) || list[0] || { id: wantedId, name: wantedId };
          if (m && m.id) state.activeModelId = m.id;

          const gwMeta = GATEWAYS[state.gateway] || GATEWAYS.tee;
          const nameEl = el('wsActiveModelName');
          const idEl = el('wsActiveModelId');
          const ctxEl = el('wsActiveModelCtx');
          const priceEl = el('wsActiveModelPrice');
          const badgeEl = el('wsActiveModelBadge');
          const auditModelTag = el('wsAuditModelTag');

          if (nameEl) nameEl.textContent = m.name || m.id || 'Model';
          if (idEl) idEl.textContent = m.id || '';
          if (ctxEl) ctxEl.textContent = formatCtxLen(m.context_length);
          if (priceEl) priceEl.textContent = formatModelPrice(m.pricing);
          if (badgeEl) {
            badgeEl.textContent = gwMeta.badge;
            badgeEl.className = 'ws-badge ' + (
              gwMeta.kind === 'attested' ? 'ws-badge--pos' : (gwMeta.kind === 'uncensored' ? 'ws-badge--ink' : '')
            );
          }
          if (auditModelTag) auditModelTag.textContent = m.id || 'nanogpt/TEE/deepseek-v4.1-flash';
          renderTrace();
        }

        function populateModelSelect() {
          const sel = el('wsModelSelect');
          if (!sel) return;
          const list = (state.modelsByGateway[state.gateway] || []).filter(
            (m) => !String(m.id || '').startsWith('ronin/')
          );
          const effective = list.length ? list : (FALLBACK_MODELS[state.gateway] || []);
          sel.innerHTML = effective.map((m) => (
            '<option value="' + esc(m.id) + '">' + esc(m.name || m.id) + '</option>'
          )).join('');
          const match = effective.find((m) => m.id === state.activeModelId);
          if (match) {
            sel.value = match.id;
          } else if (effective.length) {
            sel.value = effective[0].id;
            state.activeModelId = effective[0].id;
          }
          renderActiveModelCard();
        }

        function parseSlashDirective(rawInput) {
          const text = String(rawInput == null ? '' : rawInput).trim();
          const m = text.match(/^\/(atlas|image|video|audio|3d|rig|text|mux)(?:\s+(.*))?$/i);
          if (!m) {
            return {
              is_slash: false,
              command: state.mode === 'atlas' ? 'atlas' : state.mode,
              subcommand: state.mode === 'atlas' ? 'splat' : '',
              pill_label: state.mode === 'atlas' ? '● /atlas splat' : ('● /' + state.mode),
              atlas_task: state.atlasTask || 'posedImages2Splats',
              target_path: state.lastAtlasPath || '/worlds/output.spz',
              prompt: text,
            };
          }
          const cmd = m[1].toLowerCase();
          const rest = String(m[2] || '').trim();
          const tokens = rest ? rest.split(/\s+/) : [];
          let sub = '';
          let atlasTask = state.atlasTask || 'posedImages2Splats';
          if (cmd === 'atlas') {
            const first = (tokens[0] || '').toLowerCase();
            if (['pose', 'splat', 'splats', 'flythrough', 'mesh', 'chisel', 'text2img', 'generate'].includes(first)) {
              sub = first === 'splats' ? 'splat' : first;
              tokens.shift();
            } else {
              sub = 'splat';
            }
            const taskMap = {
              pose: 'images2PosedRGBD',
              splat: 'posedImages2Splats',
              flythrough: 'atlasGenerate',
              generate: 'atlasGenerate',
              mesh: 'splats2Mesh',
              chisel: 'atlasChisel',
              text2img: 'atlasTextToImage',
            };
            atlasTask = taskMap[sub] || 'posedImages2Splats';
          } else if (cmd === 'audio') {
            const first = (tokens[0] || '').toLowerCase();
            if (['tts', 'music', 'sfx'].includes(first)) {
              sub = first;
              tokens.shift();
            } else {
              sub = 'music';
            }
          }
          const pathTok = tokens.find((t) => t.startsWith('/') && !t.startsWith('//'));
          const defaultTargets = {
            atlas: '/worlds/output.spz',
            image: '/images/omni_frame.png',
            video: '/videos/output.mp4',
            audio: '/audio/output.wav',
            '3d': '/models3d/studio_mesh.glb',
            rig: '/models3d/studio_rigged.glb',
            text: '/notes/omni_summary.md',
            mux: '/videos/output.mp4',
          };
          const icons = {
            atlas: '●',
            image: '◐',
            video: '▶',
            audio: '♪',
            '3d': '◆',
            rig: '🦴',
            text: '¶',
            mux: '⊕',
          };
          const pillLabel = (icons[cmd] || '●') + ' /' + cmd + (sub ? (' ' + sub) : '');
          return {
            is_slash: true,
            command: cmd,
            subcommand: sub,
            pill_label: pillLabel,
            atlas_task: cmd === 'atlas' ? atlasTask : null,
            target_path: pathTok || defaultTargets[cmd] || '/worlds/output.spz',
            prompt: rest,
          };
        }

        function updateSlashOmnibarHint() {
          const dirInput = el('wsDirectiveInput');
          const badge = el('wsSlashRouteBadge');
          const raw = (dirInput && dirInput.value) || '';
          const parsed = parseSlashDirective(raw);
          state.lastSlashRoute = parsed;
          if (badge) {
            badge.textContent = parsed.pill_label;
            badge.className = 'ws-badge ' + (parsed.is_slash || state.mode === 'atlas' ? 'ws-badge--pos' : '');
          }
          return parsed;
        }

        function updateOutputTargetTag() {
          const tag = el('wsOutputTargetTag');
          const dirInput = el('wsDirectiveInput');
          const dirText = (dirInput && dirInput.value.trim()) || '';
          const parsed = updateSlashOmnibarHint();
          if (parsed && parsed.is_slash) {
            if (tag) tag.textContent = parsed.target_path;
            return;
          }
          if (state.mode === 'atlas') {
            if (tag) tag.textContent = state.lastAtlasPath || '/worlds/';
          } else if (state.mode === '3d') {
            if (!state.selectedPath || !/\.glb$/i.test(state.selectedPath)) {
              state.lastGlbPath = '/models3d/' + slugifyDirective(dirText) + '.glb';
            }
            if (tag) tag.textContent = state.lastGlbPath;
          } else {
            const p = (state.selectedSource === 'space' && state.selectedPath) ? state.selectedPath : '/notes/tee_audit.patch';
            if (tag) tag.textContent = '/notes/' + p.replace(/^\/+/, '');
            const auditPathEl = el('wsAuditTargetPath');
            if (auditPathEl) auditPathEl.textContent = state.selectedPath || '/src/main.py';
          }
        }

        function _wsNormDir(p) {
          const clean = '/' + String(p || '/').replace(/^\/+|\/+$/g, '');
          return clean === '/' ? '/' : clean;
        }

        function _wsParentDir(p) {
          const norm = _wsNormDir(p);
          if (norm === '/') return '/';
          const parts = norm.split('/').filter(Boolean);
          parts.pop();
          return parts.length ? ('/' + parts.join('/')) : '/';
        }

        function _wsFileIcon(path, kind) {
          if (kind === 'up') return '↰';
          if (kind === 'dir') return '📁';
          const ext = String(path || '').split('.').pop().toLowerCase();
          if (['mp3', 'wav', 'ogg', 'm4a', 'flac'].includes(ext)) return '🎵';
          if (['mp4', 'webm', 'mov'].includes(ext)) return '🎬';
          if (['png', 'jpg', 'jpeg', 'webp', 'gif', 'svg'].includes(ext)) return '🖼';
          if (['glb', 'gltf', 'spz', 'ply', 'obj'].includes(ext)) return '🧊';
          if (ext === 'py') return '🐍';
          if (['js', 'ts', 'tsx', 'jsx'].includes(ext)) return '⚡';
          if (['json', 'yaml', 'yml', 'toml'].includes(ext)) return '🔧';
          if (['md', 'txt'].includes(ext)) return '📝';
          return '📄';
        }

        function _wsFmtSize(bytes) {
          const n = Number(bytes || 0);
          if (!n) return '';
          if (n < 1024) return n + 'B';
          if (n < 1024 * 1024) return (n / 1024).toFixed(1) + 'K';
          return (n / (1024 * 1024)).toFixed(1) + 'M';
        }

        function _buildSpaceDirEntries(files, currentDir) {
          const dirNorm = _wsNormDir(currentDir);
          const prefix = dirNorm === '/' ? '/' : (dirNorm + '/');
          const subDirCounts = new Map();
          const immediateFiles = [];

          (files || []).forEach((f) => {
            const rawPath = '/' + String((f && f.path) || '').replace(/^\/+/, '');
            if (!rawPath.startsWith(prefix)) return;
            const rel = rawPath.slice(prefix.length);
            if (!rel) return;
            const slashIdx = rel.indexOf('/');
            if (slashIdx === -1) {
              immediateFiles.push({
                source: 'space',
                path: rawPath,
                kind: 'file',
                label: rel,
                size: f.size_bytes,
                sha256: f.sha256 || '',
                mime_type: f.mime_type || '',
              });
            } else {
              const subName = rel.slice(0, slashIdx);
              const subPath = (dirNorm === '/' ? '' : dirNorm) + '/' + subName;
              subDirCounts.set(subPath, (subDirCounts.get(subPath) || 0) + 1);
            }
          });

          const out = [];
          if (dirNorm !== '/') {
            out.push({
              source: 'space',
              path: _wsParentDir(dirNorm),
              kind: 'up',
              label: '.. (up)',
              tag: 'up',
            });
          }
          Array.from(subDirCounts.entries())
            .sort((a, b) => a[0].localeCompare(b[0]))
            .forEach(([subPath, count]) => {
              const name = subPath.split('/').pop();
              out.push({
                source: 'space',
                path: subPath,
                kind: 'dir',
                label: name + '/',
                tag: count + (count === 1 ? ' item' : ' items'),
              });
            });
          immediateFiles
            .sort((a, b) => a.label.localeCompare(b.label))
            .forEach((f) => out.push(f));
          return out;
        }

        function isThumbableMediaPath(path) {
          return /\.(png|jpe?g|webp|gif|svg|avif|heic|heif|mp4|webm|mov|m4v)$/i.test(String(path || ''));
        }

        function inferMediaModality(path, mime, probe) {
          if (probe && probe.modality && probe.modality !== 'unknown') return probe.modality;
          const m = String(mime || '').toLowerCase();
          const p = String(path || '').toLowerCase();
          if (m.startsWith('image/') || /\.(png|jpe?g|webp|gif|svg|avif|heic|heif|exr)$/.test(p)) return 'image';
          if (m.startsWith('video/') || /\.(mp4|webm|mov|m4v|ogv|mkv)$/.test(p)) return 'video';
          if (m.startsWith('audio/') || /\.(mp3|wav|ogg|m4a|flac|aac|opus)$/.test(p)) return 'audio';
          if (/\.(glb|gltf|obj|stl|ply|spz|usdz)$/.test(p) || m.includes('gltf') || m.includes('model/')) return 'model3d';
          if (/\.dxf$/.test(p) || m.includes('dxf')) return 'vector';
          if (/\.pdf$/.test(p) || m === 'application/pdf') return 'document';
          return 'unknown';
        }

        function isMediaOrBinaryPath(path, mime) {
          return inferMediaModality(path, mime, null) !== 'unknown';
        }

        function buildSpaceRawUrl(path, sha256) {
          const base = '/api/space/file?raw=1' +
            '&scope=' + encodeURIComponent(state.scope || 'user') +
            '&owner_id=' + encodeURIComponent(state.ownerId || 'default_user') +
            '&path=' + encodeURIComponent(path || '/');
          return sha256 ? (base + '&v=' + encodeURIComponent(sha256)) : base;
        }

        function buildMediaPreviewUrl(path, sha256, w, h, fit) {
          const pw = Number(w || 64);
          const ph = Number(h || 64);
          const pfit = fit || 'cover';
          return '/api/media/preview?w=' + pw + '&h=' + ph + '&fit=' + encodeURIComponent(pfit) +
            '&v=' + encodeURIComponent(sha256 || '0') +
            '&scope=' + encodeURIComponent(state.scope || 'user') +
            '&owner_id=' + encodeURIComponent(state.ownerId || 'default_user') +
            '&path=' + encodeURIComponent(path || '/');
        }

        function renderAttachedRefsBadge() {
          const badge = el('wsMediaAttachedRefsBadge');
          if (!badge) return;
          const n = (state.attachedImageRefs || []).length;
          badge.textContent = n + (n === 1 ? ' image ref' : ' image refs');
          badge.classList.toggle('hidden', n === 0);
        }

        function attachImageRef(refObj) {
          if (!refObj || !refObj.path) return;
          const list = (state.attachedImageRefs || []).filter((r) => r.path !== refObj.path);
          list.unshift({
            type: 'image',
            name: refObj.name || String(refObj.path).split('/').pop() || 'image.png',
            path: refObj.path,
            url: refObj.url || buildSpaceRawUrl(refObj.path, refObj.sha256 || ''),
            mimeType: refObj.mimeType || 'image/png',
            mime_type: refObj.mimeType || 'image/png',
            sha256: refObj.sha256 || '',
            base64: refObj.base64 || '',
          });
          if (list.length > 14) list.length = 14;
          state.attachedImageRefs = list;
          renderAttachedRefsBadge();
        }

        function renderRangerCrumbs() {
          const bar = el('wsRangerCrumbs');
          if (!bar) return;
          const activeDir = state.ctxFilter === 'drive' ? _wsNormDir(state.drivePath) : _wsNormDir(state.spacePath);
          const src = state.ctxFilter === 'drive' ? 'drive' : 'space';
          const parts = activeDir.split('/').filter(Boolean);
          const segs = ['<button type="button" class="ws-crumb-btn" data-crumb-src="' + src + '" data-crumb-path="/">/</button>'];
          let acc = '';
          parts.forEach((seg) => {
            acc += '/' + seg;
            segs.push('<span class="ws-muted-xs">›</span>');
            segs.push('<button type="button" class="ws-crumb-btn" data-crumb-src="' + src + '" data-crumb-path="' + esc(acc) + '">' + esc(seg) + '</button>');
          });
          bar.innerHTML =
            '<div class="ws-crumb-trail">' + segs.join('') + '</div>' +
            '<span class="ws-muted-xs" title="Ranger keys: j/k move · l/Enter open · h/Backspace up">j/k · h/l</span>';
          bar.querySelectorAll('.ws-crumb-btn').forEach((btn) => {
            btn.onclick = () => selectContextItem(btn.dataset.crumbSrc, 'dir', btn.dataset.crumbPath);
          });
        }

        function renderContextList() {
          const box = el('wsContextList');
          const selBadge = el('wsSelectedCtxPath');
          if (selBadge) selBadge.textContent = state.selectedPath || 'none';
          renderRangerCrumbs();
          if (!box) return;

          const items = [];
          if (state.ctxFilter === 'all' || state.ctxFilter === 'space') {
            _buildSpaceDirEntries(state.spaceFiles || [], state.spacePath || '/').forEach((entry) => {
              items.push(entry);
            });
          }
          if (state.ctxFilter === 'all' || state.ctxFilter === 'drive') {
            if (state.drivePath && state.drivePath !== '/') {
              items.push({ source: 'drive', path: _wsParentDir(state.drivePath), kind: 'up', label: '.. (drive up)', tag: 'drive' });
            }
            (state.driveDirs || []).forEach((d) => {
              items.push({ source: 'drive', path: d.path, kind: 'dir', label: d.name + '/', tag: 'drive dir' });
            });
            (state.driveFiles || []).forEach((f) => {
              const nm = String(f.path || '').split('/').pop() || f.path;
              items.push({ source: 'drive', path: f.path, kind: 'file', label: nm, size: f.size_bytes, tag: 'drive' });
            });
          }

          state._rangerItems = items;
          if (!items.length) {
            box.innerHTML = '<div class="ws-muted-xs" style="padding:8px;">Empty folder. Press h or click / to go up.</div>';
            return;
          }
          if (state.rangerCursor >= items.length) state.rangerCursor = Math.max(0, items.length - 1);

          box.innerHTML = items.map((it, idx) => {
            const active = (it.source === state.selectedSource && it.path === state.selectedPath && it.kind === 'file') ? ' is-selected' : '';
            const focused = idx === state.rangerCursor ? ' is-cursor' : '';
            const icon = _wsFileIcon(it.path, it.kind);
            const label = it.label || it.path;
            const sizeStr = it.kind === 'file' ? _wsFmtSize(it.size) : '';
            const tag = it.tag || (it.kind === 'dir' ? 'dir' : (it.kind === 'up' ? 'up' : (sizeStr || it.source)));
            const thumbHtml = (it.source === 'space' && it.kind === 'file' && isThumbableMediaPath(it.path))
              ? '<img class="ws-ctx-thumb" loading="lazy" alt="" src="' + esc(buildMediaPreviewUrl(it.path, it.sha256 || '', 64, 64, 'cover')) + '">'
              : '<span>' + icon + '</span>';
            return '<button type="button" role="option" class="ws-ctx-row' + active + focused + '" data-idx="' + idx + '" data-src="' + esc(it.source) + '" data-kind="' + esc(it.kind) + '" data-path="' + esc(it.path) + '">' +
              '<span class="ws-ctx-row-main">' + thumbHtml + '<span class="ws-truncate">' + esc(label) + '</span></span>' +
              '<span class="ws-ctx-src">' + esc(tag) + '</span>' +
              '</button>';
          }).join('');

          box.querySelectorAll('.ws-ctx-row').forEach((btn) => {
            btn.onclick = () => {
              state.rangerCursor = Number(btn.dataset.idx || 0);
              selectContextItem(btn.dataset.src, btn.dataset.kind, btn.dataset.path);
            };
          });

          if (!box._rangerKeysBound) {
            box._rangerKeysBound = true;
            box.addEventListener('keydown', (ev) => {
              const list = state._rangerItems || [];
              if (!list.length) return;
              if (ev.key === 'j' || ev.key === 'ArrowDown') {
                ev.preventDefault();
                state.rangerCursor = Math.min(list.length - 1, (state.rangerCursor || 0) + 1);
                renderContextList();
              } else if (ev.key === 'k' || ev.key === 'ArrowUp') {
                ev.preventDefault();
                state.rangerCursor = Math.max(0, (state.rangerCursor || 0) - 1);
                renderContextList();
              } else if (ev.key === 'l' || ev.key === 'ArrowRight' || ev.key === 'Enter') {
                ev.preventDefault();
                const cur = list[state.rangerCursor || 0];
                if (cur) selectContextItem(cur.source, cur.kind, cur.path);
              } else if (ev.key === 'h' || ev.key === 'ArrowLeft' || ev.key === 'Backspace') {
                ev.preventDefault();
                if (state.ctxFilter === 'drive') {
                  if (state.drivePath && state.drivePath !== '/') {
                    selectContextItem('drive', 'up', _wsParentDir(state.drivePath));
                  }
                } else if (state.spacePath && state.spacePath !== '/') {
                  selectContextItem('space', 'up', _wsParentDir(state.spacePath));
                }
              }
            });
          }
        }

        function parseAspectRatioString(str) {
          if (!str || str === 'original' || str === 'free') return null;
          const m = String(str).match(/^(\d+(?:\.\d+)?):(\d+(?:\.\d+)?)$/);
          if (!m) return null;
          const a = parseFloat(m[1]);
          const b = parseFloat(m[2]);
          return (a > 0 && b > 0) ? (a / b) : null;
        }

        function computeAspectDimensions(srcW, srcH, changedAxis, val, aspectMode, aspectRatioStr) {
          const w0 = Number(srcW || 0);
          const h0 = Number(srcH || 0);
          const v = Math.round(Number(val || 0));
          if (!(v > 0)) return { width: w0 || null, height: h0 || null };
          let ratio = parseAspectRatioString(aspectRatioStr);
          if (!ratio && aspectMode !== 'free' && w0 > 0 && h0 > 0) {
            ratio = w0 / h0;
          }
          if (!ratio || aspectMode === 'free') {
            return changedAxis === 'w'
              ? { width: v, height: h0 > 0 ? h0 : v }
              : { width: w0 > 0 ? w0 : v, height: v };
          }
          if (changedAxis === 'w') {
            return { width: v, height: Math.max(16, Math.round(v / ratio)) };
          }
          return { width: Math.max(16, Math.round(v * ratio)), height: v };
        }

        function applyCropHandleDrag(startCrop, handle, dxNorm, dyNorm, aspectRatioNum) {
          const base = startCrop || { x: 0, y: 0, w: 1, h: 1 };
          let left = Number(base.x || 0);
          let top = Number(base.y || 0);
          let right = left + Number(base.w || 1);
          let bottom = top + Number(base.h || 1);
          const minSize = 0.05;
          const dx = Number(dxNorm || 0);
          const dy = Number(dyNorm || 0);

          if (handle === 'move') {
            const w = right - left;
            const h = bottom - top;
            left = Math.max(0, Math.min(1 - w, left + dx));
            top = Math.max(0, Math.min(1 - h, top + dy));
            return { x: Number(left.toFixed(4)), y: Number(top.toFixed(4)), w: Number(w.toFixed(4)), h: Number(h.toFixed(4)) };
          }

          if (handle.indexOf('w') !== -1) left = Math.max(0, Math.min(right - minSize, left + dx));
          if (handle.indexOf('e') !== -1) right = Math.min(1, Math.max(left + minSize, right + dx));
          if (handle.indexOf('n') !== -1) top = Math.max(0, Math.min(bottom - minSize, top + dy));
          if (handle.indexOf('s') !== -1) bottom = Math.min(1, Math.max(top + minSize, bottom + dy));

          let w = Math.max(minSize, right - left);
          let h = Math.max(minSize, bottom - top);
          if (aspectRatioNum && aspectRatioNum > 0 && handle.length === 2) {
            const targetH = w / aspectRatioNum;
            if (top + targetH <= 1.0) {
              h = Math.max(minSize, targetH);
            } else {
              h = Math.max(minSize, 1.0 - top);
              w = Math.max(minSize, h * aspectRatioNum);
              if (left + w > 1.0) left = Math.max(0, 1.0 - w);
            }
          }
          return {
            x: Number(Math.max(0, Math.min(1 - minSize, left)).toFixed(4)),
            y: Number(Math.max(0, Math.min(1 - minSize, top)).toFixed(4)),
            w: Number(Math.max(minSize, Math.min(1, w)).toFixed(4)),
            h: Number(Math.max(minSize, Math.min(1, h)).toFixed(4)),
          };
        }

        function syncCropOverlayDom() {
          const overlay = el('wsCropOverlay');
          const cropBtn = el('wsCropToggleBtn');
          const img = el('wsMediaImg');
          const active = Boolean(state.transform.cropEnabled && img && !img.classList.contains('hidden'));
          if (cropBtn) {
            cropBtn.classList.toggle('is-active', Boolean(state.transform.cropEnabled));
            cropBtn.setAttribute('aria-pressed', state.transform.cropEnabled ? 'true' : 'false');
          }
          if (!overlay) return;
          overlay.classList.toggle('hidden', !active);
          if (!active) return;
          const c = state.transform.cropNorm || { x: 0, y: 0, w: 1, h: 1 };
          overlay.style.left = (c.x * 100).toFixed(2) + '%';
          overlay.style.top = (c.y * 100).toFixed(2) + '%';
          overlay.style.width = (c.w * 100).toFixed(2) + '%';
          overlay.style.height = (c.h * 100).toFixed(2) + '%';
        }

        function drawWaveformCanvas(peaks) {
          const canvas = el('wsMediaWaveformCanvas');
          if (!canvas || typeof canvas.getContext !== 'function') return;
          const ctx = canvas.getContext('2d');
          if (!ctx) return;
          const rect = typeof canvas.getBoundingClientRect === 'function'
            ? canvas.getBoundingClientRect()
            : { width: 480, height: 68 };
          const cssW = Math.max(120, Math.round((rect && rect.width) || 480));
          const cssH = Math.max(48, Math.round((rect && rect.height) || 68));
          const dpr = Math.min((typeof window !== 'undefined' && window.devicePixelRatio) || 1, 2);
          canvas.width = Math.round(cssW * dpr);
          canvas.height = Math.round(cssH * dpr);
          if (typeof ctx.setTransform === 'function') ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
          ctx.clearRect(0, 0, cssW, cssH);

          const arr = Array.isArray(peaks) && peaks.length ? peaks : [];
          const count = arr.length || 48;
          const step = cssW / count;
          const mid = cssH / 2;
          const darkMode = document.body && document.body.classList && document.body.classList.contains('tc-dark');
          ctx.fillStyle = darkMode ? '#f5f5f5' : '#107a47';
          for (let i = 0; i < count; i++) {
            const amp = arr.length ? Math.max(0.06, Math.min(1, Number(arr[i] || 0))) : (0.18 + 0.55 * Math.abs(Math.sin(i * 0.45)));
            const barH = Math.max(3, amp * (cssH - 12));
            const x = i * step + Math.max(0.5, step * 0.15);
            const w = Math.max(1.5, step * 0.65);
            ctx.fillRect(x, mid - barH / 2, w, barH);
          }

          if (typeof ResizeObserver === 'function' && !canvas._wsResizeObs) {
            canvas._wsResizeObs = new ResizeObserver(() => {
              drawWaveformCanvas(state.selectedProbe && state.selectedProbe.waveform_peaks);
            });
            try { canvas._wsResizeObs.observe(canvas); } catch (e) {}
          }
        }

        function drawWireframeMeshCanvas(probe, label) {
          const canvas = el('wsMediaMeshCanvas');
          if (!canvas || typeof canvas.getContext !== 'function') return;
          const ctx = canvas.getContext('2d');
          if (!ctx) return;
          const rect = typeof canvas.getBoundingClientRect === 'function'
            ? canvas.getBoundingClientRect()
            : { width: 480, height: 220 };
          const cssW = Math.max(160, Math.round((rect && rect.width) || 480));
          const cssH = Math.max(120, Math.round((rect && rect.height) || 220));
          const dpr = Math.min((typeof window !== 'undefined' && window.devicePixelRatio) || 1, 2);
          canvas.width = Math.round(cssW * dpr);
          canvas.height = Math.round(cssH * dpr);
          if (typeof ctx.setTransform === 'function') ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
          ctx.clearRect(0, 0, cssW, cssH);

          const darkMode = document.body && document.body.classList && document.body.classList.contains('tc-dark');
          ctx.strokeStyle = darkMode ? '#f5f5f5' : '#111111';
          ctx.lineWidth = 1.5;
          const cx = cssW / 2;
          const cy = cssH / 2;
          const rx = Math.min(cssW, cssH) * 0.24;
          const ry = rx * 0.52;
          const h = rx * 0.9;

          ctx.beginPath();
          ctx.moveTo(cx, cy - h * 0.6);
          ctx.lineTo(cx + rx, cy - h * 0.6 + ry);
          ctx.lineTo(cx, cy - h * 0.6 + ry * 2);
          ctx.lineTo(cx - rx, cy - h * 0.6 + ry);
          ctx.closePath();
          ctx.moveTo(cx - rx, cy - h * 0.6 + ry);
          ctx.lineTo(cx - rx, cy + h * 0.4 + ry);
          ctx.lineTo(cx, cy + h * 0.4 + ry * 2);
          ctx.lineTo(cx + rx, cy + h * 0.4 + ry);
          ctx.lineTo(cx + rx, cy - h * 0.6 + ry);
          ctx.moveTo(cx, cy - h * 0.6 + ry * 2);
          ctx.lineTo(cx, cy + h * 0.4 + ry * 2);
          ctx.stroke();

          ctx.fillStyle = darkMode ? '#a3a3a3' : '#4a4a4a';
          ctx.font = '11px monospace';
          const vCount = probe && probe.vertex_count != null ? (probe.vertex_count + ' verts') : 'wireframe';
          ctx.fillText((label || '3D Mesh') + ' · ' + vCount, 12, cssH - 12);

          if (typeof ResizeObserver === 'function' && !canvas._wsResizeObs) {
            canvas._wsResizeObs = new ResizeObserver(() => {
              drawWireframeMeshCanvas(state.selectedProbe, state.selectedPath);
            });
            try { canvas._wsResizeObs.observe(canvas); } catch (e) {}
          }
        }

        function formatMediaMetaBadge(probe, path) {
          if (!probe) return path ? String(path).split('/').pop() : 'Ready · Select or upload media';
          const parts = [];
          if (probe.width && probe.height) parts.push(probe.width + '×' + probe.height);
          if (probe.duration_sec != null) parts.push(Number(probe.duration_sec).toFixed(1) + 's');
          if (probe.sample_rate) parts.push(Math.round(probe.sample_rate / 1000) + 'kHz');
          if (probe.lufs_integrated != null) parts.push(Number(probe.lufs_integrated).toFixed(1) + ' LUFS');
          if (probe.vertex_count != null) parts.push(probe.vertex_count + ' verts');
          if (probe.bounds_min && probe.bounds_max) {
            const dx = Math.abs((probe.bounds_max[0] || 0) - (probe.bounds_min[0] || 0)).toFixed(2);
            const dy = Math.abs((probe.bounds_max[1] || 0) - (probe.bounds_min[1] || 0)).toFixed(2);
            const dz = Math.abs((probe.bounds_max[2] || 0) - (probe.bounds_min[2] || 0)).toFixed(2);
            parts.push(dx + '×' + dy + '×' + dz + 'm');
          }
          if (probe.pdf_page_count != null) parts.push(probe.pdf_page_count + ' pg');
          if (probe.ext) parts.push(String(probe.ext).replace(/^\./, '').toUpperCase());
          return parts.length ? parts.join(' · ') : (path || 'Media Ready');
        }

        function mountMediaStage(opts) {
          opts = opts || {};
          const path = opts.path || state.selectedPath || '';
          const probe = opts.probe || state.selectedProbe || null;
          const rawUrl = opts.rawUrl || state.selectedMediaUrl || '';
          const modality = opts.modality || inferMediaModality(path, opts.mime_type || (probe && probe.mime_type), probe);

          const stage = el('wsMediaStage');
          const emptyHint = el('wsMediaEmptyHint');
          const frame = el('wsMediaFrame');
          const img = el('wsMediaImg');
          const video = el('wsMediaVideo');
          const audioWrap = el('wsMediaAudioWrap');
          const audio = el('wsMediaAudio');
          const mv = el('wsMediaModelViewer');
          const meshCanvas = el('wsMediaMeshCanvas');
          const metaBadge = el('wsMediaMetaBadge');

          if (stage) stage.classList.remove('hidden');
          if (metaBadge) metaBadge.textContent = formatMediaMetaBadge(probe, path);
          if (emptyHint) emptyHint.classList.add('hidden');
          if (frame) frame.classList.add('hidden');
          if (img) img.classList.add('hidden');
          if (video) video.classList.add('hidden');
          if (audioWrap) audioWrap.classList.add('hidden');
          if (mv) mv.classList.add('hidden');
          if (meshCanvas) meshCanvas.classList.add('hidden');

          if (probe && probe.width && probe.height) {
            const wInp = el('wsTargetWidth');
            const hInp = el('wsTargetHeight');
            if (wInp && !wInp.value) wInp.placeholder = String(probe.width);
            if (hInp && !hInp.value) hInp.placeholder = String(probe.height);
            if (wInp) wInp.value = String(probe.width);
            if (hInp) hInp.value = String(probe.height);
            state.transform.targetWidth = probe.width;
            state.transform.targetHeight = probe.height;
          }

          if (modality === 'image') {
            if (frame) frame.classList.remove('hidden');
            if (img) {
              img.src = rawUrl;
              img.style.objectFit = state.transform.fitMode || 'contain';
              img.classList.remove('hidden');
            }
            syncCropOverlayDom();
          } else if (modality === 'video') {
            if (video) {
              video.src = rawUrl;
              video.style.objectFit = state.transform.fitMode || 'contain';
              video.classList.remove('hidden');
            }
          } else if (modality === 'audio') {
            if (audioWrap) audioWrap.classList.remove('hidden');
            if (audio) audio.src = rawUrl;
            drawWaveformCanvas(probe && probe.waveform_peaks);
          } else if (modality === 'model3d' || modality === 'vector') {
            if (/\.(glb|gltf)$/i.test(path) && mv) {
              mv.setAttribute('src', rawUrl);
              mv.src = rawUrl;
              mv.classList.remove('hidden');
              if (meshCanvas) meshCanvas.classList.add('hidden');
              if (!(window.customElements && window.customElements.get('model-viewer'))) {
                ensureModelViewer().then(() => {
                  if (mv && state.selectedPath === path) {
                    mv.classList.remove('hidden');
                    if (meshCanvas) meshCanvas.classList.add('hidden');
                  }
                }).catch(() => {});
              }
            } else if (meshCanvas) {
              meshCanvas.classList.remove('hidden');
              drawWireframeMeshCanvas(probe, path);
            }
          } else {
            if (emptyHint) {
              emptyHint.textContent = path ? ('Selected ' + path + ' (text/data)') : 'Select a media file or run /image /video /audio /mux.';
              emptyHint.classList.remove('hidden');
            }
          }
        }

        function buildTransformSpec() {
          const wInp = el('wsTargetWidth');
          const hInp = el('wsTargetHeight');
          const aspectSel = el('wsAspectSelect');
          const fitSel = el('wsFitModeSelect');
          const fmtSel = el('wsOutputFormatSelect');
          const qualInp = el('wsQualityInput');
          const scaleInp = el('wsMeshScaleInput');
          const maxTexSel = el('wsMeshMaxTexSelect');
          const srSel = el('wsAudioSampleRateSelect');
          const lufsChk = el('wsAudioLufsToggle');

          const aspectVal = (aspectSel && aspectSel.value) || state.transform.aspectRatio || 'original';
          const aspectMode = aspectVal === 'free'
            ? 'free'
            : (aspectVal === 'original' ? (state.transform.aspectLocked ? 'original' : 'free') : 'preset');
          const tw = wInp && wInp.value ? parseInt(wInp.value, 10) : state.transform.targetWidth;
          const th = hInp && hInp.value ? parseInt(hInp.value, 10) : state.transform.targetHeight;
          const q = qualInp && qualInp.value ? Math.max(1, Math.min(100, parseInt(qualInp.value, 10) || 90)) : 90;
          const meshScaleVal = scaleInp && scaleInp.value ? parseFloat(scaleInp.value) : 1.0;
          const maxTexVal = maxTexSel && maxTexSel.value ? parseInt(maxTexSel.value, 10) : null;
          const srVal = srSel && srSel.value ? parseInt(srSel.value, 10) : null;
          const lufsOn = Boolean(lufsChk && lufsChk.checked);
          const outFmt = (fmtSel && fmtSel.value) ? fmtSel.value.trim() : null;

          const spec = {
            target_width: tw && tw > 0 ? tw : null,
            target_height: th && th > 0 ? th : null,
            aspect_mode: aspectMode,
            aspect_ratio: (aspectMode === 'preset' ? aspectVal : null),
            fit_mode: (fitSel && fitSel.value) || state.transform.fitMode || 'contain',
            quality: q,
            output_format: outFmt || null,
          };
          if (state.transform.cropEnabled && state.transform.cropNorm) {
            spec.crop_norm = Object.assign({}, state.transform.cropNorm);
          }
          if (meshScaleVal && meshScaleVal > 0 && Math.abs(meshScaleVal - 1.0) > 1e-6) {
            spec.mesh_scale = [meshScaleVal, meshScaleVal, meshScaleVal];
            spec.dxf_unit_scale = meshScaleVal;
          }
          if (maxTexVal && maxTexVal > 0) spec.mesh_max_texture_px = maxTexVal;
          if (srVal && srVal > 0) spec.audio_sample_rate = srVal;
          if (lufsOn) spec.audio_lufs = -14.0;
          return spec;
        }

        async function runMediaTransform(mode) {
          const targetPath = state.selectedPath || state.lastGlbPath || state.lastAtlasPath;
          if (!targetPath || !isMediaOrBinaryPath(targetPath, state.selectedMime)) {
            notify('Select an image, video, audio, or 3D file first.', true);
            return null;
          }
          const spec = buildTransformSpec();
          const body = {
            scope: state.scope,
            owner_id: state.ownerId,
            path: targetPath,
            spec,
            mode: mode || 'save_copy',
            updated_by: resolvePeerId(),
          };
          if (mode === 'overwrite' && state.selectedSha256) {
            body.expected_sha256 = state.selectedSha256;
          }
          try {
            const res = await apiJson('/api/media/transform', { channel: 'mediaTransform', body });
            if (res.sha256) state.selectedSha256 = res.sha256;
            if (res.probe) state.selectedProbe = res.probe;
            if (res.path) state.selectedPath = res.path;
            const nextUrl = res.raw_url || buildSpaceRawUrl(state.selectedPath, state.selectedSha256);
            state.selectedMediaUrl = nextUrl;
            mountMediaStage({ path: state.selectedPath, rawUrl: nextUrl, probe: state.selectedProbe });
            recordStagedOutput({
              key: 'media:' + state.selectedPath,
              label: state.selectedPath,
              status: mode === 'overwrite' ? 'OVERWRITTEN' : 'SAVED COPY',
              committed: true,
            });
            notify((mode === 'overwrite' ? 'Overwrote ' : 'Saved copy ') + state.selectedPath, false);
            await fetchSpaceLs();
            return res;
          } catch (err) {
            if (err.name === 'AbortError') return null;
            if (err.status === 409) {
              notify('Overwrite conflict (409): file changed externally. Refreshing.', true);
              await fetchSpaceLs();
              await selectContextItem('space', 'file', targetPath);
              return null;
            }
            notify('Transform failed: ' + err.message, true);
            return null;
          }
        }

        async function downloadMediaExport() {
          const targetPath = state.selectedPath || state.lastGlbPath || state.lastAtlasPath;
          if (!targetPath || !isMediaOrBinaryPath(targetPath, state.selectedMime)) {
            notify('Select a media file to export.', true);
            return;
          }
          if (typeof fetch !== 'function') {
            notify('Export unavailable without fetch.', true);
            return;
          }
          const spec = buildTransformSpec();
          try {
            const res = await fetch('/api/media/export', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({
                scope: state.scope,
                owner_id: state.ownerId,
                path: targetPath,
                spec,
              }),
              credentials: 'same-origin',
            });
            if (!res.ok) {
              let errData = {};
              try { errData = await res.json(); } catch (e) {}
              throw new Error(errData.error || ('HTTP ' + res.status));
            }
            const disp = (res.headers && typeof res.headers.get === 'function')
              ? (res.headers.get('Content-Disposition') || '')
              : '';
            const fnMatch = disp.match(/filename="?([^";]+)"?/i);
            const fallbackExt = spec.output_format || String(targetPath).split('.').pop() || 'bin';
            const fallbackStem = String(targetPath).split('/').pop().replace(/\.[^.]+$/, '') || 'export';
            const filename = (fnMatch && fnMatch[1]) || (fallbackStem + '_export.' + fallbackExt);
            const blob = typeof res.blob === 'function' ? await res.blob() : null;
            if (blob && typeof URL !== 'undefined' && typeof URL.createObjectURL === 'function') {
              const objUrl = URL.createObjectURL(blob);
              const a = document.createElement('a');
              a.href = objUrl;
              a.download = filename;
              a.style.display = 'none';
              if (document.body && typeof document.body.appendChild === 'function') document.body.appendChild(a);
              if (typeof a.click === 'function') a.click();
              if (document.body && typeof document.body.removeChild === 'function') {
                try { document.body.removeChild(a); } catch (e) {}
              }
              setTimeout(() => {
                try { URL.revokeObjectURL(objUrl); } catch (e) {}
              }, 1500);
            }
            notify('Exported ' + filename, false);
          } catch (err) {
            notify('Export failed: ' + err.message, true);
          }
        }

        function inferMimeFromFilename(name) {
          const ext = String(name || '').split('.').pop().toLowerCase();
          const map = {
            png: 'image/png',
            jpg: 'image/jpeg',
            jpeg: 'image/jpeg',
            webp: 'image/webp',
            gif: 'image/gif',
            svg: 'image/svg+xml',
            avif: 'image/avif',
            heic: 'image/heic',
            heif: 'image/heif',
            mp4: 'video/mp4',
            m4v: 'video/mp4',
            webm: 'video/webm',
            mov: 'video/quicktime',
            wav: 'audio/wav',
            mp3: 'audio/mpeg',
            ogg: 'audio/ogg',
            flac: 'audio/flac',
            m4a: 'audio/mp4',
            glb: 'model/gltf-binary',
            gltf: 'model/gltf+json',
            obj: 'model/obj',
            stl: 'model/stl',
            ply: 'application/octet-stream',
            spz: 'application/octet-stream',
            dxf: 'application/dxf',
            pdf: 'application/pdf',
          };
          return map[ext] || 'application/octet-stream';
        }

        function bytesToB64(bytes) {
          let bin = '';
          const chunk = 8192;
          for (let i = 0; i < bytes.length; i += chunk) {
            bin += String.fromCharCode.apply(null, Array.from(bytes.subarray(i, i + chunk)));
          }
          return btoa(bin);
        }

        async function readFileAsBase64(file) {
          if (file && typeof file.arrayBuffer === 'function') {
            const buf = await file.arrayBuffer();
            return bytesToB64(new Uint8Array(buf));
          }
          if (typeof FileReader !== 'undefined') {
            return new Promise((resolve, reject) => {
              const r = new FileReader();
              r.onload = () => {
                const s = String(r.result || '');
                const idx = s.indexOf(',');
                resolve(idx !== -1 ? s.slice(idx + 1) : s);
              };
              r.onerror = () => reject(new Error('Failed to read file'));
              r.readAsDataURL(file);
            });
          }
          throw new Error('File reading unsupported');
        }

        async function uploadFilesToSpace(fileList) {
          const files = Array.from(fileList || []);
          if (!files.length) return [];
          const uploaded = [];
          for (const file of files) {
            const cleanName = String(file.name || 'upload.bin').replace(/[^a-zA-Z0-9._-]+/g, '_');
            const mimeType = (file.type && String(file.type).trim()) || inferMimeFromFilename(cleanName);
            const modality = inferMediaModality(cleanName, mimeType, null);
            let dir = '/files';
            if (modality === 'image') dir = '/images';
            else if (modality === 'video') dir = '/videos';
            else if (modality === 'audio') dir = '/audio';
            else if (modality === 'model3d') dir = '/models3d';
            const targetPath = dir + '/' + cleanName;
            try {
              const b64 = file._base64 || await readFileAsBase64(file);
              const res = await apiJson('/api/space/file', {
                body: {
                  scope: state.scope,
                  owner_id: state.ownerId,
                  path: targetPath,
                  content: b64,
                  is_base64: true,
                  mime_type: mimeType,
                  action: 'write',
                  updated_by: resolvePeerId(),
                },
              });
              const sha = (res && res.sha256) || '';
              if (modality === 'image') {
                attachImageRef({
                  name: cleanName,
                  path: targetPath,
                  url: buildSpaceRawUrl(targetPath, sha),
                  base64: b64,
                  mimeType,
                  sha256: sha,
                });
              }
              uploaded.push(targetPath);
              notify('Uploaded ' + targetPath + ' to .space', false);
            } catch (err) {
              notify('Upload failed for ' + cleanName + ': ' + err.message, true);
            }
          }
          if (uploaded.length) {
            await fetchSpaceLs();
            await selectContextItem('space', 'file', uploaded[uploaded.length - 1]);
          }
          return uploaded;
        }

        async function selectContextItem(source, kind, path) {
          if (source === 'space' && (kind === 'dir' || kind === 'up')) {
            state.spacePath = _wsNormDir(path || '/');
            state.rangerCursor = 0;
            renderContextList();
            return;
          }
          if (source === 'drive' && (kind === 'dir' || kind === 'up')) {
            state.drivePath = path || '/';
            state.rangerCursor = 0;
            await fetchDriveLs();
            return;
          }
          state.selectedSource = source;
          state.selectedPath = path;
          renderContextList();
          updateOutputTargetTag();

          if (source === 'space') {
            const fileRec = (state.spaceFiles || []).find((f) => f && f.path === path) || {};
            const isBinaryMedia = isMediaOrBinaryPath(path, fileRec.mime_type);
            if (isBinaryMedia) {
              let probe = null;
              let sha = fileRec.sha256 || '';
              try {
                const probeRes = await apiJson('/api/media/probe', {
                  channel: 'mediaProbe',
                  body: {
                    scope: state.scope,
                    owner_id: state.ownerId,
                    path,
                  },
                });
                probe = probeRes.probe || probeRes || null;
                if (probe && probe.sha256) sha = probe.sha256;
              } catch (err) {
                if (err.name === 'AbortError') return;
              }
              state.selectedSha256 = sha;
              state.selectedProbe = probe;
              state.selectedMime = (probe && probe.mime_type) || fileRec.mime_type || inferMimeFromFilename(path);
              const rawUrl = buildSpaceRawUrl(path, sha);
              state.selectedMediaUrl = rawUrl;
              const mod = inferMediaModality(path, state.selectedMime, probe);
              mountMediaStage({ path, rawUrl, probe, mime_type: state.selectedMime, modality: mod });
              if (mod === 'image') {
                attachImageRef({
                  name: String(path).split('/').pop(),
                  path,
                  url: rawUrl,
                  mimeType: state.selectedMime,
                  sha256: sha,
                });
              } else if (mod === 'model3d') {
                state.lastGlbPath = path;
                state.lastGlbUrl = rawUrl;
                const openWsBtn = el('wsOpenInWorkstationBtn');
                const metaEl = el('ws3dMeshMeta');
                const noteEl = el('ws3dStatusNote');
                if (openWsBtn) openWsBtn.disabled = false;
                if (metaEl) metaEl.textContent = formatMediaMetaBadge(probe, path);
                if (noteEl) noteEl.textContent = '3D asset ready (' + path + ') · Streamed via ?raw=1.';
                if (/\.glb$/i.test(path) && state.mode !== '3d' && state.mode !== 'atlas') switchMode('3d');
              }
              return;
            }
            try {
              const rec = await apiJson(
                '/api/space/file?scope=' + encodeURIComponent(state.scope) +
                '&owner_id=' + encodeURIComponent(state.ownerId) +
                '&path=' + encodeURIComponent(path),
                { channel: 'spaceFile' }
              );
              state.selectedContent = rec.content != null ? rec.content : null;
              state.selectedSha256 = rec.sha256 || fileRec.sha256 || '';
              state.selectedProbe = null;
              if (state.mode === 'audit') {
                updateOutputTargetTag();
              }
            } catch (err) {
              if (err.name !== 'AbortError') notify('File read note: ' + err.message, true);
            }
          }
        }

        function b64ToBytes(b64) {
          const bin = atob(b64);
          const arr = new Uint8Array(bin.length);
          for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
          return arr;
        }

        function ensureModelViewer() {
          if (window.customElements && window.customElements.get('model-viewer')) {
            return Promise.resolve();
          }
          if (modelViewerLoader) return modelViewerLoader;
          modelViewerLoader = new Promise((resolve, reject) => {
            const s = document.createElement('script');
            s.type = 'module';
            s.src = 'https://unpkg.com/@google/model-viewer@3.5.0/dist/model-viewer.min.js';
            s.onload = () => resolve();
            s.onerror = () => {
              modelViewerLoader = null;
              reject(new Error('Offline or CDN unreachable; showing isometric wireframe preview.'));
            };
            document.head.appendChild(s);
          });
          return modelViewerLoader;
        }

        function mountGlbPreview(b64, pathLabel, rawUrlOverride) {
          const note = el('ws3dStatusNote');
          const meta = el('ws3dMeshMeta');
          const openWsBtn = el('wsOpenInWorkstationBtn');

          if (state.lastGlbUrl && state.lastGlbUrl.indexOf('blob:') === 0 && typeof URL !== 'undefined' && URL.revokeObjectURL) {
            try { URL.revokeObjectURL(state.lastGlbUrl); } catch (e) {}
            state.lastGlbUrl = '';
          }

          let byteLen = 0;
          if (b64) {
            try {
              const bytes = b64ToBytes(b64);
              byteLen = bytes.byteLength;
              if (typeof Blob !== 'undefined' && typeof URL !== 'undefined' && URL.createObjectURL) {
                const blob = new Blob([bytes], { type: 'model/gltf-binary' });
                state.lastGlbUrl = URL.createObjectURL(blob);
              }
            } catch (e) {
              if (note) note.textContent = 'GLB decode error: ' + e.message;
              return;
            }
          } else if (rawUrlOverride) {
            state.lastGlbUrl = rawUrlOverride;
          }

          const target = pathLabel || state.lastGlbPath;
          if (meta) meta.textContent = target + (byteLen ? (' · ' + byteLen + ' B') : ' · streamed');
          if (note) note.textContent = 'GLB ready' + (byteLen ? (' (' + byteLen + ' bytes)') : '') + ' · Previewed in Media Stage & File Viewer.';
          if (openWsBtn) openWsBtn.disabled = false;
          const stageUrl = rawUrlOverride || state.lastGlbUrl || buildSpaceRawUrl(target, state.selectedSha256 || '');
          state.selectedPath = target;
          state.selectedMediaUrl = stageUrl;
          mountMediaStage({ path: target, rawUrl: stageUrl, probe: state.selectedProbe, modality: 'model3d' });
        }

        function openGlbInWorkstationViewer() {
          const target = state.lastGlbPath || '/models3d/studio_mesh.glb';
          if (typeof window.openAgentSpaceFile === 'function') {
            if (typeof window.toggleWindow === 'function') {
              const spWin = el('win-agentspace');
              if (spWin && (spWin.classList.contains('hidden') || spWin.style.display === 'none')) {
                window.toggleWindow('win-agentspace');
              }
            }
            if (typeof window.switchFinderTab === 'function') {
              try { window.switchFinderTab('files'); } catch (e) {}
            }
            try { window.openAgentSpaceFile(target); } catch (e) {}
          } else {
            openWindowSafe('win-agentspace');
          }
        }

        function colorizeDiffText(unifiedText, fallbackTitle) {
          if (!unifiedText) {
            return '<span class="ws-diff-ctx">No diff lines returned yet.</span>';
          }
          const lines = String(unifiedText).split(/\r?\n/);
          const header = fallbackTitle ? '<span class="ws-diff-line ws-diff-file">' + esc(fallbackTitle) + '</span>' : '';
          return header + lines.map((ln) => {
            let cls = 'ws-diff-ctx';
            if (ln.startsWith('+++') || ln.startsWith('---') || ln.startsWith('diff ')) cls = 'ws-diff-file';
            else if (ln.startsWith('@@')) cls = 'ws-diff-hunk';
            else if (ln.startsWith('+')) cls = 'ws-diff-add';
            else if (ln.startsWith('-')) cls = 'ws-diff-del';
            return '<span class="ws-diff-line ' + cls + '">' + esc(ln) + '</span>';
          }).join('');
        }

        function synthesizePlanDiff(plan) {
          if (!plan) return '';
          if (Array.isArray(plan.diff_preview) && plan.diff_preview.length) {
            return plan.diff_preview.map((d) => colorizeDiffText(d.unified || '', d.path ? ('file: ' + d.path) : '')).join('');
          }
          const edits = Array.isArray(plan.edits) ? plan.edits : [];
          if (!edits.length) return '<span class="ws-diff-ctx">Plan has 0 file edits.</span>';
          return edits.map((e) => {
            const p = e.path || '/unknown';
            if (e.op === 'patch') {
              const delLines = String(e.target || '').split(/\r?\n/).map((l) => '- ' + l).join('\n');
              const addLines = String(e.replacement || '').split(/\r?\n/).map((l) => '+ ' + l).join('\n');
              return colorizeDiffText('--- a' + p + '\n+++ b' + p + '\n@@ patch @@\n' + delLines + '\n' + addLines);
            }
            if (e.op === 'delete') {
              return colorizeDiffText('--- a' + p + '\n+++ /dev/null\n- [deleted file]');
            }
            const writeLines = String(e.content || '').split(/\r?\n/).slice(0, 40).map((l) => '+ ' + l).join('\n');
            return colorizeDiffText('--- /dev/null\n+++ b' + p + '\n@@ write @@\n' + writeLines);
          }).join('');
        }

        function renderDiffBoxes(plan, fallbackMsg) {
          const auditBox = el('wsAuditDiffBox');
          const previewBox = el('wsPatchPreviewDiff');
          const sumEl = el('wsAuditSummary');
          const planBadge = el('wsPlanIdBadge');

          if (plan) {
            const htmlDiff = synthesizePlanDiff(plan);
            if (auditBox) auditBox.innerHTML = htmlDiff;
            if (previewBox) previewBox.innerHTML = htmlDiff;
            if (sumEl) {
              const editCount = Array.isArray(plan.edits) ? plan.edits.length : 0;
              sumEl.textContent = (plan.summary || 'Patch proposed') + ' · ' + editCount + ' edit(s)';
            }
            if (planBadge) planBadge.textContent = plan.plan_id || 'plan_staged';
          } else {
            const msg = '<span class="ws-diff-ctx">' + esc(fallbackMsg || 'No staged Space Notes patch yet.') + '</span>';
            if (auditBox) auditBox.innerHTML = msg;
            if (previewBox) previewBox.innerHTML = msg;
            if (planBadge) planBadge.textContent = state.lastVersionId ? ('committed: ' + state.lastVersionId) : 'no plan';
          }
        }

        async function fetchStatus() {
          try {
            const url = '/api/workstation/status?scope=' + encodeURIComponent(state.scope) +
              '&owner_id=' + encodeURIComponent(state.ownerId);
            const data = await apiJson(url, { channel: 'status' });
            state.statusData = data;
            if (data.space && data.space.merkle_root) state.merkleRoot = data.space.merkle_root;
            if (data.drive_mirror && typeof data.drive_mirror.available === 'boolean') {
              state.driveAvailable = data.drive_mirror.available;
            }
            const rodinVal = el('wsStatRodinVal');
            const rodinSub = el('wsStatRodinSub');
            const nanoVal = el('wsStatNanoVal');
            const nanoSub = el('wsStatNanoSub');
            const atlasVal = el('wsStatAtlasVal');
            const atlasSub = el('wsStatAtlasSub');
            const omniVal = el('wsStatOmniVal');
            const omniSub = el('wsStatOmniSub');
            const rodin = data.rodin || {};
            const nano = data.nanogpt || {};
            const atlas = data.atlas || {};
            if (rodinVal) rodinVal.textContent = Number(rodin.credits ?? 0).toFixed(1) + ' CR';
            if (rodinSub) {
              rodinSub.textContent = '$' + Number(rodin.balance_usd ?? 0).toFixed(2) + ' ' + (rodin.status || 'live');
              if (rodin.key_label) rodinSub.title = rodin.key_label;
            }
            if (nanoVal) nanoVal.textContent = (nano.tee_count ?? 0) + ' TEE';
            if (nanoSub) nanoSub.textContent = '+ ' + (nano.heretic_count ?? 0) + ' Heretic · ' + (nano.total_count ?? 0) + ' total';
            if (atlasVal && atlas.credits != null) atlasVal.textContent = Number(atlas.credits).toLocaleString() + ' CR';
            if (atlasSub && atlas.status) atlasSub.textContent = '$1.00 = 1,000 CR ' + atlas.status;
            if (omniVal && nano.total_count) omniVal.textContent = Math.max(1200, Number(nano.total_count) + 6) + '+';
            if (omniSub) omniSub.textContent = 'Atlas · Rodin · NanoGPT';

            if (data.rodin_tiers && typeof data.rodin_tiers === 'object') {
              Object.keys(data.rodin_tiers).forEach((t) => {
                const price = Number(data.rodin_tiers[t]);
                if (!Number.isNaN(price)) {
                  RODIN_TIERS[t] = price;
                  const btn = el('wsTierBtn-' + t);
                  if (btn) {
                    btn.dataset.price = price.toFixed(2);
                    btn.textContent = t + ' $' + price.toFixed(2);
                  }
                }
              });
            }
            const statusPill = el('wsStatusPill');
            if (statusPill) statusPill.textContent = (nano.configured || atlas.key_configured ? 'CONNECTED' : 'READY');
            renderTrace();
          } catch (err) {
            if (err.name === 'AbortError') return;
            const rodinSub = el('wsStatRodinSub');
            if (rodinSub && rodinSub.textContent === 'Checking balance…') rodinSub.textContent = 'Offline fallback';
          }
        }

        async function fetchGatewayModels(gw) {
          const targetGw = gw || state.gateway;
          if (targetGw === 'atlas') {
            state.modelsByGateway.atlas = (FALLBACK_MODELS.atlas || []).slice();
            if (state.gateway === 'atlas') populateModelSelect();
            try {
              const health = await apiJson('/api/atlas/health', { channel: 'atlas_health' });
              const atlasSub = el('wsStatAtlasSub');
              if (atlasSub && health && health.status) {
                atlasSub.textContent = '$1.00 = 1,000 CR ' + (health.key_configured ? 'live' : 'sim');
              }
            } catch (e) {}
            return;
          }
          let url = '/api/models/nanogpt?tee=1&live=0';
          if (targetGw === 'heretic') url = '/api/models/nanogpt?uncensored=1&live=0';
          else if (targetGw === 'openrouter') url = '/api/models/openrouter';

          try {
            const data = await apiJson(url, { channel: 'models_' + targetGw });
            const list = Array.isArray(data) ? data : (data.models || []);
            if (list.length) state.modelsByGateway[targetGw] = list;
            if (state.gateway === targetGw) populateModelSelect();
          } catch (err) {
            if (err.name === 'AbortError') return;
            if (state.gateway === targetGw) populateModelSelect();
          }
        }

        const WS_SIDES = ['A', 'B', 'C', 'D'];
        const WS_CONFIGURED_FALLBACKS = [
          { id: 'gemini-brain', name: 'Gemini 2.5 Flash (Configured)', model: 'google/gemini-2.5-flash', kind: 'configured' },
          { id: 'claude-brain', name: 'Claude 3.7 Sonnet (Configured)', model: 'anthropic/claude-3.7-sonnet', kind: 'configured' },
          { id: 'openai-brain', name: 'GPT-4o (Configured)', model: 'openai/gpt-4o', kind: 'configured' },
        ];

        function modelGatewayBadge(m) {
          if (!m || typeof m !== 'object') return 'POOLED';
          const mid = String(m.id || m.model || '').toLowerCase();
          const gw = String(m.gateway || '').toLowerCase();
          if (m.tee === true || gw === 'tee' || mid.indexOf('/tee/') !== -1) return 'ATTESTED';
          if (m.uncensored === true || gw === 'heretic' || mid.indexOf('heretic') !== -1) return 'UNCENSORED';
          if (m.kind === 'configured' || gw === 'configured') return 'CONFIGURED';
          return 'POOLED';
        }

        function getMergedArenaModels() {
          const mApi = window.TinCanMentions;
          const sharedCatalog = Array.isArray(window.TinCanArenaModels) ? window.TinCanArenaModels : [];
          const localCatalog = Array.isArray(state.arenaModelsCatalog) ? state.arenaModelsCatalog : [];
          const openrouterList = state.modelsByGateway.openrouter || FALLBACK_MODELS.openrouter || [];
          const hereticList = state.modelsByGateway.heretic || FALLBACK_MODELS.heretic || [];
          const teeList = state.modelsByGateway.tee || FALLBACK_MODELS.tee || [];
          if (mApi && typeof mApi.mergeArenaModels === 'function') {
            return mApi.mergeArenaModels(
              localCatalog,
              sharedCatalog,
              WS_CONFIGURED_FALLBACKS,
              openrouterList,
              hereticList,
              teeList
            );
          }
          return [].concat(localCatalog, openrouterList, hereticList, teeList);
        }

        async function hydrateArenaModels() {
          if (typeof fetch !== 'function') return getMergedArenaModels();
          try {
            const data = await apiJson('/api/mesh/arena/models', { channel: 'arenaModels' });
            const list = Array.isArray(data && data.models) ? data.models : [];
            if (list.length) {
              state.arenaModelsCatalog = list;
              const merged = getMergedArenaModels();
              window.TinCanArenaModels = merged;
              return merged;
            }
          } catch (err) {
            if (err && err.name === 'AbortError') return getMergedArenaModels();
          }
          return getMergedArenaModels();
        }

        function shortNameFor(m) {
          const mApi = window.TinCanMentions;
          if (mApi && typeof mApi.shortModelName === 'function') return mApi.shortModelName(m);
          const id = (m && typeof m === 'object') ? (m.id || m.model || '') : String(m || '');
          const clean = String(id).trim().replace(/^@+/, '');
          const idx = clean.lastIndexOf('/');
          return idx >= 0 ? clean.slice(idx + 1) : clean;
        }

        function findActiveMentionAtCursor(inputEl) {
          if (!inputEl) return null;
          const val = String(inputEl.value || '');
          const caret = typeof inputEl.selectionStart === 'number' ? inputEl.selectionStart : val.length;
          const before = val.slice(0, caret);
          const m = before.match(/(?:^|([\s(\[{"'`,;]))@([\w.\-\/:]*)$/);
          if (!m) return null;
          const query = m[2] || '';
          const atOffset = before.length - query.length - 1;
          return { query, start: atOffset, end: caret };
        }

        function filterMentionModels(query) {
          const q = String(query || '').trim().toLowerCase();
          const models = getMergedArenaModels();
          if (!q) return models.slice(0, 8);
          const scored = [];
          for (let i = 0; i < models.length; i++) {
            const m = models[i];
            const id = String(m.id || '').toLowerCase();
            const name = String(m.name || '').toLowerCase();
            const shortN = shortNameFor(m).toLowerCase();
            const aliases = Array.isArray(m.aliases) ? m.aliases.map((a) => String(a).toLowerCase()) : [];
            let score = -1;
            if (shortN === q || id === q || aliases.indexOf(q) !== -1) score = 100;
            else if (shortN.indexOf(q) === 0 || aliases.some((a) => a.indexOf(q) === 0)) score = 80;
            else if (shortN.indexOf(q) !== -1 || id.indexOf(q) !== -1 || name.indexOf(q) !== -1 || aliases.some((a) => a.indexOf(q) !== -1)) score = 40;
            if (score > 0) scored.push({ m, score, idx: i });
          }
          scored.sort((a, b) => (b.score - a.score) || (a.idx - b.idx));
          return scored.slice(0, 8).map((x) => x.m);
        }

        function hideWsMentionPopover() {
          const pop = el('wsMentionPopover');
          const inp = el('wsDirectiveInput');
          if (pop) {
            pop.classList.add('hidden');
            pop.innerHTML = '';
          }
          if (inp) {
            if (typeof inp.setAttribute === 'function') inp.setAttribute('aria-expanded', 'false');
            if (typeof inp.removeAttribute === 'function') inp.removeAttribute('aria-activedescendant');
            else if (typeof inp.setAttribute === 'function') inp.setAttribute('aria-activedescendant', '');
          }
          state.mentionPopoverItems = [];
          state.mentionActiveIdx = 0;
          state.mentionActiveRange = null;
        }

        function renderWsMentionPopover(models, activeRange) {
          const pop = el('wsMentionPopover');
          const inp = el('wsDirectiveInput');
          if (!pop || !inp) return;
          if (!models || !models.length) {
            hideWsMentionPopover();
            return;
          }
          state.mentionPopoverItems = models;
          state.mentionActiveRange = activeRange;
          state.mentionActiveIdx = Math.max(0, Math.min(state.mentionActiveIdx, models.length - 1));
          pop.innerHTML = models.map((m, idx) => {
            const optId = 'wsMentionOpt-' + idx;
            const sn = shortNameFor(m);
            const badge = modelGatewayBadge(m);
            const activeCls = idx === state.mentionActiveIdx ? ' is-active' : '';
            return (
              '<button type="button" id="' + esc(optId) + '" role="option" aria-selected="' + (idx === state.mentionActiveIdx ? 'true' : 'false') + '" ' +
              'class="ws-mention-item' + activeCls + '" data-ws-mention-idx="' + idx + '" data-model-id="' + esc(m.id) + '">' +
                '<span class="ws-mention-item-main">' +
                  '<span class="ws-mention-item-short">@' + esc(sn) + '</span>' +
                  '<span class="ws-mention-item-id">' + esc(m.id) + '</span>' +
                '</span>' +
                '<span class="ws-mention-gw">' + esc(badge) + '</span>' +
              '</button>'
            );
          }).join('');
          pop.classList.remove('hidden');
          inp.setAttribute('aria-expanded', 'true');
          inp.setAttribute('aria-controls', 'wsMentionPopover');
          inp.setAttribute('aria-activedescendant', 'wsMentionOpt-' + state.mentionActiveIdx);
          pop.querySelectorAll('[data-ws-mention-idx]').forEach((btn) => {
            btn.onmousedown = (ev) => { ev.preventDefault(); };
            btn.onclick = () => {
              const i = Number(btn.getAttribute('data-ws-mention-idx'));
              const chosen = state.mentionPopoverItems[i];
              if (chosen) selectWsMentionModel(chosen);
            };
          });
        }

        function syncWsMentionBindingsFromText() {
          const inp = el('wsDirectiveInput');
          const mApi = window.TinCanMentions;
          if (!inp || !mApi || typeof mApi.parseMentions !== 'function') return;
          const parsed = mApi.parseMentions(inp.value || '');
          const presentLow = Object.create(null);
          (parsed.mentions || []).forEach((raw) => { presentLow[String(raw).toLowerCase()] = true; });
          Object.keys(state.mentionBindings).forEach((k) => {
            if (!presentLow[k]) delete state.mentionBindings[k];
          });
          renderWsMentionChips();
        }

        function renderWsMentionChips() {
          const strip = el('wsMentionChips');
          if (!strip) return;
          const keys = Object.keys(state.mentionBindings);
          if (!keys.length) {
            strip.classList.add('hidden');
            strip.innerHTML = '';
            return;
          }
          strip.innerHTML = keys.map((k) => {
            const fullId = state.mentionBindings[k];
            return (
              '<span class="ws-mention-chip" data-model-id="' + esc(fullId) + '">' +
                '<span>@' + esc(k) + '</span>' +
                '<button type="button" class="ws-mention-chip-rm" data-ws-rm-chip="' + esc(k) + '" aria-label="Remove @' + esc(k) + '">&times;</button>' +
              '</span>'
            );
          }).join('');
          strip.classList.remove('hidden');
          strip.querySelectorAll('[data-ws-rm-chip]').forEach((btn) => {
            btn.onclick = () => removeWsMentionChip(btn.getAttribute('data-ws-rm-chip') || '');
          });
        }

        function removeWsMentionChip(shortLow) {
          if (!shortLow) return;
          delete state.mentionBindings[shortLow];
          const inp = el('wsDirectiveInput');
          if (inp) {
            const escaped = shortLow.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
            const re = new RegExp('(^|[\\s(\\[{"\'`,;])@' + escaped + '(?=$|[\\s.,;:!?\\])}"\'])', 'gi');
            inp.value = String(inp.value || '').replace(re, '$1').replace(/[ \t]{2,}/g, ' ').replace(/^\s+/, '');
          }
          renderWsMentionChips();
          updateWsMentionValidation();
          updateOutputTargetTag();
        }

        function selectWsMentionModel(model) {
          const inp = el('wsDirectiveInput');
          if (!inp || !model) return;
          const sn = shortNameFor(model);
          const val = String(inp.value || '');
          const range = state.mentionActiveRange || findActiveMentionAtCursor(inp);
          if (range) {
            const prefix = val.slice(0, range.start);
            const suffix = val.slice(range.end);
            const spacer = suffix.startsWith(' ') ? '' : ' ';
            inp.value = prefix + '@' + sn + spacer + suffix;
            const nextPos = prefix.length + 1 + sn.length + spacer.length;
            if (typeof inp.setSelectionRange === 'function') {
              try { inp.setSelectionRange(nextPos, nextPos); } catch (e) {}
            }
          } else {
            inp.value = val.replace(/@([^\s]*)$/, '@' + sn + ' ');
          }
          state.mentionBindings[sn.toLowerCase()] = String(model.id || '');
          hideWsMentionPopover();
          renderWsMentionChips();
          updateWsMentionValidation();
          updateOutputTargetTag();
          if (typeof inp.focus === 'function') inp.focus();
        }

        function replaceWsTokenWithModel(rawHandle, model) {
          const inp = el('wsDirectiveInput');
          if (!inp || !rawHandle || !model) return;
          const sn = shortNameFor(model);
          const escaped = String(rawHandle).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
          const re = new RegExp('(^|[\\s(\\[{"\'`,;])@' + escaped + '(?=$|[\\s.,;:!?\\])}"\'])', 'i');
          inp.value = String(inp.value || '').replace(re, '$1@' + sn);
          state.mentionBindings[sn.toLowerCase()] = String(model.id || '');
          renderWsMentionChips();
          updateWsMentionValidation();
          updateOutputTargetTag();
          if (typeof inp.focus === 'function') inp.focus();
        }

        function suggestFuzzyModels(raw) {
          const q = String(raw || '').toLowerCase();
          if (!q) return [];
          const models = getMergedArenaModels();
          return models.filter((m) => {
            const id = String(m.id || '').toLowerCase();
            const sn = shortNameFor(m).toLowerCase();
            return sn.indexOf(q.slice(0, 3)) !== -1 || id.indexOf(q.slice(0, 3)) !== -1;
          }).slice(0, 4);
        }

        function renderWsMentionValidation(res) {
          const box = el('wsMentionValidation');
          const btn = el('wsDispatchBtn');
          if (!res) {
            if (box) { box.classList.add('hidden'); box.innerHTML = ''; }
            if (btn) { btn.disabled = false; btn.setAttribute('aria-disabled', 'false'); }
            return null;
          }
          const hasBlock = Boolean((res.ambiguous && res.ambiguous.length) || (res.unknown && res.unknown.length));
          if (btn) {
            btn.disabled = hasBlock;
            btn.setAttribute('aria-disabled', hasBlock ? 'true' : 'false');
          }
          if (!box) return res;
          if (!hasBlock && (!res.overflow || !res.overflow.length)) {
            box.classList.add('hidden');
            box.innerHTML = '';
            return res;
          }
          const lines = [];
          const candMap = Object.create(null);
          (res.ambiguous || []).forEach((item) => {
            const cands = (item.candidates || []).slice(0, 4);
            const pills = cands.map((c, idx) => {
              const key = 'amb_' + item.raw + '_' + idx;
              candMap[key] = { raw: item.raw, model: c };
              return '<button type="button" class="ws-mention-cand-btn" data-ws-cand-key="' + esc(key) + '">@' + esc(shortNameFor(c)) + ' (' + esc(c.id) + ')</button>';
            }).join('');
            lines.push(
              '<div><span class="ws-mention-bad-tok">@' + esc(item.raw) + '</span> is ambiguous. Did you mean:</div>' +
              '<div class="ws-mention-cand-row">' + pills + '</div>'
            );
          });
          (res.unknown || []).forEach((item) => {
            const fuzzy = suggestFuzzyModels(item.raw);
            const pills = fuzzy.map((c, idx) => {
              const key = 'unk_' + item.raw + '_' + idx;
              candMap[key] = { raw: item.raw, model: c };
              return '<button type="button" class="ws-mention-cand-btn" data-ws-cand-key="' + esc(key) + '">@' + esc(shortNameFor(c)) + '</button>';
            }).join('');
            lines.push(
              '<div>Unknown model <span class="ws-mention-bad-tok">@' + esc(item.raw) + '</span>.' + (pills ? ' Did you mean:' : '') + '</div>' +
              (pills ? '<div class="ws-mention-cand-row">' + pills + '</div>' : '')
            );
          });
          if (!hasBlock && res.overflow && res.overflow.length) {
            const ignored = res.overflow.map((m) => '@' + shortNameFor(m)).join(', ');
            lines.push('<div>Arena capped at 4 models — extra mentions ignored: ' + esc(ignored) + '</div>');
          }
          box.className = 'ws-mention-validation' + (hasBlock ? '' : ' is-warning');
          box.innerHTML = lines.join('');
          box.classList.remove('hidden');
          box.querySelectorAll('[data-ws-cand-key]').forEach((cbtn) => {
            cbtn.onclick = () => {
              const rec = candMap[cbtn.getAttribute('data-ws-cand-key')];
              if (rec) replaceWsTokenWithModel(rec.raw, rec.model);
            };
          });
          return res;
        }

        function updateWsMentionValidation() {
          const inp = el('wsDirectiveInput');
          const mApi = window.TinCanMentions;
          if (!inp || !mApi || typeof mApi.resolvePromptMentions !== 'function') return null;
          const raw = String(inp.value || '');
          const parsed = parseSlashDirective(raw);
          if (parsed.is_slash || raw.indexOf('@') === -1) {
            return renderWsMentionValidation(null);
          }
          const res = mApi.resolvePromptMentions(raw, getMergedArenaModels(), {
            knownPeerHandles: [],
            bindings: state.mentionBindings,
          });
          return renderWsMentionValidation(res);
        }

        async function postChatWithOptionalStream(body, onChunk) {
          if (typeof fetch !== 'function') {
            throw new Error('fetch unavailable');
          }
          const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
          });
          const ct = (res.headers && typeof res.headers.get === 'function') ? String(res.headers.get('content-type') || '').toLowerCase() : '';
          if (res.ok && ct.indexOf('text/event-stream') !== -1 && res.body && typeof res.body.getReader === 'function') {
            const reader = res.body.getReader();
            const decoder = new TextDecoder();
            let buf = '';
            let accText = '';
            let lastMeta = {};
            while (true) {
              const step = await reader.read();
              if (step.done) break;
              buf += decoder.decode(step.value, { stream: true });
              const lines = buf.split('\n');
              buf = lines.pop() || '';
              for (let i = 0; i < lines.length; i++) {
                const ln = lines[i].trim();
                if (!ln.startsWith('data:')) continue;
                const payload = ln.slice(5).trim();
                if (!payload || payload === '[DONE]') continue;
                try {
                  const obj = JSON.parse(payload);
                  const delta = (obj.choices && obj.choices[0] && obj.choices[0].delta && obj.choices[0].delta.content) || obj.delta || '';
                  if (delta) {
                    accText += delta;
                    if (typeof onChunk === 'function') onChunk(accText);
                  }
                  if (obj.usage || obj.billing || obj.cost_usd !== undefined) {
                    lastMeta = obj;
                  }
                } catch (e) {}
              }
            }
            const toks = (lastMeta.usage && lastMeta.usage.total_tokens) || (lastMeta.billing && (lastMeta.billing.tokens_billed || lastMeta.billing.total_tokens)) || 0;
            const costUsd = Number((lastMeta.billing && lastMeta.billing.cost_usd != null ? lastMeta.billing.cost_usd : lastMeta.cost_usd) ?? 0);
            return { ok: true, status: res.status, data: lastMeta, text: accText || '(empty response)', tokens: toks, costUsd };
          }
          const data = await res.json().catch(() => ({}));
          if (!res.ok) {
            const err = new Error((data && (data.error || data.message)) || ('HTTP ' + res.status));
            err.status = res.status;
            err.data = data;
            throw err;
          }
          const text = (data.choices && data.choices[0] && data.choices[0].message && data.choices[0].message.content) ||
            data.reply || data.text || '(empty response)';
          const toks = (data.usage && data.usage.total_tokens) || (data.billing && (data.billing.tokens_billed || data.billing.total_tokens)) || 0;
          const costUsd = Number((data.billing && data.billing.cost_usd != null ? data.billing.cost_usd : data.cost_usd) ?? 0);
          return { ok: true, status: res.status, data, text, tokens: toks, costUsd };
        }

        function computeCardTotals(card) {
          let totalCost = 0;
          let totalToks = 0;
          (card.sides || []).forEach((s) => {
            const col = card.columns[s];
            if (col && col.status === 'done') {
              totalCost += Number(col.costUsd || 0);
              totalToks += Number(col.tokens || 0);
            }
          });
          return { totalCost, totalToks };
        }

        function renderWsInlineArenaCards() {
          const thread = el('wsInlineArenaThread');
          if (!thread) return;
          if (!state.inlineArenaCards.length) {
            thread.classList.add('hidden');
            thread.innerHTML = '';
            return;
          }
          const merged = getMergedArenaModels();
          thread.innerHTML = state.inlineArenaCards.map((card) => {
            if (card.single) {
              const col = card.columns.A || {};
              const statusText = col.status === 'running'
                ? ('Running… ' + Number(col.elapsedMs || 0) + ' ms')
                : (col.status === 'error' ? 'Failed' : (Number(col.tokens || 0) + ' tok · ' + Number(col.elapsedMs || 0) + ' ms · $' + Number(col.costUsd || 0).toFixed(5)));
              return (
                '<article class="ws-inline-arena-card" data-ws-card-id="' + esc(card.cardId) + '">' +
                  '<div class="ws-inline-arena-hdr">' +
                    '<div class="ws-top-group">' +
                      '<span class="ws-badge ws-badge--pos">@' + esc(shortNameFor(card.models[0])) + '</span>' +
                      '<span class="ws-inline-arena-prompt" title="' + esc(card.prompt) + '">' + esc(card.prompt || '(empty prompt)') + '</span>' +
                    '</div>' +
                    '<div class="ws-inline-arena-controls">' +
                      '<span class="ws-mono-xs ws-muted">' + esc(statusText) + '</span>' +
                      '<button type="button" class="ws-btn ws-btn--sm" data-ws-card-act="rerun" data-card-id="' + esc(card.cardId) + '">Re-run</button>' +
                    '</div>' +
                  '</div>' +
                  '<div class="ws-inline-arena-col">' +
                    '<div class="ws-inline-arena-col-hdr"><span>' + esc(card.models[0].id) + '</span><span class="ws-badge">' + esc(modelGatewayBadge(card.models[0])) + '</span></div>' +
                    '<div class="ws-inline-arena-col-body' + (col.status === 'error' ? ' is-error' : '') + '">' + esc(col.text || 'Waiting for response…') + '</div>' +
                  '</div>' +
                '</article>'
              );
            }
            const totals = computeCardTotals(card);
            const colsCount = card.sides.length;
            const revealNames = !card.blind || Boolean(card.votedSide);
            const allSettled = card.sides.every((s) => {
              const c = card.columns[s];
              return c && (c.status === 'done' || c.status === 'error');
            });
            const doneCount = card.sides.filter((s) => {
              const c = card.columns[s];
              return c && c.status === 'done';
            }).length;
            const errBarHtml = card.matchError
              ? '<div class="ws-inline-arena-errbar">' + esc(card.matchError) + '</div>'
              : '';
            const colsHtml = card.sides.map((side, idx) => {
              const m = card.models[idx];
              const col = card.columns[side] || { status: 'running', text: 'Running…', tokens: 0, elapsedMs: 0, costUsd: 0 };
              const titleText = revealNames ? (m.id || shortNameFor(m)) : ('Blind: Model ' + side);
              const isWin = card.votedSide === side;
              const swapOpts = revealNames ? merged.map((cand) => (
                '<option value="' + esc(cand.id) + '"' + (cand.id === m.id ? ' selected' : '') + '>' + esc(shortNameFor(cand) + ' · ' + cand.id) + '</option>'
              )).join('') : '';
              const swapHtml = revealNames
                ? ('<div><select class="ws-inline-arena-swap" aria-label="Swap model for side ' + esc(side) + '" data-ws-swap-card="' + esc(card.cardId) + '" data-ws-swap-idx="' + idx + '"' + (card.running ? ' disabled' : '') + '>' + swapOpts + '</select></div>')
                : '<div><select class="ws-inline-arena-swap" aria-label="Swap model hidden during Blind Mode" disabled><option value="" selected>Blind — vote to reveal</option></select></div>';
              const badgeHtml = col.refunded
                ? '<span class="ws-badge ws-badge--danger">Refunded</span>'
                : (col.status === 'running'
                    ? '<span class="ws-badge">Running… ' + Number(col.elapsedMs || 0) + ' ms</span>'
                    : '<span class="ws-badge">' + esc(revealNames ? modelGatewayBadge(m) : 'BLIND') + '</span>');
              const voteDisabled = Boolean(card.votedSide) || Boolean(card.matchError) || col.status !== 'done' || !allSettled || doneCount < 2;
              const voteLabel = isWin ? ('Voted ' + side + ' · +150 XP') : ('Vote ' + side + ' (+150 XP)');
              return (
                '<div class="ws-inline-arena-col' + (isWin ? ' is-winner' : '') + '" data-ws-side="' + esc(side) + '">' +
                  '<div class="ws-inline-arena-col-hdr">' +
                    '<span>' + esc(side + ' · ' + titleText) + '</span>' +
                    badgeHtml +
                  '</div>' +
                  swapHtml +
                  '<div class="ws-inline-arena-col-body' + (col.status === 'error' ? ' is-error' : '') + '">' + esc(col.text || (col.status === 'running' ? 'Dispatching…' : '')) + '</div>' +
                  '<div class="ws-inline-arena-col-foot">' +
                    '<span>' + Number(col.tokens || 0) + ' tok · ' + Number(col.elapsedMs || 0) + ' ms · $' + Number(col.costUsd || 0).toFixed(5) + '</span>' +
                    '<button type="button" class="ws-btn ws-btn--sm' + (isWin ? ' ws-btn--pos' : '') + '" data-ws-card-act="vote" data-card-id="' + esc(card.cardId) + '" data-side="' + esc(side) + '"' + (voteDisabled ? ' disabled aria-disabled="true"' : '') + '>' + esc(voteLabel) + '</button>' +
                  '</div>' +
                '</div>'
              );
            }).join('');
            return (
              '<article class="ws-inline-arena-card" data-ws-card-id="' + esc(card.cardId) + '">' +
                '<div class="ws-inline-arena-hdr">' +
                  '<div class="ws-top-group">' +
                    '<span class="ws-badge ws-badge--ink">' + colsCount + '-Way Arena</span>' +
                    '<span class="ws-badge ws-badge--pos">Total: $' + totals.totalCost.toFixed(5) + ' · ' + totals.totalToks + ' tok</span>' +
                    '<span class="ws-inline-arena-prompt" title="' + esc(card.prompt) + '">' + esc(card.prompt || '(empty prompt)') + '</span>' +
                  '</div>' +
                  '<div class="ws-inline-arena-controls">' +
                    '<button type="button" class="ws-pill' + (card.blind ? ' is-active' : '') + '" data-ws-card-act="blind" data-card-id="' + esc(card.cardId) + '">' + (card.blind ? 'Blind: ON' : 'Blind Mode') + '</button>' +
                    '<button type="button" class="ws-btn ws-btn--sm" data-ws-card-act="rerun" data-card-id="' + esc(card.cardId) + '"' + (card.running ? ' disabled' : '') + '>Re-run</button>' +
                  '</div>' +
                '</div>' +
                errBarHtml +
                '<div class="ws-inline-arena-grid" style="--ws-arena-cols:' + colsCount + ';">' +
                  colsHtml +
                '</div>' +
              '</article>'
            );
          }).join('');
          thread.classList.remove('hidden');

          thread.querySelectorAll('[data-ws-card-act]').forEach((btn) => {
            btn.onclick = () => {
              const act = btn.getAttribute('data-ws-card-act');
              const cardId = btn.getAttribute('data-card-id');
              const side = btn.getAttribute('data-side');
              const card = state.inlineArenaCards.find((c) => c.cardId === cardId);
              if (!card) return;
              if (act === 'blind') {
                card.blind = !card.blind;
                renderWsInlineArenaCards();
              } else if (act === 'rerun') {
                if (card.single) runInlineSingleModel(card.models[0], card.prompt, card.cardId);
                else runInlineArenaMatch(card.models, card.prompt, card.overflow || [], card.cardId);
              } else if (act === 'vote') {
                voteInlineArenaCard(card, side);
              }
            };
          });
          thread.querySelectorAll('[data-ws-swap-card]').forEach((sel) => {
            sel.onchange = () => {
              const cardId = sel.getAttribute('data-ws-swap-card');
              const idx = Number(sel.getAttribute('data-ws-swap-idx'));
              const nextId = sel.value;
              const card = state.inlineArenaCards.find((c) => c.cardId === cardId);
              if (!card || !nextId) return;
              if (card.models.some((m, i) => i !== idx && m.id === nextId)) {
                notify('Duplicate model already selected in this match.', true);
                renderWsInlineArenaCards();
                return;
              }
              const chosen = merged.find((m) => m.id === nextId);
              if (!chosen) return;
              const nextModels = card.models.slice();
              nextModels[idx] = chosen;
              runInlineArenaMatch(nextModels, card.prompt, card.overflow || [], card.cardId);
            };
          });
        }

        async function runInlineSingleModel(model, cleanedPrompt, replaceCardId) {
          const prompt = String(cleanedPrompt || '').trim() || 'Hello from TinCan Workstation';
          let card = replaceCardId ? state.inlineArenaCards.find((c) => c.cardId === replaceCardId) : null;
          if (!card) {
            card = {
              cardId: 'ws-single-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 6),
              single: true,
              prompt,
              models: [model],
              sides: ['A'],
              running: true,
              columns: { A: { status: 'running', text: 'Running…', tokens: 0, elapsedMs: 0, costUsd: 0 } },
            };
            state.inlineArenaCards.unshift(card);
          } else {
            card.models = [model];
            card.prompt = prompt;
            card.running = true;
            card.columns = { A: { status: 'running', text: 'Running…', tokens: 0, elapsedMs: 0, costUsd: 0 } };
          }
          renderWsInlineArenaCards();
          const t0 = Date.now();
          try {
            const res = await postChatWithOptionalStream({
              model: model.id,
              prompt,
              scope: state.scope,
              owner_id: state.ownerId,
              active_file: state.selectedPath || null,
              use_space_context: true,
              peer_id: resolvePeerId(),
            }, (partial) => {
              card.columns.A.text = partial;
              card.columns.A.elapsedMs = Math.max(1, Date.now() - t0);
              renderWsInlineArenaCards();
            });
            card.columns.A = {
              status: 'done',
              text: res.text,
              tokens: res.tokens,
              elapsedMs: Math.max(1, Date.now() - t0),
              costUsd: res.costUsd,
            };
            state.sessionSpendUsd += res.costUsd;
            addJob('chat-' + Date.now().toString(16).slice(-5), 'chat', '@' + shortNameFor(model), 'DONE', res.tokens + ' tok');
          } catch (err) {
            card.columns.A = {
              status: 'error',
              text: 'Error: ' + (err && err.message ? err.message : 'Chat failed'),
              tokens: 0,
              elapsedMs: Math.max(1, Date.now() - t0),
              costUsd: 0,
            };
            addJob('chat-err-' + Date.now().toString(16).slice(-5), 'chat', '@' + shortNameFor(model), 'FAILED', err.message || 'error');
          } finally {
            card.running = false;
            renderWsInlineArenaCards();
            renderTrace();
          }
        }

        async function runInlineArenaMatch(models, cleanedPrompt, overflow, replaceCardId) {
          const modelList = (models || []).slice(0, 4);
          if (modelList.length < 2) return;
          const sides = WS_SIDES.slice(0, modelList.length);
          const prompt = String(cleanedPrompt || '').trim() || 'Evaluate architectural trade-offs.';
          let card = replaceCardId ? state.inlineArenaCards.find((c) => c.cardId === replaceCardId) : null;
          if (!card) {
            card = {
              cardId: 'ws-arena-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 6),
              single: false,
              prompt,
              models: modelList,
              sides,
              overflow: overflow || [],
              blind: false,
              votedSide: '',
              matchId: '',
              matchError: '',
              running: true,
              columns: Object.create(null),
            };
            state.inlineArenaCards.unshift(card);
          } else {
            card.prompt = prompt;
            card.models = modelList;
            card.sides = sides;
            card.overflow = overflow || [];
            card.votedSide = '';
            card.matchId = '';
            card.matchError = '';
            card.running = true;
            card.columns = Object.create(null);
          }
          sides.forEach((s) => {
            card.columns[s] = { status: 'running', text: 'Dispatching…', tokens: 0, elapsedMs: 0, costUsd: 0, refunded: false };
          });
          renderWsInlineArenaCards();

          const modelIds = modelList.map((m) => m.id);
          const matchPayload = {
            models: modelIds,
            prompt,
            max_tokens: 512,
          };
          if (modelIds.length === 2) {
            matchPayload.model_a = modelIds[0];
            matchPayload.model_b = modelIds[1];
          }
          try {
            const mRes = await apiJson('/api/mesh/arena/match', { body: matchPayload });
            card.matchId = (mRes.match && mRes.match.match_id) || mRes.match_id || '';
          } catch (matchErr) {
            const msg = (matchErr && matchErr.message) || 'Arena match creation failed';
            card.matchError = msg;
            card.running = false;
            sides.forEach((s) => {
              card.columns[s] = { status: 'error', text: msg, tokens: 0, elapsedMs: 0, costUsd: 0, refunded: false };
            });
            renderWsInlineArenaCards();
            notify('Arena match error: ' + msg, true);
            return;
          }

          await Promise.allSettled(sides.map(async (side, idx) => {
            const m = modelList[idx];
            const t0 = Date.now();
            let timer = setInterval(() => {
              if (!card.columns[side] || card.columns[side].status !== 'running') return;
              card.columns[side].elapsedMs = Math.max(1, Date.now() - t0);
              const colEl = el('wsInlineArenaThread');
              if (colEl) {
                const badge = colEl.querySelector('[data-ws-card-id="' + card.cardId + '"] [data-ws-side="' + side + '"] .ws-badge');
                if (badge) badge.textContent = 'Running… ' + card.columns[side].elapsedMs + ' ms';
              }
            }, 90);
            try {
              const chatRes = await postChatWithOptionalStream({
                model: m.id,
                prompt,
                arena: true,
                match_id: card.matchId,
                arena_side: side,
                scope: state.scope,
                owner_id: state.ownerId,
                active_file: state.selectedPath || null,
                use_space_context: true,
                peer_id: resolvePeerId(),
              }, (partial) => {
                card.columns[side].text = partial;
                card.columns[side].elapsedMs = Math.max(1, Date.now() - t0);
                renderWsInlineArenaCards();
              });
              card.columns[side] = {
                status: 'done',
                text: chatRes.text,
                tokens: chatRes.tokens,
                elapsedMs: Math.max(1, Date.now() - t0),
                costUsd: chatRes.costUsd,
                refunded: false,
              };
              state.sessionSpendUsd += chatRes.costUsd;
            } catch (sideErr) {
              const errData = (sideErr && sideErr.data) || {};
              const isRefunded = Boolean(errData.refunded || sideErr.status === 502);
              card.columns[side] = {
                status: 'error',
                text: 'Error: ' + ((sideErr && sideErr.message) || 'Provider failed'),
                tokens: 0,
                elapsedMs: Math.max(1, Date.now() - t0),
                costUsd: 0,
                refunded: isRefunded,
              };
            } finally {
              if (timer) {
                clearInterval(timer);
                timer = null;
              }
              renderWsInlineArenaCards();
            }
          }));

          card.running = false;
          renderWsInlineArenaCards();
          const okCount = sides.filter((s) => card.columns[s] && card.columns[s].status === 'done').length;
          addJob(
            'arena-' + String(card.matchId || Date.now().toString(16)).slice(-6),
            'arena',
            sides.length + '-way match',
            okCount === sides.length ? 'DONE' : (okCount > 0 ? 'PARTIAL' : 'FAILED'),
            modelIds.map((id) => shortNameFor(id)).join(' vs ')
          );
          renderTrace();
        }

        async function voteInlineArenaCard(card, winnerSide) {
          if (!card || card.votedSide || !winnerSide) return;
          const idx = card.sides.indexOf(winnerSide);
          if (idx < 0) return;
          const modelIds = card.models.map((m) => m.id);
          const payload = {
            peer_id: resolvePeerId(),
            winner_side: winnerSide,
            winner_alias: modelIds[idx],
            models: modelIds,
            model_a: modelIds[0],
            model_b: modelIds[1],
            prompt_preview: String(card.prompt || '').slice(0, 40),
            display_name: safeStorageGet('tincan_username') || resolvePeerId(),
          };
          if (card.matchId) payload.match_id = card.matchId;
          try {
            await apiJson('/api/mesh/arena/vote', { body: payload });
            card.votedSide = winnerSide;
            renderWsInlineArenaCards();
            if (typeof window.playXpChime === 'function') {
              try { window.playXpChime(); } catch (e) {}
            }
            if (typeof window.pollMeshState === 'function') {
              try { window.pollMeshState(); } catch (e) {}
            }
            notify('Voted Model ' + winnerSide + ' (' + shortNameFor(modelIds[idx]) + ') · +150 XP', false);
          } catch (err) {
            notify('Vote error: ' + (err && err.message ? err.message : 'failed'), true);
          }
        }

        async function fetchSpaceLs() {
          try {
            const data = await apiJson(
              '/api/space/ls?scope=' + encodeURIComponent(state.scope) +
              '&owner_id=' + encodeURIComponent(state.ownerId),
              { channel: 'spaceLs' }
            );
            state.spaceFiles = data.files || [];
            if (data.merkle_root) state.merkleRoot = data.merkle_root;
            if (state.spaceFiles.length && !state.spaceFiles.some((f) => f.path === state.selectedPath)) {
              const preferred = state.spaceFiles.find((f) => /\.(py|md|js|txt)$/i.test(f.path)) || state.spaceFiles[0];
              state.selectedSource = 'space';
              state.selectedPath = preferred.path;
            }
            renderContextList();
            updateOutputTargetTag();
            renderTrace();
          } catch (err) {
            if (err.name === 'AbortError') return;
          }
        }

        async function fetchDriveLs() {
          try {
            const data = await apiJson('/api/drive/ls?path=' + encodeURIComponent(state.drivePath || '/'), { channel: 'driveLs' });
            state.driveAvailable = true;
            state.driveDirs = data.dirs || [];
            state.driveFiles = data.files || [];
            renderContextList();
          } catch (err) {
            if (err.name === 'AbortError') return;
            state.driveAvailable = false;
            state.driveDirs = [];
            state.driveFiles = [];
            renderContextList();
          }
        }

        async function fetchSpaceNotes() {
          try {
            const data = await apiJson(
              '/api/space/notes?scope=' + encodeURIComponent(state.scope) +
              '&owner_id=' + encodeURIComponent(state.ownerId),
              { channel: 'spaceNotes' }
            );
            const notes = Array.isArray(data) ? data : (data.notes || []);
            const versions = Array.isArray(data.versions) ? data.versions : [];
            const pendingCount = data.pending_count != null ? data.pending_count : notes.length;
            state.pendingNotesCount = pendingCount;
            const countBadge = el('wsNotesCountBadge');
            if (countBadge) countBadge.textContent = pendingCount + ' pending';
            if (!state.lastVersionId && versions.length) {
              const activeVer = versions.find((v) => !v.reverted);
              if (activeVer && activeVer.version_id) state.lastVersionId = activeVer.version_id;
            }
            if (!state.stagedPlan && notes.length) {
              const summaryLines = notes.slice(-4).map((n) => '[' + (n.kind || 'note') + '] ' + (n.path || '/') + ': ' + (n.body || '')).join('\n');
              renderDiffBoxes(null, summaryLines);
            }
          } catch (err) {
            if (err.name === 'AbortError') return;
          }
        }

        async function runRodin3D() {
          const dirInput = el('wsDirectiveInput');
          const promptVal = (dirInput && dirInput.value.trim()) || 'Sleek modular telemetry rover 3D mesh';
          const tier = state.rodinTier || 'Regular';
          const tierPrice = Number(RODIN_TIERS[tier] ?? 0.50);
          const cap = Number((el('wsMaxCostSelect') && el('wsMaxCostSelect').value) || state.maxCostUsd || 0.50);
          const noteEl = el('ws3dStatusNote');
          const btn = el('wsDispatchBtn');

          if (tierPrice > cap + 1e-9) {
            const msg = 'Guardrail blocked: ' + tier + ' ($' + tierPrice.toFixed(2) + ') exceeds max cost cap $' + cap.toFixed(2) + '.';
            if (noteEl) noteEl.textContent = msg;
            addJob('rodin-guard', 'rodin', tier + ' GLB', 'BLOCKED', '$' + tierPrice.toFixed(2) + ' > $' + cap.toFixed(2));
            notify(msg, true);
            return;
          }

          const savePath = '/models3d/' + slugifyDirective(promptVal) + '.glb';
          state.lastGlbPath = savePath;
          updateOutputTargetTag();
          if (btn) btn.disabled = true;
          if (noteEl) noteEl.textContent = 'Generating ' + tier + ' GLB via Hyper3D Rodin…';

          try {
            const res = await apiJson('/api/3d/generate', {
              channel: 'dispatch',
              body: {
                prompt: promptVal,
                tier,
                format: 'glb',
                peer_id: resolvePeerId(),
                scope: state.scope,
                owner_id: state.ownerId,
                save_path: savePath,
                max_cost_usd: cap,
              },
            });
            let activeRes = res;
            let cost = Number(res.cost_usd ?? tierPrice);
            let activeUuid = res.uuid || ('rodin-' + Date.now());
            let subKey = res.subscription_key || activeUuid;
            let activeModel = res.model || 'hyper3d/rodin-v2.5';
            let glbB64 = res.glb_bytes_b64 || '';
            let savedPath = (res.saved_to_space && res.saved_to_space.path) || res.pending_save_path || savePath;
            const sleepMs = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
            let isDone = Boolean(glbB64) && (Boolean(res.simulated) || Boolean(res.downloaded) || String(res.status || '') === 'Done');

            if (!isDone) {
              if (String(res.status || '') === 'Failed') {
                throw new Error(res.remote_error || res.error || '3D generation failed upstream');
              }
              addJob(activeUuid, 'rodin', tier + ' GLB', 'RENDERING', '$' + cost.toFixed(2));
              const maxPolls = 45;
              for (let attempt = 1; attempt <= maxPolls; attempt++) {
                if (noteEl) {
                  noteEl.textContent = 'Rendering 3D GLB (' + activeModel + ')… poll ' + attempt + '/' + maxPolls;
                }
                await sleepMs(3000);
                const st = await apiJson('/api/3d/status', {
                  body: { subscription_key: subKey, key: subKey },
                });
                if (st.subscription_key) subKey = st.subscription_key;
                if (st.uuid) activeUuid = st.uuid;
                if (st.model) activeModel = st.model;
                const stVal = String(st.status || (st.jobs && st.jobs[0] && st.jobs[0].status) || 'Processing');
                if (st.fallback_from && noteEl) {
                  noteEl.textContent = 'Retrying 3D via ' + activeModel + ' (' + st.fallback_from + ' rejected)…';
                }
                if (stVal === 'Failed') {
                  throw new Error(st.error || 'Upstream 3D generation failed');
                }
                if (stVal === 'Done') {
                  if (noteEl) noteEl.textContent = 'Downloading real GLB mesh from ' + activeModel + '…';
                  const dl = await apiJson('/api/3d/download', {
                    body: {
                      task_uuid: activeUuid,
                      uuid: activeUuid,
                      prompt: promptVal,
                      peer_id: resolvePeerId(),
                      scope: state.scope,
                      owner_id: state.ownerId,
                      save_path: savedPath,
                    },
                  });
                  if (dl.download_error && !dl.glb_bytes_b64) {
                    throw new Error(dl.download_error);
                  }
                  if (dl.glb_bytes_b64) {
                    glbB64 = dl.glb_bytes_b64;
                    if (dl.saved_to_space && dl.saved_to_space.path) savedPath = dl.saved_to_space.path;
                    activeRes = Object.assign({}, res, dl, {
                      status: 'Done',
                      saved_to_space: dl.saved_to_space || res.saved_to_space,
                    });
                    isDone = true;
                    break;
                  }
                }
              }
              if (!isDone) {
                throw new Error('3D job timed out while waiting for real GLB mesh download');
              }
            }

            state.sessionSpendUsd += cost;
            state.lastRodinUuid = activeUuid;
            state.lastGlbB64 = glbB64;
            state.lastGlbPath = savedPath;

            if (state.lastGlbB64) {
              mountGlbPreview(state.lastGlbB64, state.lastGlbPath);
            }
            addJob(state.lastRodinUuid, 'rodin', tier + ' GLB', 'DONE', '$' + cost.toFixed(2));
            recordStagedOutput({
              key: 'glb:' + state.lastGlbPath,
              label: state.lastGlbPath,
              status: activeRes.saved_to_space ? 'SAVED' : 'STAGED',
              committed: Boolean(activeRes.saved_to_space),
            });
            renderTrace();
            notify('3D GLB ready: ' + state.lastGlbPath + ' ($' + cost.toFixed(2) + ')', false);
            fetchSpaceLs();
            fetchStatus();
            if (typeof window.refreshAgentSpace === 'function') {
              try { window.refreshAgentSpace('background'); } catch (e) {}
            }
          } catch (err) {
            if (err.name === 'AbortError') return;
            if (noteEl) noteEl.textContent = 'Rodin error: ' + err.message;
            addJob('rodin-err', 'rodin', tier + ' GLB', 'ERROR', err.message);
            notify('3D generation failed: ' + err.message, true);
          } finally {
            if (btn) btn.disabled = false;
          }
        }

        async function saveGlbToSpace() {
          if (!state.lastGlbB64) {
            notify('Generate or select a .glb mesh before saving to .space.', true);
            return;
          }
          const targetPath = state.lastGlbPath || '/models3d/studio_mesh.glb';
          try {
            await apiJson('/api/space/file', {
              channel: 'saveGlb',
              body: {
                scope: state.scope,
                owner_id: state.ownerId,
                path: targetPath,
                content: state.lastGlbB64,
                is_base64: true,
                mime_type: 'model/gltf-binary',
                action: 'write',
                updated_by: resolvePeerId(),
              },
            });
            recordStagedOutput({
              key: 'glb:' + targetPath,
              label: targetPath,
              status: 'SAVED',
              committed: true,
            });
            notify('Saved ' + targetPath + ' to .space VFS', false);
            await fetchSpaceLs();
            await fetchStatus();
            if (typeof window.refreshAgentSpace === 'function') {
              try { window.refreshAgentSpace('background'); } catch (e) {}
            }
          } catch (err) {
            if (err.name !== 'AbortError') notify('Save to .space failed: ' + err.message, true);
          }
        }

        async function rigCurrentGlb() {
          const btn = el('wsRigGlbBtn');
          const noteEl = el('ws3dStatusNote');
          const engine = (el('wsRigEngineSelect') && el('wsRigEngineSelect').value) || 'hyper3d/rigging';
          const rigType = (el('wsRigTypeSelect') && el('wsRigTypeSelect').value) || 'auto';
          const animation = (el('wsRigAnimSelect') && el('wsRigAnimSelect').value) || 'walk';
          const estCost = engine === 'local' ? 0.0 : (engine === 'tripo3d/rig' ? 0.30 : (engine === 'meshy/rigging' ? 0.24 : 0.20));
          const cap = Number((el('wsMaxCostSelect') && el('wsMaxCostSelect').value) || state.maxCostUsd || 0.50);
          if (estCost > cap + 1e-9) {
            const msg = 'Guardrail blocked: ' + engine + ' ($' + estCost.toFixed(2) + ') exceeds max cost cap $' + cap.toFixed(2) + '.';
            if (noteEl) noteEl.textContent = msg;
            addJob('rig-guard', 'rig', engine + ' GLB', 'BLOCKED', '$' + estCost.toFixed(2) + ' > $' + cap.toFixed(2));
            notify(msg, true);
            return;
          }
          const targetPath = state.lastGlbPath || '/models3d/studio_mesh.glb';
          if (btn) btn.disabled = true;
          if (noteEl) noteEl.textContent = (engine === 'local' ? 'Fitting free local skeleton ($0.00)...' : ('Submitting ' + targetPath + ' to NanoGPT ' + engine + ' ($' + estCost.toFixed(2) + ')...'));
          try {
            const payload = {
              scope: state.scope,
              owner_id: state.ownerId,
              peer_id: resolvePeerId(),
              path: targetPath,
              engine: engine,
              rig_type: rigType,
              animation: animation,
              wait: false,
            };
            let res = null;
            try {
              res = await apiJson('/api/3d/rig', { channel: 'rig3d', body: payload });
            } catch (firstErr) {
              if (state.lastGlbB64) {
                res = await apiJson('/api/3d/rig', {
                  channel: 'rig3d',
                  body: { ...payload, glb_bytes_b64: state.lastGlbB64 },
                });
              } else {
                throw firstErr;
              }
            }
            let cost = Number(res.cost_usd != null ? res.cost_usd : estCost);
            if (!res.glb_bytes_b64 && res.uuid) {
              let activeId = res.uuid;
              let activeModel = res.model || engine;
              addJob(activeId, 'rig', activeModel, 'RIGGING', '$' + cost.toFixed(2));
              for (let i = 0; i < 65; i++) {
                await new Promise((r) => setTimeout(r, 2500));
                const st = await apiJson('/api/3d/status', {
                  channel: 'rig3d_status',
                  body: { subscription_key: activeId, key: activeId },
                });
                if (st.uuid && st.uuid !== activeId) activeId = st.uuid;
                if (st.model) activeModel = st.model;
                if (noteEl) noteEl.textContent = activeModel + ': ' + (st.status || 'Processing') + ' (' + ((i + 1) * 2.5) + 's)...';
                if (st.status === 'Done') break;
                if (st.status === 'Failed') throw new Error(st.error || 'Neural rigging failed');
              }
              res = await apiJson('/api/3d/download', {
                channel: 'rig3d_dl',
                body: {
                  task_uuid: activeId,
                  uuid: activeId,
                  scope: state.scope,
                  owner_id: state.ownerId,
                  peer_id: resolvePeerId(),
                  save_path: res.pending_save_path || '',
                  animation: animation,
                  animate_if_empty: true,
                },
              });
              if (!res.glb_bytes_b64 && !res.downloaded) {
                throw new Error(res.download_error || 'Neural rig download incomplete');
              }
            }
            const nextPath = res.path || targetPath;
            state.sessionSpendUsd += cost;
            state.lastGlbPath = nextPath;
            if (res.glb_bytes_b64) {
              state.lastGlbB64 = res.glb_bytes_b64;
              mountGlbPreview(state.lastGlbB64, state.lastGlbPath);
            }
            const metaEl = el('ws3dMeshMeta');
            if (metaEl) {
              metaEl.textContent = 'Rigged: ' + nextPath + ' · ' + (res.model || res.rig_type || rigType) + ' (' + (res.bone_count || 0) + ' bones) · $' + cost.toFixed(2);
            }
            if (noteEl) {
              noteEl.textContent = '✓ Rigged via ' + (res.model || res.provider || engine) + ' (' + (res.bone_count || 0) + ' bones, clips: ' + ((res.animations || []).join(', ') || animation) + '). Open in Workstation File Viewer to play!';
            }
            addJob('rig-' + Date.now().toString(36).slice(-5), 'rig', nextPath.split('/').pop(), 'DONE', '$' + cost.toFixed(2) + ' (' + (res.model || res.rig_type || rigType) + ')');
            recordStagedOutput({
              key: 'glb:' + nextPath,
              label: nextPath,
              status: res.saved_to_space ? 'RIGGED · SAVED' : 'RIGGED',
              committed: Boolean(res.saved_to_space),
            });
            renderTrace();
            notify('Rigged ' + nextPath + ' ($' + cost.toFixed(2) + ') — open in Workstation Viewer to watch it walk!', false);
            await fetchSpaceLs();
            await fetchStatus();
            if (typeof window.refreshAgentSpace === 'function') {
              try { window.refreshAgentSpace('background'); } catch (e) {}
            }
          } catch (err) {
            if (err.name === 'AbortError') return;
            if (noteEl) noteEl.textContent = 'Auto-rig error: ' + err.message;
            addJob('rig-err', 'rig', 'Auto-Rig GLB', 'ERROR', err.message);
            notify('Auto-rig failed: ' + err.message, true);
          } finally {
            if (btn) btn.disabled = false;
          }
        }

        async function openInArtCraft() {
          const targetPath = (state.mode === '3d' && state.lastGlbPath)
            ? state.lastGlbPath
            : (state.selectedPath || '/artcraft/drawing.dxf');
          try {
            const data = await apiJson('/api/artcraft/open', {
              channel: 'artcraft',
              body: {
                app_id: 'cadcraft',
                scope: state.scope,
                owner_id: state.ownerId,
                path: targetPath,
              },
            });
            if (data.mode === 'native-pc-app' || data.mode === 'artcraft-launcher-pc') {
              notify('Opened ' + targetPath + ' in ArtCraft (' + ((data.app && data.app.name) || 'CadCraft') + ')', false);
            } else {
              notify('ArtCraft ready (' + (data.status || 'wasm') + ') for ' + targetPath, false);
              if (data.getartcraft_url && typeof window.open === 'function') {
                try { window.open(data.getartcraft_url, '_blank', 'noopener'); } catch (e) {}
              }
            }
          } catch (err) {
            if (err.name !== 'AbortError') notify('ArtCraft open failed: ' + err.message, true);
          }
        }

        async function runAuditPropose() {
          const dirInput = el('wsDirectiveInput');
          const instruction = (dirInput && dirInput.value.trim()) || 'Audit active file and propose minimal verified patch.';
          const targetPath = state.selectedPath || '/src/main.py';
          const model = state.activeModelId || 'nanogpt/TEE/deepseek-v4.1-flash';
          const btn = el('wsAuditProposeBtn');
          if (btn) btn.disabled = true;

          try {
            const res = await apiJson('/api/space/notes/propose', {
              channel: 'auditPropose',
              body: {
                scope: state.scope,
                owner_id: state.ownerId,
                model,
                instruction,
                note_body: instruction,
                path: targetPath,
              },
            });
            state.stagedPlan = res;
            state.stagedPlanCommitted = false;
            renderDiffBoxes(res);
            const planId = res.plan_id || ('tee-' + Date.now());
            addJob('tee-' + String(planId).slice(-8), 'tee', targetPath, 'STAGED', model.split('/').pop());
            recordStagedOutput({
              key: 'plan:' + planId,
              label: planId + ' (' + targetPath + ')',
              status: 'STAGED',
              committed: false,
            });
            notify('Staged TEE patch ' + planId + ' for ' + targetPath, false);
            fetchSpaceNotes();
          } catch (err) {
            if (err.name === 'AbortError') return;
            addJob('tee-err', 'tee', targetPath, 'ERROR', err.message);
            renderDiffBoxes(null, 'Propose error: ' + err.message);
            notify('TEE Audit propose failed: ' + err.message, true);
          } finally {
            if (btn) btn.disabled = false;
          }
        }

        async function commitAuditPatch() {
          if (!state.stagedPlan || !state.stagedPlan.plan_id) {
            notify('No proposed patch staged. Run TEE Audit & Diff first.', true);
            return false;
          }
          const planId = state.stagedPlan.plan_id;
          try {
            const res = await apiJson('/api/space/notes/commit', {
              channel: 'auditCommit',
              body: {
                scope: state.scope,
                owner_id: state.ownerId,
                plan_id: planId,
              },
            });
            state.stagedPlanCommitted = true;
            if (res.version_id) state.lastVersionId = res.version_id;
            if (res.merkle_root) state.merkleRoot = res.merkle_root;
            addJob('tee-' + String(res.version_id || planId).slice(-8), 'tee', 'Commit patch', 'COMMITTED', res.version_id || '');
            recordStagedOutput({
              key: 'plan:' + planId,
              label: (res.version_id || planId) + ' committed',
              status: 'COMMITTED',
              committed: true,
            });
            const sumEl = el('wsAuditSummary');
            if (sumEl) sumEl.textContent = 'Committed ' + (res.version_id || planId) + ' · Merkle ' + (state.merkleRoot || '').slice(0, 10);
            const planBadge = el('wsPlanIdBadge');
            if (planBadge) planBadge.textContent = 'committed: ' + (res.version_id || planId);
            notify('Committed patch ' + (res.version_id || planId) + ' to .space', false);
            await fetchSpaceLs();
            await fetchSpaceNotes();
            await fetchStatus();
            if (typeof window.refreshAgentSpace === 'function') {
              try { window.refreshAgentSpace('background'); } catch (e) {}
            }
            return true;
          } catch (err) {
            if (err.name !== 'AbortError') notify('Commit patch failed: ' + err.message, true);
            return false;
          }
        }

        async function revertLastPatch() {
          if (!state.lastVersionId) {
            await fetchSpaceNotes();
          }
          if (!state.lastVersionId) {
            notify('No committed version available to revert.', true);
            return;
          }
          const verId = state.lastVersionId;
          try {
            const res = await apiJson('/api/space/notes/revert', {
              channel: 'auditRevert',
              body: {
                scope: state.scope,
                owner_id: state.ownerId,
                version_id: verId,
              },
            });
            if (res.merkle_root) state.merkleRoot = res.merkle_root;
            state.lastVersionId = '';
            addJob('tee-rev-' + String(verId).slice(-6), 'tee', 'Revert ' + verId, 'DONE', 'reverted');
            renderDiffBoxes(null, 'Reverted version ' + verId + '. Notes returned to pending.');
            notify('Reverted ' + verId, false);
            await fetchSpaceLs();
            await fetchSpaceNotes();
            await fetchStatus();
            if (typeof window.refreshAgentSpace === 'function') {
              try { window.refreshAgentSpace('background'); } catch (e) {}
            }
          } catch (err) {
            if (err.name !== 'AbortError') notify('Revert failed: ' + err.message, true);
          }
        }

        function appendOmniTraceLine(text) {
          const logEl = el('wsOmniTraceLog');
          if (!logEl) return;
          const prev = String(logEl.textContent || '').trim();
          const lines = (prev && prev !== 'you@tincan:~/space$') ? prev.split('\n') : [];
          lines.push(String(text || ''));
          if (lines.length > 10) lines.splice(0, lines.length - 10);
          logEl.textContent = lines.join('\n');
          logEl.scrollTop = logEl.scrollHeight;
        }

        function selectAtlasTask(taskId) {
          if (!taskId) return;
          state.atlasTask = taskId;
          document.querySelectorAll('#win-workstation [data-ws-atlas-task]').forEach((b) => {
            const active = b.dataset.wsAtlasTask === taskId;
            b.classList.toggle('is-active', active);
            b.setAttribute('aria-checked', active ? 'true' : 'false');
          });
          const dirInput = el('wsDirectiveInput');
          if (dirInput) {
            const cur = dirInput.value.trim();
            if (!cur || cur.startsWith('/atlas')) {
              const subMap = {
                images2PosedRGBD: '/atlas pose /images/frame.jpg --res 1280x720',
                atlasGenerate: '/atlas flythrough /worlds/scene --fps 24',
                posedImages2Splats: '/atlas splat /images/frame.jpg --views 14 --mesh --rig walk',
                splats2Mesh: '/atlas mesh /worlds/scene/refinedSplats_2M.spz',
              };
              if (subMap[taskId]) {
                dirInput.value = subMap[taskId];
                syncWsMentionBindingsFromText();
                hideWsMentionPopover();
                updateWsMentionValidation();
              }
            }
          }
          updateOutputTargetTag();
        }

        function openInNodeStudio() {
          const dirInput = el('wsDirectiveInput');
          const cmd = (dirInput && dirInput.value.trim()) || '';
          if (cmd && window.TinCanNodeStudio && typeof window.TinCanNodeStudio.runSlashCommand === 'function') {
            try { window.TinCanNodeStudio.runSlashCommand(cmd); } catch (e) {}
          }
          if (el('win-nodes')) {
            openWindowSafe('win-nodes');
            notify('Opened Node Studio (win-nodes)', false);
            return;
          }
          if (el('win-node-studio')) {
            openWindowSafe('win-node-studio');
            notify('Opened Node Studio', false);
            return;
          }
          if (typeof window !== 'undefined' && window.location) {
            try { window.location.href = '/nodes'; } catch (e) {}
          }
        }

        async function saveAtlasToSpace() {
          const opId = state.lastAtlasOpId;
          const noteEl = el('wsAtlasStatusNote');
          if (!opId) {
            notify('No Atlas operation to save yet — run /atlas first.', true);
            return false;
          }
          try {
            const res = await apiJson('/api/atlas/operations/download', {
              channel: 'atlasDownload',
              body: {
                operation_id: opId,
                scope: state.scope,
                owner_id: state.ownerId,
                target_dir: '/worlds',
              },
            });
            if (!res || res.ok === false || res.error) {
              throw new Error((res && res.error) || 'Atlas download failed');
            }
            const rawSaved = [];
            if (Array.isArray(res.saved_files)) rawSaved.push.apply(rawSaved, res.saved_files);
            if (res.saved_to_space) {
              if (Array.isArray(res.saved_to_space)) rawSaved.push.apply(rawSaved, res.saved_to_space);
              else if (Array.isArray(res.saved_to_space.files)) rawSaved.push.apply(rawSaved, res.saved_to_space.files);
              else if (Array.isArray(res.saved_to_space.saved_files)) rawSaved.push.apply(rawSaved, res.saved_to_space.saved_files);
              else if (res.saved_to_space.path) rawSaved.push(res.saved_to_space.path);
            }
            const saved = rawSaved
              .map((p) => (typeof p === 'string' ? p : (p && p.path) || ''))
              .filter(Boolean);
            saved.forEach((pathStr) => {
              recordStagedOutput({
                key: 'atlas:' + pathStr,
                label: pathStr,
                status: 'SAVED',
                committed: true,
              });
            });
            if (noteEl) {
              noteEl.classList.remove('is-error');
              noteEl.textContent = saved.length
                ? ('Saved Atlas operation ' + opId + ' into .space: ' + saved.join(', '))
                : ('Saved Atlas operation ' + opId + ' (no downloadable files reported).');
            }
            if (saved.length) {
              appendOmniTraceLine('+ staged: ' + saved.join(' + '));
              notify('Saved Atlas world & splats to .space: ' + saved[0], false);
            } else {
              notify('Atlas operation ' + opId + ' checked (no files saved).', false);
            }
            await fetchSpaceLs();
            await fetchStatus();
            return true;
          } catch (err) {
            if (err && err.name === 'AbortError') return false;
            const errMsg = (err && err.message) || 'Atlas download failed';
            if (noteEl) {
              noteEl.textContent = 'ERROR: ' + errMsg;
              noteEl.classList.add('is-error');
            }
            appendOmniTraceLine('+ ERROR: ' + errMsg);
            addJob('atlas-dl-err-' + Date.now().toString(36).slice(-4), 'atlas', 'download', 'FAILED', errMsg);
            notify('Atlas save failed: ' + errMsg, true);
            return false;
          }
        }

        async function runAtlasOrOmniSlash(overrideCommand) {
          const dirInput = el('wsDirectiveInput');
          const rawText = String(overrideCommand != null ? overrideCommand : ((dirInput && dirInput.value.trim()) || '')).trim();
          const noteEl = el('wsAtlasStatusNote');
          const emptyEl = el('wsAtlasEmptyState');
          const simEl = el('wsAtlasSimulatedBadge');
          const orbitEl = el('wsAtlasOrbitBadge');
          const rubEl = el('wsAtlasRubCamBadge');
          const camSumEl = el('wsAtlasCamSummary');
          const confEl = el('wsAtlasDepthConfidence');
          const frustumEl = el('wsAtlasFrustumStage');
          const stageMetaEl = el('wsAtlasStageMeta');
          const btn = el('wsDispatchBtn');

          if (!rawText) {
            const msg = 'Enter an /atlas directive or upload images first.';
            if (noteEl) {
              noteEl.textContent = msg;
              noteEl.classList.add('is-error');
            }
            notify(msg, true);
            return;
          }

          const effectiveCmd = rawText;
          const parsed = parseSlashDirective(effectiveCmd);
          const taskName = parsed.atlas_task || state.atlasTask || 'posedImages2Splats';
          const taskInfo = ATLAS_TASKS[taskName] || { label: taskName, price: 0.50 };
          const estCost = parsed.command === 'atlas' ? Number(taskInfo.price || 0.50) : 0.05;
          const cap = Number((el('wsMaxCostSelect') && el('wsMaxCostSelect').value) || state.maxCostUsd || 0.50);

          if (estCost > cap + 1e-9) {
            const msg = 'Guardrail blocked: ' + taskName + ' ($' + estCost.toFixed(2) + ') exceeds max cost cap $' + cap.toFixed(2) + '.';
            if (noteEl) {
              noteEl.textContent = msg;
              noteEl.classList.add('is-error');
            }
            addJob('atlas-guard', 'atlas', taskName, 'BLOCKED', '$' + estCost.toFixed(2) + ' > $' + cap.toFixed(2));
            notify(msg, true);
            return;
          }

          if (btn) btn.disabled = true;
          if (noteEl) {
            noteEl.classList.remove('is-error');
            noteEl.textContent = 'Dispatching ' + parsed.pill_label + ' via /api/omni/route…';
          }
          appendOmniTraceLine('you@tincan:~/space$ ' + effectiveCmd);

          try {
            const omniBody = {
              command: effectiveCmd,
              prompt: effectiveCmd,
              scope: state.scope,
              owner_id: state.ownerId,
              peer_id: resolvePeerId(),
            };
            if (state.attachedImageRefs && state.attachedImageRefs.length) {
              omniBody.image_refs = state.attachedImageRefs.slice(0, 14);
              omniBody.references = state.attachedImageRefs.slice(0, 14);
            }
            const res = await apiJson('/api/omni/route', {
              channel: 'omniRoute',
              body: omniBody,
            });
            if (!res || res.ok === false || res.error) {
              const err = new Error((res && (res.error || res.message)) || 'Atlas / Omni route failed');
              err.data = res;
              throw err;
            }

            const resultObj = (res && res.result) || res || {};
            const opId = resultObj.operation_id || resultObj.id || res.operation_id || ('op_' + Math.random().toString(16).slice(2, 12));
            state.lastAtlasOpId = opId;

            const simulated = Boolean(res.simulated || resultObj.simulated || (resultObj.response && resultObj.response.simulated));
            state.lastAtlasSimulated = simulated;
            if (simEl) {
              simEl.textContent = 'SIMULATED — no World Labs key / no images';
              simEl.classList.toggle('hidden', !simulated);
            }

            const respObj = resultObj.response || {};
            const frames = Array.isArray(respObj.frames) ? respObj.frames : [];
            const firstFrame = frames[0] || null;
            let cam = resultObj.rub_camera || respObj.rub_camera || respObj.camera || (firstFrame && firstFrame.camera) || null;
            if (!cam && firstFrame && (firstFrame.intrinsics || firstFrame.extrinsics)) {
              cam = { intrinsics: firstFrame.intrinsics, extrinsics: firstFrame.extrinsics };
            }

            const rawFx = cam ? (cam.fx != null ? cam.fx : (cam.intrinsics && cam.intrinsics.fx)) : null;
            const rawFy = cam ? (cam.fy != null ? cam.fy : (cam.intrinsics && cam.intrinsics.fy)) : null;
            const hasCam = rawFx != null && rawFy != null && Number.isFinite(Number(rawFx)) && Number.isFinite(Number(rawFy));
            const centroid = cam ? (Array.isArray(cam.centroidWorld) ? cam.centroidWorld : (cam.extrinsics && Array.isArray(cam.extrinsics.centroidWorld) ? cam.extrinsics.centroidWorld : null)) : null;

            let fxStr = null;
            let fyStr = null;
            if (hasCam) {
              fxStr = Number(rawFx).toFixed(1);
              fyStr = Number(rawFy).toFixed(1);
              state.lastAtlasRubCam = { fx: Number(fxStr), fy: Number(fyStr), centroid: centroid || null };
              if (rubEl) {
                rubEl.textContent = 'RUB Cam: fx=' + fxStr + ' fy=' + fyStr + (centroid ? (' · Centroid: [' + centroid.join(', ') + ']') : '');
                rubEl.classList.remove('hidden');
              }
            } else {
              state.lastAtlasRubCam = null;
              if (rubEl) {
                rubEl.textContent = '';
                rubEl.classList.add('hidden');
              }
            }

            const rawConf = resultObj.depth_confidence != null
              ? resultObj.depth_confidence
              : (resultObj.depthConfidence != null
                ? resultObj.depthConfidence
                : (respObj.depthConfidence != null
                  ? respObj.depthConfidence
                  : (cam && cam.depthConfidence != null ? cam.depthConfidence : null)));
            const hasConf = rawConf != null && Number.isFinite(Number(rawConf));
            let confLabel = '';
            if (hasConf) {
              const pct = Number(rawConf) <= 1 ? Number(rawConf) * 100 : Number(rawConf);
              state.lastAtlasDepthConfidence = pct;
              confLabel = '+' + pct.toFixed(1) + '% Depth Confidence';
              if (confEl) {
                confEl.textContent = confLabel;
                confEl.classList.remove('hidden');
              }
            } else {
              state.lastAtlasDepthConfidence = null;
              if (confEl) {
                confEl.textContent = '';
                confEl.classList.add('hidden');
              }
            }

            const rawSaved = [];
            const pushRawSaved = (item) => {
              if (!item) return;
              if (typeof item === 'string') {
                if (item && !rawSaved.includes(item)) rawSaved.push(item);
              } else if (typeof item === 'object' && item.path) {
                if (!rawSaved.includes(item.path)) rawSaved.push(item.path);
              }
            };
            if (Array.isArray(res.saved_to_space)) res.saved_to_space.forEach(pushRawSaved);
            else if (res.saved_to_space && typeof res.saved_to_space === 'object') {
              if (Array.isArray(res.saved_to_space.files)) res.saved_to_space.files.forEach(pushRawSaved);
              if (Array.isArray(res.saved_to_space.saved_files)) res.saved_to_space.saved_files.forEach(pushRawSaved);
              if (res.saved_to_space.path) pushRawSaved(res.saved_to_space.path);
            } else if (res.saved_to_space) {
              pushRawSaved(res.saved_to_space);
            }
            if (Array.isArray(resultObj.saved_files)) resultObj.saved_files.forEach(pushRawSaved);
            if (Array.isArray(res.files_mutated)) res.files_mutated.forEach(pushRawSaved);

            const savedPaths = rawSaved;
            if (savedPaths.length) {
              state.lastAtlasPath = savedPaths[0];
            }
            state.sessionSpendUsd += estCost;

            savedPaths.forEach((p) => {
              recordStagedOutput({
                key: parsed.command + ':' + p,
                label: p,
                status: 'SAVED',
                committed: true,
              });
            });

            const isAsyncRunning = Boolean(res.async && res.done === false);
            const runStatus = isAsyncRunning ? (res.status || 'RUNNING') : 'SUCCEEDED';
            const jobStatus = isAsyncRunning ? (res.status || 'RUNNING') : 'DONE';
            const detailParts = [];
            if (hasCam) detailParts.push('fx=' + fxStr + ', fy=' + fyStr);
            if (hasConf) detailParts.push(confLabel);
            if (simulated) detailParts.push('simulated');
            if (!detailParts.length && savedPaths.length) detailParts.push(savedPaths[0]);
            addJob(String(opId).slice(0, 14), parsed.command, taskName, jobStatus, detailParts.join(' · '));

            if (stageMetaEl) {
              const metaParts = [taskName];
              if (frames.length) metaParts.push(frames.length + ' frame' + (frames.length === 1 ? '' : 's'));
              if (simulated) metaParts.push('SIMULATED');
              stageMetaEl.textContent = metaParts.join(' · ');
            }

            const hasStageData = Boolean(hasCam || hasConf || savedPaths.length || frames.length || isAsyncRunning);
            if (emptyEl) {
              emptyEl.classList.remove('is-error');
              emptyEl.classList.toggle('hidden', hasStageData);
              if (!hasStageData) {
                emptyEl.textContent = 'Operation ' + opId + ' completed with no stage artifacts.';
              }
            }
            if (orbitEl) {
              if (hasStageData) {
                orbitEl.textContent = (parsed.pill_label || taskName) + ' · ' + runStatus + (frames.length ? (' · ' + frames.length + ' frame' + (frames.length === 1 ? '' : 's')) : '');
                orbitEl.classList.remove('hidden');
              } else {
                orbitEl.textContent = '';
                orbitEl.classList.add('hidden');
              }
            }
            if (camSumEl) {
              if (frames.length) {
                camSumEl.textContent = frames.length + ' posed frame' + (frames.length === 1 ? '' : 's') + (resultObj.input_frame_count ? (' · ' + resultObj.input_frame_count + ' input ref(s)') : '');
                camSumEl.classList.remove('hidden');
              } else {
                camSumEl.textContent = '';
                camSumEl.classList.add('hidden');
              }
            }
            if (frustumEl) {
              if (hasStageData) {
                const linesHtml = [
                  '<div class="ws-atlas-subject-box">',
                  '<strong>◆ ' + esc(opId) + ' · ' + esc(taskName) + (simulated ? ' [SIMULATED]' : '') + '</strong>',
                  (savedPaths.length ? '<span>Files: ' + esc(savedPaths.join(', ')) + '</span>' : '<span>Status: ' + esc(runStatus) + '</span>'),
                  (hasCam ? '<span>RUB Cam: fx=' + esc(fxStr) + ' fy=' + esc(fyStr) + (centroid ? (' · Centroid: [' + esc(centroid.join(', ')) + ']') : '') + '</span>' : ''),
                  '</div>'
                ].filter(Boolean).join('');
                frustumEl.innerHTML = linesHtml;
                frustumEl.classList.remove('hidden');
              } else {
                frustumEl.innerHTML = '';
                frustumEl.classList.add('hidden');
              }
            }

            if (noteEl) {
              noteEl.classList.remove('is-error');
              const noteParts = [opId + ': ' + runStatus];
              if (detailParts.length) noteParts.push('(' + detailParts.join(', ') + ')');
              if (savedPaths.length) noteParts.push('-> ' + savedPaths.join(', '));
              noteEl.textContent = noteParts.join(' ');
            }
            const traceParts = ['+ ' + opId + ': ' + runStatus];
            if (detailParts.length) traceParts.push('(' + detailParts.join(', ') + ')');
            if (savedPaths.length) traceParts.push('· staged: ' + savedPaths.join(' + '));
            appendOmniTraceLine(traceParts.join(' '));

            const primaryMedia = savedPaths.find((p) => isMediaOrBinaryPath(p)) || '';
            if (primaryMedia) {
              state.selectedPath = primaryMedia;
              const mediaUrl = resultObj.raw_url || buildSpaceRawUrl(primaryMedia, resultObj.sha256 || '');
              state.selectedMediaUrl = mediaUrl;
              if (resultObj.probe) state.selectedProbe = resultObj.probe;
              mountMediaStage({
                path: primaryMedia,
                rawUrl: mediaUrl,
                probe: resultObj.probe || null,
                modality: inferMediaModality(primaryMedia, '', resultObj.probe || null),
              });
            }
            updateOutputTargetTag();
            renderTrace();
            notify('Omni route complete (' + parsed.pill_label + ')' + (savedPaths[0] ? (': ' + savedPaths[0]) : ''), false);
            fetchSpaceLs();
            fetchStatus();
          } catch (err) {
            if (err && err.name === 'AbortError') return;
            const errMsg = (err && err.message) || (err && err.data && err.data.error) || 'Atlas / Omni route failed';
            if (rubEl) { rubEl.textContent = ''; rubEl.classList.add('hidden'); }
            if (confEl) { confEl.textContent = ''; confEl.classList.add('hidden'); }
            if (simEl) { simEl.classList.add('hidden'); }
            if (orbitEl) { orbitEl.textContent = ''; orbitEl.classList.add('hidden'); }
            if (camSumEl) { camSumEl.textContent = ''; camSumEl.classList.add('hidden'); }
            if (frustumEl) { frustumEl.innerHTML = ''; frustumEl.classList.add('hidden'); }
            if (stageMetaEl) { stageMetaEl.textContent = 'FAILED'; }
            if (emptyEl) {
              emptyEl.textContent = 'Error: ' + errMsg;
              emptyEl.classList.remove('hidden');
              emptyEl.classList.add('is-error');
            }
            if (noteEl) {
              noteEl.textContent = 'ERROR: ' + errMsg;
              noteEl.classList.add('is-error');
            }
            appendOmniTraceLine('+ ERROR: ' + errMsg);
            addJob('atlas-err-' + Date.now().toString(36).slice(-4), parsed.command || 'atlas', taskName, 'FAILED', errMsg);
            notify('Atlas / Omni route failed: ' + errMsg, true);
          } finally {
            if (btn) btn.disabled = false;
          }
        }

        async function handoffCommitToSpace() {
          let didSomething = false;
          if (state.stagedPlan && state.stagedPlan.plan_id && !state.stagedPlanCommitted) {
            const ok = await commitAuditPatch();
            if (ok) didSomething = true;
          }
          if (state.lastGlbB64) {
            await saveGlbToSpace();
            didSomething = true;
          }
          if (state.lastAtlasOpId) {
            const ok = await saveAtlasToSpace();
            if (ok) didSomething = true;
          }
          if (!didSomething) {
            notify('Nothing pending to commit — generate an Atlas world, 3D .glb, or propose a TEE patch first.', true);
          }
        }

        async function handoffPostToBoard() {
          const title = 'Workstation Review · ' + (MODES[state.mode] ? MODES[state.mode].label : state.mode);
          const lines = [
            'Space: ' + state.scope + ':' + state.ownerId + ' (Merkle ' + (state.merkleRoot || 'pending').slice(0, 12) + ')',
            'Model: ' + state.activeModelId + ' [' + (GATEWAYS[state.gateway] ? GATEWAYS[state.gateway].badge : state.gateway) + ']',
          ];
          if (state.lastGlbPath && state.lastGlbB64) lines.push('3D GLB Artifact: ' + state.lastGlbPath);
          if (state.stagedPlan && state.stagedPlan.plan_id) {
            lines.push('Patch Plan: ' + state.stagedPlan.plan_id + ' — ' + (state.stagedPlan.summary || ''));
          }
          const dir = el('wsDirectiveInput') && el('wsDirectiveInput').value.trim();
          if (dir) lines.push('Directive: ' + dir);

          try {
            await apiJson('/api/board/topics', {
              channel: 'boardPost',
              body: {
                peer_id: resolvePeerId(),
                username: safeStorageGet('tincan_username') || resolvePeerId(),
                title,
                body: lines.join('\n'),
                category: 'workstation',
                tags: ['workstation', state.mode, state.gateway],
                auto_agent_reply: true,
              },
            });
            notify('Posted workstation review to @board', false);
            if (typeof window.loadCyberspaceBoard === 'function') {
              try { window.loadCyberspaceBoard(); } catch (e) {}
            }
            if (el('win-board')) openWindowSafe('win-board');
            else if (el('win-comms')) openWindowSafe('win-comms');
          } catch (err) {
            if (err.name !== 'AbortError') notify('Board handoff failed: ' + err.message, true);
          }
        }

        function switchGateway(gw) {
          if (!GATEWAYS[gw]) return;
          state.gateway = gw;
          Object.keys(GATEWAYS).forEach((k) => {
            const b = el('wsGwBtn-' + k);
            if (b) {
              b.classList.toggle('is-active', k === gw);
              b.setAttribute('aria-selected', k === gw ? 'true' : 'false');
            }
          });
          const enclaveChk = el('wsEnclaveGuardToggle');
          if (enclaveChk) enclaveChk.checked = (gw === 'tee' || gw === 'atlas');
          populateModelSelect();
          fetchGatewayModels(gw);
        }

        function switchMode(mode) {
          if (mode === 'atlas_world') mode = 'atlas';
          if (!MODES[mode]) return;
          state.mode = mode;
          Object.keys(MODES).forEach((k) => {
            const b = el('wsModeBtn-' + k);
            const panel = el('wsStage-' + k);
            if (b) {
              b.classList.toggle('is-active', k === mode);
              b.setAttribute('aria-selected', k === mode ? 'true' : 'false');
            }
            if (panel) panel.classList.toggle('hidden', k !== mode);
          });
          updateOutputTargetTag();
        }

        function tileWithSpace() {
          if (typeof window.toggleDock3dStudio === 'function') {
            window.toggleDock3dStudio();
            refresh({ immediate: true });
            return;
          }
          const wsWin = el('win-workstation');
          const spWin = el('win-agentspace');
          if (!wsWin) return;

          [wsWin, spWin].forEach((w) => {
            if (!w) return;
            w.classList.remove('hidden', 'minimized', 'maximized');
            w.style.display = 'flex';
          });

          const vw = window.innerWidth || 1280;
          const vh = window.innerHeight || 800;
          const topBar = 56;
          const dockH = 64;
          const pad = 12;
          const availH = Math.max(460, vh - topBar - dockH - pad * 2);

          if (vw < 980) {
            let y = topBar + pad;
            [wsWin, spWin].forEach((w) => {
              if (!w) return;
              w.style.left = '10px';
              w.style.top = y + 'px';
              w.style.width = 'calc(100vw - 20px)';
              w.style.height = 'auto';
              y += 540;
            });
          } else if (spWin) {
            const availW = vw - pad * 3;
            const wsW = Math.max(540, Math.floor(availW * 0.56));
            const spW = Math.max(360, availW - wsW);
            wsWin.style.left = pad + 'px';
            wsWin.style.top = (topBar + pad) + 'px';
            wsWin.style.width = wsW + 'px';
            wsWin.style.height = availH + 'px';
            spWin.style.left = (pad * 2 + wsW) + 'px';
            spWin.style.top = (topBar + pad) + 'px';
            spWin.style.width = spW + 'px';
            spWin.style.height = availH + 'px';
            [wsWin, spWin].forEach((w) => {
              const b = w.querySelector('.window-body');
              if (b) {
                b.style.height = (availH - 44) + 'px';
                b.style.maxHeight = (availH - 44) + 'px';
              }
            });
          } else {
            const wsW = Math.min(1080, vw - pad * 2);
            wsWin.style.left = pad + 'px';
            wsWin.style.top = (topBar + pad) + 'px';
            wsWin.style.width = wsW + 'px';
            wsWin.style.height = availH + 'px';
          }

          if (typeof window.bringToFront === 'function') {
            try { window.bringToFront(wsWin); } catch (e) {}
          }
          if (typeof window.syncDockIndicators === 'function') {
            try { window.syncDockIndicators(); } catch (e) {}
          }
          refresh({ immediate: true });
        }

        function dispatch() {
          const dirInput = el('wsDirectiveInput');
          const raw = (dirInput && dirInput.value.trim()) || '';
          const parsed = parseSlashDirective(raw);
          if (parsed.is_slash) {
            return runAtlasOrOmniSlash(raw);
          }
          const mApi = window.TinCanMentions;
          if (raw && raw.indexOf('@') !== -1 && mApi && typeof mApi.resolvePromptMentions === 'function') {
            const res = mApi.resolvePromptMentions(raw, getMergedArenaModels(), {
              knownPeerHandles: [],
              bindings: state.mentionBindings,
            });
            if (res.has_unresolved) {
              renderWsMentionValidation(res);
              notify('Resolve ambiguous or unknown @model mentions before dispatching.', true);
              return Promise.resolve();
            }
            if (res.resolved.length === 1) {
              return runInlineSingleModel(res.resolved[0], res.prompt);
            }
            if (res.resolved.length >= 2) {
              return runInlineArenaMatch(res.resolved, res.prompt, res.overflow);
            }
          }
          if (state.mode === 'atlas') {
            return runAtlasOrOmniSlash(raw);
          }
          if (state.mode === '3d') return runRodin3D();
          if (state.mode === 'audit') return runAuditPropose();
          return runAtlasOrOmniSlash(raw);
        }

        function refresh(opts) {
          opts = opts || {};
          const ctx = resolveSpaceCtx();
          state.scope = ctx.scope;
          state.ownerId = ctx.ownerId;
          renderTrace();

          const exec = () => {
            fetchStatus();
            hydrateArenaModels();
            fetchGatewayModels(state.gateway);
            if (state.gateway !== 'openrouter') fetchGatewayModels('openrouter');
            if (state.gateway !== 'heretic') fetchGatewayModels('heretic');
            fetchSpaceLs();
            fetchDriveLs();
            fetchSpaceNotes();
          };
          if (refreshTimer) {
            clearTimeout(refreshTimer);
            refreshTimer = null;
          }
          if (opts.immediate) {
            exec();
          } else {
            refreshTimer = setTimeout(exec, 120);
          }
        }

        function openWithContext(ctx) {
          if (typeof ctx === 'string') ctx = { path: ctx };
          ctx = ctx || {};
          if (ctx.scope) state.scope = String(ctx.scope);
          if (ctx.owner_id) state.ownerId = String(ctx.owner_id);
          if (ctx.path) {
            state.selectedSource = ctx.source || 'space';
            state.selectedPath = String(ctx.path);
          }
          const dirInput = el('wsDirectiveInput');
          if (dirInput && (ctx.directive || ctx.prompt)) {
            dirInput.value = String(ctx.directive || ctx.prompt);
            syncWsMentionBindingsFromText();
            hideWsMentionPopover();
            updateWsMentionValidation();
          }
          if (ctx.gateway && GATEWAYS[ctx.gateway]) switchGateway(ctx.gateway);
          if (ctx.mode && (MODES[ctx.mode] || ctx.mode === 'atlas_world')) switchMode(ctx.mode);
          openWindowSafe('win-workstation');
          renderContextList();
          updateOutputTargetTag();
          refresh({ immediate: true });
        }

        function bindEvents() {
          const modelSel = el('wsModelSelect');
          if (modelSel) {
            modelSel.onchange = () => {
              state.activeModelId = modelSel.value;
              renderActiveModelCard();
            };
          }
          const dirInput = el('wsDirectiveInput');
          if (dirInput) {
            const handleDirInput = () => {
              updateOutputTargetTag();
              syncWsMentionBindingsFromText();
              const parsed = parseSlashDirective(dirInput.value || '');
              const active = !parsed.is_slash ? findActiveMentionAtCursor(dirInput) : null;
              if (active) {
                state.mentionActiveIdx = 0;
                renderWsMentionPopover(filterMentionModels(active.query), active);
              } else {
                hideWsMentionPopover();
              }
              updateWsMentionValidation();
            };
            dirInput.oninput = handleDirInput;
            dirInput.addEventListener('keydown', (ev) => {
              const pop = el('wsMentionPopover');
              const popOpen = Boolean(pop && !pop.classList.contains('hidden') && state.mentionPopoverItems.length > 0);
              if (popOpen) {
                if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
                  if (typeof ev.preventDefault === 'function') ev.preventDefault();
                  const step = ev.key === 'ArrowDown' ? 1 : -1;
                  const len = state.mentionPopoverItems.length;
                  state.mentionActiveIdx = (state.mentionActiveIdx + step + len) % len;
                  renderWsMentionPopover(state.mentionPopoverItems, state.mentionActiveRange);
                  return;
                }
                if ((ev.key === 'Enter' && !ev.shiftKey && !ev.metaKey && !ev.ctrlKey) || ev.key === 'Tab') {
                  if (typeof ev.preventDefault === 'function') ev.preventDefault();
                  const chosen = state.mentionPopoverItems[state.mentionActiveIdx];
                  if (chosen) selectWsMentionModel(chosen);
                  return;
                }
                if (ev.key === 'Escape') {
                  if (typeof ev.preventDefault === 'function') ev.preventDefault();
                  hideWsMentionPopover();
                  return;
                }
              }
              if (ev.key === 'Enter' && (ev.metaKey || ev.ctrlKey)) {
                ev.preventDefault();
                dispatch();
              }
            });
          }
          const maxCostSel = el('wsMaxCostSelect');
          if (maxCostSel) {
            maxCostSel.onchange = () => {
              state.maxCostUsd = Number(maxCostSel.value || 0.50);
              renderTrace();
            };
          }
          const enclChk = el('wsEnclaveGuardToggle');
          if (enclChk) enclChk.onchange = () => renderTrace();

          document.querySelectorAll('#win-workstation [data-ws-ctx-filter]').forEach((btn) => {
            btn.onclick = () => {
              state.ctxFilter = btn.dataset.wsCtxFilter || 'all';
              document.querySelectorAll('#win-workstation [data-ws-ctx-filter]').forEach((b) => {
                b.classList.toggle('is-active', b === btn);
              });
              renderContextList();
            };
          });

          document.querySelectorAll('#win-workstation [data-ws-tier]').forEach((btn) => {
            btn.onclick = () => {
              state.rodinTier = btn.dataset.wsTier || 'Regular';
              document.querySelectorAll('#win-workstation [data-ws-tier]').forEach((b) => {
                const active = b === btn;
                b.classList.toggle('is-active', active);
                b.setAttribute('aria-checked', active ? 'true' : 'false');
              });
            };
          });

          document.querySelectorAll('#win-workstation [data-ws-atlas-task]').forEach((btn) => {
            btn.onclick = () => {
              selectAtlasTask(btn.dataset.wsAtlasTask || 'posedImages2Splats');
            };
          });

          document.querySelectorAll('#win-workstation [data-ws-slash-preset]').forEach((btn) => {
            btn.onclick = () => {
              const preset = btn.dataset.wsSlashPreset || '/atlas splat /images/frame.jpg --views 14 --mesh --rig walk';
              if (dirInput) {
                dirInput.value = preset;
                dirInput.focus();
              }
              syncWsMentionBindingsFromText();
              hideWsMentionPopover();
              updateWsMentionValidation();
              updateOutputTargetTag();
            };
          });

          const openNodesBtn = el('wsOpenNodeStudioBtn');
          if (openNodesBtn) openNodesBtn.onclick = openInNodeStudio;
          const atlasSaveBtn = el('wsAtlasSaveBtn');
          if (atlasSaveBtn) atlasSaveBtn.onclick = saveAtlasToSpace;

          const artBtn = el('wsOpenArtcraftBtn');
          if (artBtn) artBtn.onclick = openInArtCraft;
          const saveGlbBtn = el('wsSaveGlbBtn');
          if (saveGlbBtn) saveGlbBtn.onclick = saveGlbToSpace;

          const proposeBtn = el('wsAuditProposeBtn');
          if (proposeBtn) proposeBtn.onclick = runAuditPropose;
          const commitBtn = el('wsAuditCommitBtn');
          if (commitBtn) commitBtn.onclick = commitAuditPatch;
          const revertBtn = el('wsAuditRevertBtn');
          if (revertBtn) revertBtn.onclick = revertLastPatch;
          const previewCommitBtn = el('wsPreviewCommitBtn');
          if (previewCommitBtn) previewCommitBtn.onclick = commitAuditPatch;
          const previewRevertBtn = el('wsPreviewRevertBtn');
          if (previewRevertBtn) previewRevertBtn.onclick = revertLastPatch;
          const previewRefreshBtn = el('wsPreviewRefreshBtn');
          if (previewRefreshBtn) previewRefreshBtn.onclick = fetchSpaceNotes;

          const openWsBtn = el('wsOpenInWorkstationBtn');
          if (openWsBtn) openWsBtn.onclick = openGlbInWorkstationViewer;
          const rigGlbBtn = el('wsRigGlbBtn');
          if (rigGlbBtn) rigGlbBtn.onclick = rigCurrentGlb;
          const handoffCommitBtn = el('wsHandoffCommitBtn');
          if (handoffCommitBtn) handoffCommitBtn.onclick = handoffCommitToSpace;
          const handoffBoardBtn = el('wsHandoffBoardBtn');
          if (handoffBoardBtn) handoffBoardBtn.onclick = handoffPostToBoard;

          // File Dropzone & Upload Input -> .space
          const dropzone = el('wsDropzone');
          const fileInput = el('wsFileUploadInput');
          if (dropzone && fileInput) {
            dropzone.onclick = (ev) => {
              if (ev && ev.target === fileInput) return;
              if (typeof fileInput.click === 'function') fileInput.click();
            };
            dropzone.addEventListener('keydown', (ev) => {
              if (ev.key === 'Enter' || ev.key === ' ') {
                ev.preventDefault();
                if (typeof fileInput.click === 'function') fileInput.click();
              }
            });
            dropzone.addEventListener('dragover', (ev) => {
              ev.preventDefault();
              dropzone.classList.add('is-dragover');
            });
            dropzone.addEventListener('dragleave', () => {
              dropzone.classList.remove('is-dragover');
            });
            dropzone.addEventListener('drop', (ev) => {
              ev.preventDefault();
              dropzone.classList.remove('is-dragover');
              if (ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files.length) {
                uploadFilesToSpace(ev.dataTransfer.files);
              }
            });
            fileInput.onchange = () => {
              if (fileInput.files && fileInput.files.length) {
                uploadFilesToSpace(fileInput.files);
                try { fileInput.value = ''; } catch (e) {}
              }
            };
          }

          // Transform Bar controls
          const aspectLockBtn = el('wsAspectLockBtn');
          const aspectSel = el('wsAspectSelect');
          const wInp = el('wsTargetWidth');
          const hInp = el('wsTargetHeight');
          const fitSel = el('wsFitModeSelect');
          const cropBtn = el('wsCropToggleBtn');
          const scaleInp = el('wsMeshScaleInput');
          const maxTexSel = el('wsMeshMaxTexSelect');
          const srSel = el('wsAudioSampleRateSelect');
          const lufsChk = el('wsAudioLufsToggle');
          const fmtSel = el('wsOutputFormatSelect');
          const qualInp = el('wsQualityInput');
          const saveCopyBtn = el('wsSaveCopyBtn');
          const overwriteBtn = el('wsOverwriteBtn');
          const exportBtn = el('wsDownloadExportBtn');

          if (aspectLockBtn) {
            aspectLockBtn.onclick = () => {
              state.transform.aspectLocked = !state.transform.aspectLocked;
              aspectLockBtn.classList.toggle('is-active', state.transform.aspectLocked);
              aspectLockBtn.setAttribute('aria-pressed', state.transform.aspectLocked ? 'true' : 'false');
              if (!state.transform.aspectLocked && aspectSel) {
                aspectSel.value = 'free';
                state.transform.aspectRatio = 'free';
              } else if (state.transform.aspectLocked && aspectSel && aspectSel.value === 'free') {
                aspectSel.value = 'original';
                state.transform.aspectRatio = 'original';
              }
            };
          }
          if (aspectSel) {
            aspectSel.onchange = () => {
              state.transform.aspectRatio = aspectSel.value || 'original';
              state.transform.aspectLocked = state.transform.aspectRatio !== 'free';
              if (aspectLockBtn) {
                aspectLockBtn.classList.toggle('is-active', state.transform.aspectLocked);
                aspectLockBtn.setAttribute('aria-pressed', state.transform.aspectLocked ? 'true' : 'false');
              }
              const srcW = (state.selectedProbe && state.selectedProbe.width) || (wInp && Number(wInp.value)) || 0;
              const srcH = (state.selectedProbe && state.selectedProbe.height) || (hInp && Number(hInp.value)) || 0;
              if (srcW > 0 && state.transform.aspectLocked) {
                const dims = computeAspectDimensions(srcW, srcH, 'w', srcW, state.transform.aspectRatio === 'original' ? 'original' : 'preset', state.transform.aspectRatio);
                if (hInp && dims.height) hInp.value = String(dims.height);
                state.transform.targetWidth = dims.width;
                state.transform.targetHeight = dims.height;
              }
            };
          }
          if (wInp) {
            wInp.onchange = () => {
              const v = parseInt(wInp.value, 10);
              if (!(v > 0)) return;
              state.transform.targetWidth = v;
              if (state.transform.aspectLocked && state.transform.aspectRatio !== 'free') {
                const srcW = (state.selectedProbe && state.selectedProbe.width) || v;
                const srcH = (state.selectedProbe && state.selectedProbe.height) || (hInp && parseInt(hInp.value, 10)) || v;
                const dims = computeAspectDimensions(srcW, srcH, 'w', v, state.transform.aspectRatio === 'original' ? 'original' : 'preset', state.transform.aspectRatio);
                if (hInp && dims.height) hInp.value = String(dims.height);
                state.transform.targetHeight = dims.height;
              }
            };
          }
          if (hInp) {
            hInp.onchange = () => {
              const v = parseInt(hInp.value, 10);
              if (!(v > 0)) return;
              state.transform.targetHeight = v;
              if (state.transform.aspectLocked && state.transform.aspectRatio !== 'free') {
                const srcW = (state.selectedProbe && state.selectedProbe.width) || (wInp && parseInt(wInp.value, 10)) || v;
                const srcH = (state.selectedProbe && state.selectedProbe.height) || v;
                const dims = computeAspectDimensions(srcW, srcH, 'h', v, state.transform.aspectRatio === 'original' ? 'original' : 'preset', state.transform.aspectRatio);
                if (wInp && dims.width) wInp.value = String(dims.width);
                state.transform.targetWidth = dims.width;
              }
            };
          }
          if (fitSel) {
            fitSel.onchange = () => {
              state.transform.fitMode = fitSel.value || 'contain';
              const img = el('wsMediaImg');
              const vid = el('wsMediaVideo');
              if (img) img.style.objectFit = state.transform.fitMode === 'pad' ? 'contain' : state.transform.fitMode;
              if (vid) vid.style.objectFit = state.transform.fitMode === 'pad' ? 'contain' : state.transform.fitMode;
            };
          }
          if (cropBtn) {
            cropBtn.onclick = () => {
              state.transform.cropEnabled = !state.transform.cropEnabled;
              if (state.transform.cropEnabled && (!state.transform.cropNorm || state.transform.cropNorm.w <= 0)) {
                state.transform.cropNorm = { x: 0.0, y: 0.0, w: 1.0, h: 1.0 };
              }
              syncCropOverlayDom();
            };
          }
          if (scaleInp) scaleInp.onchange = () => { state.transform.meshScale = parseFloat(scaleInp.value) || 1.0; };
          if (maxTexSel) maxTexSel.onchange = () => { state.transform.meshMaxTex = maxTexSel.value || ''; };
          if (srSel) srSel.onchange = () => { state.transform.audioSampleRate = srSel.value || ''; };
          if (lufsChk) lufsChk.onchange = () => { state.transform.audioLufs = Boolean(lufsChk.checked); };
          if (fmtSel) fmtSel.onchange = () => { state.transform.outputFormat = fmtSel.value || ''; };
          if (qualInp) qualInp.onchange = () => { state.transform.quality = parseInt(qualInp.value, 10) || 90; };
          if (saveCopyBtn) saveCopyBtn.onclick = () => runMediaTransform('save_copy');
          if (overwriteBtn) overwriteBtn.onclick = () => runMediaTransform('overwrite');
          if (exportBtn) exportBtn.onclick = () => downloadMediaExport();

          // Interactive 8-handle crop overlay dragging
          const cropOverlay = el('wsCropOverlay');
          const mediaFrame = el('wsMediaFrame');
          if (cropOverlay && mediaFrame) {
            let cropDrag = null;
            cropOverlay.addEventListener('pointerdown', (ev) => {
              const rect = typeof mediaFrame.getBoundingClientRect === 'function'
                ? mediaFrame.getBoundingClientRect()
                : { width: 320, height: 240 };
              if (!rect || !rect.width || !rect.height) return;
              const targetEl = ev.target;
              const handle = (targetEl && targetEl.dataset && targetEl.dataset.cropHandle) || 'move';
              cropDrag = {
                handle,
                startX: ev.clientX,
                startY: ev.clientY,
                frameW: rect.width,
                frameH: rect.height,
                startCrop: Object.assign({}, state.transform.cropNorm || { x: 0, y: 0, w: 1, h: 1 }),
              };
              if (document.body && document.body.classList) document.body.classList.add('tc-dragging-window');
              if (cropOverlay.setPointerCapture) {
                try { cropOverlay.setPointerCapture(ev.pointerId); } catch (e) {}
              }
              if (ev.preventDefault) ev.preventDefault();
            });
            cropOverlay.addEventListener('pointermove', (ev) => {
              if (!cropDrag) return;
              const dxNorm = (ev.clientX - cropDrag.startX) / cropDrag.frameW;
              const dyNorm = (ev.clientY - cropDrag.startY) / cropDrag.frameH;
              const aspectNum = state.transform.aspectLocked
                ? (parseAspectRatioString(state.transform.aspectRatio) ||
                    ((state.selectedProbe && state.selectedProbe.width && state.selectedProbe.height)
                      ? (state.selectedProbe.width / state.selectedProbe.height)
                      : null))
                : null;
              state.transform.cropNorm = applyCropHandleDrag(cropDrag.startCrop, cropDrag.handle, dxNorm, dyNorm, aspectNum);
              syncCropOverlayDom();
            });
            const endCropDrag = (ev) => {
              if (!cropDrag) return;
              cropDrag = null;
              if (document.body && document.body.classList) document.body.classList.remove('tc-dragging-window');
              if (cropOverlay.releasePointerCapture) {
                try { cropOverlay.releasePointerCapture(ev.pointerId); } catch (e) {}
              }
            };
            cropOverlay.addEventListener('pointerup', endCropDrag);
            cropOverlay.addEventListener('pointercancel', endCropDrag);
          }
        }

        function observeVisibility() {
          const winEl = el('win-workstation');
          if (!winEl || typeof MutationObserver === 'undefined') return;
          wasVisible = isWindowVisible(winEl);
          if (visObserver) visObserver.disconnect();
          visObserver = new MutationObserver(() => {
            const nowVis = isWindowVisible(winEl);
            if (nowVis && !wasVisible) {
              wasVisible = true;
              refresh({ immediate: true });
            } else if (!nowVis) {
              wasVisible = false;
            }
          });
          visObserver.observe(winEl, { attributes: true, attributeFilter: ['class', 'style'] });
        }

        function initWorkstationSplitters() {
          const grid = el('wsGrid');
          if (!grid) return;

          const readStore = (k) => {
            try { return typeof localStorage !== 'undefined' ? localStorage.getItem(k) : null; } catch (e) { return null; }
          };
          const writeStore = (k, v) => {
            try { if (typeof localStorage !== 'undefined') localStorage.setItem(k, v); } catch (e) {}
          };
          const setCssVar = (node, prop, val) => {
            if (!node || !node.style) return;
            if (typeof node.style.setProperty === 'function') node.style.setProperty(prop, val);
            else node.style[prop] = val;
          };
          const notifyResize = () => {
            try {
              if (typeof window.dispatchEvent === 'function' && typeof Event === 'function') {
                window.dispatchEvent(new Event('resize'));
              }
            } catch (e) {}
          };

          function bindVerticalPane(splitterId, cssVar, storageKey, fromRight) {
            const handle = el(splitterId);
            if (!handle) return;
            const DEFAULT_PX = 310;
            const saved = parseFloat(readStore(storageKey) || '');
            let widthPx = (!isNaN(saved) && saved >= 190 && saved <= 560) ? saved : DEFAULT_PX;
            const applyW = (w, persist) => {
              const rect = typeof grid.getBoundingClientRect === 'function' ? grid.getBoundingClientRect() : { width: 1080 };
              const maxAllowed = rect && rect.width ? Math.min(540, Math.max(210, Math.floor(rect.width * 0.42))) : 480;
              widthPx = Math.max(190, Math.min(maxAllowed, Math.round(w)));
              setCssVar(grid, cssVar, widthPx + 'px');
              if (persist) writeStore(storageKey, String(widthPx));
              notifyResize();
            };
            applyW(widthPx, false);

            let dragging = false;
            let startX = 0;
            let startW = widthPx;
            handle.addEventListener('pointerdown', (ev) => {
              dragging = true;
              startX = ev.clientX;
              const currentStr = (typeof getComputedStyle === 'function')
                ? getComputedStyle(grid).getPropertyValue(cssVar)
                : (grid.style && grid.style[cssVar]) || '';
              startW = parseFloat(currentStr) || widthPx;
              handle.classList.add('is-dragging');
              if (handle.setPointerCapture) {
                try { handle.setPointerCapture(ev.pointerId); } catch (e) {}
              }
              if (document.body && document.body.classList) document.body.classList.add('tc-dragging-window');
              if (document.body && document.body.style) document.body.style.userSelect = 'none';
              if (ev.preventDefault) ev.preventDefault();
            });
            handle.addEventListener('pointermove', (ev) => {
              if (!dragging) return;
              const dx = ev.clientX - startX;
              applyW(fromRight ? (startW - dx) : (startW + dx), false);
            });
            const finishDrag = (ev) => {
              if (!dragging) return;
              dragging = false;
              handle.classList.remove('is-dragging');
              if (document.body && document.body.classList) document.body.classList.remove('tc-dragging-window');
              if (document.body && document.body.style) document.body.style.userSelect = '';
              if (handle.releasePointerCapture) {
                try { handle.releasePointerCapture(ev.pointerId); } catch (e) {}
              }
              applyW(widthPx, true);
            };
            handle.addEventListener('pointerup', finishDrag);
            handle.addEventListener('pointercancel', finishDrag);
            handle.addEventListener('dblclick', () => applyW(DEFAULT_PX, true));
            handle.addEventListener('keydown', (ev) => {
              if (ev.key === 'ArrowLeft') { ev.preventDefault(); applyW(widthPx + (fromRight ? 16 : -16), true); }
              else if (ev.key === 'ArrowRight') { ev.preventDefault(); applyW(widthPx + (fromRight ? -16 : 16), true); }
            });
          }

          bindVerticalPane('wsSplitterLeft', '--ws-left-w', 'tincan_ws_left_w', false);
          bindVerticalPane('wsSplitterRight', '--ws-right-w', 'tincan_ws_right_w', true);

          // Horizontal stage vs patch preview splitter
          const hSplitter = el('wsStageSplitter');
          const patchFrame = el('wsPatchPreviewFrame');
          if (hSplitter && patchFrame) {
            const DEFAULT_PATCH_H = 148;
            const savedPatchH = parseFloat(readStore('tincan_ws_patch_h') || '');
            let patchH = (!isNaN(savedPatchH) && savedPatchH >= 64 && savedPatchH <= 420) ? savedPatchH : DEFAULT_PATCH_H;
            const applyH = (h, persist) => {
              patchH = Math.max(64, Math.min(420, Math.round(h)));
              setCssVar(patchFrame, '--ws-patch-h', patchH + 'px');
              if (persist) writeStore('tincan_ws_patch_h', String(patchH));
              notifyResize();
            };
            applyH(patchH, false);

            let draggingH = false;
            let startY = 0;
            let startH = patchH;
            hSplitter.addEventListener('pointerdown', (ev) => {
              draggingH = true;
              startY = ev.clientY;
              const pRect = typeof patchFrame.getBoundingClientRect === 'function' ? patchFrame.getBoundingClientRect() : null;
              startH = (pRect && pRect.height) || patchH;
              patchFrame.classList.remove('is-collapsed');
              hSplitter.classList.add('is-dragging');
              if (hSplitter.setPointerCapture) {
                try { hSplitter.setPointerCapture(ev.pointerId); } catch (e) {}
              }
              if (document.body && document.body.classList) document.body.classList.add('tc-dragging-window');
              if (document.body && document.body.style) document.body.style.userSelect = 'none';
              if (ev.preventDefault) ev.preventDefault();
            });
            hSplitter.addEventListener('pointermove', (ev) => {
              if (!draggingH) return;
              applyH(startH - (ev.clientY - startY), false);
            });
            const endH = (ev) => {
              if (!draggingH) return;
              draggingH = false;
              hSplitter.classList.remove('is-dragging');
              if (document.body && document.body.classList) document.body.classList.remove('tc-dragging-window');
              if (document.body && document.body.style) document.body.style.userSelect = '';
              if (hSplitter.releasePointerCapture) {
                try { hSplitter.releasePointerCapture(ev.pointerId); } catch (e) {}
              }
              applyH(patchH, true);
            };
            hSplitter.addEventListener('pointerup', endH);
            hSplitter.addEventListener('pointercancel', endH);
            hSplitter.addEventListener('dblclick', () => applyH(DEFAULT_PATCH_H, true));
            hSplitter.addEventListener('keydown', (ev) => {
              if (ev.key === 'ArrowUp') { ev.preventDefault(); applyH(patchH + 16, true); }
              else if (ev.key === 'ArrowDown') { ev.preventDefault(); applyH(patchH - 16, true); }
            });
          }

          // Collapse/expand toggles for side panes & patch preview
          const leftBtn = el('wsToggleLeftBtn');
          if (leftBtn) {
            leftBtn.onclick = () => {
              const collapsed = grid.classList.toggle('is-left-collapsed');
              leftBtn.classList.toggle('is-active', collapsed);
              leftBtn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
              notifyResize();
            };
          }
          const rightBtn = el('wsToggleRightBtn');
          if (rightBtn) {
            rightBtn.onclick = () => {
              const collapsed = grid.classList.toggle('is-right-collapsed');
              rightBtn.classList.toggle('is-active', collapsed);
              rightBtn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
              notifyResize();
            };
          }
          const patchBtn = el('wsTogglePatchBtn');
          if (patchBtn && patchFrame) {
            patchBtn.onclick = () => {
              const collapsed = patchFrame.classList.toggle('is-collapsed');
              patchBtn.textContent = collapsed ? 'Show' : 'Hide';
              notifyResize();
            };
          }
        }

        function init() {
          if (!state.initialized) {
            bindEvents();
            initWorkstationSplitters();
            populateModelSelect();
            renderContextList();
            updateOutputTargetTag();
            renderJobQueue();
            renderStagedOutputs();
            renderTrace();
            observeVisibility();
            state.initialized = true;
          }
          const winEl = el('win-workstation');
          const mountedInWorkstation = !!(document.getElementById('finderTab-3dstudio')?.querySelector('[data-ws-root="true"]'));
          if (isWindowVisible(winEl) || mountedInWorkstation) {
            refresh({ immediate: true });
          }
        }

        window.TinCanWorkstation = {
          version: 1,
          init,
          refresh,
          openWithContext,
          switchGateway,
          switchMode,
          tileWithSpace,
          dispatch,
          parseSlashDirective,
          runAtlasOrOmniSlash,
          saveAtlasToSpace,
          openInNodeStudio,
          selectAtlasTask,
          selectContextItem,
          renderContextList,
          uploadFilesToSpace,
          attachImageRef,
          mountMediaStage,
          buildTransformSpec,
          runMediaTransform,
          downloadMediaExport,
          computeAspectDimensions,
          applyCropHandleDrag,
          buildSpaceRawUrl,
          buildMediaPreviewUrl,
          getMergedArenaModels,
          hydrateArenaModels,
          runInlineArenaMatch,
          runInlineSingleModel,
          updateWsMentionValidation,
          getState: () => state,
        };

        if (document.readyState === 'loading') {
          document.addEventListener('DOMContentLoaded', init);
        } else {
          init();
        }
      })();
      </script>"""

    return (
        template.replace("__ARENA_MENTIONS_JS__", mentions_js)
        .replace("__GATEWAYS_JSON__", gateways_json)
        .replace("__MODES_JSON__", modes_json)
        .replace("__TIERS_JSON__", tiers_json)
        .replace("__ATLAS_TASKS_JSON__", atlas_tasks_json)
        .replace("__FALLBACK_JSON__", fallback_json)
    )


def render_workstation_window_html() -> str:
    """Render the complete ``#win-workstation`` Mesh OS studio window markup."""
    gateway_tabs = _render_gateway_tabs()
    cost_options = _render_cost_options()
    mode_tabs = _render_mode_tabs()
    rodin_tiers = _render_rodin_tiers()
    atlas_task_tiers = _render_atlas_task_tiers()
    css_block = _workstation_css()
    js_block = _workstation_js()

    return f"""<div id="win-workstation" class="mesh-window w-[1080px] max-w-full hidden tc-ws-host" data-zen-window="true" data-window-id="win-workstation" style="top: 72px; left: 110px; z-index: 36;">
      <!--TC_TITLEBAR {{"id": "win-workstation", "title": "3D Studio", "badge": "RODIN + NANOGPT"}}-->
{css_block}
      <div class="window-body ws-body aeonik-scope" data-ws-root="true">
        <!-- Studio Header Strip -->
        <div class="ws-topbar">
          <div class="ws-top-group">
            <span class="ws-kicker">Workstation · Multi-Model, World Labs Atlas &amp; 3D Studio</span>
            <span class="ws-badge ws-badge--ink">ATLAS v2 + RODIN + NANOGPT</span>
            <span id="wsSpaceScopeBadge" class="ws-badge">user:default_user</span>
            <span id="wsMerkleBadge" class="ws-badge" title="Current Space Merkle Root">merkle: --</span>
          </div>
          <div class="ws-top-group">
            <span id="wsStatusPill" class="ws-badge ws-badge--pos">READY</span>
            <button id="wsTokensPoolsBtn" type="button" class="ws-pill" onclick="typeof toggleWindow==='function'&&toggleWindow('win-billing')" title="View World Labs Atlas, Rodin Credits &amp; NanoGPT Compute Pools">Tokens &amp; Pools ↗</button>
            <button id="wsToggleLeftBtn" type="button" class="ws-pill" title="Toggle Left Controls pane" aria-expanded="true">&#x25E7; Controls</button>
            <button id="wsToggleRightBtn" type="button" class="ws-pill" title="Toggle Right Inspector pane" aria-expanded="true">&#x25E8; Inspector</button>
            <button id="wsRefreshBtn" type="button" class="ws-pill" onclick="window.TinCanWorkstation && window.TinCanWorkstation.refresh({{immediate: true}})" title="Refresh status, catalogs, and Space VFS">&#x21BB;&#xFE0E; Refresh</button>
            <button id="wsTileSpaceBtn" type="button" class="ws-pill" onclick="window.TinCanWorkstation && window.TinCanWorkstation.tileWithSpace()" title="Dock 3D Studio inside Workstation or open floating window">Dock in Workstation</button>
          </div>
        </div>

        <!-- 3-Pane Studio Workspace (draggable pane splitters) -->
        <div id="wsGrid" class="ws-grid">
          <!-- LEFT PANE (310px): Gateway, Model Card, Context Picker, Slash Directive Omnibar & Guardrails -->
          <aside class="ws-pane ws-pane--left" aria-label="Model gateway and context controls">
            <section class="ws-card">
              <div class="ws-sec-head">
                <span class="ws-sec-title">MODEL ROUTER &amp; SLASH OMNIBAR</span>
                <span class="ws-muted-xs">Atlas v2 + NanoGPT + OpenRouter</span>
              </div>
              <div class="ws-seg" role="tablist" aria-label="Model gateway switch">
                {gateway_tabs}
              </div>
              <select id="wsModelSelect" class="ws-select" aria-label="Select active model"></select>
              <div id="wsActiveModelCard" class="ws-model-card">
                <div class="ws-sec-head">
                  <span id="wsActiveModelName" class="ws-model-name">World Labs Atlas v2 posedImages2Splats (2.0M Gaussian Splats .SPZ)</span>
                  <span id="wsActiveModelBadge" class="ws-badge ws-badge--pos">SPATIAL</span>
                </div>
                <div id="wsActiveModelId" class="ws-mono-xs ws-muted ws-truncate">worldlabs/posedImages2Splats (images2PosedRGBD -&gt; Splats)</div>
                <div class="ws-mono-xs ws-muted">1280x720 RUB Cam · .EXR Depth · 2.0M .SPZ -&gt; .GLB [WLT-KEY]</div>
                <div class="ws-model-meta">
                  <span id="wsActiveModelCtx">2M ctx</span>
                  <span id="wsActiveModelPrice">$0.50 / 2.0M splat (500 CR)</span>
                </div>
              </div>
            </section>

            <section class="ws-card">
              <div class="ws-sec-head">
                <span class="ws-sec-title">Context Picker · Space + Drive Mirror</span>
                <span id="wsSelectedCtxPath" class="ws-mono-xs ws-muted ws-truncate" style="max-width: 145px;">/src/main.py</span>
              </div>
              <div class="ws-top-group">
                <button type="button" class="ws-pill is-active" data-ws-ctx-filter="all">All</button>
                <button type="button" class="ws-pill" data-ws-ctx-filter="space">.space</button>
                <button type="button" class="ws-pill" data-ws-ctx-filter="drive">Drive</button>
              </div>
              <div id="wsRangerCrumbs" class="ws-ranger-crumbs" style="display:flex;align-items:center;justify-content:space-between;gap:6px;padding:4px 8px;border:1px solid rgba(17,17,17,0.16);border-radius:8px;font-family:var(--ws-mono);font-size:10px;"></div>
              <div id="wsContextList" class="ws-ctx-list" role="listbox" tabindex="0" aria-label="Space and Drive context files">
                <div class="ws-muted-xs" style="padding: 8px;">Loading .space &amp; Drive files…</div>
              </div>
              <div id="wsDropzone" class="ws-dropzone" tabindex="0" role="button" aria-label="Drop or upload media into .space">
                <span class="ws-mono-xs ws-muted">Drop image, video, audio, or .glb/.spz -&gt; .space</span>
                <span class="ws-btn ws-btn--sm">Upload</span>
                <input id="wsFileUploadInput" type="file" class="ws-file-input-hidden" accept="image/*,video/*,audio/*,.glb,.gltf,.obj,.stl,.ply,.spz,.dxf,.pdf,.svg" multiple>
              </div>
            </section>

            <section class="ws-card">
              <div class="ws-sec-head">
                <span class="ws-sec-title">SLASH DIRECTIVE OMNIBAR (⌘K or /)</span>
                <span id="wsSlashRouteBadge" class="ws-badge ws-badge--pos">● /atlas splat</span>
              </div>
              <div class="ws-mention-wrap">
                <div id="wsMentionPopover" class="ws-mention-popover hidden" role="listbox" aria-label="Model mentions"></div>
                <textarea id="wsDirectiveInput" rows="3" class="ws-textarea" aria-autocomplete="list" aria-expanded="false" aria-controls="wsMentionPopover" placeholder="/atlas pose /images/frame.jpg --res 1280x720 (or /image, /video, /audio, /3d, /rig, /text, /mux, or @model @model prompt)…"></textarea>
              </div>
              <div id="wsComposerTip" class="ws-composer-tip">Tip: tag @model @model in any prompt to run an Arena match.</div>
              <div id="wsMentionChips" class="ws-mention-chips hidden" aria-label="Bound model chips"></div>
              <div id="wsMentionValidation" class="ws-mention-validation hidden" aria-live="polite"></div>
              <div id="wsSlashRoutesHint" class="ws-slash-hint-box">
                <div class="ws-sec-head">
                  <span class="ws-sec-title">Chained Slash Routes Available</span>
                  <label class="ws-check-label" title="Prefer zero-retention hardware TEE inference when available">
                    <input id="wsEnclaveGuardToggle" type="checkbox" checked>
                    <span>TEE Enclave</span>
                  </label>
                </div>
                <div>• /atlas pose | splat | flythrough | mesh | chisel</div>
                <div>• /text | /image | /video | /audio | /3d | /rig | /mux</div>
                <div class="ws-top-group">
                  <button type="button" class="ws-pill" data-ws-slash-preset="/atlas pose /images/frame.jpg --res 1280x720">/atlas pose</button>
                  <button type="button" class="ws-pill" data-ws-slash-preset="/atlas splat /images/frame.jpg --views 14 --mesh --rig walk">/atlas splat</button>
                  <button type="button" class="ws-pill" data-ws-slash-preset="/audio music Japanese koto &amp; ambient rain --lufs -14">/audio</button>
                  <button type="button" class="ws-pill" data-ws-slash-preset="/3d --model hyper3d/rodin-v2.5 --tier Regular --rig walk stone lantern">/3d</button>
                </div>
              </div>
              <div class="ws-mono-xs ws-muted">Zero-Exposure Key: WLT_API_KEY held by server · Target VFS: .space/worlds/ &amp; .space/models3d/</div>
              <div class="ws-guardrail-row">
                <label for="wsMaxCostSelect" class="ws-sec-title">Max Cost Cap</label>
                <select id="wsMaxCostSelect" class="ws-select" style="width: auto; min-width: 112px;" aria-label="Maximum cost guardrail USD">
                  {cost_options}
                </select>
              </div>
              <button id="wsDispatchBtn" type="button" class="ws-btn ws-btn--solid ws-btn--full" onclick="window.TinCanWorkstation && window.TinCanWorkstation.dispatch()">Dispatch Run -&gt;</button>
            </section>
          </aside>

          <!-- Draggable Left Vertical Splitter -->
          <div id="wsSplitterLeft" class="ws-splitter ws-splitter--v" role="separator" aria-orientation="vertical" aria-label="Resize left controls pane" tabindex="0" title="Drag to resize Controls pane (double-click to reset)"></div>

          <!-- CENTER PANE: Mode Switch, Active Stage (Atlas World & Splat / 3D / TEE Audit), Slash Trace & Patch Preview -->
          <main class="ws-pane ws-pane--center" aria-label="Workstation active stage">
            <div class="ws-stage-head">
              <div class="ws-seg ws-seg--auto" role="tablist" aria-label="Workstation modes">
                {mode_tabs}
              </div>
              <span id="wsOutputTargetTag" class="ws-badge" title="Active output target">/worlds/</span>
            </div>

            <section id="wsInlineArenaThread" class="ws-inline-arena-thread hidden" aria-label="Inline Arena &amp; Model Thread" aria-live="polite"></section>

            <!-- Stage 0: World Labs Atlas v2 · Splat (.SPZ) + RUB Frustum Stage -->
            <section id="wsStage-atlas" class="ws-stage-panel" aria-label="World Labs Atlas v2 Splat and RUB Frustum Stage">
              <div id="wsAtlasStageCard" class="ws-card">
                <div class="ws-sec-head">
                  <span class="ws-sec-title">WORLD LABS ATLAS v2 · SPLAT (.SPZ) + RUB FRUSTUM STAGE</span>
                  <span id="wsAtlasStageMeta" class="ws-mono-xs ws-muted">No world yet</span>
                </div>
                <div id="wsAtlasViewport" class="ws-3d-viewport ws-atlas-viewport">
                  <div class="ws-atlas-top-row">
                    <div class="ws-top-group">
                      <span id="wsAtlasSimulatedBadge" class="ws-badge ws-badge--ink hidden">SIMULATED — no World Labs key / no images</span>
                      <span id="wsAtlasOrbitBadge" class="ws-pill hidden"></span>
                    </div>
                    <span id="wsAtlasRubCamBadge" class="ws-mono-xs hidden"></span>
                  </div>
                  <div class="ws-atlas-top-row">
                    <span id="wsAtlasCamSummary" class="ws-mono-xs ws-muted hidden"></span>
                    <span id="wsAtlasDepthConfidence" class="ws-badge ws-badge--pos hidden"></span>
                  </div>
                  <div id="wsAtlasEmptyState" class="ws-atlas-empty">No world yet — upload images and run /atlas pose</div>
                  <div id="wsAtlasFrustumStage" class="ws-atlas-frustum-stage hidden"></div>
                  <div class="ws-atlas-foot-row">
                    <span class="ws-mono-xs ws-muted">RUB Camera Coordinate Frame</span>
                    <span class="ws-mono-xs ws-muted">Atlas v2 Splat -&gt; GLB · Open in Node Studio</span>
                  </div>
                </div>
                <div id="wsAtlasStatusNote" class="ws-mono-xs ws-muted">Idle — upload images and run /atlas pose, or enter a slash directive.</div>
                <div class="ws-3d-controls" style="padding-top: 4px; border-top: var(--ws-hair-soft);">
                  <div class="ws-tier-row" role="radiogroup" aria-label="World Labs Atlas v2 task tier">
                    {atlas_task_tiers}
                  </div>
                  <div class="ws-top-group">
                    <button id="wsOpenNodeStudioBtn" type="button" class="ws-btn ws-btn--sm" title="Open active world &amp; splat graph in Omni-Modal Node Studio (/nodes / win-nodes)">Open in Node Studio</button>
                    <button id="wsAtlasSaveBtn" type="button" class="ws-btn ws-btn--sm ws-btn--solid">Save to .space</button>
                  </div>
                </div>
              </div>
            </section>

            <!-- Stage 1: 3D Control Panel (US-01; viewing handled by Workstation File Viewer) -->
            <section id="wsStage-3d" class="ws-stage-panel hidden" aria-label="3D Control Panel">
              <div id="ws3dControlCard" class="ws-card ws-card--celadon">
                <div class="ws-sec-head">
                  <span class="ws-sec-title">3D Dispatch &amp; Route Control</span>
                  <span class="ws-badge ws-badge--pos">AUTO-FALLBACK ENABLED</span>
                </div>
                <div class="ws-mono-xs ws-muted">Pipeline: Hyper3D Rodin v2 → NanoGPT <code>hyper3d/rodin-v2.5</code> → <code>tripo3d/h3.0</code> → <code>hunyuan-3d-v3.1-rapid</code></div>
                <div id="ws3dMeshMeta" class="ws-mono-xs" style="font-weight: 600;">Ready · GLB binary target (/models3d/)</div>
                <div id="ws3dStatusNote" class="ws-mono-xs ws-muted">Dispatch a prompt in Directive to synthesize a 3D .glb into .space, then inspect or rotate it in Workstation's File Viewer.</div>
                <div class="ws-3d-controls" style="padding-top: 4px; border-top: var(--ws-hair-soft);">
                  <div class="ws-tier-row" role="radiogroup" aria-label="Rodin generation tier">
                    {rodin_tiers}
                  </div>
                  <div class="ws-top-group" style="flex-wrap: wrap;">
                    <button id="wsOpenInWorkstationBtn" type="button" class="ws-btn ws-btn--sm ws-btn--pos" title="Inspect and orbit .glb directly in Workstation File Viewer">View .glb in Workstation ↗</button>
                    <select id="wsRigEngineSelect" class="ws-select" style="width: auto; min-width: 148px;" aria-label="Auto-rigging model engine">
                      <option value="hyper3d/rigging">Rig: Hyper3D Neural ($0.20)</option>
                      <option value="meshy/rigging">Rig: Meshy Neural ($0.24)</option>
                      <option value="tripo3d/rig">Rig: Tripo3D Neural ($0.30)</option>
                      <option value="nanogpt">Rig: NanoGPT Auto ($0.20+)</option>
                      <option value="local">Rig: Local Heuristic ($0 Free)</option>
                    </select>
                    <select id="wsRigTypeSelect" class="ws-select" style="width: auto; min-width: 118px;" aria-label="Auto-rig skeleton archetype">
                      <option value="auto">Type: Auto</option>
                      <option value="biped_creature">Type: Biped Creature</option>
                      <option value="quadruped">Type: Quadruped</option>
                      <option value="humanoid">Type: Humanoid</option>
                    </select>
                    <select id="wsRigAnimSelect" class="ws-select" style="width: auto; min-width: 108px;" aria-label="Animation clip to bake">
                      <option value="walk">Anim: Walk</option>
                      <option value="run">Anim: Run</option>
                      <option value="idle">Anim: Idle</option>
                      <option value="dance">Anim: Dance</option>
                      <option value="all">Anim: All 4</option>
                    </select>
                    <button id="wsRigGlbBtn" type="button" class="ws-btn ws-btn--sm ws-btn--pos" title="Auto-rig with NanoGPT neural model ($0.20-$0.30) or free local heuristic ($0)">🦴 Rig Mesh → Walk</button>
                    <button id="wsOpenArtcraftBtn" type="button" class="ws-btn ws-btn--sm">Open in ArtCraft</button>
                    <button id="wsSaveGlbBtn" type="button" class="ws-btn ws-btn--sm ws-btn--solid">Save to .space</button>
                  </div>
                </div>
              </div>
            </section>

            <!-- Stage 2: TEE Audit & Diff (US-02) -->
            <section id="wsStage-audit" class="ws-stage-panel hidden" aria-label="TEE Audit and Diff">
              <div class="ws-card">
                <div class="ws-stage-head">
                  <div class="ws-top-group">
                    <span class="ws-sec-title">Audit Target</span>
                    <span id="wsAuditTargetPath" class="ws-badge">/src/main.py</span>
                    <span id="wsAuditModelTag" class="ws-badge ws-badge--pos">nanogpt/TEE/deepseek-v4.1-flash</span>
                  </div>
                  <div class="ws-top-group">
                    <button id="wsAuditProposeBtn" type="button" class="ws-btn ws-btn--sm ws-btn--solid">Propose Patch</button>
                    <button id="wsAuditCommitBtn" type="button" class="ws-btn ws-btn--sm ws-btn--pos">Commit Patch</button>
                    <button id="wsAuditRevertBtn" type="button" class="ws-btn ws-btn--sm ws-btn--danger">Revert Last</button>
                  </div>
                </div>
                <div id="wsAuditSummary" class="ws-mono-xs ws-muted">Click Propose Patch or Dispatch Run to compile a verified Space Notes diff via /api/space/notes/propose.</div>
                <div id="wsAuditDiffBox" class="ws-diff-box" aria-live="polite"><span class="ws-diff-ctx">Unified +/- patch preview will appear here.</span></div>
              </div>
            </section>

            <!-- Shared Media Stage (atlas, 3d, /image, /video, /audio, /mux) -->
            <section id="wsMediaStage" class="ws-media-stage" aria-label="Shared Media Stage and Transform Controls">
              <div class="ws-sec-head">
                <div class="ws-top-group">
                  <span class="ws-sec-title">Media Stage · Probe, Crop &amp; Resize</span>
                  <span id="wsMediaMetaBadge" class="ws-badge">Ready · Select or upload media</span>
                </div>
                <div class="ws-top-group">
                  <span id="wsMediaAttachedRefsBadge" class="ws-badge ws-badge--pos hidden">0 image refs</span>
                </div>
              </div>

              <div id="wsMediaViewport" class="ws-media-viewport">
                <div id="wsMediaEmptyHint" class="ws-mono-xs ws-muted">Select an image, video, audio, 3D mesh, or run /image /video /audio /mux /atlas to preview &amp; resize here.</div>
                <div id="wsMediaFrame" class="ws-media-frame hidden">
                  <img id="wsMediaImg" alt="Workstation media preview" class="hidden">
                  <div id="wsCropOverlay" class="hidden" aria-label="Interactive crop region">
                    <span class="ws-crop-handle ws-crop-handle--nw" data-crop-handle="nw" style="top:-5px;left:-5px;cursor:nwse-resize;"></span>
                    <span class="ws-crop-handle ws-crop-handle--n" data-crop-handle="n" style="top:-5px;left:calc(50% - 5px);cursor:ns-resize;"></span>
                    <span class="ws-crop-handle ws-crop-handle--ne" data-crop-handle="ne" style="top:-5px;right:-5px;cursor:nesw-resize;"></span>
                    <span class="ws-crop-handle ws-crop-handle--e" data-crop-handle="e" style="top:calc(50% - 5px);right:-5px;cursor:ew-resize;"></span>
                    <span class="ws-crop-handle ws-crop-handle--se" data-crop-handle="se" style="bottom:-5px;right:-5px;cursor:nwse-resize;"></span>
                    <span class="ws-crop-handle ws-crop-handle--s" data-crop-handle="s" style="bottom:-5px;left:calc(50% - 5px);cursor:ns-resize;"></span>
                    <span class="ws-crop-handle ws-crop-handle--sw" data-crop-handle="sw" style="bottom:-5px;left:-5px;cursor:nesw-resize;"></span>
                    <span class="ws-crop-handle ws-crop-handle--w" data-crop-handle="w" style="top:calc(50% - 5px);left:-5px;cursor:ew-resize;"></span>
                  </div>
                </div>
                <video id="wsMediaVideo" class="hidden" controls playsinline preload="metadata"></video>
                <div id="wsMediaAudioWrap" class="ws-audio-stage hidden">
                  <canvas id="wsMediaWaveformCanvas" width="480" height="68"></canvas>
                  <audio id="wsMediaAudio" controls preload="metadata"></audio>
                </div>
                <model-viewer id="wsMediaModelViewer" class="hidden" camera-controls auto-rotate shadow-intensity="0.4" alt="3D model preview"></model-viewer>
                <canvas id="wsMediaMeshCanvas" class="hidden" width="480" height="220"></canvas>
              </div>

              <div id="wsTransformBar" class="ws-transform-bar" aria-label="Media resize and export controls">
                <div class="ws-transform-row">
                  <button id="wsAspectLockBtn" type="button" class="ws-pill is-active" aria-pressed="true" title="Lock aspect ratio">Lock Aspect</button>
                  <label class="ws-transform-field">Aspect
                    <select id="wsAspectSelect" class="ws-select ws-select--compact" aria-label="Aspect ratio preset">
                      <option value="original">Original</option>
                      <option value="free">Free</option>
                      <option value="1:1">1:1</option>
                      <option value="16:9">16:9</option>
                      <option value="9:16">9:16</option>
                      <option value="4:3">4:3</option>
                      <option value="3:2">3:2</option>
                      <option value="21:9">21:9</option>
                    </select>
                  </label>
                  <label class="ws-transform-field">W
                    <input id="wsTargetWidth" type="number" min="16" max="8192" step="1" placeholder="auto" class="ws-input ws-input--num" aria-label="Target width px">
                  </label>
                  <label class="ws-transform-field">H
                    <input id="wsTargetHeight" type="number" min="16" max="8192" step="1" placeholder="auto" class="ws-input ws-input--num" aria-label="Target height px">
                  </label>
                  <label class="ws-transform-field">Fit
                    <select id="wsFitModeSelect" class="ws-select ws-select--compact" aria-label="Fit mode">
                      <option value="contain">contain</option>
                      <option value="cover">cover</option>
                      <option value="fill">fill</option>
                      <option value="pad">pad</option>
                    </select>
                  </label>
                  <button id="wsCropToggleBtn" type="button" class="ws-pill" aria-pressed="false" title="Toggle interactive normalized crop box">Crop</button>
                </div>
                <div class="ws-transform-row">
                  <label class="ws-transform-field">3D Scale
                    <input id="wsMeshScaleInput" type="number" min="0.01" max="1000" step="0.1" value="1.0" class="ws-input ws-input--num" aria-label="3D mesh scale factor">
                  </label>
                  <label class="ws-transform-field">Max Tex
                    <select id="wsMeshMaxTexSelect" class="ws-select ws-select--compact" aria-label="Max texture resolution">
                      <option value="">Original</option>
                      <option value="512">512px</option>
                      <option value="1024">1024px</option>
                      <option value="2048">2048px</option>
                    </select>
                  </label>
                  <label class="ws-transform-field">Sample Hz
                    <select id="wsAudioSampleRateSelect" class="ws-select ws-select--compact" aria-label="Audio sample rate">
                      <option value="">Original</option>
                      <option value="16000">16 kHz</option>
                      <option value="24000">24 kHz</option>
                      <option value="44100">44.1 kHz</option>
                      <option value="48000">48 kHz</option>
                    </select>
                  </label>
                  <label class="ws-check-label" title="Normalize audio loudness to -14 LUFS">
                    <input id="wsAudioLufsToggle" type="checkbox">
                    <span>-14 LUFS</span>
                  </label>
                </div>
                <div class="ws-transform-row" style="justify-content: space-between;">
                  <div class="ws-top-group">
                    <label class="ws-transform-field">Format
                      <select id="wsOutputFormatSelect" class="ws-select ws-select--compact" aria-label="Output format">
                        <option value="">Auto</option>
                        <option value="png">png</option>
                        <option value="webp">webp</option>
                        <option value="jpg">jpg</option>
                        <option value="avif">avif</option>
                        <option value="gif">gif</option>
                        <option value="svg">svg</option>
                        <option value="mp4">mp4</option>
                        <option value="webm">webm</option>
                        <option value="wav">wav</option>
                        <option value="mp3">mp3</option>
                        <option value="ogg">ogg</option>
                        <option value="flac">flac</option>
                        <option value="m4a">m4a</option>
                        <option value="glb">glb</option>
                      </select>
                    </label>
                    <label class="ws-transform-field">Q
                      <input id="wsQualityInput" type="number" min="1" max="100" value="90" class="ws-input ws-input--num" style="width: 54px;" aria-label="Output quality 1 to 100">
                    </label>
                  </div>
                  <div class="ws-top-group">
                    <button id="wsSaveCopyBtn" type="button" class="ws-btn ws-btn--sm ws-btn--solid">Save Copy</button>
                    <button id="wsOverwriteBtn" type="button" class="ws-btn ws-btn--sm ws-btn--danger" title="Overwrite active file with optimistic SHA-256 check">Overwrite</button>
                    <button id="wsDownloadExportBtn" type="button" class="ws-btn ws-btn--sm ws-btn--pos">Download</button>
                  </div>
                </div>
              </div>
            </section>

            <!-- Pitch-Black (#000000) Terminal · Activity & Slash Trace (/api/omni/route) -->
            <section id="wsOmniTraceConsole" class="ws-omni-terminal" aria-label="Slash Router and Atlas Operation Trace">
              <div class="ws-omni-terminal-head">
                <span>● ● ● Activity &amp; Slash Trace</span>
                <div class="ws-omni-terminal-head-right">
                  <span>Ready · /api/omni/route</span>
                  <button id="wsOpenFullTerminalBtn" type="button" class="ws-omni-term-btn" onclick="if(typeof toggleWindow==='function')toggleWindow('win-terminal')">Open Full Terminal ↗</button>
                </div>
              </div>
              <div class="ws-omni-terminal-hint">Run any tool above or type <code>/image</code>, <code>/3d</code>, <code>/atlas</code> to see live steps here.</div>
              <pre id="wsOmniTraceLog" class="ws-omni-terminal-log">you@tincan:~/space$ </pre>
            </section>

            <!-- Draggable Horizontal Stage Splitter -->
            <div id="wsStageSplitter" class="ws-splitter ws-splitter--h" role="separator" aria-orientation="horizontal" aria-label="Resize active stage and patch preview" tabindex="0" title="Drag to resize Stage vs Patch Preview (double-click to reset)"></div>

            <!-- Persistent Space Notes Patch Preview Box -->
            <section id="wsPatchPreviewFrame" class="ws-patch-frame" aria-label="Space Notes Patch Preview">
              <div class="ws-sec-head">
                <div class="ws-top-group">
                  <span class="ws-sec-title">Space Notes Patch Preview</span>
                  <span id="wsNotesCountBadge" class="ws-badge">0 pending</span>
                  <span id="wsPlanIdBadge" class="ws-badge">no plan</span>
                </div>
                <div class="ws-top-group">
                  <button id="wsTogglePatchBtn" type="button" class="ws-btn ws-btn--sm" title="Collapse or expand Patch Preview">Hide</button>
                  <button id="wsPreviewRefreshBtn" type="button" class="ws-btn ws-btn--sm">Notes</button>
                  <button id="wsPreviewCommitBtn" type="button" class="ws-btn ws-btn--sm ws-btn--pos">Commit</button>
                  <button id="wsPreviewRevertBtn" type="button" class="ws-btn ws-btn--sm ws-btn--danger">Revert</button>
                </div>
              </div>
              <div id="wsPatchPreviewDiff" class="ws-diff-box ws-diff-box--compact"><span class="ws-diff-ctx">Pending Space Notes and staged unified diffs appear here across all studio modes.</span></div>
            </section>
          </main>

          <!-- Draggable Right Vertical Splitter -->
          <div id="wsSplitterRight" class="ws-splitter ws-splitter--v" role="separator" aria-orientation="vertical" aria-label="Resize right inspector pane" tabindex="0" title="Drag to resize Inspector pane (double-click to reset)"></div>

          <!-- RIGHT PANE (310px): Telemetry Stat Cards, Job Queue, Attestation Trace, Staged Outputs, Handoff -->
          <aside class="ws-pane ws-pane--right" aria-label="Queue, cost trace, and Space handoff">
            <div class="ws-stats-2up" aria-label="Atlas Credits and Omni Models Telemetry">
              <div class="ws-stat-card">
                <span class="ws-stat-label">ATLAS CREDITS</span>
                <span id="wsStatAtlasVal" class="ws-stat-val">1,000 CR</span>
                <span id="wsStatAtlasSub" class="ws-stat-sub">$1.00 = 1,000 CR live</span>
              </div>
              <div class="ws-stat-card">
                <span class="ws-stat-label">OMNI MODELS</span>
                <span id="wsStatOmniVal" class="ws-stat-val">1,200+</span>
                <span id="wsStatOmniSub" class="ws-stat-sub">Atlas · Rodin · NanoGPT</span>
              </div>
            </div>

            <section id="wsJobQueueCard" class="ws-card">
              <div class="ws-sec-head">
                <span class="ws-sec-title">Workstation Job Queue</span>
                <span class="ws-muted-xs">atlas · rodin · tee · arena</span>
              </div>
              <div id="wsJobQueueList" class="ws-queue-list"></div>
            </section>

            <section id="wsTraceCard" class="ws-card">
              <div class="ws-sec-head">
                <span class="ws-sec-title">Attestation &amp; Cost Trace</span>
              </div>
              <dl class="ws-trace-dl">
                <dt>Session Spend</dt>
                <dd id="wsTraceSpend">$0.0000 / $0.50 cap</dd>
                <dt>Privacy Mode</dt>
                <dd id="wsTracePrivacy">TEE Hardware Enclave</dd>
                <dt>Merkle Root</dt>
                <dd id="wsTraceMerkle">--</dd>
                <dt>Status</dt>
                <dd id="wsTraceNote">Idle · ready for dispatch</dd>
              </dl>
            </section>

            <section id="wsStagedCard" class="ws-card">
              <div class="ws-sec-head">
                <span class="ws-sec-title">Staged Outputs -&gt; .space</span>
              </div>
              <div id="wsStagedList" class="ws-staged-list"></div>
            </section>

            <section id="wsHandoffCard" class="ws-card ws-card--celadon">
              <div class="ws-sec-head">
                <span class="ws-sec-title">Space &amp; Mesh Handoff</span>
              </div>
              <button id="wsHandoffCommitBtn" type="button" class="ws-btn ws-btn--solid ws-btn--full">Commit Patch &amp; .glb to TinCan Space</button>
              <button id="wsHandoffBoardBtn" type="button" class="ws-btn ws-btn--full">Post to @board · WebRTC Review</button>
            </section>
          </aside>
        </div>
      </div>
{js_block}
    </div>"""
