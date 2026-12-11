"""Contract and Node behavioral tests for iot_federated_agent_memory/talk_unified_ui.py."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from iot_federated_agent_memory.talk_unified_ui import (
    render_talk_unified_html,
    render_talk_unified_script,
    render_talk_unified_styles,
)
from iot_federated_agent_memory.window_chrome import (
    apply_window_chrome,
    celadonize_classes,
    expand_titlebars,
    legacy_palette_classes,
)

# All 30 frozen DOM IDs preserved from legacy #win-comms & #win-call
FROZEN_DOM_IDS = (
    "win-comms",
    "chatChannelsList",
    "chatPeopleList",
    "chatMessagesList",
    "chatInput",
    "chatActiveTargetBanner",
    "chatChannelSelect",
    "chatDirectPeerInput",
    "chatCounterBadge",
    "win-call",
    "call",
    "roomInput",
    "callStatusBadge",
    "screenShareStage",
    "screenShareContainer",
    "remoteScreenVideo",
    "screenPointerOverlay",
    "togglePeerClicksBtn",
    "unmuteScreenBtn",
    "localVideo",
    "remoteVideo",
    "localPeerLabel",
    "remotePeerLabel",
    "roomPeersGrid",
    "muteBtn",
    "camBtn",
    "shareScreenBtn",
    "stopScreenBtn",
    "cursorSyncBadge",
    "screenSharerLabel",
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

REQUIRED_NEW_DOM_IDS = (
    "talkSealedPillBtn",
    "talkPopOutPipBtn",
    "talkDockBackBtn",
    "talkPipStageHost",
    "talkTofuPopover",
    "talkTofuEmojiGrid",
    "talkTofuKeyMeta",
    "talkTofuPinState",
    "talkTofuFooter",
    "talkTofuPinnedCount",
    "talkHuddleMiniDock",
    "talkDockConnDot",
    "talkDockConnTxt",
    "talkDevicePickerBtn",
    "talkDockRoomTitle",
    "talkDockRoomSub",
    "talkDockMicBtn",
    "talkDockEarBtn",
    "talkDockCamBtn",
    "talkDockScrBtn",
    "talkDockEndBtn",
    "talkDevicePopover",
    "talkMicDeviceSelect",
    "talkCamDeviceSelect",
    "talkCtxSub",
    "talkCtxHuddleBtn",
    "talkCtxShareBtn",
    "talkCtxThreadBtn",
    "talkVideoStageMount",
    "talkLiveStageRoot",
    "talkStatsBtn",
    "talkInkBtn",
    "talkFullscreenBtn",
    "talkStatsPopover",
    "talkStatsBody",
    "talkStageBody",
    "talkInkCanvas",
    "talkStageReactionsLayer",
    "talkCamTiles",
    "talkLocalTile",
    "talkLocalAvatar",
    "talkRemoteTile",
    "talkRemoteAvatar",
    "talkRemoteGainSlider",
    "talkRemoteGainVal",
    "talkJumpLatestBtn",
    "talkTypingBar",
    "talkSlashPalette",
    "talkMentionPalette",
    "talkReplyBanner",
    "talkReplyText",
    "talkTtsToggleBtn",
    "talkThreadDrawer",
    "talkThreadSummaryCard",
    "talkThreadSummaryTitle",
    "talkThreadSummarySub",
    "talkThreadList",
    "talkThreadInput",
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _chromed_talk_doc() -> str:
    doc = (
        "<!doctype html><html><head>"
        f"<style>{render_talk_unified_styles()}</style>"
        "</head><body>"
        f"{render_talk_unified_html()}"
        f"<script>{render_talk_unified_script()}</script>"
        "</body></html>"
    )
    return apply_window_chrome(doc)


def _extract_body_slice(doc: str) -> str:
    m = re.search(r"<body\b[^>]*>(.*)</body>", doc, flags=re.DOTALL | re.IGNORECASE)
    assert m, "Missing <body>...</body> in document"
    return m.group(1)


def _strip_css_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)


def _parse_css_rules(css_text: str) -> List[Tuple[str, str]]:
    """Parse top-level and @media-nested CSS rules into (selector, body) tuples, skipping @keyframes."""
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
    assert node_bin, "Node.js binary is required for talk_unified_ui JS verification"
    proc = subprocess.run([node_bin, "-e", js_code], capture_output=True, text=True, timeout=20)
    assert proc.returncode == 0, (
        f"Node behavioral run failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    lines = [line for line in proc.stdout.strip().splitlines() if line.strip()]
    assert lines, f"Expected JSON output on stdout, got empty stdout (stderr={proc.stderr})"
    return json.loads(lines[-1])


def _extract_js_range(source: str, start_anchor: str, end_anchor: str) -> str:
    i0 = source.index(start_anchor)
    i1 = source.index(end_anchor, i0 + len(start_anchor))
    return source[i0:i1]


def _build_talk_harness(extra_js: str) -> str:
    """Build a self-contained Node DOM/WebRTC/WebAudio/Canvas harness around render_talk_unified_script()."""
    script_src = render_talk_unified_script()
    all_ids = list(FROZEN_DOM_IDS) + list(REQUIRED_NEW_DOM_IDS)
    ids_json = json.dumps(all_ids)
    return f"""
    const __NOW_STATE = {{ now: 1730000000000 }};
    const __OrigDate = Date;
    Date.now = () => __NOW_STATE.now;

    const __timers = {{ timeouts: [], intervals: [] }};
    function setTimeout(fn, ms) {{
      const rec = {{ fn, ms, cleared: false }};
      __timers.timeouts.push(rec);
      return rec;
    }}
    function clearTimeout(rec) {{
      if (rec) rec.cleared = true;
    }}
    function setInterval(fn, ms) {{
      const rec = {{ fn, ms, cleared: false }};
      __timers.intervals.push(rec);
      return rec;
    }}
    function clearInterval(rec) {{
      if (rec) rec.cleared = true;
    }}
    function requestAnimationFrame(fn) {{
      __timers.timeouts.push({{ fn, ms: 16, cleared: false, raf: true }});
      return __timers.timeouts.length;
    }}

    function makeEl(id, extra) {{
      const classes = new Set();
      const attrs = Object.create(null);
      const listeners = Object.create(null);
      const el = {{
        id: id || '',
        value: '',
        innerText: '',
        innerHTML: '',
        placeholder: '',
        scrollTop: 0,
        scrollHeight: 200,
        clientHeight: 200,
        width: 0,
        height: 0,
        muted: false,
        volume: 1,
        srcObject: null,
        parentNode: null,
        children: [],
        dataset: {{}},
        style: {{}},
        focus() {{ this._focused = true; }},
        remove() {{
          if (this.parentNode && Array.isArray(this.parentNode.children)) {{
            const idx = this.parentNode.children.indexOf(this);
            if (idx >= 0) this.parentNode.children.splice(idx, 1);
          }}
          this.parentNode = null;
        }},
        appendChild(node) {{
          if (!node) return node;
          if (node.parentNode && node.parentNode !== this && Array.isArray(node.parentNode.children)) {{
            const oldIdx = node.parentNode.children.indexOf(node);
            if (oldIdx >= 0) node.parentNode.children.splice(oldIdx, 1);
          }}
          node.parentNode = this;
          if (!this.children.includes(node)) this.children.push(node);
          return node;
        }},
        setAttribute(k, v) {{ attrs[k] = String(v); }},
        getAttribute(k) {{ return k in attrs ? attrs[k] : null; }},
        addEventListener(ev, fn) {{
          if (!listeners[ev]) listeners[ev] = [];
          listeners[ev].push(fn);
        }},
        dispatchEvent(evObj) {{
          const list = listeners[(evObj && evObj.type) || ''] || [];
          for (const fn of list) fn(evObj);
        }},
        closest(sel) {{
          if (sel && sel.startsWith('.') && classes.has(sel.slice(1))) return this;
          return null;
        }},
        classList: {{
          add(...cs) {{ for (const c of cs) classes.add(c); }},
          remove(...cs) {{ for (const c of cs) classes.delete(c); }},
          toggle(c, force) {{
            if (force === undefined) {{
              if (classes.has(c)) classes.delete(c);
              else classes.add(c);
              return classes.has(c);
            }}
            if (force) classes.add(c);
            else classes.delete(c);
            return Boolean(force);
          }},
          contains(c) {{ return classes.has(c); }},
        }},
      }};
      if (extra) Object.assign(el, extra);
      return el;
    }}

    const __elems = Object.create(null);
    for (const id of {ids_json}) {{
      __elems[id] = makeEl(id);
    }}
    __elems.roomInput.value = 'main';
    __elems.chatChannelSelect.value = 'room';
    __elems.chatDirectPeerInput.classList.add('hidden');
    __elems.talkTofuPopover.classList.add('hidden');
    __elems.talkHuddleMiniDock.classList.add('hidden');
    __elems.talkDevicePopover.classList.add('hidden');
    __elems.talkVideoStageMount.classList.add('hidden');
    __elems.talkStatsPopover.classList.add('hidden');
    __elems.talkSlashPalette.classList.add('hidden');
    __elems.talkMentionPalette.classList.add('hidden');
    __elems.talkReplyBanner.classList.add('hidden');
    __elems.talkJumpLatestBtn.classList.add('hidden');
    __elems.talkThreadDrawer.classList.add('hidden');
    __elems['win-call'].classList.add('hidden');
    __elems.talkVideoStageMount.appendChild(__elems.talkLiveStageRoot);

    const __canvasOps = [];
    __elems.talkInkCanvas.getBoundingClientRect = () => ({{ left: 0, top: 0, width: 800, height: 400 }});
    __elems.talkInkCanvas.getContext = () => ({{
      clearRect(x, y, w, h) {{ __canvasOps.push({{ op: 'clearRect', w, h }}); }},
      save() {{}},
      restore() {{}},
      beginPath() {{}},
      moveTo(x, y) {{ __canvasOps.push({{ op: 'moveTo', x, y }}); }},
      lineTo(x, y) {{ __canvasOps.push({{ op: 'lineTo', x, y }}); }},
      stroke() {{ __canvasOps.push({{ op: 'stroke', alpha: this.globalAlpha, style: this.strokeStyle }}); }},
      globalAlpha: 1,
      strokeStyle: '',
      lineWidth: 1,
      lineCap: '',
      lineJoin: '',
    }});

    const __titlebarTitleEl = makeEl('titlebarTitle');
    const document = {{
      getElementById(id) {{ return __elems[id] || null; }},
      querySelector(sel) {{
        if (sel === '#win-comms .tc-titlebar__title') return __titlebarTitleEl;
        return null;
      }},
      createElement(tag) {{ return makeEl('dyn-' + tag); }},
    }};

    const __store = new Map();
    const localStorage = {{
      getItem(k) {{ return __store.has(k) ? __store.get(k) : null; }},
      setItem(k, v) {{ __store.set(String(k), String(v)); }},
      removeItem(k) {{ __store.delete(String(k)); }},
    }};

    const __spoken = [];
    function SpeechSynthesisUtterance(text) {{
      this.text = text;
    }}

    const __analyserState = {{ rmsLevel: 0, gainNodes: [] }};
    class MockAudioContext {{
      createMediaStreamSource(stream) {{
        return {{ stream, connect() {{}} }};
      }}
      createAnalyser() {{
        return {{
          fftSize: 256,
          frequencyBinCount: 16,
          connect() {{}},
          getByteTimeDomainData(buf) {{
            const offset = Math.round(__analyserState.rmsLevel * 128);
            for (let i = 0; i < buf.length; i++) {{
              buf[i] = Math.min(255, 128 + offset);
            }}
          }},
        }};
      }}
      createGain() {{
        const g = {{ gain: {{ value: 1 }}, connect() {{}} }};
        __analyserState.gainNodes.push(g);
        return g;
      }}
      get destination() {{ return {{}}; }}
    }}

    const __fetchCalls = [];
    let __fetchHandler = async (url, opts) => ({{ ok: true, status: 200, json: async () => ({{}}) }});
    async function fetch(url, opts) {{
      __fetchCalls.push({{ url, opts: opts || {{}} }});
      return __fetchHandler(url, opts || {{}});
    }}

    const __webrtcCalls = [];
    let pc = null;
    let localCameraStream = null;
    let localScreenStream = null;
    let remoteCameraStream = null;
    let remoteScreenStream = null;
    let isMuted = false;
    let isCamOff = false;
    const myPeerId = 'peer-self';
    const currentRoom = 'main';

    function startCall(mode, target) {{ __webrtcCalls.push({{ fn: 'startCall', mode, target }}); }}
    function startDirectCall(peer) {{ __webrtcCalls.push({{ fn: 'startDirectCall', peer }}); }}
    function startScreenShare() {{ __webrtcCalls.push({{ fn: 'startScreenShare' }}); }}
    function stopScreenShare() {{ __webrtcCalls.push({{ fn: 'stopScreenShare' }}); }}
    function hangupCall() {{
      pc = null;
      localCameraStream = null;
      localScreenStream = null;
      remoteCameraStream = null;
      remoteScreenStream = null;
      __webrtcCalls.push({{ fn: 'hangupCall' }});
    }}
    function toggleMute() {{ isMuted = !isMuted; __webrtcCalls.push({{ fn: 'toggleMute', isMuted }}); }}
    function toggleCamera() {{ isCamOff = !isCamOff; __webrtcCalls.push({{ fn: 'toggleCamera', isCamOff }}); }}
    function bringToFront(el) {{ __webrtcCalls.push({{ fn: 'bringToFront', id: el && el.id }}); }}
    function focusChatWindow() {{ __webrtcCalls.push({{ fn: 'focusChatWindow' }}); }}

    const navigator = {{
      mediaDevices: {{
        async enumerateDevices() {{
          return [
            {{ kind: 'audioinput', deviceId: 'mic-1', label: 'Studio USB Mic' }},
            {{ kind: 'videoinput', deviceId: 'cam-1', label: 'FaceTime HD' }},
          ];
        }},
        async getUserMedia(constraints) {{
          __webrtcCalls.push({{ fn: 'getUserMedia', constraints }});
          const track = {{ kind: 'audio', stop() {{ __webrtcCalls.push({{ fn: 'trackStop' }}); }} }};
          return {{ id: 'stream-next', getTracks: () => [track], getAudioTracks: () => [track], getVideoTracks: () => [] }};
        }},
      }},
    }};

    const window = globalThis;
    window.prompt = () => 'Research Ops!';
    window.addEventListener = () => {{}};
    window.speechSynthesis = {{ speak(u) {{ __spoken.push(u.text); }} }};
    window.AudioContext = MockAudioContext;
    window.minimizeWindow = (id) => {{ __webrtcCalls.push({{ fn: 'minimizeWindow', id }}); }};

    {script_src}

    (async () => {{
      {extra_js}
    }})().catch((err) => {{
      console.error(err && err.stack ? err.stack : String(err));
      process.exit(1);
    }});
    """


# ---------------------------------------------------------------------------
# Layer 1: Module Exports, JS Syntax, Window Chrome, DOM IDs & CSS Scoping
# ---------------------------------------------------------------------------

def test_talk_unified_exports_and_js_syntax(tmp_path: Path):
    styles = render_talk_unified_styles()
    html = render_talk_unified_html()
    script = render_talk_unified_script()

    for label, text in (("styles", styles), ("html", html), ("script", script)):
        assert isinstance(text, str), f"{label} must be str"
        assert len(text.strip()) > 200, f"{label} unexpectedly empty/short"

    assert "<style" not in styles.lower() and "</style>" not in styles.lower()
    assert "<script" not in script.lower() and "</script>" not in script.lower()

    node_bin = shutil.which("node")
    assert node_bin, "node binary is required for node --check syntax verification"
    js_file = tmp_path / "talk_unified.js"
    js_file.write_text(script, encoding="utf-8")
    proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True, timeout=15)
    assert proc.returncode == 0, f"node --check failed:\n{proc.stderr}"


def test_frozen_dom_ids_and_window_chrome_integration():
    raw_html = render_talk_unified_html()
    assert "<!--TC_TITLEBAR " in raw_html
    assert 'id=\\"chatCounterBadge\\"' in raw_html

    for win_id in ("win-comms", "win-call"):
        marker = f'id="{win_id}"'
        assert marker in raw_html
        idx = raw_html.index(marker)
        assert 'data-zen-window="true"' in raw_html[idx : idx + 150]

    expanded = expand_titlebars(raw_html)
    assert "<!--TC_TITLEBAR" not in expanded
    assert celadonize_classes(expanded) == expanded

    chromed = _chromed_talk_doc()
    assert 'id="tc-celadon"' in chromed
    assert 'id="tc-celadon-js"' in chromed
    assert "<!--TC_TITLEBAR" not in chromed
    assert 'class="window-header tc-titlebar"' in chromed
    assert 'data-tc-theme-toggle="1"' in chromed
    assert "openWindowInstance('win-comms')" in chromed
    assert "openWindowInstance('win-call')" in chromed

    # Idempotency of apply_window_chrome
    assert apply_window_chrome(chromed) == chromed

    for win_id in ("win-comms", "win-call"):
        marker = f'id="{win_id}"'
        idx = chromed.index(marker)
        assert 'data-zen-window="true"' in chromed[idx : idx + 150]

    for dom_id in FROZEN_DOM_IDS:
        assert f'id="{dom_id}"' in chromed, f"Frozen DOM ID missing after window chrome: {dom_id}"

    assert re.search(r'<textarea\b[^>]*\bid="chatInput"', chromed), "chatInput must be a <textarea> element"


def test_aeonik_tokens_css_scoping_and_no_legacy_dark_neon_overrides():
    styles = render_talk_unified_styles()
    raw_html = render_talk_unified_html()
    script = render_talk_unified_script()
    expanded_html = expand_titlebars(raw_html)
    chromed_body = _extract_body_slice(_chromed_talk_doc())

    # Required Aeonik Celadon & Ink tokens, fonts, and radii
    for token in (
        "#ecf1e6",
        "#f4f8f0",
        "#ffffff",
        "#111111",
        "#525252",
        "#737373",
        "#16a34a",
        "#dc2626",
        "#f59e0b",
        "JetBrains Mono",
        "Inter",
        "24px",
        "16px",
        "12px",
        "9999px",
    ):
        assert token in styles, f"Missing required Aeonik token/font/radius in styles: {token}"

    # Zero legacy Tailwind palette leakage across styles, html, script, expanded html, and chromed <body>
    assert legacy_palette_classes(styles) == []
    assert legacy_palette_classes(raw_html) == []
    assert legacy_palette_classes(script) == []
    assert legacy_palette_classes(expanded_html) == []
    assert legacy_palette_classes(chromed_body) == []

    # Zero banned emerald / dark-neon hex codes
    combined_lower = (styles + "\n" + raw_html + "\n" + script).lower()
    for banned in BANNED_LEGACY_NEON_HEXES:
        assert banned not in combined_lower, f"Banned legacy/neon hex leaked: {banned}"

    # Parse every CSS rule in render_talk_unified_styles()
    rules = _parse_css_rules(styles)
    assert len(rules) >= 100, f"Expected full stylesheet rules, parsed only {len(rules)}"

    dark_rules: List[Tuple[str, str]] = []
    light_rules: List[Tuple[str, str]] = []
    for selector_group, body in rules:
        selectors = [s.strip() for s in selector_group.split(",") if s.strip()]
        assert selectors, f"Empty selector in CSS rule with body: {body[:60]}"
        for sel in selectors:
            assert ("#win-comms" in sel) or ("#win-call" in sel), (
                f"CSS selector is not scoped to #win-comms or #win-call: {sel!r}"
            )
        has_dark_prefix = any(
            ('html[data-theme="dark"]' in sel or "body.tc-dark" in sel) for sel in selectors
        )
        if has_dark_prefix:
            for sel in selectors:
                assert sel.startswith('html[data-theme="dark"]') or sel.startswith("body.tc-dark"), (
                    f"Mixed light/dark selector in dark rule: {sel!r}"
                )
            dark_rules.append((selector_group, body))
        else:
            light_rules.append((selector_group, body))

    assert len(light_rules) >= 100
    assert len(dark_rules) >= 10

    # Light/default rules must contain zero dark-surface hexes and zero dark-mode selectors
    for sel_group, body in light_rules:
        assert 'data-theme="dark"' not in sel_group and "tc-dark" not in sel_group
        body_low = body.lower()
        for dark_hex in DARK_SURFACE_HEXES:
            assert dark_hex not in body_low, (
                f"Dark surface hex {dark_hex} leaked into light rule {sel_group!r}: {body}"
            )

    # Dark-mode rules must apply dark surface tokens under html[data-theme="dark"] and body.tc-dark
    dark_joined = "\n".join(f"{s} {{ {b} }}" for s, b in dark_rules)
    assert 'html[data-theme="dark"]' in dark_joined
    assert "body.tc-dark" in dark_joined
    for token in ("#0e0e0e", "#151515", "#1a1a1a", "#f5f5f5", "#2e2e2e"):
        assert token in dark_joined, f"Expected dark-mode token {token} in dark-scoped rules"


def test_required_new_ui_structures_and_xss_safe_action_markup():
    chromed = _chromed_talk_doc()
    script = render_talk_unified_script()

    for dom_id in REQUIRED_NEW_DOM_IDS:
        assert f'id="{dom_id}"' in chromed, f"Missing required new UI element id={dom_id!r}"

    # Verify structural labels/controls in chromed markup
    for marker in (
        "ED25519 SEALED",
        "Pop Out PiP",
        "Dock in Talk",
        ">Huddle<",
        ">MIC<",
        ">EAR<",
        ">CAM<",
        ">SCR<",
        ">END<",
        "👍",
        "🔥",
        "😂",
        "👏",
        "✋",
        "Thread (0)",
        "Share Screen",
        "Ink: OFF",
        "RTT: --ms",
    ):
        assert marker in chromed, f"Missing UI structure marker: {marker!r}"

    # Verify XSS-safe data-talk-action + _talkElAction pattern (no dynamic inline onclick interpolation)
    assert "data-talk-action=" in script
    assert "function _talkElAction(" in script
    for fn_name in (
        "selectChatTarget",
        "onChatModeSelectChange",
        "promptNewChatChannel",
        "refreshCommsPeopleRoster",
        "appendChatMessage",
        "sendChatMessage",
        "syncTalkCallUi",
        "handleTalkSignal",
        "expandTalkStage",
        "popOutTalkPiP",
        "dockTalkPiP",
    ):
        assert f"window.{fn_name} = {fn_name}" in script, f"Missing global export window.{fn_name}"

    # Ensure dynamic templates in script never interpolate variables inside onclick="..."
    dynamic_onclicks = re.findall(r'onclick="[^"]*\$\{[^"]*\}[^"]*"', script)
    assert dynamic_onclicks == [], f"Unsafe interpolated onclick attributes found: {dynamic_onclicks}"


# ---------------------------------------------------------------------------
# Layer 2: Real Node JS Behavioral Tests
# ---------------------------------------------------------------------------

def test_preserved_globals_and_minimal_vm_slice_compatibility_js():
    script = render_talk_unified_script()
    minimal_slice = _extract_js_range(
        script,
        "let chatMsgCount = 0;",
        "setTimeout(() => { refreshCommsPeopleRoster(); }",
    )
    out = _run_node(
        f"""
        function makeEl(id, extra) {{
          const classes = new Set();
          return Object.assign({{
            id, value: '', innerText: '', innerHTML: '', placeholder: '',
            scrollTop: 0, scrollHeight: 0, children: [],
            appendChild(node) {{ this.children.push(node); }},
            classList: {{
              add(c) {{ classes.add(c); }},
              remove(c) {{ classes.delete(c); }},
              toggle(c, force) {{
                if (force === undefined) {{ if (classes.has(c)) classes.delete(c); else classes.add(c); }}
                else if (force) classes.add(c); else classes.delete(c);
              }},
              contains(c) {{ return classes.has(c); }},
            }},
          }}, extra || {{}});
        }}
        const elems = {{
          chatChannelsList: makeEl('chatChannelsList'),
          chatPeopleList: makeEl('chatPeopleList'),
          chatActiveTargetBanner: makeEl('chatActiveTargetBanner'),
          chatChannelSelect: makeEl('chatChannelSelect', {{ value: 'room' }}),
          chatDirectPeerInput: makeEl('chatDirectPeerInput'),
          chatMessagesList: makeEl('chatMessagesList'),
          chatCounterBadge: makeEl('chatCounterBadge'),
          chatInput: makeEl('chatInput'),
          roomInput: makeEl('roomInput', {{ value: 'main' }}),
        }};
        elems.chatDirectPeerInput.classList.add('hidden');
        const document = {{
          getElementById(id) {{ return elems[id] || null; }},
          createElement() {{ return makeEl('dyn'); }},
        }};
        const window = {{ prompt: () => 'Research Ops!' }};
        const myPeerId = 'peer-self';
        const currentRoom = 'main';
        const fetch = async (url) => {{
          if (url.startsWith('/api/mesh/state')) {{
            return {{ ok: true, json: async () => ({{ peers: {{ 'peer-self': {{ display_name: 'Self' }}, 'peer-alice': {{ display_name: 'Alice' }} }} }}) }};
          }}
          if (url === '/api/board/roster') {{
            return {{ ok: true, json: async () => ({{ users: [{{ peer_id: 'peer-bob', username: 'bob', role: 'Operator' }}] }}) }};
          }}
          return {{ ok: false, json: async () => ({{}}) }};
        }};
        {minimal_slice}
        (async () => {{
          await refreshCommsPeopleRoster();
          const peopleHtml = elems.chatPeopleList.innerHTML;
          promptNewChatChannel();
          const channelsAfterCreate = elems.chatChannelsList.innerHTML;
          const channelBanner = elems.chatActiveTargetBanner.innerText;
          selectChatTarget('direct', 'peer-bob', '@bob');
          const dmBanner = elems.chatActiveTargetBanner.innerText;
          const dmSelect = elems.chatChannelSelect.value;
          const dmHidden = elems.chatDirectPeerInput.classList.contains('hidden');
          const dmPeerVal = elems.chatDirectPeerInput.value;
          onChatModeSelectChange('room');
          const backToRoomBanner = elems.chatActiveTargetBanner.innerText;
          console.log(JSON.stringify({{
            peopleHtml, channelsAfterCreate, channelBanner,
            dmBanner, dmSelect, dmHidden, dmPeerVal, backToRoomBanner,
          }}));
        }})();
        """
    )
    assert "peer-alice" in out["peopleHtml"]
    assert "peer-bob" in out["peopleHtml"]
    assert "peer-self" not in out["peopleHtml"]
    assert 'data-channel="research-ops"' in out["channelsAfterCreate"]
    assert out["channelBanner"] == "#research-ops · Broadcast"
    assert out["dmBanner"] == "🔒 DM · @bob"
    assert out["dmSelect"] == "direct"
    assert out["dmHidden"] is False
    assert out["dmPeerVal"] == "peer-bob"
    assert out["backToRoomBanner"] == "#main · Broadcast"

    # Also confirm all 11 globals are attached to window when full script loads
    full_out = _run_node(
        _build_talk_harness(
            """
            const required = [
              'selectChatTarget', 'onChatModeSelectChange', 'promptNewChatChannel',
              'refreshCommsPeopleRoster', 'appendChatMessage', 'sendChatMessage',
              'syncTalkCallUi', 'handleTalkSignal', 'expandTalkStage',
              'popOutTalkPiP', 'dockTalkPiP',
            ];
            const missing = required.filter((k) => typeof window[k] !== 'function');
            console.log(JSON.stringify({ missing }));
            """
        )
    )
    assert full_out["missing"] == []


def test_huddle_dock_device_switcher_and_deafen_js():
    out = _run_node(
        _build_talk_harness(
            """
            await toggleTalkDevicePopover(true);
            const devPopHiddenAfterOpen = __elems.talkDevicePopover.classList.contains('hidden');
            const micOpts = __elems.talkMicDeviceSelect.innerHTML;
            const camOpts = __elems.talkCamDeviceSelect.innerHTML;
            __elems.talkMicDeviceSelect.value = 'mic-1';
            __elems.talkCamDeviceSelect.value = 'cam-1';
            const replaced = [];
            pc = {
              getSenders() {
                return [{ track: { kind: 'audio' }, async replaceTrack(t) { replaced.push(t.kind); } }];
              },
              addTrack() {},
            };
            await applyTalkDeviceSelection();
            const devPopHiddenAfterApply = __elems.talkDevicePopover.classList.contains('hidden');

            toggleTalkHuddle(true);
            const dockHiddenAfterStart = __elems.talkHuddleMiniDock.classList.contains('hidden');
            const stageHiddenAfterStart = __elems.talkVideoStageMount.classList.contains('hidden');
            const ctxBtnAfterStart = __elems.talkCtxHuddleBtn.innerHTML;

            // Attach remote audio analyser so toggleTalkDeafen zeroes its GainNode
            const fakeAudioStream = { id: 'rem-s', getAudioTracks: () => [{ kind: 'audio' }] };
            talkAttachAudioAnalyser(fakeAudioStream, 'remote', __elems.remoteVideo);
            const remoteGainNode = talkAudioState.analysers.get('remote').gainNode;
            const gainBeforeDeafen = remoteGainNode.gain.value;
            toggleTalkDeafen();
            const earMuted = __elems.talkDockEarBtn.classList.contains('is-muted');
            const remoteVidMuted = __elems.remoteVideo.muted;
            const gainAfterDeafen = remoteGainNode.gain.value;
            toggleTalkDeafen();
            const gainAfterUndeafen = remoteGainNode.gain.value;

            leaveTalkHuddle();
            const dockHiddenAfterEnd = __elems.talkHuddleMiniDock.classList.contains('hidden');
            console.log(JSON.stringify({
              devPopHiddenAfterOpen, micOpts, camOpts, replaced, devPopHiddenAfterApply,
              dockHiddenAfterStart, stageHiddenAfterStart, ctxBtnAfterStart,
              gainBeforeDeafen, earMuted, remoteVidMuted, gainAfterDeafen, gainAfterUndeafen,
              dockHiddenAfterEnd, webrtcCalls: __webrtcCalls,
            }));
            """
        )
    )
    assert out["devPopHiddenAfterOpen"] is False
    assert "Studio USB Mic" in out["micOpts"]
    assert "FaceTime HD" in out["camOpts"]
    assert out["replaced"] == ["audio"]
    assert out["devPopHiddenAfterApply"] is True
    assert out["dockHiddenAfterStart"] is False
    assert out["stageHiddenAfterStart"] is False
    assert "Huddle Live" in out["ctxBtnAfterStart"]
    assert out["gainBeforeDeafen"] == 1
    assert out["earMuted"] is True
    assert out["remoteVidMuted"] is True
    assert out["gainAfterDeafen"] == 0
    assert out["gainAfterUndeafen"] == 1
    assert out["dockHiddenAfterEnd"] is True
    assert any(c["fn"] == "startCall" and c["mode"] == "voice" for c in out["webrtcCalls"])
    assert any(c["fn"] == "hangupCall" for c in out["webrtcCalls"])


def test_stage_webaudio_gain_stats_ink_and_floating_reactions_js():
    out = _run_node(
        _build_talk_harness(
            """
            // 1. WebAudio AnalyserNode active-speaker ring + GainNode slider
            const remStream = { id: 'audio-rem', getAudioTracks: () => [{ kind: 'audio' }] };
            talkAttachAudioAnalyser(remStream, 'remote', __elems.remoteVideo);
            const analyserTick = __timers.intervals.find((t) => !t.cleared && t.ms === 120);
            __analyserState.rmsLevel = 0.25; // > 0.045
            analyserTick.fn();
            const speakingHigh = __elems.talkRemoteTile.classList.contains('is-speaking');
            __analyserState.rmsLevel = 0.005; // < 0.045
            analyserTick.fn();
            const speakingLow = __elems.talkRemoteTile.classList.contains('is-speaking');

            setTalkPeerGain('remote', 165);
            const gainVal = __analyserState.gainNodes[0].gain.value;
            const gainLabel = __elems.talkRemoteGainVal.innerText;

            // 2. RTCPeerConnection.getStats() popover
            pc = {
              connectionState: 'connected',
              async getStats() {
                return [
                  { type: 'candidate-pair', state: 'succeeded', currentRoundTripTime: 0.042 },
                  { type: 'remote-candidate', candidateType: 'host' },
                  { type: 'inbound-rtp', packetsReceived: 98, packetsLost: 2 },
                ];
              },
            };
            await toggleTalkStatsPopover(true);
            const statsHidden = __elems.talkStatsPopover.classList.contains('hidden');
            const statsBtnText = __elems.talkStatsBtn.innerText;
            const statsBodyHtml = __elems.talkStatsBody.innerHTML;
            const dockConnTxt = __elems.talkDockConnTxt.innerText;

            // 3. Floating stage reactions
            sendTalkReaction('', '🔥', true);
            const reactionChildrenCount = __elems.talkStageReactionsLayer.children.length;
            const reactionEmoji = __elems.talkStageReactionsLayer.children[0].innerText;
            const reactionClass = __elems.talkStageReactionsLayer.children[0].className;

            // 4. Ephemeral Ink <canvas> (normalized [0..1] signal + 3500ms fade & purge)
            toggleTalkInkMode(true);
            const inkDrawingCls = __elems.talkInkCanvas.classList.contains('is-drawing');
            const inkBtnTxt = __elems.talkInkBtn.innerText;
            _talkBindInkCanvas();
            __elems.talkInkCanvas.dispatchEvent({ type: 'pointerdown', clientX: 80, clientY: 40 });
            __elems.talkInkCanvas.dispatchEvent({ type: 'pointermove', clientX: 400, clientY: 200 });
            __elems.talkInkCanvas.dispatchEvent({ type: 'pointerup', clientX: 400, clientY: 200 });
            const activeStrokesAfterDraw = talkInkStrokes.length;
            __NOW_STATE.now += 1750;
            _talkDrawInkFrame();
            const midFadeStrokes = talkInkStrokes.length;
            const midFadeOps = __canvasOps.filter((o) => o.op === 'stroke').map((o) => o.alpha);
            __NOW_STATE.now += 2000; // total 3750ms > 3500ms ttl
            _talkDrawInkFrame();
            const strokesAfterExpiry = talkInkStrokes.length;

            const inkSignal = __fetchCalls
              .map((c) => c.opts && c.opts.body ? JSON.parse(c.opts.body) : null)
              .find((b) => b && b.type === 'ink_stroke');
            const reactSignal = __fetchCalls
              .map((c) => c.opts && c.opts.body ? JSON.parse(c.opts.body) : null)
              .find((b) => b && b.type === 'reaction');

            console.log(JSON.stringify({
              speakingHigh, speakingLow, gainVal, gainLabel,
              statsHidden, statsBtnText, statsBodyHtml, dockConnTxt,
              reactionChildrenCount, reactionEmoji, reactionClass,
              inkDrawingCls, inkBtnTxt, activeStrokesAfterDraw,
              midFadeStrokes, midFadeOps, strokesAfterExpiry,
              inkSignal, reactSignal,
            }));
            """
        )
    )
    assert out["speakingHigh"] is True
    assert out["speakingLow"] is False
    assert out["gainVal"] == 1.65
    assert out["gainLabel"] == "165%"
    assert out["statsHidden"] is False
    assert out["statsBtnText"] == "RTT: 42ms"
    assert "42ms" in out["statsBodyHtml"]
    assert "2%" in out["statsBodyHtml"]
    assert "HOST" in out["statsBodyHtml"]
    assert "42MS HOST" in out["dockConnTxt"]
    assert out["reactionChildrenCount"] == 1
    assert out["reactionEmoji"] == "🔥"
    assert out["reactionClass"] == "tc-talk-float-emoji"
    assert out["inkDrawingCls"] is True
    assert out["inkBtnTxt"] == "Ink: ON"
    assert out["activeStrokesAfterDraw"] == 1
    assert out["midFadeStrokes"] == 1
    assert any(0 < a < 1 for a in out["midFadeOps"])
    assert out["strokesAfterExpiry"] == 0
    assert out["inkSignal"]["payload"]["ttl_ms"] == 3500
    assert out["inkSignal"]["payload"]["points"] == [[0.1, 0.1], [0.5, 0.5]]
    assert out["reactSignal"]["payload"]["emoji"] == "🔥"
    assert out["reactSignal"]["payload"]["stage"] is True


def test_grouped_chat_unread_retry_delete_and_xss_safety_js():
    out = _run_node(
        _build_talk_harness(
            """
            // Unread counter + LIVE badge on background channel
            talkHuddleActive = true;
            handleTalkSignal({
              type: 'chat',
              from: 'peer-alice',
              room: 'main',
              payload: {
                msg_id: 'arch-1',
                channel: 'architecture',
                sender: 'Alice',
                text: 'First unread in architecture',
                timestamp: __NOW_STATE.now,
              },
            });
            const sidebarWithUnread = __elems.chatChannelsList.innerHTML;
            selectChatTarget('channel', 'architecture', '#architecture');
            const streamWithUnreadDivider = __elems.chatMessagesList.innerHTML;

            // <5m grouping vs >=5m + reply_to forces non-grouped spine
            selectChatTarget('channel', 'main', '#main');
            const baseTs = __NOW_STATE.now;
            appendChatMessage('Alice', 'msg one', false, baseTs, 'channel:main', { msg_id: 'm1' });
            appendChatMessage('Alice', 'msg two within 5m', false, baseTs + 60000, 'channel:main', { msg_id: 'm2' });
            appendChatMessage('Alice', 'msg three after 6m', false, baseTs + 420000, 'channel:main', { msg_id: 'm3' });
            appendChatMessage('Alice', 'reply forces ungrouped', false, baseTs + 430000, 'channel:main', { msg_id: 'm4', reply_to: 'm1' });

            // XSS payload round-trip through _talkElAction
            const xssId = 'm"<>\\'&1';
            appendChatMessage("O'Brien <script>alert(1)</script>", 'Hello `code` <img onerror=alert(1)>', false, baseTs + 440000, 'channel:main', { msg_id: xssId });
            const streamHtml = __elems.chatMessagesList.innerHTML;
            const fakeReplyBtn = makeEl('btn-r');
            fakeReplyBtn.setAttribute('data-talk-action', 'reply');
            fakeReplyBtn.setAttribute('data-msg-id', xssId);
            _talkElAction(fakeReplyBtn, {});
            const replyBannerText = __elems.talkReplyText.innerText;
            clearTalkReply();

            // Optimistic msg_id failure -> Retry -> Delete
            __fetchHandler = async () => ({ ok: false, status: 500, json: async () => ({}) });
            __elems.chatInput.value = 'Optimistic check';
            await sendChatMessage();
            const failedHtml = __elems.chatMessagesList.innerHTML;
            const failedIdMatch = failedHtml.match(/data-talk-action="retry" data-msg-id="([^"]+)"/);
            const failedMsgId = failedIdMatch ? failedIdMatch[1] : '';

            __fetchHandler = async () => ({ ok: true, status: 200, json: async () => ({ ok: true }) });
            const retryBtn = makeEl('btn-retry');
            retryBtn.setAttribute('data-talk-action', 'retry');
            retryBtn.setAttribute('data-msg-id', failedMsgId);
            _talkElAction(retryBtn, {});
            await Promise.resolve();
            await Promise.resolve();
            const retriedHtml = __elems.chatMessagesList.innerHTML;

            const delBtn = makeEl('btn-del');
            delBtn.setAttribute('data-talk-action', 'delete');
            delBtn.setAttribute('data-msg-id', failedMsgId);
            _talkElAction(delBtn, {});
            const afterDeleteHtml = __elems.chatMessagesList.innerHTML;
            const cachedAfterDelete = localStorage.getItem('tincan_talk_cache_main_channel:main') || '';

            console.log(JSON.stringify({
              sidebarWithUnread, streamWithUnreadDivider, streamHtml, replyBannerText,
              failedHtml, failedMsgId, retriedHtml, afterDeleteHtml, cachedAfterDelete,
            }));
            """
        )
    )
    assert "tc-talk-unread-pill" in out["sidebarWithUnread"]
    assert "tc-talk-chan-live" in out["sidebarWithUnread"]
    assert "TODAY &middot; NEW MESSAGES" in out["streamWithUnreadDivider"] or "TODAY · NEW MESSAGES" in out["streamWithUnreadDivider"]

    stream_html = out["streamHtml"]
    assert "is-grouped" in stream_html
    # First message ungrouped, second grouped, third (>=5m) ungrouped, fourth (reply_to) ungrouped with spine
    row_classes = re.findall(r'class="(tc-talk-msg-row[^"]*)" data-msg-id="([^"]+)"', stream_html)
    by_id = {mid: cls for cls, mid in row_classes}
    assert "is-grouped" not in by_id["m1"]
    assert "is-grouped" in by_id["m2"]
    assert "is-grouped" not in by_id["m3"]
    assert "is-grouped" not in by_id["m4"]
    assert "tc-talk-reply-spine" in stream_html
    assert "Replying to Alice: msg one" in stream_html

    # XSS assertions
    assert "<script>alert(1)</script>" not in stream_html
    assert "<img onerror" not in stream_html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in stream_html
    assert '<code class="tc-talk-inline-code">code</code>' in stream_html
    assert "O'Brien" in out["replyBannerText"]

    # Optimistic failed -> retry -> delete
    assert out["failedMsgId"]
    assert "is-failed" in out["failedHtml"]
    assert "Retry" in out["failedHtml"] and "Delete" in out["failedHtml"]
    assert "is-failed" not in out["retriedHtml"]
    assert "Optimistic check" in out["retriedHtml"]
    assert "Optimistic check" not in out["afterDeleteHtml"]
    assert "Optimistic check" not in out["cachedAfterDelete"]


def test_slash_commands_mentions_keyboard_nav_and_tts_js():
    out = _run_node(
        _build_talk_harness(
            """
            __fetchHandler = async (url) => {
              if (url.startsWith('/api/mesh/state')) {
                return { ok: true, json: async () => ({ online_peers: [{ peer_id: 'peer-alice', display_name: 'alice', role: 'Peer' }] }) };
              }
              if (url === '/api/chat') {
                return { ok: true, json: async () => ({ choices: [{ message: { content: 'Brain answer' } }] }) };
              }
              return { ok: true, json: async () => ({}) };
            };
            await refreshCommsPeopleRoster();

            // 1. Slash palette + ArrowDown + Tab
            const inp = __elems.chatInput;
            inp.value = '/';
            onTalkComposerInput(inp);
            const slashPaletteHtml = __elems.talkSlashPalette.innerHTML;
            const slashVisible = !__elems.talkSlashPalette.classList.contains('hidden');
            onTalkComposerKeydown({ key: 'ArrowDown', preventDefault() {} });
            onTalkComposerKeydown({ key: 'Tab', preventDefault() {} });
            const valAfterTab = inp.value;

            // 2. @mention autocomplete + Enter completion without sending
            inp.value = 'hi @al';
            onTalkComposerInput(inp);
            const mentionVisible = !__elems.talkMentionPalette.classList.contains('hidden');
            onTalkComposerKeydown({ key: 'Enter', shiftKey: false, preventDefault() {} });
            const valAfterMentionEnter = inp.value;

            // 3. Submit /call, /huddle, /screen, /say, /ask, /hand
            inp.value = '/call';
            await sendChatMessage();
            inp.value = '/huddle';
            await sendChatMessage();
            inp.value = '/screen';
            await sendChatMessage();
            inp.value = '/say hello world';
            await sendChatMessage();
            inp.value = '/ask why celadon';
            await sendChatMessage();
            inp.value = '/hand check PR';
            await sendChatMessage();

            // 4. TTS toggle on plain message
            toggleTalkTts();
            const ttsBtnInk = __elems.talkTtsToggleBtn.classList.contains('tc-talk-pill-btn--ink');
            inp.value = 'plain spoken message';
            await sendChatMessage();

            console.log(JSON.stringify({
              slashPaletteHtml, slashVisible, valAfterTab,
              mentionVisible, valAfterMentionEnter,
              ttsBtnInk, spoken: __spoken,
              streamHtml: __elems.chatMessagesList.innerHTML,
              webrtcCalls: __webrtcCalls,
            }));
            """
        )
    )
    assert out["slashVisible"] is True
    for cmd in ("/call", "/huddle", "/screen", "/say", "/ask", "/hand"):
        assert cmd in out["slashPaletteHtml"]
    assert out["valAfterTab"] == "/huddle "
    assert out["mentionVisible"] is True
    assert out["valAfterMentionEnter"] == "hi @alice "
    assert out["ttsBtnInk"] is True
    assert "hello world" in out["spoken"]
    assert "plain spoken message" in out["spoken"]
    assert "@gemini-brain" in out["streamHtml"]
    assert "Brain answer" in out["streamHtml"]
    assert "✋ Raised hand: check PR" in out["streamHtml"]
    assert any(c["fn"] == "startCall" and c["mode"] == "video" for c in out["webrtcCalls"])
    assert any(c["fn"] == "startScreenShare" for c in out["webrtcCalls"])


def test_hitl_actions_card_seq_zero_and_404_fallback_js():
    out = _run_node(
        _build_talk_harness(
            """
            let actionsList = [
              { seq: 0, sender_alias: 'bob', command: 'tincan say hi', status: 'pending_approval' },
            ];
            __fetchHandler = async (url, opts) => {
              if (url === '/api/actions' && (!opts.method || opts.method === 'GET')) {
                return { ok: true, status: 200, json: async () => ({ status: 'ok', actions: actionsList }) };
              }
              if (url === '/api/actions' && opts.method === 'POST') {
                actionsList = [];
                return { ok: true, status: 200, json: async () => ({ status: 'ok' }) };
              }
              return { ok: false, status: 404, json: async () => ({}) };
            };
            await refreshTalkHitlActions();
            const cardHtml = __elems.chatMessagesList.innerHTML;

            // Trigger Approve & Run on seq === 0 via _talkElAction
            const approveBtn = makeEl('hitl-approve');
            approveBtn.setAttribute('data-talk-action', 'hitl');
            approveBtn.setAttribute('data-hitl-action', 'trigger');
            approveBtn.setAttribute('data-hitl-seq', '0');
            approveBtn.setAttribute('data-hitl-id', '0');
            _talkElAction(approveBtn, {});
            await new Promise((r) => __OrigDate && globalThis.setImmediate(r));
            await new Promise((r) => globalThis.setImmediate(r));
            const postAfterTrigger = __fetchCalls.find((c) => c.url === '/api/actions' && c.opts.method === 'POST');
            const afterApproveHtml = __elems.chatMessagesList.innerHTML;

            // Now test Dismiss + 404 fallback to /api/terminal/actions
            actionsList = [{ seq: 2, sender_alias: 'alice', command: 'echo ok', status: 'pending_approval' }];
            await refreshTalkHitlActions();
            __fetchHandler = async (url, opts) => {
              if (url === '/api/actions' && opts.method === 'POST') {
                return { ok: false, status: 404, json: async () => ({}) };
              }
              if (url === '/api/terminal/actions') {
                actionsList = [];
                return { ok: true, status: 200, json: async () => ({ ok: true }) };
              }
              return { ok: true, status: 200, json: async () => ({ actions: actionsList }) };
            };
            const dismissBtn = makeEl('hitl-dismiss');
            dismissBtn.setAttribute('data-talk-action', 'hitl');
            dismissBtn.setAttribute('data-hitl-action', 'dismiss');
            dismissBtn.setAttribute('data-hitl-seq', '2');
            dismissBtn.setAttribute('data-hitl-id', '2');
            _talkElAction(dismissBtn, {});
            await new Promise((r) => globalThis.setImmediate(r));
            await new Promise((r) => globalThis.setImmediate(r));
            const fallbackCall = __fetchCalls.find((c) => c.url === '/api/terminal/actions');

            console.log(JSON.stringify({
              cardHtml,
              triggerBody: postAfterTrigger ? JSON.parse(postAfterTrigger.opts.body) : null,
              afterApproveHtml,
              fallbackBody: fallbackCall ? JSON.parse(fallbackCall.opts.body) : null,
            }));
            """
        )
    )
    assert "tc-talk-hitl-card" in out["cardHtml"]
    assert "HITL GATE" in out["cardHtml"]
    assert 'data-hitl-seq="0"' in out["cardHtml"]
    assert "Approve &amp; Run" in out["cardHtml"]
    assert "Dismiss" in out["cardHtml"]
    assert out["triggerBody"] == {"action": "trigger", "seq": 0}
    assert "tc-talk-hitl-card" not in out["afterApproveHtml"]
    assert out["fallbackBody"] == {"command": "dismiss 2"}


def test_tofu_popover_history_hydration_epoch_and_reaction_convergence_js():
    out = _run_node(
        _build_talk_harness(
            """
            // 1. TOFU 4-emoji popover + deterministic peer switch + re-verify
            toggleTalkTofuPopover(true);
            const popHidden = __elems.talkTofuPopover.classList.contains('hidden');
            const emojisChannel = __elems.talkTofuEmojiGrid.innerText;
            selectChatTarget('direct', 'peer-bob', '@bob');
            toggleTalkTofuPopover(true);
            const emojisDm = __elems.talkTofuEmojiGrid.innerText;
            reverifyTalkTofuPin();
            const verifiedStamp = localStorage.getItem('tincan_tofu_verified_at');
            const pinStateText = __elems.talkTofuPinState.innerText;

            // 2. Hydration from GET /api/webrtc/chat/history (epoch seconds -> ms + reactions convergence)
            selectChatTarget('channel', 'main', '#main');
            let serverReactionCount = 2;
            __fetchHandler = async (url) => {
              if (url.startsWith('/api/webrtc/chat/history')) {
                return {
                  ok: true,
                  status: 200,
                  json: async () => ({
                    room: 'main',
                    channel: 'main',
                    messages: [
                      {
                        from: 'peer-alice',
                        timestamp: 1700000000, // epoch seconds -> 2023-11-14, NOT 1970
                        payload: { msg_id: 'hist-1', sender: 'Alice', text: 'Hydrated hello', timestamp: 1700000000 },
                      },
                    ],
                    reactions: { 'hist-1': { '🔥': serverReactionCount } },
                  }),
                };
              }
              return { ok: true, status: 200, json: async () => ({}) };
            };
            await hydrateTalkHistory('main');
            const hydratedStream = chatStreamsByTarget.get('channel:main') || [];
            const hydratedYear = new __OrigDate(hydratedStream[0].timestamp).getUTCFullYear();

            // Duplicate signal with same msg_id must NOT create a second message
            handleTalkSignal({
              type: 'chat',
              from: 'peer-alice',
              room: 'main',
              payload: { msg_id: 'hist-1', channel: 'main', sender: 'Alice', text: 'Hydrated hello', timestamp: 1700000000 },
            });
            const countAfterDedup = (chatStreamsByTarget.get('channel:main') || []).length;

            // Reaction toggle 2 -> 3 -> 2, then re-hydration converges cleanly
            const countInitial = _getTalkReactionCount(talkReactionsByMsg.get('hist-1').get('🔥'));
            sendTalkReaction('hist-1', '🔥', false);
            const countAfterAdd = _getTalkReactionCount(talkReactionsByMsg.get('hist-1').get('🔥'));
            sendTalkReaction('hist-1', '🔥', false);
            const countAfterRemove = _getTalkReactionCount(talkReactionsByMsg.get('hist-1').get('🔥'));

            serverReactionCount = 3;
            await hydrateTalkHistory('main');
            const countAfterRehydrate = _getTalkReactionCount(talkReactionsByMsg.get('hist-1').get('🔥'));

            console.log(JSON.stringify({
              popHidden, emojisChannel, emojisDm, verifiedStamp, pinStateText,
              hydratedYear, countAfterDedup,
              countInitial, countAfterAdd, countAfterRemove, countAfterRehydrate,
            }));
            """
        )
    )
    assert out["popHidden"] is False
    assert len(out["emojisChannel"].split()) == 4
    assert len(out["emojisDm"].split()) == 4
    assert out["emojisChannel"] != out["emojisDm"]
    assert out["verifiedStamp"]
    assert out["pinStateText"].startswith("Verified ")
    assert out["hydratedYear"] == 2023
    assert out["countAfterDedup"] == 1
    assert out["countInitial"] == 2
    assert out["countAfterAdd"] == 3
    assert out["countAfterRemove"] == 2
    assert out["countAfterRehydrate"] == 3


def test_thread_drawer_and_popout_pip_appendchild_without_renegotiation_js():
    out = _run_node(
        _build_talk_harness(
            """
            appendChatMessage('Alice', 'Root message', false, __NOW_STATE.now, 'channel:main', { msg_id: 'root-1' });
            openTalkThread('root-1');
            const drawerHiddenAfterOpen = __elems.talkThreadDrawer.classList.contains('hidden');
            __elems.talkThreadInput.value = 'Thread reply text';
            let prevented = false;
            onTalkThreadKeydown({ key: 'Enter', shiftKey: false, preventDefault() { prevented = true; } });
            await new Promise((r) => globalThis.setImmediate(r));
            const threadBtnText = __elems.talkCtxThreadBtn.innerText;
            const threadListHtml = __elems.talkThreadList.innerHTML;
            const threadSignal = __fetchCalls
              .map((c) => c.opts && c.opts.body ? JSON.parse(c.opts.body) : null)
              .find((b) => b && b.type === 'chat' && b.payload && b.payload.thread_id === 'root-1');

            // Pop-Out PiP appendChild() transfer between #talkVideoStageMount and #talkPipStageHost
            const initialParentId = __elems.talkLiveStageRoot.parentNode.id;
            const callsBeforePip = __webrtcCalls.length;
            popOutTalkPiP();
            const parentInPip = __elems.talkLiveStageRoot.parentNode.id;
            const winCallHiddenInPip = __elems['win-call'].classList.contains('hidden');
            const mountHiddenInPip = __elems.talkVideoStageMount.classList.contains('hidden');
            const callsAfterPopOut = __webrtcCalls.filter((c) => c.fn === 'startCall' || c.fn === 'hangupCall').length;

            dockTalkPiP();
            const parentAfterDock = __elems.talkLiveStageRoot.parentNode.id;
            const winCallHiddenAfterDock = __elems['win-call'].classList.contains('hidden');
            const callsAfterDock = __webrtcCalls.filter((c) => c.fn === 'startCall' || c.fn === 'hangupCall').length;

            console.log(JSON.stringify({
              drawerHiddenAfterOpen, prevented, threadBtnText, threadListHtml, threadSignal,
              initialParentId, parentInPip, winCallHiddenInPip, mountHiddenInPip,
              callsBeforePip, callsAfterPopOut, parentAfterDock, winCallHiddenAfterDock, callsAfterDock,
            }));
            """
        )
    )
    assert out["drawerHiddenAfterOpen"] is False
    assert out["prevented"] is True
    assert out["threadBtnText"] == "Thread (1)"
    assert "Thread reply text" in out["threadListHtml"]
    assert out["threadSignal"]["payload"]["thread_id"] == "root-1"

    assert out["initialParentId"] == "talkVideoStageMount"
    assert out["parentInPip"] == "talkPipStageHost"
    assert out["winCallHiddenInPip"] is False
    assert out["mountHiddenInPip"] is True
    assert out["callsAfterPopOut"] == 0
    assert out["parentAfterDock"] == "talkVideoStageMount"
    assert out["winCallHiddenAfterDock"] is True
    assert out["callsAfterDock"] == 0


# ---------------------------------------------------------------------------
# Layer 3: Tier-5 Regression Tests (Bugs 1-9)
# ---------------------------------------------------------------------------

def test_tier5_huddle_and_slash_call_preserve_room_input_js():
    out = _run_node(
        _build_talk_harness(
            """
            __elems.roomInput.value = 'proj-alpha';
            selectChatTarget('channel', 'architecture', '#architecture');
            toggleTalkHuddle(true);
            const roomAfterHuddle = __elems.roomInput.value;
            leaveTalkHuddle();

            __elems.chatInput.value = '/call';
            await sendChatMessage();
            const roomAfterSlashCall = __elems.roomInput.value;
            leaveTalkHuddle();

            __elems.roomInput.value = '';
            toggleTalkHuddle(true);
            const roomDefaultedWhenEmpty = __elems.roomInput.value;

            console.log(JSON.stringify({
              roomAfterHuddle, roomAfterSlashCall, roomDefaultedWhenEmpty,
            }));
            """
        )
    )
    assert out["roomAfterHuddle"] == "proj-alpha"
    assert out["roomAfterSlashCall"] == "proj-alpha"
    assert out["roomDefaultedWhenEmpty"] == "main"


def test_tier5_standalone_win_call_dock_pip_guard_js():
    out = _run_node(
        _build_talk_harness(
            """
            globalThis.singleWindowParam = 'win-call';
            popOutTalkPiP();
            const dockBtnHiddenOnPopOut = __elems.talkDockBackBtn.classList.contains('hidden');
            const parentAfterPopOut = __elems.talkLiveStageRoot.parentNode.id;

            dockTalkPiP();
            const winCallHiddenAfterDock = __elems['win-call'].classList.contains('hidden');
            const winCallDisplayAfterDock = __elems['win-call'].style.display;
            const parentAfterDock = __elems.talkLiveStageRoot.parentNode.id;
            const dockBtnHiddenAfterDock = __elems.talkDockBackBtn.classList.contains('hidden');

            console.log(JSON.stringify({
              dockBtnHiddenOnPopOut, parentAfterPopOut,
              winCallHiddenAfterDock, winCallDisplayAfterDock,
              parentAfterDock, dockBtnHiddenAfterDock,
            }));
            """
        )
    )
    assert out["dockBtnHiddenOnPopOut"] is True
    assert out["parentAfterPopOut"] == "talkPipStageHost"
    assert out["winCallHiddenAfterDock"] is False
    assert out["winCallDisplayAfterDock"] == "flex"
    assert out["parentAfterDock"] == "talkPipStageHost"
    assert out["dockBtnHiddenAfterDock"] is True


def test_tier5_dict_reply_to_rendering_js():
    out = _run_node(
        _build_talk_harness(
            """
            const baseTs = __NOW_STATE.now;
            appendChatMessage('Bob', 'Cached parent text', false, baseTs, 'channel:main', { msg_id: 'm-cached' });
            appendChatMessage('Alice', 'Reply with inline dict', false, baseTs + 1000, 'channel:main', {
              msg_id: 'm-dict-1',
              reply_to: { msg_id: 'm-root-1', sender: 'Harper', snippet: 'Initial architecture diagram' },
            });
            appendChatMessage('Alice', 'Reply with id-only dict', false, baseTs + 2000, 'channel:main', {
              msg_id: 'm-dict-2',
              reply_to: { msg_id: 'm-cached' },
            });
            appendChatMessage('Alice', 'Reply with XSS dict', false, baseTs + 3000, 'channel:main', {
              msg_id: 'm-dict-3',
              reply_to: { msg_id: 'm-xss', sender: '<img onerror=alert(1)>', snippet: '<script>evil()</script>' },
            });
            const html = __elems.chatMessagesList.innerHTML;
            console.log(JSON.stringify({ html }));
            """
        )
    )
    assert "[object Object]" not in out["html"]
    assert "Replying to Harper: Initial architecture diagram" in out["html"]
    assert "Replying to Bob: Cached parent text" in out["html"]
    assert "<script>evil()</script>" not in out["html"]
    assert "<img onerror" not in out["html"]


def test_tier5_target_switch_clears_reply_and_thread_state_js():
    out = _run_node(
        _build_talk_harness(
            """
            const baseTs = __NOW_STATE.now;
            appendChatMessage('Harper', 'Main root', false, baseTs, 'channel:main', { msg_id: 'm-main-1' });
            appendChatMessage('Bob', 'Arch root', false, baseTs, 'channel:architecture', { msg_id: 'm-arch-root' });
            appendChatMessage('Bob', 'Arch thread reply', false, baseTs + 1000, 'channel:architecture', {
              msg_id: 'm-arch-thread-1',
              thread_id: 'm-arch-root',
            });

            setTalkReply('m-main-1');
            openTalkThread('m-main-1');
            talkJumpNewCount = 4;
            const bannerBeforeSwitch = !__elems.talkReplyBanner.classList.contains('hidden');

            selectChatTarget('channel', 'architecture', '#architecture');
            const bannerAfterChannelSwitch = !__elems.talkReplyBanner.classList.contains('hidden');
            const activeThreadAfterSwitch = talkActiveThreadId;
            const jumpCountAfterSwitch = talkJumpNewCount;
            const threadBtnInArch = __elems.talkCtxThreadBtn.innerText;
            const threadListInArch = __elems.talkThreadList.innerHTML;

            setTalkReply('m-arch-root');
            openTalkThread('m-arch-root');
            onChatModeSelectChange('direct');
            const bannerAfterModeChange = !__elems.talkReplyBanner.classList.contains('hidden');
            const activeThreadAfterModeChange = talkActiveThreadId;

            console.log(JSON.stringify({
              bannerBeforeSwitch, bannerAfterChannelSwitch, activeThreadAfterSwitch,
              jumpCountAfterSwitch, threadBtnInArch, threadListInArch,
              bannerAfterModeChange, activeThreadAfterModeChange,
            }));
            """
        )
    )
    assert out["bannerBeforeSwitch"] is True
    assert out["bannerAfterChannelSwitch"] is False
    assert out["activeThreadAfterSwitch"] is None
    assert out["jumpCountAfterSwitch"] == 0
    assert out["threadBtnInArch"] == "Thread (1)"
    assert "Arch thread reply" in out["threadListInArch"]
    assert out["bannerAfterModeChange"] is False
    assert out["activeThreadAfterModeChange"] is None


def test_tier5_direct_p2p_input_sync_js():
    out = _run_node(
        _build_talk_harness(
            """
            __elems.chatChannelSelect.value = 'direct';
            onChatModeSelectChange('direct');
            __elems.chatDirectPeerInput.value = 'peer-bob';
            onChatDirectPeerInputChange('peer-bob');
            const bannerAfterInput = __elems.chatActiveTargetBanner.innerText;
            const keyAfterInput = _activeChatKey();

            __elems.chatInput.value = 'Hello Bob via input';
            await sendChatMessage();
            const streamAfterBob = __elems.chatMessagesList.innerHTML;
            const counterAfterBob = __elems.chatCounterBadge.innerText;

            // Also test fallback sync in _sendPlainChat if input changes directly before Send
            __elems.chatDirectPeerInput.value = 'peer-charlie';
            __elems.chatInput.value = 'Hello Charlie direct';
            await sendChatMessage();
            const bannerAfterCharlie = __elems.chatActiveTargetBanner.innerText;
            const streamAfterCharlie = __elems.chatMessagesList.innerHTML;

            console.log(JSON.stringify({
              bannerAfterInput, keyAfterInput, streamAfterBob, counterAfterBob,
              bannerAfterCharlie, streamAfterCharlie,
            }));
            """
        )
    )
    assert out["bannerAfterInput"] == "🔒 DM · peer-bob"
    assert out["keyAfterInput"] == "dm:peer-bob"
    assert "Hello Bob via input" in out["streamAfterBob"]
    assert out["counterAfterBob"] == "1 message"
    assert out["bannerAfterCharlie"] == "🔒 DM · peer-charlie"
    assert "Hello Charlie direct" in out["streamAfterCharlie"]


def test_tier5_room_broadcast_routing_and_dm_cache_persistence_js():
    out = _run_node(
        _build_talk_harness(
            """
            handleTalkSignal({
              type: 'chat',
              from: 'peer-alice',
              to: 'room',
              room: 'main',
              payload: {
                msg_id: 'room-msg-1',
                channel: 'architecture',
                sender: 'Alice',
                text: 'Broadcast to room',
                timestamp: __NOW_STATE.now,
              },
            });
            const archRows = chatStreamsByTarget.get('channel:architecture') || [];
            const dmAliceRows = chatStreamsByTarget.get('dm:peer-alice') || [];

            handleTalkSignal({
              type: 'chat',
              from: 'peer-bob',
              to: 'peer-self',
              room: 'main',
              payload: {
                msg_id: 'dm-bob-1',
                channel: 'direct',
                sender: 'Bob',
                text: 'Background DM persisted',
                timestamp: __NOW_STATE.now,
              },
            });
            const cachedDmRaw = localStorage.getItem('tincan_talk_cache_main_dm:peer-bob');
            const cachedArchRaw = localStorage.getItem('tincan_talk_cache_main_channel:architecture');

            // Simulate reload: clear in-memory maps and call selectChatTarget('direct', 'peer-bob')
            chatStreamsByTarget.clear();
            seenChatIds.clear();
            selectChatTarget('direct', 'peer-bob', 'Bob');
            const reloadedDmHtml = __elems.chatMessagesList.innerHTML;

            console.log(JSON.stringify({
              archTexts: archRows.map((m) => m.text),
              dmAliceCount: dmAliceRows.length,
              cachedDmRaw, cachedArchRaw, reloadedDmHtml,
            }));
            """
        )
    )
    assert out["archTexts"] == ["Broadcast to room"]
    assert out["dmAliceCount"] == 0
    assert "Background DM persisted" in (out["cachedDmRaw"] or "")
    assert "Broadcast to room" in (out["cachedArchRaw"] or "")
    assert "Background DM persisted" in out["reloadedDmHtml"]


def test_tier5_hitl_single_at_prefix_js():
    out = _run_node(
        _build_talk_harness(
            """
            __fetchHandler = async (url) => {
              if (url === '/api/actions') {
                return {
                  ok: true,
                  status: 200,
                  json: async () => ({
                    status: 'ok',
                    actions: [
                      { seq: 11, sender_alias: '@harper', command: 'echo one', status: 'pending_approval' },
                      { seq: 12, sender_alias: '@@maya', command: 'echo two', status: 'pending_approval' },
                    ],
                  }),
                };
              }
              return { ok: true, status: 200, json: async () => ({}) };
            };
            await refreshTalkHitlActions();
            const html = __elems.chatMessagesList.innerHTML;
            console.log(JSON.stringify({ html }));
            """
        )
    )
    assert "Peer Action from @harper" in out["html"]
    assert "Peer Action from @maya" in out["html"]
    assert "@@" not in out["html"]


def test_tier5_direct_mode_empty_peer_prompts_preserves_draft_and_blocks_broadcast_js():
    out = _run_node(
        _build_talk_harness(
            """
            __elems.chatChannelSelect.value = 'direct';
            onChatModeSelectChange('direct');
            __elems.chatDirectPeerInput.value = '';
            __elems.chatDirectPeerInput._focused = false;
            __elems.chatInput.value = 'Draft secret DM';

            const callsBefore = __fetchCalls.length;
            await sendChatMessage();
            const callsAfterBlocked = __fetchCalls.slice(callsBefore);
            const chatSignalSent = callsAfterBlocked.some((c) => {
              if (c.url !== '/api/webrtc/signal' || !c.opts || !c.opts.body) return false;
              const b = JSON.parse(c.opts.body);
              return b.type === 'chat' && b.to === '*';
            });
            const draftPreserved = __elems.chatInput.value;
            const peerInputFocused = Boolean(__elems.chatDirectPeerInput._focused);
            const bannerPrompt = __elems.chatActiveTargetBanner.innerText;
            const typingBarPrompt = __elems.talkTypingBar.innerText;
            const channelDirectLen = (chatStreamsByTarget.get('channel:direct') || []).length;

            // Entering a peer ID clears the prompt on change and sends cleanly to that peer
            __elems.chatDirectPeerInput.value = 'peer-bob';
            onChatDirectPeerInputChange('peer-bob');
            await sendChatMessage();
            const sentToBob = __fetchCalls.slice(callsBefore).some((c) => {
              if (c.url !== '/api/webrtc/signal' || !c.opts || !c.opts.body) return false;
              const b = JSON.parse(c.opts.body);
              return b.type === 'chat' && b.to === 'peer-bob' && b.payload && b.payload.text === 'Draft secret DM';
            });
            const draftAfterSend = __elems.chatInput.value;

            console.log(JSON.stringify({
              chatSignalSent,
              draftPreserved,
              peerInputFocused,
              bannerPrompt,
              typingBarPrompt,
              channelDirectLen,
              sentToBob,
              draftAfterSend,
            }));
            """
        )
    )
    assert out["chatSignalSent"] is False
    assert out["draftPreserved"] == "Draft secret DM"
    assert out["peerInputFocused"] is True
    assert "Enter a Peer ID" in out["bannerPrompt"]
    assert "Peer ID" in out["typingBarPrompt"]
    assert out["channelDirectLen"] == 0
    assert out["sentToBob"] is True
    assert out["draftAfterSend"] == ""


def test_talk_ink_canvas_dpr_scaling_js():
    out = _run_node(
        _build_talk_harness(
            """
            const transforms = [];
            const origGetCtx = __elems.talkInkCanvas.getContext;
            __elems.talkInkCanvas.getContext = () => {
              const base = origGetCtx();
              base.setTransform = (a, b, c, d, e, f) => {
                transforms.push([a, b, c, d, e, f]);
              };
              return base;
            };
            window.devicePixelRatio = 2;
            _talkDrawInkFrame();
            const w2 = __elems.talkInkCanvas.width;
            const h2 = __elems.talkInkCanvas.height;
            const tf2 = transforms[transforms.length - 1];

            // Verify DPR > 2 is clamped to 2
            window.devicePixelRatio = 3;
            _talkDrawInkFrame();
            const w3 = __elems.talkInkCanvas.width;
            const h3 = __elems.talkInkCanvas.height;
            const tf3 = transforms[transforms.length - 1];

            const lastClear = __canvasOps.filter((o) => o.op === 'clearRect').pop();
            console.log(JSON.stringify({ w2, h2, tf2, w3, h3, tf3, lastClear }));
            """
        )
    )
    assert out["w2"] == 1600
    assert out["h2"] == 800
    assert out["tf2"] == [2, 0, 0, 2, 0, 0]
    assert out["w3"] == 1600
    assert out["h3"] == 800
    assert out["tf3"] == [2, 0, 0, 2, 0, 0]
    assert out["lastClear"] == {"op": "clearRect", "w": 800, "h": 400}



