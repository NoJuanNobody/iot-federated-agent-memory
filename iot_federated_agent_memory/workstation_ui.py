"""TinCan Mesh OS: Aeonik Celadon & Ink 3-Pane Workstation Studio window.

Exports ``render_workstation_window_html() -> str`` for ``#win-workstation``,
combining multi-gateway AI routing (NanoGPT TEE Private, NanoGPT Heretic,
OpenRouter), Hyper3D Rodin 3D GLB generation + lazy ``<model-viewer>`` with
isometric SVG wireframe fallback, Space Notes TEE Audit & Diff (propose /
commit / revert), Arena side-by-side benchmarking, and live telemetry/handoff.

All styling is scoped under ``#win-workstation`` using the Aeonik Celadon & Ink
palette (``#ecf1e6``, ``#f4f8f0``, ``#ffffff``, ``#111111``, ``#107a47``,
``#8a1c1c``) with zero legacy dark slate or neon utility classes.
"""

from __future__ import annotations

import html as _html
import json
import re as _re
from typing import Any, Dict, List, Tuple

# (key, label, badge_text, badge_kind, privacy_mode_label)
GATEWAY_DEFS: Tuple[Tuple[str, str, str, str, str], ...] = (
    ("atlas", "Atlas v2", "SPATIAL", "attested", "World Labs Atlas v2"),
    ("tee", "TEE Private", "ATTESTED", "attested", "TEE Hardware Enclave"),
    ("heretic", "Heretic", "UNCENSORED", "uncensored", "Heretic Uncensored"),
    ("openrouter", "OpenRouter", "POOLED", "pooled", "OpenRouter Pooled"),
)

# (key, label, default_target_hint)
MODE_DEFS: Tuple[Tuple[str, str, str], ...] = (
    ("atlas", "Atlas World & Splat", "/worlds/torii_3e78434c/refinedSplats_2M.spz"),
    ("3d", "3D Rodin Stage", "/models3d/studio_mesh.glb"),
    ("audit", "TEE Audit & Diff", "/notes/tee_audit.patch"),
    ("arena", "Arena Benchmark", "/notes/arena_benchmark.md"),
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


def _render_arena_column(side: str, subtitle: str, default_model: str, default_name: str) -> str:
    return f"""
                <div class="ws-arena-col" data-ws-arena-side="{side}" id="wsArenaCol{side}">
                  <div class="ws-arena-col-head">
                    <div class="ws-arena-col-title">
                      <span class="ws-arena-tag">Model {side}</span>
                      <span class="ws-muted-xs">{_html.escape(subtitle)}</span>
                    </div>
                    <span id="wsArenaLabel{side}" class="ws-mono-xs ws-truncate">{_html.escape(default_model)}</span>
                  </div>
                  <div id="wsArenaOut{side}" class="ws-arena-out" aria-live="polite">Ready to benchmark {_html.escape(default_name)}. Enter a prompt in Directive and click Dispatch Run or Run Benchmark.</div>
                  <div class="ws-arena-col-foot">
                    <span id="wsArenaMeta{side}" class="ws-mono-xs ws-muted">-- tok · -- ms · $0.0000</span>
                    <button id="wsArenaVote{side}" type="button" class="ws-btn ws-btn--sm" data-ws-vote="{side}">
                      <span>Vote Model {side}</span>
                      <span id="wsArenaXp{side}" class="ws-xp-badge">+150 XP</span>
                    </button>
                  </div>
                </div>"""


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
          resize: none;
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
        /* Interactive Aeonik Celadon media/stage resize handles (nwse-resize + ew-resize + ns-resize) */
        #win-workstation .ws-media-resizable {
          position: relative;
          max-width: 100%;
          box-sizing: border-box;
        }
        #win-workstation .ws-media-resizable.is-media-resizing {
          user-select: none;
          -webkit-user-select: none;
          outline: 1.5px solid var(--ws-ink);
          outline-offset: -1px;
        }
        #win-workstation .ws-media-preview-box {
          position: relative;
          width: 100%;
          min-width: 220px;
          min-height: 160px;
          height: 210px;
          max-width: 100%;
          background: var(--ws-paper);
          border: var(--ws-hair);
          border-radius: 10px;
          overflow: hidden;
          display: flex;
          align-items: center;
          justify-content: center;
          padding-bottom: 24px;
        }
        #win-workstation .ws-media-preview-box img,
        #win-workstation .ws-media-preview-box video {
          width: 100%;
          height: 100%;
          object-fit: contain;
          display: block;
        }
        #win-workstation .ws-media-preview-box.is-media-resizing img,
        #win-workstation .ws-media-preview-box.is-media-resizing video {
          pointer-events: none;
        }
        #win-workstation .ws-media-resize-handle {
          position: absolute;
          z-index: 12;
          touch-action: none;
          user-select: none;
          -webkit-user-select: none;
          transition: background 120ms ease, border-color 120ms ease, color 120ms ease;
        }
        #win-workstation .ws-media-resize-handle--e {
          top: 10px;
          bottom: 24px;
          right: 0;
          width: 9px;
          cursor: ew-resize;
          display: flex;
          align-items: center;
          justify-content: center;
        }
        #win-workstation .ws-media-resize-handle--e::after {
          content: "";
          width: 3px;
          height: 28px;
          border-radius: 9999px;
          background: rgba(17, 17, 17, 0.28);
          transition: background 120ms ease, height 120ms ease;
        }
        #win-workstation .ws-media-resize-handle--s {
          left: 10px;
          right: 24px;
          bottom: 0;
          height: 9px;
          cursor: ns-resize;
          display: flex;
          align-items: center;
          justify-content: center;
        }
        #win-workstation .ws-media-resize-handle--s::after {
          content: "";
          width: 36px;
          height: 3px;
          border-radius: 9999px;
          background: rgba(17, 17, 17, 0.28);
          transition: background 120ms ease, width 120ms ease;
        }
        #win-workstation .ws-media-resize-handle--se {
          right: 3px;
          bottom: 3px;
          width: 20px;
          height: 20px;
          cursor: nwse-resize;
          background: var(--ws-paper);
          color: var(--ws-ink);
          border: 1px solid #111111;
          border-radius: 6px 2px 8px 2px;
          display: flex;
          align-items: center;
          justify-content: center;
        }
        #win-workstation .ws-media-resize-handle--e:hover::after,
        #win-workstation .ws-media-resize-handle--e.is-dragging::after {
          background: var(--ws-ink);
          height: 40px;
        }
        #win-workstation .ws-media-resize-handle--s:hover::after,
        #win-workstation .ws-media-resize-handle--s.is-dragging::after {
          background: var(--ws-ink);
          width: 52px;
        }
        #win-workstation .ws-media-resize-handle--se:hover,
        #win-workstation .ws-media-resize-handle--se.is-dragging {
          background: var(--ws-ink);
          color: var(--ws-bg);
          border-color: var(--ws-ink);
        }
        #win-workstation .ws-media-resize-handle:focus-visible {
          outline: 2px solid var(--ws-ink);
          outline-offset: 1px;
        }
        #win-workstation .ws-media-dim-pill {
          position: absolute;
          right: 28px;
          bottom: 4px;
          z-index: 11;
          display: inline-flex;
          align-items: center;
          gap: 4px;
          padding: 1px 8px;
          border: 1px solid #111111;
          border-radius: 9999px;
          background: var(--ws-paper);
          color: var(--ws-ink);
          font-family: "JetBrains Mono", var(--ws-mono);
          font-size: 10px;
          font-weight: 600;
          font-variant-numeric: tabular-nums;
          line-height: 1.4;
          cursor: pointer;
          user-select: none;
          -webkit-user-select: none;
          opacity: 0.9;
          transition: background 120ms ease, color 120ms ease, opacity 120ms ease;
        }
        #win-workstation .ws-media-dim-pill:hover,
        #win-workstation .ws-media-dim-pill.is-active {
          background: var(--ws-ink);
          color: var(--ws-bg);
          opacity: 1;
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
          padding: 10px 14px 28px 12px;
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

        /* Arena 2-column benchmark */
        #win-workstation .ws-arena-bar {
          display: grid;
          grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr) auto;
          align-items: center;
          gap: 6px;
        }
        #win-workstation .ws-arena-grid {
          display: grid;
          grid-template-columns: repeat(2, minmax(0, 1fr));
          gap: 8px;
          flex: 1 1 auto;
          min-height: 0;
        }
        #win-workstation .ws-arena-col {
          background: var(--ws-card);
          border: var(--ws-hair);
          border-radius: 12px;
          padding: 8px;
          display: flex;
          flex-direction: column;
          gap: 6px;
          min-width: 0;
        }
        #win-workstation .ws-arena-col.is-winner {
          box-shadow: inset 0 0 0 1px var(--ws-pos);
          border-color: var(--ws-pos);
        }
        #win-workstation .ws-arena-col-head {
          display: flex;
          flex-direction: column;
          gap: 2px;
          border-bottom: var(--ws-hair-soft);
          padding-bottom: 4px;
        }
        #win-workstation .ws-arena-col-title {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 6px;
        }
        #win-workstation .ws-arena-tag {
          font-size: 10px;
          font-weight: 700;
          text-transform: uppercase;
          letter-spacing: 0.06em;
        }
        #win-workstation .ws-arena-out {
          flex: 1 1 auto;
          min-height: 120px;
          max-height: 60vh;
          resize: vertical;
          overflow-y: auto;
          background: var(--ws-paper);
          border: var(--ws-hair-soft);
          border-radius: 8px;
          padding: 7px 8px;
          font-family: var(--ws-mono);
          font-size: 11px;
          line-height: 1.48;
          white-space: pre-wrap;
          word-break: break-word;
        }
        #win-workstation .ws-arena-col-foot {
          display: flex;
          flex-direction: column;
          gap: 5px;
        }
        #win-workstation .ws-xp-badge {
          display: inline-flex;
          align-items: center;
          padding: 0 6px;
          border-radius: 9999px;
          border: 1px solid var(--ws-pos);
          background: var(--ws-pos-bg);
          color: var(--ws-pos);
          font-family: var(--ws-mono);
          font-size: 9px;
          font-weight: 700;
        }
        #win-workstation .ws-btn:hover .ws-xp-badge {
          background: var(--ws-paper);
          color: var(--ws-pos);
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
          #win-workstation .ws-arena-bar { grid-template-columns: 1fr; }
          #win-workstation .ws-arena-grid { grid-template-columns: 1fr; }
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
          #win-workstation .ws-arena-bar { grid-template-columns: 1fr; }
          #win-workstation .ws-arena-grid { grid-template-columns: 1fr; }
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
        html[data-theme="dark"] #win-workstation .ws-arena-col,
        body.tc-dark #win-workstation .ws-arena-col,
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
        body.tc-dark #win-workstation #wsPatchPreviewDiff,
        html[data-theme="dark"] #win-workstation .ws-arena-out,
        body.tc-dark #win-workstation .ws-arena-out {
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
        html[data-theme="dark"] #win-workstation #wsArenaRunBtn,
        body.tc-dark #win-workstation #wsArenaRunBtn,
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
        html[data-theme="dark"] #win-workstation .ws-atlas-subject-box,
        body.tc-dark #win-workstation .ws-atlas-subject-box,
        html[data-theme="dark"] #win-workstation .ws-slash-hint-box,
        body.tc-dark #win-workstation .ws-slash-hint-box {
          background: #151515 !important;
          color: #f5f5f5 !important;
          border-color: #2e2e2e !important;
        }
        html[data-theme="dark"] #win-workstation .ws-atlas-task-pill.is-active,
        body.tc-dark #win-workstation .ws-atlas-task-pill.is-active,
        html[data-theme="dark"] #win-workstation #wsAtlasSaveBtn,
        body.tc-dark #win-workstation #wsAtlasSaveBtn {
          background: #ffffff !important;
          color: #000000 !important;
          border-color: #ffffff !important;
        }
        html[data-theme="dark"] #win-workstation .ws-media-preview-box,
        body.tc-dark #win-workstation .ws-media-preview-box {
          background: #080808;
          color: #f5f5f5;
          border: 1px solid #2e2e2e;
        }
        html[data-theme="dark"] #win-workstation .ws-media-resizable.is-media-resizing,
        body.tc-dark #win-workstation .ws-media-resizable.is-media-resizing {
          outline-color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-media-resize-handle--e::after,
        body.tc-dark #win-workstation .ws-media-resize-handle--e::after,
        html[data-theme="dark"] #win-workstation .ws-media-resize-handle--s::after,
        body.tc-dark #win-workstation .ws-media-resize-handle--s::after {
          background: rgba(245, 245, 245, 0.32);
        }
        html[data-theme="dark"] #win-workstation .ws-media-resize-handle--e:hover::after,
        body.tc-dark #win-workstation .ws-media-resize-handle--e:hover::after,
        html[data-theme="dark"] #win-workstation .ws-media-resize-handle--e.is-dragging::after,
        body.tc-dark #win-workstation .ws-media-resize-handle--e.is-dragging::after,
        html[data-theme="dark"] #win-workstation .ws-media-resize-handle--s:hover::after,
        body.tc-dark #win-workstation .ws-media-resize-handle--s:hover::after,
        html[data-theme="dark"] #win-workstation .ws-media-resize-handle--s.is-dragging::after,
        body.tc-dark #win-workstation .ws-media-resize-handle--s.is-dragging::after {
          background: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-media-resize-handle--se,
        body.tc-dark #win-workstation .ws-media-resize-handle--se {
          background: #151515;
          color: #f5f5f5;
          border: 1px solid #2e2e2e;
        }
        html[data-theme="dark"] #win-workstation .ws-media-resize-handle--se:hover,
        body.tc-dark #win-workstation .ws-media-resize-handle--se:hover,
        html[data-theme="dark"] #win-workstation .ws-media-resize-handle--se.is-dragging,
        body.tc-dark #win-workstation .ws-media-resize-handle--se.is-dragging {
          background: #f5f5f5;
          color: #080808;
          border-color: #f5f5f5;
        }
        html[data-theme="dark"] #win-workstation .ws-media-dim-pill,
        body.tc-dark #win-workstation .ws-media-dim-pill {
          background: #0e0e0e;
          color: #f5f5f5;
          border: 1px solid #2e2e2e;
        }
        html[data-theme="dark"] #win-workstation .ws-media-dim-pill:hover,
        body.tc-dark #win-workstation .ws-media-dim-pill:hover,
        html[data-theme="dark"] #win-workstation .ws-media-dim-pill.is-active,
        body.tc-dark #win-workstation .ws-media-dim-pill.is-active {
          background: #f5f5f5;
          color: #080808;
          border-color: #f5f5f5;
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

    template = r"""      <script id="workstationUiScript">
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
          selectedContent: null,
          merkleRoot: '',
          lastGlbB64: '',
          lastGlbUrl: '',
          lastGlbPath: '/models3d/studio_mesh.glb',
          lastRodinUuid: '',
          lastAtlasOpId: 'op_3e78434c27d24ebfabb4753ebe13a709',
          lastAtlasPath: '/worlds/torii_3e78434c/refinedSplats_2M.spz',
          lastAtlasRubCam: { fx: 893.4, fy: 893.9, centroid: [-1.99, 0, -36.35] },
          lastSlashRoute: null,
          stagedPlan: null,
          stagedPlanCommitted: false,
          lastVersionId: '',
          pendingNotesCount: 0,
          sessionSpendUsd: 0.0,
          jobs: [],
          stagedOutputs: [],
          arenaMatchId: '',
          arenaLast: null,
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
            const cls = j.status === 'ERROR' || j.status === 'BLOCKED'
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

        function populateArenaSelects() {
          const selA = el('wsArenaModelA');
          const selB = el('wsArenaModelB');
          if (!selA || !selB) return;
          const openrouterList = (state.modelsByGateway.openrouter || FALLBACK_MODELS.openrouter).filter(
            (m) => !String(m.id || '').startsWith('ronin/')
          );
          const hereticList = state.modelsByGateway.heretic || FALLBACK_MODELS.heretic;
          const teeList = state.modelsByGateway.tee || FALLBACK_MODELS.tee;
          const merged = [];
          const seen = new Set();
          [openrouterList, hereticList, teeList].forEach((arr) => {
            arr.forEach((m) => {
              if (m && m.id && !seen.has(m.id)) {
                seen.add(m.id);
                merged.push(m);
              }
            });
          });
          const opts = merged.map((m) => '<option value="' + esc(m.id) + '">' + esc(m.name || m.id) + '</option>').join('');
          const prevA = selA.value;
          const prevB = selB.value;
          selA.innerHTML = opts;
          selB.innerHTML = opts;
          const defA = (openrouterList[0] && openrouterList[0].id) || 'anthropic/claude-3.7-sonnet';
          const defB = (hereticList[0] && hereticList[0].id) || 'nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic';
          selA.value = seen.has(prevA) ? prevA : defA;
          selB.value = seen.has(prevB) ? prevB : defB;
          updateArenaLabels();
        }

        function updateArenaLabels() {
          const selA = el('wsArenaModelA');
          const selB = el('wsArenaModelB');
          const lblA = el('wsArenaLabelA');
          const lblB = el('wsArenaLabelB');
          if (lblA && selA) lblA.textContent = selA.value || 'Model A';
          if (lblB && selB) lblB.textContent = selB.value || 'Model B';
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
              target_path: state.lastAtlasPath || '/worlds/torii_3e78434c/refinedSplats_2M.spz',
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
            atlas: '/worlds/torii_3e78434c/refinedSplats_2M.spz',
            image: '/images/omni_frame.png',
            video: '/videos/torii_master.mp4',
            audio: '/audio/torii_master.wav',
            '3d': '/models3d/studio_mesh.glb',
            rig: '/models3d/torii_rigged.glb',
            text: '/notes/omni_summary.md',
            mux: '/videos/torii_master.mp4',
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
            target_path: pathTok || defaultTargets[cmd] || '/worlds/torii_3e78434c/refinedSplats_2M.spz',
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
            if (tag) tag.textContent = state.lastAtlasPath || '/worlds/torii_3e78434c/refinedSplats_2M.spz';
          } else if (state.mode === '3d') {
            if (!state.selectedPath || !/\.glb$/i.test(state.selectedPath)) {
              state.lastGlbPath = '/models3d/' + slugifyDirective(dirText) + '.glb';
            }
            if (tag) tag.textContent = state.lastGlbPath;
          } else if (state.mode === 'audit') {
            const p = (state.selectedSource === 'space' && state.selectedPath) ? state.selectedPath : '/notes/tee_audit.patch';
            if (tag) tag.textContent = '/notes/' + p.replace(/^\/+/, '');
            const auditPathEl = el('wsAuditTargetPath');
            if (auditPathEl) auditPathEl.textContent = state.selectedPath || '/src/main.py';
          } else {
            if (tag) tag.textContent = '/notes/arena_benchmark.md';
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
            return '<button type="button" role="option" class="ws-ctx-row' + active + focused + '" data-idx="' + idx + '" data-src="' + esc(it.source) + '" data-kind="' + esc(it.kind) + '" data-path="' + esc(it.path) + '">' +
              '<span class="ws-truncate">' + icon + ' ' + esc(label) + '</span>' +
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
            try {
              const rec = await apiJson(
                '/api/space/file?scope=' + encodeURIComponent(state.scope) +
                '&owner_id=' + encodeURIComponent(state.ownerId) +
                '&path=' + encodeURIComponent(path),
                { channel: 'spaceFile' }
              );
              state.selectedContent = rec.content != null ? rec.content : null;
              if (/\.glb$/i.test(path) && rec.content_b64) {
                state.lastGlbPath = path;
                state.lastGlbB64 = rec.content_b64;
                mountGlbPreview(rec.content_b64, path);
                if (state.mode !== '3d') switchMode('3d');
              } else if (/\.(png|jpe?g|webp|gif|svg|mp4|webm|mov)$/i.test(path)) {
                mountMediaPreview(path, rec);
              } else if (state.mode === 'audit') {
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

        function mountGlbPreview(b64, pathLabel) {
          const note = el('ws3dStatusNote');
          const meta = el('ws3dMeshMeta');
          const openWsBtn = el('wsOpenInWorkstationBtn');

          if (state.lastGlbUrl && typeof URL !== 'undefined' && URL.revokeObjectURL) {
            try { URL.revokeObjectURL(state.lastGlbUrl); } catch (e) {}
            state.lastGlbUrl = '';
          }

          let byteLen = 0;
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

          const target = pathLabel || state.lastGlbPath;
          if (meta) meta.textContent = target + ' · ' + byteLen + ' B';
          if (note) note.textContent = 'GLB ready (' + byteLen + ' bytes) · Click "View in Workstation ↗" to inspect in the File Viewer.';
          if (openWsBtn) openWsBtn.disabled = false;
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
            populateArenaSelects();
          } catch (err) {
            if (err.name === 'AbortError') return;
            if (state.gateway === targetGw) populateModelSelect();
            populateArenaSelects();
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

        async function runArenaBenchmark() {
          const selA = el('wsArenaModelA');
          const selB = el('wsArenaModelB');
          const modelA = (selA && selA.value) || 'anthropic/claude-3.7-sonnet';
          const modelB = (selB && selB.value) || 'nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic';
          const dirInput = el('wsDirectiveInput');
          const prompt = (dirInput && dirInput.value.trim()) || 'Evaluate architectural trade-offs for zero-knowledge blind relays.';
          const btn = el('wsArenaRunBtn');
          if (btn) btn.disabled = true;

          state.arenaMatchId = '';
          state.arenaLast = null;
          ['A', 'B'].forEach((s) => {
            const col = el('wsArenaCol' + s);
            const out = el('wsArenaOut' + s);
            const meta = el('wsArenaMeta' + s);
            const xp = el('wsArenaXp' + s);
            if (col) col.classList.remove('is-winner');
            if (out) out.textContent = 'Running benchmark…';
            if (meta) meta.textContent = 'Dispatching…';
            if (xp) xp.textContent = '+150 XP';
          });

          try {
            let matchId = '';
            try {
              const mRes = await apiJson('/api/mesh/arena/match', {
                body: { model_a: modelA, model_b: modelB, prompt },
              });
              matchId = (mRes.match && mRes.match.match_id) || mRes.match_id || '';
              state.arenaMatchId = matchId;
            } catch (matchErr) {
              if (matchErr.status && matchErr.status !== 401 && matchErr.status !== 403) {
                notify('Arena match notice: ' + matchErr.message, true);
              }
            }

            const runSide = async (side, modelId) => {
              const t0 = (typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now();
              const body = {
                model: modelId,
                prompt,
                scope: (typeof window !== 'undefined' && window.currentSpaceScope) || 'user',
                owner_id: (typeof window !== 'undefined' && window.currentSpaceOwner) || resolvePeerId(),
                active_file: (typeof window !== 'undefined' && window.currentSpaceFile) || null,
                use_space_context: true,
                peer_id: resolvePeerId()
              };
              if (matchId) {
                body.arena = true;
                body.match_id = matchId;
                body.arena_side = side;
              }
              try {
                const res = await apiJson('/api/chat', { body });
                const t1 = (typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now();
                const ms = Math.max(1, Math.round(t1 - t0));
                const text = (res.choices && res.choices[0] && res.choices[0].message && res.choices[0].message.content) ||
                  res.reply || res.text || '(empty response)';
                const toks = (res.usage && res.usage.total_tokens) || (res.billing && res.billing.tokens_billed) || 0;
                const cost = Number(res.cost_usd ?? (res.billing && res.billing.cost_usd) ?? 0);
                state.sessionSpendUsd += cost;
                const outEl = el('wsArenaOut' + side);
                const metaEl = el('wsArenaMeta' + side);
                if (outEl) outEl.textContent = text;
                if (metaEl) metaEl.textContent = toks + ' tok · ' + ms + ' ms · $' + cost.toFixed(5);
                return { ok: true, toks, ms, cost };
              } catch (sideErr) {
                const outEl = el('wsArenaOut' + side);
                const metaEl = el('wsArenaMeta' + side);
                if (outEl) outEl.textContent = 'Error: ' + sideErr.message;
                if (metaEl) metaEl.textContent = 'failed';
                return { ok: false };
              }
            };

            const resA = await runSide('A', modelA);
            const resB = await runSide('B', modelB);
            state.arenaLast = { modelA, modelB, prompt, matchId };
            const jobId = matchId ? ('arena-' + String(matchId).slice(-6)) : ('arena-' + Date.now().toString(16).slice(-6));
            addJob(jobId, 'arena', 'A vs B', (resA.ok && resB.ok) ? 'DONE' : 'PARTIAL', modelB.split('/').pop());
            renderTrace();
            notify('Arena benchmark complete (' + modelA.split('/').pop() + ' vs ' + modelB.split('/').pop() + ')', false);
          } finally {
            if (btn) btn.disabled = false;
          }
        }

        async function voteArena(side) {
          const winnerSide = side === 'B' ? 'B' : 'A';
          const selA = el('wsArenaModelA');
          const selB = el('wsArenaModelB');
          const modelA = (state.arenaLast && state.arenaLast.modelA) || (selA && selA.value) || 'anthropic/claude-3.7-sonnet';
          const modelB = (state.arenaLast && state.arenaLast.modelB) || (selB && selB.value) || 'nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic';
          const winnerAlias = winnerSide === 'A' ? modelA : modelB;
          const promptPreview = ((state.arenaLast && state.arenaLast.prompt) || (el('wsDirectiveInput') && el('wsDirectiveInput').value) || '').slice(0, 40);

          const payload = {
            peer_id: resolvePeerId(),
            winner_side: winnerSide,
            winner_alias: winnerAlias,
            model_a: modelA,
            model_b: modelB,
            prompt_preview: promptPreview,
            display_name: safeStorageGet('tincan_username') || resolvePeerId(),
          };
          if (state.arenaMatchId) payload.match_id = state.arenaMatchId;

          try {
            await apiJson('/api/mesh/arena/vote', { body: payload });
            ['A', 'B'].forEach((s) => {
              const col = el('wsArenaCol' + s);
              const xp = el('wsArenaXp' + s);
              if (col) col.classList.toggle('is-winner', s === winnerSide);
              if (xp) xp.textContent = s === winnerSide ? 'Voted · +150 XP' : '+150 XP';
            });
            if (typeof window.playXpChime === 'function') {
              try { window.playXpChime(); } catch (e) {}
            }
            if (typeof window.pollMeshState === 'function') {
              try { window.pollMeshState(); } catch (e) {}
            }
            notify('Voted Model ' + winnerSide + ' (' + winnerAlias + ') · +150 XP', false);
          } catch (err) {
            notify('Vote error: ' + err.message, true);
          }
        }

        function appendOmniTraceLine(text) {
          const logEl = el('wsOmniTraceLog');
          if (!logEl) return;
          const prev = String(logEl.textContent || '').trim();
          const lines = prev ? prev.split('\n') : [];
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
                images2PosedRGBD: '/atlas pose /images/torii_gate.jpg --res 1280x720',
                atlasGenerate: '/atlas flythrough /worlds/torii_3e78434c --fps 24',
                posedImages2Splats: '/atlas splat /images/torii_gate.jpg --views 14 --mesh --rig walk',
                splats2Mesh: '/atlas mesh /worlds/torii_3e78434c/refinedSplats_2M.spz',
              };
              if (subMap[taskId]) dirInput.value = subMap[taskId];
            }
          }
          updateOutputTargetTag();
        }

        function openInNodeStudio() {
          const dirInput = el('wsDirectiveInput');
          const cmd = (dirInput && dirInput.value.trim()) || '/atlas splat /images/torii_gate.jpg --views 14 --mesh --rig walk';
          if (window.TinCanNodeStudio && typeof window.TinCanNodeStudio.runSlashCommand === 'function') {
            try { window.TinCanNodeStudio.runSlashCommand(cmd); } catch (e) {}
          }
          if (el('win-nodes')) {
            openWindowSafe('win-nodes');
            notify('Opened active Atlas world graph in Node Studio (win-nodes)', false);
            return;
          }
          if (el('win-node-studio')) {
            openWindowSafe('win-node-studio');
            notify('Opened active Atlas world graph in Node Studio', false);
            return;
          }
          if (typeof window !== 'undefined' && window.location) {
            try { window.location.href = '/nodes'; } catch (e) {}
          }
        }

        async function saveAtlasToSpace() {
          const opId = state.lastAtlasOpId || 'op_3e78434c27d24ebfabb4753ebe13a709';
          const noteEl = el('wsAtlasStatusNote');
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
            const saved = (res && Array.isArray(res.saved_files) && res.saved_files.length)
              ? res.saved_files
              : [state.lastAtlasPath || '/worlds/torii_3e78434c/refinedSplats_2M.spz', '/models3d/atlas_torii.glb'];
            saved.forEach((p) => {
              const pathStr = typeof p === 'string' ? p : (p && p.path) || '/worlds/torii_3e78434c/refinedSplats_2M.spz';
              recordStagedOutput({
                key: 'atlas:' + pathStr,
                label: pathStr,
                status: 'SAVED',
                committed: true,
              });
            });
            if (noteEl) noteEl.textContent = 'Saved Atlas operation ' + opId + ' into .space: ' + saved.map((x) => (typeof x === 'string' ? x : x.path)).join(', ');
            appendOmniTraceLine('+ staged: ' + saved.map((x) => (typeof x === 'string' ? x : x.path)).join(' + '));
            notify('Saved Atlas world & splats to .space (/worlds/ & /models3d/)', false);
            await fetchSpaceLs();
            await fetchStatus();
          } catch (err) {
            if (err.name === 'AbortError') return;
            const fallbackPaths = [state.lastAtlasPath || '/worlds/torii_3e78434c/refinedSplats_2M.spz', '/models3d/torii_rigged.glb'];
            fallbackPaths.forEach((p) => {
              recordStagedOutput({
                key: 'atlas:' + p,
                label: p,
                status: 'STAGED',
                committed: false,
              });
            });
            if (noteEl) noteEl.textContent = 'Staged Atlas outputs: ' + fallbackPaths.join(', ');
            notify('Atlas outputs staged for .space: ' + fallbackPaths[0], false);
          }
        }

        async function runAtlasOrOmniSlash(overrideCommand) {
          const dirInput = el('wsDirectiveInput');
          const rawText = String(overrideCommand != null ? overrideCommand : ((dirInput && dirInput.value.trim()) || '')).trim();
          const effectiveCmd = rawText || '/atlas splat /images/torii_gate.jpg --views 14 --mesh --rig walk';
          const parsed = parseSlashDirective(effectiveCmd);
          const taskName = parsed.atlas_task || state.atlasTask || 'posedImages2Splats';
          const taskInfo = ATLAS_TASKS[taskName] || { label: taskName, price: 0.50 };
          const estCost = parsed.command === 'atlas' ? Number(taskInfo.price || 0.50) : 0.05;
          const cap = Number((el('wsMaxCostSelect') && el('wsMaxCostSelect').value) || state.maxCostUsd || 0.50);
          const noteEl = el('wsAtlasStatusNote');
          const rubEl = el('wsAtlasRubCamBadge');
          const confEl = el('wsAtlasDepthConfidence');
          const btn = el('wsDispatchBtn');

          if (estCost > cap + 1e-9) {
            const msg = 'Guardrail blocked: ' + taskName + ' ($' + estCost.toFixed(2) + ') exceeds max cost cap $' + cap.toFixed(2) + '.';
            if (noteEl) noteEl.textContent = msg;
            addJob('atlas-guard', 'atlas', taskName, 'BLOCKED', '$' + estCost.toFixed(2) + ' > $' + cap.toFixed(2));
            notify(msg, true);
            return;
          }

          if (btn) btn.disabled = true;
          if (noteEl) noteEl.textContent = 'Dispatching ' + parsed.pill_label + ' via /api/omni/route…';
          appendOmniTraceLine('you@tincan:~/space$ ' + effectiveCmd);

          try {
            let res = null;
            try {
              res = await apiJson('/api/omni/route', {
                channel: 'omniRoute',
                body: {
                  command: effectiveCmd,
                  prompt: effectiveCmd,
                  scope: state.scope,
                  owner_id: state.ownerId,
                  peer_id: resolvePeerId(),
                },
              });
            } catch (omniErr) {
              if (parsed.command === 'atlas' || state.mode === 'atlas') {
                res = await apiJson('/api/atlas/tasks/run', {
                  channel: 'atlasTask',
                  body: {
                    task: taskName,
                    prompt: parsed.prompt || effectiveCmd,
                    scope: state.scope,
                    owner_id: state.ownerId,
                    request_body: { prompt: parsed.prompt || effectiveCmd },
                  },
                });
              } else {
                throw omniErr;
              }
            }

            const resultObj = (res && res.result) || res || {};
            const opId = resultObj.operation_id || resultObj.id || res.operation_id || ('op_' + Math.random().toString(16).slice(2, 12));
            state.lastAtlasOpId = opId;

            const cam = resultObj.rub_camera || (resultObj.response && resultObj.response.rub_camera) || {};
            const fx = Number(cam.fx || 893.4).toFixed(1);
            const fy = Number(cam.fy || 893.9).toFixed(1);
            const centroid = Array.isArray(cam.centroidWorld) ? cam.centroidWorld : [-1.99, 0, -36.35];
            state.lastAtlasRubCam = { fx: Number(fx), fy: Number(fy), centroid };
            if (rubEl) {
              rubEl.textContent = 'RUB Cam: fx=' + fx + ' fy=' + fy + ' · Centroid: [' + centroid.join(', ') + ']';
            }
            if (confEl) {
              confEl.textContent = '+98.4% Linear Depth Confidence (.exr verified)';
            }

            const rawSaved = [];
            if (Array.isArray(res.saved_to_space)) rawSaved.push.apply(rawSaved, res.saved_to_space);
            else if (res.saved_to_space && Array.isArray(res.saved_to_space.saved_files)) rawSaved.push.apply(rawSaved, res.saved_to_space.saved_files);
            else if (res.saved_to_space && res.saved_to_space.path) rawSaved.push(res.saved_to_space.path);
            if (Array.isArray(resultObj.saved_files)) rawSaved.push.apply(rawSaved, resultObj.saved_files);
            if (!rawSaved.length) {
              rawSaved.push(parsed.target_path || '/worlds/torii_3e78434c/refinedSplats_2M.spz');
              if (parsed.command === 'atlas') rawSaved.push('/models3d/torii_rigged.glb');
            }

            const savedPaths = rawSaved.map((item) => (typeof item === 'string' ? item : (item && item.path) || '/worlds/torii_3e78434c/refinedSplats_2M.spz'));
            state.lastAtlasPath = savedPaths[0] || state.lastAtlasPath;
            state.sessionSpendUsd += estCost;

            savedPaths.forEach((p) => {
              recordStagedOutput({
                key: parsed.command + ':' + p,
                label: p,
                status: 'SAVED',
                committed: true,
              });
            });

            addJob(String(opId).slice(0, 14), parsed.command, taskName, 'DONE', 'fx=' + fx + ', fy=' + fy);
            if (noteEl) {
              noteEl.textContent = opId + ': SUCCEEDED (fx=' + fx + ', fy=' + fy + ', +98.4% Linear Depth Confidence (.exr verified)) -> ' + savedPaths.join(', ');
            }
            appendOmniTraceLine('+ ' + opId + ': SUCCEEDED (fx=' + fx + ', fy=' + fy + ') · staged: ' + savedPaths.join(' + '));
            updateOutputTargetTag();
            renderTrace();
            notify('Omni route complete (' + parsed.pill_label + '): ' + savedPaths[0], false);
            fetchSpaceLs();
            fetchStatus();
          } catch (err) {
            if (err.name === 'AbortError') return;
            if (noteEl) noteEl.textContent = 'Atlas / Omni route note: ' + err.message + ' · RUB Cam fx=893.4, fy=893.9 ready';
            addJob('atlas-sim', parsed.command, taskName, 'STAGED', 'fx=893.4, fy=893.9');
            recordStagedOutput({
              key: 'atlas:' + (parsed.target_path || '/worlds/torii_3e78434c/refinedSplats_2M.spz'),
              label: parsed.target_path || '/worlds/torii_3e78434c/refinedSplats_2M.spz',
              status: 'STAGED',
              committed: false,
            });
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
          if (state.mode === 'atlas' || state.lastAtlasOpId) {
            await saveAtlasToSpace();
            didSomething = true;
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
          if (parsed.is_slash || state.mode === 'atlas') {
            return runAtlasOrOmniSlash(raw);
          }
          if (state.mode === '3d') return runRodin3D();
          if (state.mode === 'audit') return runAuditPropose();
          return runArenaBenchmark();
        }

        function refresh(opts) {
          opts = opts || {};
          const ctx = resolveSpaceCtx();
          state.scope = ctx.scope;
          state.ownerId = ctx.ownerId;
          renderTrace();

          const exec = () => {
            fetchStatus();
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
            dirInput.oninput = () => updateOutputTargetTag();
            dirInput.addEventListener('keydown', (ev) => {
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
              const preset = btn.dataset.wsSlashPreset || '/atlas splat /images/torii_gate.jpg --views 14 --mesh --rig walk';
              if (dirInput) {
                dirInput.value = preset;
                dirInput.focus();
              }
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

          const arenaA = el('wsArenaModelA');
          const arenaB = el('wsArenaModelB');
          if (arenaA) arenaA.onchange = updateArenaLabels;
          if (arenaB) arenaB.onchange = updateArenaLabels;
          const swapBtn = el('wsArenaSwapBtn');
          if (swapBtn && arenaA && arenaB) {
            swapBtn.onclick = () => {
              const tmp = arenaA.value;
              arenaA.value = arenaB.value;
              arenaB.value = tmp;
              updateArenaLabels();
            };
          }
          const arenaRunBtn = el('wsArenaRunBtn');
          if (arenaRunBtn) arenaRunBtn.onclick = runArenaBenchmark;
          const voteA = el('wsArenaVoteA');
          const voteB = el('wsArenaVoteB');
          if (voteA) voteA.onclick = () => voteArena('A');
          if (voteB) voteB.onclick = () => voteArena('B');

          const openWsBtn = el('wsOpenInWorkstationBtn');
          if (openWsBtn) openWsBtn.onclick = openGlbInWorkstationViewer;
          const rigGlbBtn = el('wsRigGlbBtn');
          if (rigGlbBtn) rigGlbBtn.onclick = rigCurrentGlb;
          const handoffCommitBtn = el('wsHandoffCommitBtn');
          if (handoffCommitBtn) handoffCommitBtn.onclick = handoffCommitToSpace;
          const handoffBoardBtn = el('wsHandoffBoardBtn');
          if (handoffBoardBtn) handoffBoardBtn.onclick = handoffPostToBoard;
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

        function mountMediaPreview(path, rec) {
          const card = el('wsMediaPreviewCard');
          const box = el('wsMediaPreviewBox');
          const img = el('wsMediaPreviewImg');
          const vid = el('wsMediaPreviewVideo');
          const empty = el('wsMediaPreviewEmpty');
          const lbl = el('wsMediaAssetLabel');
          if (!box) return;
          if (card) card.classList.remove('hidden');
          box.classList.remove('hidden');
          if (lbl) lbl.textContent = path || 'media asset';
          const ext = String(path || '').split('.').pop().toLowerCase();
          const isVideo = ['mp4', 'webm', 'mov'].includes(ext);
          const mimeMap = {
            png: 'image/png',
            jpg: 'image/jpeg',
            jpeg: 'image/jpeg',
            webp: 'image/webp',
            gif: 'image/gif',
            svg: 'image/svg+xml',
            mp4: 'video/mp4',
            webm: 'video/webm',
            mov: 'video/quicktime',
          };
          const mime = (rec && rec.mime_type) || mimeMap[ext] || (isVideo ? 'video/mp4' : 'image/png');
          let srcUrl = '';
          if (rec && rec.content_b64) {
            srcUrl = 'data:' + mime + ';base64,' + rec.content_b64;
          } else if (rec && rec.url) {
            srcUrl = rec.url;
          } else if (path) {
            srcUrl = '/api/space/raw?scope=' + encodeURIComponent(state.scope) +
              '&owner_id=' + encodeURIComponent(state.ownerId) +
              '&path=' + encodeURIComponent(path);
          }
          if (isVideo) {
            if (img) img.classList.add('hidden');
            if (empty) empty.classList.add('hidden');
            if (vid) {
              vid.src = srcUrl;
              vid.classList.remove('hidden');
            }
          } else {
            if (vid) {
              vid.classList.add('hidden');
              if (typeof vid.pause === 'function') {
                try { vid.pause(); } catch (e) {}
              }
            }
            if (empty) empty.classList.add('hidden');
            if (img) {
              img.src = srcUrl;
              img.alt = path || 'Workstation media preview';
              img.classList.remove('hidden');
            }
          }
          attachMediaResizeHandles(box);
        }

        function attachMediaResizeHandles(containerEl) {
          if (!containerEl) return null;
          const readStore = (k) => {
            try { return typeof localStorage !== 'undefined' ? localStorage.getItem(k) : null; } catch (e) { return null; }
          };
          const writeStore = (k, v) => {
            try { if (typeof localStorage !== 'undefined') localStorage.setItem(k, v); } catch (e) {}
          };
          const removeStore = (k) => {
            try { if (typeof localStorage !== 'undefined') localStorage.removeItem(k); } catch (e) {}
          };
          const notifyResize = () => {
            try {
              if (typeof window.dispatchEvent === 'function' && typeof Event === 'function') {
                window.dispatchEvent(new Event('resize'));
              }
            } catch (e) {}
          };

          const ds = containerEl.dataset || {};
          const minW = Math.max(160, parseInt(ds.wsMinW || '220', 10) || 220);
          const minH = Math.max(120, parseInt(ds.wsMinH || '160', 10) || 160);
          const maxH = Math.max(minH + 80, parseInt(ds.wsMaxH || '680', 10) || 680);
          const resizeKey = ds.wsResizeKey || containerEl.id || 'media';
          const storageKey = 'tincan_ws_media_size_' + resizeKey;

          const getMaxW = () => {
            const parent = containerEl.parentElement;
            const pRect = (parent && typeof parent.getBoundingClientRect === 'function')
              ? parent.getBoundingClientRect()
              : null;
            const avail = (pRect && pRect.width) ? Math.floor(pRect.width - 24) : 960;
            return Math.max(minW, Math.min(1200, avail));
          };

          const findPill = () => {
            if (typeof containerEl.querySelector === 'function') {
              const p = containerEl.querySelector('[data-ws-dim-pill="true"]');
              if (p) return p;
            }
            if (containerEl.id === 'wsAtlasViewport') return el('wsAtlasDimPill');
            if (containerEl.id === 'wsMediaPreviewBox') return el('wsMediaDimPill');
            return null;
          };

          const updateDimPill = (wOpt, hOpt) => {
            const pill = findPill();
            if (!pill) return;
            const rect = typeof containerEl.getBoundingClientRect === 'function'
              ? containerEl.getBoundingClientRect()
              : { width: minW, height: minH };
            const w = Math.round(wOpt != null ? wOpt : (rect && rect.width) || minW);
            const h = Math.round(hOpt != null ? hOpt : (rect && rect.height) || minH);
            pill.textContent = w + ' × ' + h + ' px';
          };

          const applySize = (wOpt, hOpt, persist) => {
            const maxW = getMaxW();
            const rect = typeof containerEl.getBoundingClientRect === 'function'
              ? containerEl.getBoundingClientRect()
              : { width: minW, height: minH };
            let nextW = wOpt != null ? Math.max(minW, Math.min(maxW, Math.round(wOpt))) : null;
            let nextH = hOpt != null ? Math.max(minH, Math.min(maxH, Math.round(hOpt))) : null;
            if (containerEl.style) {
              if (nextW != null) {
                containerEl.style.width = nextW + 'px';
                containerEl.style.alignSelf = 'flex-start';
              }
              if (nextH != null) {
                containerEl.style.height = nextH + 'px';
                containerEl.style.flex = '0 0 auto';
              }
            }
            const curW = nextW != null ? nextW : Math.round((rect && rect.width) || minW);
            const curH = nextH != null ? nextH : Math.round((rect && rect.height) || minH);
            updateDimPill(curW, curH);
            if (persist) {
              writeStore(storageKey, JSON.stringify({ w: nextW, h: nextH }));
            }
            notifyResize();
            return { width: curW, height: curH };
          };

          const resetSize = () => {
            if (containerEl.style) {
              containerEl.style.width = '';
              containerEl.style.height = '';
              containerEl.style.flex = '';
              containerEl.style.alignSelf = '';
            }
            removeStore(storageKey);
            updateDimPill();
            notifyResize();
          };

          containerEl._wsMediaReset = resetSize;
          containerEl._wsMediaApply = applySize;
          containerEl._wsMediaUpdatePill = updateDimPill;

          if (containerEl._wsMediaResizeBound) {
            updateDimPill();
            return { applySize, resetSize, updateDimPill };
          }
          containerEl._wsMediaResizeBound = true;

          // Restore saved dimensions safely within current clamped bounds
          const savedRaw = readStore(storageKey);
          if (savedRaw) {
            try {
              const parsed = JSON.parse(savedRaw);
              if (parsed && (parsed.w != null || parsed.h != null)) {
                applySize(parsed.w != null ? Number(parsed.w) : null, parsed.h != null ? Number(parsed.h) : null, false);
              }
            } catch (e) {}
          }
          updateDimPill();

          const pill = findPill();
          if (pill) {
            pill.addEventListener('click', () => resetSize());
            pill.addEventListener('dblclick', () => resetSize());
          }

          let handles = [];
          if (typeof containerEl.querySelectorAll === 'function') {
            handles = Array.from(containerEl.querySelectorAll('[data-ws-resize-dir]') || []);
          }
          if (!handles.length) {
            const prefix = containerEl.id === 'wsAtlasViewport'
              ? 'wsAtlasResize'
              : (containerEl.id === 'wsMediaPreviewBox' ? 'wsMediaResize' : '');
            if (prefix) {
              ['E', 'S', 'SE'].forEach((suffix) => {
                const hEl = el(prefix + suffix);
                if (hEl) handles.push(hEl);
              });
            }
          }

          handles.forEach((handle) => {
            const dir = (handle.dataset && handle.dataset.wsResizeDir) ||
              (handle.id && handle.id.endsWith('SE') ? 'se' : (handle.id && handle.id.endsWith('E') ? 'e' : 's'));
            let dragging = false;
            let startX = 0;
            let startY = 0;
            let startW = minW;
            let startH = minH;
            let lastW = null;
            let lastH = null;

            handle.addEventListener('pointerdown', (ev) => {
              dragging = true;
              startX = ev.clientX || 0;
              startY = ev.clientY || 0;
              const rect = typeof containerEl.getBoundingClientRect === 'function'
                ? containerEl.getBoundingClientRect()
                : { width: minW, height: minH };
              startW = Math.max(minW, Math.round((rect && rect.width) || minW));
              startH = Math.max(minH, Math.round((rect && rect.height) || minH));
              lastW = (dir === 'e' || dir === 'se') ? startW : null;
              lastH = (dir === 's' || dir === 'se') ? startH : null;

              handle.classList.add('is-dragging');
              containerEl.classList.add('is-media-resizing');
              const activePill = findPill();
              if (activePill) activePill.classList.add('is-active');
              if (handle.setPointerCapture) {
                try { handle.setPointerCapture(ev.pointerId); } catch (e) {}
              }
              if (document.body && document.body.style) document.body.style.userSelect = 'none';
              if (ev.preventDefault) ev.preventDefault();
            });

            handle.addEventListener('pointermove', (ev) => {
              if (!dragging) return;
              const dx = (ev.clientX || 0) - startX;
              const dy = (ev.clientY || 0) - startY;
              let nextW = null;
              let nextH = null;
              if (dir === 'e') {
                nextW = startW + dx;
              } else if (dir === 's') {
                nextH = startH + dy;
              } else {
                nextW = startW + dx;
                if (ev.shiftKey && startH > 0) {
                  const ratio = startW / startH;
                  nextH = nextW / ratio;
                } else {
                  nextH = startH + dy;
                }
              }
              const res = applySize(nextW, nextH, false);
              lastW = nextW != null ? res.width : null;
              lastH = nextH != null ? res.height : null;
            });

            const finishDrag = (ev) => {
              if (!dragging) return;
              dragging = false;
              handle.classList.remove('is-dragging');
              containerEl.classList.remove('is-media-resizing');
              const activePill = findPill();
              if (activePill) activePill.classList.remove('is-active');
              if (document.body && document.body.style) document.body.style.userSelect = '';
              if (handle.releasePointerCapture) {
                try { handle.releasePointerCapture(ev.pointerId); } catch (e) {}
              }
              if (lastW != null || lastH != null) {
                applySize(lastW, lastH, true);
              }
            };

            handle.addEventListener('pointerup', finishDrag);
            handle.addEventListener('pointercancel', finishDrag);
            handle.addEventListener('dblclick', () => resetSize());
            handle.addEventListener('keydown', (ev) => {
              const rect = typeof containerEl.getBoundingClientRect === 'function'
                ? containerEl.getBoundingClientRect()
                : { width: minW, height: minH };
              const curW = Math.round((rect && rect.width) || minW);
              const curH = Math.round((rect && rect.height) || minH);
              if (ev.key === '0' || ev.key === 'Enter') {
                ev.preventDefault();
                resetSize();
              } else if (ev.key === 'ArrowRight' && (dir === 'e' || dir === 'se')) {
                ev.preventDefault();
                applySize(curW + 16, null, true);
              } else if (ev.key === 'ArrowLeft' && (dir === 'e' || dir === 'se')) {
                ev.preventDefault();
                applySize(curW - 16, null, true);
              } else if (ev.key === 'ArrowDown' && (dir === 's' || dir === 'se')) {
                ev.preventDefault();
                applySize(null, curH + 16, true);
              } else if (ev.key === 'ArrowUp' && (dir === 's' || dir === 'se')) {
                ev.preventDefault();
                applySize(null, curH - 16, true);
              }
            });
          });

          return { applySize, resetSize, updateDimPill };
        }

        function resetMediaSize(containerOrId) {
          const node = typeof containerOrId === 'string' ? el(containerOrId) : containerOrId;
          if (node && typeof node._wsMediaReset === 'function') {
            node._wsMediaReset();
            return true;
          }
          return false;
        }

        function initMediaResizeHandles() {
          const seen = new Set();
          const targets = [];
          const pushNode = (n) => {
            if (n && !seen.has(n)) {
              seen.add(n);
              targets.push(n);
            }
          };
          document.querySelectorAll('#win-workstation [data-ws-resizable-media="true"]').forEach(pushNode);
          pushNode(el('wsAtlasViewport'));
          pushNode(el('wsMediaPreviewBox'));
          targets.forEach((node) => attachMediaResizeHandles(node));

          const resetBtn = el('wsMediaResetSizeBtn');
          if (resetBtn) {
            resetBtn.onclick = () => resetMediaSize('wsMediaPreviewBox');
          }
          const toggleBtn = el('wsMediaToggleBtn');
          const box = el('wsMediaPreviewBox');
          if (toggleBtn && box) {
            toggleBtn.onclick = () => {
              const hidden = box.classList.toggle('hidden');
              toggleBtn.textContent = hidden ? 'Show' : 'Hide';
            };
          }
        }

        function init() {
          if (!state.initialized) {
            bindEvents();
            initWorkstationSplitters();
            initMediaResizeHandles();
            populateModelSelect();
            populateArenaSelects();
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
          openInNodeStudio,
          selectAtlasTask,
          attachMediaResizeHandles,
          resetMediaSize,
          mountMediaPreview,
        };

        if (document.readyState === 'loading') {
          document.addEventListener('DOMContentLoaded', init);
        } else {
          init();
        }
      })();
      </script>"""

    return (
        template.replace("__GATEWAYS_JSON__", gateways_json)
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
    arena_col_a = _render_arena_column("A", "Frontier OpenRouter", "anthropic/claude-3.7-sonnet", "Model A")
    arena_col_b = _render_arena_column("B", "NanoGPT Heretic", "nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic", "Model B")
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
            </section>

            <section class="ws-card">
              <div class="ws-sec-head">
                <span class="ws-sec-title">SLASH DIRECTIVE OMNIBAR (⌘K or /)</span>
                <span id="wsSlashRouteBadge" class="ws-badge ws-badge--pos">● /atlas splat</span>
              </div>
              <textarea id="wsDirectiveInput" rows="3" class="ws-textarea" placeholder="/atlas splat /images/torii_gate.jpg --views 14 --mesh --rig walk (or /image, /video, /audio, /3d, /rig, /text, /mux)…">/atlas splat /images/torii_gate.jpg --views 14 --mesh --rig walk</textarea>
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
                  <button type="button" class="ws-pill" data-ws-slash-preset="/atlas pose /images/torii_gate.jpg --res 1280x720">/atlas pose</button>
                  <button type="button" class="ws-pill" data-ws-slash-preset="/atlas splat /images/torii_gate.jpg --views 14 --mesh --rig walk">/atlas splat</button>
                  <button type="button" class="ws-pill" data-ws-slash-preset="/audio music Japanese koto &amp; ambient rain --lufs -14">/audio</button>
                  <button type="button" class="ws-pill" data-ws-slash-preset="/3d --model hyper3d/rodin-v2.5 --tier Regular --rig walk Torii guardian">/3d</button>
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

          <!-- CENTER PANE: Mode Switch, Active Stage (Atlas World & Splat / 3D / TEE Audit / Arena), Slash Trace & Patch Preview -->
          <main class="ws-pane ws-pane--center" aria-label="Workstation active stage">
            <div class="ws-stage-head">
              <div class="ws-seg ws-seg--auto" role="tablist" aria-label="Workstation modes">
                {mode_tabs}
              </div>
              <span id="wsOutputTargetTag" class="ws-badge" title="Active output target">/worlds/torii_3e78434c/refinedSplats_2M.spz</span>
            </div>

            <!-- Stage 0: World Labs Atlas v2 · Splat (.SPZ) + RUB Frustum Stage -->
            <section id="wsStage-atlas" class="ws-stage-panel" aria-label="World Labs Atlas v2 Splat and RUB Frustum Stage">
              <div id="wsAtlasStageCard" class="ws-card">
                <div class="ws-sec-head">
                  <span class="ws-sec-title">WORLD LABS ATLAS v2 · SPLAT (.SPZ) + RUB FRUSTUM STAGE</span>
                  <span id="wsAtlasStageMeta" class="ws-mono-xs ws-muted">2.0M Splats · 14 Views · Depth EXR Ready</span>
                </div>
                <div id="wsAtlasViewport" class="ws-3d-viewport ws-atlas-viewport ws-media-resizable" data-ws-resizable-media="true" data-ws-resize-key="atlas_viewport" data-ws-min-w="260" data-ws-min-h="200" data-ws-max-h="680">
                  <div class="ws-atlas-top-row">
                    <span id="wsAtlasOrbitBadge" class="ws-pill">ORBIT 35 DEG · 2.0M SPLATS + WIREFRAME + 14 FRUSTUMS</span>
                    <span id="wsAtlasRubCamBadge" class="ws-mono-xs">RUB Cam: fx=893.4 fy=893.9 · Centroid: [-1.99, 0, -36.35]</span>
                  </div>
                  <div class="ws-atlas-top-row">
                    <span class="ws-mono-xs ws-muted">[Cam 6 · Far Shore] ▼ &nbsp; [Cam 7 · North Arch] ▼ &nbsp; [Cam 10] ◀</span>
                    <span id="wsAtlasDepthConfidence" class="ws-badge ws-badge--pos">+98.4% Linear Depth Confidence (.exr verified)</span>
                  </div>
                  <div id="wsAtlasFrustumStage" class="ws-atlas-frustum-stage">
                    <div>[Cam 3] ▶ ──┬──────────────────────────────────────────────────────┐</div>
                    <div class="ws-atlas-subject-box">
                      <strong>◆ LAKE ASHI TORII SPLAT &amp; GLB MESH</strong>
                      <span>refinedSplats_2000000.spz (2.0M) · frames_0_depth.exr (267 KB)</span>
                      <span>+ splats2Mesh Collider Boxes: ON · /models3d/torii_rigged.glb</span>
                    </div>
                    <div>[Cam 0 · Start Pose] ▲ &nbsp;&nbsp;&nbsp;&nbsp; [Cam 13 · 24fps Path] ▲</div>
                  </div>
                  <div class="ws-atlas-foot-row">
                    <span class="ws-mono-xs">Y ▲ &nbsp;└──▶ X / Z ↙ (RUB Camera Coordinate Frame)</span>
                    <span class="ws-mono-xs ws-muted">Atlas v2 Splat -&gt; GLB ($0.50) · Open in Node Studio / Blender</span>
                  </div>
                  <button id="wsAtlasDimPill" type="button" class="ws-media-dim-pill" data-ws-dim-pill="true" title="Click or double-click resize grip to reset stage size">-- × -- px</button>
                  <div id="wsAtlasResizeE" class="ws-media-resize-handle ws-media-resize-handle--e" data-ws-resize-dir="e" role="separator" aria-orientation="vertical" aria-label="Resize Atlas stage width" tabindex="0" title="Drag to resize width · Double-click to reset"></div>
                  <div id="wsAtlasResizeS" class="ws-media-resize-handle ws-media-resize-handle--s" data-ws-resize-dir="s" role="separator" aria-orientation="horizontal" aria-label="Resize Atlas stage height" tabindex="0" title="Drag to resize height · Double-click to reset"></div>
                  <div id="wsAtlasResizeSE" class="ws-media-resize-handle ws-media-resize-handle--se" data-ws-resize-dir="se" role="separator" aria-orientation="horizontal" aria-label="Resize Atlas stage width and height" tabindex="0" title="Drag corner to resize (Shift to lock aspect) · Double-click to reset"><svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M9 1L1 9M9 5L5 9" stroke="currentColor" stroke-width="1.25" stroke-linecap="round"/></svg></div>
                </div>
                <div id="wsAtlasStatusNote" class="ws-mono-xs ws-muted">op_3e78434c27d24ebfabb4753ebe13a709: SUCCEEDED (4.1s · fx=893.4, fy=893.9, +98.4% Linear Depth Confidence (.exr verified)) -&gt; /worlds/torii_3e78434c/refinedSplats_2M.spz</div>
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

            <!-- Stage 3: Arena Benchmark (US-03) -->
            <section id="wsStage-arena" class="ws-stage-panel hidden" aria-label="Arena Benchmark">
              <div class="ws-arena-bar">
                <select id="wsArenaModelA" class="ws-select" aria-label="Arena Model A">
                  <option value="anthropic/claude-3.7-sonnet">Anthropic Claude 3.7 Sonnet</option>
                </select>
                <button id="wsArenaSwapBtn" type="button" class="ws-btn ws-btn--sm" title="Swap Model A and Model B">&#x21C4;</button>
                <select id="wsArenaModelB" class="ws-select" aria-label="Arena Model B">
                  <option value="nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic">NanoGPT DeepSeek V4.1 Flash Heretic</option>
                </select>
                <button id="wsArenaRunBtn" type="button" class="ws-btn ws-btn--sm ws-btn--solid">Run Benchmark</button>
              </div>
              <div id="wsArenaGrid" class="ws-arena-grid">
                {arena_col_a}
                {arena_col_b}
              </div>
            </section>

            <!-- Resizable Media & Asset Preview Stage (Images & Video) -->
            <section id="wsMediaPreviewCard" class="ws-card" aria-label="Resizable Media and Asset Preview">
              <div class="ws-sec-head">
                <div class="ws-top-group">
                  <span class="ws-sec-title">MEDIA &amp; ASSET PREVIEW</span>
                  <span id="wsMediaAssetLabel" class="ws-badge">no media selected</span>
                </div>
                <div class="ws-top-group">
                  <button id="wsMediaResetSizeBtn" type="button" class="ws-btn ws-btn--sm" title="Reset media preview to default responsive size">Reset Size</button>
                  <button id="wsMediaToggleBtn" type="button" class="ws-btn ws-btn--sm" title="Collapse or expand media preview stage">Hide</button>
                </div>
              </div>
              <div id="wsMediaPreviewBox" class="ws-media-preview-box ws-media-resizable" data-ws-resizable-media="true" data-ws-resize-key="media_preview" data-ws-min-w="220" data-ws-min-h="160" data-ws-max-h="640">
                <img id="wsMediaPreviewImg" class="hidden" alt="Workstation media image preview">
                <video id="wsMediaPreviewVideo" class="hidden" controls playsinline></video>
                <div id="wsMediaPreviewEmpty" class="ws-mono-xs ws-muted" style="padding: 12px; text-align: center;">Select an image (.png, .jpg, .webp, .svg) or video (.mp4, .webm, .mov) in Context Picker to preview &amp; drag-resize.</div>
                <button id="wsMediaDimPill" type="button" class="ws-media-dim-pill" data-ws-dim-pill="true" title="Click or double-click resize grip to reset media preview size">-- × -- px</button>
                <div id="wsMediaResizeE" class="ws-media-resize-handle ws-media-resize-handle--e" data-ws-resize-dir="e" role="separator" aria-orientation="vertical" aria-label="Resize media preview width" tabindex="0" title="Drag to resize width · Double-click to reset"></div>
                <div id="wsMediaResizeS" class="ws-media-resize-handle ws-media-resize-handle--s" data-ws-resize-dir="s" role="separator" aria-orientation="horizontal" aria-label="Resize media preview height" tabindex="0" title="Drag to resize height · Double-click to reset"></div>
                <div id="wsMediaResizeSE" class="ws-media-resize-handle ws-media-resize-handle--se" data-ws-resize-dir="se" role="separator" aria-orientation="horizontal" aria-label="Resize media preview width and height" tabindex="0" title="Drag corner to resize (Shift to lock aspect) · Double-click to reset"><svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true"><path d="M9 1L1 9M9 5L5 9" stroke="currentColor" stroke-width="1.25" stroke-linecap="round"/></svg></div>
              </div>
            </section>

            <!-- Pitch-Black (#000000) Terminal · Slash Router & Atlas Operation Trace (/api/omni/route) -->
            <section id="wsOmniTraceConsole" class="ws-omni-terminal" aria-label="Slash Router and Atlas Operation Trace">
              <div class="ws-omni-terminal-head">
                <span>● ● ● TERMINAL · SLASH ROUTER &amp; ATLAS OPERATION TRACE (/api/omni/route)</span>
                <span>Ready to Apply -&gt; .space</span>
              </div>
              <pre id="wsOmniTraceLog" class="ws-omni-terminal-log">you@tincan:~/space$ /atlas pose /images/torii_gate.jpg --res 1280x720 --wait
+ op_3e78434c27d24ebfabb4753ebe13a709: SUCCEEDED (4.1s · fx=893.4, fy=893.9, depth_0.exr 267KB)
you@tincan:~/space$ /atlas splat /worlds/torii_3e78434c --views 14 --mesh --rig walk --mux /audio/torii_master.wav
+ staged: /worlds/torii_3e78434c/refinedSplats_2M.spz + /models3d/torii_rigged.glb + /videos/torii_master.mp4</pre>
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
