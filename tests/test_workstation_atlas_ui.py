"""Tests for Terminal Aeonik Workstation World Labs Atlas v2 UI, Slash Omnibar, TinCanShell, and Token Vault."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter

WORKTREE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKTREE_DIR in sys.path:
    sys.path.remove(WORKTREE_DIR)
sys.path.insert(0, WORKTREE_DIR)

PARENT_DIR = os.path.dirname(os.path.dirname(WORKTREE_DIR))
while PARENT_DIR in sys.path:
    sys.path.remove(PARENT_DIR)

for mod in list(sys.modules.keys()):
    if mod.startswith("iot_federated_agent_memory"):
        del sys.modules[mod]

from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI  # noqa: E402
from iot_federated_agent_memory.shell_component import (  # noqa: E402
    SHELL_CSS,
    SHELL_JS,
    apply_shell_component,
)
from iot_federated_agent_memory.token_vault_ui import (  # noqa: E402
    TOKEN_VAULT_CSS,
    TOKEN_VAULT_JS,
    render_token_vault_window_html,
)
from iot_federated_agent_memory.window_chrome import (  # noqa: E402
    legacy_palette_classes,
)
from iot_federated_agent_memory.workstation_ui import (  # noqa: E402
    FALLBACK_MODELS,
    GATEWAY_DEFS,
    MODE_DEFS,
    render_workstation_window_html,
)


def _extract_workstation_script(html: str) -> str:
    m = re.search(
        r'<script\s+id="workstationUiScript"[^>]*>(.*?)</script>',
        html,
        flags=re.DOTALL,
    )
    assert m, "workstationUiScript block must exist inside render_workstation_window_html()"
    return m.group(1)


def test_workstation_gateway_and_mode_defs_include_atlas() -> None:
    assert ("atlas", "Atlas v2", "SPATIAL", "attested", "World Labs Atlas v2") in GATEWAY_DEFS
    gw_keys = [g[0] for g in GATEWAY_DEFS]
    assert {"atlas", "tee", "heretic", "openrouter"}.issubset(gw_keys)

    assert "atlas" in FALLBACK_MODELS
    atlas_model_ids = {m["id"] for m in FALLBACK_MODELS["atlas"]}
    assert {
        "worldlabs/images2PosedRGBD",
        "worldlabs/posedImages2Splats",
        "worldlabs/atlasGenerate",
        "worldlabs/splats2Mesh",
    }.issubset(atlas_model_ids)

    assert ("atlas", "Atlas World & Splat", "/worlds/") in MODE_DEFS
    mode_keys = [m[0] for m in MODE_DEFS]
    assert mode_keys == ["atlas", "3d", "audit"]


def test_workstation_atlas_markup_and_terminal_aeonik_palette() -> None:
    html = render_workstation_window_html()

    # Zero legacy dark-slate or neon Tailwind classes
    assert legacy_palette_classes(html) == []
    for forbidden in ("slate-", "zinc-", "cyan-", "purple-", "emerald-", "indigo-"):
        assert forbidden not in html

    # Strict Aeonik Celadon & Ink + Pitch-Black terminal tokens
    for token in ("#ecf1e6", "#f4f8f0", "#ffffff", "#111111", "#107a47", "#8a1c1c", "#000000"):
        assert token in html.lower()

    # Required DOM elements for Atlas World & Splat stage + Slash Directive Omnibar
    for elem_id in (
        "wsGwBtn-atlas",
        "wsModeBtn-atlas",
        "wsStage-atlas",
        "wsStage-3d",
        "wsStage-audit",
        "wsInlineArenaThread",
        "wsComposerTip",
        "wsDirectiveInput",
        "wsSlashRouteBadge",
        "wsOpenNodeStudioBtn",
        "wsAtlasViewport",
        "wsAtlasEmptyState",
        "wsAtlasSimulatedBadge",
        "wsAtlasOrbitBadge",
        "wsAtlasRubCamBadge",
        "wsAtlasDepthConfidence",
        "wsAtlasFrustumStage",
        "wsAtlasStatusNote",
        "wsAtlasSaveBtn",
        "wsOmniTraceConsole",
        "wsOmniTraceLog",
        "wsStatAtlasVal",
        "wsStatOmniVal",
    ):
        assert f'id="{elem_id}"' in html, f"Missing required element id={elem_id}"

    assert "SLASH DIRECTIVE OMNIBAR (⌘K or /)" in html
    assert "Open in Node Studio" in html
    assert "No world yet — upload images and run /atlas pose" in html
    assert "SIMULATED — no World Labs key / no images" in html
    assert "Pose RGBD $0.05" in html
    assert "24fps Path $0.25" in html
    assert "Splat + GLB $0.50" in html

    # Unique DOM IDs inside Workstation and across MESH_OS_HTML_UI
    ws_ids = re.findall(r'(?<![\w-])id="([^"]+)"', html)
    assert len(ws_ids) == len(set(ws_ids))
    mesh_counts = Counter(re.findall(r'(?<![\w-])id="([^"]+)"', MESH_OS_HTML_UI))
    duplicates = [eid for eid in ws_ids if mesh_counts[eid] != 1]
    assert duplicates == []


def test_workstation_and_shell_have_zero_demo_strings_and_honest_empty_state() -> None:
    html = render_workstation_window_html()
    shell_rendered = apply_shell_component("/*TC_SHELL_CSS*/\n/*TC_SHELL_JS*/")

    ws_start = MESH_OS_HTML_UI.find('id="win-workstation"')
    ws_script_end = MESH_OS_HTML_UI.find("</script>", ws_start)
    assert ws_start != -1 and ws_script_end > ws_start
    mesh_ws_slice = MESH_OS_HTML_UI[ws_start:ws_script_end]

    for surface_name, text in (
        ("workstation_html", html),
        ("mesh_os_workstation_slice", mesh_ws_slice),
        ("shell_css", SHELL_CSS),
        ("shell_js", SHELL_JS),
        ("shell_rendered", shell_rendered),
    ):
        lower = text.lower()
        for forbidden in ("torii", "op_3e78434c", "3e78434c", "893.4", "893.9", "98.4%", "lake ashi"):
            assert forbidden not in lower, f"Forbidden demo string {forbidden!r} found in {surface_name}"

    for forbidden_arena in (
        "wsArenaModelA",
        "wsArenaModelB",
        "wsArenaRunBtn",
        "wsStage-arena",
        "wsModeBtn-arena",
        'data-ws-mode="arena"',
        'data-ws-tab="arena"',
        "Arena Benchmark",
    ):
        assert forbidden_arena not in html, f"Removed Arena tab token {forbidden_arena!r} found in workstation_html"
        assert forbidden_arena not in mesh_ws_slice, f"Removed Arena tab token {forbidden_arena!r} found in mesh_ws_slice"
    assert "Tip: tag @model @model in any prompt to run an Arena match." in html

    # #wsDirectiveInput starts empty (placeholder only)
    m_dir = re.search(r'<textarea id="wsDirectiveInput"[^>]*>(.*?)</textarea>', html, flags=re.DOTALL)
    assert m_dir is not None
    assert m_dir.group(1) == ""

    # #wsOutputTargetTag starts at /worlds/
    m_tag = re.search(r'<span id="wsOutputTargetTag"[^>]*>(.*?)</span>', html, flags=re.DOTALL)
    assert m_tag is not None
    assert m_tag.group(1) == "/worlds/"

    # #wsAtlasStageMeta starts at "No world yet"
    m_meta = re.search(r'<span id="wsAtlasStageMeta"[^>]*>(.*?)</span>', html, flags=re.DOTALL)
    assert m_meta is not None
    assert m_meta.group(1) == "No world yet"

    # #wsAtlasEmptyState visible initially; telemetry/stage badges start hidden
    m_empty = re.search(r'<div id="wsAtlasEmptyState" class="([^"]+)">(.*?)</div>', html, flags=re.DOTALL)
    assert m_empty is not None
    assert "hidden" not in m_empty.group(1)
    assert m_empty.group(2) == "No world yet — upload images and run /atlas pose"

    for hidden_id in (
        "wsAtlasSimulatedBadge",
        "wsAtlasOrbitBadge",
        "wsAtlasRubCamBadge",
        "wsAtlasDepthConfidence",
        "wsAtlasFrustumStage",
    ):
        m_el = re.search(rf'id="{hidden_id}" class="([^"]+)"[^>]*>(.*?)</', html, flags=re.DOTALL)
        assert m_el is not None, f"Could not inspect {hidden_id}"
        assert "hidden" in m_el.group(1), f"{hidden_id} must start hidden"
        if hidden_id != "wsAtlasSimulatedBadge":
            assert m_el.group(2).strip() == "", f"{hidden_id} must start empty"

    # #wsOmniTraceLog starts strictly with prompt line only
    m_log = re.search(r'<pre id="wsOmniTraceLog"[^>]*>(.*?)</pre>', html, flags=re.DOTALL)
    assert m_log is not None
    assert m_log.group(1) == "you@tincan:~/space$ "


def test_workstation_js_slash_omnibar_and_atlas_dispatch() -> None:
    node = shutil.which("node")
    assert node is not None, "Node.js is required to verify workstation JS"

    html = render_workstation_window_html()
    script = _extract_workstation_script(html)

    check = subprocess.run(
        [node, "--check", "-"],
        input=script,
        text=True,
        capture_output=True,
        check=False,
    )
    assert check.returncode == 0, f"node --check failed: {check.stderr}"

    harness = r"""
const vm = require('vm');
const assert = require('assert');

function makeElem(id) {
  const initialHidden = new Set([
    'win-workstation',
    'wsAtlasSimulatedBadge',
    'wsAtlasOrbitBadge',
    'wsAtlasRubCamBadge',
    'wsAtlasCamSummary',
    'wsAtlasDepthConfidence',
    'wsAtlasFrustumStage',
  ]);
  return {
    id,
    value: '',
    textContent: id === 'wsOmniTraceLog' ? 'you@tincan:~/space$ ' : '',
    innerHTML: '',
    disabled: false,
    checked: true,
    dataset: {},
    style: {},
    _attrs: {},
    setAttribute(k, v) { this._attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; },
    classList: {
      _set: new Set(initialHidden.has(id) ? ['hidden'] : []),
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
const fetchCalls = [];
let mockOmniResponder = null;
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
  fetch: async (url, opts) => {
    const bodyObj = opts && opts.body ? JSON.parse(opts.body) : null;
    fetchCalls.push({ url: String(url), body: bodyObj });
    if (String(url) === '/api/omni/route') {
      if (typeof mockOmniResponder === 'function') {
        return mockOmniResponder(bodyObj);
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({
          ok: true,
          simulated: true,
          route: {
            is_slash: true,
            command: 'atlas',
            subcommand: 'splat',
            modality: 'atlas',
            model: 'worldlabs/posedImages2Splats',
            atlas_task: 'posedImages2Splats',
            pill_label: '● /atlas splat',
          },
          result: {
            ok: true,
            simulated: true,
            operation_id: 'op_alpha123456',
            response: {
              depthConfidence: 0.912,
              frames: [
                {
                  camera: {
                    intrinsics: { fx: 612.5, fy: 614.0 },
                    extrinsics: { centroidWorld: [0.5, 1.2, -8.4] },
                  },
                },
              ],
            },
          },
          saved_to_space: {
            scope: 'user',
            owner_id: 'default_user',
            files: [
              '/worlds/scene_alpha/refinedSplats_2M.spz',
              '/models3d/scene_alpha_mesh.glb',
            ],
            path: '/worlds/scene_alpha/refinedSplats_2M.spz',
          },
        })
      };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  }
};
sandbox.globalThis = sandbox;
const code = require('fs').readFileSync(0, 'utf8');
vm.runInNewContext(code, sandbox);

(async () => {
  const api = window.TinCanWorkstation;
  assert.ok(api, 'TinCanWorkstation missing');

  // Verify initial state has no seeded demo values
  const st = api.getState();
  assert.strictEqual(st.lastAtlasOpId, '');
  assert.strictEqual(st.lastAtlasPath, '');
  assert.strictEqual(st.lastAtlasRubCam, null);
  assert.strictEqual(st.lastAtlasSimulated, false);
  assert.strictEqual(st.lastAtlasDepthConfidence, null);

  // Empty dispatch in atlas mode must not call /api/omni/route with fake torii command
  await api.dispatch();
  assert.strictEqual(fetchCalls.filter((c) => c.url === '/api/omni/route').length, 0);
  assert.ok(document.getElementById('wsAtlasStatusNote').textContent.includes('Enter an /atlas directive'));

  // openInNodeStudio with empty input must not pass a fake command
  const nodeStudioCalls = [];
  window.TinCanNodeStudio = { runSlashCommand: (c) => nodeStudioCalls.push(c) };
  api.openInNodeStudio();
  assert.strictEqual(nodeStudioCalls.length, 0);

  // saveAtlasToSpace without lastAtlasOpId must not call /api/atlas/operations/download
  await api.saveAtlasToSpace();
  assert.strictEqual(fetchCalls.filter((c) => c.url === '/api/atlas/operations/download').length, 0);

  // Verify all 8 slash commands parse cleanly without torii defaults
  const slashFixtures = [
    ['/atlas splat /images/frame.jpg --views 14', 'atlas', '● /atlas splat'],
    ['/image --model flux-2-max cyberpunk plaza', 'image', '◐ /image'],
    ['/video --fps 24 courtyard flythrough', 'video', '▶ /video'],
    ['/audio music koto rain', 'audio', '♪ /audio music'],
    ['/3d --tier Regular stone lantern', '3d', '◆ /3d'],
    ['/rig --anim walk /models3d/guardian.glb', 'rig', '🦴 /rig'],
    ['/text summarize world telemetry', 'text', '¶ /text'],
    ['/mux --video /videos/a.mp4 --audio /audio/b.wav', 'mux', '⊕ /mux'],
  ];
  for (const [cmd, expectedVerb, expectedPill] of slashFixtures) {
    const parsed = api.parseSlashDirective(cmd);
    assert.strictEqual(parsed.is_slash, true, 'Expected is_slash for ' + cmd);
    assert.strictEqual(parsed.command, expectedVerb);
    assert.strictEqual(parsed.pill_label, expectedPill);
    assert.strictEqual(parsed.target_path.toLowerCase().includes('torii'), false);
  }

  // Test typing into #wsDirectiveInput updates #wsSlashRouteBadge
  const dirInput = document.getElementById('wsDirectiveInput');
  dirInput.value = '/audio music ambient rain';
  if (typeof dirInput.oninput === 'function') dirInput.oninput();
  assert.strictEqual(document.getElementById('wsSlashRouteBadge').textContent, '♪ /audio music');

  // 1. Test mocked failing /api/omni/route (HTTP 422) -> FAILED job, error stage, + ERROR, zero fake numbers
  mockOmniResponder = async () => ({
    ok: false,
    status: 422,
    json: async () => ({ ok: false, error: 'World Labs requires at least 2 posed views' }),
  });
  dirInput.value = '/atlas splat /images/frame.jpg --views 14';
  if (typeof dirInput.oninput === 'function') dirInput.oninput();
  await api.dispatch();

  assert.strictEqual(st.lastAtlasOpId, '');
  assert.strictEqual(st.lastAtlasRubCam, null);
  assert.strictEqual(st.jobs[0].status, 'FAILED');
  assert.ok(document.getElementById('wsJobQueueList').innerHTML.includes('ws-badge--danger'));
  assert.ok(document.getElementById('wsJobQueueList').innerHTML.includes('FAILED'));
  assert.ok(document.getElementById('wsAtlasEmptyState').classList.contains('is-error'));
  assert.strictEqual(document.getElementById('wsAtlasEmptyState').classList.contains('hidden'), false);
  assert.ok(document.getElementById('wsAtlasEmptyState').textContent.includes('World Labs requires at least 2 posed views'));
  assert.ok(document.getElementById('wsAtlasStatusNote').textContent.includes('ERROR: World Labs requires at least 2 posed views'));
  assert.ok(document.getElementById('wsOmniTraceLog').textContent.includes('+ ERROR: World Labs requires at least 2 posed views'));
  assert.strictEqual(document.getElementById('wsAtlasRubCamBadge').classList.contains('hidden'), true);
  assert.strictEqual(document.getElementById('wsAtlasDepthConfidence').classList.contains('hidden'), true);
  assert.strictEqual(document.getElementById('wsStagedList').innerHTML.includes('STAGED'), false);

  // 2. Test mocked { ok: false } HTTP 200 response -> also treated as FAILED
  mockOmniResponder = async () => ({
    ok: true,
    status: 200,
    json: async () => ({ ok: false, error: 'WLT upstream rejected payload' }),
  });
  await api.dispatch();
  assert.strictEqual(st.jobs[0].status, 'FAILED');
  assert.ok(document.getElementById('wsOmniTraceLog').textContent.includes('+ ERROR: WLT upstream rejected payload'));

  // 3. Test simulated: true response with saved_to_space.files & frames[0].camera.intrinsics & depthConfidence
  mockOmniResponder = null;
  await api.dispatch();

  const omniCall = fetchCalls.find((c) => c.url === '/api/omni/route');
  assert.ok(omniCall, 'Expected POST to /api/omni/route');
  assert.ok(omniCall.body.command.startsWith('/atlas splat'));
  assert.strictEqual(document.getElementById('wsAtlasSimulatedBadge').classList.contains('hidden'), false);
  assert.strictEqual(document.getElementById('wsAtlasSimulatedBadge').textContent, 'SIMULATED — no World Labs key / no images');
  assert.strictEqual(document.getElementById('wsAtlasRubCamBadge').classList.contains('hidden'), false);
  assert.ok(document.getElementById('wsAtlasRubCamBadge').textContent.includes('fx=612.5'));
  assert.ok(document.getElementById('wsAtlasRubCamBadge').textContent.includes('fy=614.0'));
  assert.strictEqual(document.getElementById('wsAtlasDepthConfidence').classList.contains('hidden'), false);
  assert.strictEqual(document.getElementById('wsAtlasDepthConfidence').textContent, '+91.2% Depth Confidence');
  assert.ok(document.getElementById('wsStagedList').innerHTML.includes('/worlds/scene_alpha/refinedSplats_2M.spz'));
  assert.ok(document.getElementById('wsStagedList').innerHTML.includes('/models3d/scene_alpha_mesh.glb'));

  // 4. Test live response WITHOUT camera or depthConfidence -> badges stay hidden & empty
  mockOmniResponder = async () => ({
    ok: true,
    status: 200,
    json: async () => ({
      ok: true,
      simulated: false,
      result: {
        ok: true,
        simulated: false,
        operation_id: 'op_live_nocam',
      },
      saved_to_space: {
        files: ['/worlds/live_scene/model.spz'],
      },
    }),
  });
  await api.dispatch();
  assert.strictEqual(document.getElementById('wsAtlasSimulatedBadge').classList.contains('hidden'), true);
  assert.strictEqual(document.getElementById('wsAtlasRubCamBadge').classList.contains('hidden'), true);
  assert.strictEqual(document.getElementById('wsAtlasRubCamBadge').textContent, '');
  assert.strictEqual(document.getElementById('wsAtlasDepthConfidence').classList.contains('hidden'), true);
  assert.strictEqual(document.getElementById('wsAtlasDepthConfidence').textContent, '');
  assert.strictEqual(st.lastAtlasRubCam, null);
  assert.strictEqual(st.lastAtlasDepthConfidence, null);
  assert.ok(document.getElementById('wsStagedList').innerHTML.includes('/worlds/live_scene/model.spz'));

  // Test Open in Node Studio button
  api.openInNodeStudio();
  assert.strictEqual(document.getElementById('win-nodes').classList.contains('hidden'), false);
  process.stdout.write('WS_ATLAS_OK');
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
    assert run.returncode == 0, f"Workstation VM test failed: {run.stderr}"
    assert run.stdout.strip() == "WS_ATLAS_OK"


def test_tincan_shell_pitch_black_and_omni_slash_commands() -> None:
    # Always-Dark Pitch-Black #000000 with #ffffff border and zero legacy palette classes
    assert "#000000" in SHELL_CSS.lower()
    assert "1.5px solid #ffffff" in SHELL_CSS.lower()
    assert legacy_palette_classes(SHELL_CSS) == []
    assert legacy_palette_classes(SHELL_JS) == []
    for forbidden in ("slate-", "zinc-", "cyan-", "purple-", "emerald-", "indigo-"):
        assert forbidden not in SHELL_CSS
        assert forbidden not in SHELL_JS

    rendered = apply_shell_component("/*TC_SHELL_CSS*/\n/*TC_SHELL_JS*/")
    assert "/api/omni/route" in rendered

    node = shutil.which("node")
    assert node is not None, "Node.js is required to test SHELL_JS"

    check = subprocess.run(
        [node, "--check", "-"],
        input=SHELL_JS,
        text=True,
        capture_output=True,
        check=False,
    )
    assert check.returncode == 0, f"SHELL_JS syntax check failed: {check.stderr}"

    harness = r"""
const vm = require('vm');
const assert = require('assert');

const postedPayloads = [];
let shellMockMode = 'real';
const sandbox = {
  console,
  setInterval: () => 0,
  clearInterval: () => {},
  setTimeout: () => 0,
  CustomEvent: function(name, init) { this.name = name; this.detail = init && init.detail; },
  localStorage: { getItem: () => 'aeonik' },
  currentSpaceScope: 'user',
  currentSpaceOwner: 'owner_atlas',
  myPeerId: 'peer_atlas',
  document: {
    getElementById: () => null,
    querySelectorAll: () => [],
  },
  window: {
    addEventListener: () => {},
    dispatchEvent: () => {},
  },
  fetch: async (url, opts) => {
    const body = opts && opts.body ? JSON.parse(opts.body) : {};
    postedPayloads.push({ url, body });
    if (shellMockMode === 'error') {
      return {
        ok: false,
        status: 500,
        json: async () => ({ ok: false, error: 'Upstream Atlas error' }),
      };
    }
    if (shellMockMode === 'nocam') {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          ok: true,
          simulated: false,
          route: {
            is_slash: true,
            command: 'atlas',
            subcommand: 'pose',
            modality: 'atlas',
            model: 'worldlabs/images2PosedRGBD',
            pill_label: '● /atlas pose',
          },
          result: {
            operation_id: 'op_nocam_123',
            simulated: false,
          },
          saved_to_space: {
            files: ['/worlds/nocam/pose.json'],
          },
        }),
      };
    }
    return {
      ok: true,
      status: 200,
      json: async () => ({
        ok: true,
        simulated: shellMockMode === 'simulated',
        route: {
          is_slash: true,
          command: body.command.split(/\s+/)[0].replace(/^\//, ''),
          subcommand: 'splat',
          modality: body.command.startsWith('/audio') ? 'audio' : 'atlas',
          model: body.command.startsWith('/audio') ? 'google/lyria-3.5' : 'worldlabs/posedImages2Splats',
          pill_label: body.command.startsWith('/audio') ? '♪ /audio music' : '● /atlas splat'
        },
        result: {
          operation_id: 'op_alpha123456',
          simulated: shellMockMode === 'simulated',
          rub_camera: { fx: 612.5, fy: 614.0 },
          depthConfidence: 0.912,
          sparkline: body.command.startsWith('/audio') ? '│┃│┃┃│┃┃' : undefined,
          lufs: -14.0,
          saved_files: [
            '/worlds/scene_alpha/refinedSplats_2M.spz',
            '/models3d/scene_alpha_rigged.glb'
          ]
        },
        saved_to_space: {
          scope: 'user',
          owner_id: 'owner_atlas',
          files: [
            '/worlds/scene_alpha/refinedSplats_2M.spz',
            '/models3d/scene_alpha_rigged.glb'
          ],
          path: '/worlds/scene_alpha/refinedSplats_2M.spz'
        }
      })
    };
  }
};
sandbox.window.TinCanShell = null;
const code = require('fs').readFileSync(0, 'utf8');
vm.runInNewContext(code, sandbox);

(async () => {
  const shell = sandbox.window.TinCanShell;
  assert.ok(shell && typeof shell.run === 'function', 'TinCanShell.run missing');

  const commands = [
    '/atlas splat /images/frame.jpg --views 14 --mesh --rig walk',
    '/image --model gemini-nano-banana-2.1 neon courtyard',
    '/video --model kling-4.0 canyon flythrough',
    '/audio music Japanese koto & rain',
    '/3d --model hyper3d/rodin-v2.5 guardian statue',
    '/rig --anim walk /models3d/guardian.glb',
    '/text architectural critique',
    '/mux --video /videos/scene.mp4 --audio /audio/koto.wav',
  ];

  for (const cmd of commands) {
    const res = await shell.run(cmd);
    assert.strictEqual(res.ok, true, 'Command failed: ' + cmd + ' -> ' + res.text);
    assert.ok(res.text.includes('op_alpha123456'), 'Missing operation ID in output');
    assert.ok(res.text.includes('/worlds/scene_alpha/refinedSplats_2M.spz'), 'Missing saved VFS path from saved_to_space.files');
  }

  assert.strictEqual(postedPayloads.length, commands.length);
  assert.strictEqual(postedPayloads[0].url, '/api/omni/route');
  assert.strictEqual(postedPayloads[0].body.command, commands[0]);
  assert.strictEqual(postedPayloads[0].body.prompt, commands[0]);
  assert.strictEqual(postedPayloads[0].body.scope, 'user');
  assert.strictEqual(postedPayloads[0].body.owner_id, 'owner_atlas');

  const atlasRes = await shell.run(commands[0]);
  assert.ok(atlasRes.text.includes('fx=612.5') && atlasRes.text.includes('fy=614.0'));
  assert.ok(atlasRes.text.includes('+91.2% Depth Confidence'));

  const audioRes = await shell.run(commands[3]);
  assert.ok(audioRes.text.includes('│┃│┃┃│┃┃'));

  shellMockMode = 'simulated';
  const simRes = await shell.run(commands[0]);
  assert.ok(simRes.text.includes('SIMULATED — no World Labs key / no images'));

  shellMockMode = 'nocam';
  const nocamRes = await shell.run('/atlas pose /images/frame.jpg');
  assert.strictEqual(nocamRes.ok, true);
  assert.strictEqual(nocamRes.text.includes('RUB Cam:'), false);
  assert.strictEqual(nocamRes.text.includes('Depth Confidence'), false);
  assert.ok(nocamRes.text.includes('/worlds/nocam/pose.json'));

  shellMockMode = 'error';
  const errRes = await shell.run('/atlas pose /images/frame.jpg');
  assert.strictEqual(errRes.ok, false);
  assert.ok(errRes.text.includes('Upstream Atlas error'));

  process.stdout.write('SHELL_OMNI_OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    run = subprocess.run(
        [node, "-e", harness],
        input=SHELL_JS,
        text=True,
        capture_output=True,
        check=False,
    )
    assert run.returncode == 0, f"SHELL_JS VM execution failed: {run.stderr}"
    assert run.stdout.strip() == "SHELL_OMNI_OK"


def test_token_vault_worldlabs_atlas_pool_indicator() -> None:
    html = render_token_vault_window_html()

    assert legacy_palette_classes(html) == []
    assert legacy_palette_classes(TOKEN_VAULT_CSS) == []
    assert legacy_palette_classes(TOKEN_VAULT_JS) == []
    for forbidden in ("slate-", "zinc-", "cyan-", "purple-", "emerald-", "indigo-"):
        assert forbidden not in html
        assert forbidden not in TOKEN_VAULT_CSS

    assert "World Labs Atlas v2" in html
    assert "WLT_API_KEY" in html
    assert "1,000 CR = $1.00" in html
    for elem_id in ("tvAtlasPoolCard", "tvAtlasPoolVal", "tvAtlasPoolSub", "tvAtlasBillingStatusBadge"):
        assert f'id="{elem_id}"' in html


def test_workstation_media_stage_slash_commands_and_docked_container_css() -> None:
    html = render_workstation_window_html()
    assert "@container wsbody" in html
    assert "#wsMediaStage" in html
    assert "#wsTransformBar" in html
    assert 'id="wsMediaStage"' in html
    assert 'id="wsTransformBar"' in html
    assert 'id="wsDropzone"' in html
    assert 'id="wsFileUploadInput"' in html
    assert legacy_palette_classes(html) == []

    node = shutil.which("node")
    assert node is not None
    script = _extract_workstation_script(html)
    harness = r"""
const vm = require('vm');
const assert = require('assert');
function makeElem(id) {
  return {
    id, value: '', src: '', textContent: '', innerHTML: '', disabled: false, checked: false,
    dataset: {}, style: {}, _attrs: {},
    setAttribute(k, v) { this._attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; },
    classList: {
      _set: new Set(id === 'win-workstation' ? ['hidden'] : []),
      add(c) { this._set.add(c); },
      remove(c) { this._set.delete(c); },
      toggle(c, f) { if (f === undefined) { if (this._set.has(c)) this._set.delete(c); else this._set.add(c); } else if (f) this._set.add(c); else this._set.delete(c); },
      contains(c) { return this._set.has(c); }
    },
    addEventListener() {}, appendChild() {}, removeChild() {},
    getContext() { return { clearRect() {}, fillRect() {}, beginPath() {}, moveTo() {}, lineTo() {}, closePath() {}, stroke() {}, fillText() {}, setTransform() {} }; },
    querySelector() { return null; }, querySelectorAll() { return []; },
    getBoundingClientRect() { return { width: 480, height: 220 }; }, focus() {}, scrollIntoView() {}
  };
}
const elements = new Map();
const fetchBodies = [];
const document = {
  readyState: 'complete', head: makeElem('head'), body: makeElem('body'),
  getElementById(id) { if (!elements.has(id)) elements.set(id, makeElem(id)); return elements.get(id); },
  querySelector() { return null; }, querySelectorAll() { return []; },
  createElement(t) { return makeElem(t); }, addEventListener() {}
};
const window = { document, addEventListener() {}, location: { search: '', href: '' } };
const sandbox = {
  window, document, console, setTimeout, clearTimeout, AbortController,
  MutationObserver: function() { return { observe() {}, disconnect() {} }; },
  URLSearchParams,
  fetch: async (url, opts) => {
    const body = opts && opts.body ? JSON.parse(opts.body) : null;
    fetchBodies.push({ url: String(url), body });
    if (String(url) === '/api/omni/route') {
      const cmd = (body && body.command) || '';
      const outPath = cmd.startsWith('/mux') ? '/videos/muxed.mp4' : (cmd.startsWith('/audio') ? '/audio/koto.wav' : '/images/shrine.png');
      return { ok: true, status: 200, json: async () => ({ ok: true, result: { operation_id: 'op_m', saved_files: [outPath], sha256: 'sha_out' }, saved_to_space: [outPath] }) };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  }
};
sandbox.globalThis = sandbox;
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);

(async () => {
  const api = window.TinCanWorkstation;
  api.attachImageRef({ name: 'ref.jpg', path: '/images/ref.jpg', mimeType: 'image/jpeg', sha256: 'sha_ref' });
  await api.runAtlasOrOmniSlash('/image neon courtyard');
  assert.ok(document.getElementById('wsMediaImg').src.includes('/api/space/file?raw=1'));
  await api.runAtlasOrOmniSlash('/mux --video /videos/a.mp4 --audio /audio/b.wav');
  assert.ok(document.getElementById('wsMediaVideo').src.includes('/api/space/file?raw=1'));
  await api.runAtlasOrOmniSlash('/audio music koto');
  assert.ok(document.getElementById('wsMediaAudio').src.includes('/api/space/file?raw=1'));
  const routeCalls = fetchBodies.filter((x) => x.url === '/api/omni/route');
  assert.strictEqual(routeCalls.length, 3);
  assert.ok(routeCalls[0].body.image_refs && routeCalls[0].body.image_refs[0].path === '/images/ref.jpg');
  process.stdout.write('WS_MEDIA_ATLAS_OK');
})().catch((e) => { console.error(e); process.exit(1); });
"""
    run = subprocess.run([node, "-e", harness], input=script, text=True, capture_output=True, check=False)
    assert run.returncode == 0, f"Workstation media atlas VM test failed: {run.stderr}"
    assert run.stdout.strip() == "WS_MEDIA_ATLAS_OK"
