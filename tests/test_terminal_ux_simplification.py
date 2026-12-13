"""Regression and Node VM tests for TinCan Terminal & Workstation UX Simplification (M1-M4)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys

WORKTREE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKTREE_DIR in sys.path:
    sys.path.remove(WORKTREE_DIR)
sys.path.insert(0, WORKTREE_DIR)

from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI  # noqa: E402
from iot_federated_agent_memory.shell_component import (  # noqa: E402
    SHELL_CSS,
    SHELL_JS,
    apply_shell_component,
)
from iot_federated_agent_memory.window_chrome import (  # noqa: E402
    CELADON_HEAD,
    celadonize_classes,
    legacy_palette_classes,
)
from iot_federated_agent_memory.workstation_ui import render_workstation_window_html  # noqa: E402

BANNED_EMERALD_HEXES = ("#10b981", "#34d399", "#030605", "#070b09", "#0d1310")
LEGACY_PALETTE_PREFIXES = ("slate-", "zinc-", "cyan-", "purple-", "emerald-", "indigo-")
FORBIDDEN_LEGACY_CLASSES = ("bg-slate-9", "text-cyan-3", "bg-cyan-9", "slate-8")
FORBIDDEN_DEMO_STRINGS = ("torii", "op_3e78434c", "3e78434c", "893.4", "893.9", "98.4%", "lake ashi")


def _extract_window_slice(html: str, win_id: str) -> str:
    marker = f'<div id="{win_id}"'
    start = html.index(marker)
    nxt = html.find('<div id="win-', start + len(marker))
    return html[start : nxt if nxt != -1 else len(html)]


def _assert_clean_monochrome_and_no_legacy(label: str, text: str) -> None:
    low = text.lower()
    for banned in BANNED_EMERALD_HEXES:
        assert banned not in low, f"{label} contains banned emerald hex {banned}"
    for prefix in LEGACY_PALETTE_PREFIXES:
        assert prefix not in text, f"{label} contains legacy Tailwind palette prefix {prefix!r}"
    for legacy in FORBIDDEN_LEGACY_CLASSES:
        assert legacy not in text, f"{label} contains forbidden legacy class {legacy!r}"


def test_css_and_monochrome_invariants_across_shell_terminal_chrome_and_workstation() -> None:
    # 1. SHELL_CSS invariants
    assert "background: #000000" in SHELL_CSS
    assert "color: #f5f5f5" in SHELL_CSS
    assert "border: 1.5px solid #ffffff" in SHELL_CSS
    assert ".tcsh-ps { font-weight: 700; color: #ffffff; }" in SHELL_CSS
    assert ".tcsh-dots" in SHELL_CSS
    assert ".tcsh.tcsh--compact" in SHELL_CSS
    assert ".tcsh-welcome" in SHELL_CSS
    assert ".tcsh-starters" in SHELL_CSS
    assert ".tcsh-palette" in SHELL_CSS
    assert ".tcsh-entry" in SHELL_CSS
    assert ".tcsh-agents" in SHELL_CSS
    assert ".tcsh form.tcsh-row input.tcsh-input" in SHELL_CSS
    assert "@media (max-width: 560px)" in SHELL_CSS
    mobile_css = SHELL_CSS[SHELL_CSS.index("@media (max-width: 560px)") :]
    assert ".tcsh-row" in mobile_css and "flex-wrap: wrap" in mobile_css
    assert "input.tcsh-input" in mobile_css and "min-width: 140px" in mobile_css
    _assert_clean_monochrome_and_no_legacy("SHELL_CSS", SHELL_CSS)
    assert legacy_palette_classes(SHELL_CSS) == []

    # SHELL_JS invariants
    _assert_clean_monochrome_and_no_legacy("SHELL_JS", SHELL_JS)
    assert legacy_palette_classes(SHELL_JS) == []
    shell_js_low = SHELL_JS.lower()
    shell_css_low = SHELL_CSS.lower()
    for demo in FORBIDDEN_DEMO_STRINGS:
        assert demo not in shell_js_low, f"SHELL_JS contains demo string {demo!r}"
        assert demo not in shell_css_low, f"SHELL_CSS contains demo string {demo!r}"

    # 2. #win-terminal slice in MESH_OS_HTML_UI
    win_terminal = _extract_window_slice(MESH_OS_HTML_UI, "win-terminal")
    _assert_clean_monochrome_and_no_legacy("#win-terminal", win_terminal)
    assert legacy_palette_classes(win_terminal) == []

    # 3. window_chrome.py CELADON_HEAD (note: CELADON_HEAD intentionally includes [class*="bg-slate-"] etc. overrides)
    celadon_low = CELADON_HEAD.lower()
    assert "#000000" in celadon_low
    assert "#ffffff" in celadon_low
    for banned in BANNED_EMERALD_HEXES:
        assert banned not in celadon_low, f"CELADON_HEAD contains banned emerald hex {banned}"

    # 4. workstation_ui.py
    ws_html = render_workstation_window_html()
    assert celadonize_classes(ws_html) == ws_html
    assert legacy_palette_classes(ws_html) == []
    _assert_clean_monochrome_and_no_legacy("workstation_ui.py", ws_html)
    ws_low = ws_html.lower()
    for token in ("#ecf1e6", "#f4f8f0", "#ffffff", "#111111", "#107a47", "#8a1c1c", "#000000"):
        assert token in ws_low
    assert 'html[data-theme="dark"]' in ws_html
    assert "body.tc-dark" in ws_html


def test_shell_js_headless_minimal_document_and_contract_invariants() -> None:
    node = shutil.which("node")
    assert node is not None, "Node.js is required to verify SHELL_JS"

    check = subprocess.run([node, "--check", "-"], input=SHELL_JS, text=True, capture_output=True, check=False)
    assert check.returncode == 0, f"SHELL_JS syntax check failed: {check.stderr}"

    # Existing API / test-seam contracts
    for fixed_id in ('id="aeonikShellInput"', 'id="termShellTranscript"', 'id="termShellStatusPill"'):
        assert fixed_id not in SHELL_JS
        assert fixed_id not in MESH_OS_HTML_UI

    assert "window.TinCanShell = (function" in SHELL_JS
    assert "return { version: 1, run, mount, instances };" in SHELL_JS
    api = SHELL_JS[SHELL_JS.index("window.TinCanShell = (function") :]
    assert api.count("await termInterpret(line, opts)") == 1
    assert api.count("await termInterpret(line, o)") == 1
    assert "function termChatReply(d) {" in SHELL_JS
    assert "\n    function termSpaceChanged" in SHELL_JS
    assert 'data-tc-theme-toggle="1"' in SHELL_JS
    assert "verb === 'theme'" in SHELL_JS
    assert "use_space_context: true" in SHELL_JS
    assert "data-tui=" in SHELL_JS
    for tui in ("claude", "opencode", "codex", "goose", "dsx", "bash"):
        assert f"'{tui}'" in SHELL_JS or f'data-tui="{tui}"' in SHELL_JS

    # Verify SHELL_JS executes cleanly with minimal document ({ getElementById: () => null, querySelectorAll: () => [] })
    minimal_harness = r"""
const vm = require('vm');
const assert = require('assert');
const sandbox = {
  console,
  setInterval: () => 0,
  clearInterval: () => {},
  setTimeout: () => 0,
  CustomEvent: function(name, init) { this.name = name; this.detail = init && init.detail; },
  localStorage: { getItem: () => '' },
  currentSpaceScope: 'user',
  currentSpaceOwner: 'owner_test',
  myPeerId: 'peer_test',
  document: {
    getElementById: () => null,
    querySelectorAll: () => [],
  },
  window: {
    addEventListener: () => {},
    dispatchEvent: () => {},
  },
  fetch: async () => ({ ok: true, status: 200, json: async () => ({ ok: true }) }),
};
sandbox.globalThis = sandbox;
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);

(async () => {
  assert.ok(sandbox.window.TinCanShell, 'TinCanShell must initialize');
  assert.strictEqual(sandbox.window.TinCanShell.version, 1);
  const res = await sandbox.window.TinCanShell.run('help');
  assert.strictEqual(res.ok, true);
  assert.ok(res.text.includes('ls [dir]'));
  process.stdout.write('MINIMAL_DOC_OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    run = subprocess.run([node, "-e", minimal_harness], input=SHELL_JS, text=True, capture_output=True, check=False)
    assert run.returncode == 0, f"Minimal document VM test failed: {run.stderr}"
    assert run.stdout.strip() == "MINIMAL_DOC_OK"


def test_tincan_shell_mount_ux_behaviors_in_node_vm() -> None:
    node = shutil.which("node")
    assert node is not None, "Node.js is required to test TinCanShell.mount()"

    harness = r"""
const vm = require('vm');
const assert = require('assert');

const VOID_TAGS = new Set(['input', 'br', 'hr', 'img', 'meta', 'link']);

function decodeHtml(s) {
  return String(s || '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}

function parseAttrs(raw) {
  const attrs = {};
  const re = /([a-zA-Z0-9_:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g;
  let m;
  while ((m = re.exec(raw)) !== null) {
    const k = m[1];
    const v = m[2] !== undefined ? m[2] : (m[3] !== undefined ? m[3] : (m[4] !== undefined ? m[4] : ''));
    attrs[k] = decodeHtml(v);
  }
  return attrs;
}

function createTextNode(text) {
  return { nodeType: 3, textContent: String(text), parentNode: null };
}

function parseHtmlFragment(html, doc) {
  const root = [];
  const stack = [{ children: root, node: null }];
  const tokRe = /<!--[\s\S]*?-->|<\/?[a-zA-Z][a-zA-Z0-9-]*(?:\s+[^<>]*)?\/?>|[^<]+/g;
  let m;
  while ((m = tokRe.exec(String(html || ''))) !== null) {
    const tok = m[0];
    if (tok.startsWith('<!--')) continue;
    if (tok.startsWith('</')) {
      const closeTag = tok.slice(2, -1).trim().toLowerCase();
      for (let i = stack.length - 1; i >= 1; i--) {
        if (stack[i].node.tagName === closeTag) {
          stack.length = i;
          break;
        }
      }
      continue;
    }
    if (tok.startsWith('<')) {
      const selfClose = tok.endsWith('/>');
      const inner = tok.slice(1, selfClose ? -2 : -1).trim();
      const sp = inner.search(/\s/);
      const tag = (sp === -1 ? inner : inner.slice(0, sp)).toLowerCase();
      const attrStr = sp === -1 ? '' : inner.slice(sp + 1);
      const attrs = parseAttrs(attrStr);
      const el = doc.createElement(tag);
      for (const [k, v] of Object.entries(attrs)) {
        el.setAttribute(k, v);
      }
      const parent = stack[stack.length - 1];
      if (parent.node) el.parentNode = parent.node;
      parent.children.push(el);
      if (!selfClose && !VOID_TAGS.has(tag)) {
        stack.push({ children: el.children, node: el });
      }
      continue;
    }
    const text = decodeHtml(tok);
    const parent = stack[stack.length - 1];
    const tn = createTextNode(text);
    if (parent.node) tn.parentNode = parent.node;
    parent.children.push(tn);
  }
  return root;
}

function matchesSimple(el, simple) {
  if (!el || el.nodeType !== 1) return false;
  let rest = simple.trim();
  if (!rest) return false;
  const tagMatch = rest.match(/^[a-zA-Z0-9_-]+/);
  if (tagMatch) {
    if (el.tagName !== tagMatch[0].toLowerCase()) return false;
    rest = rest.slice(tagMatch[0].length);
  }
  while (rest.length > 0) {
    if (rest[0] === '#') {
      const m = rest.match(/^#([a-zA-Z0-9_-]+)/);
      if (!m || el.id !== m[1]) return false;
      rest = rest.slice(m[0].length);
    } else if (rest[0] === '.') {
      const m = rest.match(/^\.([a-zA-Z0-9_-]+)/);
      if (!m || !el.classList.contains(m[1])) return false;
      rest = rest.slice(m[0].length);
    } else if (rest[0] === '[') {
      const m = rest.match(/^\[([a-zA-Z0-9_:-]+)(?:=(?:"([^"]*)"|'([^']*)'|([^\]]*)))?\]/);
      if (!m) return false;
      const attrName = m[1];
      const expected = m[2] !== undefined ? m[2] : (m[3] !== undefined ? m[3] : m[4]);
      const actual = el.getAttribute(attrName);
      if (expected === undefined) {
        if (actual === null) return false;
      } else if (actual !== expected) {
        return false;
      }
      rest = rest.slice(m[0].length);
    } else {
      return false;
    }
  }
  return true;
}

function matchesSelector(el, selector) {
  if (!el || el.nodeType !== 1) return false;
  const groups = String(selector || '').split(',').map(s => s.trim()).filter(Boolean);
  for (const grp of groups) {
    const parts = grp.split(/\s+/).filter(Boolean);
    if (!parts.length) continue;
    if (!matchesSimple(el, parts[parts.length - 1])) continue;
    let cur = el.parentNode;
    let idx = parts.length - 2;
    while (idx >= 0 && cur) {
      if (matchesSimple(cur, parts[idx])) idx--;
      cur = cur.parentNode;
    }
    if (idx < 0) return true;
  }
  return false;
}

function collectElements(root, selector, out) {
  for (const child of root.children) {
    if (child.nodeType !== 1) continue;
    if (matchesSelector(child, selector)) out.push(child);
    collectElements(child, selector, out);
  }
}

function getText(node) {
  if (!node) return '';
  if (node.nodeType === 3) return node.textContent || '';
  if (node._textOverride !== null) return node._textOverride;
  return node.children.map(getText).join('');
}

function createElement(tag, doc) {
  const el = {
    nodeType: 1,
    tagName: String(tag || 'div').toLowerCase(),
    id: '',
    value: '',
    scrollTop: 0,
    scrollHeight: 200,
    clientHeight: 200,
    parentNode: null,
    children: [],
    _attrs: {},
    _rawInnerHtml: '',
    _textOverride: null,
    _listeners: {},
    style: {},
    classList: {
      _set: new Set(),
      _syncToAttr() {
        const cls = Array.from(this._set).join(' ');
        el._attrs.class = cls;
      },
      add(...cls) { cls.forEach(c => { if (c) this._set.add(c); }); this._syncToAttr(); },
      remove(...cls) { cls.forEach(c => this._set.delete(c)); this._syncToAttr(); },
      toggle(c, force) {
        if (force === undefined) {
          if (this._set.has(c)) this._set.delete(c); else this._set.add(c);
        } else if (force) {
          this._set.add(c);
        } else {
          this._set.delete(c);
        }
        this._syncToAttr();
        return this._set.has(c);
      },
      contains(c) { return this._set.has(c); }
    },
    get className() { return Array.from(this.classList._set).join(' '); },
    set className(v) {
      this.classList._set = new Set(String(v || '').split(/\s+/).filter(Boolean));
      this.classList._syncToAttr();
    },
    get title() { return this.getAttribute('title') || ''; },
    set title(v) { this.setAttribute('title', v); },
    get textContent() { return getText(this); },
    set textContent(v) {
      this.children = [];
      this._textOverride = String(v == null ? '' : v);
      this._rawInnerHtml = '';
    },
    get innerHTML() { return this._rawInnerHtml; },
    set innerHTML(v) {
      this._textOverride = null;
      this._rawInnerHtml = String(v == null ? '' : v);
      this.children = parseHtmlFragment(this._rawInnerHtml, doc);
      this.children.forEach(c => { c.parentNode = this; });
    },
    setAttribute(k, v) {
      const str = String(v);
      this._attrs[k] = str;
      if (k === 'id') this.id = str;
      if (k === 'class') this.className = str;
      if (k === 'style') {
        str.split(';').forEach(pair => {
          const idx = pair.indexOf(':');
          if (idx > 0) {
            const prop = pair.slice(0, idx).trim();
            const val = pair.slice(idx + 1).trim();
            this.style[prop] = val;
          }
        });
      }
    },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; },
    appendChild(child) {
      if (!child) return child;
      child.parentNode = this;
      this._textOverride = null;
      this.children.push(child);
      return child;
    },
    querySelector(sel) {
      const out = [];
      collectElements(this, sel, out);
      return out[0] || null;
    },
    querySelectorAll(sel) {
      const out = [];
      collectElements(this, sel, out);
      return out;
    },
    closest(sel) {
      let cur = this;
      while (cur) {
        if (matchesSelector(cur, sel)) return cur;
        cur = cur.parentNode;
      }
      return null;
    },
    contains(other) {
      let cur = other;
      while (cur) {
        if (cur === this) return true;
        cur = cur.parentNode;
      }
      return false;
    },
    addEventListener(type, fn) {
      if (!this._listeners[type]) this._listeners[type] = [];
      this._listeners[type].push(fn);
    },
    removeEventListener(type, fn) {
      if (!this._listeners[type]) return;
      this._listeners[type] = this._listeners[type].filter(f => f !== fn);
    },
    dispatchEvent(ev) {
      ev.target = ev.target || this;
      ev.preventDefault = ev.preventDefault || (() => { ev.defaultPrevented = true; });
      ev.stopPropagation = ev.stopPropagation || (() => { ev.propagationStopped = true; });
      let cur = this;
      while (cur) {
        const list = (cur._listeners && cur._listeners[ev.type]) || [];
        for (const fn of list) fn.call(cur, ev);
        if (ev.propagationStopped) break;
        cur = cur.parentNode;
      }
      if (!ev.propagationStopped && doc._listeners[ev.type]) {
        for (const fn of doc._listeners[ev.type]) fn.call(doc, ev);
      }
    },
    click() {
      this.dispatchEvent({ type: 'click', target: this });
    },
    focus() { doc.activeElement = this; }
  };
  return el;
}

const byId = new Map();
const doc = {
  activeElement: null,
  _listeners: {},
  body: null,
  createElement(tag) { return createElement(tag, this); },
  getElementById(id) { return byId.get(id) || null; },
  querySelectorAll(sel) {
    const out = [];
    collectElements(this.body, sel, out);
    return out;
  },
  addEventListener(type, fn) {
    if (!this._listeners[type]) this._listeners[type] = [];
    this._listeners[type].push(fn);
  },
  removeEventListener(type, fn) {
    if (!this._listeners[type]) return;
    this._listeners[type] = this._listeners[type].filter(f => f !== fn);
  },
  dispatchEvent(ev) {
    ev.target = ev.target || this.body;
    ev.preventDefault = ev.preventDefault || (() => { ev.defaultPrevented = true; });
    ev.stopPropagation = ev.stopPropagation || (() => { ev.propagationStopped = true; });
    const list = this._listeners[ev.type] || [];
    for (const fn of list) fn.call(this, ev);
  }
};
doc.body = createElement('body', doc);

function regEl(tag, id, attrs) {
  const el = createElement(tag, doc);
  if (id) { el.setAttribute('id', id); byId.set(id, el); }
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  }
  return el;
}

const termMount = regEl('div', 'termShellMount', { 'data-tc-shell-mount': '', 'data-shell-title': 'Shell' });
const idePanel = regEl('div', 'idePanel');
const ideMount = regEl('div', 'ideTermMount', { 'data-tc-shell-mount': '', 'data-shell-title': 'Space Shell' });
idePanel.appendChild(ideMount);
const outsideBtn = regEl('button', 'outsideTarget');
doc.body.appendChild(termMount);
doc.body.appendChild(idePanel);
doc.body.appendChild(outsideBtn);

const statusIds = ['aeonikHeaderCwd', 'aeonikStatusCwd', 'aeonikGitBranch', 'termStatusScope', 'termStatusDrive'];
statusIds.forEach(id => doc.body.appendChild(regEl('span', id)));

let ptyStartMode = 'ok';
let driveMode = 'off';
let statusCalls = 0;
const copiedTexts = [];

const sandbox = {
  console,
  setInterval: () => 0,
  clearInterval: () => {},
  setTimeout,
  clearTimeout,
  CustomEvent: function(name, init) { this.name = name; this.detail = init && init.detail; },
  EventSource: function() { return { addEventListener() {}, close() {} }; },
  localStorage: { getItem: () => 'aeonik' },
  navigator: { clipboard: { writeText: async (t) => { copiedTexts.push(t); } } },
  currentSpaceScope: 'user',
  currentSpaceOwner: 'default_user',
  myPeerId: 'peer_test',
  document: doc,
  window: {
    addEventListener: () => {},
    dispatchEvent: () => {},
    getSelection: () => ({ isCollapsed: true }),
    TinCanTheme: { get: () => 'dark', set: () => {}, toggle: () => 'light' },
  },
  fetch: async (url, opts) => {
    const u = String(url);
    if (u.startsWith('/api/space/ls')) {
      return { ok: true, status: 200, json: async () => ({ merkle_root: 'abcdef1234567890', files: [{ path: '/src/main.py', size_bytes: 42 }] }) };
    }
    if (u.startsWith('/api/drive/status')) {
      return { ok: true, status: 200, json: async () => ({ available: driveMode === 'on' }) };
    }
    if (u.startsWith('/api/drive/mirror')) {
      return { ok: true, status: 200, json: async () => ({ root: '/Users/tester/Drive', places: ['/src', '/assets'] }) };
    }
    if (u === '/api/mesh/state') {
      statusCalls++;
      return { ok: true, status: 200, json: async () => ({ room: 'tincan-room', peer_count: 3, peers: ['p1', 'p2'] }) };
    }
    if (u === '/api/terminal/pty/start') {
      if (ptyStartMode === 'fail') {
        return { ok: false, status: 500, json: async () => ({ status: 'error', error: 'PTY binary missing' }) };
      }
      return { ok: true, status: 200, json: async () => ({ ok: true, session_id: 'sess-1', app_id: 'claude' }) };
    }
    if (u === '/api/terminal/pty/stop' || u === '/api/terminal/pty/sync') {
      return { ok: true, status: 200, json: async () => ({ ok: true, synced_files: [] }) };
    }
    return { ok: true, status: 200, json: async () => ({ ok: true }) };
  }
};
sandbox.globalThis = sandbox;
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);

(async () => {
  const Shell = sandbox.window.TinCanShell;
  assert.ok(Shell && Shell.instances.length === 2, 'Expected both #termShellMount and #ideTermMount to auto-mount');

  // 1. Zero global id="..." attributes inside TinCanShell.mount() HTML
  assert.strictEqual(/\sid\s*=/i.test(termMount.innerHTML), false, 'TinCanShell.mount() HTML must contain zero global id="..." attributes');
  assert.strictEqual(/\sid\s*=/i.test(ideMount.innerHTML), false, 'Compact TinCanShell.mount() HTML must contain zero global id="..." attributes');

  // 2. Compact class applied on #ideTermMount / inside #idePanel, NOT on #termShellMount
  const termRoot = termMount.classList.contains('tcsh') ? termMount : termMount.querySelector('.tcsh');
  const ideRoot = ideMount.classList.contains('tcsh') ? ideMount : ideMount.querySelector('.tcsh');
  assert.ok(termRoot && ideRoot);
  assert.strictEqual(termRoot.classList.contains('tcsh--compact'), false);
  assert.strictEqual(ideRoot.classList.contains('tcsh--compact'), true);

  const inst = termMount.__tcShell;
  const root = termRoot;
  const bar = root.querySelector('.tcsh-bar');
  const askTab = bar.querySelector('[data-tab="ask"]');
  const agentsTab = bar.querySelector('[data-tab="agents"]');
  const syncBtn = bar.querySelector('[data-act="sync"]');
  const shellBtn = bar.querySelector('[data-act="shell"]');
  const stopBtn = bar.querySelector('[data-act="stop"]');
  const clearBtn = bar.querySelector('[data-act="clear"]');
  const welcome = root.querySelector('[data-role="welcome"]');
  const agentsView = root.querySelector('[data-role="agents"]');
  const palette = root.querySelector('[data-role="palette"]');
  const slashBtn = root.querySelector('[data-role="slashbtn"]');
  const hintEl = root.querySelector('[data-role="hint"]');
  const resetLink = root.querySelector('[data-role="resetlink"]');
  const input = root.querySelector('[data-role="input"]');
  const log = root.querySelector('[data-role="log"]');
  const pill = root.querySelector('[data-role="pill"]');

  assert.ok(askTab && askTab.textContent.includes('Ask & Run'));
  assert.ok(agentsTab && agentsTab.textContent.includes('Live Agents'));
  assert.strictEqual(bar.querySelectorAll('[data-tui]').length, 0, 'TUI cards must not clutter .tcsh-bar');

  // Contextual TUI buttons hidden initially
  assert.strictEqual(syncBtn.style.display, 'none');
  assert.strictEqual(shellBtn.style.display, 'none');
  assert.strictEqual(stopBtn.style.display, 'none');

  // Welcome 2x2 starter cards visible initially
  assert.notStrictEqual(welcome.style.display, 'none');
  ['create', 'files', 'agents', 'system'].forEach(key => {
    assert.ok(welcome.querySelector(`[data-starter="${key}"]`), `Missing starter card ${key}`);
  });
  ['Create Media', 'Work on Files', 'Launch a Coding Agent', 'System & Install'].forEach(label => {
    assert.ok(welcome.textContent.includes(label), `Missing starter label ${label}`);
  });

  // Clicking Create Media prefills /image and updates hint
  welcome.querySelector('[data-starter="create"]').click();
  assert.strictEqual(input.value, '/image ');
  assert.ok(hintEl.textContent.length > 0 && !hintEl.textContent.includes('Tip: Just type normally'));

  // Live prefix hint updates on typing & restores default when empty
  input.value = '/atlas ';
  input.dispatchEvent({ type: 'input', target: input });
  assert.ok(hintEl.textContent.toLowerCase().includes('atlas') || hintEl.textContent.toLowerCase().includes('world'));
  input.value = '';
  input.dispatchEvent({ type: 'input', target: input });
  assert.ok(hintEl.textContent.includes('Tip: Just type normally'));

  // Palette toggles on [ / ] Tools button, opens on '/', closes on Escape and outside click
  assert.strictEqual(palette.classList.contains('is-open'), false);
  slashBtn.click();
  assert.strictEqual(palette.classList.contains('is-open'), true);
  assert.strictEqual(slashBtn.getAttribute('aria-expanded'), 'true');
  ['Create', 'Files & Code', 'Live Agents', 'System'].forEach(grp => {
    assert.ok(palette.textContent.includes(grp), `Missing palette group ${grp}`);
  });

  // Escape closes palette when input has focus
  input.dispatchEvent({ type: 'keydown', key: 'Escape', target: input });
  assert.strictEqual(palette.classList.contains('is-open'), false);

  // Escape also closes palette when [ / ] Tools or root/document has focus (without focusing input)
  slashBtn.click();
  assert.strictEqual(palette.classList.contains('is-open'), true);
  root.dispatchEvent({ type: 'keydown', key: 'Escape', target: slashBtn });
  assert.strictEqual(palette.classList.contains('is-open'), false);

  slashBtn.click();
  assert.strictEqual(palette.classList.contains('is-open'), true);
  doc.dispatchEvent({ type: 'keydown', key: 'Escape', target: outsideBtn });
  assert.strictEqual(palette.classList.contains('is-open'), false);

  // Typing '/' opens palette; clicking outside closes palette
  input.value = '/';
  input.dispatchEvent({ type: 'input', target: input });
  assert.strictEqual(palette.classList.contains('is-open'), true);
  doc.dispatchEvent({ type: 'click', target: outsideBtn });
  assert.strictEqual(palette.classList.contains('is-open'), false);

  // Running exec('status') hides welcome, shows Back to starters, renders .tcsh-entry with Copy & Re-run
  input.value = '';
  await inst.exec('status');
  assert.strictEqual(welcome.style.display, 'none');
  assert.notStrictEqual(resetLink.style.display, 'none');
  const entries = log.querySelectorAll('.tcsh-entry');
  assert.strictEqual(entries.length, 1);
  const copyBtn = entries[0].querySelector('[data-act="copy"]');
  const rerunBtn = entries[0].querySelector('[data-act="rerun"]');
  assert.ok(copyBtn && copyBtn.textContent.includes('Copy'));
  assert.ok(rerunBtn && rerunBtn.textContent.includes('Re-run'));

  copyBtn.click();
  await Promise.resolve();
  assert.strictEqual(copiedTexts.length, 1);

  const beforeRerun = statusCalls;
  rerunBtn.click();
  await new Promise(r => setTimeout(r, 10));
  assert.ok(statusCalls > beforeRerun, 'Re-run button must re-execute the command');
  assert.strictEqual(log.querySelectorAll('.tcsh-entry').length, 2);

  // Clear restores welcome & hides Back to starters
  clearBtn.click();
  assert.notStrictEqual(welcome.style.display, 'none');
  assert.strictEqual(resetLink.style.display, 'none');
  assert.strictEqual(log.querySelectorAll('.tcsh-entry').length, 0);

  // note() hides welcome; Back to starters restores welcome
  inst.note('<div>Notice</div>');
  assert.strictEqual(welcome.style.display, 'none');
  assert.notStrictEqual(resetLink.style.display, 'none');
  resetLink.click();
  assert.notStrictEqual(welcome.style.display, 'none');

  // Live Agents tab has all 6 data-tui cards
  agentsTab.click();
  assert.notStrictEqual(agentsView.style.display, 'none');
  ['claude', 'opencode', 'codex', 'goose', 'dsx', 'bash'].forEach(tui => {
    assert.ok(agentsView.querySelector(`[data-tui="${tui}"]`), `Missing Live Agents card data-tui=${tui}`);
  });

  // TUI launch reveals Sync, Command Shell, Stop TUI
  await inst.openTui('claude');
  assert.strictEqual(root.classList.contains('is-tui'), true);
  assert.notStrictEqual(syncBtn.style.display, 'none');
  assert.notStrictEqual(shellBtn.style.display, 'none');
  assert.notStrictEqual(stopBtn.style.display, 'none');

  // Clicking Ask & Run tab / Command Shell puts TUI in background; exec() & clear() preserve 'TUI bg: claude'
  askTab.click();
  assert.strictEqual(root.classList.contains('is-tui'), false);
  assert.strictEqual(pill.textContent, 'TUI bg: claude');
  await inst.exec('status');
  assert.strictEqual(pill.textContent, 'TUI bg: claude', 'exec() must preserve background TUI pill');
  clearBtn.click();
  assert.strictEqual(pill.textContent, 'TUI bg: claude', 'clear() must preserve background TUI pill');
  await inst.stopTui();
  assert.strictEqual(pill.textContent, 'Ready');

  // Failed openTui() must still reveal Command Shell button so user is not trapped
  ptyStartMode = 'fail';
  let caughtErr = false;
  try {
    await inst.openTui('claude');
  } catch (e) {
    caughtErr = true;
  }
  assert.strictEqual(caughtErr, true);
  assert.notStrictEqual(shellBtn.style.display, 'none', 'Command Shell button must stay visible on openTui failure');
  shellBtn.click();
  assert.strictEqual(root.classList.contains('is-tui'), false);

  // refreshTerminalSpace() human-readable labels + technical title tooltips
  await sandbox.refreshTerminalSpace();
  assert.strictEqual(doc.getElementById('aeonikStatusCwd').textContent, 'My Space');
  assert.ok(doc.getElementById('aeonikStatusCwd').getAttribute('title').includes('~/space'));
  assert.strictEqual(doc.getElementById('aeonikGitBranch').textContent, '✓ Synced');
  assert.ok(doc.getElementById('aeonikGitBranch').getAttribute('title').includes('abcdef1234'));
  assert.strictEqual(doc.getElementById('termStatusScope').textContent, 'Personal');
  assert.strictEqual(doc.getElementById('termStatusScope').getAttribute('title'), 'user scope');
  assert.strictEqual(doc.getElementById('termStatusDrive').textContent, 'Drive: Off');

  driveMode = 'on';
  await sandbox.refreshTerminalSpace();
  assert.strictEqual(doc.getElementById('termStatusDrive').textContent, 'Drive: Connected (2 places)');
  assert.ok(doc.getElementById('termStatusDrive').getAttribute('title').includes('/Users/tester/Drive'));

  // Clean destroy() removes document and root keydown/click listeners safely
  const docKeyBefore = (doc._listeners.keydown || []).length;
  const docClickBefore = (doc._listeners.click || []).length;
  assert.ok((root._listeners.keydown || []).length >= 1);
  inst.destroy();
  assert.strictEqual((root._listeners.keydown || []).length, 0);
  assert.strictEqual((doc._listeners.keydown || []).length, docKeyBefore - 1);
  assert.strictEqual((doc._listeners.click || []).length, docClickBefore - 1);
  process.stdout.write('SHELL_UX_VM_OK');
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
    run = subprocess.run([node, "-e", harness], input=SHELL_JS, text=True, capture_output=True, check=False)
    assert run.returncode == 0, f"TinCanShell UX VM test failed:\nSTDOUT:{run.stdout}\nSTDERR:{run.stderr}"
    assert run.stdout.strip() == "SHELL_UX_VM_OK"


def test_win_terminal_tools_drawer_status_bar_and_window_chrome_sync() -> None:
    win_term = _extract_window_slice(MESH_OS_HTML_UI, "win-terminal")

    # Preserved core elements & titlebar
    assert 'id="aeonikHeaderClock"' in win_term
    assert 'id="aeonikHeaderCwd"' in win_term
    assert "/fono" in win_term
    assert 'id="termShellMount"' in win_term
    assert "data-tc-shell-mount" in win_term

    # Slim utility bar: Files + Tools ▾ (#termToolsBtn / #termToolsDrawer)
    assert "toggleWindow('win-agentspace')" in win_term
    assert ">Files</button>" in win_term
    assert 'id="termToolsBtn"' in win_term
    assert 'aria-controls="termToolsDrawer"' in win_term
    assert "Tools ▾" in win_term
    assert 'id="termToolsDrawer"' in win_term

    # #termToolsDrawer wraps #termHarnessBar (all 6 harness actions) and One-Click Install
    drawer_start = win_term.index('id="termToolsDrawer"')
    drawer_end = win_term.index('id="termShellMount"')
    drawer_html = win_term[drawer_start:drawer_end]
    assert 'id="termHarnessBar"' in drawer_html
    for harness_cmd in (
        "harness best",
        "harness inspect antigravity",
        "harness inspect claude-code",
        "harness inspect opencode",
        "harness inspect dsx",
        "harnesses",
    ):
        assert harness_cmd in drawer_html, f"Missing harness command {harness_cmd!r} in #termToolsDrawer"
    assert "One-Click Install" in drawer_html
    assert "openTerminalQuickStart()" in drawer_html

    # Drawer JS helpers exist in MESH_OS_HTML_UI
    assert "function toggleTermToolsDrawer" in MESH_OS_HTML_UI
    assert "function closeTermToolsDrawer" in MESH_OS_HTML_UI

    # Human-readable bottom status bar wraps cleanly on narrow widths and preserves all 4 IDs
    status_bar = win_term[win_term.index("<!-- Bottom status bar -->") :]
    assert "flex-wrap" in status_bar
    assert "gap-x-3 gap-y-1" in status_bar
    for elem_id, label in (
        ("aeonikStatusCwd", "My Space"),
        ("aeonikGitBranch", "✓ Synced"),
        ("termStatusScope", "Personal"),
        ("termStatusDrive", "Drive: Off"),
    ):
        assert f'id="{elem_id}"' in win_term
        assert label in win_term

    # window_chrome.py CELADON_HEAD scopes #termHarnessBar button:first-of-type
    # without forcing #win-terminal .tc-term-top button:first-of-type solid white
    assert "#win-terminal .tc-term-top button:first-of-type" not in CELADON_HEAD
    assert "#win-terminal .tc-term-top #termHarnessBar button:first-of-type" in CELADON_HEAD
    assert "#win-terminal .tc-term-tools-drawer" in CELADON_HEAD
    assert re.search(
        r"#win-terminal\s+\.tc-term-tools-drawer\.hidden\s*\{\s*display:\s*none\s*!important;\s*\}",
        CELADON_HEAD,
    )
    assert "/*TC_SHELL_JS*/" not in apply_shell_component(MESH_OS_HTML_UI)


def test_workstation_omni_trace_console_header_hint_and_initial_prompt() -> None:
    html = render_workstation_window_html()

    assert 'id="wsOmniTraceConsole"' in html
    assert "Activity &amp; Slash Trace" in html
    assert 'id="wsOpenFullTerminalBtn"' in html
    assert "Open Full Terminal ↗" in html
    assert "toggleWindow('win-terminal')" in html
    assert 'class="ws-omni-terminal-hint"' in html

    # Hint sits between header and #wsOmniTraceLog
    head_idx = html.index("Activity &amp; Slash Trace")
    hint_idx = html.index('class="ws-omni-terminal-hint"')
    log_idx = html.index('id="wsOmniTraceLog"')
    assert head_idx < hint_idx < log_idx

    # #wsOmniTraceLog initial text strictly remains "you@tincan:~/space$ "
    m_log = re.search(r'<pre id="wsOmniTraceLog"[^>]*>(.*?)</pre>', html, flags=re.DOTALL)
    assert m_log is not None
    assert m_log.group(1) == "you@tincan:~/space$ "

    # CSS rules + celadonize invariance
    assert ".ws-omni-term-btn" in html
    assert ".ws-omni-term-btn:focus-visible" in html
    assert celadonize_classes(html) == html
