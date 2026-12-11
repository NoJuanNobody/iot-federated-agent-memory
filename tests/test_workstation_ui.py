"""Unit tests for iot_federated_agent_memory.workstation_ui."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys

WORKTREE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if WORKTREE_DIR not in sys.path:
    sys.path.insert(0, WORKTREE_DIR)

from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI  # noqa: E402
from iot_federated_agent_memory.window_chrome import (  # noqa: E402
    apply_window_chrome,
    celadonize_classes,
    expand_titlebars,
    legacy_palette_classes,
)
from iot_federated_agent_memory.workstation_ui import (  # noqa: E402
    COST_CAP_OPTIONS,
    FALLBACK_MODELS,
    GATEWAY_DEFS,
    MODE_DEFS,
    RODIN_TIERS,
    render_workstation_window_html,
)


def _extract_inline_script(html: str) -> str:
    m = re.search(
        r'<script\s+id="workstationUiScript"[^>]*>(.*?)</script>',
        html,
        flags=re.DOTALL,
    )
    assert m, "workstationUiScript block must exist inside render_workstation_window_html()"
    return m.group(1)


def test_render_workstation_window_root_and_titlebar_marker() -> None:
    html = render_workstation_window_html()
    assert isinstance(html, str)
    expected_root = (
        '<div id="win-workstation" class="mesh-window w-[1080px] max-w-full hidden tc-ws-host" '
        'data-zen-window="true" data-window-id="win-workstation" '
        'style="top: 72px; left: 110px; z-index: 36;">'
    )
    assert html.startswith(expected_root)
    assert html.rstrip().endswith("</div>")

    after_root = html[len(expected_root) :].lstrip()
    expected_titlebar = (
        '<!--TC_TITLEBAR {"id": "win-workstation", '
        '"title": "3D Studio", '
        '"badge": "RODIN + NANOGPT"}-->'
    )
    assert after_root.startswith(expected_titlebar)

    assert "Dock in Workstation" in html
    assert 'id="wsTileSpaceBtn"' in html
    assert 'id="wsMerkleBadge"' in html
    assert 'id="wsSpaceScopeBadge"' in html
    assert 'id="wsRefreshBtn"' in html


def test_aeonik_celadon_palette_and_zero_legacy_dark_slate() -> None:
    html = render_workstation_window_html()

    assert legacy_palette_classes(html) == []
    for forbidden in ("bg-slate-9", "text-cyan-3", "bg-cyan-9", "slate-8"):
        assert forbidden not in html

    for token in ("#ecf1e6", "#f4f8f0", "#ffffff", "#111111", "#107a47", "#8a1c1c"):
        assert token in html.lower()

    assert "9999px" in html
    assert "310px" in html
    assert "@media (max-width: 980px)" in html


def test_unique_element_ids_and_no_mesh_os_collisions() -> None:
    from collections import Counter

    html = render_workstation_window_html()
    ws_ids = re.findall(r'(?<![\w-])id="([^"]+)"', html)
    assert len(ws_ids) >= 50
    assert len(ws_ids) == len(set(ws_ids))

    mesh_counts = Counter(re.findall(r'(?<![\w-])id="([^"]+)"', MESH_OS_HTML_UI))
    duplicates = [eid for eid in ws_ids if mesh_counts[eid] != 1]
    assert duplicates == []


def test_left_pane_gateways_context_and_guardrails() -> None:
    html = render_workstation_window_html()

    assert len(GATEWAY_DEFS) == 4
    for gw_label in ("Atlas v2", "TEE Private", "Heretic", "OpenRouter"):
        assert gw_label in html
    for badge in ("SPATIAL", "ATTESTED", "UNCENSORED", "POOLED"):
        assert badge in html

    for fallback_key in ("atlas", "tee", "heretic", "openrouter"):
        assert FALLBACK_MODELS[fallback_key]

    for elem_id in (
        "wsGwBtn-atlas",
        "wsGwBtn-tee",
        "wsGwBtn-heretic",
        "wsGwBtn-openrouter",
        "wsModelSelect",
        "wsActiveModelCard",
        "wsActiveModelName",
        "wsActiveModelBadge",
        "wsActiveModelId",
        "wsActiveModelCtx",
        "wsActiveModelPrice",
        "wsSelectedCtxPath",
        "wsContextList",
        "wsEnclaveGuardToggle",
        "wsDirectiveInput",
        "wsMaxCostSelect",
        "wsDispatchBtn",
    ):
        assert f'id="{elem_id}"' in html

    for endpoint in ("/api/models/nanogpt", "/api/models/openrouter", "/api/space/ls", "/api/drive/ls", "/api/space/file"):
        assert endpoint in html

    for cap in ("$0.25", "$0.50", "$0.75", "$1.00", "$1.50"):
        assert cap in html
    assert list(COST_CAP_OPTIONS) == [0.25, 0.50, 0.75, 1.00, 1.50]
    assert "Dispatch Run" in html


def test_center_pane_modes_rodin_audit_arena_and_patch_preview() -> None:
    html = render_workstation_window_html()

    assert len(MODE_DEFS) == 3
    for mode_label in ("Atlas World &amp; Splat", "3D Rodin Stage", "TEE Audit &amp; Diff"):
        assert mode_label in html
    assert "Arena Benchmark" not in html
    assert 'id="wsOutputTargetTag"' in html

    assert len(RODIN_TIERS) == 4
    for tier_name, tier_price in (("Sketch", "$0.25"), ("Regular", "$0.50"), ("Smooth", "$0.75"), ("Detail", "$1.00")):
        assert tier_name in html
        assert tier_price in html
        assert f'id="wsTierBtn-{tier_name}"' in html

    assert "ws3dControlCard" in html
    assert "3D Dispatch &amp; Route Control" in html
    assert 'id="wsOpenInWorkstationBtn"' in html
    assert "Open in ArtCraft" in html
    assert "Save to .space" in html
    assert "/api/3d/generate" in html
    assert "/api/artcraft/open" in html

    for audit_marker in (
        "/api/space/notes",
        "/api/space/notes/propose",
        "/api/space/notes/commit",
        "/api/space/notes/revert",
        "Commit Patch",
        "Revert Last",
        "ws-diff-add",
        "ws-diff-del",
        'id="wsAuditDiffBox"',
    ):
        assert audit_marker in html

    for arena_marker in (
        "/api/mesh/arena/match",
        "/api/chat",
        "/api/mesh/arena/vote",
        "+150 XP",
        'id="wsInlineArenaThread"',
        'id="wsComposerTip"',
        "Tip: tag @model @model in any prompt to run an Arena match.",
    ):
        assert arena_marker in html

    for preview_id in (
        "wsPatchPreviewFrame",
        "wsNotesCountBadge",
        "wsPlanIdBadge",
        "wsPreviewRefreshBtn",
        "wsPreviewCommitBtn",
        "wsPreviewRevertBtn",
        "wsPatchPreviewDiff",
    ):
        assert f'id="{preview_id}"' in html


def test_right_pane_telemetry_queue_and_mesh_handoff() -> None:
    html = render_workstation_window_html()

    from iot_federated_agent_memory.token_vault_ui import render_token_vault_window_html
    tv_html = render_token_vault_window_html()
    assert "Hyper3D Rodin &amp; NanoGPT Compute Pools" in tv_html
    assert 'id="rodinBalanceCredits"' in tv_html
    assert 'id="tvNanoPoolVal"' in tv_html

    assert 'id="wsTokensPoolsBtn"' in html
    assert "/api/workstation/status" in html
    assert "Workstation Job Queue" in html
    assert "Attestation &amp; Cost Trace" in html
    assert "Staged Outputs -&gt; .space" in html
    assert "Space &amp; Mesh Handoff" in html
    assert "Commit Patch &amp; .glb to TinCan Space" in html
    assert "Post to @board · WebRTC Review" in html
    assert "/api/board/topics" in html
    assert "win-comms" in html
    assert "win-board" in html

    for elem_id in (
        "wsTokensPoolsBtn",
        "wsJobQueueList",
        "wsTraceCard",
        "wsTraceSpend",
        "wsTracePrivacy",
        "wsTraceMerkle",
        "wsStagedList",
        "wsHandoffCommitBtn",
        "wsHandoffBoardBtn",
    ):
        assert f'id="{elem_id}"' in html


def test_window_chrome_expands_tc_titlebar_and_applies_celadon() -> None:
    html = render_workstation_window_html()

    expanded = expand_titlebars(html)
    assert "<!--TC_TITLEBAR" not in expanded
    assert 'class="window-header tc-titlebar"' in expanded
    assert 'data-tc-titlebar="win-workstation"' in expanded
    assert '<span class="window-title tc-titlebar__title" title="3D Studio">3D Studio</span>' in expanded
    assert "RODIN + NANOGPT" in expanded
    assert legacy_palette_classes(expanded) == []

    page = f"<!doctype html><html><head></head><body>{html}</body></html>"
    chromed = apply_window_chrome(page)
    assert "<!--TC_TITLEBAR" not in chromed
    assert 'id="tc-celadon"' in chromed
    assert 'id="win-workstation"' in chromed
    assert 'data-zen-window="true"' in chromed
    body_html = chromed.split("<body>", 1)[1]
    assert legacy_palette_classes(body_html) == []


def test_workstation_js_api_syntax_and_partial_global_safety() -> None:
    html = render_workstation_window_html()
    script = _extract_inline_script(html)

    for symbol in (
        "window.TinCanWorkstation",
        "init",
        "refresh",
        "openWithContext",
        "switchGateway",
        "switchMode",
        "tileWithSpace",
        "dispatch",
        "MutationObserver",
        "AbortController",
    ):
        assert symbol in script

    node = shutil.which("node")
    if node is None:
        return

    check = subprocess.run(
        [node, "--check", "-"],
        input=script,
        text=True,
        capture_output=True,
        check=False,
    )
    assert check.returncode == 0, f"node --check failed: {check.stderr}"

    # Verify script attaches and guards missing DOM/mesh globals cleanly.
    harness = """
const vm = require('vm');
function makeElem(id) {
  return {
    id,
    value: '',
    textContent: '',
    innerHTML: '',
    disabled: false,
    checked: true,
    dataset: {},
    style: {},
    _attrs: {},
    setAttribute(k, v) { this._attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; },
    classList: {
      _set: new Set(id === 'win-workstation' ? ['hidden'] : []),
      add(c) { this._set.add(c); },
      remove(c) { this._set.delete(c); },
      toggle(c, force) {
        if (force === undefined) {
          if (this._set.has(c)) this._set.delete(c); else this._set.add(c);
        } else if (force) {
          this._set.add(c);
        } else {
          this._set.delete(c);
        }
      },
      contains(c) { return this._set.has(c); }
    },
    addEventListener() {},
    appendChild() {},
    removeChild() {},
    querySelector() { return null; },
    querySelectorAll() { return []; },
    getBoundingClientRect() { return { width: 1080, height: 700 }; },
    focus() {},
    scrollIntoView() {}
  };
}
const elements = new Map();
const document = {
  readyState: 'complete',
  head: makeElem('head'),
  body: makeElem('body'),
  getElementById(id) {
    if (!elements.has(id)) elements.set(id, makeElem(id));
    return elements.get(id);
  },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  createElement(tag) { return makeElem(tag); },
  addEventListener() {}
};
const window = {
  document,
  addEventListener() {},
  location: { search: '' }
};
const sandbox = {
  window,
  document,
  console,
  setTimeout,
  clearTimeout,
  AbortController,
  MutationObserver: function() { return { observe() {} }; },
  fetch: undefined,
  URLSearchParams
};
sandbox.globalThis = sandbox;
const code = require('fs').readFileSync(0, 'utf8');
vm.runInNewContext(code, sandbox);
const api = window.TinCanWorkstation;
if (!api || typeof api !== 'object') throw new Error('missing TinCanWorkstation');
for (const fn of ['init', 'refresh', 'openWithContext', 'switchGateway', 'switchMode', 'tileWithSpace', 'dispatch']) {
  if (typeof api[fn] !== 'function') throw new Error('missing method: ' + fn);
}
api.init();
api.switchGateway('heretic');
api.switchGateway('openrouter');
api.switchGateway('tee');
api.switchMode('audit');
api.switchMode('atlas');
api.switchMode('3d');
api.openWithContext('/notes/hello.md');
api.tileWithSpace();
Promise.resolve(api.refresh()).then(() => api.dispatch()).then(() => {
  process.stdout.write('OK:' + api.version);
}).catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    run = subprocess.run(
        [node, "-e", harness],
        input=script,
        text=True,
        capture_output=True,
        check=False,
    )
    assert run.returncode == 0, f"sandbox execution failed: {run.stderr}"
    assert run.stdout.strip() == "OK:1"


def test_mesh_os_html_ui_wires_workstation_and_space_tiling() -> None:
    assert "<!--TC_WORKSTATION_WINDOW-->" not in MESH_OS_HTML_UI
    assert "<!--TC_TITLEBAR" not in MESH_OS_HTML_UI
    assert 'id="win-workstation"' in MESH_OS_HTML_UI
    ws_idx = MESH_OS_HTML_UI.find('id="win-workstation"')
    assert 'data-zen-window="true"' in MESH_OS_HTML_UI[ws_idx : ws_idx + 180]
    assert 'id="dockBtn-win-workstation"' in MESH_OS_HTML_UI
    assert 'id="spaceOpenWorkstationBtn"' in MESH_OS_HTML_UI
    assert "'win-agentspace', 'win-workstation'" in MESH_OS_HTML_UI
    assert "window.location.pathname === '/3dstudio'" in MESH_OS_HTML_UI
    assert "'/workstation'" in MESH_OS_HTML_UI and "singleWindowParam = 'win-agentspace'" in MESH_OS_HTML_UI
    assert "singleWindowParam = 'win-workstation'" in MESH_OS_HTML_UI
    assert "toggleDock3dStudio" in MESH_OS_HTML_UI and 'id="finderTab-3dstudio"' in MESH_OS_HTML_UI
    assert '<span class="window-title tc-titlebar__title" title="3D Studio">3D Studio</span>' in MESH_OS_HTML_UI


def test_mesh_os_html_ui_workstation_window_has_zero_legacy_palette_classes() -> None:
    ws_idx = MESH_OS_HTML_UI.find('id="win-workstation"')
    main_end = MESH_OS_HTML_UI.find("</main>", ws_idx)
    assert ws_idx != -1 and main_end > ws_idx
    workstation_slice = MESH_OS_HTML_UI[ws_idx:main_end]
    assert legacy_palette_classes(workstation_slice) == []


def test_workstation_three_way_route_sync() -> None:
    import server as srv
    from iot_federated_agent_memory.designs_gallery import DESKTOP_MOCKUPS

    assert "/workstation" in srv.SINGLE_WINDOW_ROUTES
    assert "/3dstudio" in srv.SINGLE_WINDOW_ROUTES
    assert "'/workstation'" in MESH_OS_HTML_UI
    assert "'/3dstudio'" in MESH_OS_HTML_UI
    assert "tool: 'win-agentspace'" in MESH_OS_HTML_UI
    assert "tool: 'win-workstation'" in MESH_OS_HTML_UI
    assert "window.location.pathname === '/3dstudio'" in MESH_OS_HTML_UI
    assert "singleWindowParam = 'win-workstation'" in MESH_OS_HTML_UI
    assert "singleWindowParam = 'win-agentspace'" in MESH_OS_HTML_UI
    mockup_ids = {m["id"] for m in DESKTOP_MOCKUPS}
    assert {"ws-studio", "ws-stories", "ws-dual"}.issubset(mockup_ids)


def test_workstation_media_stage_ids_celadon_and_container_rules() -> None:
    from collections import Counter

    html = render_workstation_window_html()
    assert legacy_palette_classes(html) == []
    assert celadonize_classes(html) == html

    required_ids = (
        "wsMediaStage",
        "wsTransformBar",
        "wsCropOverlay",
        "wsMediaWaveformCanvas",
        "wsFileUploadInput",
        "wsDropzone",
        "wsMediaImg",
        "wsMediaVideo",
        "wsMediaAudio",
        "wsMediaModelViewer",
        "wsMediaMeshCanvas",
        "wsMediaMetaBadge",
        "wsAspectSelect",
        "wsAspectLockBtn",
        "wsTargetWidth",
        "wsTargetHeight",
        "wsFitModeSelect",
        "wsCropToggleBtn",
        "wsOutputFormatSelect",
        "wsQualityInput",
        "wsSaveCopyBtn",
        "wsOverwriteBtn",
        "wsDownloadExportBtn",
        "wsMeshScaleInput",
        "wsMeshMaxTexSelect",
        "wsAudioSampleRateSelect",
        "wsAudioLufsToggle",
        "wsOpenInWorkstationBtn",
    )
    for eid in required_ids:
        assert f'id="{eid}"' in html, f"Missing required element id={eid}"

    mesh_counts = Counter(re.findall(r'(?<![\w-])id="([^"]+)"', MESH_OS_HTML_UI))
    for eid in required_ids:
        assert mesh_counts[eid] == 1, f"Collision or missing in MESH_OS_HTML_UI for id={eid}"

    assert "@container wsbody" in html
    assert "#wsMediaStage" in html and "#wsTransformBar" in html
    assert "tc-dragging-window" in html
    assert 'typeof ResizeObserver === \'function\'' in html or 'typeof ResizeObserver === "function"' in html


def test_workstation_media_stage_stream_thumbnails_upload_and_transform_vm() -> None:
    node = shutil.which("node")
    assert node is not None, "Node.js is required for workstation media VM tests"

    html = render_workstation_window_html()
    script = _extract_inline_script(html)

    harness = r"""
const vm = require('vm');
const assert = require('assert');

function makeElem(id) {
  const ctx2d = {
    fillStyle: '',
    strokeStyle: '',
    lineWidth: 1,
    font: '',
    clearRect() {},
    fillRect() {},
    beginPath() {},
    moveTo() {},
    lineTo() {},
    closePath() {},
    stroke() {},
    fillText() {},
    setTransform() {}
  };
  return {
    id,
    value: '',
    src: '',
    textContent: '',
    innerHTML: '',
    disabled: false,
    checked: false,
    dataset: {},
    style: {},
    _attrs: {},
    setAttribute(k, v) { this._attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; },
    classList: {
      _set: new Set(id === 'win-workstation' ? ['hidden'] : []),
      add(c) { this._set.add(c); },
      remove(c) { this._set.delete(c); },
      toggle(c, force) {
        if (force === undefined) {
          if (this._set.has(c)) this._set.delete(c); else this._set.add(c);
        } else if (force) {
          this._set.add(c);
        } else {
          this._set.delete(c);
        }
      },
      contains(c) { return this._set.has(c); }
    },
    addEventListener() {},
    appendChild() {},
    removeChild() {},
    click() {},
    getContext() { return ctx2d; },
    querySelector() { return null; },
    querySelectorAll() { return []; },
    getBoundingClientRect() { return { width: 480, height: 220 }; },
    focus() {},
    scrollIntoView() {}
  };
}

const elements = new Map();
const fetchLog = [];
const document = {
  readyState: 'complete',
  head: makeElem('head'),
  body: makeElem('body'),
  getElementById(id) {
    if (!elements.has(id)) elements.set(id, makeElem(id));
    return elements.get(id);
  },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  createElement(tag) { return makeElem(tag); },
  addEventListener() {}
};

const window = {
  document,
  devicePixelRatio: 2,
  customElements: { get: () => null },
  addEventListener() {},
  location: { search: '', href: '' }
};

const sandbox = {
  window,
  document,
  console,
  setTimeout,
  clearTimeout,
  AbortController,
  MutationObserver: function() { return { observe() {}, disconnect() {} }; },
  URLSearchParams,
  btoa: (s) => Buffer.from(s, 'binary').toString('base64'),
  atob: (s) => Buffer.from(s, 'base64').toString('binary'),
  URL: {
    createObjectURL: () => 'blob:mock-export',
    revokeObjectURL: () => {}
  },
  Blob: function(parts, opts) { this.parts = parts; this.type = opts && opts.type; },
  fetch: async (url, opts) => {
    const u = String(url);
    const body = opts && opts.body ? JSON.parse(opts.body) : null;
    fetchLog.push({ url: u, method: (opts && opts.method) || 'GET', body });
    if (u.startsWith('/api/space/ls')) {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          files: [
            { path: '/images/hero.png', size_bytes: 4096, sha256: 'sha_img_1' },
            { path: '/videos/clip.mp4', size_bytes: 5000000, sha256: 'sha_vid_1' },
            { path: '/audio/beat.wav', size_bytes: 120000, sha256: 'sha_aud_1' },
            { path: '/models3d/statue.glb', size_bytes: 3500000, sha256: 'sha_glb_1' }
          ],
          merkle_root: 'abc123'
        })
      };
    }
    if (u === '/api/media/probe') {
      const p = body.path;
      if (p.endsWith('.png')) {
        return { ok: true, status: 200, json: async () => ({ ok: true, probe: { modality: 'image', width: 1600, height: 900, ext: '.png', sha256: 'sha_img_1', mime_type: 'image/png' } }) };
      }
      if (p.endsWith('.mp4')) {
        return { ok: true, status: 200, json: async () => ({ ok: true, probe: { modality: 'video', width: 1280, height: 720, duration_sec: 4.5, ext: '.mp4', sha256: 'sha_vid_1', mime_type: 'video/mp4' } }) };
      }
      if (p.endsWith('.wav')) {
        return { ok: true, status: 200, json: async () => ({ ok: true, probe: { modality: 'audio', duration_sec: 3.2, sample_rate: 48000, lufs_integrated: -14.2, waveform_peaks: [0.2, 0.8, 0.5, 0.9], ext: '.wav', sha256: 'sha_aud_1', mime_type: 'audio/wav' } }) };
      }
      if (p.endsWith('.glb')) {
        return { ok: true, status: 200, json: async () => ({ ok: true, probe: { modality: 'model3d', vertex_count: 1420, bounds_min: [-1, 0, -1], bounds_max: [1, 2, 1], ext: '.glb', sha256: 'sha_glb_1', mime_type: 'model/gltf-binary' } }) };
      }
    }
    if (u === '/api/space/file') {
      return { ok: true, status: 200, json: async () => ({ ok: true, path: body.path, sha256: 'sha_up_1' }) };
    }
    if (u === '/api/media/transform') {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          ok: true,
          path: body.mode === 'overwrite' ? body.path : '/images/hero_800x450.webp',
          sha256: 'sha_tx_2',
          raw_url: '/api/space/file?raw=1&scope=user&owner_id=default_user&path=%2Fimages%2Fhero_800x450.webp&v=sha_tx_2',
          probe: { modality: 'image', width: 800, height: 450, ext: '.webp', sha256: 'sha_tx_2', mime_type: 'image/webp' }
        })
      };
    }
    if (u === '/api/media/export') {
      return {
        ok: true,
        status: 200,
        headers: { get: (k) => k.toLowerCase() === 'content-disposition' ? 'attachment; filename="hero_800x450.webp"' : '' },
        blob: async () => new sandbox.Blob(['mock'], { type: 'image/webp' })
      };
    }
    if (u === '/api/omni/route') {
      return { ok: true, status: 200, json: async () => ({ ok: true, result: { operation_id: 'op_1', saved_files: ['/images/out.png'] }, saved_to_space: ['/images/out.png'] }) };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  }
};
sandbox.globalThis = sandbox;
const code = require('fs').readFileSync(0, 'utf8');
vm.runInNewContext(code, sandbox);

(async () => {
  const api = window.TinCanWorkstation;
  const st = api.getState();

  // 1. Lazy thumbnails in #wsContextList for image/video files
  st.spaceFiles = [
    { path: '/hero.png', size_bytes: 4096, sha256: 'sha_img_1' },
    { path: '/clip.mp4', size_bytes: 5000000, sha256: 'sha_vid_1' },
    { path: '/notes.md', size_bytes: 120, sha256: 'sha_txt_1' }
  ];
  st.spacePath = '/';
  api.renderContextList();
  const ctxHtml = document.getElementById('wsContextList').innerHTML;
  assert.ok(ctxHtml.includes('loading="lazy"'), 'Missing lazy loading attr');
  assert.ok(ctxHtml.includes('/api/media/preview?w=64&amp;h=64&amp;fit=cover&amp;v=sha_img_1'), 'Missing image thumbnail URL');
  assert.ok(ctxHtml.includes('/api/media/preview?w=64&amp;h=64&amp;fit=cover&amp;v=sha_vid_1'), 'Missing video thumbnail URL');

  // 2. selectContextItem() probes and streams via ?raw=1 without content_b64
  await api.selectContextItem('space', 'file', '/images/hero.png');
  assert.strictEqual(st.selectedSha256, 'sha_img_1');
  assert.ok(document.getElementById('wsMediaImg').src.includes('/api/space/file?raw=1'));
  assert.ok(document.getElementById('wsMediaImg').src.includes('v=sha_img_1'));
  assert.strictEqual(document.getElementById('wsMediaImg').classList.contains('hidden'), false);
  assert.ok(document.getElementById('wsMediaMetaBadge').textContent.includes('1600×900'));

  await api.selectContextItem('space', 'file', '/videos/clip.mp4');
  assert.ok(document.getElementById('wsMediaVideo').src.includes('/api/space/file?raw=1'));
  assert.strictEqual(document.getElementById('wsMediaVideo').classList.contains('hidden'), false);

  await api.selectContextItem('space', 'file', '/audio/beat.wav');
  assert.ok(document.getElementById('wsMediaAudio').src.includes('/api/space/file?raw=1'));
  assert.strictEqual(document.getElementById('wsMediaWaveformCanvas').width, 960);

  await api.selectContextItem('space', 'file', '/models3d/statue.glb');
  assert.ok(document.getElementById('wsMediaModelViewer').src.includes('/api/space/file?raw=1'));
  assert.strictEqual(document.getElementById('wsMediaMeshCanvas').classList.contains('hidden'), false);

  // 3. Aspect ratio & crop math
  const dims = api.computeAspectDimensions(1600, 900, 'w', 800, 'original', 'original');
  assert.strictEqual(dims.width, 800);
  assert.strictEqual(dims.height, 450);

  const cropped = api.applyCropHandleDrag({ x: 0.1, y: 0.1, w: 0.8, h: 0.8 }, 'se', -0.2, -0.2, null);
  assert.ok(cropped.w > 0.5 && cropped.w < 0.7);
  assert.ok(cropped.h > 0.5 && cropped.h < 0.7);

  // 4. Upload via dropzone/input passes mime_type & attaches image_refs on /api/omni/route
  const uploaded = await api.uploadFilesToSpace([{
    name: 'ref_shot.png',
    type: 'image/png',
    arrayBuffer: async () => new Uint8Array([137, 80, 78, 71]).buffer
  }]);
  assert.strictEqual(JSON.stringify(uploaded), JSON.stringify(['/images/ref_shot.png']));
  const spaceWrite = fetchLog.find((c) => c.url === '/api/space/file' && c.method === 'POST');
  assert.ok(spaceWrite && spaceWrite.body.mime_type === 'image/png', 'Upload must pass mime_type');

  await api.runAtlasOrOmniSlash('/image cyberpunk shrine');
  const omniCall = fetchLog.find((c) => c.url === '/api/omni/route');
  assert.ok(omniCall && Array.isArray(omniCall.body.image_refs) && omniCall.body.image_refs.length >= 1, 'Expected image_refs attached to /api/omni/route');

  // 5. Transform overwrite sends expected_sha256 & export calls /api/media/export
  await api.selectContextItem('space', 'file', '/images/hero.png');
  document.getElementById('wsTargetWidth').value = '800';
  document.getElementById('wsTargetHeight').value = '450';
  document.getElementById('wsOutputFormatSelect').value = 'webp';
  await api.runMediaTransform('overwrite');
  const txCall = fetchLog.find((c) => c.url === '/api/media/transform');
  assert.ok(txCall && txCall.body.mode === 'overwrite' && txCall.body.expected_sha256 === 'sha_img_1');

  await api.downloadMediaExport();
  const expCall = fetchLog.find((c) => c.url === '/api/media/export');
  assert.ok(expCall && expCall.body.spec.target_width === 800);

  process.stdout.write('WS_MEDIA_VM_OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    run = subprocess.run(
        [node, "-e", harness],
        input=script,
        text=True,
        capture_output=True,
        check=False,
    )
    assert run.returncode == 0, f"media VM test failed: {run.stderr}"
    assert run.stdout.strip() == "WS_MEDIA_VM_OK"


def test_guard_no_arena_tab_no_demo_strings_and_composer_tip_present() -> None:
    from iot_federated_agent_memory.talk_unified_ui import render_talk_unified_html

    ws_html = render_workstation_window_html()
    ws_start = MESH_OS_HTML_UI.find('id="win-workstation"')
    ws_script_end = MESH_OS_HTML_UI.find("</script>", ws_start)
    assert ws_start != -1 and ws_script_end > ws_start
    mesh_ws_slice = MESH_OS_HTML_UI[ws_start:ws_script_end]

    forbidden_demo = ("torii", "op_3e78434c", "893.4", "98.4%")
    forbidden_arena_tab = (
        "wsArenaModelA",
        "wsArenaModelB",
        "wsArenaRunBtn",
        "wsStage-arena",
        "wsModeBtn-arena",
        'data-ws-mode="arena"',
        'data-ws-tab="arena"',
        "Arena Benchmark",
        "/notes/arena_benchmark.md",
    )
    for surface_name, content in (("workstation_html", ws_html), ("mesh_os_workstation_slice", mesh_ws_slice)):
        low = content.lower()
        for tok in forbidden_demo:
            assert tok not in low, f"Forbidden demo token {tok!r} in {surface_name}"
        for sym in forbidden_arena_tab:
            assert sym not in content, f"Removed Arena tab symbol {sym!r} still in {surface_name}"

    tip = "Tip: tag @model @model in any prompt to run an Arena match."
    assert tip in ws_html
    assert tip in mesh_ws_slice
    assert tip in render_talk_unified_html()
    assert tip in MESH_OS_HTML_UI


def test_inline_arena_billing_precedence_blind_swap_vote_guard_and_programmatic_clear() -> None:
    node = shutil.which("node")
    assert node is not None, "Node.js is required"

    html = render_workstation_window_html()
    script = _extract_inline_script(html)

    harness = r"""
const vm = require('vm');
const assert = require('assert');

function makeElem(id) {
  let _innerHTML = '';
  const el = {
    id, value: '', src: '', textContent: '', disabled: false, checked: true,
    dataset: {}, style: {}, _attrs: {}, _actBtns: [],
    setAttribute(k, v) { this._attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; },
    removeAttribute(k) { delete this._attrs[k]; },
    classList: {
      _set: new Set(id === 'win-workstation' ? ['hidden'] : []),
      add(c) { this._set.add(c); },
      remove(c) { this._set.delete(c); },
      toggle(c, f) { if (f === undefined) { if (this._set.has(c)) this._set.delete(c); else this._set.add(c); } else if (f) this._set.add(c); else this._set.delete(c); },
      contains(c) { return this._set.has(c); }
    },
    addEventListener() {}, appendChild() {}, removeChild() {},
    querySelector() { return null; },
    querySelectorAll(sel) {
      if (sel === '[data-ws-card-act]') return this._actBtns;
      return [];
    },
    getBoundingClientRect() { return { width: 1080, height: 700 }; }, focus() {}, scrollIntoView() {}
  };
  Object.defineProperty(el, 'innerHTML', {
    get() { return _innerHTML; },
    set(v) {
      _innerHTML = String(v || '');
      this._actBtns = [];
      const re = /data-ws-card-act="([^"]+)"[^>]*data-card-id="([^"]+)"(?:\s+data-side="([^"]+)")?/g;
      let m;
      while ((m = re.exec(_innerHTML)) !== null) {
        const act = m[1], cid = m[2], side = m[3] || '';
        this._actBtns.push({
          getAttribute(k) {
            if (k === 'data-ws-card-act') return act;
            if (k === 'data-card-id') return cid;
            if (k === 'data-side') return side;
            return null;
          },
          onclick: null,
        });
      }
    }
  });
  return el;
}

const elements = new Map();
const slashPresetBtns = [
  { dataset: { wsSlashPreset: '/atlas pose /images/frame.jpg --res 1280x720' }, onclick: null },
];
const document = {
  readyState: 'complete', head: makeElem('head'), body: makeElem('body'),
  getElementById(id) { if (!elements.has(id)) elements.set(id, makeElem(id)); return elements.get(id); },
  querySelector() { return null; },
  querySelectorAll(sel) {
    if (sel === '#win-workstation [data-ws-slash-preset]') return slashPresetBtns;
    return [];
  },
  createElement(t) { return makeElem(t); }, addEventListener() {}
};
const window = { document, addEventListener() {}, location: { search: '', href: '' } };
let failSideB = false;
const sandbox = {
  window, document, console, setTimeout, clearTimeout, setInterval, clearInterval,
  AbortController, MutationObserver: function() { return { observe() {}, disconnect() {} }; },
  URLSearchParams,
  fetch: async (url, opts) => {
    const body = opts && opts.body ? JSON.parse(opts.body) : {};
    if (String(url) === '/api/mesh/arena/match') {
      return { ok: true, status: 201, json: async () => ({ match: { match_id: 'm_gate2' } }) };
    }
    if (String(url) === '/api/chat') {
      if (failSideB && body.arena_side === 'B') {
        return { ok: false, status: 502, json: async () => ({ error: 'side B failed', refunded: true }) };
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({
          choices: [{ message: { content: 'Answer ' + body.arena_side } }],
          cost_usd: 0.0,
          billing: { cost_usd: 0.007125, total_tokens: 150 },
        }),
      };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  }
};
sandbox.globalThis = sandbox;
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);

(async () => {
  const api = window.TinCanWorkstation;
  const st = api.getState();
  st.arenaModelsCatalog = [
    { id: 'anthropic/claude-3.7-sonnet', name: 'Claude 3.7 Sonnet', gateway: 'openrouter' },
    { id: 'anthropic/claude-3.5-haiku', name: 'Claude 3.5 Haiku', gateway: 'openrouter' },
    { id: 'google/gemini-2.5-flash', name: 'Gemini 2.5 Flash', gateway: 'openrouter' },
  ];

  // 1. Billing precedence: billing.cost_usd (0.007125 -> $0.00713) overrides top-level cost_usd (0.0)
  const inp = document.getElementById('wsDirectiveInput');
  inp.value = '@claude-3.7-sonnet @gemini-2.5-flash check billing';
  await api.dispatch();
  let htmlOut = document.getElementById('wsInlineArenaThread').innerHTML;
  assert.ok(htmlOut.includes('$0.00713'), 'Expected authoritative billing cost $0.00713, got: ' + htmlOut);
  assert.ok(htmlOut.includes('150 tok'), 'Expected 150 tok from billing.total_tokens');

  // 2. Blind Mode Swap select must NOT leak hidden model names/IDs
  const blindBtn = document.getElementById('wsInlineArenaThread').querySelectorAll('[data-ws-card-act]').find((b) => b.getAttribute('data-ws-card-act') === 'blind');
  assert.ok(blindBtn, 'Missing Blind Mode toggle button');
  blindBtn.onclick();
  htmlOut = document.getElementById('wsInlineArenaThread').innerHTML;
  assert.ok(htmlOut.includes('Blind — vote to reveal'), 'Blind select must show placeholder');
  assert.ok(!htmlOut.includes('anthropic/claude-3.7-sonnet'), 'Blind card HTML must not leak model A ID');
  assert.ok(!htmlOut.includes('google/gemini-2.5-flash'), 'Blind card HTML must not leak model B ID');

  // 3. < 2 succeeded sides disables Vote button
  failSideB = true;
  inp.value = '@claude-3.7-sonnet @gemini-2.5-flash single survivor';
  await api.dispatch();
  htmlOut = document.getElementById('wsInlineArenaThread').innerHTML;
  assert.ok(/data-ws-card-act="vote"[^>]*data-side="A"[^>]*disabled aria-disabled="true"/.test(htmlOut), 'Vote A must be disabled when only 1 side succeeded');

  // 4. Programmatic overwrites clear stale disabled lock & validation
  const dispatchBtn = document.getElementById('wsDispatchBtn');
  const valBox = document.getElementById('wsMentionValidation');
  inp.value = '@claude ambiguous';
  inp.oninput();
  assert.strictEqual(dispatchBtn.disabled, true);
  assert.strictEqual(valBox.classList.contains('hidden'), false);

  inp.value = '/atlas splat';
  api.selectAtlasTask('images2PosedRGBD');
  assert.ok(inp.value.startsWith('/atlas pose'));
  assert.strictEqual(dispatchBtn.disabled, false, 'selectAtlasTask must clear stale disabled lock');
  assert.strictEqual(valBox.classList.contains('hidden'), true);

  inp.value = '@claude ambiguous';
  inp.oninput();
  assert.strictEqual(dispatchBtn.disabled, true);
  api.openWithContext({ directive: '/atlas pose /images/frame.jpg' });
  assert.strictEqual(dispatchBtn.disabled, false, 'openWithContext must clear stale disabled lock');
  assert.strictEqual(valBox.classList.contains('hidden'), true);

  inp.value = '@claude ambiguous';
  inp.oninput();
  assert.strictEqual(dispatchBtn.disabled, true);
  slashPresetBtns[0].onclick();
  assert.strictEqual(dispatchBtn.disabled, false, 'slash preset click must clear stale disabled lock');
  assert.strictEqual(valBox.classList.contains('hidden'), true);

  process.stdout.write('WS_GATE2_FIXES_OK');
})().catch((e) => { console.error(e); process.exit(1); });
"""
    run = subprocess.run([node, "-e", harness], input=script, text=True, capture_output=True, check=False)
    assert run.returncode == 0, f"Gate 2 regression VM test failed:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
    assert run.stdout.strip() == "WS_GATE2_FIXES_OK"
