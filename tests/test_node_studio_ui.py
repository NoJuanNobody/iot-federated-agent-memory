"""Unit and JS runtime tests for the 1:1 Nano Banana Gemini Node Studio UI."""

from __future__ import annotations

from collections import Counter
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

WORKTREE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if WORKTREE_DIR not in sys.path:
    sys.path.insert(0, WORKTREE_DIR)

from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI  # noqa: E402
from iot_federated_agent_memory.node_studio_ui import (  # noqa: E402
    AEONIK_PALETTE,
    AVAILABLE_MODELS,
    FILTER_PRESETS,
    LUMINA_ASSETS,
    LUMINA_TEMPLATES,
    MODEL_CAPABILITIES,
    PANORAMIC_ASPECT_RATIOS,
    STANDARD_ASPECT_RATIOS,
    render_node_studio_html,
    render_node_studio_window_html,
)
from iot_federated_agent_memory.window_chrome import (  # noqa: E402
    apply_window_chrome,
    celadonize_classes,
    expand_titlebars,
    legacy_palette_classes,
)


def _extract_inline_script(html: str) -> str:
    m = re.search(
        r'<script\s+id="nodeStudioUiScript"[^>]*>(.*?)</script>',
        html,
        flags=re.DOTALL,
    )
    assert m, "nodeStudioUiScript block must exist"
    return m.group(1)


def test_aeonik_celadon_compliance_and_no_four_quadrant_table() -> None:
    html = render_node_studio_html()
    assert html.startswith("<!doctype html>")
    assert legacy_palette_classes(html) == []
    assert celadonize_classes(html) == html
    for forbidden in ("bg-slate-", "text-cyan-", "bg-cyan-", "bg-emerald-", "bg-zinc-", "bg-gradient-to-"):
        assert forbidden not in html
    for hex_token in ("#ecf1e6", "#f4f8f0", "#ffffff", "#111111", "#4a4a4a", "#5c5c5c", "#107a47"):
        assert hex_token in html.lower()
    assert set(AEONIK_PALETTE.values()) >= {"#ecf1e6", "#f4f8f0", "#ffffff", "#111111", "#107a47"}

    # Must be full-screen infinite dot-grid canvas, NOT the scrapped 4-quadrant layout
    assert "24px 24px" in html
    assert "radial-gradient(" in html
    assert "ns-quad-grid" not in html
    assert "NODE GRAPH · DAG &amp; SERIAL FILTER CHAIN" not in html


def test_top_switcher_hud_left_panel_and_zoom_controls() -> None:
    html = render_node_studio_html()

    # Top-Center Floating View Switcher
    for tab in ("Editor", "Chat", "Library"):
        assert tab in html

    # Empty Canvas State & Drop Overlay
    assert "Canvas Empty" in html
    assert "Use the toolbar below to generate or drag &amp; drop images" in html
    assert "Drop images here" in html

    # Top-Right Floating HUD & Keyboard Shortcuts
    for hud_tok in (
        "⌘/Ctrl held - click node to duplicate",
        "Auto-Layout",
        "[A]",
        "Keys",
        "[i]",
        "Keyboard Shortcuts",
        "Delete / Backspace",
        "⌘/Ctrl + A",
        "Fit view",
        "Invert image selection",
    ):
        assert hud_tok in html

    # Left-Center Floating Pill <-> Lumina Library Drawer
    for left_tok in (
        "nsLeftPillWrap",
        "nsLeftDrawer",
        "Lumina Library",
        "References",
        "DROP OR CLICK",
        "3D Assets (Space)",
        "Search space assets...",
        "Skills Palette",
        "nsSkillPaletteSearch",
        "Scan / Sync Drive",
        "SYNCED",
        "Space + Skills",
        "Asset_Pack_1",
        "Asset_Pack_15",
    ):
        assert left_tok in html

    # Bottom-Left Zoom Controls
    for zoom_id in ("nsZoomInBtn", "nsZoomOutBtn", "nsFitViewBtn"):
        assert f'id="{zoom_id}"' in html


def test_prompt_island_models_capabilities_and_api_config() -> None:
    html = render_node_studio_html()

    for tok in (
        "max-width: 920px",
        "GENERATE MODE",
        "In Conversation",
        "Branching from image",
        "API Configuration",
        "Gemini: Not Set",
        "NanoGPT: Not Set",
        "Custom Gemini Key (optional)",
        "Custom NanoGPT Key (optional)",
        "Select Model",
        "Nano Banana 2.1",
        "Nano Banana Pro",
        "Nano Banana 2",
        "Nano Banana 2 Lite",
        "Describe what you want to generate...",
        "ASPECT",
        "RES",
        "THINK",
        "THOUGHTS",
        "SEARCH",
        "VIA",
        "0/14 refs (Img/Vid/PDF)",
        "0/2",
        "Generate →",
        "/api/nodes/generate",
        "/api/generate",
        "/api/nodes/health",
    ):
        assert tok in html

    for ratio in STANDARD_ASPECT_RATIOS + PANORAMIC_ASPECT_RATIOS:
        assert f'value="{ratio}"' in html

    assert len(AVAILABLE_MODELS) == 4
    assert set(MODEL_CAPABILITIES.keys()) >= {
        "gemini-nano-banana-2.1",
        "gemini-3-pro-image",
        "gemini-3.1-flash-image",
        "gemini-3.1-flash-lite-image",
    }
    assert len(FILTER_PRESETS) == 5
    assert len(LUMINA_TEMPLATES) == 5
    assert len(LUMINA_ASSETS) == 15


def test_render_node_studio_views_and_window_chrome_integration() -> None:
    chat_html = render_node_studio_html(active_view="chat")
    assert 'id="nsConversationView" class="ns-alt-view"' in chat_html
    assert "Conversation Editor" in chat_html

    lib_html = render_node_studio_html(active_view="library")
    assert 'id="nsLibraryView" class="ns-alt-view"' in lib_html
    assert "Asset Library" in lib_html

    win_html = render_node_studio_window_html()
    assert win_html.startswith('<div id="win-nodes" class="mesh-window')
    assert (
        '<!--TC_TITLEBAR {"id": "win-nodes", "title": "Node Studio · Prompt Island, Timeline & Filter Graph", "badge": "NANOGPT + GEMINI"}-->'
        in win_html
    )
    assert legacy_palette_classes(win_html) == []
    assert celadonize_classes(win_html) == win_html

    ns_ids = re.findall(r'(?<![\w-])id="([^"]+)"', win_html)
    assert len(ns_ids) >= 40
    assert len(ns_ids) == len(set(ns_ids))

    mesh_counts = Counter(re.findall(r'(?<![\w-])id="([^"]+)"', MESH_OS_HTML_UI))
    duplicates = [eid for eid in ns_ids if mesh_counts[eid] != 1]
    assert duplicates == []

    expanded = expand_titlebars(win_html)
    assert "<!--TC_TITLEBAR" not in expanded
    assert "NANOGPT + GEMINI" in expanded

    page = f"<!doctype html><html><head></head><body>{win_html}</body></html>"
    chromed = apply_window_chrome(page)
    assert 'id="tc-celadon"' in chromed
    assert "<!--TC_TITLEBAR" not in chromed
    assert apply_window_chrome(chromed) == chromed


def test_inline_js_syntax_and_studio_interactions_in_node() -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not available for JS check")

    html = render_node_studio_html()
    script = _extract_inline_script(html)

    proc = subprocess.run(
        [node_bin, "--check"],
        input=script,
        text=True,
        capture_output=True,
        check=False,
    )
    assert proc.returncode == 0, f"JS syntax error: {proc.stderr}"

    harness = f"""
const elements = new Map();
function makeEl(id) {{
  const el = {{
    id,
    textContent: "",
    innerHTML: "",
    value: "",
    placeholder: "",
    disabled: false,
    dataset: {{}},
    style: {{}},
    attributes: {{}},
    scrollHeight: 50,
    _classes: new Set(),
    classList: {{
      toggle(c, force) {{
        if (force === undefined) {{
          if (el._classes.has(c)) {{ el._classes.delete(c); return false; }}
          el._classes.add(c); return true;
        }}
        if (force) el._classes.add(c); else el._classes.delete(c);
        return !!force;
      }},
      add(c) {{ el._classes.add(c); }},
      remove(c) {{ el._classes.delete(c); }},
      contains(c) {{ return el._classes.has(c); }}
    }},
    setAttribute(k, v) {{ el.attributes[k] = String(v); }},
    addEventListener() {{}},
    querySelectorAll() {{ return []; }},
    focus() {{}},
    getBoundingClientRect() {{ return {{ left: 0, top: 0, width: 1200, height: 800 }}; }}
  }};
  return el;
}}
[
  "nsDotCanvas", "nsEmptyState", "nsCanvasWorld", "nsEdgesSvg", "nsNodesLayer",
  "nsSelectionBox", "nsDropOverlay", "nsConversationView", "nsLibraryView",
  "nsLibraryViewGrid", "nsCopyIndicator", "nsAutoLayoutBtn", "nsShortcutsBtn",
  "nsShortcutsPopover", "nsLeftPillWrap", "nsLeftDrawer", "nsAssetSearchInput",
  "nsLibAssetGrid", "nsLibTemplateList", "nsNewTemplateBtn", "nsModePill",
  "nsConvPill", "nsBranchPill", "nsApiBtn", "nsApiMenu", "nsApiGeminiStatus",
  "nsApiNanogptStatus", "nsApiSourceText", "nsApiClearBtn", "nsGeminiKeyInput",
  "nsNanogptKeyInput", "nsModelBtn", "nsModelBtnLabel", "nsModelMenu",
  "nsRefsStrip", "nsRefsRow", "nsPromptInput", "nsAttachTrigger", "nsFileInput",
  "nsAspectSelect", "nsAspectVal", "nsResWrap", "nsResSelect", "nsResVal",
  "nsThinkWrap", "nsThinkSelect", "nsThinkVal", "nsThoughtsBtn",
  "nsSearchWrap", "nsSearchSelect", "nsSearchVal", "nsViaVal", "nsRefCounter",
  "nsActiveRunsCount", "nsGenerateBtn", "nsResponseToast"
].forEach((id) => elements.set(id, makeEl(id)));

global.window = {{
  innerWidth: 1280,
  innerHeight: 800,
  location: {{ href: "http://localhost:8000/nodes", search: "" }},
  addEventListener() {{}}
}};
global.document = {{
  readyState: "complete",
  getElementById(id) {{ return elements.get(id) || null; }},
  querySelectorAll() {{ return []; }},
  addEventListener() {{}},
  createElement() {{ return makeEl("tmp"); }},
  body: {{ appendChild() {{}}, removeChild() {{}} }}
}};
global.fetch = () => Promise.resolve({{ ok: true, json: async () => ({{ ok: true, hasServerKey: true, hasGeminiKey: true, hasNanogptKey: true }}) }});

{script}

const api = window.TinCanNodeStudio;
const out = {{}};

// Initial mode
out.initialMode = elements.get("nsModePill").textContent;

// Spawn 2 assets -> edit -> merge
api.spawnAssetNode("asset-0");
api.addNodeAsRef(api.getState().nodes[0].id);
out.editMode = elements.get("nsModePill").textContent;

api.spawnAssetNode("asset-1");
api.addNodeAsRef(api.getState().nodes[1].id);
out.mergeMode = elements.get("nsModePill").textContent;

// Toggle non-destructive filter on node
const firstId = api.getState().nodes[0].id;
api.toggleNodeFilter(firstId, "kodak_2383");
out.nodeFilterOn = !!api.getState().nodes[0].filters.kodak_2383;

// Duplicate & auto-layout with 3 nodes
api.duplicateNode(firstId);
out.nodeCountAfterDup = api.getState().nodes.length;
api.autoLayout();
out.autoLayoutHidden = elements.get("nsAutoLayoutBtn").classList.contains("hidden");

// Model capability switching (Pro -> 1:1 resets panoramic 1:8, Lite -> 1K)
api.updateConfig("aspectRatio", "1:8");
out.panoAspect = api.getState().aspectRatio;
api.selectModel("gemini-3-pro-image");
out.proAspectFallback = api.getState().aspectRatio;
api.selectModel("gemini-3.1-flash-lite-image");
out.liteRes = api.getState().resolution;

// Left panel expand/collapse & template apply
api.toggleLeftPanel(true);
out.drawerVisible = !elements.get("nsLeftDrawer").classList.contains("hidden");
api.applyTemplate("t1");
out.appliedPrompt = elements.get("nsPromptInput").value;

// Clear selection resets to GENERATE MODE
api.clearSelection();
out.clearedMode = elements.get("nsModePill").textContent;

console.log(JSON.stringify(out));
"""
    run_res = subprocess.run(
        [node_bin, "-e", harness],
        text=True,
        capture_output=True,
        check=False,
    )
    assert run_res.returncode == 0, f"Node runtime failed: {run_res.stderr}"
    res = json.loads(run_res.stdout.strip())
    assert res["initialMode"] == "GENERATE MODE"
    assert res["editMode"] == "EDIT MODE"
    assert res["mergeMode"] == "MERGE MODE"
    assert res["nodeFilterOn"] is True
    assert res["nodeCountAfterDup"] == 3
    assert res["autoLayoutHidden"] is False
    assert res["panoAspect"] == "1:8"
    assert res["proAspectFallback"] == "1:1"
    assert res["liteRes"] == "1K"
    assert res["drawerVisible"] is True
    assert "Tokyo" in res["appliedPrompt"]
    assert res["clearedMode"] == "GENERATE MODE"


def test_m5_preserved_uncommitted_css_and_new_unique_ids() -> None:
    html = render_node_studio_html()
    win_html = render_node_studio_window_html()

    # Preserve uncommitted .tc-ns-host CSS overrides & #nsCopyIndicator placement
    assert "height: min(700px, calc(100vh - 140px));" in win_html
    assert ".tc-ns-host.popout-fullscreen .window-body" in win_html
    assert '</div>\n    <div id="nsCopyIndicator" class="ns-copy-indicator hidden">' in win_html

    # Required M5 IDs exist & have zero collisions with MESH_OS_HTML_UI
    for req_id in (
        "nsNodeTransformPopover",
        "nsUndoBtn",
        "nsRedoBtn",
        "nsSnapToggle",
        "nsCropOverlay",
        "nsLightboxCropBtn",
        "nsCropBox",
        "nsCropApplyBtn",
        "nsCropResetBtn",
    ):
        assert f'id="{req_id}"' in html
        assert f'id="{req_id}"' in win_html

    assert legacy_palette_classes(win_html) == []
    assert celadonize_classes(win_html) == win_html


def test_m5_resize_undo_transform_dpr_and_library_thumbs_in_node_vm() -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not available for JS runtime check")

    html = render_node_studio_html()
    script = _extract_inline_script(html)

    vm_runner = r"""
const vm = require("vm");

function makeEl(id, tagName) {
  const classes = new Set();
  if (
    id === "nsNodeTransformPopover" ||
    id === "nsImageLightboxModal" ||
    id === "nsSplatViewerModal" ||
    id === "nsMeshViewerModal" ||
    id === "nsCropOverlay" ||
    id === "nsCropToolbar" ||
    id === "nsCopyIndicator" ||
    id === "nsResponseToast" ||
    id === "nsFloatingTerminal" ||
    id === "nsSlashRouterPopover" ||
    id === "nsActiveSlashPill"
  ) {
    classes.add("hidden");
  }
  const styleProps = {};
  const el = {
    id,
    tagName: (tagName || "DIV").toUpperCase(),
    textContent: "",
    innerHTML: "",
    value: "",
    src: "",
    alt: "",
    width: 300,
    height: 164,
    clientWidth: 300,
    clientHeight: 164,
    disabled: false,
    dataset: {},
    attributes: {},
    children: [],
    style: new Proxy(styleProps, {
      set(t, k, v) { t[k] = v; return true; },
      get(t, k) {
        if (k === "setProperty") return (prop, val) => { t[prop] = String(val); };
        if (k === "getPropertyValue") return (prop) => t[prop] || "";
        return t[k];
      }
    }),
    classList: {
      toggle(c, force) {
        if (force === undefined) {
          if (classes.has(c)) { classes.delete(c); return false; }
          classes.add(c); return true;
        }
        if (force) classes.add(c); else classes.delete(c);
        return !!force;
      },
      add(c) { classes.add(c); },
      remove(c) { classes.delete(c); },
      contains(c) { return classes.has(c); }
    },
    setAttribute(k, v) { el.attributes[k] = String(v); },
    removeAttribute(k) { delete el.attributes[k]; },
    addEventListener(type, fn) {
      if (!el._listeners) el._listeners = {};
      if (!el._listeners[type]) el._listeners[type] = [];
      el._listeners[type].push(fn);
    },
    querySelectorAll(sel) {
      if (el._querySelectorAll) return el._querySelectorAll(sel);
      return [];
    },
    appendChild(child) { child.parentNode = el; el.children.push(child); },
    removeChild(child) { el.children = el.children.filter((c) => c !== child); child.parentNode = null; },
    focus() {},
    click() {},
    getContext() {
      return {
        clearRect() {}, fillRect() {}, beginPath() {}, moveTo() {}, lineTo() {},
        stroke() {}, arc() {}, fill() {}, drawImage() {},
        fillStyle: "", strokeStyle: "", lineWidth: 1
      };
    },
    getBoundingClientRect() {
      return { left: 0, top: 0, width: el.clientWidth || 1200, height: el.clientHeight || 800 };
    }
  };
  return el;
}

const elements = new Map();
[
  "nsStudioStage", "nsDotCanvas", "nsEmptyState", "nsCanvasWorld", "nsEdgesSvg", "nsNodesLayer",
  "nsSelectionBox", "nsDropOverlay", "nsConversationView", "nsLibraryView", "nsLibraryViewGrid",
  "nsCopyIndicator", "nsAutoLayoutBtn", "nsShortcutsBtn", "nsShortcutsPopover",
  "nsUndoBtn", "nsRedoBtn", "nsSnapToggle", "nsSnapToggleState",
  "nsNodeTransformPopover", "nsTransformNodeTitle", "nsTransformProbeMeta",
  "nsTransformAspectSelect", "nsTransformAspectLockBtn", "nsTransformWidthInput",
  "nsTransformHeightInput", "nsTransformFitSelect", "nsTransformFormatSelect",
  "nsTransformQualityInput", "nsTransformQualityVal", "nsTransformApplyGraphBtn",
  "nsTransformSaveCopyBtn", "nsTransformOverwriteBtn", "nsTransformExportBtn", "nsTransformCloseBtn",
  "nsLeftPillWrap", "nsLeftDrawer", "nsAssetSearchInput", "nsLibAssetGrid",
  "nsLibTemplateList", "nsNewTemplateBtn", "nsModePill", "nsConvPill", "nsBranchPill",
  "nsApiBtn", "nsApiMenu", "nsApiGeminiStatus", "nsApiNanogptStatus", "nsApiSourceText",
  "nsApiClearBtn", "nsGeminiKeyInput", "nsNanogptKeyInput", "nsModelBtn", "nsModelBtnLabel",
  "nsModelMenu", "nsRefsStrip", "nsRefsRow", "nsPromptInput", "nsAttachTrigger", "nsFileInput",
  "nsAspectWrap", "nsAspectSelect", "nsAspectVal", "nsResWrap", "nsResSelect", "nsResVal",
  "nsThinkWrap", "nsThinkSelect", "nsThinkVal", "nsThoughtsBtn",
  "nsSearchWrap", "nsSearchSelect", "nsSearchVal", "nsViaVal", "nsViaSelect", "nsRefCounter",
  "nsActiveRunsCount", "nsGenerateBtn", "nsResponseToast",
  "nsImageLightboxModal", "nsLightboxTitle", "nsLightboxMeta", "nsLightboxCounter",
  "nsLightboxZoomBtn", "nsLightboxCropBtn", "nsLightboxUseRefBtn", "nsLightboxPopOutBtn",
  "nsLightboxDownloadBtn", "nsLightboxCloseBtn", "nsLightboxStage", "nsLightboxPrevBtn",
  "nsLightboxImg", "nsLightboxNextBtn", "nsLightboxStrip",
  "nsCropOverlay", "nsCropGridCanvas", "nsCropBox", "nsCropToolbar", "nsCropAspectSelect",
  "nsCropRatioInfo", "nsCropResetBtn", "nsCropApplyBtn",
  "nsSplatViewerModal", "nsSplatModalTitle", "nsSplatModalMeta", "nsSplatModalCanvas", "nsSplatViewerBadge"
].forEach((id) => elements.set(id, makeEl(id, id.endsWith("Canvas") ? "CANVAS" : "DIV")));

// Live node elements registry for in-place DOM identity verification
const liveNodeEls = new Map();
const docListeners = {};
const observedElements = [];
const fetchCalls = [];
const mockGraphs = new Map();
const mockSpaceFiles = new Map([
  ["/images/hero.png", { sha256: "imgsha1", width: 1600, height: 1200, modality: "image" }],
  ["/images/unprobed.png", { sha256: "unprobedsha777", width: 1024, height: 512, modality: "image" }],
  ["/images/unprobed_direct.png", { sha256: "directsha888", width: 800, height: 600, modality: "image" }],
  ["/videos/clip.mp4", { sha256: "vidsha1", width: 1920, height: 1080, modality: "video" }],
  ["/audio/score.wav", { sha256: "audsha555", duration_sec: 12.5, modality: "audio" }],
  ["/models3d/mesh.glb", { sha256: "glbsha333", vertex_count: 1420, modality: "model3d" }]
]);
const createdDownloads = [];
let delayProbeOnce = false;
let resolveDelayedProbe = null;
let bodyEl = makeEl("body", "BODY");

class MockResizeObserver {
  constructor(cb) { this.cb = cb; }
  observe(target) {
    observedElements.push(target);
    this.cb([{ target, contentRect: { width: target.clientWidth || 300, height: target.clientHeight || 164 } }]);
  }
  disconnect() {}
}

class MockImage {
  set src(val) {
    this._src = val;
    this.naturalWidth = 4096;
    this.naturalHeight = 2048;
    this.width = 4096;
    this.height = 2048;
    if (typeof this.onload === "function") this.onload();
  }
  get src() { return this._src || ""; }
}

const splatCanvasEl = makeEl("nsSplatCanvas-atlas-1", "CANVAS");
splatCanvasEl.dataset = { splatNodeId: "atlas-1" };
splatCanvasEl.clientWidth = 320;
splatCanvasEl.clientHeight = 164;
const meshCanvasEl = makeEl("nsMeshWire-1", "CANVAS");
meshCanvasEl.dataset = { meshNodeId: "mesh-1" };
meshCanvasEl.clientWidth = 300;
meshCanvasEl.clientHeight = 164;
const audioCanvasEl = makeEl("nsAudioWave-1", "CANVAS");
audioCanvasEl.dataset = { audioNodeId: "aud-1" };
audioCanvasEl.clientWidth = 296;
audioCanvasEl.clientHeight = 44;

const sandbox = {
  console,
  Math,
  Number,
  String,
  Boolean,
  Array,
  Object,
  JSON,
  Set,
  Map,
  Promise,
  RegExp,
  Date,
  URLSearchParams,
  encodeURIComponent,
  decodeURIComponent,
  parseInt,
  parseFloat,
  isNaN,
  isFinite,
  setTimeout,
  clearTimeout,
  setInterval,
  clearInterval,
  ResizeObserver: MockResizeObserver,
  Image: MockImage,
  Blob: class MockBlob { constructor(parts, opts) { this.parts = parts; this.type = opts && opts.type; this.size = 128; } },
  URL: {
    createObjectURL() { return "blob:mock-url"; },
    revokeObjectURL() {}
  },
  window: {
    innerWidth: 1280,
    innerHeight: 800,
    devicePixelRatio: 2,
    location: { href: "http://localhost:8013/nodes", search: "" },
    addEventListener() {}
  },
  document: {
    readyState: "complete",
    body: bodyEl,
    getElementById(id) {
      if (elements.has(id)) return elements.get(id);
      if (String(id).startsWith("nsCanvasNode-")) {
        const nid = String(id).slice("nsCanvasNode-".length);
        return liveNodeEls.get(nid) || null;
      }
      return null;
    },
    querySelectorAll(sel) {
      if (sel === ".ns-splat-canvas") return [splatCanvasEl];
      if (sel === ".ns-mesh-wire-canvas") return [meshCanvasEl];
      if (sel === ".ns-audio-wave-canvas") return [audioCanvasEl];
      return [];
    },
    addEventListener(type, fn) {
      if (!docListeners[type]) docListeners[type] = [];
      docListeners[type].push(fn);
    },
    createElement(tag) {
      const el = makeEl("tmp-" + tag, tag);
      if (String(tag).toLowerCase() === "a") {
        el.click = () => { createdDownloads.push(el.download || ""); };
      }
      if (String(tag).toLowerCase() === "canvas") {
        el.getContext = () => ({
          drawImage() {}, clearRect() {}, fillRect() {}, beginPath() {}, moveTo() {}, lineTo() {}, stroke() {}, arc() {}, fill() {}
        });
        el.toDataURL = (mime) => "data:" + (mime || "image/jpeg") + ";base64,RE9XTlNDQUxFRA==";
      }
      return el;
    }
  },
  fetch(url, opts) {
    const method = (opts && opts.method) || "GET";
    const body = opts && opts.body ? JSON.parse(opts.body) : null;
    fetchCalls.push({ url: String(url), method, body });
    if (url === "/api/nodes/graph" && method === "POST" && body && body.path) {
      mockGraphs.set(body.path, body.graph);
      return Promise.resolve({ ok: true, status: 200, json: async () => ({ ok: true, path: body.path }) });
    }
    if (String(url).startsWith("/api/nodes/graph?")) {
      const m = String(url).match(/path=([^&]+)/);
      const p = m ? decodeURIComponent(m[1]) : "";
      if (!mockGraphs.has(p)) return Promise.resolve({ ok: false, status: 404, json: async () => ({ ok: false }) });
      return Promise.resolve({ ok: true, status: 200, json: async () => ({ ok: true, path: p, graph: mockGraphs.get(p) }) });
    }
    if (url === "/api/media/probe") {
      const rec = mockSpaceFiles.get(body.path);
      if (!rec) return Promise.resolve({ ok: false, status: 404, json: async () => ({ ok: false, error: "Not found" }) });
      const payload = {
        ok: true,
        path: body.path,
        probe: Object.assign({ modality: rec.modality, sha256: rec.sha256 }, rec)
      };
      if (delayProbeOnce) {
        delayProbeOnce = false;
        return new Promise((resolve) => {
          resolveDelayedProbe = () => resolve({ ok: true, status: 200, json: async () => payload });
        });
      }
      return Promise.resolve({ ok: true, status: 200, json: async () => payload });
    }
    if (url === "/api/media/transform") {
      const rec = mockSpaceFiles.get(body.path);
      const curSha = rec ? rec.sha256 : "unknown";
      if (body.mode === "metadata_only") {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            ok: true,
            mode: "metadata_only",
            path: body.path,
            sha256: curSha,
            raw_url: "/api/space/file?raw=1&path=" + encodeURIComponent(body.path),
            probe: rec ? Object.assign({}, rec) : {}
          })
        });
      }
      if (body.mode === "overwrite") {
        if (!body.expected_sha256 || body.expected_sha256 !== curSha) {
          return Promise.resolve({
            ok: false,
            status: 409,
            json: async () => ({
              ok: false,
              error: "Conflict: expected_sha256 / If-Match does not match current file SHA-256.",
              expected_sha256: body.expected_sha256 || null,
              current_sha256: curSha
            })
          });
        }
      }
      const fmt = (body.spec && body.spec.output_format) || (rec && rec.modality === "audio" ? "wav" : (rec && rec.modality === "video" ? "mp4" : (rec && rec.modality === "model3d" ? "glb" : "webp")));
      const newSha = "txsha_" + fmt + "_" + body.mode;
      let outPath = body.path;
      if (body.mode === "save_copy") {
        const dotIdx = body.path.lastIndexOf(".");
        const stem = dotIdx !== -1 ? body.path.slice(0, dotIdx) : body.path;
        outPath = stem + "_tx." + fmt;
        if (body.path === "/images/hero.png") outPath = "/images/hero_1280x720.webp";
      } else if (body.mode === "overwrite" && rec) {
        rec.sha256 = newSha;
      }
      const outProbe = {};
      if (rec && (rec.modality === "image" || rec.modality === "video")) {
        outProbe.width = (body.spec && body.spec.target_width) || rec.width || 1280;
        outProbe.height = (body.spec && body.spec.target_height) || rec.height || 720;
      } else if (rec && rec.modality === "audio") {
        outProbe.duration_sec = 12.5;
        outProbe.waveform_peaks = [0.3, 0.7, 0.4];
      } else if (rec && rec.modality === "model3d") {
        outProbe.vertex_count = 1420;
      }
      return Promise.resolve({
        ok: true,
        status: 200,
        json: async () => ({
          ok: true,
          mode: body.mode,
          path: outPath,
          sha256: newSha,
          raw_url: "/api/space/file?raw=1&path=" + encodeURIComponent(outPath),
          probe: outProbe
        })
      });
    }
    if (url === "/api/media/export") {
      return Promise.resolve({
        ok: true,
        status: 200,
        blob: async () => new sandbox.Blob(["exported"], { type: "image/webp" })
      });
    }
    if (url === "/api/nodes/generate") {
      return Promise.resolve({
        ok: true,
        status: 200,
        json: async () => ({
          ok: true,
          modality: "image",
          node: {
            id: "gen-16-9",
            data: {
              content: { imageUrl: "data:image/png;base64,R0lGOD==" },
              metadata: { model: "gemini-nano-banana-2.1", prompt: body.prompt, aspectRatio: body.config.aspectRatio }
            }
          }
        })
      });
    }
    return Promise.resolve({ ok: true, status: 200, json: async () => ({ ok: true }) });
  }
};
sandbox.global = sandbox;
sandbox.self = sandbox;

const scriptCode = __SCRIPT_JSON__;
vm.runInNewContext(scriptCode, sandbox);

(async () => {
  const api = sandbox.window.TinCanNodeStudio;
  const st = api.getState();
  const out = {};

  // 1. Zoom-invariant --ns-zoom clamping: 1 / clamp(0.5, state.zoom, 2.0)
  st.zoom = 0.25; api.zoomIn(); // triggers zoom or call fitView/zoomBy
  st.zoom = 0.25;
  const canvasWheel = elements.get("nsDotCanvas")._listeners.wheel || [];
  // test via zoomBy/fitView or direct apply via zoomOut/zoomIn
  api.fitView(); // resets zoom to 1 when empty
  out.zoom1Css = elements.get("nsCanvasWorld").style["--ns-zoom"];
  st.zoom = 0.5;
  // zoomBy(1.0001) skips if same, so adjust slightly or zoomOut from 1
  st.zoom = 0.25; api.zoomOut(); // 0.25*0.87=0.2175 -> clamped 0.5 -> inv = 2
  out.zoomLowInv = elements.get("nsCanvasWorld").style["--ns-zoom"];
  st.zoom = 2.5; api.zoomIn(); // >2.0 -> clamped 2.0 -> inv = 0.5
  out.zoomHighInv = elements.get("nsCanvasWorld").style["--ns-zoom"];
  st.zoom = 1.0;

  // 2. Initial spawned dimensions match active aspectRatio (16:9)
  api.updateConfig("aspectRatio", "16:9");
  const omni169 = api.runTerminalCommand("/image --aspect 16:9 Wide sunset");
  await omni169;
  const spawned169 = st.nodes[st.nodes.length - 1];
  out.spawn169Ratio = Number((spawned169.width / spawned169.height).toFixed(2));
  out.spawn169Locked = spawned169.aspectLocked;

  // 3. Seed video, image, mesh3d, audio, atlas nodes with live DOM placeholders
  st.nodes = [
    {
      id: "vid-live",
      type: "VIDEO",
      modality: "video",
      morphingStatus: "video",
      label: "Live Video",
      x: 100, y: 100, width: 320, height: 180,
      aspectLocked: true,
      naturalWidth: 1920, naturalHeight: 1080,
      transform: {},
      content: { videoUrl: "/api/space/file?raw=1&path=%2Fvideos%2Fclip.mp4", vfsPath: "/videos/clip.mp4" },
      metadata: { model: "kling-4.0", vfsPath: "/videos/clip.mp4", sha256: "vidsha1" },
      filters: {}
    },
    {
      id: "img-hero",
      type: "GENERATED",
      modality: "image",
      morphingStatus: "image",
      label: "Hero Image",
      x: 500, y: 100, width: 320, height: 240,
      aspectLocked: true,
      naturalWidth: 1600, naturalHeight: 1200,
      transform: {},
      content: { imageUrl: "/api/space/file?raw=1&path=%2Fimages%2Fhero.png", vfsPath: "/images/hero.png" },
      metadata: { model: "gemini-nano-banana-2.1", vfsPath: "/images/hero.png", sha256: "imgsha1" },
      filters: {}
    },
    {
      id: "aud-1",
      type: "AUDIO",
      modality: "audio",
      morphingStatus: "audio",
      label: "Score",
      x: 100, y: 400, width: 320, height: 256,
      aspectLocked: false,
      naturalWidth: null, naturalHeight: null,
      transform: {},
      content: { audioUrl: "data:audio/wav;base64,UklGRg==", waveformPeaks: [0.2, 0.8, 0.5, 0.9] },
      metadata: { model: "google/lyria-3.5" },
      filters: {}
    },
    {
      id: "atlas-1",
      type: "ATLAS",
      modality: "atlas",
      morphingStatus: "omni",
      label: "Splat",
      x: 500, y: 400, width: 340, height: 348,
      aspectLocked: true,
      naturalWidth: null, naturalHeight: null,
      transform: {},
      content: {},
      metadata: { model: "worldlabs/atlas-v2" },
      filters: {}
    },
    {
      id: "mesh-1",
      type: "3D",
      modality: "3d",
      morphingStatus: "mesh3d",
      label: "Mesh",
      x: 900, y: 400, width: 320, height: 326,
      aspectLocked: true,
      naturalWidth: null, naturalHeight: null,
      transform: {},
      content: { glbB64: "Z2xURg==" },
      metadata: { model: "hyper3d/rodin-v2.5" },
      filters: {}
    }
  ];

  // Register live DOM proxies for vid-live and img-hero so we verify in-place mutation & element identity!
  const vidTagSentinel = { tagName: "VIDEO", style: {} };
  const imgTagSentinel = { tagName: "IMG", style: {} };
  const vidLiveEl = makeEl("nsCanvasNode-vid-live", "DIV");
  vidLiveEl._querySelectorAll = (sel) => (sel.includes("video") ? [vidTagSentinel] : []);
  const imgHeroEl = makeEl("nsCanvasNode-img-hero", "DIV");
  imgHeroEl._querySelectorAll = (sel) => (sel.includes("img") ? [imgTagSentinel] : []);
  liveNodeEls.set("vid-live", vidLiveEl);
  liveNodeEls.set("img-hero", imgHeroEl);

  api.renderLibraryViewGrid();
  api.mountAllSplatCanvases();
  api.mountAllMeshPreviews();
  // Also trigger audio waveform & modal splat DPR ResizeObserver
  api.openSplatViewer("atlas-1");
  api.closeSplatViewer();

  // Check 8-handle markup & DPR ResizeObserver backing store (dpr=2)
  api.switchView("nodes");
  // Trigger renderNodes once via selectAllNodes then clearSelection
  api.selectAllNodes();
  const renderedHtml = elements.get("nsNodesLayer").innerHTML;
  out.has8Handles = ["nw", "n", "ne", "e", "se", "s", "sw", "w"].every((d) =>
    renderedHtml.includes('data-resize-dir="' + d + '"')
  );
  out.splatDprW = splatCanvasEl.width;
  out.meshDprW = meshCanvasEl.width;
  out.audioDprW = audioCanvasEl.width;
  out.modalSplatObserved = observedElements.some((el) => el.id === "nsSplatModalCanvas");

  // Check #nsLibraryView /api/media/preview URLs for .space-backed image & video
  const libHtml = elements.get("nsLibraryViewGrid").innerHTML;
  out.libHasImgPreview = libHtml.includes("/api/media/preview?") && libHtml.includes("hero.png");
  out.libHasVidPreview = libHtml.includes("/api/media/preview?") && libHtml.includes("clip.mp4");

  // 4. Aspect-locked corner SE drag on vid-live (16:9) vs Shift freeform + in-place DOM identity + body.tc-dragging-window
  st.selectedIds = ["vid-live"];
  st.zoom = 1.0;
  const canvasMousedown = elements.get("nsDotCanvas")._listeners.mousedown || [];
  const fireMouseDown = (nid, dir, cx, cy, extra) => {
    canvasMousedown.forEach((fn) => fn(Object.assign({
      clientX: cx, clientY: cy, preventDefault() {}, stopPropagation() {},
      target: { closest(sel) { return sel === ".ns-resize-handle" ? { dataset: { resizeNodeId: nid, resizeDir: dir } } : null; } }
    }, extra || {})));
  };
  const fireMouseMove = (cx, cy, extra) => {
    (docListeners.mousemove || []).forEach((fn) => fn(Object.assign({ clientX: cx, clientY: cy }, extra || {})));
  };
  const fireMouseUp = () => {
    (docListeners.mouseup || []).forEach((fn) => fn({}));
  };

  const vidNode = st.nodes.find((n) => n.id === "vid-live");
  const imgNode = st.nodes.find((n) => n.id === "img-hero");

  fireMouseDown("vid-live", "se", 100, 100);
  out.draggingBodyClassOn = bodyEl.classList.contains("tc-dragging-window");
  fireMouseMove(260, 140, { shiftKey: false });
  out.lockedCornerW = vidNode.width;
  out.lockedCornerH = vidNode.height;
  out.inPlaceStyleW = vidLiveEl.style.width;
  out.videoElementIdentityPreserved = vidLiveEl._querySelectorAll("video")[0] === vidTagSentinel;
  fireMouseUp();
  out.draggingBodyClassOff = !bodyEl.classList.contains("tc-dragging-window");

  // Shift toggles freeform on corner drag
  fireMouseDown("vid-live", "se", 100, 100);
  fireMouseMove(200, 220, { shiftKey: true });
  out.shiftFreeformW = vidNode.width;
  out.shiftFreeformH = vidNode.height;
  fireMouseUp();

  // NW handle moves x/y inversely while resizing
  const preNwX = imgNode.x, preNwY = imgNode.y, preNwW = imgNode.width, preNwH = imgNode.height;
  st.selectedIds = ["img-hero"];
  fireMouseDown("img-hero", "nw", 500, 500);
  fireMouseMove(460, 470, { shiftKey: true });
  out.nwMovedLeft = imgNode.x < preNwX && imgNode.width > preNwW;
  out.nwMovedUp = imgNode.y < preNwY && imgNode.height > preNwH;
  fireMouseUp();

  // Edge handle ('e') single-axis reflow updates fit_mode + live objectFit CSS
  const preEdgeH = imgNode.height;
  fireMouseDown("img-hero", "e", 500, 500);
  fireMouseMove(560, 580);
  out.edgeSingleAxis = imgNode.height === preEdgeH && imgNode.width > preNwW;
  out.edgeFitCss = imgTagSentinel.style.objectFit;
  fireMouseUp();

  // 5. 24px grid snap (#nsSnapToggle) + Alt bypass
  api.toggleSnapToGrid(true);
  out.snapBtnActive = elements.get("nsSnapToggle").classList.contains("is-active");
  fireMouseDown("img-hero", "e", 500, 500);
  fireMouseMove(500 + 13, 500); // snapped to 24px multiple
  out.snappedMultiple24 = imgNode.width % 24 === 0;
  fireMouseMove(500 + 13, 500, { altKey: true }); // Alt bypasses snap!
  out.altBypassedSnap = imgNode.width % 24 !== 0;
  fireMouseUp();
  api.toggleSnapToGrid(false);

  // 6. Multi-select proportional resize + edge-handle sibling objectFit & fit_mode refresh
  st.selectedIds = ["vid-live", "img-hero"];
  const vidW0 = vidNode.width, imgW0 = imgNode.width;
  imgNode.transform = Object.assign({}, imgNode.transform || {}, { fit_mode: "" });
  delete imgNode.transform.fit_mode;
  imgTagSentinel.style.objectFit = "";
  fireMouseDown("vid-live", "e", 200, 200);
  fireMouseMove(300, 200, { shiftKey: true });
  out.multiSelectBothScaled = vidNode.width > vidW0 && imgNode.width > imgW0;
  out.multiSelectSiblingFitMode = imgNode.transform && imgNode.transform.fit_mode;
  out.multiSelectSiblingObjectFit = imgTagSentinel.style.objectFit;
  fireMouseUp();

  // 7. Cmd/Ctrl+Z undo & Cmd/Ctrl+Shift+Z redo (and ignored inside input/textarea)
  const wBeforeUndo = vidNode.width;
  const fireKey = (opts) => {
    (docListeners.keydown || []).forEach((fn) => fn(Object.assign({ preventDefault() {} }, opts)));
  };
  // Ignored when target is INPUT
  fireKey({ metaKey: true, key: "z", target: { tagName: "INPUT" } });
  out.undoIgnoredInInput = vidNode.width === wBeforeUndo;
  // Works on canvas
  fireKey({ metaKey: true, key: "z", target: { tagName: "DIV" } });
  out.undoRestoredWidth = (api.getState().nodes.find((n) => n.id === "vid-live") || {}).width === vidW0;
  fireKey({ metaKey: true, shiftKey: true, key: "z", target: { tagName: "DIV" } });
  out.redoRestoredWidth = (api.getState().nodes.find((n) => n.id === "vid-live") || {}).width === wBeforeUndo;

  // Undo cap at 50 entries
  for (let i = 0; i < 65; i++) api.pushUndoSnapshot();
  out.undoCap50 = st.undoStack.length === 50;

  // 8. Lightbox Crop Mode (#nsLightboxCropBtn / #nsCropOverlay)
  api.openImageLightbox("img-hero", 0);
  api.toggleLightboxCrop(true);
  out.cropOverlayVisible = !elements.get("nsCropOverlay").classList.contains("hidden");
  api.setCropAspect("16:9");
  await api.applyLightboxCrop();
  const imgNodeAfterCrop = api.getState().nodes.find((n) => n.id === "img-hero");
  out.savedCropNorm = imgNodeAfterCrop && imgNodeAfterCrop.transform && imgNodeAfterCrop.transform.crop_norm;

  // 9. #nsNodeTransformPopover + /api/media/transform + /api/media/export
  api.openTransformPopover("img-hero");
  out.transformPopOpen = !elements.get("nsNodeTransformPopover").classList.contains("hidden");
  elements.get("nsTransformWidthInput").value = "1280";
  api.updateTransformField("width", "1280");
  out.linkedHeight = elements.get("nsTransformHeightInput").value;
  await api.saveCopyNodeTransform();
  await api.overwriteNodeTransform();
  await api.exportNodeTransform();
  out.transformCalls = fetchCalls.filter((c) => c.url === "/api/media/transform").map((c) => c.body);
  out.exportCalled = fetchCalls.some((c) => c.url === "/api/media/export");

  // 9b. Gate 2 repair checks:
  // (a) Switching to "original" uses natural 16:9 aspect (1280->720) & clears stale aspect_ratio; switching to "4:3" / "16:9" drives width->height pairing
  elements.get("nsTransformAspectSelect").value = "original";
  api.updateTransformField("aspect", "original");
  elements.get("nsTransformWidthInput").value = "1280";
  api.updateTransformField("width", "1280");
  out.originalLinkedHeight = elements.get("nsTransformHeightInput").value;
  api.applyNodeTransform();
  const imgTxOrig = api.getState().nodes.find((n) => n.id === "img-hero").transform;
  out.originalAspectMode = imgTxOrig.aspect_mode;
  out.originalClearedAspectRatio = imgTxOrig.aspect_ratio === undefined;

  elements.get("nsTransformAspectSelect").value = "4:3";
  api.updateTransformField("aspect", "4:3");
  elements.get("nsTransformWidthInput").value = "1600";
  api.updateTransformField("width", "1600");
  out.preset43Height = elements.get("nsTransformHeightInput").value;

  elements.get("nsTransformAspectSelect").value = "16:9";
  api.updateTransformField("aspect", "16:9");
  elements.get("nsTransformWidthInput").value = "1920";
  api.updateTransformField("width", "1920");
  out.preset169Height = elements.get("nsTransformHeightInput").value;
  api.applyNodeTransform();
  out.presetAppliedAspect = api.getState().nodes.find((n) => n.id === "img-hero").transform.aspect_ratio;

  // (b) Probe hydration on openTransformPopover + stale async completion guard + overwrite without initial sha256
  st.nodes.push({
    id: "unprobed-img",
    type: "GENERATED",
    modality: "image",
    morphingStatus: "image",
    label: "Unprobed",
    x: 100, y: 700, width: 256, height: 256,
    aspectLocked: true,
    naturalWidth: null, naturalHeight: null,
    transform: {},
    content: { imageUrl: "/api/space/file?raw=1&path=%2Fimages%2Funprobed.png", vfsPath: "/images/unprobed.png" },
    metadata: { vfsPath: "/images/unprobed.png" },
    filters: {}
  });
  st.nodes.push({
    id: "unprobed-direct",
    type: "GENERATED",
    modality: "image",
    morphingStatus: "image",
    label: "Direct Overwrite",
    x: 400, y: 700, width: 256, height: 256,
    aspectLocked: true,
    naturalWidth: null, naturalHeight: null,
    transform: {},
    content: { imageUrl: "/api/space/file?raw=1&path=%2Fimages%2Funprobed_direct.png", vfsPath: "/images/unprobed_direct.png" },
    metadata: { vfsPath: "/images/unprobed_direct.png" },
    filters: {}
  });
  api.closeTransformPopover();
  api.openTransformPopover("unprobed-img");
  await (st.nodes.find((n) => n.id === "unprobed-img")._probePromise || Promise.resolve());
  const unprobedAfterOpen = st.nodes.find((n) => n.id === "unprobed-img");
  out.probeHydratedSha = unprobedAfterOpen.metadata && unprobedAfterOpen.metadata.sha256;
  out.probeHydratedNatW = unprobedAfterOpen.naturalWidth;
  out.probeHydratedNatH = unprobedAfterOpen.naturalHeight;
  out.probeHydratedMetaText = elements.get("nsTransformProbeMeta").textContent;

  // Stale async completion guard: open delayed probe on unprobed-stale, then close popover before probe resolves
  st.nodes.push({
    id: "unprobed-stale",
    type: "GENERATED",
    modality: "image",
    morphingStatus: "image",
    label: "Stale Probe",
    x: 700, y: 700, width: 256, height: 256,
    aspectLocked: true,
    naturalWidth: null, naturalHeight: null,
    transform: {},
    content: { vfsPath: "/images/unprobed.png" },
    metadata: { vfsPath: "/images/unprobed.png" },
    filters: {}
  });
  api.closeTransformPopover();
  delayProbeOnce = true;
  api.openTransformPopover("unprobed-stale");
  const stalePromise = st.nodes.find((n) => n.id === "unprobed-stale")._probePromise;
  api.closeTransformPopover();
  elements.get("nsTransformProbeMeta").textContent = "SENTINEL";
  if (resolveDelayedProbe) resolveDelayedProbe();
  await stalePromise;
  const staleNodeAfter = st.nodes.find((n) => n.id === "unprobed-stale");
  out.staleGuardProtectedMeta = elements.get("nsTransformProbeMeta").textContent === "SENTINEL";
  out.staleGuardProtectedNode = !(staleNodeAfter.metadata && staleNodeAfter.metadata.sha256);

  // Lazy fallback inside overwriteNodeTransform() when sha256 is absent
  api.openTransformPopover("unprobed-direct");
  const directNode = st.nodes.find((n) => n.id === "unprobed-direct");
  delete directNode.metadata.sha256;
  directNode._probePromise = null;
  const directOverwriteRes = await api.overwriteNodeTransform();
  out.directOverwriteOk = !!(directOverwriteRes && directOverwriteRes.ok);
  out.directOverwriteSha = directNode.metadata && directNode.metadata.sha256;

  // Verify 409 conflict enforcement when expected_sha256 is mismatched
  const savedDirectSha = directNode.metadata.sha256;
  directNode.metadata.sha256 = "stale_mismatched_sha";
  const conflictOverwriteRes = await api.overwriteNodeTransform();
  out.conflictOverwriteBlocked = !!(conflictOverwriteRes && conflictOverwriteRes.ok === false && conflictOverwriteRes.current_sha256 === savedDirectSha);
  directNode.metadata.sha256 = savedDirectSha;

  // (c) Non-image modalities (video, audio, 3d) output_format, omitted dimensions, raw_url propagation, export ext
  api.closeTransformPopover();
  api.openTransformPopover("vid-live");
  out.vidDefaultFmt = elements.get("nsTransformFormatSelect").value;
  const vidOverwriteRes = await api.overwriteNodeTransform();
  out.vidOverwriteOk = !!(vidOverwriteRes && vidOverwriteRes.ok);
  out.vidUpdatedUrl = st.nodes.find((n) => n.id === "vid-live").content.videoUrl;

  st.nodes.push({
    id: "aud-space",
    type: "AUDIO",
    modality: "audio",
    morphingStatus: "audio",
    label: "Space Score",
    x: 100, y: 1000, width: 320, height: 256,
    aspectLocked: false,
    naturalWidth: null, naturalHeight: null,
    transform: {},
    content: { audioBytesB64: "UklGRg==", vfsPath: "/audio/score.wav" },
    metadata: { model: "google/lyria-3.5", vfsPath: "/audio/score.wav", sha256: "audsha555" },
    filters: {}
  });
  api.closeTransformPopover();
  api.openTransformPopover("aud-space");
  out.audDefaultFmt = elements.get("nsTransformFormatSelect").value;
  out.audWidthDisabled = elements.get("nsTransformWidthInput").disabled === true;
  const audSaveCopyRes = await api.saveCopyNodeTransform();
  const audCopyNode = st.nodes.find((n) => n.id.startsWith("aud-space-copy-"));
  const audTransformReq = fetchCalls.slice().reverse().find((c) => c.url === "/api/media/transform");
  out.audReqOmittedDims = audTransformReq && audTransformReq.body && audTransformReq.body.spec &&
    audTransformReq.body.spec.target_width === undefined && audTransformReq.body.spec.target_height === undefined;
  out.audCopyRawUrl = audCopyNode && audCopyNode.content && audCopyNode.content.audioRawUrl;
  out.audCopyClearedB64 = audCopyNode && audCopyNode.content && audCopyNode.content.audioBytesB64 === undefined;
  createdDownloads.length = 0;
  await api.exportNodeTransform();
  out.audExportFilename = createdDownloads[createdDownloads.length - 1] || "";

  st.nodes.push({
    id: "mesh-space",
    type: "3D",
    modality: "3d",
    morphingStatus: "mesh3d",
    label: "Space Mesh",
    x: 450, y: 1000, width: 320, height: 326,
    aspectLocked: true,
    naturalWidth: null, naturalHeight: null,
    transform: {},
    content: { glbB64: "Z2xURg==", vfsPath: "/models3d/mesh.glb", glbPath: "/models3d/mesh.glb" },
    metadata: { model: "hyper3d/rodin-v2.5", vfsPath: "/models3d/mesh.glb", sha256: "glbsha333" },
    filters: {}
  });
  api.closeTransformPopover();
  api.openTransformPopover("mesh-space");
  out.meshDefaultFmt = elements.get("nsTransformFormatSelect").value;
  await api.overwriteNodeTransform();
  const meshAfterTx = st.nodes.find((n) => n.id === "mesh-space");
  out.meshUpdatedRawUrl = meshAfterTx && meshAfterTx.content && meshAfterTx.content.glbRawUrl;
  out.meshClearedB64 = meshAfterTx && meshAfterTx.content && meshAfterTx.content.glbB64 === undefined;

  // 10. tincan.node_studio.graph.v1 top-level node.transform lossless round-trip + legacy hydration
  const serialized = api.serializeGraphState();
  const serImg = serialized.nodes.find((n) => n.id === "img-hero");
  out.serTopLevelTransform = !!(serImg.transform && serImg.transform.crop_norm && typeof serImg.aspectLocked === "boolean" && serImg.naturalWidth === 1280 && serImg.naturalHeight === 720);
  await api.saveGraphToSpace("m5_roundtrip", false);
  api.newBlankGraph();
  await api.loadGraphFromSpace("/nodes/m5_roundtrip.nodes.json", false);
  const reImg = api.getState().nodes.find((n) => n.id === "img-hero");
  out.rehydratedTransformOk = !!(reImg && reImg.transform && reImg.transform.crop_norm && reImg.naturalWidth === 1280 && reImg.naturalHeight === 720 && reImg.aspectLocked === true);

  // Legacy graph lacking aspectLocked / naturalWidth / naturalHeight / transform
  api.applyGraphState({
    schema: "tincan.node_studio.graph.v1",
    name: "legacy",
    nodes: [
      { id: "leg-img", type: "GENERATED", modality: "image", morphingStatus: "image", x: 10, y: 20, width: 256, height: 256, content: {}, metadata: {}, filters: {}, customKeep: "abc" },
      { id: "leg-txt", type: "TEXT", modality: "text", morphingStatus: "text", x: 300, y: 20, width: 340, height: 250, content: { text: "hi" }, metadata: {}, filters: {} }
    ],
    edges: []
  });
  const legImg = api.getState().nodes.find((n) => n.id === "leg-img");
  const legTxt = api.getState().nodes.find((n) => n.id === "leg-txt");
  out.legacyImgHydrated = legImg.aspectLocked === true && legImg.naturalWidth === null && typeof legImg.transform === "object" && legImg.customKeep === "abc";
  out.legacyTxtHydrated = legTxt.aspectLocked === false && legTxt.naturalHeight === null;

  // 11. Client-side pre-downscale of references > 2048px before generation
  const bigRef = { id: "big-1", type: "image", name: "huge.jpg", mimeType: "image/jpeg", url: "data:image/jpeg;base64,HUGE", base64: "HUGE" };
  await api._preDownscaleReferences([bigRef]);
  out.refDownscaled = bigRef._downscaled === true && bigRef.width === 2048 && bigRef.height === 1024 && bigRef.base64 === "RE9XTlNDQUxFRA==";

  console.log(JSON.stringify(out));
})();
""".replace("__SCRIPT_JSON__", json.dumps(script))

    run_res = subprocess.run(
        [node_bin, "-e", vm_runner],
        text=True,
        capture_output=True,
        check=False,
    )
    assert run_res.returncode == 0, f"Node VM runtime failed: {run_res.stderr}"
    res = json.loads(run_res.stdout.strip())

    assert res["zoom1Css"] == "1"
    assert res["zoomLowInv"] == "2"
    assert res["zoomHighInv"] == "0.5"
    assert 1.7 <= res["spawn169Ratio"] <= 1.85
    assert res["spawn169Locked"] is True

    assert res["has8Handles"] is True
    assert res["splatDprW"] == 640
    assert res["meshDprW"] == 600
    assert res["audioDprW"] == 592
    assert res["modalSplatObserved"] is True

    assert res["libHasImgPreview"] is True
    assert res["libHasVidPreview"] is True

    assert res["draggingBodyClassOn"] is True
    assert res["draggingBodyClassOff"] is True
    assert res["videoElementIdentityPreserved"] is True
    assert round(res["lockedCornerW"] / res["lockedCornerH"], 1) == round(16 / 9, 1)
    assert res["inPlaceStyleW"] == f"{res['lockedCornerW']}px"
    assert res["shiftFreeformW"] == res["lockedCornerW"] + 100 and res["shiftFreeformH"] == res["lockedCornerH"] + 120
    assert round(res["shiftFreeformW"] / res["shiftFreeformH"], 2) != round(16 / 9, 2)
    assert res["nwMovedLeft"] is True and res["nwMovedUp"] is True
    assert res["edgeSingleAxis"] is True
    assert res["edgeFitCss"] in ("cover", "contain", "fill")

    assert res["snapBtnActive"] is True
    assert res["snappedMultiple24"] is True
    assert res["altBypassedSnap"] is True
    assert res["multiSelectBothScaled"] is True
    assert res["multiSelectSiblingFitMode"] == "cover"
    assert res["multiSelectSiblingObjectFit"] == "cover"

    assert res["undoIgnoredInInput"] is True
    assert res["undoRestoredWidth"] is True
    assert res["redoRestoredWidth"] is True
    assert res["undoCap50"] is True

    assert res["cropOverlayVisible"] is True
    assert res["savedCropNorm"] is not None and res["savedCropNorm"]["w"] > 0

    assert res["transformPopOpen"] is True
    assert res["linkedHeight"] == "720"
    assert any(c["mode"] == "save_copy" for c in res["transformCalls"])
    assert any(c["mode"] == "overwrite" and c.get("expected_sha256") == "imgsha1" for c in res["transformCalls"])
    assert res["exportCalled"] is True

    assert res["originalLinkedHeight"] == "720"
    assert res["preset43Height"] == "1200"
    assert res["preset169Height"] == "1080"
    assert res["presetAppliedAspect"] == "16:9"
    assert res["originalAspectMode"] == "original"
    assert res["originalClearedAspectRatio"] is True

    assert res["probeHydratedSha"] == "unprobedsha777"
    assert res["probeHydratedNatW"] == 1024
    assert res["probeHydratedNatH"] == 512
    assert "1024×512px natural" in res["probeHydratedMetaText"]
    assert res["staleGuardProtectedMeta"] is True
    assert res["staleGuardProtectedNode"] is True
    assert res["directOverwriteOk"] is True
    assert res["directOverwriteSha"] == "txsha_webp_overwrite"
    assert res["conflictOverwriteBlocked"] is True

    assert res["vidDefaultFmt"] == "mp4"
    assert res["vidOverwriteOk"] is True
    assert "v=txsha_mp4_overwrite" in res["vidUpdatedUrl"]
    assert res["audDefaultFmt"] == "wav"
    assert res["audWidthDisabled"] is True
    assert res["audReqOmittedDims"] is True
    assert "/api/space/file?raw=1" in res["audCopyRawUrl"]
    assert "v=txsha_wav_save_copy" in res["audCopyRawUrl"]
    assert res["audCopyClearedB64"] is True
    assert res["audExportFilename"].endswith(".wav")
    assert res["meshDefaultFmt"] == "glb"
    assert "v=txsha_glb_overwrite" in res["meshUpdatedRawUrl"]
    assert res["meshClearedB64"] is True

    assert res["serTopLevelTransform"] is True
    assert res["rehydratedTransformOk"] is True
    assert res["legacyImgHydrated"] is True
    assert res["legacyTxtHydrated"] is True
    assert res["refDownscaled"] is True


def test_splat_preview_zoom_isolation_in_node_vm() -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not available for JS runtime check")

    html = render_node_studio_html()
    script = _extract_inline_script(html)

    vm_runner = r"""
const vm = require("vm");

function matchesSimple(el, part) {
  if (!el || !el.tagName) return false;
  let rest = part.trim();
  if (!rest) return false;
  const tokens = rest.match(/([#.][^#.[\]\s]+|[^#.[\]\s]+)/g) || [];
  for (const tok of tokens) {
    if (tok.startsWith("#")) {
      if (el.id !== tok.slice(1)) return false;
    } else if (tok.startsWith(".")) {
      if (!el.classList || !el.classList.contains(tok.slice(1))) return false;
    } else {
      if (el.tagName.toLowerCase() !== tok.toLowerCase()) return false;
    }
  }
  return tokens.length > 0;
}

function matchesSelector(el, selector) {
  if (!selector || !el || !el.tagName) return false;
  const groups = String(selector).split(",");
  for (const raw of groups) {
    const parts = raw.trim().split(/\s+/).filter(Boolean);
    if (!parts.length) continue;
    if (!matchesSimple(el, parts[parts.length - 1])) continue;
    if (parts.length === 1) return true;
    let cur = el.parentNode;
    let idx = parts.length - 2;
    while (cur && idx >= 0) {
      if (matchesSimple(cur, parts[idx])) idx -= 1;
      cur = cur.parentNode;
    }
    if (idx < 0) return true;
  }
  return false;
}

function toCamel(k) {
  return String(k).replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
}

const VOID_TAGS = new Set(["img", "input", "br", "hr", "meta", "link", "source"]);

function parseHtmlInto(parent, htmlStr) {
  parent.children = [];
  const str = String(htmlStr || "");
  if (!str) return;
  const stack = [parent];
  const tagRe = /<\/?([a-zA-Z0-9-]+)([^>]*)>/g;
  let m;
  while ((m = tagRe.exec(str)) !== null) {
    const full = m[0];
    const tag = m[1].toLowerCase();
    const attrsStr = m[2] || "";
    if (full.startsWith("</")) {
      for (let i = stack.length - 1; i >= 1; i--) {
        if (stack[i].tagName.toLowerCase() === tag) {
          stack.length = i;
          break;
        }
      }
      continue;
    }
    const child = makeEl("", tag.toUpperCase());
    const attrRe = /([a-zA-Z0-9_-]+)(?:=(?:"([^"]*)"|'([^']*)'))?/g;
    let am;
    while ((am = attrRe.exec(attrsStr)) !== null) {
      const k = am[1];
      const v = am[2] !== undefined ? am[2] : (am[3] !== undefined ? am[3] : "");
      if (k === "id") {
        child.id = v;
      } else if (k === "class") {
        v.split(/\s+/).filter(Boolean).forEach((c) => child.classList.add(c));
      } else if (k.startsWith("data-")) {
        child.dataset[toCamel(k.slice(5))] = v;
        child.attributes[k] = v;
      } else {
        child.attributes[k] = v;
      }
    }
    stack[stack.length - 1].appendChild(child);
    const selfClosing = attrsStr.trim().endsWith("/") || VOID_TAGS.has(tag);
    if (!selfClosing) {
      stack.push(child);
    }
  }
}

const docRoot = {
  tagName: "#DOCUMENT",
  parentNode: null,
  children: [],
  _listeners: {},
  appendChild(child) {
    child.parentNode = this;
    if (this.children.indexOf(child) === -1) this.children.push(child);
    return child;
  },
  addEventListener(type, fn, opts) {
    const capture = typeof opts === "boolean" ? opts : Boolean(opts && opts.capture);
    if (!this._listeners[type]) this._listeners[type] = [];
    this._listeners[type].push({ fn, capture });
  }
};

function makeEl(id, tagName) {
  const classes = new Set();
  if (
    id === "nsNodeTransformPopover" ||
    id === "nsImageLightboxModal" ||
    id === "nsSplatViewerModal" ||
    id === "nsSparkWebGLContainer" ||
    id === "nsMeshViewerModal" ||
    id === "nsCropOverlay" ||
    id === "nsCropToolbar" ||
    id === "nsCopyIndicator" ||
    id === "nsResponseToast" ||
    id === "nsFloatingTerminal" ||
    id === "nsSlashRouterPopover" ||
    id === "nsActiveSlashPill"
  ) {
    classes.add("hidden");
  }
  const styleProps = {};
  let rawInnerHtml = "";
  const el = {
    id: id || "",
    tagName: (tagName || "DIV").toUpperCase(),
    textContent: "",
    value: "",
    src: "",
    alt: "",
    width: 440,
    height: 164,
    clientWidth: 440,
    clientHeight: 164,
    scrollHeight: 50,
    disabled: false,
    dataset: {},
    attributes: {},
    parentNode: null,
    children: [],
    _listeners: {},
    get isConnected() {
      let cur = el;
      while (cur) {
        if (cur === docRoot) return true;
        cur = cur.parentNode;
      }
      return false;
    },
    get innerHTML() { return rawInnerHtml; },
    set innerHTML(val) {
      rawInnerHtml = String(val || "");
      parseHtmlInto(el, rawInnerHtml);
    },
    style: new Proxy(styleProps, {
      set(t, k, v) { t[k] = v; return true; },
      get(t, k) {
        if (k === "setProperty") return (prop, val) => { t[prop] = String(val); };
        if (k === "getPropertyValue") return (prop) => t[prop] || "";
        return t[k];
      }
    }),
    classList: {
      toggle(c, force) {
        if (force === undefined) {
          if (classes.has(c)) { classes.delete(c); return false; }
          classes.add(c); return true;
        }
        if (force) classes.add(c); else classes.delete(c);
        return !!force;
      },
      add(c) { classes.add(c); },
      remove(c) { classes.delete(c); },
      contains(c) { return classes.has(c); }
    },
    setAttribute(k, v) { el.attributes[k] = String(v); },
    removeAttribute(k) { delete el.attributes[k]; },
    addEventListener(type, fn, opts) {
      const capture = typeof opts === "boolean" ? opts : Boolean(opts && opts.capture);
      if (!el._listeners[type]) el._listeners[type] = [];
      el._listeners[type].push({ fn, capture });
    },
    closest(sel) {
      let cur = el;
      while (cur && cur.tagName && cur !== docRoot) {
        if (matchesSelector(cur, sel)) return cur;
        cur = cur.parentNode;
      }
      return null;
    },
    querySelectorAll(sel) {
      const res = [];
      function walk(node) {
        for (const ch of (node.children || [])) {
          if (matchesSelector(ch, sel)) res.push(ch);
          walk(ch);
        }
      }
      walk(el);
      return res;
    },
    appendChild(child) {
      if (child.parentNode && child.parentNode !== el) {
        child.parentNode.children = child.parentNode.children.filter((c) => c !== child);
      }
      child.parentNode = el;
      if (el.children.indexOf(child) === -1) el.children.push(child);
      return child;
    },
    removeChild(child) {
      el.children = el.children.filter((c) => c !== child);
      child.parentNode = null;
      return child;
    },
    focus() {},
    click() {},
    getContext() {
      return {
        clearRect() {}, fillRect() {}, beginPath() {}, moveTo() {}, lineTo() {},
        stroke() {}, arc() {}, fill() {}, drawImage() {},
        fillStyle: "", strokeStyle: "", lineWidth: 1
      };
    },
    getBoundingClientRect() {
      return { left: 0, top: 0, width: 1200, height: 800 };
    }
  };
  return el;
}

function dispatchDomEvent(targetEl, type, init) {
  const path = [];
  let cur = targetEl;
  while (cur) {
    path.push(cur);
    cur = cur.parentNode;
  }
  const ev = Object.assign({
    type,
    target: targetEl,
    currentTarget: targetEl,
    bubbles: true,
    cancelable: true,
    defaultPrevented: false,
    _propagationStopped: false,
    _immediateStopped: false,
    preventDefaultCalled: false,
    stopPropagationCalled: false,
    preventDefault() {
      this.defaultPrevented = true;
      this.preventDefaultCalled = true;
    },
    stopPropagation() {
      this._propagationStopped = true;
      this.stopPropagationCalled = true;
    },
    stopImmediatePropagation() {
      this._propagationStopped = true;
      this._immediateStopped = true;
      this.stopPropagationCalled = true;
    }
  }, init || {});

  // 1. Capture phase (root -> parent)
  for (let i = path.length - 1; i >= 1; i--) {
    if (ev._propagationStopped) break;
    const node = path[i];
    ev.currentTarget = node;
    const list = ((node._listeners && node._listeners[type]) || []).filter((l) => l.capture);
    for (const l of list) {
      l.fn.call(node, ev);
      if (ev._immediateStopped) break;
    }
  }

  // 2. Target phase
  if (!ev._propagationStopped) {
    ev.currentTarget = targetEl;
    const list = ((targetEl._listeners && targetEl._listeners[type]) || []).slice();
    for (const l of list) {
      l.fn.call(targetEl, ev);
      if (ev._immediateStopped) break;
    }
  }

  // 3. Bubble phase (parent -> root)
  if (ev.bubbles !== false && !ev._propagationStopped) {
    for (let i = 1; i < path.length; i++) {
      if (ev._propagationStopped) break;
      const node = path[i];
      ev.currentTarget = node;
      const list = ((node._listeners && node._listeners[type]) || []).filter((l) => !l.capture);
      for (const l of list) {
        l.fn.call(node, ev);
        if (ev._immediateStopped) break;
      }
    }
  }
  return ev;
}

const elements = new Map();
[
  "nsStudioStage", "nsDotCanvas", "nsEmptyState", "nsCanvasWorld", "nsEdgesSvg", "nsNodesLayer",
  "nsSelectionBox", "nsDropOverlay", "nsConversationView", "nsLibraryView", "nsLibraryViewGrid",
  "nsCopyIndicator", "nsAutoLayoutBtn", "nsShortcutsBtn", "nsShortcutsPopover",
  "nsUndoBtn", "nsRedoBtn", "nsSnapToggle", "nsSnapToggleState",
  "nsNodeTransformPopover", "nsTransformNodeTitle", "nsTransformProbeMeta",
  "nsTransformAspectSelect", "nsTransformAspectLockBtn", "nsTransformWidthInput",
  "nsTransformHeightInput", "nsTransformFitSelect", "nsTransformFormatSelect",
  "nsTransformQualityInput", "nsTransformQualityVal", "nsTransformApplyGraphBtn",
  "nsTransformSaveCopyBtn", "nsTransformOverwriteBtn", "nsTransformExportBtn", "nsTransformCloseBtn",
  "nsLeftPillWrap", "nsLeftDrawer", "nsAssetSearchInput", "nsLibAssetGrid",
  "nsLibTemplateList", "nsNewTemplateBtn", "nsModePill", "nsConvPill", "nsBranchPill",
  "nsApiBtn", "nsApiMenu", "nsApiGeminiStatus", "nsApiNanogptStatus", "nsApiSourceText",
  "nsApiClearBtn", "nsGeminiKeyInput", "nsNanogptKeyInput", "nsModelBtn", "nsModelBtnLabel",
  "nsModelMenu", "nsRefsStrip", "nsRefsRow", "nsPromptInput", "nsAttachTrigger", "nsFileInput",
  "nsAspectWrap", "nsAspectSelect", "nsAspectVal", "nsResWrap", "nsResSelect", "nsResVal",
  "nsThinkWrap", "nsThinkSelect", "nsThinkVal", "nsThoughtsBtn",
  "nsSearchWrap", "nsSearchSelect", "nsSearchVal", "nsViaVal", "nsViaSelect", "nsRefCounter",
  "nsActiveRunsCount", "nsGenerateBtn", "nsResponseToast",
  "nsImageLightboxModal", "nsLightboxTitle", "nsLightboxMeta", "nsLightboxCounter",
  "nsLightboxZoomBtn", "nsLightboxCropBtn", "nsLightboxUseRefBtn", "nsLightboxPopOutBtn",
  "nsLightboxDownloadBtn", "nsLightboxCloseBtn", "nsLightboxStage", "nsLightboxPrevBtn",
  "nsLightboxImg", "nsLightboxNextBtn", "nsLightboxStrip",
  "nsCropOverlay", "nsCropGridCanvas", "nsCropBox", "nsCropToolbar", "nsCropAspectSelect",
  "nsCropRatioInfo", "nsCropResetBtn", "nsCropApplyBtn",
  "nsSplatViewerModal", "nsSplatModalTitle", "nsSplatModalMeta", "nsSplatModalCanvas",
  "nsSplatViewerBadge", "nsSparkWebGLContainer", "nsSplatModeDepthBtn", "nsSplatModeConfBtn"
].forEach((id) => elements.set(id, makeEl(id, id.endsWith("Canvas") ? "CANVAS" : "DIV")));

// Wire real DOM hierarchy:
// docRoot -> body -> nsStudioStage -> (nsDotCanvas -> nsCanvasWorld -> nsNodesLayer) & (nsSplatViewerModal -> modal -> viewport -> nsSparkWebGLContainer, nsSplatModalCanvas)
const bodyEl = makeEl("body", "BODY");
docRoot.appendChild(bodyEl);
const studioStageEl = elements.get("nsStudioStage");
bodyEl.appendChild(studioStageEl);

const dotCanvasEl = elements.get("nsDotCanvas");
const canvasWorldEl = elements.get("nsCanvasWorld");
const nodesLayerEl = elements.get("nsNodesLayer");
studioStageEl.appendChild(dotCanvasEl);
dotCanvasEl.appendChild(elements.get("nsEmptyState"));
dotCanvasEl.appendChild(canvasWorldEl);
canvasWorldEl.appendChild(elements.get("nsEdgesSvg"));
canvasWorldEl.appendChild(nodesLayerEl);

const splatModalEl = elements.get("nsSplatViewerModal");
const splatModalDialogEl = makeEl("", "DIV");
splatModalDialogEl.classList.add("ns-splat-modal");
const splatModalViewportEl = makeEl("", "DIV");
splatModalViewportEl.classList.add("ns-splat-modal-viewport");
const sparkModalContainerEl = elements.get("nsSparkWebGLContainer");
sparkModalContainerEl.classList.add("ns-spark-webgl");
const splatModalCanvasEl = elements.get("nsSplatModalCanvas");
splatModalCanvasEl.width = 940;
splatModalCanvasEl.height = 520;
splatModalCanvasEl.clientWidth = 940;
splatModalCanvasEl.clientHeight = 520;

studioStageEl.appendChild(splatModalEl);
splatModalEl.appendChild(splatModalDialogEl);
splatModalDialogEl.appendChild(splatModalViewportEl);
splatModalViewportEl.appendChild(elements.get("nsSplatViewerBadge"));
splatModalViewportEl.appendChild(sparkModalContainerEl);
splatModalViewportEl.appendChild(splatModalCanvasEl);

// Instrument #nsSplatModalCanvas 2D context to observe drawn projection spread (black-box modal splat zoom signal)
let modalCanvasFrames = [];
splatModalCanvasEl.getContext = () => {
  const frame = { maxSpreadX: 0, arcCount: 0 };
  modalCanvasFrames.push(frame);
  const recordX = (x) => {
    const dx = Math.abs((Number(x) || 0) - 470);
    if (dx > frame.maxSpreadX) frame.maxSpreadX = dx;
  };
  return {
    clearRect() {}, fillRect() {}, beginPath() {}, stroke() {}, fill() {}, drawImage() {},
    moveTo(x) { recordX(x); },
    lineTo(x) { recordX(x); },
    arc(x) {
      frame.arcCount += 1;
      recordX(x);
    },
    fillStyle: "", strokeStyle: "", lineWidth: 1
  };
};

class MockResizeObserver {
  constructor(cb) { this.cb = cb; }
  observe(target) {
    this.cb([{ target, contentRect: { width: target.clientWidth || 440, height: target.clientHeight || 164 } }]);
  }
  disconnect() {}
}

function findById(root, id) {
  if (!root) return null;
  if (root.id === id) return root;
  for (const ch of (root.children || [])) {
    const found = findById(ch, id);
    if (found) return found;
  }
  return null;
}

const sandbox = {
  console, Math, Number, String, Boolean, Array, Object, JSON, Set, Map, Promise, RegExp, Date,
  URLSearchParams, encodeURIComponent, decodeURIComponent, parseInt, parseFloat, isNaN, isFinite,
  setTimeout, clearTimeout, setInterval, clearInterval,
  ResizeObserver: MockResizeObserver,
  window: {
    innerWidth: 1280,
    innerHeight: 800,
    devicePixelRatio: 1,
    location: { href: "http://localhost:8013/nodes", search: "" },
    addEventListener() {}
  },
  document: {
    readyState: "complete",
    body: bodyEl,
    getElementById(id) { return elements.get(id) || findById(bodyEl, id); },
    querySelectorAll(sel) { return bodyEl.querySelectorAll(sel); },
    addEventListener(type, fn, opts) { docRoot.addEventListener(type, fn, opts); },
    createElement(tag) { return makeEl("", tag); }
  },
  fetch() {
    return Promise.resolve({ ok: true, status: 200, json: async () => ({ ok: true, graphs: [] }) });
  }
};
sandbox.global = sandbox;
sandbox.self = sandbox;

const scriptCode = __SCRIPT_JSON__;
vm.runInNewContext(scriptCode, sandbox);

(async () => {
  const api = sandbox.window.TinCanNodeStudio;
  const st = api.getState();
  const out = {};

  // Spy listener on #nsStudioStage to verify stopPropagation blocks outer ancestor bubbling
  let stageWheelReached = 0;
  let stageGestureReached = 0;
  studioStageEl.addEventListener("wheel", () => { stageWheelReached += 1; });
  studioStageEl.addEventListener("gesturestart", () => { stageGestureReached += 1; });
  studioStageEl.addEventListener("gesturechange", () => { stageGestureReached += 1; });

  // Seed both a live SparkJS .spz node AND a 2D fallback splat node
  st.nodes = [
    {
      id: "splat-live",
      type: "ATLAS",
      modality: "atlas",
      morphingStatus: "omni",
      omniKind: "splat",
      label: "Live SPZ Splat",
      x: 100, y: 100, width: 360, height: 348,
      content: { spzUrl: "/worlds/shrine/refined.spz", vfsPath: "/worlds/shrine/refined.spz" },
      metadata: { model: "worldlabs/atlas-v2", isRealSpz: true, spzRawUrl: "/worlds/shrine/refined.spz", vfsPath: "/worlds/shrine/refined.spz" },
      filters: {}
    },
    {
      id: "splat-fallback",
      type: "ATLAS",
      modality: "atlas",
      morphingStatus: "omni",
      omniKind: "atlas_pose",
      label: "Fallback RGBD Splat",
      x: 520, y: 100, width: 360, height: 348,
      content: {},
      metadata: { model: "worldlabs/atlas-v2" },
      splatState: { mode: "rgb", frustums: true, yaw: 0.42, pitch: 0.24, zoom: 1.0 },
      filters: {}
    }
  ];
  st.zoom = 1.0;
  st.panX = 12;
  st.panY = -18;
  api.selectAllNodes(); // calls renderNodes() -> renderSplatStageHtml() + mountAllSplatCanvases()

  // Let async _loadSparkModules() rejection settle cleanly before attaching simulated Three.js renderer.domElement
  await new Promise((r) => setTimeout(r, 20));

  // =========================================================================
  // Case A: Inline Live SparkJS Splat Card (.ns-spark-card-webgl inside .ns-splat-stage)
  // =========================================================================
  const sparkHost = nodesLayerEl.querySelectorAll(".ns-spark-card-webgl")[0];
  out.caseA_hostFound = Boolean(sparkHost && sparkHost.closest(".ns-splat-stage") && sparkHost.closest("#nsDotCanvas"));

  // Simulate Three.js WebGLRenderer domElement (<canvas>) + OrbitControls wheel listener (preventDefault ONLY, no stopPropagation)
  const sparkWebglCanvas = makeEl("", "CANVAS");
  sparkHost.appendChild(sparkWebglCanvas);
  let inlineOrbitWheelCount = 0;
  let inlineOrbitPinchCount = 0;
  sparkWebglCanvas.addEventListener("wheel", (ev) => {
    ev.preventDefault();
    if (ev.ctrlKey) inlineOrbitPinchCount += 1;
    else inlineOrbitWheelCount += 1;
  }, { passive: false });

  const zoomBeforeA = st.zoom, panXBeforeA = st.panX, panYBeforeA = st.panY;
  const evA_wheel = dispatchDomEvent(sparkWebglCanvas, "wheel", { deltaY: -120, deltaX: 0, ctrlKey: false, clientX: 250, clientY: 220 });
  const evA_pinch = dispatchDomEvent(sparkWebglCanvas, "wheel", { deltaY: -40, deltaX: 0, ctrlKey: true, clientX: 250, clientY: 220 });
  const evA_gestStart = dispatchDomEvent(sparkWebglCanvas, "gesturestart", { scale: 1.0 });
  const evA_gestChg = dispatchDomEvent(sparkWebglCanvas, "gesturechange", { scale: 1.25 });

  out.caseA_orbitWheelReceived = inlineOrbitWheelCount === 1;
  out.caseA_orbitPinchReceived = inlineOrbitPinchCount === 1;
  out.caseA_wheelPreventedAndStopped = evA_wheel.preventDefaultCalled && evA_wheel.stopPropagationCalled;
  out.caseA_pinchPreventedAndStopped = evA_pinch.preventDefaultCalled && evA_pinch.stopPropagationCalled;
  out.caseA_gesturePreventedAndStopped = evA_gestStart.preventDefaultCalled && evA_gestStart.stopPropagationCalled && evA_gestChg.preventDefaultCalled && evA_gestChg.stopPropagationCalled;
  out.caseA_canvasUnchanged = st.zoom === zoomBeforeA && st.panX === panXBeforeA && st.panY === panYBeforeA;

  // =========================================================================
  // Case B: Inline 2D Fallback Splat Canvas (.ns-splat-canvas inside .ns-splat-stage)
  // =========================================================================
  const fallbackCanvas = nodesLayerEl.querySelectorAll(".ns-splat-canvas")[0];
  const fallbackNode = st.nodes.find((n) => n.id === "splat-fallback");
  const splatZoom0 = fallbackNode.splatState.zoom;

  const evB_wheel = dispatchDomEvent(fallbackCanvas, "wheel", { deltaY: -120, deltaX: 0, ctrlKey: false, clientX: 650, clientY: 220 });
  const splatZoomAfterWheel = fallbackNode.splatState.zoom;
  const evB_pinch = dispatchDomEvent(fallbackCanvas, "wheel", { deltaY: -35, deltaX: 0, ctrlKey: true, clientX: 650, clientY: 220 });
  const splatZoomAfterPinch = fallbackNode.splatState.zoom;

  out.caseB_splatWheelZoomed = splatZoomAfterWheel > splatZoom0;
  out.caseB_splatPinchZoomed = splatZoomAfterPinch > splatZoomAfterWheel;
  out.caseB_preventedAndStopped = evB_wheel.preventDefaultCalled && evB_wheel.stopPropagationCalled && evB_pinch.preventDefaultCalled && evB_pinch.stopPropagationCalled;
  out.caseB_canvasUnchanged = st.zoom === zoomBeforeA && st.panX === panXBeforeA && st.panY === panYBeforeA;

  // =========================================================================
  // Case C: Modal Splat Viewer (#nsSparkWebGLContainer, #nsSplatModalCanvas, #nsSplatViewerModal)
  // =========================================================================
  // C1. Live WebGL Modal Viewer (#nsSparkWebGLContainer)
  api.openSplatViewer("splat-live");
  await new Promise((r) => setTimeout(r, 20));
  const modalWebglCanvas = makeEl("", "CANVAS");
  sparkModalContainerEl.appendChild(modalWebglCanvas);
  let modalOrbitWheelCount = 0;
  let modalOrbitPinchCount = 0;
  modalWebglCanvas.addEventListener("wheel", (ev) => {
    ev.preventDefault();
    if (ev.ctrlKey) modalOrbitPinchCount += 1;
    else modalOrbitWheelCount += 1;
  }, { passive: false });

  const evC1_wheel = dispatchDomEvent(modalWebglCanvas, "wheel", { deltaY: -100, deltaX: 0, ctrlKey: false, clientX: 500, clientY: 400 });
  const evC1_pinch = dispatchDomEvent(modalWebglCanvas, "wheel", { deltaY: -30, deltaX: 0, ctrlKey: true, clientX: 500, clientY: 400 });
  const evC1_gestStart = dispatchDomEvent(modalWebglCanvas, "gesturestart", { scale: 1.0 });
  const evC1_gestChg = dispatchDomEvent(modalWebglCanvas, "gesturechange", { scale: 1.2 });
  const evC1_backdropWheel = dispatchDomEvent(splatModalEl, "wheel", { deltaY: -80, deltaX: 0, ctrlKey: false, clientX: 100, clientY: 100 });

  out.caseC1_modalOpen = !splatModalEl.classList.contains("hidden");
  out.caseC1_orbitReceived = modalOrbitWheelCount === 1 && modalOrbitPinchCount === 1;
  out.caseC1_preventedAndStopped =
    evC1_wheel.preventDefaultCalled && evC1_wheel.stopPropagationCalled &&
    evC1_pinch.preventDefaultCalled && evC1_pinch.stopPropagationCalled &&
    evC1_gestStart.preventDefaultCalled && evC1_gestStart.stopPropagationCalled &&
    evC1_gestChg.preventDefaultCalled && evC1_gestChg.stopPropagationCalled &&
    evC1_backdropWheel.preventDefaultCalled && evC1_backdropWheel.stopPropagationCalled;
  out.caseC1_canvasUnchanged = st.zoom === zoomBeforeA && st.panX === panXBeforeA && st.panY === panYBeforeA;

  // C2. Direct #nsDotCanvas wheel dispatch while #nsSplatViewerModal is open
  const splatLeakedToStageBeforeC2 = stageWheelReached + stageGestureReached;
  const evC2_directModalOpen = dispatchDomEvent(dotCanvasEl, "wheel", { deltaY: -120, deltaX: 40, ctrlKey: false, clientX: 200, clientY: 200 });
  out.caseC2_directOpenModalBlocked =
    evC2_directModalOpen.preventDefaultCalled &&
    st.zoom === zoomBeforeA && st.panX === panXBeforeA && st.panY === panYBeforeA;
  stageWheelReached = 0;
  stageGestureReached = 0;

  // C3. Fallback 2D Modal Canvas (#nsSplatModalCanvas)
  api.closeSplatViewer();
  modalCanvasFrames = [];
  api.openSplatViewer("splat-fallback");
  const initialModalSpread = modalCanvasFrames.length ? modalCanvasFrames[modalCanvasFrames.length - 1].maxSpreadX : 0;

  const evC3_wheel = dispatchDomEvent(splatModalCanvasEl, "wheel", { deltaY: -120, deltaX: 0, ctrlKey: false, clientX: 500, clientY: 400 });
  const afterWheelModalSpread = modalCanvasFrames.length ? modalCanvasFrames[modalCanvasFrames.length - 1].maxSpreadX : 0;
  const evC3_pinch = dispatchDomEvent(splatModalCanvasEl, "wheel", { deltaY: -40, deltaX: 0, ctrlKey: true, clientX: 500, clientY: 400 });
  const afterPinchModalSpread = modalCanvasFrames.length ? modalCanvasFrames[modalCanvasFrames.length - 1].maxSpreadX : 0;
  const evC3_gest = dispatchDomEvent(splatModalCanvasEl, "gesturechange", { scale: 1.3 });

  out.caseC3_modalSplatZoomed = initialModalSpread > 0 && afterWheelModalSpread > initialModalSpread && afterPinchModalSpread > afterWheelModalSpread;
  out.caseC3_preventedAndStopped =
    evC3_wheel.preventDefaultCalled && evC3_wheel.stopPropagationCalled &&
    evC3_pinch.preventDefaultCalled && evC3_pinch.stopPropagationCalled &&
    evC3_gest.preventDefaultCalled && evC3_gest.stopPropagationCalled;
  out.caseC3_canvasUnchanged = st.zoom === zoomBeforeA && st.panX === panXBeforeA && st.panY === panYBeforeA;

  // C4. Close modal, then directly invoke #nsDotCanvas wheel handler with a target matching .ns-spark-card-webgl / .ns-splat-stage
  api.closeSplatViewer();
  out.caseC4_modalClosed = splatModalEl.classList.contains("hidden");
  const dotCanvasWheelListeners = (dotCanvasEl._listeners.wheel || []).slice();
  const fakeSplatEv = {
    deltaY: -120,
    deltaX: 0,
    ctrlKey: true,
    clientX: 300,
    clientY: 300,
    target: sparkWebglCanvas,
    preventDefaultCalled: false,
    preventDefault() { this.preventDefaultCalled = true; }
  };
  dotCanvasWheelListeners.forEach((l) => l.fn.call(dotCanvasEl, fakeSplatEv));
  out.caseC4_closestGuardBlocked =
    fakeSplatEv.preventDefaultCalled &&
    st.zoom === zoomBeforeA && st.panX === panXBeforeA && st.panY === panYBeforeA;

  out.noSplatLeakedToStage = splatLeakedToStageBeforeC2 === 0 && stageWheelReached === 0 && stageGestureReached === 0;

  // =========================================================================
  // Case D: Control / Non-Splat Canvas Zoom Preserved
  // =========================================================================
  const zoomBeforeD = st.zoom;
  const evD_wheel = dispatchDomEvent(dotCanvasEl, "wheel", { deltaY: -120, deltaX: 0, ctrlKey: false, clientX: 600, clientY: 400 });
  const zoomAfterDWheel = st.zoom;
  const evD_pinch = dispatchDomEvent(dotCanvasEl, "wheel", { deltaY: -40, deltaX: 0, ctrlKey: true, clientX: 600, clientY: 400 });
  const zoomAfterDPinch = st.zoom;

  out.caseD_wheelZoomedCanvas = evD_wheel.preventDefaultCalled && zoomAfterDWheel > zoomBeforeD;
  out.caseD_pinchZoomedCanvas = evD_pinch.preventDefaultCalled && zoomAfterDPinch > zoomAfterDWheel;

  console.log(JSON.stringify(out));
})();
""".replace("__SCRIPT_JSON__", json.dumps(script))

    run_res = subprocess.run(
        [node_bin, "-e", vm_runner],
        text=True,
        capture_output=True,
        check=False,
    )
    assert run_res.returncode == 0, f"Node VM runtime failed: {run_res.stderr}"
    res = json.loads(run_res.stdout.strip())

    # Case A assertions
    assert res["caseA_hostFound"] is True
    assert res["caseA_orbitWheelReceived"] is True
    assert res["caseA_orbitPinchReceived"] is True
    assert res["caseA_wheelPreventedAndStopped"] is True
    assert res["caseA_pinchPreventedAndStopped"] is True
    assert res["caseA_gesturePreventedAndStopped"] is True
    assert res["caseA_canvasUnchanged"] is True

    # Case B assertions
    assert res["caseB_splatWheelZoomed"] is True
    assert res["caseB_splatPinchZoomed"] is True
    assert res["caseB_preventedAndStopped"] is True
    assert res["caseB_canvasUnchanged"] is True

    # Case C assertions
    assert res["caseC1_modalOpen"] is True
    assert res["caseC1_orbitReceived"] is True
    assert res["caseC1_preventedAndStopped"] is True
    assert res["caseC1_canvasUnchanged"] is True
    assert res["caseC2_directOpenModalBlocked"] is True
    assert res["caseC3_modalSplatZoomed"] is True
    assert res["caseC3_preventedAndStopped"] is True
    assert res["caseC3_canvasUnchanged"] is True
    assert res["caseC4_modalClosed"] is True
    assert res["caseC4_closestGuardBlocked"] is True
    assert res["noSplatLeakedToStage"] is True

    # Case D assertions
    assert res["caseD_wheelZoomedCanvas"] is True
    assert res["caseD_pinchZoomedCanvas"] is True


