"""Tests for Mesh OS Zen Interior Design System."""

import pytest
from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI


def test_mesh_os_ui_zen_css_variables():
    """Verify Zen Interior CSS variables are defined in :root."""
    html = MESH_OS_HTML_UI
    assert "--sumi: #0e0d0b;" in html
    assert "--sumi-2: #17150f;" in html
    assert "--sumi-card: #201d16;" in html
    assert "--sumi-well: #0a0907;" in html
    assert "--washi: #ece6da;" in html
    assert "--washi-quiet: rgba(236, 230, 218, 0.70);" in html
    assert "--washi-dim: rgba(236, 230, 218, 0.40);" in html
    assert "--line: rgba(236, 230, 218, 0.14);" in html
    assert "--kaki: #d0703f;" in html
    assert "--rust: #964622;" in html
    assert "--moss: #42522e;" in html
    assert "--indigo: #2e365c;" in html
    assert "--mincho: 'Shippori Mincho', serif;" in html
    assert "--gothic: 'Zen Kaku Gothic New', sans-serif;" in html


def test_mesh_os_ui_zen_fonts():
    """Verify Shippori Mincho and Zen Kaku Gothic New Google Fonts are loaded."""
    html = MESH_OS_HTML_UI
    assert "Shippori+Mincho" in html
    assert "Zen+Kaku+Gothic+New" in html


def test_mesh_os_ui_zen_dirt_surface():
    """Verify inline SVG feTurbulence dirty-gradient ambient noise filter is present."""
    html = MESH_OS_HTML_UI
    assert 'id="zenDirtSurface"' in html
    assert 'id="zenDirt"' in html
    assert "<feTurbulence" in html
    assert 'baseFrequency="0.75"' in html


def test_mesh_os_ui_zen_windows_attributes():
    """Verify all 11 windows have data-zen-window="true" attribute."""
    html = MESH_OS_HTML_UI
    expected_windows = [
        "win-terminal",
        "win-tv",
        "win-arena",
        "win-call",
        "win-comms",
        "win-quests",
        "win-moderator",
        "win-billing",
        "win-board",
        "win-network",
        "win-agentspace",
        "win-copilot",
        "win-ai-home",
    ]
    for win_id in expected_windows:
        assert f'id="{win_id}"' in html, f"Window {win_id} missing from HTML"
        snippet = html[html.find(f'id="{win_id}"') : html.find(f'id="{win_id}"') + 150]
        assert 'data-zen-window="true"' in snippet, f"Window {win_id} missing data-zen-window attribute: {snippet}"


def test_mesh_os_ui_zen_modal():
    """Verify accountSetupModal has data-zen-modal="true" attribute."""
    html = MESH_OS_HTML_UI
    assert 'id="accountSetupModal"' in html
    modal_idx = html.find('id="accountSetupModal"')
    snippet = html[modal_idx : modal_idx + 150]
    assert 'data-zen-modal="true"' in snippet


def test_mesh_os_ui_one_click_terminal_installer():
    """Verify One-Click Terminal Installer controls exist via install_card component."""
    html = MESH_OS_HTML_UI
    assert 'data-tc-install=' in html
    assert 'data-role="display"' in html
    assert 'href="/install.command"' in html
    assert 'data-tab="curl"' in html
    assert 'data-action="copy-install"' in html


def test_format_board_mentions_does_not_corrupt_celadon_hex_classes():
    """Verify single-pass formatBoardMentions never re-parses #f4f8f0/#111111 inside span attributes."""
    import json
    import re
    import shutil
    import subprocess

    html = MESH_OS_HTML_UI
    esc_match = re.search(r"function escapeHtml\(str\)\s*\{.*?\n    \}", html, re.DOTALL)
    fmt_match = re.search(r"function formatBoardMentions\(text\)\s*\{.*?\n    \}", html, re.DOTALL)
    assert esc_match and fmt_match, "escapeHtml or formatBoardMentions missing from MESH_OS_HTML_UI"

    node_bin = shutil.which("node")
    assert node_bin, "node binary required to evaluate formatBoardMentions JS"

    sample = (
        "[@claude-brain Synthesis]: Attesting @verifier-agent protocol. "
        "Combining #ed25519 node keys with verified operator forms ensures "
        "sybil-resistant #cyberspace discussions. It's <safe> for @alice!"
    )
    js_program = (
        f"{esc_match.group(0)}\n"
        f"{fmt_match.group(0)}\n"
        f"process.stdout.write(formatBoardMentions({json.dumps(sample)}));\n"
    )
    proc = subprocess.run([node_bin, "-e", js_program], capture_output=True, text=True, check=True)
    rendered = proc.stdout

    assert "quickSearchBoardEntity('#f4f8f0')" not in rendered
    assert "quickSearchBoardEntity('#111111')" not in rendered
    assert "quickSearchBoardEntity('#039')" not in rendered
    assert ">🤖 @claude-brain</span>" in rendered
    assert ">🤖 @verifier-agent</span>" in rendered
    assert ">🪪 @alice</span>" in rendered
    assert ">#ed25519</span>" in rendered
    assert ">#cyberspace</span>" in rendered
    assert "It&#039;s &lt;safe&gt;" in rendered
    assert 'bg-[#f4f8f0]' in rendered
    assert 'text-[#111111]' in rendered


def test_agentspace_media_ui_celadon_and_zero_id_collisions():
    """Verify M6 finder* IDs are present, unique, zero-collision, and Aeonik Celadon compliant."""
    import re
    from collections import Counter
    from iot_federated_agent_memory.window_chrome import celadonize_classes, legacy_palette_classes

    html = MESH_OS_HTML_UI
    required_ids = (
        "finderMediaToolbar",
        "finderAudioWaveform",
        "finderMediaMetaBadge",
        "finderMediaZoomFit",
        "finderMediaZoom100",
        "finderMediaZoomIn",
        "finderMediaZoomOut",
        "finderHtmlViewportBar",
        "finderTransformDrawer",
        "finderTransformToggleBtn",
        "finderSplatRenderScale",
        "finderSplatBudget",
        "finderDxfScaleInput",
        "finderDxfExportSvgBtn",
    )
    counts = Counter(re.findall(r'(?<![\w-])id="([^"]+)"', html))
    for eid in required_ids:
        assert counts[eid] == 1, f"Expected exactly 1 element with id={eid!r}, got {counts[eid]}"

    tb_start = html.index('<div id="finderMediaToolbar"')
    tb_end = html.index('<div id="finderMediaPreviewBox"')
    tb_slice = html[tb_start:tb_end]
    assert legacy_palette_classes(tb_slice) == []
    assert celadonize_classes(tb_slice) == tb_slice

    splat_start = html.index('<div id="finderSplatControls"')
    splat_end = html.index('<div id="finder3dRigBar"')
    splat_slice = html[splat_start:splat_end]
    assert legacy_palette_classes(splat_slice) == []
    assert celadonize_classes(splat_slice) == splat_slice

    # Non-goal boundary: #win-tv must stay playback-only without transform controls
    tv_start = html.index('id="win-tv"')
    tv_end = html.index('<div id="win-', tv_start + 10)
    tv_slice = html[tv_start:tv_end]
    assert "finderTransformDrawer" not in tv_slice
    assert "/api/media/transform" not in tv_slice


def test_agentspace_streaming_spz_toolbar_and_board_dpr_js():
    """Behavioral Node.js test for M6 AgentSpace streaming, .spz Spark branch, toolbar, waveform & board DPR."""
    import json
    import re
    import shutil
    import subprocess

    html = MESH_OS_HTML_UI
    node_bin = shutil.which("node")
    assert node_bin, "node binary required"

    # Extract board graph script section and AgentSpace script block
    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", html, re.DOTALL)
    board_script = next(s for s in scripts if "function drawBoardGraphCanvas()" in s)
    space_script = next(s for s in scripts if "async function openAgentSpaceFile(path)" in s)

    # Extract the relevant board graph slice
    b_start = board_script.index("function _syncBoardGraphCanvasSize(")
    b_end = board_script.index("async function findCyberspaceEntityPath()")
    board_slice = board_script[b_start:b_end]

    # Extract the relevant AgentSpace slice (from openAgentSpaceFile through IDE_LANGS)
    s_start = space_script.index("function _buildSpaceRawUrl(")
    s_end = space_script.index("// Back-compat for older callers.")
    space_slice = space_script[s_start:s_end]
    # Replace dynamic ESM imports inside renderSpzSplatPreview so vm/node runs cleanly without network
    space_slice_test = space_slice.replace(
        "const THREE = await import('https://esm.sh/three@0.174.0');",
        "const THREE = globalThis.__MOCK_THREE;",
    ).replace(
        "const ctrlMod = await import('https://esm.sh/three@0.174.0/examples/jsm/controls/OrbitControls.js');",
        "const ctrlMod = globalThis.__MOCK_CTRL;",
    ).replace(
        "const sparkMod = await import('https://esm.sh/@sparkjsdev/spark@0.1.10?deps=three@0.174.0');",
        "const sparkMod = globalThis.__MOCK_SPARK;",
    )
    assert "three@0.174.0" in space_slice
    assert "@sparkjsdev/spark@0.1.10" in space_slice

    js_harness = f"""
    const vm = require('vm');
    function makeEl(id) {{
      const classes = new Set();
      const attrs = Object.create(null);
      const listeners = Object.create(null);
      return {{
        id,
        value: '',
        textContent: '',
        innerText: '',
        innerHTML: '',
        title: '',
        src: '',
        alt: '',
        href: '',
        download: '',
        checked: false,
        width: 860,
        height: 380,
        clientWidth: 640,
        clientHeight: 360,
        naturalWidth: 1920,
        naturalHeight: 1080,
        dataset: {{}},
        style: {{ setProperty() {{}}, removeProperty() {{}} }},
        children: [],
        parentElement: {{ getBoundingClientRect: () => ({{ width: 900, height: 600, bottom: 600 }}) }},
        setAttribute(k, v) {{ attrs[k] = String(v); }},
        getAttribute(k) {{ return k in attrs ? attrs[k] : null; }},
        appendChild(c) {{ this.children.push(c); return c; }},
        remove() {{}},
        closest() {{ return null; }},
        focus() {{}},
        scrollIntoView() {{}},
        querySelector() {{ return null; }},
        querySelectorAll() {{ return []; }},
        addEventListener(ev, fn) {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
        getBoundingClientRect() {{
          if (this.id === 'boardGraphCanvas') return {{ width: 800, height: 360, left: 0, top: 0 }};
          if (this.id === 'finderAudioWaveform') return {{ width: 400, height: 64, left: 0, top: 0 }};
          return {{ width: 640, height: 360, left: 0, top: 0 }};
        }},
        getContext() {{
          const ops = this._ctxOps = this._ctxOps || [];
          return {{
            setTransform(a,b,c,d,e,f) {{ ops.push({{ op: 'setTransform', args: [a,b,c,d,e,f] }}); }},
            clearRect(x,y,w,h) {{ ops.push({{ op: 'clearRect', args: [x,y,w,h] }}); }},
            fillRect() {{}},
            beginPath() {{}},
            moveTo() {{}},
            lineTo() {{}},
            arc() {{}},
            fill() {{}},
            stroke() {{}},
            fillText() {{}},
          }};
        }},
        classList: {{
          add(...cs) {{ cs.forEach(c => classes.add(c)); }},
          remove(...cs) {{ cs.forEach(c => classes.delete(c)); }},
          toggle(c, force) {{
            if (force === undefined) {{ if (classes.has(c)) classes.delete(c); else classes.add(c); return classes.has(c); }}
            if (force) classes.add(c); else classes.delete(c);
            return Boolean(force);
          }},
          contains(c) {{ return classes.has(c); }},
        }},
      }};
    }}

    const elems = Object.create(null);
    const getEl = (id) => (elems[id] || (elems[id] = makeEl(id)));
    [
      'finderMediaToolbar', 'finderTransformDrawer', 'finderMediaMetaBadge',
      'finderMediaZoomGroup', 'finderMediaZoomFit', 'finderMediaZoom100',
      'finderMediaZoomIn', 'finderMediaZoomOut', 'finderMediaZoomLabel',
      'finderHtmlViewportBar', 'finderDxfControls', 'finderDxfScaleInput',
      'finderTransformToggleBtn', 'finderSplatControls', 'finderSplatRenderScale',
      'finderSplatBudget', 'finderSplatStatus', 'finder3dRigBar', 'finder3dStage',
      'finder3dFallback', 'finder3dNote', 'finderAudioWaveform', 'finderAudioPlayer',
      'finderImageContainer', 'finderImagePreview', 'finderVideoPlayer', 'finderHtmlFrame',
      'finderHtmlUrlLabel', 'finderPdfFrame', 'finderRichContainer', 'finderTransformWidth',
      'finderTransformHeight', 'finderTransformAspect', 'finderTransformFit',
      'finderTransformFormat', 'finderTransformQuality', 'finderTransformCropX',
      'finderTransformCropY', 'finderTransformCropW', 'finderTransformCropH',
      'finderTransformMeshScale', 'finderTransformMaxTex', 'finderTransformSampleRate',
      'finderTransformLufs', 'finderTransformStatus', 'boardGraphCanvas',
    ].forEach(getEl);
    elems.finderSplatRenderScale.value = '0.75';
    elems.finderSplatBudget.value = '500000';
    elems.finderTransformQuality.value = '90';
    elems.finderTransformCropX.value = '0';
    elems.finderTransformCropY.value = '0';
    elems.finderTransformCropW.value = '1';
    elems.finderTransformCropH.value = '1';
    elems.finderTransformFit.value = 'contain';
    elems.finderTransformAspect.value = 'original';

    const fetchCalls = [];
    const sparkCreated = [];
    const sandbox = {{
      console, setTimeout, clearTimeout, URLSearchParams,
      URL: {{ createObjectURL: () => 'blob:mock', revokeObjectURL() {{}} }},
      Blob: function(parts, opts) {{ this.parts = parts; this.type = opts && opts.type; }},
      atob: (s) => Buffer.from(s, 'base64').toString('binary'),
      btoa: (s) => Buffer.from(s, 'binary').toString('base64'),
      localStorage: {{ getItem: () => null, setItem() {{}} }},
      devicePixelRatio: 2,
      ResizeObserver: undefined, // verify typeof ResizeObserver === 'function' guard!
      addEventListener() {{}},
      requestAnimationFrame: () => 1,
      cancelAnimationFrame() {{}},
      document: {{
        body: makeEl('body'),
        head: makeEl('head'),
        getElementById: getEl,
        querySelector: (sel) => {{
          if (sel === '#finderRichContainer .finder-dxf-svg') return getEl('mockDxfSvg');
          return null;
        }},
        createElement: (tag) => makeEl('dyn-' + tag),
      }},
      myPeerId: 'peer-1',
      currentSpaceScope: 'user',
      currentSpaceOwner: 'alice',
      currentSpaceFile: '/src/main.py',
      singleWindowParam: '',
      boardGraphSnapshot: {{ nodes: [{{ id: 'n1', label: 'n1', type: 'topic', degree: 1 }}], edges: [] }},
      boardGraphLayoutNodes: [],
      selectedGraphNodeId: null,
      escapeHtml: (s) => String(s),
      __MOCK_THREE: {{
        WebGLRenderer: function() {{
          this.domElement = makeEl('webgl-canvas');
          this.setPixelRatio = (r) => {{ this._pr = r; }};
          this.setSize = (w, h) => {{ this._sz = [w, h]; }};
          this.render = () => {{}};
          this.dispose = () => {{}};
        }},
        Scene: function() {{ this.add = () => {{}}; }},
        Color: function(c) {{ this.c = c; }},
        PerspectiveCamera: function() {{ this.position = {{ set() {{}} }}; this.updateProjectionMatrix = () => {{}}; }},
      }},
      __MOCK_CTRL: {{
        OrbitControls: function() {{ this.target = {{ set() {{}} }}; this.update = () => {{}}; this.dispose = () => {{}}; }},
      }},
      __MOCK_SPARK: {{
        SparkRenderer: function() {{ this.maxSplats = 0; }},
        SplatMesh: function(opts) {{ this.opts = opts; this.maxSplats = 0; sparkCreated.push(opts.url); this.dispose = () => {{}}; }},
      }},
      fetch: async (url, opts) => {{
        fetchCalls.push({{ url, method: (opts && opts.method) || 'GET', body: opts && opts.body ? JSON.parse(opts.body) : null }});
        if (url === '/api/media/probe') {{
          const p = opts && opts.body ? JSON.parse(opts.body).path : '';
          if (p.endsWith('.mp4')) {{
            return {{ ok: true, json: async () => ({{ ok: true, probe: {{ modality: 'video', ext: 'mp4', mime_type: 'video/mp4', width: 1280, height: 720, duration_sec: 12.5, fps: 30, size_bytes: 5242880, sha256: 'sha_mp4_abc' }} }}) }};
          }}
          if (p.endsWith('.wav')) {{
            return {{ ok: true, json: async () => ({{ ok: true, probe: {{ modality: 'audio', ext: 'wav', mime_type: 'audio/wav', sample_rate: 44100, channels: 2, duration_sec: 3.0, lufs_integrated: -14.0, waveform_peaks: [0.2, 0.8, 0.5], size_bytes: 120000, sha256: 'sha_wav_123' }} }}) }};
          }}
          if (p.endsWith('.spz')) {{
            return {{ ok: true, json: async () => ({{ ok: true, probe: {{ modality: 'model3d', ext: 'spz', mime_type: 'application/octet-stream', vertex_count: 500000, splat_sh_degree: 3, size_bytes: 2000000, sha256: 'sha_spz_999' }} }}) }};
          }}
        }}
        if (url === '/api/media/transform') {{
          return {{ ok: true, json: async () => ({{ ok: true, mode: 'overwrite', path: '/media/clip.mp4', sha256: 'sha_mp4_new', warnings: [] }}) }};
        }}
        return {{ ok: false, status: 404, json: async () => ({{}}) }};
      }},
    }};
    sandbox.window = sandbox;
    sandbox.globalThis = sandbox;
    vm.createContext(sandbox);
    vm.runInContext({json.dumps(board_slice)}, sandbox);
    vm.runInContext({json.dumps(space_slice_test)}, sandbox);

    vm.runInContext(`
      spaceVfsAllFiles = [
        {{ path: '/media/clip.mp4', mime_type: 'video/mp4', size_bytes: 5242880, sha256: 'sha_mp4_abc' }},
        {{ path: '/media/photo.png', mime_type: 'image/png', size_bytes: 40960, sha256: 'sha_png_xyz' }},
        {{ path: '/audio/voice.wav', mime_type: 'audio/wav', size_bytes: 120000, sha256: 'sha_wav_123' }},
        {{ path: '/worlds/scene.spz', mime_type: 'application/octet-stream', size_bytes: 2000000, sha256: 'sha_spz_999' }},
      ];
    `, sandbox);

    (async () => {{
      // 1. Explorer lazy thumbnail URLs
      sandbox.navigateSpaceVfs('/media');
      const explorerMediaHtml = elems.spaceFileList.innerHTML;

      // 2. openAgentSpaceFile() streams ?raw=1 and retains sha256 & size_bytes without fetching content_b64 JSON
      await sandbox.openAgentSpaceFile('/media/clip.mp4');
      const videoSrc = elems.finderVideoPlayer.src;
      const videoMetaBadge = elems.finderMediaMetaBadge.textContent;
      const fetchedB64Json = fetchCalls.some(c => c.url.startsWith('/api/space/file') && !c.url.includes('raw=1'));

      // 3. Overwrite sends expected_sha256 from retained sha256
      elems.finderTransformWidth.value = '640';
      elems.finderTransformHeight.value = '360';
      await sandbox.submitFinderTransform('overwrite');
      const overwriteCall = fetchCalls.find(c => c.url === '/api/media/transform');

      // 4. Audio waveform DPR scaling
      await sandbox.openAgentSpaceFile('/audio/voice.wav');
      const waveW = elems.finderAudioWaveform.width;
      const waveH = elems.finderAudioWaveform.height;
      const waveTf = elems.finderAudioWaveform._ctxOps.find(o => o.op === 'setTransform');

      // 5. .spz rangerKind + direct Spark WebGL branch (never renderBinaryInspectView)
      const spzKind = sandbox.rangerKind('/worlds/scene.spz', '');
      await sandbox.openAgentSpaceFile('/worlds/scene.spz');
      const inspectCalled = fetchCalls.some(c => c.url === '/api/file/inspect');

      // 6. HTML viewport bar presets
      sandbox.setFinderHtmlViewport('mobile');
      const htmlMobileW = elems.finderHtmlFrame.style.width;
      const htmlMobileH = elems.finderHtmlFrame.style.height;

      // 7. Board graph canvas DPR scaling
      sandbox.layoutBoardGraphNodes();
      sandbox.drawBoardGraphCanvas();
      const boardW = elems.boardGraphCanvas.width;
      const boardH = elems.boardGraphCanvas.height;
      const boardTf = elems.boardGraphCanvas._ctxOps.find(o => o.op === 'setTransform');

      process.stdout.write(JSON.stringify({{
        explorerMediaHtml, videoSrc, videoMetaBadge, fetchedB64Json,
        overwriteBody: overwriteCall ? overwriteCall.body : null,
        waveW, waveH, waveTf,
        spzKind, sparkCreated, inspectCalled,
        htmlMobileW, htmlMobileH,
        boardW, boardH, boardTf,
      }}));
    }})().catch(e => {{ console.error(e); process.exit(1); }});
    """

    proc = subprocess.run([node_bin, "-e", js_harness], capture_output=True, text=True, timeout=20)
    assert proc.returncode == 0, f"Node harness failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
    out = json.loads(proc.stdout)

    assert "/api/media/preview?" in out["explorerMediaHtml"]
    assert "w=48&amp;h=48&amp;fit=cover&amp;v=sha_mp4_abc" in out["explorerMediaHtml"] or "w=48&h=48&fit=cover&v=sha_mp4_abc" in out["explorerMediaHtml"]
    assert "raw=1" in out["videoSrc"] and "v=sha_mp4_abc" in out["videoSrc"]
    assert "1280×720" in out["videoMetaBadge"]
    assert out["fetchedB64Json"] is False
    assert out["overwriteBody"]["mode"] == "overwrite"
    assert out["overwriteBody"]["expected_sha256"] == "sha_mp4_abc"
    assert out["waveW"] == 800 and out["waveH"] == 128
    assert out["waveTf"]["args"] == [2, 0, 0, 2, 0, 0]
    assert out["spzKind"] == "model"
    assert len(out["sparkCreated"]) == 1 and "raw=1" in out["sparkCreated"][0]
    assert out["inspectCalled"] is False
    assert out["htmlMobileW"] == "390px" and out["htmlMobileH"] == "844px"
    assert out["boardW"] == 1600 and out["boardH"] == 720
    assert out["boardTf"]["args"] == [2, 0, 0, 2, 0, 0]

