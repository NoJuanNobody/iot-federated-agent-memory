"""End-to-End Headless Google Chrome CDP Integration & Performance Audit Test Suite."""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request

import pytest

CHROME_BIN = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _run_cdp_audit_node(base_url: str, report_path: pathlib.Path) -> dict:
    """Drive real Google Chrome via CDP WebSocket using Node 22 built-in WebSocket (zero external deps)."""
    node_bin = shutil.which("node")
    if not node_bin or not os.path.exists(CHROME_BIN):
        pytest.skip("Google Chrome or Node.js not available for CDP E2E audit")

    cdp_port = _free_port()
    user_data = tempfile.mkdtemp(prefix="tincan_cdp_")
    chrome = subprocess.Popen(
        [
            CHROME_BIN,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            f"--remote-debugging-port={cdp_port}",
            f"--user-data-dir={user_data}",
            "--window-size=1440,900",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        # Wait for CDP /json/list
        ws_url = None
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/list", timeout=1) as r:
                    targets = json.loads(r.read().decode("utf-8"))
                    page = next((t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")), None)
                    if page:
                        ws_url = page["webSocketDebuggerUrl"]
                        break
            except Exception:
                time.sleep(0.2)
        assert ws_url, "Chrome CDP endpoint did not start in time"

        js_driver = r"""
const wsUrl = process.argv[2];
const baseUrl = process.argv[3];
const reportPath = process.argv[4];
const fs = require('fs');

let seq = 0;
const pending = new Map();
const consoleErrors = [];
const ws = new WebSocket(wsUrl);

function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++seq;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    if (msg.error) reject(new Error(msg.error.message));
    else resolve(msg.result);
  } else if (msg.method === 'Runtime.exceptionThrown') {
    consoleErrors.push(msg.params?.exceptionDetails?.text || 'Runtime exception');
  }
};

async function evalJs(expr) {
  const res = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
  return res.result?.value;
}

async function navAndWait(url) {
  const t0 = Date.now();
  await send('Page.navigate', { url });
  await new Promise((r) => setTimeout(r, 1100));
  return Date.now() - t0;
}

ws.onopen = async () => {
  try {
    await send('Page.enable');
    await send('Runtime.enable');
    await send('Performance.enable');

    // 1. Home + Cmd+K Apple App Grid check
    const homeLoadMs = await navAndWait(baseUrl + '/');
    const cmdkCheck = await evalJs(`(async () => {
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', metaKey: true, bubbles: true }));
      await new Promise(r => setTimeout(r, 250));
      const tiles = Array.from(document.querySelectorAll('#zenTools .zl-tile'));
      const imgs = Array.from(document.querySelectorAll('#zenTools .zl-tile img'));
      await Promise.all(imgs.map(i => i.complete ? Promise.resolve() : new Promise(r => { i.onload = r; i.onerror = r; setTimeout(r, 1000); })));
      const loadedImgs = imgs.filter(i => i.naturalWidth > 0).length;
      const cats = document.querySelectorAll('#zenCategories button, .zl-cats button').length;
      return { tileCount: tiles.length, imgCount: imgs.length, loadedImgs, cats };
    })()`);

    const perfMetricsRaw = await send('Performance.getMetrics');
    const metricsMap = {};
    for (const m of perfMetricsRaw.metrics || []) metricsMap[m.name] = m.value;

    // 2. Docs & Interactive Tutorials check
    const docsLoadMs = await navAndWait(baseUrl + '/docs');
    const docsCheck = await evalJs(`(() => ({
      hasWinDocs: !!document.getElementById('win-docs'),
      docItems: document.querySelectorAll('#win-docs [data-doc-slug]').length,
      tutorialTracks: document.querySelectorAll('#win-docs [data-track-id]').length
    }))()`);

    // 3. Performance Graph check
    const perfLoadMs = await navAndWait(baseUrl + '/perf');
    const perfCheck = await evalJs(`(() => ({
      hasWinPerf: !!document.getElementById('win-perf'),
      dagNodes: document.querySelectorAll('#win-perf [data-perf-node]').length,
      kpiCards: document.querySelectorAll('#win-perf .pg-kpi').length
    }))()`);

    const report = {
      baseUrl,
      homeLoadMs,
      docsLoadMs,
      perfLoadMs,
      cmdkCheck,
      docsCheck,
      perfCheck,
      cdpMetrics: {
        JSHeapUsedMB: Number(((metricsMap.JSHeapUsedSize || 0) / (1024 * 1024)).toFixed(2)),
        Nodes: metricsMap.Nodes || 0,
        LayoutDurationMs: Number(((metricsMap.LayoutDuration || 0) * 1000).toFixed(2)),
        ScriptDurationMs: Number(((metricsMap.ScriptDuration || 0) * 1000).toFixed(2)),
      },
      consoleErrors,
    };
    fs.writeFileSync(reportPath, JSON.stringify(report, null, 2));
    console.log(JSON.stringify(report));
    ws.close();
    process.exit(0);
  } catch (err) {
    console.error(err);
    process.exit(1);
  }
};
"""
        res = subprocess.run(
            [node_bin, "-e", js_driver, ws_url, base_url, str(report_path)],
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )
        assert res.returncode == 0, f"CDP driver failed:\nSTDOUT: {res.stdout}\nSTDERR: {res.stderr}"
        return json.loads(report_path.read_text())
    finally:
        chrome.terminate()
        try:
            chrome.wait(timeout=5)
        except Exception:
            chrome.kill()
        shutil.rmtree(user_data, ignore_errors=True)


def test_five_pillars_live_chrome_cdp_e2e_and_performance(tmp_path):
    import test_adversarial_ui_usability as ux_mod

    report_path = tmp_path / "perf_cdp_report.json"
    with ux_mod._live_server() as (host, port):
        base = f"http://{host}:{port}"
        report = _run_cdp_audit_node(base, report_path)

    assert report["consoleErrors"] == [], f"Browser console errors: {report['consoleErrors']}"
    assert report["cmdkCheck"]["tileCount"] >= 30
    assert report["cmdkCheck"]["loadedImgs"] >= 15
    assert report["cmdkCheck"]["cats"] >= 4
    assert report["docsCheck"]["hasWinDocs"] is True
    assert report["docsCheck"]["docItems"] >= 7
    assert report["perfCheck"]["hasWinPerf"] is True
    assert report["perfCheck"]["dagNodes"] >= 8
    assert report["perfCheck"]["kpiCards"] >= 6
    # Performance budget assertions
    assert report["cdpMetrics"]["JSHeapUsedMB"] < 250.0
    assert report["cdpMetrics"]["LayoutDurationMs"] < 2000.0
