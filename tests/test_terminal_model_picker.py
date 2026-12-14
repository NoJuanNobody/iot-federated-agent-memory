"""Black-box acceptance & regression tests for TinCan Terminal Model Picker (M3).

Covers:
1. Static DOM/CSS invariants for `#termTopModelSlot` and monochrome dark mode.
2. Node VM behavioral tests for `TinCanShell`:
   - `.tcsh-scroll` click-to-focus does NOT steal focus from `.tcsh-model-search`
     or `.tcsh-model-select` (while empty scroll click still focuses `.tcsh-input`).
   - `renderModelOptions()` + search filtering preserves `selectedModelId` even
     when temporarily filtered out, handles catalogs >400 models, and retries on
     transient `/api/harness/v1/models` HTTP errors.
   - Toolbar model picker (`modelWrap` / `modelBtn` / `modelPopover` / `tbModelSelect`):
     keyboard `ArrowDown`/`ArrowUp` browsing previews without closing popover or
     restarting an active TUI; explicit commit (`Enter`, option `click`, or
     programmatic `change`) commits, closes popover, and restarts an active
     foreground TUI (`normTuiApp` matching `'claude'` <-> `'claude-code'`).
   - Background TUI is NOT hijacked on toolbar change, and restarts on next
     `openTui()` when `tuiState.model` differs.
   - `onDocClick` ignores clicks inside slotted `#termTopModelSlot`, `onEscapeKey`
     restores focus contextually (`tuiState.term` in `is-tui`, else `modelBtn`),
     and `destroy()` cleans up slotted `modelWrap` safely without `.remove()`.
   - `localStorage` guard ignores stub non-model tokens (`'aeonik'`) and missing
     `setItem`.
   - `exec()` / `termInterpret` forwards `termChatModelAlias(selectedModelId)` to
     `/api/space/agent` and `/api/chat` (stripping `openrouter/`, keeping
     `nanogpt/`, preserving `opts.model` fallback when empty).
   - `tuiLaunchSeq` guard stops orphaned PTY sessions when superseded in flight.
3. Live headless Chromium E2E test against ephemeral `server.py` (`/terminal`):
   - Live Agents `.tcsh-model-search` retains focus while typing & filtering,
     and `.tcsh-model-select` remains focused and selectable.
   - Terminal toolbar `[data-role="modelbtn"]` -> `[data-role="modelpopover"]`
     works during `Ask & Run` chat (verifying `/api/chat` payload) AND during an
     active `bash` PTY TUI (`is-tui`, verifying `/api/terminal/pty/start` payload
     and no off-screen popover clipping).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterator

import pytest

WORKTREE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKTREE_DIR in sys.path:
    sys.path.remove(WORKTREE_DIR)
sys.path.insert(0, WORKTREE_DIR)

import server  # noqa: E402
from iot_federated_agent_memory.agent_space import AgentSpaceManager  # noqa: E402
from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI  # noqa: E402
from iot_federated_agent_memory.pty_sessions import PTYSessionManager  # noqa: E402
from iot_federated_agent_memory.shell_component import SHELL_CSS, SHELL_JS  # noqa: E402
from iot_federated_agent_memory.window_chrome import (  # noqa: E402
    CELADON_HEAD,
    legacy_palette_classes,
)

BANNED_EMERALD_HEXES = ("#10b981", "#34d399", "#030605", "#070b09", "#0d1310")


def _extract_window_slice(html: str, win_id: str) -> str:
    marker = f'<div id="{win_id}"'
    start = html.index(marker)
    nxt = html.find('<div id="win-', start + len(marker))
    return html[start : nxt if nxt != -1 else len(html)]


# ---------------------------------------------------------------------------
# 1. Static markup & CSS contract invariants
# ---------------------------------------------------------------------------


def test_terminal_toolbar_slot_and_monochrome_invariants() -> None:
    win_term = _extract_window_slice(MESH_OS_HTML_UI, "win-terminal")
    assert 'id="termTopModelSlot"' in win_term
    assert win_term.index('id="termTopModelSlot"') < win_term.index('id="termShellMount"')
    assert 'id="termTopTabsSlot"' in win_term

    for label, text in (("SHELL_CSS", SHELL_CSS), ("SHELL_JS", SHELL_JS), ("#win-terminal", win_term)):
        low = text.lower()
        for banned in BANNED_EMERALD_HEXES:
            assert banned not in low, f"{label} contains banned emerald hex {banned}"
        assert legacy_palette_classes(text) == [], f"{label} contains legacy Tailwind palette classes"

    celadon_low = CELADON_HEAD.lower()
    for banned in BANNED_EMERALD_HEXES:
        assert banned not in celadon_low, f"CELADON_HEAD contains banned emerald hex {banned}"
    assert "#win-terminal .tc-term-top button:first-of-type" not in CELADON_HEAD
    assert "#win-terminal .tc-term-top #termHarnessBar button:first-of-type" in CELADON_HEAD
    assert re.search(
        r"#win-terminal\s+\.tc-term-tools-drawer\.hidden\s*\{\s*display:\s*none\s*!important;\s*\}",
        CELADON_HEAD,
    )

    node = shutil.which("node")
    assert node is not None, "Node.js is required to syntax-check SHELL_JS"
    chk = subprocess.run([node, "--check", "-"], input=SHELL_JS, text=True, capture_output=True, check=False)
    assert chk.returncode == 0, f"SHELL_JS syntax error: {chk.stderr}"


# ---------------------------------------------------------------------------
# 2. Node VM unit & integration tests
# ---------------------------------------------------------------------------


_NODE_VM_PREAMBLE = r"""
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
    const tn = { nodeType: 3, textContent: text, parentNode: parent.node || null };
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
  const tagName = String(tag || 'div').toLowerCase();
  const el = {
    nodeType: 1,
    tagName,
    id: '',
    _value: '',
    scrollTop: 0,
    scrollHeight: 200,
    clientHeight: 200,
    clientWidth: 800,
    parentNode: null,
    children: [],
    _attrs: {},
    _rawInnerHtml: '',
    _textOverride: null,
    _listeners: {},
    style: {},
    _rect: { left: 20, top: 20, right: 160, bottom: 48, width: 140, height: 28 },
    getBoundingClientRect() { return Object.assign({}, this._rect); },
    classList: {
      _set: new Set(),
      _syncToAttr() { el._attrs.class = Array.from(this._set).join(' '); },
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
    get options() {
      return this.children.filter(c => c.nodeType === 1 && c.tagName === 'option');
    },
    get value() {
      if (this.tagName === 'select') {
        const opts = this.options;
        if (!opts.length) return '';
        const found = opts.find(o => o.getAttribute('value') === this._value && o.getAttribute('disabled') === null);
        if (found) return this._value;
        const firstEnabled = opts.find(o => o.getAttribute('disabled') === null);
        return firstEnabled ? (firstEnabled.getAttribute('value') || '') : '';
      }
      return this._value;
    },
    set value(v) {
      const str = String(v == null ? '' : v);
      if (this.tagName === 'select') {
        const hasMatch = this.options.some(o => o.getAttribute('value') === str && o.getAttribute('disabled') === null);
        this._value = hasMatch ? str : '';
      } else {
        this._value = str;
      }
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
      if (this.tagName === 'select') {
        const first = this.options.find(o => o.getAttribute('disabled') === null);
        this._value = first ? (first.getAttribute('value') || '') : '';
      }
    },
    setAttribute(k, v) {
      const str = String(v);
      this._attrs[k] = str;
      if (k === 'id') this.id = str;
      if (k === 'class') this.className = str;
      if (k === 'value') this._value = str;
      if (k === 'style') {
        str.split(';').forEach(pair => {
          const idx = pair.indexOf(':');
          if (idx > 0) this.style[pair.slice(0, idx).trim()] = pair.slice(idx + 1).trim();
        });
      }
    },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; },
    appendChild(child) {
      if (!child) return child;
      if (child.parentNode && child.parentNode !== this && Array.isArray(child.parentNode.children)) {
        child.parentNode.children = child.parentNode.children.filter(c => c !== child);
      }
      child.parentNode = this;
      this._textOverride = null;
      this.children.push(child);
      return child;
    },
    removeChild(child) {
      this.children = this.children.filter(c => c !== child);
      if (child) child.parentNode = null;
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
    click() { this.dispatchEvent({ type: 'click', target: this }); },
    focus() { doc.activeElement = this; }
  };
  return el;
}

function createMockDoc() {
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
    },
    regEl(tag, id, attrs) {
      const el = createElement(tag, this);
      if (id) { el.setAttribute('id', id); byId.set(id, el); }
      if (attrs) {
        for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
      }
      return el;
    }
  };
  doc.body = createElement('body', doc);
  return doc;
}
"""


def _run_node_vm(test_body: str, marker: str) -> None:
    node = shutil.which("node")
    assert node is not None, "Node.js is required to test TinCanShell"
    script = _NODE_VM_PREAMBLE + "\n" + test_body
    proc = subprocess.run(
        [node, "-e", script],
        input=SHELL_JS,
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert proc.returncode == 0, (
        f"Node VM test ({marker}) failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    assert proc.stdout.strip() == marker, f"Unexpected stdout: {proc.stdout!r}"


def test_node_vm_scroll_focus_search_filter_and_localstorage_guard() -> None:
    body = r"""
const doc = createMockDoc();
const termMount = doc.regEl('div', 'termShellMount', {
  'data-tc-shell-mount': '',
  'data-shell-seamless': '1',
  'data-shell-title': 'Shell'
});
const topTabsSlot = doc.regEl('div', 'termTopTabsSlot');
const topModelSlot = doc.regEl('div', 'termTopModelSlot');
const topTuiSlot = doc.regEl('div', 'termTopTuiSlot');
const topRightSlot = doc.regEl('div', 'termTopRightSlot');
const idePanel = doc.regEl('div', 'idePanel');
idePanel.clientHeight = 210;
const ideMount = doc.regEl('div', 'ideTermMount', { 'data-tc-shell-mount': '', 'data-shell-title': 'Space Shell' });
idePanel.appendChild(ideMount);
const outsideBtn = doc.regEl('button', 'outsideTarget');
[topTabsSlot, topModelSlot, topTuiSlot, topRightSlot, termMount, idePanel, outsideBtn].forEach(n => doc.body.appendChild(n));

// Build 1,065 deterministic models (mix of NanoGPT & OpenRouter)
const models = [];
for (let i = 0; i < 600; i++) {
  models.push({ id: `nanogpt/model-${i}`, name: `NanoGPT Model ${i}`, owned_by: 'nanogpt' });
}
for (let i = 0; i < 465; i++) {
  models.push({ id: `openrouter/org/or-model-${i}`, name: `OpenRouter Model ${i}`, owned_by: 'openrouter' });
}
models[520] = { id: 'nanogpt/TEE/deepseek-v4.1-flash', name: 'NanoGPT TEE DeepSeek V4.1', owned_by: 'nanogpt' };
models[800] = { id: 'openrouter/anthropic/claude-sonnet-4', name: 'Claude Sonnet 4', owned_by: 'openrouter' };

let modelsCallCount = 0;
let modelsShouldFailOnce = true;

// Stub localStorage with non-model token 'aeonik' and NO setItem (mirrors existing UX test stub)
const sandbox = {
  console,
  setInterval: () => 0,
  clearInterval: () => {},
  setTimeout,
  clearTimeout,
  CustomEvent: function(name, init) { this.name = name; this.detail = init && init.detail; },
  EventSource: function() { return { addEventListener() {}, close() {} }; },
  localStorage: { getItem: () => 'aeonik' },
  currentSpaceScope: 'user',
  currentSpaceOwner: 'tester',
  myPeerId: 'peer_test',
  document: doc,
  window: {
    innerWidth: 1280,
    innerHeight: 800,
    addEventListener: () => {},
    dispatchEvent: () => {},
    getSelection: () => ({ isCollapsed: true }),
    TinCanTheme: { get: () => 'dark', set: () => {}, toggle: () => 'light' },
  },
  fetch: async (url) => {
    const u = String(url);
    if (u === '/api/harness/v1/models') {
      modelsCallCount++;
      if (modelsShouldFailOnce) {
        modelsShouldFailOnce = false;
        return { ok: false, status: 503, json: async () => ({ error: 'loading' }) };
      }
      return { ok: true, status: 200, json: async () => ({ object: 'list', data: models }) };
    }
    return { ok: true, status: 200, json: async () => ({ ok: true }) };
  }
};
sandbox.globalThis = sandbox;
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);

(async () => {
  const inst = termMount.__tcShell;
  const ideInst = ideMount.__tcShell;
  await new Promise(r => setTimeout(r, 20));

  const termRoot = termMount.classList.contains('tcsh') ? termMount : termMount.querySelector('.tcsh');
  const scroll = termRoot.querySelector('[data-role="scroll"]');
  const input = termRoot.querySelector('[data-role="input"]');
  const modelSearch = termRoot.querySelector('[data-role="modelsearch"]');
  const modelSelect = termRoot.querySelector('[data-role="modelselect"]');
  const modelWrap = topModelSlot.querySelector('[data-role="modelwrap"]');
  const modelBtn = topModelSlot.querySelector('[data-role="modelbtn"]');
  const modelPopover = topModelSlot.querySelector('[data-role="modelpopover"]');
  const tbModelSearch = topModelSlot.querySelector('[data-role="tbmodelsearch"]');
  const tbModelSelect = topModelSlot.querySelector('[data-role="tbmodelselect"]');
  const modelCount = topModelSlot.querySelector('[data-role="modelcount"]');

  assert.ok(modelWrap && modelBtn && modelPopover && tbModelSearch && tbModelSelect, 'Slotted toolbar model picker must exist in #termTopModelSlot');
  assert.strictEqual(/\sid\s*=/i.test(termMount.innerHTML), false, 'TinCanShell.mount() HTML must contain zero global id="..." attributes');
  assert.strictEqual(/\sid\s*=/i.test(topModelSlot.innerHTML), false, 'Slotted modelWrap must contain zero global id="..." attributes');

  // Compact mount (#ideTermMount) keeps modelWrap inside its .tcsh-bar
  const ideRoot = ideMount.classList.contains('tcsh') ? ideMount : ideMount.querySelector('.tcsh');
  assert.ok(ideRoot.querySelector('.tcsh-bar [data-role="modelwrap"]'), 'Non-seamless mount keeps modelWrap in .tcsh-bar');

  // localStorage guard: 'aeonik' must NOT be treated as selectedModelId
  assert.strictEqual(modelSelect.value, '');
  assert.ok(modelBtn.textContent.includes('Default'), `Expected Default button label, got ${modelBtn.textContent}`);

  // Transient 503 on initial mount must have reset modelsLoaded = false so retry succeeds
  inst.switchTab('agents');
  await new Promise(r => setTimeout(r, 20));
  assert.ok(modelsCallCount >= 2, 'Should retry /api/harness/v1/models after transient !r.ok');
  assert.ok(modelCount.textContent.includes('1,065') || modelCount.textContent.includes('1065'), `Expected 1,065 count, got ${modelCount.textContent}`);

  // .tcsh-scroll click-to-focus must NOT steal focus from .tcsh-model-search or .tcsh-model-select
  modelSearch.focus();
  modelSearch.click();
  assert.strictEqual(doc.activeElement, modelSearch, 'Clicking .tcsh-model-search must not steal focus to .tcsh-input');

  // keydown inside modelSearch / tbModelSearch stops propagation
  let rootSawSearchKey = false;
  termRoot.addEventListener('keydown', () => { rootSawSearchKey = true; });
  modelSearch.dispatchEvent({ type: 'keydown', key: 'a', target: modelSearch });
  assert.strictEqual(rootSawSearchKey, false, 'modelSearch keydown must stopPropagation');

  modelSelect.focus();
  modelSelect.click();
  assert.strictEqual(doc.activeElement, modelSelect, 'Clicking .tcsh-model-select must not steal focus to .tcsh-input');

  // Clicking empty scroll on Ask & Run still focuses .tcsh-input
  inst.switchTab('ask');
  scroll.click();
  assert.strictEqual(doc.activeElement, input, 'Clicking empty .tcsh-scroll in Ask & Run should still focus .tcsh-input');

  // 1. Unfiltered 1,065-model completeness: both selects must expose all 1,065 models + Default without searching first
  inst.switchTab('agents');
  assert.strictEqual(modelSelect.options.length, 1066, `Expected 1,066 options in modelSelect, got ${modelSelect.options.length}`);
  assert.strictEqual(tbModelSelect.options.length, 1066, `Expected 1,066 options in tbModelSelect, got ${tbModelSelect.options.length}`);

  // Directly select index 520 (NanoGPT) and index 800 (OpenRouter) WITHOUT typing a search query first
  modelSelect.value = 'nanogpt/TEE/deepseek-v4.1-flash';
  modelSelect.dispatchEvent({ type: 'change', target: modelSelect });
  assert.strictEqual(tbModelSelect.value, 'nanogpt/TEE/deepseek-v4.1-flash', 'Index 520 NanoGPT model must be directly selectable unfiltered');

  modelSelect.value = 'openrouter/anthropic/claude-sonnet-4';
  modelSelect.dispatchEvent({ type: 'change', target: modelSelect });
  assert.strictEqual(tbModelSelect.value, 'openrouter/anthropic/claude-sonnet-4', 'Index 800 OpenRouter model must be directly selectable unfiltered');
  assert.ok(modelBtn.textContent.includes('claude-sonnet-4'), `Toolbar button should reflect selected model, got ${modelBtn.textContent}`);

  // Filter temporarily excludes claude-sonnet-4
  modelSearch.value = 'deepseek-v4.1-flash';
  modelSearch.dispatchEvent({ type: 'input', target: modelSearch });
  assert.strictEqual(modelSelect.options.some(o => o.getAttribute('value') === 'nanogpt/TEE/deepseek-v4.1-flash'), true);

  // Clearing filter restores selectedModelId seamlessly
  modelSearch.value = '';
  modelSearch.dispatchEvent({ type: 'input', target: modelSearch });
  assert.strictEqual(modelSelect.value, 'openrouter/anthropic/claude-sonnet-4', 'Clearing filter must restore selectedModelId');
  assert.strictEqual(tbModelSelect.value, 'openrouter/anthropic/claude-sonnet-4', 'Toolbar select must retain selectedModelId');

  // Provider pill filtering
  const ngPill = termRoot.querySelector('[data-mprov="nanogpt"]');
  ngPill.click();
  assert.strictEqual(modelSelect.options.some(o => (o.getAttribute('value') || '').startsWith('openrouter/') && o.getAttribute('value') !== 'openrouter/anthropic/claude-sonnet-4'), false);

  // Compact popover clamping check
  const ideModelBtn = ideRoot.querySelector('[data-role="modelbtn"]');
  const idePopover = ideRoot.querySelector('[data-role="modelpopover"]');
  ideModelBtn.click();
  assert.strictEqual(idePopover.classList.contains('is-open'), true);
  assert.ok(idePopover.style.maxHeight && idePopover.style.maxHeight.endsWith('px'), 'Compact popover should clamp maxHeight');

  process.stdout.write('VM_FOCUS_FILTER_OK');
})().catch((err) => { console.error(err); process.exit(1); });
"""
    _run_node_vm(body, "VM_FOCUS_FILTER_OK")


def test_node_vm_toolbar_nav_tui_restart_chat_alias_and_cleanup() -> None:
    body = r"""
const doc = createMockDoc();
const termMount = doc.regEl('div', 'termShellMount', {
  'data-tc-shell-mount': '',
  'data-shell-seamless': '1',
  'data-shell-title': 'Shell'
});
const topTabsSlot = doc.regEl('div', 'termTopTabsSlot');
const topModelSlot = doc.regEl('div', 'termTopModelSlot');
const topTuiSlot = doc.regEl('div', 'termTopTuiSlot');
const topRightSlot = doc.regEl('div', 'termTopRightSlot');
const outsideBtn = doc.regEl('button', 'outsideTarget');
[topTabsSlot, topModelSlot, topTuiSlot, topRightSlot, termMount, outsideBtn].forEach(n => doc.body.appendChild(n));

// Deliberately omit .remove() on elements to verify safe removeChild cleanup in destroy()
assert.strictEqual(typeof topModelSlot.remove, 'undefined');

const stored = {};
const models = [
  { id: 'nanogpt/TEE/deepseek-v4.1-flash', name: 'NanoGPT TEE DeepSeek V4.1', owned_by: 'nanogpt' },
  { id: 'nanogpt/TEE/gemma-4-26b-a4b-uncensored', name: 'NanoGPT TEE Gemma 4', owned_by: 'nanogpt' },
  { id: 'openrouter/anthropic/claude-sonnet-4', name: 'Claude Sonnet 4', owned_by: 'openrouter' },
];

const chatCalls = [];
const agentCalls = [];
const ptyStarts = [];
const ptyStops = [];
let startCounter = 0;
let holdFirstStart = false;
let resolveFirstStart = null;
let termFocusCount = 0;

const sandbox = {
  console,
  setInterval: () => 0,
  clearInterval: () => {},
  setTimeout,
  clearTimeout,
  CustomEvent: function(name, init) { this.name = name; this.detail = init && init.detail; },
  EventSource: function() { return { addEventListener() {}, close() {} }; },
  localStorage: {
    getItem: (k) => stored[k] || '',
    setItem: (k, v) => { stored[k] = String(v); },
  },
  currentSpaceScope: 'user',
  currentSpaceOwner: 'tester',
  myPeerId: 'peer_test',
  document: doc,
  window: {
    innerWidth: 1280,
    innerHeight: 800,
    addEventListener: () => {},
    dispatchEvent: () => {},
    getSelection: () => ({ isCollapsed: true }),
    TinCanTheme: { get: () => 'dark', set: () => {}, toggle: () => 'light' },
    Terminal: function() {
      return {
        cols: 100, rows: 30,
        loadAddon() {}, open() {}, writeln() {}, write() {},
        onData() {}, onResize() {}, dispose() {},
        focus() { termFocusCount++; doc.activeElement = { isXterm: true }; }
      };
    }
  },
  fetch: async (url, opts) => {
    const u = String(url);
    const body = opts && opts.body ? JSON.parse(opts.body) : {};
    if (u === '/api/harness/v1/models') {
      return { ok: true, status: 200, json: async () => ({ object: 'list', data: models }) };
    }
    if (u === '/api/chat') {
      chatCalls.push(body);
      return { ok: true, status: 200, json: async () => ({ choices: [{ message: { content: 'chat ok' } }] }) };
    }
    if (u === '/api/space/agent') {
      agentCalls.push(body);
      return { ok: true, status: 200, json: async () => ({ reply: 'agent ok', files_mutated: [] }) };
    }
    if (u === '/api/terminal/pty/start') {
      startCounter++;
      const sid = 'sess-' + startCounter;
      ptyStarts.push(Object.assign({ sid }, body));
      if (holdFirstStart && startCounter === 1) {
        await new Promise((res) => { resolveFirstStart = res; });
      }
      const appId = body.harness === 'claude' ? 'claude-code' : body.harness;
      return { ok: true, status: 200, json: async () => ({ ok: true, session_id: sid, app_id: appId }) };
    }
    if (u === '/api/terminal/pty/stop') {
      ptyStops.push(body.session_id);
      return { ok: true, status: 200, json: async () => ({ ok: true, synced_files: [] }) };
    }
    if (u === '/api/terminal/pty/sync') {
      return { ok: true, status: 200, json: async () => ({ ok: true, synced_files: [] }) };
    }
    return { ok: true, status: 200, json: async () => ({ ok: true }) };
  }
};
sandbox.globalThis = sandbox;
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);

(async () => {
  const inst = termMount.__tcShell;
  await new Promise(r => setTimeout(r, 20));

  const termRoot = termMount.classList.contains('tcsh') ? termMount : termMount.querySelector('.tcsh');
  const modelWrap = topModelSlot.querySelector('[data-role="modelwrap"]');
  const modelBtn = topModelSlot.querySelector('[data-role="modelbtn"]');
  const modelPopover = topModelSlot.querySelector('[data-role="modelpopover"]');
  const tbModelSearch = topModelSlot.querySelector('[data-role="tbmodelsearch"]');
  const tbModelSelect = topModelSlot.querySelector('[data-role="tbmodelselect"]');
  const modelReset = topModelSlot.querySelector('[data-role="modelreset"]');

  // 1. Default opts.model fallback preserved when selectedModelId is empty
  await sandbox.window.TinCanShell.run('ask hello world', { model: 'custom/fallback-model' });
  assert.strictEqual(chatCalls[chatCalls.length - 1].model, 'custom/fallback-model');

  // 2. Select OpenRouter model via toolbar popover -> strips openrouter/ for /api/chat and /api/space/agent
  modelBtn.click();
  assert.strictEqual(modelPopover.classList.contains('is-open'), true);
  assert.strictEqual(doc.activeElement, tbModelSearch);

  // Clicking inside slotted modelWrap (even outside termRoot) must NOT close popover
  tbModelSearch.click();
  assert.strictEqual(modelPopover.classList.contains('is-open'), true);

  // Programmatic selectOption commit
  tbModelSelect.value = 'openrouter/anthropic/claude-sonnet-4';
  tbModelSelect.dispatchEvent({ type: 'change', target: tbModelSelect });
  assert.strictEqual(modelPopover.classList.contains('is-open'), false, 'Explicit commit closes popover');
  assert.strictEqual(stored['tincan_terminal_model'], 'openrouter/anthropic/claude-sonnet-4');

  await inst.exec('ask summarize this');
  assert.strictEqual(chatCalls[chatCalls.length - 1].model, 'anthropic/claude-sonnet-4', 'openrouter/ prefix must be stripped for /api/chat');
  await inst.exec('agent build a helper script');
  assert.strictEqual(agentCalls[agentCalls.length - 1].model, 'anthropic/claude-sonnet-4', 'openrouter/ prefix must be stripped for /api/space/agent');

  // 3. Switch to NanoGPT model -> preserves nanogpt/ prefix in chat & agent, sends full ID to pty/start
  modelBtn.click();
  tbModelSelect.value = 'nanogpt/TEE/deepseek-v4.1-flash';
  tbModelSelect.dispatchEvent({ type: 'change', target: tbModelSelect });
  await inst.exec('ask ping');
  assert.strictEqual(chatCalls[chatCalls.length - 1].model, 'nanogpt/TEE/deepseek-v4.1-flash');

  // 4. Launch claude TUI (server returns app_id: 'claude-code'); normTuiApp must match 'claude' <-> 'claude-code'
  await inst.openTui('claude');
  assert.strictEqual(termRoot.classList.contains('is-tui'), true);
  const startsAfterClaude = ptyStarts.length;
  assert.strictEqual(ptyStarts[startsAfterClaude - 1].model, 'nanogpt/TEE/deepseek-v4.1-flash');
  // Calling openTui('claude') again with same model must resume, NOT restart
  await inst.openTui('claude');
  assert.strictEqual(ptyStarts.length, startsAfterClaude, 'normTuiApp must match claude <-> claude-code and resume');

  // 5. While in active TUI: ArrowDown browsing must NOT close popover or restart TUI
  modelBtn.click();
  assert.strictEqual(modelPopover.classList.contains('is-open'), true);
  tbModelSelect.dispatchEvent({ type: 'keydown', key: 'ArrowDown', target: tbModelSelect });
  tbModelSelect.value = 'nanogpt/TEE/gemma-4-26b-a4b-uncensored';
  tbModelSelect.dispatchEvent({ type: 'change', target: tbModelSelect });
  assert.strictEqual(modelPopover.classList.contains('is-open'), true, 'Arrow browsing must keep popover open');
  assert.strictEqual(ptyStarts.length, startsAfterClaude, 'Arrow browsing must NOT restart active TUI');

  // Explicit Enter commit closes popover AND restarts foreground TUI with new model
  tbModelSelect.dispatchEvent({ type: 'keydown', key: 'Enter', target: tbModelSelect });
  await new Promise(r => setTimeout(r, 25));
  assert.strictEqual(modelPopover.classList.contains('is-open'), false, 'Enter commit closes popover');
  assert.strictEqual(ptyStarts.length, startsAfterClaude + 1, 'Enter commit restarts active foreground TUI');
  assert.strictEqual(ptyStarts[ptyStarts.length - 1].model, 'nanogpt/TEE/gemma-4-26b-a4b-uncensored');

  // 6. Scrollbar/padding click (target === tbModelSelect) must keep popover open & NOT restart TUI;
  //    option click (mousedown -> change -> click) commits with at most 1 PTY restart (zero double-commit)
  modelBtn.click();
  const startsBeforeScrollbar = ptyStarts.length;
  tbModelSelect.dispatchEvent({ type: 'click', target: tbModelSelect });
  assert.strictEqual(modelPopover.classList.contains('is-open'), true, 'Direct click on tbModelSelect scrollbar/padding must keep popover open');
  assert.strictEqual(ptyStarts.length, startsBeforeScrollbar, 'Direct click on tbModelSelect must NOT restart active TUI');

  const orOpt = tbModelSelect.options.find(o => o.getAttribute('value') === 'openrouter/anthropic/claude-sonnet-4');
  assert.ok(orOpt);
  orOpt.dispatchEvent({ type: 'mousedown', target: orOpt });
  tbModelSelect.value = 'openrouter/anthropic/claude-sonnet-4';
  tbModelSelect.dispatchEvent({ type: 'change', target: tbModelSelect });
  orOpt.dispatchEvent({ type: 'click', target: orOpt });
  await new Promise(r => setTimeout(r, 25));
  assert.strictEqual(modelPopover.classList.contains('is-open'), false, 'Option click closes popover');
  assert.strictEqual(ptyStarts.length, startsBeforeScrollbar + 1, 'Option click sequence must trigger at most 1 PTY restart');
  assert.strictEqual(ptyStarts[ptyStarts.length - 1].model, 'openrouter/anthropic/claude-sonnet-4');

  // 7. Escape inside is-tui closes popover and restores focus to tuiState.term
  modelBtn.click();
  const focusBeforeEsc = termFocusCount;
  doc.dispatchEvent({ type: 'keydown', key: 'Escape', target: tbModelSearch });
  assert.strictEqual(modelPopover.classList.contains('is-open'), false);
  assert.ok(termFocusCount > focusBeforeEsc, 'Escape in is-tui must restore focus to tuiState.term');

  // 8. Background TUI: switching to Ask & Run puts TUI in background; changing model does NOT yank to TUI
  inst.switchTab('ask');
  assert.strictEqual(termRoot.classList.contains('is-tui'), false);
  const startsBeforeBgChange = ptyStarts.length;
  modelBtn.click();
  modelReset.click();
  await new Promise(r => setTimeout(r, 20));
  assert.strictEqual(termRoot.classList.contains('is-tui'), false, 'Changing model while TUI is backgrounded must stay in Ask & Run');
  assert.strictEqual(ptyStarts.length, startsBeforeBgChange);

  // Resuming openTui('claude') after model changed in background detects mismatch & restarts with new model
  await inst.openTui('claude');
  assert.strictEqual(ptyStarts.length, startsBeforeBgChange + 1);
  assert.strictEqual(ptyStarts[ptyStarts.length - 1].model, null);

  // Escape when NOT in is-tui restores focus to modelBtn
  await inst.stopTui();
  modelBtn.click();
  doc.dispatchEvent({ type: 'keydown', key: 'Escape', target: doc.body });
  assert.strictEqual(modelPopover.classList.contains('is-open'), false);
  assert.strictEqual(doc.activeElement, modelBtn, 'Escape outside is-tui must restore focus to modelBtn');

  // Outside click closes popover
  modelBtn.click();
  doc.dispatchEvent({ type: 'click', target: outsideBtn });
  assert.strictEqual(modelPopover.classList.contains('is-open'), false);

  // 9. Async tuiLaunchSeq guard: superseded in-flight openTui stops orphaned session
  startCounter = 0;
  holdFirstStart = true;
  const p1 = inst.openTui('claude');
  await new Promise(r => setTimeout(r, 10));
  const p2 = inst.openTui('bash');
  resolveFirstStart();
  await Promise.allSettled([p1, p2]);
  assert.ok(ptyStops.includes('sess-1'), 'Orphaned superseded session must be stopped');

  // 9b. In-flight PTY launch model switch (tuiPendingLaunch): switching model in toolbar while
  //     openTui('bash') is still awaiting /api/terminal/pty/start restarts with the new model & stops stale sess-1
  await inst.stopTui();
  ptyStops.length = 0;
  const startsBeforeInFlight = ptyStarts.length;
  modelBtn.click();
  tbModelSelect.value = 'nanogpt/TEE/deepseek-v4.1-flash';
  tbModelSelect.dispatchEvent({ type: 'change', target: tbModelSelect });

  startCounter = 0;
  holdFirstStart = true;
  const pInFlight = inst.openTui('bash');
  await new Promise(r => setTimeout(r, 10));
  modelBtn.click();
  tbModelSelect.value = 'nanogpt/TEE/gemma-4-26b-a4b-uncensored';
  tbModelSelect.dispatchEvent({ type: 'change', target: tbModelSelect });
  resolveFirstStart();
  await Promise.allSettled([pInFlight]);
  await new Promise(r => setTimeout(r, 25));
  assert.ok(ptyStops.includes('sess-1'), 'In-flight model switch must stop superseded stale session');
  assert.strictEqual(ptyStarts.length, startsBeforeInFlight + 2, 'In-flight model switch must trigger restart with newly selected model');
  assert.strictEqual(ptyStarts[ptyStarts.length - 1].model, 'nanogpt/TEE/gemma-4-26b-a4b-uncensored');

  // 10. destroy() removes slotted modelWrap safely via parentNode.removeChild and clears listeners
  const docClickBefore = (doc._listeners.click || []).length;
  const docKeyBefore = (doc._listeners.keydown || []).length;
  inst.destroy();
  assert.strictEqual(topModelSlot.children.length, 0, 'destroy() must remove slotted modelWrap from #termTopModelSlot');
  assert.strictEqual((doc._listeners.click || []).length, docClickBefore - 1);
  assert.strictEqual((doc._listeners.keydown || []).length, docKeyBefore - 1);

  process.stdout.write('VM_TOOLBAR_SYNC_OK');
})().catch((err) => { console.error(err); process.exit(1); });
"""
    _run_node_vm(body, "VM_TOOLBAR_SYNC_OK")


# ---------------------------------------------------------------------------
# 3. Live headless Chromium E2E test against ephemeral server.py
# ---------------------------------------------------------------------------


def _find_cached_chromium_executable() -> str | None:
    cache_roots = [
        Path.home() / "Library" / "Caches" / "ms-playwright",
        Path.home() / ".cache" / "ms-playwright",
    ]
    for root in cache_roots:
        if not root.is_dir():
            continue
        for pattern in (
            "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
            "chromium_headless_shell-*/chrome-linux/headless_shell",
            "chromium-*/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
            "chromium-*/chrome-mac/Chromium.app/Contents/MacOS/Chromium",
            "chromium-*/chrome-linux/chrome",
        ):
            matches = sorted(root.glob(pattern), reverse=True)
            for match in matches:
                if match.is_file() and os.access(match, os.X_OK):
                    return str(match)
    return None


def _discover_node_playwright() -> tuple[str | None, str | None]:
    node_bin = shutil.which("node")
    if not node_bin:
        return None, None
    candidates: list[str] = []
    for env_key in ("TINCAN_PLAYWRIGHT_NODE_PATH", "NODE_PATH"):
        raw = os.environ.get(env_key, "").strip()
        if raw:
            candidates.extend(p for p in raw.split(os.pathsep) if p)
    cli_nm = Path.home() / ".local" / "lib" / "node_modules" / "@playwright" / "cli" / "node_modules"
    if cli_nm.is_dir():
        candidates.append(str(cli_nm))
    npx_root = Path.home() / ".npm" / "_npx"
    if npx_root.is_dir():
        for nm in sorted(npx_root.glob("*/node_modules")):
            if str(nm) not in candidates:
                candidates.append(str(nm))
    candidates.append("")
    seen: set[str] = set()
    for cand in candidates:
        if cand in seen:
            continue
        seen.add(cand)
        if cand and not Path(cand).exists():
            continue
        env = os.environ.copy()
        if cand:
            env["NODE_PATH"] = cand
        try:
            proc = subprocess.run(
                [node_bin, "-e", "require.resolve('playwright')"],
                env=env,
                capture_output=True,
                text=True,
                timeout=8,
            )
            if proc.returncode == 0:
                return node_bin, cand
        except Exception:
            continue
    return node_bin, None


_NODE_BIN, _PW_NODE_PATH = _discover_node_playwright()
_CACHED_CHROMIUM_EXE = _find_cached_chromium_executable()
_BROWSER_AVAILABLE = bool(_NODE_BIN and _PW_NODE_PATH is not None)


@pytest.fixture()
def live_terminal_server(tmp_path, monkeypatch) -> Iterator[str]:
    sm = AgentSpaceManager(base_dir=str(tmp_path / "spaces"))
    pty_mgr = PTYSessionManager()
    monkeypatch.setattr(server, "_space_manager", sm)
    monkeypatch.setattr(server, "_pty_manager", pty_mgr)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.MeshGatewayHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address
    try:
        yield f"http://{host}:{port}"
    finally:
        httpd.shutdown()
        httpd.server_close()


_E2E_NODE_SCRIPT = r"""
const { chromium } = require('playwright');
const assert = require('assert');
const payload = JSON.parse(process.env.TINCAN_E2E_PAYLOAD || '{}');

(async () => {
  const launchOpts = {
    headless: true,
    args: ['--disable-gpu-sandbox', '--no-sandbox'],
  };
  if (payload.executablePath) launchOpts.executablePath = payload.executablePath;

  const browser = await chromium.launch(launchOpts);
  const consoleErrors = [];
  const pageErrors = [];
  const chatBodies = [];
  const ptyStartBodies = [];

  // Deterministic 1,065-model catalog (includes models past index 400)
  const catalog = [];
  for (let i = 0; i < 600; i++) {
    catalog.push({ id: `nanogpt/model-${i}`, name: `NanoGPT Model ${i}`, owned_by: 'nanogpt' });
  }
  for (let i = 0; i < 465; i++) {
    catalog.push({ id: `openrouter/org/or-model-${i}`, name: `OpenRouter Model ${i}`, owned_by: 'openrouter' });
  }
  catalog[520] = { id: 'nanogpt/TEE/deepseek-v4.1-flash', name: 'NanoGPT TEE DeepSeek V4.1 Flash', owned_by: 'nanogpt' };
  catalog[620] = { id: 'nanogpt/TEE/gemma-4-26b-a4b-uncensored', name: 'NanoGPT TEE Gemma 4 26B', owned_by: 'nanogpt' };
  catalog[800] = { id: 'openrouter/anthropic/claude-sonnet-4', name: 'Claude Sonnet 4', owned_by: 'openrouter' };

  try {
    const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    await context.addInitScript(() => {
      try {
        localStorage.setItem('tincan_registration_epoch', 'epoch_20261109_v3_strict_pii');
        localStorage.setItem('tincan_fullname', 'Test User');
        localStorage.setItem('tincan_username', 'tester');
        localStorage.setItem('tincan_email', 'tester@example.com');
        localStorage.setItem('tincan_phone', '+13055550100');
        localStorage.setItem('tincan_consent_pii', 'true');
        localStorage.setItem('tincan_local_node_mode', '1');
      } catch (e) {}
    });
    const page = await context.newPage();

    await page.route(
      /^https:\/\/(cdn\.tailwindcss\.com|esm\.sh|cdn\.jsdelivr\.net|unpkg\.com|fonts\.googleapis\.com|fonts\.gstatic\.com)\//,
      (route) => {
        const u = route.request().url();
        if (u.includes('cdn.tailwindcss.com')) {
          return route.fulfill({ status: 200, contentType: 'application/javascript', body: 'window.tailwind = window.tailwind || {};' });
        }
        if (u.includes('fonts.googleapis.com')) {
          return route.fulfill({ status: 200, contentType: 'text/css', body: '' });
        }
        return route.fulfill({ status: 200, contentType: 'application/javascript', body: 'export default {};' });
      }
    );

    await page.route('**/api/harness/v1/models', (route) => {
      route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ object: 'list', data: catalog }),
      });
    });

    await page.route('**/api/chat', async (route) => {
      try {
        chatBodies.push(JSON.parse(route.request().postData() || '{}'));
      } catch (e) {}
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ choices: [{ message: { role: 'assistant', content: 'E2E_CHAT_OK' } }] }),
      });
    });

    page.on('request', (req) => {
      if (req.url().includes('/api/terminal/pty/start') && req.method() === 'POST') {
        try { ptyStartBodies.push(JSON.parse(req.postData() || '{}')); } catch (e) {}
      }
    });
    page.on('console', (msg) => { if (msg.type() === 'error') consoleErrors.push(msg.text()); });
    page.on('pageerror', (err) => { pageErrors.push(String(err && err.stack ? err.stack : err)); });

    await page.goto(payload.url, { waitUntil: 'domcontentloaded', timeout: 25000 });
    await page.waitForSelector('#termShellMount[data-tc-shell="1"]');
    await page.waitForSelector('#termTopModelSlot [data-role="modelbtn"]');
    await page.waitForFunction(() => {
      const cnt = document.querySelector('#termTopModelSlot [data-role="modelcount"]');
      return cnt && /1,?065/.test(cnt.textContent || '');
    }, { timeout: 10000 });

    // 1. Live Agents tab: .tcsh-model-search retains focus while typing; .tcsh-model-select stays focused & selectable
    await page.locator('#win-terminal [data-tab="agents"]').click();
    const agentSearch = page.locator('#termShellMount [data-role="modelsearch"]');
    const agentSelect = page.locator('#termShellMount [data-role="modelselect"]');
    await agentSearch.waitFor({ state: 'visible' });

    await agentSearch.click();
    await agentSearch.type('deepseek-v4.1-flash', { delay: 15 });
    const searchActiveRole = await page.evaluate(() => document.activeElement && document.activeElement.getAttribute('data-role'));
    assert.strictEqual(searchActiveRole, 'modelsearch', '.tcsh-model-search must retain focus while typing');

    await agentSelect.click();
    const selectActiveRole = await page.evaluate(() => document.activeElement && document.activeElement.getAttribute('data-role'));
    assert.strictEqual(selectActiveRole, 'modelselect', '.tcsh-model-select must retain focus when clicked');

    await agentSelect.selectOption('nanogpt/TEE/deepseek-v4.1-flash');
    const btnAfterAgentPick = await page.locator('#termTopModelSlot [data-role="modelbtn"]').innerText();
    assert.ok(btnAfterAgentPick.includes('deepseek-v4.1-flash'), `Toolbar button should reflect agent pick, got ${btnAfterAgentPick}`);

    // 2. Ask & Run: use Terminal toolbar model picker, search & commit OpenRouter model, verify /api/chat forwards stripped alias
    await page.locator('#win-terminal [data-tab="ask"]').click();
    const modelBtn = page.locator('#termTopModelSlot [data-role="modelbtn"]');
    const modelPopover = page.locator('#termTopModelSlot [data-role="modelpopover"]');
    const tbSearch = page.locator('#termTopModelSlot [data-role="tbmodelsearch"]');
    const tbSelect = page.locator('#termTopModelSlot [data-role="tbmodelselect"]');

    await modelBtn.click();
    await modelPopover.waitFor({ state: 'visible' });
    const popRectChat = await modelPopover.boundingBox();
    assert.ok(popRectChat && popRectChat.x >= 0 && popRectChat.y >= 0 && (popRectChat.x + popRectChat.width) <= 1280 && (popRectChat.y + popRectChat.height) <= 800,
      'Toolbar model popover must not clip off-screen during Ask & Run');

    await tbSearch.fill('');
    await tbSearch.type('claude-sonnet-4', { delay: 15 });
    const tbSearchFocus = await page.evaluate(() => document.activeElement && document.activeElement.getAttribute('data-role'));
    assert.strictEqual(tbSearchFocus, 'tbmodelsearch', 'Toolbar search input must keep focus while typing');

    await tbSelect.selectOption('openrouter/anthropic/claude-sonnet-4');
    await page.waitForFunction(() => {
      const p = document.querySelector('#termTopModelSlot [data-role="modelpopover"]');
      return p && !p.classList.contains('is-open');
    });

    const shellInput = page.locator('#termShellMount [data-role="input"]');
    await shellInput.click();
    await shellInput.fill('ask check active model');
    await shellInput.press('Enter');
    await page.waitForFunction(() => document.body.innerText.includes('E2E_CHAT_OK'), { timeout: 10000 });
    assert.strictEqual(chatBodies.length, 1);
    assert.strictEqual(chatBodies[0].model, 'anthropic/claude-sonnet-4', 'Chat must strip openrouter/ prefix');

    // 3. Active bash TUI session (`is-tui`): launch bash PTY, then switch model via toolbar picker
    const firstPtyResp = page.waitForResponse((r) => r.url().includes('/api/terminal/pty/start') && r.status() === 200);
    await shellInput.fill('tui bash');
    await shellInput.press('Enter');
    await firstPtyResp;
    await page.waitForSelector('#termShellMount.is-tui', { timeout: 10000 });
    await page.waitForSelector('#win-terminal [data-act="stop"]', { state: 'visible', timeout: 10000 });
    assert.ok(ptyStartBodies.length >= 1, 'Expected /api/terminal/pty/start call on tui bash');
    assert.strictEqual(ptyStartBodies[0].harness, 'bash');
    assert.strictEqual(ptyStartBodies[0].model, 'openrouter/anthropic/claude-sonnet-4');

    // Open toolbar popover during active TUI
    await modelBtn.click();
    await modelPopover.waitFor({ state: 'visible' });
    const popRectTui = await modelPopover.boundingBox();
    assert.ok(popRectTui && popRectTui.x >= 0 && popRectTui.y >= 0 && (popRectTui.x + popRectTui.width) <= 1280 && (popRectTui.y + popRectTui.height) <= 800,
      'Toolbar model popover must not clip off-screen during is-tui');

    await tbSearch.fill('gemma-4-26b');
    const restartPtyResp = page.waitForResponse((r) => r.url().includes('/api/terminal/pty/start') && r.status() === 200);
    await tbSelect.selectOption('nanogpt/TEE/gemma-4-26b-a4b-uncensored');
    await restartPtyResp;

    assert.ok(ptyStartBodies.length >= 2, 'Selecting a model in toolbar during active TUI must restart PTY with new model');
    assert.strictEqual(ptyStartBodies[ptyStartBodies.length - 1].harness, 'bash');
    assert.strictEqual(ptyStartBodies[ptyStartBodies.length - 1].model, 'nanogpt/TEE/gemma-4-26b-a4b-uncensored');
    const btnAfterTuiPick = await modelBtn.innerText();
    assert.ok(btnAfterTuiPick.includes('gemma-4-26b'), `Expected updated toolbar label, got ${btnAfterTuiPick}`);

    // Compact viewport clamping check while popover is open
    await page.setViewportSize({ width: 640, height: 420 });
    await modelBtn.click();
    await modelPopover.waitFor({ state: 'visible' });
    const popRectCompact = await modelPopover.boundingBox();
    assert.ok(popRectCompact && popRectCompact.y >= 0 && (popRectCompact.y + popRectCompact.height) <= 420 && (popRectCompact.x + popRectCompact.width) <= 640,
      `Popover clipped in compact viewport: ${JSON.stringify(popRectCompact)}`);

    // Escape closes popover without focusing hidden .tcsh-input
    await page.keyboard.press('Escape');
    await page.waitForFunction(() => {
      const p = document.querySelector('#termTopModelSlot [data-role="modelpopover"]');
      return p && !p.classList.contains('is-open');
    });
    const activeAfterEsc = await page.evaluate(() => document.activeElement && document.activeElement.getAttribute('data-role'));
    assert.notStrictEqual(activeAfterEsc, 'input', 'Escape during is-tui must not focus hidden .tcsh-input');

    // Cleanly stop active TUI
    await page.locator('#win-terminal [data-act="stop"]').click();
    await page.waitForFunction(() => !document.getElementById('termShellMount').classList.contains('is-tui'), { timeout: 10000 });

    // 4. Short/compact container clamping checks (zero bottom clipping of popover or listbox)
    // 4a. Short 220px #win-terminal .tc-term-body
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.evaluate(() => {
      const tb = document.querySelector('#win-terminal .tc-term-body');
      if (tb) tb.style.height = '220px';
    });
    await modelBtn.click();
    await modelPopover.waitFor({ state: 'visible' });
    const shortTermClamp = await page.evaluate(() => {
      const tb = document.querySelector('#win-terminal .tc-term-body').getBoundingClientRect();
      const pop = document.querySelector('#termTopModelSlot [data-role="modelpopover"]').getBoundingClientRect();
      const lb = document.querySelector('#termTopModelSlot [data-role="tbmodelselect"]').getBoundingClientRect();
      return { tb, pop, lb };
    });
    assert.ok(shortTermClamp.pop.bottom <= shortTermClamp.tb.bottom + 1,
      `Popover clipped below 220px .tc-term-body: pop.bottom=${shortTermClamp.pop.bottom} > tb.bottom=${shortTermClamp.tb.bottom}`);
    assert.ok(shortTermClamp.lb.bottom <= shortTermClamp.pop.bottom + 1,
      `Listbox overflowed popover in 220px .tc-term-body: lb.bottom=${shortTermClamp.lb.bottom} > pop.bottom=${shortTermClamp.pop.bottom}`);

    // 4b. Docked 210px #idePanel / #ideTermMount on /space
    const spaceUrl = payload.url.replace(/\/terminal$/, '/space');
    await page.goto(spaceUrl, { waitUntil: 'domcontentloaded', timeout: 25000 });
    await page.waitForSelector('#spaceToggleTerminalBtn', { state: 'visible', timeout: 10000 });
    await page.locator('#spaceToggleTerminalBtn').click();
    await page.waitForSelector('#ideTermMount [data-role="modelbtn"]', { state: 'visible', timeout: 10000 });
    await page.locator('#ideTermMount [data-role="modelbtn"]').click();
    await page.locator('#ideTermMount [data-role="modelpopover"]').waitFor({ state: 'visible' });
    const ideClamp = await page.evaluate(() => {
      const box = document.getElementById('ideTermMount').getBoundingClientRect();
      const pop = document.querySelector('#ideTermMount [data-role="modelpopover"]').getBoundingClientRect();
      const lb = document.querySelector('#ideTermMount [data-role="tbmodelselect"]').getBoundingClientRect();
      return { box, pop, lb };
    });
    assert.ok(ideClamp.pop.bottom <= ideClamp.box.bottom + 1,
      `Popover clipped below 210px #ideTermMount: pop.bottom=${ideClamp.pop.bottom} > box.bottom=${ideClamp.box.bottom}`);
    assert.ok(ideClamp.lb.bottom <= ideClamp.pop.bottom + 1,
      `Listbox overflowed popover in #ideTermMount: lb.bottom=${ideClamp.lb.bottom} > pop.bottom=${ideClamp.pop.bottom}`);

    assert.deepStrictEqual(consoleErrors, [], `Console errors: ${consoleErrors.join('; ')}`);
    assert.deepStrictEqual(pageErrors, [], `Page errors: ${pageErrors.join('; ')}`);

    process.stdout.write('__E2E_OK__\n');
  } finally {
    await browser.close();
  }
})().catch((err) => {
  process.stderr.write(String(err && err.stack ? err.stack : err) + '\n');
  process.exit(1);
});
"""


@pytest.mark.skipif(
    not _BROWSER_AVAILABLE,
    reason="Node Playwright / Chromium is unavailable in this environment",
)
def test_terminal_model_picker_live_browser_e2e(live_terminal_server: str) -> None:
    assert _NODE_BIN is not None and _PW_NODE_PATH is not None
    payload: dict[str, Any] = {"url": f"{live_terminal_server}/terminal"}
    if _CACHED_CHROMIUM_EXE:
        payload["executablePath"] = _CACHED_CHROMIUM_EXE

    env = os.environ.copy()
    env["HOME"] = str(Path.home())
    if _PW_NODE_PATH:
        env["NODE_PATH"] = _PW_NODE_PATH
    env["TINCAN_E2E_PAYLOAD"] = json.dumps(payload)

    proc = subprocess.run(
        [_NODE_BIN, "-e", _E2E_NODE_SCRIPT],
        env=env,
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )
    assert proc.returncode == 0, (
        f"Live Chromium E2E test failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    assert "__E2E_OK__" in proc.stdout
