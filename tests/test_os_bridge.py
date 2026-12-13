"""Tests for TinCan OS Sandboxed UI Automation Bridge (`os_bridge.py`, `TinCanOS`, `tincan-os`)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time

import pytest

from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI
from iot_federated_agent_memory.os_bridge import (
    OS_BRIDGE_JS,
    OSCommandBridge,
    write_tincan_os_cli,
)


def test_os_command_bridge_dispatch_poll_and_result() -> None:
    bridge = OSCommandBridge()
    result_holder = {}

    def _caller() -> None:
        result_holder["res"] = bridge.dispatch("peer-test-1", 'click tv "Sync Party"', timeout=5.0)

    t = threading.Thread(target=_caller, daemon=True)
    t.start()

    cmds = bridge.poll("peer-test-1", timeout=3.0)
    assert len(cmds) == 1
    assert cmds[0]["command"] == 'click tv "Sync Party"'
    req_id = cmds[0]["req_id"]

    assert bridge.submit_result(req_id, {"ok": True, "text": 'Clicked "Sync Party" in tv.', "data": {"winId": "win-tv"}})
    t.join(timeout=3.0)
    assert result_holder["res"]["ok"] is True
    assert 'Clicked "Sync Party"' in result_holder["res"]["text"]
    assert result_holder["res"]["data"]["winId"] == "win-tv"


def test_os_command_bridge_timeout_and_empty() -> None:
    bridge = OSCommandBridge()
    empty = bridge.dispatch("peer-x", "   ", timeout=0.5)
    assert empty["ok"] is False
    assert empty["error"] == "empty_command"

    timed = bridge.dispatch("peer-offline", "windows", timeout=0.25)
    assert timed["ok"] is False
    assert timed["error"] == "timeout"


def test_write_tincan_os_cli_executable_and_help(tmp_path) -> None:
    cli_path = write_tincan_os_cli(str(tmp_path / "bin"))
    assert os.path.isfile(cli_path)
    assert os.access(cli_path, os.X_OK)

    proc = subprocess.run([cli_path, "--help"], capture_output=True, text=True, check=False)
    assert proc.returncode == 0
    assert "tincan-os" in proc.stdout
    assert "popout" in proc.stdout
    assert "inspect" in proc.stdout


def test_tincan_os_dom_manipulation_and_sandbox_in_node() -> None:
    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node binary not available")

    harness = r"""
const clicks = [];
const events = [];
const popouts = [];
const instances = [];

function makeClassList(initial = []) {
  const s = new Set(initial);
  return {
    add(...xs) { xs.forEach(x => s.add(x)); },
    remove(...xs) { xs.forEach(x => s.delete(x)); },
    toggle(x, f) { if (f === undefined) { if (s.has(x)) { s.delete(x); return false; } s.add(x); return true; } if (f) s.add(x); else s.delete(x); return !!f; },
    contains(x) { return s.has(x); },
  };
}

function makeNode(tag, opts = {}) {
  const attrs = Object.assign({}, opts.attrs || {});
  const node = {
    tagName: tag.toUpperCase(),
    id: opts.id || '',
    textContent: opts.text || '',
    innerText: opts.text || '',
    value: opts.value || '',
    disabled: !!opts.disabled,
    options: opts.options || [],
    style: Object.assign({}, opts.style || {}),
    classList: makeClassList(opts.classes || []),
    children: opts.children || [],
    getAttribute(k) { return attrs[k] != null ? String(attrs[k]) : null; },
    setAttribute(k, v) { attrs[k] = String(v); },
    focus() {},
    click() { clicks.push(node.id || node.textContent); },
    dispatchEvent(ev) { events.push({ id: node.id, type: ev.type, value: node.value }); },
    closest() { return null; },
    querySelector(sel) {
      if (sel.startsWith('#')) return node.children.find(c => c.id === sel.slice(1)) || null;
      const m = sel.match(/^\[id="(.+)"\]$/);
      if (m) return node.children.find(c => c.id === m[1]) || null;
      return null;
    },
    querySelectorAll() { return node.children.slice(); },
  };
  return node;
}

const syncBtn = makeNode('button', { id: 'syncPartyBtn', text: 'Sync Party' });
const urlInput = makeNode('input', { id: 'newVideoInput', attrs: { type: 'text', placeholder: 'Paste video URL' } });
const qualitySel = makeNode('select', {
  id: 'qualitySelect',
  value: '720p',
  options: [
    { value: '720p', textContent: '720p HD' },
    { value: '1080p', textContent: '1080p Full HD' },
  ],
});

const winTv = makeNode('div', {
  id: 'win-tv',
  classes: ['mesh-window', 'hidden', 'minimized'],
  style: { display: 'none' },
  text: 'Watch Party Relay TV',
  children: [syncBtn, urlInput, qualitySel],
});

const winNodes = makeNode('div', {
  id: 'win-nodes',
  classes: ['mesh-window', 'hidden'],
  style: { display: 'none' },
  text: 'Node Studio',
  children: [],
});

// Outside-sandbox button that MUST NOT be accessible via TinCanOS
const outsideBtn = makeNode('button', { id: 'outsideDangerBtn', text: 'Outside TinCan' });
const outsideDiv = makeNode('div', { id: 'outside-area', classes: ['not-a-window'], children: [outsideBtn] });

const allById = {
  'win-tv': winTv,
  'win-nodes': winNodes,
  'outside-area': outsideDiv,
  'outsideDangerBtn': outsideBtn,
};

global.Event = function(type) { this.type = type; };
global.window = {
  location: { protocol: 'file:' },
  addEventListener() {},
  open(url) { popouts.push(url); },
};
global.document = {
  documentElement: { classList: makeClassList([]) },
  getElementById(id) { return allById[id] || null; },
  querySelectorAll(sel) { return sel === '.mesh-window' ? [winTv, winNodes] : []; },
};
global.openPopoutWindow = (winId) => { popouts.push(winId); };
global.openWindowInstance = (winId) => { instances.push(winId); };
""" + OS_BRIDGE_JS + r"""
const osApi = global.window.TinCanOS;
const out = {};
out.windows = osApi.exec('windows');
out.openTv = osApi.exec('open tv');
out.tvIsOpen = !winTv.classList.contains('hidden');
out.inspectTv = osApi.exec('inspect tv');
out.clickByLabel = osApi.exec('click tv "Sync Party"');
out.clickByRef = osApi.exec('click tv @1');
out.typeUrl = osApi.exec('type tv "Paste video URL" "https://example.com/clip.mp4"');
out.inputVal = urlInput.value;
out.selectOpt = osApi.exec('select tv #qualitySelect "1080p"');
out.selectVal = qualitySel.value;
out.maxTv = osApi.exec('maximize tv');
out.popNodes = osApi.exec('popout nodes');
out.newTv = osApi.exec('new tv');
out.readTv = osApi.exec('read tv');
out.closeTv = osApi.exec('close tv');
out.tvClosed = winTv.classList.contains('hidden');
out.sandboxRejectsOutside = osApi.exec('click outside-area "Outside TinCan"').ok;
out.clicks = clicks;
out.events = events;
out.popouts = popouts;
out.instances = instances;
console.log(JSON.stringify(out));
"""
    proc = subprocess.run([node_bin, "-e", harness], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"Node failed: {proc.stderr}"
    res = json.loads(proc.stdout.strip())

    assert res["windows"]["ok"] is True
    assert "win-tv" in res["windows"]["text"]
    assert res["openTv"]["ok"] is True
    assert res["tvIsOpen"] is True
    assert res["inspectTv"]["ok"] is True
    assert "@1" in res["inspectTv"]["text"]
    assert res["clickByLabel"]["ok"] is True
    assert res["clickByRef"]["ok"] is True
    assert res["clicks"] == ["syncPartyBtn", "syncPartyBtn"]
    assert res["typeUrl"]["ok"] is True
    assert res["inputVal"] == "https://example.com/clip.mp4"
    assert res["selectOpt"]["ok"] is True
    assert res["selectVal"] == "1080p"
    assert res["maxTv"]["ok"] is True
    assert res["popNodes"]["ok"] is True
    assert res["popouts"] == ["win-nodes"]
    assert res["newTv"]["ok"] is True
    assert res["instances"] == ["win-tv"]
    assert res["readTv"]["ok"] is True
    assert "Watch Party" in res["readTv"]["text"]
    assert res["closeTv"]["ok"] is True
    assert res["tvClosed"] is True
    assert res["sandboxRejectsOutside"] is False


def test_mesh_os_html_includes_os_bridge_and_shell_wiring() -> None:
    assert "window.TinCanOS" in MESH_OS_HTML_UI
    assert "/api/os/poll" in MESH_OS_HTML_UI
    assert "/api/os/result" in MESH_OS_HTML_UI
    assert "tc-os-agent-ring" in MESH_OS_HTML_UI
    assert "os windows" in MESH_OS_HTML_UI
    assert "Windows & UI" in MESH_OS_HTML_UI
