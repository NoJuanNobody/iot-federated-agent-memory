"""TinCan Mesh OS — Authored Performance Graph & Compute Router Window (`#win-perf`).

Exports ``render_perf_graph_window_html() -> str`` strictly in the Aeonik
Celadon & Ink design language (zero legacy palette utility classes, compatible
with ``expand_titlebars`` and ``apply_window_chrome``).
"""

from __future__ import annotations

import html as _html
from typing import List

from iot_federated_agent_memory.perf_graph_engine import (
    PERF_GRAPH_EDGES,
    PERF_GRAPH_NODES,
)

# Deterministic 2D coordinates for the 8-node System Performance DAG (viewBox 0 0 640 280)
_DAG_LAYOUT = {
    "zen-shell": (28, 108),
    "cmdk-grid": (182, 24),
    "vfs-store": (338, 24),
    "vfs-localhost-proxy": (490, 24),
    "in-app-browser": (490, 122),
    "node-studio": (182, 196),
    "ai-hub-gateway": (338, 196),
    "langgraph-router": (490, 206),
}


def _perf_graph_css() -> str:
    return """      <style id="perfGraphWindowCss">
        #win-perf {
          --pg-bg: #ecf1e6;
          --pg-card: #f4f8f0;
          --pg-paper: #ffffff;
          --pg-ink: #111111;
          --pg-muted: #4a4a4a;
          --pg-faint: #5c5c5c;
          --pg-pos: #107a47;
          --pg-pos-soft: rgba(16, 122, 71, 0.12);
          --pg-danger: #8a1c1c;
          --pg-danger-soft: rgba(138, 28, 28, 0.12);
          --pg-hair: 1px solid rgba(17, 17, 17, 0.14);
          --pg-hair-soft: 1px solid rgba(17, 17, 17, 0.08);
          --pg-sans: "Aeonik", "Inter", -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
          --pg-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
          width: min(1060px, 96vw);
          max-width: 100%;
        }
        #win-perf .pg-body {
          background: var(--pg-bg);
          color: var(--pg-ink);
          font-family: var(--pg-sans);
          display: flex;
          flex-direction: column;
          height: clamp(540px, 76vh, 860px);
          min-height: 400px;
          overflow: hidden;
        }
        #win-perf[data-resized="true"] .pg-body,
        #win-perf.maximized .pg-body,
        #win-perf.popout-fullscreen .pg-body {
          height: auto;
          flex: 1 1 auto;
          min-height: 260px;
        }
        #win-perf .pg-toolbar {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding: 8px 12px;
          background: var(--pg-card);
          border-bottom: var(--pg-hair);
          flex: 0 0 auto;
        }
        #win-perf .pg-group {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          gap: 6px;
        }
        #win-perf .pg-pill {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          padding: 4px 10px;
          border-radius: 9999px;
          border: var(--pg-hair);
          background: var(--pg-paper);
          color: var(--pg-ink);
          font-family: var(--pg-mono);
          font-size: 10px;
          font-weight: 700;
          letter-spacing: 0.02em;
        }
        #win-perf .pg-pill--local {
          border-color: var(--pg-pos);
          background: var(--pg-pos-soft);
          color: var(--pg-pos);
        }
        #win-perf .pg-pill--cloud {
          border-color: var(--pg-ink);
          background: var(--pg-paper);
          color: var(--pg-ink);
        }
        #win-perf .pg-dot {
          width: 7px;
          height: 7px;
          border-radius: 9999px;
          background: currentColor;
          display: inline-block;
        }
        #win-perf .pg-btn {
          font-family: var(--pg-mono);
          font-size: 10px;
          font-weight: 700;
          padding: 5px 10px;
          border-radius: 6px;
          border: var(--pg-hair);
          background: var(--pg-paper);
          color: var(--pg-ink);
          cursor: pointer;
          white-space: nowrap;
        }
        #win-perf .pg-btn:hover {
          background: var(--pg-ink);
          color: var(--pg-bg);
        }
        #win-perf .pg-btn--solid {
          background: var(--pg-ink);
          color: var(--pg-bg);
          border-color: var(--pg-ink);
        }
        #win-perf .pg-btn--solid:hover {
          opacity: 0.88;
        }
        #win-perf .pg-scroll {
          flex: 1 1 auto;
          min-height: 0;
          overflow: auto;
          padding: 12px;
          display: flex;
          flex-direction: column;
          gap: 12px;
        }
        #win-perf .pg-kpis {
          display: grid;
          grid-template-columns: repeat(6, minmax(110px, 1fr));
          gap: 8px;
        }
        @media (max-width: 820px) {
          #win-perf .pg-kpis {
            grid-template-columns: repeat(3, minmax(100px, 1fr));
          }
        }
        #win-perf .pg-kpi {
          background: var(--pg-card);
          border: var(--pg-hair);
          border-radius: 8px;
          padding: 8px 10px;
          display: flex;
          flex-direction: column;
          gap: 3px;
        }
        #win-perf .pg-kpi__label {
          font-family: var(--pg-mono);
          font-size: 9px;
          text-transform: uppercase;
          letter-spacing: 0.08em;
          color: var(--pg-faint);
          font-weight: 700;
        }
        #win-perf .pg-kpi__val {
          font-family: var(--pg-mono);
          font-size: 16px;
          font-weight: 700;
          color: var(--pg-ink);
          line-height: 1.15;
        }
        #win-perf .pg-kpi__sub {
          font-family: var(--pg-mono);
          font-size: 9px;
          color: var(--pg-muted);
        }
        #win-perf .pg-grid {
          display: grid;
          grid-template-columns: 1.35fr 1fr;
          gap: 12px;
          align-items: stretch;
        }
        @media (max-width: 900px) {
          #win-perf .pg-grid {
            grid-template-columns: 1fr;
          }
        }
        #win-perf .pg-panel {
          background: var(--pg-card);
          border: var(--pg-hair);
          border-radius: 10px;
          display: flex;
          flex-direction: column;
          overflow: hidden;
        }
        #win-perf .pg-panel__head {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding: 7px 10px;
          background: var(--pg-paper);
          border-bottom: var(--pg-hair-soft);
          font-family: var(--pg-mono);
          font-size: 10px;
          font-weight: 700;
          text-transform: uppercase;
          letter-spacing: 0.06em;
          color: var(--pg-ink);
        }
        #win-perf .pg-panel__meta {
          font-weight: 500;
          text-transform: none;
          letter-spacing: 0;
          color: var(--pg-muted);
        }
        #win-perf .pg-svg-wrap {
          padding: 8px;
          background: var(--pg-paper);
          flex: 1 1 auto;
          min-height: 230px;
          display: flex;
          align-items: center;
          justify-content: center;
        }
        #win-perf svg.pg-dag,
        #win-perf svg.pg-chart {
          width: 100%;
          height: auto;
          display: block;
        }
        #win-perf .pg-node-rect {
          fill: var(--pg-card);
          stroke: var(--pg-ink);
          stroke-width: 1.2;
          rx: 6;
          cursor: pointer;
          transition: fill 120ms ease, stroke 120ms ease;
        }
        #win-perf .pg-node-group.is-anomaly .pg-node-rect {
          fill: var(--pg-danger-soft);
          stroke: var(--pg-danger);
          stroke-width: 1.8;
        }
        #win-perf .pg-node-group.is-selected .pg-node-rect {
          stroke-width: 2.2;
        }
        #win-perf .pg-node-title {
          font-family: var(--pg-sans);
          font-size: 10px;
          font-weight: 700;
          fill: var(--pg-ink);
          pointer-events: none;
        }
        #win-perf .pg-node-metric {
          font-family: var(--pg-mono);
          font-size: 9px;
          fill: var(--pg-muted);
          pointer-events: none;
        }
        #win-perf .pg-node-group.is-anomaly .pg-node-metric {
          fill: var(--pg-danger);
          font-weight: 700;
        }
        #win-perf .pg-edge-line {
          stroke: rgba(17, 17, 17, 0.35);
          stroke-width: 1.4;
          stroke-dasharray: 4 3;
          fill: none;
          animation: pgDashFlow 2.6s linear infinite;
        }
        #win-perf .pg-edge-line.is-anomaly {
          stroke: var(--pg-danger);
          stroke-width: 2;
        }
        #win-perf .pg-edge-badge-bg {
          fill: var(--pg-paper);
          stroke: rgba(17, 17, 17, 0.18);
          stroke-width: 0.8;
          rx: 3;
        }
        #win-perf .pg-edge-badge-txt {
          font-family: var(--pg-mono);
          font-size: 8px;
          fill: var(--pg-muted);
          text-anchor: middle;
        }
        @keyframes pgDashFlow {
          from { stroke-dashoffset: 28; }
          to { stroke-dashoffset: 0; }
        }
        #win-perf .pg-inspector {
          padding: 7px 10px;
          border-top: var(--pg-hair-soft);
          background: var(--pg-card);
          font-family: var(--pg-mono);
          font-size: 10px;
          color: var(--pg-muted);
          display: flex;
          flex-wrap: wrap;
          justify-content: space-between;
          gap: 6px;
        }
        #win-perf .pg-anomalies {
          padding: 8px 10px;
          border-top: var(--pg-hair-soft);
          background: var(--pg-card);
          font-family: var(--pg-mono);
          font-size: 10px;
          display: flex;
          flex-direction: column;
          gap: 4px;
        }
        #win-perf .pg-anomaly-item {
          display: flex;
          justify-content: space-between;
          gap: 8px;
          padding: 4px 8px;
          border-radius: 5px;
          background: var(--pg-danger-soft);
          color: var(--pg-danger);
          border: 1px solid rgba(138, 28, 28, 0.28);
        }
        #win-perf .pg-status {
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding: 5px 12px;
          background: var(--pg-card);
          border-top: var(--pg-hair);
          font-family: var(--pg-mono);
          font-size: 10px;
          color: var(--pg-muted);
          flex: 0 0 auto;
        }
        /* Monochrome Dark Mode */
        html[data-theme="dark"] #win-perf,
        body.tc-dark #win-perf {
          --pg-bg: #0e0e0e;
          --pg-card: #151515;
          --pg-paper: #101010;
          --pg-ink: #f5f5f5;
          --pg-muted: #b0b0b0;
          --pg-faint: #8e8e8e;
          --pg-pos: #ffffff;
          --pg-pos-soft: rgba(255, 255, 255, 0.12);
          --pg-danger: #f5f5f5;
          --pg-danger-soft: rgba(255, 255, 255, 0.14);
          --pg-hair: 1px solid #2e2e2e;
          --pg-hair-soft: 1px solid #242424;
        }
        html[data-theme="dark"] #win-perf .pg-edge-line,
        body.tc-dark #win-perf .pg-edge-line {
          stroke: rgba(245, 245, 245, 0.45);
        }
      </style>"""


def _render_static_dag_svg() -> str:
    """Render initial SVG DAG markup containing all [data-perf-node] elements."""
    node_w = 128
    node_h = 46

    edge_parts: List[str] = []
    for edge in PERF_GRAPH_EDGES:
        src = edge["source"]
        dst = edge["target"]
        sx, sy = _DAG_LAYOUT.get(src, (40, 40))
        dx, dy = _DAG_LAYOUT.get(dst, (220, 40))
        x1 = sx + node_w / 2.0
        y1 = sy + node_h / 2.0
        x2 = dx + node_w / 2.0
        y2 = dy + node_h / 2.0
        mx = (x1 + x2) / 2.0
        my = (y1 + y2) / 2.0
        edge_id = _html.escape(f"{src}->{dst}", quote=True)
        edge_parts.append(
            f'<g data-perf-edge="{edge_id}">'
            f'<line class="pg-edge-line" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" />'
            f'<rect class="pg-edge-badge-bg" x="{mx - 20:.1f}" y="{my - 7:.1f}" width="40" height="14" />'
            f'<text class="pg-edge-badge-txt" x="{mx:.1f}" y="{my + 3:.1f}">0ms</text>'
            f"</g>"
        )

    node_parts: List[str] = []
    for node in PERF_GRAPH_NODES:
        nid = node["id"]
        nx, ny = _DAG_LAYOUT.get(nid, (24, 24))
        esc_id = _html.escape(nid, quote=True)
        esc_label = _html.escape(str(node["label"]))
        esc_layer = _html.escape(str(node["layer"]))
        budget = float(node["budget_ms"])
        node_parts.append(
            f'<g class="pg-node-group" data-perf-node="{esc_id}" transform="translate({nx},{ny})">'
            f'<rect class="pg-node-rect" width="{node_w}" height="{node_h}" />'
            f'<text class="pg-node-title" x="8" y="18">{esc_label}</text>'
            f'<text class="pg-node-metric" x="8" y="34" data-perf-metric="{esc_id}">'
            f'p95 0.0ms / {budget:.0f}ms · {esc_layer}</text>'
            f"</g>"
        )

    return (
        '<svg id="pgDagSvg" class="pg-dag" viewBox="0 0 640 276" role="img" '
        'aria-label="TinCan System Performance DAG">'
        f'<g id="pgDagEdges">{"".join(edge_parts)}</g>'
        f'<g id="pgDagNodes">{"".join(node_parts)}</g>'
        "</svg>"
    )


def _perf_graph_js() -> str:
    return r"""      <script id="perfGraphUiScript">
      (function () {
        if (typeof window === 'undefined' || typeof document === 'undefined') return;

        const el = (id) => document.getElementById(id);
        const state = {
          lastSnapshot: null,
          lastProfile: null,
          selectedNode: 'zen-shell',
          pollTimer: null,
          vitalsTimer: null,
          fpsFrames: 0,
          fpsWindowStart: (typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now(),
          currentFps: 60.0,
          lcpMs: null,
          clsVal: 0.0,
          inpMs: null,
          rttMs: null,
        };

        function fmtMs(v) {
          if (v === null || v === undefined || Number.isNaN(Number(v))) return '--';
          return Number(v).toFixed(1) + 'ms';
        }

        function setText(id, txt) {
          const node = el(id);
          if (node) node.textContent = String(txt);
        }

        function updateComputePill(profile) {
          if (!profile) return;
          state.lastProfile = profile;
          const pill = el('pgComputePill');
          const label = el('pgComputeLabel');
          const meta = el('pgComputeReason');
          const isLocal = profile.preferred_backend === 'local_ollama' || profile.preferred_backend === 'local_mlx';
          let text = 'Cloud OpenRouter';
          if (isLocal) {
            if (profile.accelerator === 'apple_silicon') text = 'Apple Silicon Local';
            else if (profile.accelerator === 'nvidia_cuda') text = 'NVIDIA CUDA Local';
            else text = 'Local Compute';
          }
          if (label) label.textContent = text;
          if (pill) {
            pill.classList.toggle('pg-pill--local', isLocal);
            pill.classList.toggle('pg-pill--cloud', !isLocal);
            pill.title = profile.reason || text;
          }
          if (meta) {
            const ramTxt = profile.ram_gb ? (Number(profile.ram_gb).toFixed(0) + ' GB RAM') : 'RAM n/a';
            meta.textContent = profile.accelerator + ' · ' + ramTxt + ' · ' + profile.preferred_backend;
          }
        }

        function renderSeriesChart(series) {
          const svg = el('pgSeriesSvg');
          if (!svg) return;
          const pts = Array.isArray(series) ? series.slice(-80) : [];
          const w = 420;
          const h = 180;
          const padL = 32;
          const padR = 10;
          const padT = 14;
          const padB = 22;
          const innerW = w - padL - padR;
          const innerH = h - padT - padB;

          const byNode = {};
          let maxLat = 50;
          pts.forEach((p) => {
            const nid = p.node_id || 'zen-shell';
            const lat = Number(p.latency_ms) || 0;
            if (lat > maxLat) maxLat = lat;
            if (!byNode[nid]) byNode[nid] = [];
            byNode[nid].push(lat);
          });
          maxLat = Math.ceil(maxLat / 10) * 10;

          const strokes = ['#111111', '#107a47', '#4a4a4a', '#8a1c1c', '#2c5234'];
          let html = '';
          [0, 0.5, 1].forEach((frac) => {
            const y = padT + innerH * (1 - frac);
            const val = Math.round(maxLat * frac);
            html += '<line x1="' + padL + '" y1="' + y.toFixed(1) + '" x2="' + (w - padR) + '" y2="' + y.toFixed(1) + '" stroke="rgba(17,17,17,0.12)" stroke-width="1" />';
            html += '<text x="' + (padL - 4) + '" y="' + (y + 3).toFixed(1) + '" text-anchor="end" font-family="JetBrains Mono, monospace" font-size="8" fill="#5c5c5c">' + val + '</text>';
          });

          const nodeIds = Object.keys(byNode).slice(0, 5);
          if (!nodeIds.length) {
            html += '<text x="' + (w / 2) + '" y="' + (h / 2) + '" text-anchor="middle" font-family="JetBrains Mono, monospace" font-size="10" fill="#5c5c5c">Awaiting live 60s telemetry samples...</text>';
          } else {
            nodeIds.forEach((nid, idx) => {
              const arr = byNode[nid];
              const step = arr.length > 1 ? innerW / (arr.length - 1) : innerW;
              const d = arr.map((v, i) => {
                const x = padL + i * step;
                const y = padT + innerH - (Math.min(v, maxLat) / maxLat) * innerH;
                return (i === 0 ? 'M' : 'L') + x.toFixed(1) + ',' + y.toFixed(1);
              }).join(' ');
              const color = strokes[idx % strokes.length];
              html += '<path d="' + d + '" fill="none" stroke="' + color + '" stroke-width="1.6" />';
            });
          }
          svg.innerHTML = html;
        }

        function renderSnapshot(snap) {
          if (!snap) return;
          state.lastSnapshot = snap;
          const vitals = snap.vitals || {};

          setText('pgKpiFps', vitals.fps !== null && vitals.fps !== undefined ? Number(vitals.fps).toFixed(0) : Number(state.currentFps).toFixed(0));
          setText('pgKpiLcp', fmtMs(vitals.lcp_ms !== null && vitals.lcp_ms !== undefined ? vitals.lcp_ms : state.lcpMs));
          setText('pgKpiCls', vitals.cls !== null && vitals.cls !== undefined ? Number(vitals.cls).toFixed(3) : Number(state.clsVal).toFixed(3));
          setText('pgKpiInp', fmtMs(vitals.inp_ms !== null && vitals.inp_ms !== undefined ? vitals.inp_ms : state.inpMs));
          setText('pgKpiHeap', vitals.heap_mb !== null && vitals.heap_mb !== undefined ? Number(vitals.heap_mb).toFixed(1) + ' MB' : '--');
          setText('pgKpiRtt', fmtMs(vitals.relay_rtt_ms !== null && vitals.relay_rtt_ms !== undefined ? vitals.relay_rtt_ms : state.rttMs));

          const nodes = Array.isArray(snap.nodes) ? snap.nodes : [];
          const byId = {};
          nodes.forEach((n) => {
            byId[n.id] = n;
            const grp = document.querySelector('#win-perf [data-perf-node="' + n.id + '"]');
            if (grp) {
              grp.classList.toggle('is-anomaly', n.status === 'anomaly');
              grp.classList.toggle('is-selected', n.id === state.selectedNode);
            }
            const metricEl = document.querySelector('#win-perf [data-perf-metric="' + n.id + '"]');
            if (metricEl) {
              metricEl.textContent = 'p95 ' + Number(n.p95_ms || 0).toFixed(1) + 'ms / ' + Number(n.budget_ms || 0).toFixed(0) + 'ms';
            }
          });

          const edges = Array.isArray(snap.edges) ? snap.edges : [];
          edges.forEach((e) => {
            const key = e.source + '->' + e.target;
            const eGrp = document.querySelector('#win-perf [data-perf-edge="' + key + '"]');
            if (!eGrp) return;
            const line = eGrp.querySelector('.pg-edge-line');
            const txt = eGrp.querySelector('.pg-edge-badge-txt');
            if (line) line.classList.toggle('is-anomaly', e.status === 'anomaly');
            if (txt) txt.textContent = Number(e.latency_ms || 0).toFixed(0) + 'ms';
          });

          const sel = byId[state.selectedNode] || nodes[0];
          if (sel) {
            setText(
              'pgInspectorText',
              sel.label + ' (' + sel.id + ') · samples=' + sel.samples +
              ' · p50=' + Number(sel.p50_ms || 0).toFixed(1) + 'ms' +
              ' · p95=' + Number(sel.p95_ms || 0).toFixed(1) + 'ms' +
              ' · budget=' + Number(sel.budget_ms || 0).toFixed(1) + 'ms' +
              ' · status=' + sel.status
            );
          }

          const anomalies = Array.isArray(snap.anomalies) ? snap.anomalies : [];
          const anomBox = el('pgAnomalyList');
          if (anomBox) {
            if (!anomalies.length) {
              anomBox.innerHTML = '<span>All ' + nodes.length + ' DAG nodes within latency budget.</span>';
            } else {
              anomBox.innerHTML = anomalies.map((a) => (
                '<div class="pg-anomaly-item"><span>' + a.label + ' (' + a.node_id + ')</span>' +
                '<span>p95 ' + Number(a.p95_ms || 0).toFixed(1) + 'ms &gt; ' + Number(a.budget_ms || 0).toFixed(0) + 'ms</span></div>'
              )).join('');
            }
          }

          renderSeriesChart(snap.series || []);
          setText('pgStatusNote', 'Updated ' + (snap.generated_at || 'now') + ' · ' + nodes.length + ' nodes · ' + anomalies.length + ' anomalies');
        }

        async function fetchSnapshot() {
          const t0 = (typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now();
          try {
            const resp = await fetch('/api/perf/snapshot', { cache: 'no-store' });
            const dt = ((typeof performance !== 'undefined' && performance.now) ? performance.now() : Date.now()) - t0;
            state.rttMs = Math.max(0, dt);
            if (!resp.ok) return;
            const snap = await resp.json();
            renderSnapshot(snap);
          } catch (_) {}
        }

        async function fetchComputeProfile() {
          try {
            const resp = await fetch('/api/compute/profile', { cache: 'no-store' });
            if (!resp.ok) return;
            const prof = await resp.json();
            updateComputePill(prof);
          } catch (_) {}
        }

        async function reportBrowserVitals() {
          const heapMb = (typeof performance !== 'undefined' && performance.memory && performance.memory.usedJSHeapSize)
            ? Number((performance.memory.usedJSHeapSize / (1024 * 1024)).toFixed(2))
            : null;
          const domNodes = document.getElementsByTagName('*').length;
          const payload = {
            node_id: 'zen-shell',
            latency_ms: state.currentFps > 0 ? Number((1000 / state.currentFps).toFixed(2)) : 16.7,
            fps: Number(state.currentFps.toFixed(1)),
            heap_mb: heapMb,
            lcp_ms: state.lcpMs,
            cls: Number(state.clsVal.toFixed(4)),
            inp_ms: state.inpMs,
            relay_rtt_ms: state.rttMs !== null ? Number(state.rttMs.toFixed(2)) : null,
            dom_nodes: domNodes,
          };
          try {
            await fetch('/api/perf/ingest', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify(payload),
            });
          } catch (_) {}
        }

        async function testComputeRoute() {
          setText('pgStatusNote', 'Running LangGraph compute route dry-run...');
          try {
            const resp = await fetch('/api/compute/route', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ prompt: 'telemetry-health-check', prefer_local: true, dry_run: true }),
            });
            if (!resp.ok) return;
            const out = await resp.json();
            if (out.profile) updateComputePill(out.profile);
            setText('pgStatusNote', 'Route dry-run ok -> ' + out.backend + ' (' + out.engine + ')');
            fetchSnapshot();
          } catch (_) {}
        }

        function exportTraceJson() {
          const payload = state.lastSnapshot || { nodes: [], edges: [], vitals: {}, series: [] };
          const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url;
          a.download = 'tincan-perf-trace.json';
          document.body.appendChild(a);
          a.click();
          document.body.removeChild(a);
          setTimeout(() => URL.revokeObjectURL(url), 1000);
        }

        function startObservers() {
          if (typeof requestAnimationFrame === 'function') {
            const tick = (now) => {
              state.fpsFrames += 1;
              const elapsed = now - state.fpsWindowStart;
              if (elapsed >= 1000) {
                state.currentFps = Math.min(120, (state.fpsFrames * 1000) / elapsed);
                state.fpsFrames = 0;
                state.fpsWindowStart = now;
              }
              requestAnimationFrame(tick);
            };
            requestAnimationFrame(tick);
          }

          if (typeof PerformanceObserver === 'function') {
            try {
              const lcpObs = new PerformanceObserver((list) => {
                const entries = list.getEntries();
                if (entries.length) {
                  state.lcpMs = Number(entries[entries.length - 1].startTime.toFixed(1));
                }
              });
              lcpObs.observe({ type: 'largest-contentful-paint', buffered: true });
            } catch (_) {}

            try {
              const clsObs = new PerformanceObserver((list) => {
                list.getEntries().forEach((entry) => {
                  if (!entry.hadRecentInput) state.clsVal += Number(entry.value || 0);
                });
              });
              clsObs.observe({ type: 'layout-shift', buffered: true });
            } catch (_) {}

            try {
              const inpObs = new PerformanceObserver((list) => {
                list.getEntries().forEach((entry) => {
                  if (typeof entry.duration === 'number') {
                    state.inpMs = Number(entry.duration.toFixed(1));
                  }
                });
              });
              inpObs.observe({ type: 'event', buffered: true });
            } catch (_) {}
          }
        }

        function init() {
          const refreshBtn = el('pgRefreshBtn');
          if (refreshBtn) refreshBtn.addEventListener('click', () => { fetchSnapshot(); fetchComputeProfile(); });

          const exportBtn = el('pgExportBtn');
          if (exportBtn) exportBtn.addEventListener('click', exportTraceJson);

          const routeBtn = el('pgTestRouteBtn');
          if (routeBtn) routeBtn.addEventListener('click', testComputeRoute);

          const dagSvg = el('pgDagSvg');
          if (dagSvg) {
            dagSvg.addEventListener('click', (ev) => {
              const grp = ev.target && ev.target.closest ? ev.target.closest('[data-perf-node]') : null;
              if (!grp) return;
              state.selectedNode = grp.getAttribute('data-perf-node') || 'zen-shell';
              if (state.lastSnapshot) renderSnapshot(state.lastSnapshot);
            });
          }

          startObservers();
          fetchComputeProfile();
          fetchSnapshot();

          if (!state.pollTimer) {
            state.pollTimer = setInterval(() => {
              const win = el('win-perf');
              if (win && !win.classList.contains('hidden')) {
                fetchSnapshot();
                fetchComputeProfile();
              }
            }, 3000);
          }
          if (!state.vitalsTimer) {
            state.vitalsTimer = setInterval(() => {
              const win = el('win-perf');
              if (win && !win.classList.contains('hidden')) {
                reportBrowserVitals();
              }
            }, 5000);
          }
        }

        window.TinCanPerfGraph = {
          version: 1,
          refresh: () => { fetchSnapshot(); fetchComputeProfile(); },
          exportTrace: exportTraceJson,
          testRoute: testComputeRoute,
        };

        if (document.readyState === 'loading') {
          document.addEventListener('DOMContentLoaded', init);
        } else {
          init();
        }
      })();
      </script>"""


def render_perf_graph_window_html() -> str:
    """Render the complete ``#win-perf`` Aeonik Celadon Performance Graph window."""
    css_block = _perf_graph_css()
    dag_svg = _render_static_dag_svg()
    js_block = _perf_graph_js()

    return f"""<section id="win-perf" class="mesh-window w-[1060px] max-w-full hidden" data-zen-window="true" data-window-id="win-perf" style="top: 68px; left: 88px; z-index: 40;">
      <!--TC_TITLEBAR {{"id": "win-perf", "title": "Performance Graph", "badge": "TELEMETRY · LANGGRAPH"}}-->
{css_block}
      <div class="window-body pg-body aeonik-scope" data-perf-graph-root="true">
        <div class="pg-toolbar">
          <div class="pg-group">
            <span id="pgComputePill" class="pg-pill pg-pill--cloud" title="Hardware-Aware Compute Route">
              <span class="pg-dot" aria-hidden="true"></span>
              <span id="pgComputeLabel">Cloud OpenRouter</span>
            </span>
            <span id="pgComputeReason" class="pg-panel__meta">Probing local accelerator &amp; Ollama...</span>
          </div>
          <div class="pg-group">
            <button id="pgTestRouteBtn" type="button" class="pg-btn">Test Route</button>
            <button id="pgRefreshBtn" type="button" class="pg-btn">Refresh Snapshot</button>
            <button id="pgExportBtn" type="button" class="pg-btn pg-btn--solid">Export Trace JSON</button>
          </div>
        </div>

        <div class="pg-scroll">
          <div class="pg-kpis" aria-label="Core Web Vitals and Runtime KPIs">
            <div class="pg-kpi">
              <span class="pg-kpi__label">FPS</span>
              <span id="pgKpiFps" class="pg-kpi__val">60</span>
              <span class="pg-kpi__sub">target 60fps</span>
            </div>
            <div class="pg-kpi">
              <span class="pg-kpi__label">LCP</span>
              <span id="pgKpiLcp" class="pg-kpi__val">--</span>
              <span class="pg-kpi__sub">budget &lt;2500ms</span>
            </div>
            <div class="pg-kpi">
              <span class="pg-kpi__label">CLS</span>
              <span id="pgKpiCls" class="pg-kpi__val">0.000</span>
              <span class="pg-kpi__sub">budget &lt;0.10</span>
            </div>
            <div class="pg-kpi">
              <span class="pg-kpi__label">INP</span>
              <span id="pgKpiInp" class="pg-kpi__val">--</span>
              <span class="pg-kpi__sub">budget &lt;200ms</span>
            </div>
            <div class="pg-kpi">
              <span class="pg-kpi__label">JS Heap</span>
              <span id="pgKpiHeap" class="pg-kpi__val">--</span>
              <span class="pg-kpi__sub">live V8 heap</span>
            </div>
            <div class="pg-kpi">
              <span class="pg-kpi__label">Relay RTT</span>
              <span id="pgKpiRtt" class="pg-kpi__val">--</span>
              <span class="pg-kpi__sub">/api/perf round-trip</span>
            </div>
          </div>

          <div class="pg-grid">
            <div class="pg-panel">
              <div class="pg-panel__head">
                <span>System Performance DAG</span>
                <span class="pg-panel__meta">8 instrumented subsystems · click node to inspect</span>
              </div>
              <div class="pg-svg-wrap">
                {dag_svg}
              </div>
              <div class="pg-inspector">
                <span id="pgInspectorText">Select a DAG node to inspect P50/P95 latency &amp; budget.</span>
              </div>
            </div>

            <div class="pg-panel">
              <div class="pg-panel__head">
                <span>60s Latency Time-Series</span>
                <span class="pg-panel__meta">multi-series rolling window</span>
              </div>
              <div class="pg-svg-wrap">
                <svg id="pgSeriesSvg" class="pg-chart" viewBox="0 0 420 180" role="img" aria-label="60s multi-series latency chart"></svg>
              </div>
              <div id="pgAnomalyList" class="pg-anomalies">
                <span>All 8 DAG nodes within latency budget.</span>
              </div>
            </div>
          </div>
        </div>

        <div class="pg-status">
          <span id="pgStatusNote">Ready · Polling /api/perf/snapshot &amp; /api/compute/profile</span>
          <span>Aeonik Celadon Telemetry · Hardware-Aware LangGraph Router</span>
        </div>
      </div>
{js_block}
    </section>"""


__all__ = ["render_perf_graph_window_html"]
