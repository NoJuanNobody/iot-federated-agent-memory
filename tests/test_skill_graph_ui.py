"""Unit, static audit, Window Chrome, and Node.js behavioral tests for #win-sgl (M3)."""

from __future__ import annotations

from collections import Counter
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Tuple

WORKTREE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if WORKTREE_DIR not in sys.path:
    sys.path.insert(0, WORKTREE_DIR)

from iot_federated_agent_memory.skill_graph_engine import DEFAULT_SGL_GRAPH  # noqa: E402
from iot_federated_agent_memory.skill_graph_ui import (  # noqa: E402
    AEONIK_SGL_PALETTE,
    render_sgl_html,
    render_sgl_script,
    render_sgl_styles,
    render_sgl_window_html,
)
from iot_federated_agent_memory.window_chrome import (  # noqa: E402
    apply_window_chrome,
    celadonize_classes,
    expand_titlebars,
    legacy_palette_classes,
)

BANNED_LEGACY_NEON_HEXES = (
    "#10b981",
    "#34d399",
    "#030605",
    "#070b09",
    "#0d1310",
    "#22d3ee",
    "#06b6d4",
    "#0f172a",
    "#1e293b",
    "#334155",
)

DARK_SURFACE_HEXES = (
    "#0e0e0e",
    "#151515",
    "#1a1a1a",
    "#080808",
    "#121212",
    "#2e2e2e",
)

FORBIDDEN_UTILITY_PREFIXES = (
    "bg-slate-",
    "text-slate-",
    "border-slate-",
    "bg-zinc-",
    "text-zinc-",
    "border-zinc-",
    "bg-cyan-",
    "text-cyan-",
    "border-cyan-",
    "bg-purple-",
    "text-purple-",
    "border-purple-",
    "bg-pink-",
    "text-pink-",
    "border-pink-",
    "bg-emerald-",
    "text-emerald-",
    "border-emerald-",
    "bg-indigo-",
    "text-indigo-",
    "border-indigo-",
    "bg-blue-",
    "text-blue-",
    "border-blue-",
    "bg-gradient-to-",
)

REQUIRED_SGL_DOM_IDS = (
    "win-sgl",
    "sglGraphTitle",
    "sglGraphSelect",
    "sglMerklePill",
    "sglMerkleDot",
    "sglMerklePillText",
    "sglPlanBtn",
    "sglRunBtn",
    "sglLeftRail",
    "sglPaletteCard",
    "sglSkillSearch",
    "sglSkillList",
    "sglAddVerifyBtn",
    "sglAddRepairBtn",
    "sglAddHitlBtn",
    "sglAddFanInBtn",
    "sglOpenImportBtn",
    "sglBlastCard",
    "sglBlastDirty",
    "sglBlastCache",
    "sglBlastSpend",
    "sglBlastCap",
    "sglBudgetBarFill",
    "sglCenterPane",
    "sglTelemetryStrip",
    "sglSchemaTag",
    "sglMerkleRootTag",
    "sglLoopGuardPill",
    "sglErrorBanner",
    "sglCanvasWrap",
    "sglViewport",
    "sglEdgesSvg",
    "sglEdgeDefs",
    "edges-halo",
    "edges-idle",
    "edges-active",
    "edges-hit",
    "edges-labels",
    "edges-waypoints",
    "sglNodesLayer",
    "sglPortalsLayer",
    "sglZoomOutBtn",
    "sglZoomFitBtn",
    "sglZoomInBtn",
    "sglEdgeLegend",
    "sglCommandIsland",
    "sglCommandInput",
    "sglCmdPlanBtn",
    "sglCmdRunBtn",
    "sglInspector",
    "sglInspectorCloseBtn",
    "sglInspTitle",
    "sglInspSubtitle",
    "sglInspMerkleCard",
    "sglInspSig",
    "sglInspCrdt",
    "sglInspAuditCard",
    "sglInspTrust",
    "sglInspFlags",
    "sglInspShellGate",
    "sglInspEdgeIr",
    "sglInspHitlCard",
    "sglInspHitlChannel",
    "sglHitlApproveBtn",
    "sglHitlAbortBtn",
    "sglInspSavingsCard",
    "sglInspSavingsVal",
    "sglImportModal",
    "sglImportModalTitle",
    "sglImportCloseBtn",
    "sglImportName",
    "sglImportContent",
    "sglImportSig",
    "sglImportError",
    "sglImportCancelBtn",
    "sglImportSubmitBtn",
)


def _strip_css_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)


def _parse_css_rules(css_text: str) -> List[Tuple[str, str]]:
    clean = _strip_css_comments(css_text)
    rules: List[Tuple[str, str]] = []

    def _walk(src: str) -> None:
        i = 0
        n = len(src)
        while i < n:
            brace = src.find("{", i)
            if brace == -1:
                break
            header = src[i:brace].strip()
            depth = 1
            j = brace + 1
            while j < n and depth > 0:
                ch = src[j]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                j += 1
            body = src[brace + 1 : j - 1]
            if header.startswith("@keyframes") or header.startswith("@-webkit-keyframes"):
                pass
            elif header.startswith("@media") or header.startswith("@supports"):
                _walk(body)
            elif header:
                rules.append((header, body))
            i = j

    _walk(clean)
    return rules


def _run_node(js_code: str) -> Dict[str, Any]:
    node_bin = shutil.which("node")
    assert node_bin, "Node.js binary is required for skill_graph_ui JS verification"
    proc = subprocess.run([node_bin, "-e", js_code], capture_output=True, text=True, timeout=20)
    assert proc.returncode == 0, (
        f"Node behavioral run failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    lines = [line for line in proc.stdout.strip().splitlines() if line.strip()]
    assert lines, f"Expected JSON output on stdout, got empty stdout (stderr={proc.stderr})"
    return json.loads(lines[-1])


def _build_sgl_harness(
    extra_js: str,
    fetch_handler_js: str = "",
    html_collection_children: bool = False,
) -> str:
    script_src = render_sgl_script()
    ids_json = json.dumps(list(REQUIRED_SGL_DOM_IDS))
    default_fetch = fetch_handler_js or """
    async function fetch(url, opts) {
      return { ok: false, status: 404, json: async () => ({ ok: false }) };
    }
    """
    html_coll_flag = "true" if html_collection_children else "false"
    return f"""
    const __timers = {{ timeouts: [] }};
    const __USE_HTML_COLLECTION = {html_coll_flag};
    function setTimeout(fn, ms) {{
      const rec = {{ fn, ms, cleared: false }};
      __timers.timeouts.push(rec);
      return rec;
    }}
    function clearTimeout(rec) {{
      if (rec) rec.cleared = true;
    }}

    function makeClassList(el) {{
      const set = new Set();
      return {{
        add: (...cls) => cls.forEach(c => c && set.add(c)),
        remove: (...cls) => cls.forEach(c => set.delete(c)),
        toggle: (c, force) => {{
          if (force === true) {{ set.add(c); return true; }}
          if (force === false) {{ set.delete(c); return false; }}
          if (set.has(c)) {{ set.delete(c); return false; }}
          set.add(c);
          return true;
        }},
        contains: (c) => set.has(c),
        toString: () => Array.from(set).join(' '),
        _set: set,
      }};
    }}

    function makeHtmlCollection(backing) {{
      const target = {{
        item: (idx) => (idx >= 0 && idx < backing.length ? backing[idx] : null),
      }};
      return new Proxy(target, {{
        get(obj, prop) {{
          if (prop === 'length') return backing.length;
          if (prop === 'item') return obj.item;
          if (prop === Symbol.iterator) return () => backing[Symbol.iterator]();
          if (typeof prop === 'string' && /^\\d+$/.test(prop)) return backing[Number(prop)];
          return undefined;
        }},
        has(obj, prop) {{
          if (prop === 'length' || prop === 'item') return true;
          if (typeof prop === 'string' && /^\\d+$/.test(prop)) return Number(prop) < backing.length;
          return false;
        }},
      }});
    }}

    const __elementsById = new Map();
    function makeEl(id, tagName) {{
      const listeners = new Map();
      const childBacking = [];
      const el = {{
        id: id || '',
        tagName: (tagName || 'div').toUpperCase(),
        attributes: {{}},
        dataset: {{}},
        style: {{}},
        children: __USE_HTML_COLLECTION ? makeHtmlCollection(childBacking) : childBacking,
        value: '',
        textContent: '',
        disabled: false,
        selected: false,
        _innerHTML: '',
        classList: null,
        set className(v) {{
          this.classList._set.clear();
          String(v || '').split(/\\s+/).filter(Boolean).forEach(c => this.classList._set.add(c));
        }},
        get className() {{
          return Array.from(this.classList._set).join(' ');
        }},
        set innerHTML(v) {{
          this._innerHTML = String(v || '');
          if (v === '') childBacking.length = 0;
        }},
        get innerHTML() {{
          return this._innerHTML;
        }},
        setAttribute(k, v) {{
          this.attributes[k] = String(v);
          if (k === 'class') this.className = v;
          if (k === 'id') {{
            this.id = String(v);
            __elementsById.set(this.id, this);
          }}
          if (k.startsWith('data-')) {{
            const camel = k.slice(5).replace(/-([a-z])/g, (_, c) => c.toUpperCase());
            this.dataset[camel] = String(v);
          }}
        }},
        getAttribute(k) {{
          if (k === 'class') return this.className;
          return k in this.attributes ? this.attributes[k] : null;
        }},
        appendChild(child) {{
          if (child) {{
            child.parentNode = this;
            childBacking.push(child);
          }}
          return child;
        }},
        removeChild(child) {{
          const idx = childBacking.indexOf(child);
          if (idx !== -1) {{
            childBacking.splice(idx, 1);
            if (child) child.parentNode = null;
          }}
          return child;
        }},
        remove() {{
          if (this.parentNode && typeof this.parentNode.removeChild === 'function') {{
            this.parentNode.removeChild(this);
          }}
        }},
        addEventListener(type, fn) {{
          if (!listeners.has(type)) listeners.set(type, []);
          listeners.get(type).push(fn);
        }},
        dispatchEvent(ev) {{
          ev.target = ev.target || this;
          let stopped = false;
          if (!ev.stopPropagation) {{
            ev.stopPropagation = () => {{ stopped = true; }};
          }} else {{
            const origStop = ev.stopPropagation.bind(ev);
            ev.stopPropagation = () => {{ stopped = true; origStop(); }};
          }}
          let cur = this;
          while (cur && !stopped) {{
            const cListeners = cur._listeners && cur._listeners.get(ev.type);
            if (cListeners) {{
              for (const fn of cListeners) fn(ev);
            }}
            cur = cur.parentNode || null;
          }}
        }},
        _listeners: listeners,
        closest(selector) {{
          let cur = this;
          while (cur) {{
            if (selector === '[data-sgl-action]' && cur.dataset && cur.dataset.sglAction) return cur;
            if (selector.includes('button') && ['BUTTON', 'INPUT', 'SELECT', 'TEXTAREA', 'A'].includes(cur.tagName)) return cur;
            cur = cur.parentNode || null;
          }}
          return null;
        }},
        getBoundingClientRect() {{
          return {{ left: 0, top: 0, width: 800, height: 600 }};
        }},
      }};
      el.classList = makeClassList(el);
      if (id) __elementsById.set(id, el);
      return el;
    }}

    for (const domId of {ids_json}) {{
      makeEl(domId, domId.includes('Btn') ? 'button' : 'div');
    }}
    __elementsById.get('sglCmdPlanBtn').setAttribute('data-sgl-action', 'cmd-plan');
    __elementsById.get('sglCmdRunBtn').setAttribute('data-sgl-action', 'cmd-run');
    __elementsById.get('sglPlanBtn').setAttribute('data-sgl-action', 'plan');
    __elementsById.get('sglRunBtn').setAttribute('data-sgl-action', 'run');
    __elementsById.get('sglZoomInBtn').setAttribute('data-sgl-action', 'zoom-in');
    __elementsById.get('sglZoomOutBtn').setAttribute('data-sgl-action', 'zoom-out');
    __elementsById.get('sglZoomFitBtn').setAttribute('data-sgl-action', 'zoom-fit');
    __elementsById.get('sglCommandInput').value = '/loop run loop:talk-feature-ship --budget 25 --hitl #architecture';

    const __docListeners = new Map();
    const document = {{
      getElementById: (id) => __elementsById.get(id) || null,
      createElement: (tag) => makeEl('', tag),
      createElementNS: (_ns, tag) => makeEl('', tag),
      addEventListener: (type, fn) => {{
        if (!__docListeners.has(type)) __docListeners.set(type, []);
        __docListeners.get(type).push(fn);
      }},
      dispatchEvent: (ev) => {{
        const list = __docListeners.get(ev.type) || [];
        for (const fn of list) fn(ev);
      }},
    }};

    const __winListeners = new Map();
    const window = {{
      addEventListener: (type, fn) => {{
        if (!__winListeners.has(type)) __winListeners.set(type, []);
        __winListeners.get(type).push(fn);
      }},
      dispatchEvent: (ev) => {{
        const list = __winListeners.get(ev.type) || [];
        for (const fn of list) fn(ev);
      }},
    }};

    {default_fetch}

    {script_src}

    (async () => {{
      {extra_js}
    }})().catch(err => {{
      console.error(err && err.stack ? err.stack : String(err));
      process.exit(1);
    }});
    """


def test_sgl_exports_no_wrapper_tags_and_valid_js_syntax() -> None:
    styles = render_sgl_styles()
    win_html = render_sgl_window_html()
    script = render_sgl_script()
    full_html = render_sgl_html()

    assert isinstance(styles, str) and len(styles) > 500
    assert isinstance(win_html, str) and len(win_html) > 500
    assert isinstance(script, str) and len(script) > 1000
    assert isinstance(full_html, str) and len(full_html) > 2000

    assert "<style" not in styles.lower() and "</style" not in styles.lower()
    assert "<script" not in script.lower() and "</script" not in script.lower()

    assert AEONIK_SGL_PALETTE["bg"] == "#ecf1e6"
    assert AEONIK_SGL_PALETTE["card"] == "#f4f8f0"
    assert AEONIK_SGL_PALETTE["paper"] == "#ffffff"
    assert AEONIK_SGL_PALETTE["ink"] == "#111111"
    assert AEONIK_SGL_PALETTE["green"] == "#16a34a"
    assert AEONIK_SGL_PALETTE["amber"] == "#d97706"

    node_bin = shutil.which("node")
    assert node_bin, "node binary required to syntax-check render_sgl_script()"
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tmp:
        tmp.write(script)
        tmp_path = tmp.name
    try:
        proc = subprocess.run([node_bin, "--check", tmp_path], capture_output=True, text=True)
        assert proc.returncode == 0, f"node --check failed:\n{proc.stderr}"
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def test_window_chrome_integration_titlebar_and_unique_dom_ids() -> None:
    win_html = render_sgl_window_html()

    # data-zen-window="true" within 150 chars of id="win-sgl"
    win_idx = win_html.find('id="win-sgl"')
    assert win_idx != -1
    snippet = win_html[win_idx : win_idx + 150]
    assert 'data-zen-window="true"' in snippet
    assert 'data-window-id="win-sgl"' in snippet
    assert "tc-sgl-host" in snippet

    # Single-line <!--TC_TITLEBAR {...}--> without subtitle
    m = re.search(r"<!--TC_TITLEBAR (\{.*?\})-->", win_html)
    assert m, "Single-line <!--TC_TITLEBAR {...}--> placeholder missing"
    spec = json.loads(m.group(1))
    assert spec["id"] == "win-sgl"
    assert spec["title"] == "TinCan Skill Graph Loop"
    assert spec["badge"] == "tincan.sgl/v1"
    assert "subtitle" not in spec

    expanded = expand_titlebars(win_html)
    assert "<!--TC_TITLEBAR" not in expanded
    assert 'data-tc-titlebar="win-sgl"' in expanded
    assert celadonize_classes(expanded) == expanded

    for dom_id in REQUIRED_SGL_DOM_IDS:
        assert f'id="{dom_id}"' in win_html, f"Missing required DOM id={dom_id!r}"

    found_ids = re.findall(r'(?<![\w-])id="([^"]+)"', win_html)
    counts = Counter(found_ids)
    dupes = [k for k, v in counts.items() if v != 1]
    assert dupes == [], f"Duplicate DOM IDs inside #win-sgl: {dupes}"

    standalone = render_sgl_html()
    assert 'id="tc-celadon"' in standalone
    assert 'data-tc-theme-toggle="1"' in standalone
    assert "openWindowInstance('win-sgl')" in standalone
    assert apply_window_chrome(standalone) == standalone


def test_strict_aeonik_css_scoping_dark_mode_and_xss_safety() -> None:
    styles = render_sgl_styles()
    win_html = render_sgl_window_html()
    script = render_sgl_script()
    expanded = expand_titlebars(win_html)

    for token in (
        "#ecf1e6",
        "#f4f8f0",
        "#ffffff",
        "#111111",
        "#525252",
        "#737373",
        "#16a34a",
        "#d97706",
        "#b45309",
        "#fffbeb",
        "Inter",
        "JetBrains Mono",
        "overflow: hidden !important",
        "padding: 0 !important",
    ):
        assert token in styles, f"Missing required Aeonik token/rule in styles: {token}"

    # Zero legacy palette classes or forbidden utility prefixes anywhere
    assert legacy_palette_classes(styles) == []
    assert legacy_palette_classes(win_html) == []
    assert legacy_palette_classes(script) == []
    assert legacy_palette_classes(expanded) == []

    combined = f"{styles}\n{win_html}\n{script}"
    combined_low = combined.lower()
    for banned in BANNED_LEGACY_NEON_HEXES:
        assert banned not in combined_low, f"Banned legacy neon hex leaked: {banned}"
    for prefix in FORBIDDEN_UTILITY_PREFIXES:
        assert prefix not in combined, f"Forbidden utility prefix leaked: {prefix}"

    # Zero dynamic onclick interpolation
    dynamic_onclicks = re.findall(r'onclick="[^"]*\$\{[^"]*\}[^"]*"', script)
    assert dynamic_onclicks == [], f"Unsafe dynamic onclick found: {dynamic_onclicks}"

    # Parse every CSS rule: strict #win-sgl scoping + light/dark rule separation
    rules = _parse_css_rules(styles)
    assert len(rules) >= 40
    light_rules: List[Tuple[str, str]] = []
    dark_rules: List[Tuple[str, str]] = []
    for sel_group, body in rules:
        selectors = [s.strip() for s in sel_group.split(",") if s.strip()]
        assert selectors
        for sel in selectors:
            assert "#win-sgl" in sel, f"CSS selector not scoped to #win-sgl: {sel!r}"
        if any(('html[data-theme="dark"]' in s or "body.tc-dark" in s) for s in selectors):
            for sel in selectors:
                assert sel.startswith('html[data-theme="dark"]') or sel.startswith("body.tc-dark"), (
                    f"Mixed light/dark selector in dark rule: {sel!r}"
                )
            dark_rules.append((sel_group, body))
        else:
            light_rules.append((sel_group, body))

    assert len(light_rules) >= 35
    assert len(dark_rules) >= 6

    for sel_group, body in light_rules:
        body_low = body.lower()
        for dark_hex in DARK_SURFACE_HEXES:
            assert dark_hex not in body_low, (
                f"Dark surface hex {dark_hex} leaked into light rule {sel_group!r}"
            )

    dark_joined = "\n".join(f"{s} {{ {b} }}" for s, b in dark_rules).lower()
    assert 'html[data-theme="dark"]' in dark_joined
    assert "body.tc-dark" in dark_joined
    for token in ("#000000", "#080808", "#0e0e0e", "#151515", "#1a1a1a", "#2e2e2e", "#f5f5f5", "#ffffff"):
        assert token in dark_joined, f"Missing dark token {token} in dark rules"


def test_build_rounded_orthogonal_path_and_edge_cases_in_node() -> None:
    res = _run_node(
        _build_sgl_harness(
            """
            const fn = window.buildRoundedOrthogonalPath;
            const empty = fn([], 12);
            const single = fn([{x: 10, y: 20}], 12);
            const straight = fn([{x: 0, y: 0}, {x: 120, y: 0}], 12);
            const lbend = fn([{x: 0, y: 0}, {x: 100, y: 0}, {x: 100, y: 80}], 12);
            const zbend = fn([[0, 0], [60, 0], [60, 80], [140, 80]], 12);
            const collinear = fn([{x: 0, y: 0}, {x: 40, y: 0}, {x: 100, y: 0}], 12);
            const clamped = fn([{x: 0, y: 0}, {x: 10, y: 0}, {x: 10, y: 10}], 12);
            console.log(JSON.stringify({ empty, single, straight, lbend, zbend, collinear, clamped }));
            """
        )
    )
    assert res["empty"] == ""
    assert res["single"] == ""
    assert res["straight"] == "M 0 0 L 120 0"
    assert res["lbend"] == "M 0 0 L 88 0 Q 100 0 100 12 L 100 80"
    assert res["zbend"] == "M 0 0 L 48 0 Q 60 0 60 12 L 60 68 Q 60 80 72 80 L 140 80"
    assert res["collinear"] == "M 0 0 L 100 0"
    assert res["clamped"] == "M 0 0 L 5 0 Q 10 0 10 5 L 10 10"


def test_five_layer_svg_stack_waypoints_focus_ghost_and_portals_in_node() -> None:
    res = _run_node(
        _build_sgl_harness(
            """
            const haloG = document.getElementById('edges-halo');
            const idleG = document.getElementById('edges-idle');
            const activeG = document.getElementById('edges-active');
            const hitG = document.getElementById('edges-hit');
            const labelsG = document.getElementById('edges-labels');
            const portalsLayer = document.getElementById('sglPortalsLayer');
            const nodesLayer = document.getElementById('sglNodesLayer');

            const initialCounts = {
              halo: haloG.children.length,
              idle: idleG.children.length,
              active: activeG.children.length,
              hit: hitG.children.length,
              labels: labelsG.children.length,
              portals: portalsLayer.children.length,
            };
            const haloWidth = haloG.children[0].getAttribute('stroke-width');
            const hitWidth = hitG.children[0].getAttribute('stroke-width');
            const idleKinds = idleG.children.map(c => c.getAttribute('data-edge-kind'));
            const idleEdgeIds = idleG.children.map(c => c.getAttribute('data-edge-id'));
            const labelTexts = labelsG.children.map(g => g.children[1].textContent);

            // Activate a single edge via runResult and verify #edges-active renders ONLY active edges
            window.TinCanSGL.state.runResult.edge_states = {
              e_lint_to_repair: { status: 'ACTIVE' }
            };
            window.TinCanSGL.renderEdges();
            const activeOnlyIds = activeG.children.map(c => c.getAttribute('data-edge-id'));

            // Double-click hit target on e_lint_to_human to insert 24px-snapped waypoint
            const hitTarget = hitG.children.find(c => c.getAttribute('data-edge-id') === 'e_lint_to_human');
            hitTarget.dispatchEvent({ type: 'dblclick', clientX: 305, clientY: 205 });
            const wpEdge = window.TinCanSGL.state.graph.edges.find(e => e.id === 'e_lint_to_human');
            const insertedWp = wpEdge.routing.waypoints[0];

            // Focus-and-Ghost hover on 'design' (with an unrelated sibling node/edge to verify ghosting)
            window.TinCanSGL.state.graph.nodes.push({
              id: 'docs_sidecar',
              kind: 'authored',
              title: 'docs_sidecar',
              subtitle: 'unrelated branch',
              ui: { x: 24, y: 264, width: 180, height: 96 }
            });
            window.TinCanSGL.state.graph.edges.push({
              id: 'e_sidecar_to_human',
              from: { node: 'docs_sidecar', port: 'out' },
              to: { node: 'human_signoff', port: 'in' },
              kind: 'data',
              routing: { mode: 'smoothstep', radius: 12, corridor: 'inline', lane: 0, waypoints: [] },
              program: {},
              label: null
            });
            window.TinCanSGL.renderAll();

            // Hovering 'lint_design' treats 'spec' as upstream, 'implement' as downstream, and 'docs_sidecar' as unrelated ghost
            window.TinCanSGL.hoverNode('design');
            const specNode = nodesLayer.children.find(c => c.dataset.nodeId === 'spec');
            const implNode = nodesLayer.children.find(c => c.dataset.nodeId === 'implement');
            const humanNode = nodesLayer.children.find(c => c.dataset.nodeId === 'human_signoff');
            const sidecarNode = nodesLayer.children.find(c => c.dataset.nodeId === 'docs_sidecar');
            const upEdgeEl = idleG.children.find(c => c.getAttribute('data-edge-id') === 'e_spec_to_design');
            const downEdgeEl = idleG.children.find(c => c.getAttribute('data-edge-id') === 'e_design_to_lint');
            const unrelatedEdgeEl = idleG.children.find(c => c.getAttribute('data-edge-id') === 'e_sidecar_to_human');
            const hoverSnap = {
              specProv: specNode.classList.contains('sgl-is-provenance'),
              implBlast: implNode.classList.contains('sgl-is-blast'),
              humanBlast: humanNode.classList.contains('sgl-is-blast'),
              sidecarGhost: sidecarNode.classList.contains('sgl-is-ghosted'),
              upEdgeProv: upEdgeEl.classList.contains('sgl-is-provenance'),
              downEdgeBlast: downEdgeEl.classList.contains('sgl-is-blast'),
              unrelatedGhost: unrelatedEdgeEl.classList.contains('sgl-is-ghosted'),
            };
            window.TinCanSGL.clearHover();
            const clearedGhost = unrelatedEdgeEl.classList.contains('sgl-is-ghosted');

            // Portal jump click from emit pill -> selects 'implement'
            const emitPill = portalsLayer.children[0];
            const emitText = emitPill.innerHTML;
            emitPill.dispatchEvent({ type: 'click' });
            const portalSelected = window.TinCanSGL.state.selectedNodeId;
            const inspTitle = document.getElementById('sglInspTitle').textContent;

            console.log(JSON.stringify({
              initialCounts,
              haloWidth,
              hitWidth,
              idleKinds,
              idleEdgeIds,
              labelTexts,
              activeOnlyIds,
              insertedWp,
              hoverSnap,
              clearedGhost,
              emitText,
              portalSelected,
              inspTitle,
            }));
            """
        )
    )
    assert res["initialCounts"] == {
        "halo": 6,
        "idle": 6,
        "active": 0,
        "hit": 6,
        "labels": 4,
        "portals": 2,
    }
    assert res["haloWidth"] == "6"
    assert res["hitWidth"] == "14"
    assert "e_spec_to_implement" not in res["idleEdgeIds"]
    assert set(res["idleKinds"]) == {"cache", "data", "repair", "hitl"}
    assert "on_pass OK" in res["labelTexts"]
    assert "on_fail · 1/3" in res["labelTexts"]
    assert "CACHE $0" in res["labelTexts"]
    assert "HITL PAUSED" in res["labelTexts"]

    assert res["activeOnlyIds"] == ["e_lint_to_repair"]
    assert res["insertedWp"]["x"] % 24 == 0
    assert res["insertedWp"]["y"] % 24 == 0
    assert res["insertedWp"] == {"x": 312, "y": 216}

    assert res["hoverSnap"]["specProv"] is True
    assert res["hoverSnap"]["implBlast"] is True
    assert res["hoverSnap"]["humanBlast"] is True
    assert res["hoverSnap"]["sidecarGhost"] is True
    assert res["hoverSnap"]["upEdgeProv"] is True
    assert res["hoverSnap"]["downEdgeBlast"] is True
    assert res["hoverSnap"]["unrelatedGhost"] is True
    assert res["clearedGhost"] is False

    assert "PORTAL: implement" in res["emitText"]
    assert res["portalSelected"] == "implement"
    assert res["inspTitle"] == "implement"


def test_node_drag_control_insertion_and_xss_escaping_in_node() -> None:
    res = _run_node(
        _build_sgl_harness(
            """
            const nodesLayer = document.getElementById('sglNodesLayer');
            // Insert control node
            const addedCtrl = window.TinCanSGL.addControlNode('verify');
            // Insert skill from palette
            const addedSkill = window.TinCanSGL.insertSkillNode({
              name: '<script>alert(1)</script>',
              description: { bad: 'obj' },
              risk: 'REVIEW',
              trust: 'UNVERIFIED'
            });

            // Drag 'spec' node and verify 24px snap
            const specEl = nodesLayer.children.find(c => c.dataset.nodeId === 'spec');
            specEl.dispatchEvent({ type: 'mousedown', clientX: 24, clientY: 48, target: specEl });
            document.dispatchEvent({ type: 'mousemove', clientX: 113, clientY: 137 });
            document.dispatchEvent({ type: 'mouseup' });
            const specObj = window.TinCanSGL.state.graph.nodes.find(n => n.id === 'spec');

            const skillEl = nodesLayer.children.find(c => c.dataset.nodeId === addedSkill.id);
            const skillHtml = skillEl ? skillEl.innerHTML : '';

            console.log(JSON.stringify({
              ctrlKind: addedCtrl.kind,
              nodeCount: window.TinCanSGL.state.graph.nodes.length,
              specUi: specObj.ui,
              skillHtml,
            }));
            """
        )
    )
    assert res["ctrlKind"] == "verify"
    assert res["nodeCount"] == 8
    assert res["specUi"]["x"] % 24 == 0
    assert res["specUi"]["y"] % 24 == 0
    assert res["specUi"]["x"] == 120
    assert res["specUi"]["y"] == 144
    assert "<script>" not in res["skillHtml"]
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in res["skillHtml"]
    assert "[object Object]" not in res["skillHtml"]


def test_command_island_parser_interactive_drag_guard_and_offline_fallback() -> None:
    res = _run_node(
        _build_sgl_harness(
            """
            const pPlan = window.TinCanSGL.parseCommandInput('/loop plan loop:talk-feature-ship --budget 12 --hitl #ops');
            const pRun = window.TinCanSGL.parseCommandInput('/loop run loop:custom-flow --budget 40 --hitl #general');

            // Clicking a child <button> inside a node must NOT initiate drag
            const nodesLayer = document.getElementById('sglNodesLayer');
            const designEl = nodesLayer.children.find(c => c.dataset.nodeId === 'design');
            const childBtn = document.createElement('button');
            childBtn.parentNode = designEl;
            designEl.dispatchEvent({ type: 'mousedown', clientX: 300, clientY: 60, target: childBtn });
            const dragActiveAfterChildBtn = window.TinCanSGL.state.dragNodeId;
            document.dispatchEvent({ type: 'mouseup' });

            // Empty import validation error
            window.TinCanSGL.openImportModal();
            document.getElementById('sglImportName').value = '';
            document.getElementById('sglImportContent').value = '';
            await window.TinCanSGL.submitImportModal();
            const errHidden = document.getElementById('sglImportError').classList.contains('hidden');
            const errText = document.getElementById('sglImportError').textContent;

            // Offline fallback plan/run/resume when fetch returns 404
            const offPlan = await window.TinCanSGL.planGraph();
            const offRun = await window.TinCanSGL.runGraph();
            const offResumed = await window.TinCanSGL.resumeRun('approve');

            console.log(JSON.stringify({
              pPlan,
              pRun,
              dragActiveAfterChildBtn,
              errHidden,
              errText,
              offPlanRoot: offPlan.merkle_root,
              offRunStatus: offRun.status,
              offResumedStatus: offResumed.status,
            }));
            """
        )
    )
    assert res["pPlan"] == {"action": "plan", "graphId": "loop:talk-feature-ship", "budgetCap": 12, "channel": "#ops"}
    assert res["pRun"] == {"action": "run", "graphId": "loop:custom-flow", "budgetCap": 40, "channel": "#general"}
    assert res["dragActiveAfterChildBtn"] is None
    assert res["errHidden"] is False
    assert "required" in res["errText"].lower()
    assert res["offPlanRoot"] == "#9f2c8a"
    assert res["offRunStatus"] == "PAUSED_HITL"
    assert res["offResumedStatus"] == "COMPLETED"


def test_plan_run_hitl_approve_abort_and_skill_import_via_mock_fetch() -> None:
    fetch_mock = """
    const __calls = [];
    async function fetch(url, opts) {
      const body = opts && opts.body ? JSON.parse(opts.body) : null;
      __calls.push({ url, method: (opts && opts.method) || 'GET', body });
      if (url === '/api/sgl/plan') {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            ok: true,
            plan: {
              graph_id: 'loop:talk-feature-ship',
              merkle_root: '#abc123',
              dirty_nodes: ['lint_design', 'implement'],
              cache_hits: ['spec', 'design'],
              blast_radius: 2,
              blast_threshold: 2,
              requires_hitl: true,
              est_spend_tincan: 3.5,
              saved_tincan: 7.5,
              budget_cap: 25.0,
              nodes: {
                spec: { status: 'CACHE_HIT', sig: 'sig_spec' },
                design: { status: 'CACHE_HIT', sig: 'sig_design' },
                implement: { status: 'REBUILT', sig: 'sig_impl' }
              }
            }
          })
        };
      }
      if (url === '/api/sgl/run') {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            ok: true,
            run: {
              run_id: 'run-99',
              graph_id: 'loop:talk-feature-ship',
              status: 'PAUSED_HITL',
              merkle_root: '#abc123',
              paused_at_node: 'human_signoff',
              checkpoint_path: '.space/runs/run-99.json',
              total_spend_tincan: 1.2,
              saved_tincan: 7.5,
              node_states: {},
              edge_states: { e_lint_to_human: { status: 'ACTIVE' } },
              iterations: { lint_design: 2 }
            }
          })
        };
      }
      if (url === '/api/sgl/runs/run-99/resume') {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            ok: true,
            run: {
              run_id: 'run-99',
              graph_id: 'loop:talk-feature-ship',
              status: body.decision === 'abort' ? 'ABORTED' : 'COMPLETED',
              merkle_root: '#abc123',
              paused_at_node: null,
              total_spend_tincan: 4.7,
              saved_tincan: 7.5,
              node_states: {},
              edge_states: {},
              iterations: { lint_design: 2 }
            }
          })
        };
      }
      if (url === '/api/skills/import') {
        return {
          ok: true,
          status: 201,
          json: async () => ({
            ok: true,
            skill: {
              name: body.name,
              description: 'Imported test skill',
              risk: 'SAFE',
              trust: 'UNVERIFIED'
            }
          })
        };
      }
      return { ok: false, status: 404, json: async () => ({ ok: false }) };
    }
    """
    res = _run_node(
        _build_sgl_harness(
            """
            // 1. Plan
            await window.TinCanSGL.planGraph();
            const rootAfterPlan = document.getElementById('sglMerkleRootTag').textContent;
            const spendAfterPlan = document.getElementById('sglBlastSpend').textContent;

            // 2. Run -> PAUSED_HITL
            await window.TinCanSGL.runGraph();
            const approveEnabledWhilePaused = !document.getElementById('sglHitlApproveBtn').disabled;
            const guardAfterRun = document.getElementById('sglLoopGuardPill').textContent;

            // 3. Approve & Resume -> COMPLETED
            await window.TinCanSGL.resumeRun('approve');
            const statusAfterApprove = window.TinCanSGL.state.runResult.status;
            const approveDisabledAfterComplete = document.getElementById('sglHitlApproveBtn').disabled;

            // 4. Re-run & Abort
            await window.TinCanSGL.runGraph();
            await window.TinCanSGL.resumeRun('abort');
            const statusAfterAbort = window.TinCanSGL.state.runResult.status;

            // 5. Import SKILL.md modal
            window.TinCanSGL.openImportModal();
            const modalVisible = !document.getElementById('sglImportModal').classList.contains('hidden');
            document.getElementById('sglImportName').value = 'custom-audit';
            document.getElementById('sglImportContent').value = '---\\nname: custom-audit\\n---\\n# Body';
            await window.TinCanSGL.submitImportModal();
            const modalClosed = document.getElementById('sglImportModal').classList.contains('hidden');
            const skillAdded = window.TinCanSGL.state.skills.some(s => s.name === 'custom-audit');

            console.log(JSON.stringify({
              calls: __calls.map(c => c.url),
              rootAfterPlan,
              spendAfterPlan,
              approveEnabledWhilePaused,
              guardAfterRun,
              statusAfterApprove,
              approveDisabledAfterComplete,
              statusAfterAbort,
              modalVisible,
              modalClosed,
              skillAdded,
            }));
            """,
            fetch_handler_js=fetch_mock,
        )
    )
    assert res["calls"] == [
        "/api/sgl/plan",
        "/api/sgl/run",
        "/api/sgl/runs/run-99/resume",
        "/api/sgl/run",
        "/api/sgl/runs/run-99/resume",
        "/api/skills/import",
    ]
    assert res["rootAfterPlan"] == "MERKLE ROOT: #abc123"
    assert res["spendAfterPlan"] == "3.5 $TINCAN"
    assert res["approveEnabledWhilePaused"] is True
    assert "2/3" in res["guardAfterRun"]
    assert res["statusAfterApprove"] == "COMPLETED"
    assert res["approveDisabledAfterComplete"] is True
    assert res["statusAfterAbort"] == "ABORTED"
    assert res["modalVisible"] is True
    assert res["modalClosed"] is True
    assert res["skillAdded"] is True


def _css_selector_specificity(selector: str) -> Tuple[int, int, int]:
    ids = len(re.findall(r"#[A-Za-z_][\w-]*", selector))
    classes_attrs_pseudos = (
        len(re.findall(r"\.[A-Za-z_][\w-]*", selector))
        + len(re.findall(r"\[[^\]]+\]", selector))
        + len(re.findall(r"(?<!:):[A-Za-z_][\w-]*", selector))
    )
    cleaned = re.sub(r"#[A-Za-z_][\w-]*|\.[A-Za-z_][\w-]*|\[[^\]]+\]|::?[A-Za-z_][\w-]*(?:\([^)]*\))?", " ", selector)
    types = len(re.findall(r"\b[A-Za-z_][\w-]*\b", cleaned))
    return (ids, classes_attrs_pseudos, types)


def test_dark_mode_variant_specificity_cmd_input_and_active_ghosting() -> None:
    styles = render_sgl_styles()
    rules = _parse_css_rules(styles)

    required_dark_selectors = [
        'html[data-theme="dark"] #win-sgl .sgl-node--cache',
        'body.tc-dark #win-sgl .sgl-node--cache',
        'html[data-theme="dark"] #win-sgl .sgl-node--verify-fail',
        'body.tc-dark #win-sgl .sgl-node--verify-fail',
        'html[data-theme="dark"] #win-sgl .sgl-edge-pill-rect--cache',
        'body.tc-dark #win-sgl .sgl-edge-pill-rect--cache',
        'html[data-theme="dark"] #win-sgl .sgl-cmd-input',
        'body.tc-dark #win-sgl .sgl-cmd-input',
    ]

    found_dark_rules: Dict[str, Tuple[Tuple[int, int, int], str]] = {}
    base_dark_node_spec = (0, 0, 0)
    base_dark_pill_spec = (0, 0, 0)
    has_active_ghost_rule = False

    for sel_group, body in rules:
        selectors = [s.strip() for s in sel_group.split(",") if s.strip()]
        for sel in selectors:
            if ".sgl-edge-active.sgl-is-ghosted" in sel and "opacity: 0.14" in body:
                has_active_ghost_rule = True
            if sel in ('html[data-theme="dark"] #win-sgl .sgl-node', "body.tc-dark #win-sgl .sgl-node"):
                base_dark_node_spec = max(base_dark_node_spec, _css_selector_specificity(sel))
            if sel in ('html[data-theme="dark"] #win-sgl .sgl-edge-pill-rect', "body.tc-dark #win-sgl .sgl-edge-pill-rect"):
                base_dark_pill_spec = max(base_dark_pill_spec, _css_selector_specificity(sel))
            if sel in required_dark_selectors:
                found_dark_rules[sel] = (_css_selector_specificity(sel), body)

    assert has_active_ghost_rule is True
    for sel in required_dark_selectors:
        assert sel in found_dark_rules, f"Missing dark-mode override selector: {sel}"
        spec, body = found_dark_rules[sel]
        assert spec >= (1, 2, 1), f"Dark selector specificity too low: {sel} -> {spec}"
        if ".sgl-node--" in sel:
            assert spec >= base_dark_node_spec
        if ".sgl-edge-pill-rect--" in sel:
            assert spec >= base_dark_pill_spec
        if ".sgl-cmd-input" in sel:
            assert "background: transparent !important" in body

    # Active edge gets .sgl-is-ghosted in DOM when hovering an unrelated branch
    res = _run_node(
        _build_sgl_harness(
            """
            window.TinCanSGL.state.graph.nodes.push({
              id: 'docs_sidecar',
              kind: 'authored',
              title: 'docs_sidecar',
              ui: { x: 24, y: 264, width: 180, height: 96 }
            });
            window.TinCanSGL.state.runResult.edge_states = { e_lint_to_repair: { status: 'ACTIVE' } };
            window.TinCanSGL.renderAll();
            window.TinCanSGL.hoverNode('docs_sidecar');
            const activePath = document.getElementById('edges-active').children[0];
            console.log(JSON.stringify({
              activeGhosted: Boolean(activePath && activePath.classList.contains('sgl-is-ghosted')),
            }));
            """
        )
    )
    assert res["activeGhosted"] is True


def test_repair_and_on_fail_ports_stay_anchored_when_node_dragged() -> None:
    res = _run_node(
        _build_sgl_harness(
            """
            const repairNode = window.TinCanSGL.state.graph.nodes.find(n => n.id === 'repair_design');
            repairNode.ui.x = 24;
            window.TinCanSGL.renderEdges();
            const idleG = document.getElementById('edges-idle');
            const failEdge = idleG.children.find(c => c.getAttribute('data-edge-id') === 'e_lint_to_repair');
            const repairEdge = idleG.children.find(c => c.getAttribute('data-edge-id') === 'e_repair_to_design');
            console.log(JSON.stringify({
              failD: failEdge ? failEdge.getAttribute('d') : '',
              repairD: repairEdge ? repairEdge.getAttribute('d') : '',
            }));
            """
        )
    )

    def _endpoints(d: str) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", d)]
        assert len(nums) >= 4, f"Unexpected path string: {d!r}"
        return (nums[0], nums[1]), (nums[-2], nums[-1])

    # lint_design is [552..752], repair_design dragged to [24..344], design is [288..502]
    fail_start, fail_end = _endpoints(res["failD"])
    assert 552 <= fail_start[0] <= 752
    assert 24 <= fail_end[0] <= 344
    assert " Q " in res["failD"]

    rep_start, rep_end = _endpoints(res["repairD"])
    assert 24 <= rep_start[0] <= 344
    assert 288 <= rep_end[0] <= 502
    assert " Q " in res["repairD"]


def test_http_500_and_error_responses_surface_without_mock_success() -> None:
    fetch_err_mock = """
    async function fetch(url, opts) {
      if (url === '/api/sgl/plan') {
        return {
          ok: false,
          status: 500,
          text: async () => JSON.stringify({ ok: false, error: 'Planner crashed' }),
        };
      }
      if (url === '/api/sgl/run') {
        return {
          ok: false,
          status: 500,
          text: async () => JSON.stringify({ ok: false, error: 'Engine failed' }),
        };
      }
      if (url.includes('/resume')) {
        return {
          ok: false,
          status: 500,
          text: async () => JSON.stringify({ ok: false, error: 'Resume DB locked' }),
        };
      }
      if (url === '/api/skills/import') {
        return {
          ok: false,
          status: 500,
          text: async () => '<html><body>500 Internal Server Error</body></html>',
        };
      }
      return { ok: false, status: 404, text: async () => JSON.stringify({ ok: false }) };
    }
    """
    res = _run_node(
        _build_sgl_harness(
            """
            const planRes = await window.TinCanSGL.planGraph();
            const pillAfterPlan = document.getElementById('sglMerklePillText').textContent;
            const bannerAfterPlan = document.getElementById('sglErrorBanner').textContent;
            const bannerVisibleAfterPlan = !document.getElementById('sglErrorBanner').classList.contains('hidden');

            const runRes = await window.TinCanSGL.runGraph();
            const runStatus = window.TinCanSGL.state.runResult.status;
            const runError = window.TinCanSGL.state.runResult.error;
            const inspChannel = document.getElementById('sglInspHitlChannel').textContent;

            const resumeRes = await window.TinCanSGL.resumeRun('approve');
            const resumeStatus = window.TinCanSGL.state.runResult.status;

            window.TinCanSGL.openImportModal();
            document.getElementById('sglImportName').value = 'broken-skill';
            document.getElementById('sglImportContent').value = '---\\nname: broken-skill\\n---\\n# Body';
            const impRes = await window.TinCanSGL.submitImportModal();
            const impErrText = document.getElementById('sglImportError').textContent;

            console.log(JSON.stringify({
              planRes,
              pillAfterPlan,
              bannerAfterPlan,
              bannerVisibleAfterPlan,
              runRes,
              runStatus,
              runError,
              inspChannel,
              resumeRes,
              resumeStatus,
              impRes,
              impErrText,
            }));
            """,
            fetch_handler_js=fetch_err_mock,
        )
    )
    assert res["planRes"] == {"ok": False, "error": "Planner crashed"}
    assert res["pillAfterPlan"] == "ERROR"
    assert res["bannerAfterPlan"] == "Planner crashed"
    assert res["bannerVisibleAfterPlan"] is True
    assert res["runRes"] == {"ok": False, "error": "Engine failed"}
    assert res["runStatus"] == "ERROR"
    assert res["runError"] == "Engine failed"
    assert "Engine failed" in res["inspChannel"]
    assert res["resumeRes"] == {"ok": False, "error": "Resume DB locked"}
    assert res["resumeStatus"] == "ERROR"
    assert res["impRes"] is None
    assert "HTTP 500" in res["impErrText"]
    assert "Unexpected token" not in res["impErrText"]


def test_zoom_pan_guard_portal_centering_and_command_island_graph_id() -> None:
    fetch_mock = """
    const __calls = [];
    async function fetch(url, opts) {
      const body = opts && opts.body ? JSON.parse(opts.body) : null;
      __calls.push({ url, body });
      if (url === '/api/sgl/plan') {
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({
            ok: true,
            plan: {
              graph_id: body.graph_id,
              merkle_root: '#other777',
              dirty_nodes: ['n1'],
              cache_hits: [],
              blast_radius: 1,
              blast_threshold: 2,
              requires_hitl: false,
              est_spend_tincan: 1.0,
              saved_tincan: 0.0,
              budget_cap: 99.0,
              nodes: {}
            }
          })
        };
      }
      return { ok: false, status: 404, text: async () => JSON.stringify({ ok: false }) };
    }
    """
    res = _run_node(
        _build_sgl_harness(
            """
            // 1. Zoom HUD mousedown must NOT trigger canvas panning
            const canvasWrap = document.getElementById('sglCanvasWrap');
            const zoomHud = document.createElement('div');
            zoomHud.className = 'sgl-zoom-hud';
            const zoomInBtn = document.getElementById('sglZoomInBtn');
            zoomHud.appendChild(zoomInBtn);
            canvasWrap.appendChild(zoomHud);
            zoomInBtn.dispatchEvent({ type: 'mousedown', clientX: 700, clientY: 20, target: zoomInBtn });
            const isPanningOnZoomBtn = window.TinCanSGL.state.isPanning;
            canvasWrap.dispatchEvent({ type: 'mousedown', clientX: 100, clientY: 100, target: canvasWrap });
            const isPanningOnCanvas = window.TinCanSGL.state.isPanning;
            document.dispatchEvent({ type: 'mouseup' });

            // 2. Portal jump centers target node in viewport (including when getBoundingClientRect returns 0x0)
            canvasWrap.getBoundingClientRect = () => ({ left: 0, top: 0, width: 0, height: 0 });
            const emitPill = document.getElementById('sglPortalsLayer').children[0];
            emitPill.dispatchEvent({ type: 'click', target: emitPill });
            const panAfterPortal = {
              panX: window.TinCanSGL.state.panX,
              panY: window.TinCanSGL.state.panY,
              selected: window.TinCanSGL.state.selectedNodeId,
              transform: document.getElementById('sglViewport').style.transform,
            };

            // 3. Empty command input shows validation notice without firing /api/sgl/run
            const emptyParsed = window.TinCanSGL.parseCommandInput('   ');
            document.getElementById('sglCommandInput').value = '   ';
            const cmdRunBtn = document.getElementById('sglCmdRunBtn');
            window._sglElAction(cmdRunBtn, {});
            const callsAfterEmpty = __calls.length;
            const errOnEmpty = document.getElementById('sglErrorBanner').textContent;

            // 4. Command Island honors parsed.graphId by switching graph & sending body.graph_id
            window.TinCanSGL.state.graphs.push({
              schema: 'tincan.sgl/v1',
              id: 'loop:other-graph',
              merkle_root: '#other000',
              budget_cap: 50,
              nodes: [{ id: 'n1', kind: 'authored', title: 'n1', ui: { x: 24, y: 48, width: 200, height: 100 } }],
              edges: []
            });
            document.getElementById('sglCommandInput').value = '/loop plan loop:other-graph --budget 99 --hitl #ops';
            window._sglElAction(cmdRunBtn, {});
            for (let t = 0; t < 6; t++) await Promise.resolve();

            console.log(JSON.stringify({
              isPanningOnZoomBtn,
              isPanningOnCanvas,
              panAfterPortal,
              emptyParsed,
              callsAfterEmpty,
              errOnEmpty,
              activeGraphAfterCmd: window.TinCanSGL.state.activeGraphId,
              selectValAfterCmd: document.getElementById('sglGraphSelect').value,
              lastCall: __calls[__calls.length - 1] || null,
            }));
            """,
            fetch_handler_js=fetch_mock,
        )
    )
    assert res["isPanningOnZoomBtn"] is False
    assert res["isPanningOnCanvas"] is True
    assert res["panAfterPortal"]["selected"] == "implement"
    assert res["panAfterPortal"]["panX"] != 0
    assert res["panAfterPortal"]["panY"] != 0
    assert "translate(" in res["panAfterPortal"]["transform"]
    assert res["emptyParsed"]["action"] == "noop"
    assert res["callsAfterEmpty"] == 0
    assert "empty" in res["errOnEmpty"].lower()
    assert res["activeGraphAfterCmd"] == "loop:other-graph"
    assert res["selectValAfterCmd"] == "loop:other-graph"
    assert res["lastCall"]["url"] == "/api/sgl/plan"
    assert res["lastCall"]["body"]["graph_id"] == "loop:other-graph"


def test_edge_label_object_stale_ui_sync_and_dynamic_mask_bounds() -> None:
    res = _run_node(
        _build_sgl_harness(
            """
            // 1. Object edge.label never renders [object Object]
            const eDesign = window.TinCanSGL.state.graph.edges.find(e => e.id === 'e_design_to_lint');
            eDesign.label = { nested: 'obj' };
            window.TinCanSGL.renderEdges();
            const labelsG = document.getElementById('edges-labels');
            const labelTexts = labelsG.children.map(g => g.children[1].textContent);

            // 2. Selecting an edge clears/hides node-only audit fields
            window.TinCanSGL.selectNode('implement');
            window.TinCanSGL.selectEdge('e_design_to_lint');
            const trustHidden = document.getElementById('sglInspTrust').classList.contains('hidden');
            const flagsHidden = document.getElementById('sglInspFlags').classList.contains('hidden');
            const shellHidden = document.getElementById('sglInspShellGate').classList.contains('hidden');
            const trustText = document.getElementById('sglInspTrust').textContent;
            const edgeIrHidden = document.getElementById('sglInspEdgeIr').classList.contains('hidden');

            // 3. Alt-click waypoint knob removes waypoint AND updates #sglInspEdgeIr
            const hitG = document.getElementById('edges-hit');
            const hitTarget = hitG.children.find(c => c.getAttribute('data-edge-id') === 'e_lint_to_human');
            hitTarget.dispatchEvent({ type: 'dblclick', clientX: 300, clientY: 200 });
            const wpBefore = window.TinCanSGL.state.graph.edges.find(e => e.id === 'e_lint_to_human').routing.waypoints.length;
            const inspBefore = document.getElementById('sglInspEdgeIr').textContent;
            const wpG = document.getElementById('edges-waypoints');
            const knob = wpG.children[0];
            knob.dispatchEvent({ type: 'mousedown', altKey: true });
            const wpAfter = window.TinCanSGL.state.graph.edges.find(e => e.id === 'e_lint_to_human').routing.waypoints.length;
            const inspAfter = document.getElementById('sglInspEdgeIr').textContent;

            // 4. Dynamic <mask> & SVG bounds when dragging spec to x = 2200
            const specNode = window.TinCanSGL.state.graph.nodes.find(n => n.id === 'spec');
            specNode.ui.x = 2200;
            window.TinCanSGL.renderEdges();
            const defs = document.getElementById('sglEdgeDefs');
            const cutoutMask = defs.children.find(c => (c.getAttribute && c.getAttribute('id') || '').startsWith('sglCutout-'));
            const maskLeft = Number(cutoutMask.getAttribute('x'));
            const maskWidth = Number(cutoutMask.getAttribute('width'));
            const svgWidth = Number(document.getElementById('sglEdgesSvg').getAttribute('width'));

            // 5. Switching #sglGraphSelect resets planResult, runResult, mutatedIds, and stale Merkle root
            window.TinCanSGL.state.planResult = { merkle_root: '#oldroot', dirty_nodes: ['spec'], cache_hits: [] };
            window.TinCanSGL.state.mutatedIds = ['spec'];
            window.TinCanSGL.state.graphs.push({
              schema: 'tincan.sgl/v1',
              id: 'loop:second-graph',
              merkle_root: '#new222',
              budget_cap: 15,
              nodes: [{ id: 'alpha', kind: 'authored', title: 'alpha', ui: { x: 24, y: 48, width: 200, height: 100 } }],
              edges: []
            });
            window.TinCanSGL.renderAll();
            const sel = document.getElementById('sglGraphSelect');
            sel.value = 'loop:second-graph';
            sel.dispatchEvent({ type: 'change' });

            console.log(JSON.stringify({
              labelTexts,
              trustHidden,
              flagsHidden,
              shellHidden,
              trustText,
              edgeIrHidden,
              wpBefore,
              wpAfter,
              inspBeforeHasWp: inspBefore.includes('"x": 312'),
              inspAfterHasWp: inspAfter.includes('"x": 312'),
              maskExtentX: maskLeft + maskWidth,
              svgWidth,
              planAfterSwitch: window.TinCanSGL.state.planResult,
              runAfterSwitch: window.TinCanSGL.state.runResult,
              mutatedAfterSwitch: window.TinCanSGL.state.mutatedIds,
              rootTagAfterSwitch: document.getElementById('sglMerkleRootTag').textContent,
            }));
            """
        )
    )
    assert all("[object Object]" not in t for t in res["labelTexts"])
    assert any("nested" in t for t in res["labelTexts"])
    assert res["trustHidden"] is True
    assert res["flagsHidden"] is True
    assert res["shellHidden"] is True
    assert res["trustText"] == ""
    assert res["edgeIrHidden"] is False
    assert res["wpBefore"] == 1
    assert res["wpAfter"] == 0
    assert res["inspBeforeHasWp"] is True
    assert res["inspAfterHasWp"] is False
    assert res["maskExtentX"] >= 2600
    assert res["svgWidth"] >= 2600
    assert res["planAfterSwitch"] is None
    assert res["runAfterSwitch"] is None
    assert res["mutatedAfterSwitch"] == []
    assert res["rootTagAfterSwitch"] == "MERKLE ROOT: #new222"


def test_html_collection_children_focus_ghost_and_mask_dedup_in_node() -> None:
    res = _run_node(
        _build_sgl_harness(
            """
            const nodesLayer = document.getElementById('sglNodesLayer');
            const idleG = document.getElementById('edges-idle');
            const portalsLayer = document.getElementById('sglPortalsLayer');
            const defs = document.getElementById('sglEdgeDefs');

            const isArrayChildren = Array.isArray(nodesLayer.children);
            const hasSplice = typeof defs.children.splice === 'function';

            // Add an unrelated node & edge plus portal to verify Focus-and-Ghost under HTMLCollection
            window.TinCanSGL.state.graph.nodes.push({
              id: 'docs_sidecar',
              kind: 'authored',
              title: 'docs_sidecar',
              ui: { x: 24, y: 264, width: 180, height: 96 }
            });
            window.TinCanSGL.state.graph.edges.push({
              id: 'e_sidecar_to_human',
              from: { node: 'docs_sidecar', port: 'out' },
              to: { node: 'human_signoff', port: 'in' },
              kind: 'data',
              routing: { mode: 'smoothstep', radius: 12, corridor: 'inline', lane: 0, waypoints: [] },
              program: {},
              label: null
            });
            window.TinCanSGL.renderAll();

            window.TinCanSGL.hoverNode('design');
            const ghostedNodes = Array.from(nodesLayer.children).filter(c => c.classList.contains('sgl-is-ghosted')).length;
            const ghostedEdges = Array.from(idleG.children).filter(c => c.classList.contains('sgl-is-ghosted')).length;
            const ghostedPortals = Array.from(portalsLayer.children).filter(c => c.classList.contains('sgl-is-ghosted')).length;

            const maskIdsBefore = Array.from(defs.children)
              .map(c => (c.getAttribute && c.getAttribute('id')) || '')
              .filter(id => id.startsWith('sglCutout-'));

            // Drag spec and re-render edges multiple times; mask count must stay constant with no duplicates
            const spec = window.TinCanSGL.state.graph.nodes.find(n => n.id === 'spec');
            spec.ui.x = 72;
            window.TinCanSGL.renderEdges();
            spec.ui.x = 96;
            window.TinCanSGL.renderEdges();

            const maskIdsAfter = Array.from(defs.children)
              .map(c => (c.getAttribute && c.getAttribute('id')) || '')
              .filter(id => id.startsWith('sglCutout-'));
            const uniqueMasksAfter = new Set(maskIdsAfter).size;

            console.log(JSON.stringify({
              isArrayChildren,
              hasSplice,
              ghostedNodes,
              ghostedEdges,
              ghostedPortals,
              masksBefore: maskIdsBefore.length,
              masksAfter: maskIdsAfter.length,
              uniqueMasksAfter,
            }));
            """,
            html_collection_children=True,
        )
    )
    assert res["isArrayChildren"] is False
    assert res["hasSplice"] is False
    assert res["ghostedNodes"] >= 1
    assert res["ghostedEdges"] >= 1
    assert res["ghostedPortals"] >= 1
    assert res["masksBefore"] > 0
    assert res["masksAfter"] == res["masksBefore"]
    assert res["uniqueMasksAfter"] == res["masksAfter"]


def test_topbar_run_btn_keeps_selected_graph_and_decouples_command_input() -> None:
    fetch_mock = """
    const __calls = [];
    async function fetch(url, opts) {
      const body = opts && opts.body ? JSON.parse(opts.body) : null;
      __calls.push({ url, body });
      if (url === '/api/sgl/run') {
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({
            ok: true,
            run: {
              run_id: 'run-other-1',
              graph_id: body.graph_id,
              status: 'COMPLETED',
              merkle_root: '#other222',
              paused_at_node: null,
              total_spend_tincan: 2.0,
              saved_tincan: 0.0,
              node_states: {},
              edge_states: {},
              iterations: {}
            }
          })
        };
      }
      return { ok: false, status: 404, text: async () => JSON.stringify({ ok: false }) };
    }
    """
    res = _run_node(
        _build_sgl_harness(
            """
            window.TinCanSGL.state.graphs.push({
              schema: 'tincan.sgl/v1',
              id: 'loop:other-graph',
              merkle_root: '#other222',
              budget_cap: 18,
              nodes: [{ id: 'n1', kind: 'authored', title: 'n1', ui: { x: 24, y: 48, width: 200, height: 100 } }],
              edges: []
            });
            window.TinCanSGL.renderAll();

            // Switch #sglGraphSelect to loop:other-graph
            const sel = document.getElementById('sglGraphSelect');
            sel.value = 'loop:other-graph';
            sel.dispatchEvent({ type: 'change' });
            const syncedCmdVal = document.getElementById('sglCommandInput').value;

            // Even if #sglCommandInput holds a stale/different graph id, topbar #sglRunBtn must run activeGraphId
            document.getElementById('sglCommandInput').value = '/loop run loop:talk-feature-ship --budget 25 --hitl #architecture';
            const runBtn = document.getElementById('sglRunBtn');
            window._sglElAction(runBtn, {});
            for (let t = 0; t < 6; t++) await Promise.resolve();

            const activeAfterTopbarRun = window.TinCanSGL.state.activeGraphId;
            const topbarCall = __calls[__calls.length - 1];

            // Command Island button explicitly uses parsed graphId/budget/channel
            document.getElementById('sglCommandInput').value = '/loop run loop:talk-feature-ship --budget 12 --hitl #ops';
            const cmdRunBtn = document.getElementById('sglCmdRunBtn');
            window._sglElAction(cmdRunBtn, {});
            for (let t = 0; t < 6; t++) await Promise.resolve();

            const cmdCall = __calls[__calls.length - 1];

            console.log(JSON.stringify({
              syncedCmdVal,
              activeAfterTopbarRun,
              topbarCallGraphId: topbarCall ? topbarCall.body.graph_id : null,
              cmdCallGraphId: cmdCall ? cmdCall.body.graph_id : null,
              cmdCallBudget: cmdCall ? cmdCall.body.budget_cap : null,
              cmdCallChannel: cmdCall ? cmdCall.body.channel : null,
            }));
            """,
            fetch_handler_js=fetch_mock,
        )
    )
    assert "loop:other-graph" in res["syncedCmdVal"]
    assert res["activeAfterTopbarRun"] == "loop:other-graph"
    assert res["topbarCallGraphId"] == "loop:other-graph"
    assert res["cmdCallGraphId"] == "loop:talk-feature-ship"
    assert res["cmdCallBudget"] == 12
    assert res["cmdCallChannel"] == "#ops"


def test_plan_error_and_empty_cmd_preserve_active_paused_hitl_state() -> None:
    fetch_mock = """
    let __planFail = true;
    async function fetch(url, opts) {
      if (url === '/api/sgl/plan') {
        if (__planFail) {
          return {
            ok: false,
            status: 500,
            text: async () => JSON.stringify({ ok: false, error: 'Planner unavailable' }),
          };
        }
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({
            ok: true,
            plan: {
              graph_id: 'loop:talk-feature-ship',
              merkle_root: '#recovered',
              dirty_nodes: ['implement'],
              cache_hits: ['spec', 'design'],
              blast_radius: 1,
              blast_threshold: 2,
              requires_hitl: false,
              est_spend_tincan: 4.2,
              saved_tincan: 6.8,
              budget_cap: 25.0,
              nodes: {}
            }
          }),
        };
      }
      return { ok: false, status: 404, text: async () => JSON.stringify({ ok: false }) };
    }
    """
    res = _run_node(
        _build_sgl_harness(
            """
            const initialStatus = window.TinCanSGL.state.runResult.status;
            const planErr = await window.TinCanSGL.planGraph();
            const statusAfterPlan500 = window.TinCanSGL.state.runResult.status;
            const runIdAfterPlan500 = window.TinCanSGL.state.runResult.run_id;
            const approveDisabledAfterPlan500 = document.getElementById('sglHitlApproveBtn').disabled;
            const abortDisabledAfterPlan500 = document.getElementById('sglHitlAbortBtn').disabled;
            const bannerAfterPlan500 = document.getElementById('sglErrorBanner').textContent;
            const pillAfterPlan500 = document.getElementById('sglMerklePillText').textContent;

            // Empty command validation error must also preserve PAUSED_HITL
            document.getElementById('sglCommandInput').value = '';
            window._sglElAction(document.getElementById('sglCmdRunBtn'), {});
            const statusAfterEmptyCmd = window.TinCanSGL.state.runResult.status;
            const approveDisabledAfterEmptyCmd = document.getElementById('sglHitlApproveBtn').disabled;

            // Subsequent 200 OK plan clears error banner without wiping PAUSED_HITL checkpoint
            __planFail = false;
            await window.TinCanSGL.planGraph();
            const statusAfterPlanOk = window.TinCanSGL.state.runResult.status;
            const bannerHiddenAfterPlanOk = document.getElementById('sglErrorBanner').classList.contains('hidden');
            const approveDisabledAfterPlanOk = document.getElementById('sglHitlApproveBtn').disabled;

            console.log(JSON.stringify({
              initialStatus,
              planErr,
              statusAfterPlan500,
              runIdAfterPlan500,
              approveDisabledAfterPlan500,
              abortDisabledAfterPlan500,
              bannerAfterPlan500,
              pillAfterPlan500,
              statusAfterEmptyCmd,
              approveDisabledAfterEmptyCmd,
              statusAfterPlanOk,
              bannerHiddenAfterPlanOk,
              approveDisabledAfterPlanOk,
            }));
            """,
            fetch_handler_js=fetch_mock,
        )
    )
    assert res["initialStatus"] == "PAUSED_HITL"
    assert res["planErr"] == {"ok": False, "error": "Planner unavailable"}
    assert res["statusAfterPlan500"] == "PAUSED_HITL"
    assert res["runIdAfterPlan500"] == "r-042"
    assert res["approveDisabledAfterPlan500"] is False
    assert res["abortDisabledAfterPlan500"] is False
    assert res["bannerAfterPlan500"] == "Planner unavailable"
    assert res["pillAfterPlan500"] == "ERROR"
    assert res["statusAfterEmptyCmd"] == "PAUSED_HITL"
    assert res["approveDisabledAfterEmptyCmd"] is False
    assert res["statusAfterPlanOk"] == "PAUSED_HITL"
    assert res["bannerHiddenAfterPlanOk"] is True
    assert res["approveDisabledAfterPlanOk"] is False


def test_http_200_non_json_rejected_and_refresh_data_resets_seed_state() -> None:
    fetch_mock = """
    let __mode = 'html200';
    async function fetch(url, opts) {
      if (__mode === 'html200') {
        return {
          ok: true,
          status: 200,
          text: async () => '<html><body>Proxy Login Required</body></html>',
        };
      }
      if (url === '/api/skills') {
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({
            ok: true,
            skills: [{ name: 'alpha-skill', description: 'Loaded from API', risk: 'SAFE', trust: 'VERIFIED' }]
          }),
        };
      }
      if (url === '/api/sgl/graphs') {
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({
            ok: true,
            graphs: [{
              schema: 'tincan.sgl/v1',
              id: 'loop:alpha-graph',
              merkle_root: '#111111',
              budget_cap: 12,
              nodes: [{ id: 'start', kind: 'authored', title: 'start', ui: { x: 24, y: 48, width: 200, height: 100 } }],
              edges: []
            }]
          }),
        };
      }
      return { ok: false, status: 404, text: async () => JSON.stringify({ ok: false }) };
    }
    """
    res = _run_node(
        _build_sgl_harness(
            """
            // 1. 200 OK HTML proxy page must be rejected across plan, run, resume, import, and refreshData
            const skillsBeforeHtml = window.TinCanSGL.state.skills.length;
            const planHtml = await window.TinCanSGL.planGraph();
            const runHtml = await window.TinCanSGL.runGraph();
            const resumeHtml = await window.TinCanSGL.resumeRun('approve');

            window.TinCanSGL.openImportModal();
            document.getElementById('sglImportName').value = 'html-proxy-skill';
            document.getElementById('sglImportContent').value = '---\\nname: html-proxy-skill\\n---\\n# Body';
            const impHtml = await window.TinCanSGL.submitImportModal();
            const impErrText = document.getElementById('sglImportError').textContent;
            const skillsAfterImportHtml = window.TinCanSGL.state.skills.length;

            await window.TinCanSGL.refreshData();
            const activeAfterHtmlRefresh = window.TinCanSGL.state.activeGraphId;

            // 2. Valid refreshData replacing graphs[0] clears stale seed planResult/runResult/merkle_root
            __mode = 'valid_refresh';
            window.TinCanSGL.state.planResult = { graph_id: 'loop:talk-feature-ship', merkle_root: '#9f2c8a', dirty_nodes: ['spec'], cache_hits: [] };
            window.TinCanSGL.state.runResult = { run_id: 'r-042', graph_id: 'loop:talk-feature-ship', status: 'PAUSED_HITL', merkle_root: '#9f2c8a' };
            window.TinCanSGL.state.mutatedIds = ['spec'];
            await window.TinCanSGL.refreshData();

            console.log(JSON.stringify({
              planHtml,
              runHtml,
              resumeHtml,
              impHtml,
              impErrText,
              skillsBeforeHtml,
              skillsAfterImportHtml,
              activeAfterHtmlRefresh,
              activeAfterValidRefresh: window.TinCanSGL.state.activeGraphId,
              planAfterValidRefresh: window.TinCanSGL.state.planResult,
              runAfterValidRefresh: window.TinCanSGL.state.runResult,
              mutatedAfterValidRefresh: window.TinCanSGL.state.mutatedIds,
              rootTagAfterValidRefresh: document.getElementById('sglMerkleRootTag').textContent,
            }));
            """,
            fetch_handler_js=fetch_mock,
        )
    )
    assert res["planHtml"] == {"ok": False, "error": "Invalid non-JSON server response"}
    assert res["runHtml"] == {"ok": False, "error": "Invalid non-JSON server response"}
    assert res["resumeHtml"] == {"ok": False, "error": "Invalid non-JSON server response"}
    assert res["impHtml"] is None
    assert "non-json" in res["impErrText"].lower()
    assert res["skillsAfterImportHtml"] == res["skillsBeforeHtml"]
    assert res["activeAfterHtmlRefresh"] == "loop:talk-feature-ship"
    assert res["activeAfterValidRefresh"] == "loop:alpha-graph"
    assert res["planAfterValidRefresh"] is None
    assert res["runAfterValidRefresh"] is None
    assert res["mutatedAfterValidRefresh"] == []
    assert res["rootTagAfterValidRefresh"] == "MERKLE ROOT: #111111"


def test_engine_graph_id_and_node_position_normalization_and_drag_mirror() -> None:
    fetch_mock = """
    async function fetch(url, opts) {
      if (url === '/api/sgl/graphs') {
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({
            ok: true,
            graphs: [{
              schema: 'tincan.sgl/v1',
              graph_id: 'loop:engine-canonical',
              name: 'Canonical Engine Graph',
              max_budget_tincan: 30.0,
              nodes: [
                { id: 'spec', kind: 'authored', label: 'Feature Spec', source: '.space/docs/spec.md', position: { x: 48, y: 120 } },
                { id: 'design', kind: 'skill', label: 'Aeonik Mockup', model: 'gemini-brain', position: { x: 336, y: 120 } }
              ],
              edges: [
                { id: 'e_spec_design', from: { node: 'spec', port: 'out' }, to: { node: 'design', port: 'in' }, kind: 'data', routing: { mode: 'smoothstep', radius: 12, corridor: 'main', lane: 0, waypoints: [] }, program: {}, label: null }
              ]
            }]
          })
        };
      }
      return { ok: false, status: 404, text: async () => JSON.stringify({ ok: false }) };
    }
    """
    res = _run_node(
        _build_sgl_harness(
            """
            await window.TinCanSGL.refreshData();
            const g = window.TinCanSGL.state.graph;
            const specObj = g.nodes.find(n => n.id === 'spec');
            const nodesLayer = document.getElementById('sglNodesLayer');
            const specEl = nodesLayer.children.find(c => c.dataset.nodeId === 'spec');
            const idleG = document.getElementById('edges-idle');

            // Drag spec and verify both ui and position mirror updated coordinates
            specEl.dispatchEvent({ type: 'mousedown', clientX: 48, clientY: 120, target: specEl });
            document.dispatchEvent({ type: 'mousemove', clientX: 144, clientY: 216 });
            document.dispatchEvent({ type: 'mouseup' });

            console.log(JSON.stringify({
              activeGraphId: window.TinCanSGL.state.activeGraphId,
              graphId: g.id,
              budgetCap: g.budget_cap,
              nodeCount: nodesLayer.children.length,
              edgeCount: idleG.children.length,
              specLeftBeforeOrTitle: specEl.innerHTML,
              specUi: specObj.ui,
              specPosition: specObj.position,
            }));
            """,
            fetch_handler_js=fetch_mock,
        )
    )
    assert res["activeGraphId"] == "loop:engine-canonical"
    assert res["graphId"] == "loop:engine-canonical"
    assert res["budgetCap"] == 30
    assert res["nodeCount"] == 2
    assert res["edgeCount"] == 1
    assert "Feature Spec" in res["specLeftBeforeOrTitle"]
    assert res["specUi"]["x"] == 144
    assert res["specUi"]["y"] == 216
    assert res["specPosition"] == {"x": 144, "y": 216}


def test_refresh_data_same_graph_id_resets_seed_state_and_preserves_live_runs() -> None:
    default_graph_json = json.dumps(DEFAULT_SGL_GRAPH)
    fetch_mock = f"""
    const DEFAULT_GRAPH = {default_graph_json};
    async function fetch(url, opts) {{
      if (url === '/api/sgl/graphs') {{
        return {{
          ok: true,
          status: 200,
          text: async () => JSON.stringify({{ ok: true, graphs: [JSON.parse(JSON.stringify(DEFAULT_GRAPH))] }})
        }};
      }}
      if (url === '/api/sgl/run') {{
        return {{
          ok: true,
          status: 200,
          text: async () => JSON.stringify({{
            ok: true,
            run: {{
              run_id: 'run-live-777',
              graph_id: 'loop:talk-feature-ship',
              status: 'PAUSED_HITL',
              merkle_root: '#live777',
              paused_at_node: 'human_signoff',
              total_spend_tincan: 1.5,
              saved_tincan: 2.0,
              node_states: {{}},
              edge_states: {{}},
              iterations: {{ lint_design: 1 }}
            }}
          }})
        }};
      }}
      return {{ ok: false, status: 404, text: async () => JSON.stringify({{ ok: false }}) }};
    }}
    """
    res = _run_node(
        _build_sgl_harness(
            """
            // Initially seed state is active with r-042 PAUSED_HITL
            const beforePlanExists = window.TinCanSGL.state.planResult !== null;
            const beforeApproveDisabled = document.getElementById('sglHitlApproveBtn').disabled;

            // refreshData() returns DEFAULT_SGL_GRAPH with the SAME graph_id ('loop:talk-feature-ship')
            await window.TinCanSGL.refreshData();

            const afterPlanResult = window.TinCanSGL.state.planResult;
            const afterRunResult = window.TinCanSGL.state.runResult;
            const afterActiveRunId = window.TinCanSGL.state.activeRunId;
            const afterUsingSeed = window.TinCanSGL.state.usingSeedState;
            const afterApproveDisabled = document.getElementById('sglHitlApproveBtn').disabled;
            const afterAbortDisabled = document.getElementById('sglHitlAbortBtn').disabled;

            // Now execute a live run and confirm subsequent same-ID refreshData preserves the live run
            await window.TinCanSGL.runGraph();
            await window.TinCanSGL.refreshData();
            const liveRunPreserved = window.TinCanSGL.state.runResult ? window.TinCanSGL.state.runResult.run_id : null;
            const liveApproveDisabled = document.getElementById('sglHitlApproveBtn').disabled;

            console.log(JSON.stringify({
              beforePlanExists,
              beforeApproveDisabled,
              afterPlanResult,
              afterRunResult,
              afterActiveRunId,
              afterUsingSeed,
              afterApproveDisabled,
              afterAbortDisabled,
              liveRunPreserved,
              liveApproveDisabled,
            }));
            """,
            fetch_handler_js=fetch_mock,
        )
    )
    assert res["beforePlanExists"] is True
    assert res["beforeApproveDisabled"] is False
    assert res["afterPlanResult"] is None
    assert res["afterRunResult"] is None
    assert res["afterActiveRunId"] is None
    assert res["afterUsingSeed"] is False
    assert res["afterApproveDisabled"] is True
    assert res["afterAbortDisabled"] is True
    assert res["liveRunPreserved"] == "run-live-777"
    assert res["liveApproveDisabled"] is False


def test_http_200_empty_and_null_body_rejected_without_synthetic_fallback() -> None:
    fetch_mock = """
    let __bodyMode = 'empty';
    async function fetch(url, opts) {
      return {
        ok: true,
        status: 200,
        text: async () => {
          if (__bodyMode === 'empty') return '';
          if (__bodyMode === 'whitespace') return '   \\n  ';
          return 'null';
        },
      };
    }
    """
    res = _run_node(
        _build_sgl_harness(
            """
            const skillsBefore = window.TinCanSGL.state.skills.length;

            const planEmpty = await window.TinCanSGL.planGraph();
            window.TinCanSGL.openImportModal();
            document.getElementById('sglImportName').value = 'empty-body-skill';
            document.getElementById('sglImportContent').value = '---\\nname: empty-body-skill\\n---\\n# Body';
            const impEmpty = await window.TinCanSGL.submitImportModal();
            const impEmptyErr = document.getElementById('sglImportError').textContent;

            __bodyMode = 'whitespace';
            const runWs = await window.TinCanSGL.runGraph();

            __bodyMode = 'null';
            const planNull = await window.TinCanSGL.planGraph();
            const impNull = await window.TinCanSGL.submitImportModal();

            console.log(JSON.stringify({
              skillsBefore,
              skillsAfter: window.TinCanSGL.state.skills.length,
              planEmpty,
              impEmpty,
              impEmptyErr,
              runWs,
              planNull,
              impNull,
            }));
            """,
            fetch_handler_js=fetch_mock,
        )
    )
    assert res["skillsAfter"] == res["skillsBefore"]
    assert res["planEmpty"] == {"ok": False, "error": "Invalid non-JSON server response"}
    assert res["impEmpty"] is None
    assert "non-json" in res["impEmptyErr"].lower()
    assert res["runWs"] == {"ok": False, "error": "Invalid non-JSON server response"}
    assert res["planNull"] == {"ok": False, "error": "Invalid non-JSON server response"}
    assert res["impNull"] is None


def test_budget_cap_zero_drag_wp_inspector_refresh_empty_graph_and_resume_500_retry() -> None:
    fetch_mock = """
    let __resumeShouldFail = true;
    async function fetch(url, opts) {
      if (url === '/api/sgl/graphs') {
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({
            ok: true,
            graphs: [
              {
                schema: 'tincan.sgl/v1',
                graph_id: 'loop:zero-budget',
                name: 'Zero Budget Graph',
                max_budget_tincan: 0,
                nodes: [
                  { id: 'n1', kind: 'authored', label: 'Start', position: { x: 48, y: 120 } },
                  { id: 'n2', kind: 'hitl_gate', label: 'Gate', position: { x: 336, y: 120 } }
                ],
                edges: [
                  {
                    id: 'e_n1_n2',
                    from: { node: 'n1', port: 'out' },
                    to: { node: 'n2', port: 'in' },
                    kind: 'hitl',
                    routing: { mode: 'smoothstep', radius: 12, corridor: 'inline', lane: 0, waypoints: [{ x: 240, y: 96 }] },
                    program: {},
                    label: 'GATE'
                  }
                ]
              },
              {
                schema: 'tincan.sgl/v1',
                graph_id: 'loop:empty-nodes',
                name: 'Empty Nodes Graph',
                max_budget_tincan: 0,
                nodes: [],
                edges: []
              }
            ]
          })
        };
      }
      if (url === '/api/sgl/run') {
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({
            ok: true,
            run: {
              run_id: 'run-zb-1',
              graph_id: 'loop:zero-budget',
              status: 'PAUSED_HITL',
              merkle_root: '#zb001',
              paused_at_node: 'n2',
              total_spend_tincan: 0.0,
              saved_tincan: 0.0,
              node_states: {},
              edge_states: {},
              iterations: {}
            }
          })
        };
      }
      if (url.includes('/resume')) {
        if (__resumeShouldFail) {
          return {
            ok: false,
            status: 500,
            text: async () => JSON.stringify({ ok: false, error: 'Transient 500 on resume' })
          };
        }
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({
            ok: true,
            run: {
              run_id: 'run-zb-1',
              graph_id: 'loop:zero-budget',
              status: 'COMPLETED',
              merkle_root: '#zb001',
              paused_at_node: null,
              total_spend_tincan: 0.0,
              saved_tincan: 0.0,
              node_states: {},
              edge_states: {},
              iterations: {}
            }
          })
        };
      }
      return { ok: false, status: 404, text: async () => JSON.stringify({ ok: false }) };
    }
    """
    res = _run_node(
        _build_sgl_harness(
            """
            await window.TinCanSGL.refreshData();
            const capTextZero = document.getElementById('sglBlastCap').textContent;
            const parsedCmdZero = window.TinCanSGL.parseCommandInput('/loop run loop:zero-budget');

            // Select edge and drag its waypoint knob; #sglInspEdgeIr must refresh immediately
            window.TinCanSGL.selectEdge('e_n1_n2');
            const wpG = document.getElementById('edges-waypoints');
            const wpKnob = wpG.children[0];
            wpKnob.dispatchEvent({ type: 'mousedown', altKey: false });
            document.dispatchEvent({ type: 'mousemove', clientX: 312, clientY: 144 });
            const inspIrDuringDrag = document.getElementById('sglInspEdgeIr').textContent;
            document.dispatchEvent({ type: 'mouseup' });

            // Run to reach PAUSED_HITL, hit transient 500 on resume, verify PAUSED_HITL preserved & retryable
            await window.TinCanSGL.runGraph();
            const resumeErr = await window.TinCanSGL.resumeRun('approve');
            const statusAfter500 = window.TinCanSGL.state.runResult.status;
            const approveDisabledAfter500 = document.getElementById('sglHitlApproveBtn').disabled;
            const bannerAfter500 = document.getElementById('sglErrorBanner').textContent;

            __resumeShouldFail = false;
            const resumeRetry = await window.TinCanSGL.resumeRun('approve');
            const statusAfterRetry = window.TinCanSGL.state.runResult.status;
            const bannerHiddenAfterRetry = document.getElementById('sglErrorBanner').classList.contains('hidden');

            // Select empty-nodes graph and verify inspector clears stale title/subtitle
            window.TinCanSGL.selectEdge('e_n1_n2');
            const staleTitleBeforeEmpty = document.getElementById('sglInspTitle').textContent;
            window.TinCanSGL.selectGraph('loop:empty-nodes');
            const titleAfterEmpty = document.getElementById('sglInspTitle').textContent;
            const subAfterEmpty = document.getElementById('sglInspSubtitle').textContent;

            console.log(JSON.stringify({
              capTextZero,
              parsedBudgetZero: parsedCmdZero.budgetCap,
              inspIrDuringDrag,
              resumeErr,
              statusAfter500,
              approveDisabledAfter500,
              bannerAfter500,
              statusAfterRetry,
              bannerHiddenAfterRetry,
              staleTitleBeforeEmpty,
              titleAfterEmpty,
              subAfterEmpty,
            }));
            """,
            fetch_handler_js=fetch_mock,
        )
    )
    assert res["capTextZero"] == "0.0 $TINCAN"
    assert res["parsedBudgetZero"] == 0
    assert '"x": 312' in res["inspIrDuringDrag"]
    assert '"y": 144' in res["inspIrDuringDrag"]
    assert res["resumeErr"] == {"ok": False, "error": "Transient 500 on resume"}
    assert res["statusAfter500"] == "PAUSED_HITL"
    assert res["approveDisabledAfter500"] is False
    assert res["bannerAfter500"] == "Transient 500 on resume"
    assert res["statusAfterRetry"] == "COMPLETED"
    assert res["bannerHiddenAfterRetry"] is True
    assert res["staleTitleBeforeEmpty"] == "e_n1_n2"
    assert res["titleAfterEmpty"] == ""
    assert res["subAfterEmpty"] == ""
