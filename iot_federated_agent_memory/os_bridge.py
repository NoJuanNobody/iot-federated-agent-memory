"""TinCan OS Sandboxed UI Automation Bridge (`window.TinCanOS` + `/api/os/*` + `tincan-os` CLI).

Allows both direct Terminal commands (`os open tv`, `os inspect tv`, `os click tv "Sync Party"`,
`os popout nodes`, etc.) and AI coding harnesses running inside the PTY sandbox (Claude Code,
OpenCode, Codex, Goose, DSX, Bash via `tincan-os`) to inspect and manipulate any `.mesh-window`
app inside TinCan Mesh OS — strictly sandboxed to TinCan's own window DOM.
"""

from __future__ import annotations

import os
import queue
import threading
import time
import uuid
from typing import Any, Dict, List, Optional


OS_BRIDGE_CSS_SLOT = "/*TC_OS_BRIDGE_CSS*/"
OS_BRIDGE_JS_SLOT = "/*TC_OS_BRIDGE_JS*/"


class OSCommandBridge:
    """Thread-safe server-side rendezvous between sandboxed PTY harnesses and live browser tabs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._queues: Dict[str, "queue.Queue[Dict[str, Any]]"] = {}
        self._pending: Dict[str, TupleEvent] = {}

    def _get_queue(self, peer_id: str) -> "queue.Queue[Dict[str, Any]]":
        key = (peer_id or "default").strip() or "default"
        with self._lock:
            q = self._queues.get(key)
            if q is None:
                q = queue.Queue(maxsize=64)
                self._queues[key] = q
            return q

    def dispatch(
        self,
        peer_id: str,
        command: str,
        *,
        timeout: float = 10.0,
    ) -> Dict[str, Any]:
        """Queue a UI command for `peer_id`'s live browser tab and wait for its result."""
        cmd = (command or "").strip()
        if not cmd:
            return {"ok": False, "text": "Missing command.", "error": "empty_command"}
        req_id = uuid.uuid4().hex[:12]
        waiter = TupleEvent()
        with self._lock:
            self._pending[req_id] = waiter
        q = self._get_queue(peer_id)
        try:
            q.put_nowait({"req_id": req_id, "command": cmd, "ts": time.time()})
        except queue.Full:
            with self._lock:
                self._pending.pop(req_id, None)
            return {
                "ok": False,
                "text": "OS command queue full for this peer.",
                "error": "queue_full",
            }

        finished = waiter.event.wait(timeout=max(0.2, min(float(timeout), 30.0)))
        with self._lock:
            self._pending.pop(req_id, None)
        if not finished or waiter.result is None:
            return {
                "ok": False,
                "text": (
                    f"Timed out waiting for TinCan browser tab (peer '{peer_id}') to execute: {cmd}. "
                    "Make sure the TinCan web page is open in your browser."
                ),
                "error": "timeout",
            }
        return waiter.result

    def poll(self, peer_id: str, *, timeout: float = 15.0) -> List[Dict[str, Any]]:
        """Long-poll for queued UI commands targeting `peer_id`."""
        q = self._get_queue(peer_id)
        items: List[Dict[str, Any]] = []
        try:
            first = q.get(timeout=max(0.05, min(float(timeout), 25.0)))
            items.append(first)
            while len(items) < 8:
                try:
                    items.append(q.get_nowait())
                except queue.Empty:
                    break
        except queue.Empty:
            pass
        return items

    def submit_result(self, req_id: str, result: Dict[str, Any]) -> bool:
        """Deliver a browser-executed command result back to the waiting harness caller."""
        with self._lock:
            waiter = self._pending.get(req_id)
        if waiter is None:
            return False
        waiter.result = {
            "ok": bool(result.get("ok", False)),
            "text": str(result.get("text", "")),
            "data": result.get("data"),
        }
        waiter.event.set()
        return True


class TupleEvent:
    __slots__ = ("event", "result")

    def __init__(self) -> None:
        self.event = threading.Event()
        self.result: Optional[Dict[str, Any]] = None


_GLOBAL_OS_BRIDGE = OSCommandBridge()


def get_os_bridge() -> OSCommandBridge:
    return _GLOBAL_OS_BRIDGE


TINCAN_OS_AGENT_BRIEF = """## TinCan OS Sandbox UI Control (`tincan-os`)
You can inspect and control every window and button inside the user's live TinCan Mesh OS browser sandbox using the `tincan-os` CLI (already on `PATH`):
- `tincan-os windows` — list all TinCan apps (terminal, workstation, 3dstudio, nodes, tv, arena, call, comms, board, copilot, ai, billing, browser, localhost, network, quests) and their open/closed state
- `tincan-os open <app>` / `close <app>` / `focus <app>` / `maximize <app>` / `popout <app>` / `new <app>`
- `tincan-os inspect <app>` — list every visible button, tab, input, and dropdown in `<app>` with `@1`, `@2`, … refs and `#id`
- `tincan-os click <app> "<label | #id | @ref>"` — click any button/tab inside `<app>`
- `tincan-os type <app> "<label | #id | @ref>" "<text>"` — type text into an input/textarea inside `<app>`
- `tincan-os select <app> "<label | #id | @ref>" "<option>"` — pick a dropdown option inside `<app>`
- `tincan-os read <app> [selector]` — read visible text output from `<app>` to verify your action
All actions are strictly sandboxed to TinCan's `.mesh-window` apps and highlight controls live as you operate them.
"""


TINCAN_OS_CLI_SCRIPT = r"""#!/usr/bin/env python3
import json
import os
import sys
import urllib.error
import urllib.request


def main() -> int:
    args = sys.argv[1:]
    as_json = False
    if "--json" in args:
        as_json = True
        args = [a for a in args if a != "--json"]
    if not args or args[0] in ("-h", "--help", "help"):
        print(
            "Usage: tincan-os [--json] <command> [args...]\n"
            "Commands:\n"
            "  windows                              List all TinCan apps & window state\n"
            "  open|close|focus|maximize|popout|new <app>\n"
            "  inspect <app>                        List interactive buttons/inputs/selects with @refs\n"
            "  click <app> <label|#id|@ref>         Click a button/tab/link inside <app>\n"
            "  type <app> <label|#id|@ref> <text>   Fill an input/textarea inside <app>\n"
            "  select <app> <label|#id|@ref> <opt>  Choose a <select> option inside <app>\n"
            "  read <app> [selector]                Read visible text from <app>"
        )
        return 0

    def _quote(tok: str) -> str:
        if any(ch.isspace() for ch in tok) or '"' in tok:
            return '"' + tok.replace("\\", "\\\\").replace('"', '\\"') + '"'
        return tok

    cmd_line = " ".join(_quote(a) for a in args)
    base_url = (os.environ.get("TINCAN_OS_URL") or "http://127.0.0.1:8000").rstrip("/")
    peer_id = os.environ.get("TINCAN_PEER_ID") or os.environ.get("TINCAN_SPACE_OWNER") or "default"
    body = json.dumps({"peer_id": peer_id, "command": cmd_line}).encode("utf-8")
    req = urllib.request.Request(
        base_url + "/api/os/command",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as he:
        try:
            payload = json.loads(he.read().decode("utf-8"))
        except Exception:
            payload = {"ok": False, "text": f"HTTP {he.code}: {he.reason}"}
    except Exception as exc:
        payload = {"ok": False, "text": f"tincan-os bridge error: {exc}"}

    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print(payload.get("text") or ("OK" if payload.get("ok") else "Failed"))
    return 0 if payload.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
"""


def write_tincan_os_cli(bin_dir: str) -> str:
    """Write the executable `tincan-os` helper script into `bin_dir` and return its path."""
    os.makedirs(bin_dir, exist_ok=True)
    path = os.path.join(bin_dir, "tincan-os")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(TINCAN_OS_CLI_SCRIPT)
    try:
        os.chmod(path, 0o755)
    except OSError:
        pass
    return path


OS_BRIDGE_CSS = r"""
    /* TinCanOS Agent UI Highlight Ring (strictly monochrome #ffffff / #000000) */
    @keyframes tcOsAgentPulse {
      0%   { outline: 2.5px solid #ffffff; outline-offset: 2px; box-shadow: 0 0 0 4px rgba(255, 255, 255, 0.35); }
      70%  { outline: 2.5px solid #ffffff; outline-offset: 4px; box-shadow: 0 0 0 8px rgba(255, 255, 255, 0.08); }
      100% { outline: 2.5px solid transparent; outline-offset: 4px; box-shadow: 0 0 0 0 rgba(255, 255, 255, 0); }
    }
    .tc-os-agent-ring {
      animation: tcOsAgentPulse 0.9s ease-out 1;
    }
"""


OS_BRIDGE_JS = r"""
    // =========================================================================
    // TinCanOS (os_bridge.py): Sandboxed Window & Button Automation Controller
    // =========================================================================
    window.TinCanOS = (function () {
      const APP_ALIASES = {
        terminal: 'win-terminal', term: 'win-terminal', shell: 'win-terminal',
        tv: 'win-tv', watch: 'win-tv', watchparty: 'win-tv', 'watch-party': 'win-tv', playlist: 'win-tv',
        arena: 'win-arena', duel: 'win-arena', models: 'win-arena',
        call: 'win-call', video: 'win-call', voice: 'win-call', webrtc: 'win-call',
        comms: 'win-comms', chat: 'win-comms', talk: 'win-comms', messages: 'win-comms',
        quests: 'win-quests', rewards: 'win-quests', xp: 'win-quests',
        moderator: 'win-moderator', mod: 'win-moderator', admin: 'win-moderator',
        billing: 'win-billing', tokens: 'win-billing', credits: 'win-billing', ads: 'win-billing',
        treasury: 'win-admin-treasury',
        board: 'win-board', cyberspace: 'win-board', feed: 'win-board',
        network: 'win-network', peers: 'win-network', mesh: 'win-network',
        workstation: 'win-agentspace', space: 'win-agentspace', files: 'win-agentspace', finder: 'win-agentspace', agentspace: 'win-agentspace',
        '3dstudio': 'win-workstation', studio: 'win-workstation', '3d': 'win-workstation', rodin: 'win-workstation', atlas: 'win-workstation',
        browser: 'win-browser', web: 'win-browser',
        localhost: 'win-localhost', preview: 'win-localhost',
        copilot: 'win-copilot',
        ai: 'win-ai-home', home: 'win-ai-home', aihub: 'win-ai-home', 'ai-home': 'win-ai-home',
        nodes: 'win-nodes', nodestudio: 'win-nodes', 'node-studio': 'win-nodes',
        artcraft: 'win-artcraft', cadcraft: 'win-artcraft', deckcraft: 'win-artcraft', designcraft: 'win-artcraft',
        effectcraft: 'win-artcraft', figcraft: 'win-artcraft', filmcraft: 'win-artcraft', gridcraft: 'win-artcraft',
        lightcraft: 'win-artcraft', pdfcraft: 'win-artcraft', photocraft: 'win-artcraft', scriptcraft: 'win-artcraft',
        soundcraft: 'win-artcraft', vectorcraft: 'win-artcraft', wordcraft: 'win-artcraft',
      };

      const CANONICAL_ALIAS = {
        'win-terminal': 'terminal',
        'win-tv': 'tv',
        'win-arena': 'arena',
        'win-call': 'call',
        'win-comms': 'comms',
        'win-quests': 'quests',
        'win-moderator': 'moderator',
        'win-billing': 'billing',
        'win-admin-treasury': 'treasury',
        'win-board': 'board',
        'win-network': 'network',
        'win-agentspace': 'workstation',
        'win-workstation': '3dstudio',
        'win-browser': 'browser',
        'win-localhost': 'localhost',
        'win-copilot': 'copilot',
        'win-ai-home': 'ai',
        'win-nodes': 'nodes',
        'win-artcraft': 'artcraft',
      };

      const inspectCache = new Map();

      function resolveWindowId(raw) {
        const s = String(raw || '').trim().toLowerCase().replace(/^#/, '');
        if (!s) return null;
        if (APP_ALIASES[s]) return APP_ALIASES[s];
        const compact = s.replace(/[\s_]+/g, '-');
        if (APP_ALIASES[compact]) return APP_ALIASES[compact];
        const direct = s.startsWith('win-') ? s : ('win-' + compact);
        const el = typeof document !== 'undefined' ? document.getElementById(direct) : null;
        if (el && el.classList && el.classList.contains('mesh-window')) return direct;
        // Fallback: match against visible .mesh-window ids
        if (typeof document !== 'undefined') {
          const wins = Array.from(document.querySelectorAll('.mesh-window'));
          const hit = wins.find((w) => {
            const id = (w.id || '').toLowerCase();
            const title = (w.querySelector('.tc-titlebar-title, .tc-title') || {}).textContent || '';
            return id === s || id === direct || title.toLowerCase().includes(s);
          });
          if (hit) return hit.id;
        }
        return null;
      }

      function getWindowEl(appOrId) {
        const winId = resolveWindowId(appOrId);
        if (!winId) return { winId: null, el: null };
        const el = typeof document !== 'undefined' ? document.getElementById(winId) : null;
        if (!el || !el.classList || !el.classList.contains('mesh-window')) {
          return { winId, el: null };
        }
        return { winId, el };
      }

      function isWindowOpen(el) {
        if (!el) return false;
        if (el.classList.contains('hidden') || el.classList.contains('minimized')) return false;
        if (el.style && el.style.display === 'none') return false;
        return true;
      }

      function flashElement(el) {
        if (!el || !el.classList) return;
        try {
          el.classList.remove('tc-os-agent-ring');
          void el.offsetWidth;
          el.classList.add('tc-os-agent-ring');
          setTimeout(() => { try { el.classList.remove('tc-os-agent-ring'); } catch (e) {} }, 950);
        } catch (e) {}
      }

      function listWindows() {
        const els = typeof document !== 'undefined' ? Array.from(document.querySelectorAll('.mesh-window')) : [];
        const rows = els.map((w) => {
          const open = isWindowOpen(w);
          const alias = CANONICAL_ALIAS[w.id] || w.id.replace(/^win-/, '');
          const max = w.classList.contains('maximized');
          const focused = w.classList.contains('window-focused');
          return { id: w.id, alias, open, maximized: max, focused };
        });
        const lines = rows.map((r) => {
          const st = r.open ? (r.maximized ? 'OPEN (max)' : (r.focused ? 'OPEN (active)' : 'OPEN')) : 'closed';
          return r.alias.padEnd(14) + r.id.padEnd(20) + st;
        });
        return {
          ok: true,
          text: rows.length ? ('TinCan Windows (' + rows.length + '):\n' + lines.join('\n')) : 'No TinCan windows found.',
          data: { windows: rows },
        };
      }

      const ARTCRAFT_SUB_APPS = new Set([
        'artcraft', 'cadcraft', 'deckcraft', 'designcraft', 'effectcraft',
        'figcraft', 'filmcraft', 'gridcraft', 'lightcraft', 'pdfcraft',
        'photocraft', 'scriptcraft', 'soundcraft', 'vectorcraft', 'wordcraft',
      ]);

      function openWindow(app) {
        const cleanRaw = String(app || '').trim().toLowerCase().replace(/^#/, '');
        if (ARTCRAFT_SUB_APPS.has(cleanRaw) && typeof window !== 'undefined' && typeof window.launchArtCraftWasmApp === 'function') {
          window.launchArtCraftWasmApp(cleanRaw);
          return { ok: true, text: 'Opened ' + cleanRaw + ' (win-artcraft).', data: { winId: 'win-artcraft', app: cleanRaw, open: true } };
        }
        const { winId, el } = getWindowEl(app);
        if (!el) return { ok: false, text: 'Unknown TinCan window: ' + app };
        if (typeof document !== 'undefined' && document.documentElement.classList.contains('zen-boot')) {
          document.documentElement.classList.remove('zen-boot');
        }
        if (!isWindowOpen(el)) {
          if (typeof toggleWindow === 'function') toggleWindow(winId);
          else {
            el.classList.remove('hidden', 'minimized');
            el.style.display = 'flex';
          }
        } else if (typeof bringToFront === 'function') {
          bringToFront(el);
        }
        flashElement(el);
        return { ok: true, text: 'Opened ' + (CANONICAL_ALIAS[winId] || winId) + ' (' + winId + ').', data: { winId, open: true } };
      }

      function closeWindow(app) {
        const { winId, el } = getWindowEl(app);
        if (!el) return { ok: false, text: 'Unknown TinCan window: ' + app };
        if (typeof minimizeWindow === 'function') minimizeWindow(winId);
        else {
          el.classList.add('minimized', 'hidden');
          el.style.display = 'none';
        }
        return { ok: true, text: 'Closed ' + (CANONICAL_ALIAS[winId] || winId) + ' (' + winId + ').', data: { winId, open: false } };
      }

      function focusWindow(app) {
        return openWindow(app);
      }

      function maximizeWin(app) {
        const { winId, el } = getWindowEl(app);
        if (!el) return { ok: false, text: 'Unknown TinCan window: ' + app };
        if (typeof maximizeWindow === 'function') maximizeWindow(winId);
        else {
          el.classList.remove('hidden', 'minimized');
          el.style.display = 'flex';
          el.classList.toggle('maximized');
        }
        flashElement(el);
        return {
          ok: true,
          text: (el.classList.contains('maximized') ? 'Maximized ' : 'Restored ') + (CANONICAL_ALIAS[winId] || winId) + '.',
          data: { winId, maximized: el.classList.contains('maximized') },
        };
      }

      function popoutWin(app) {
        const { winId, el } = getWindowEl(app);
        if (!el) return { ok: false, text: 'Unknown TinCan window: ' + app };
        if (typeof openPopoutWindow === 'function') {
          openPopoutWindow(winId);
          return { ok: true, text: 'Popped out ' + (CANONICAL_ALIAS[winId] || winId) + ' (' + winId + ') into a separate window.', data: { winId, poppedOut: true } };
        }
        const url = '/?window=' + encodeURIComponent(winId);
        if (typeof window !== 'undefined' && typeof window.open === 'function') window.open(url, '_tincan_popout_' + winId, 'width=1120,height=760');
        return { ok: true, text: 'Popped out ' + (CANONICAL_ALIAS[winId] || winId) + ' (' + url + ').', data: { winId, url, poppedOut: true } };
      }

      function newInstance(app) {
        const { winId, el } = getWindowEl(app);
        if (!el) return { ok: false, text: 'Unknown TinCan window: ' + app };
        if (typeof openWindowInstance === 'function') {
          openWindowInstance(winId);
          return { ok: true, text: 'Opened a new instance of ' + (CANONICAL_ALIAS[winId] || winId) + '.', data: { winId } };
        }
        return openWindow(winId);
      }

      function describeControl(node) {
        const tag = (node.tagName || '').toLowerCase();
        const type = tag === 'input' ? (node.getAttribute('type') || 'text') : tag;
        const label = (
          node.getAttribute('aria-label') ||
          node.getAttribute('title') ||
          node.getAttribute('placeholder') ||
          (node.textContent || '').replace(/\s+/g, ' ').trim() ||
          node.id ||
          type
        ).slice(0, 64);
        const val = (tag === 'input' || tag === 'textarea' || tag === 'select') ? String(node.value || '').slice(0, 40) : '';
        return {
          tag,
          type,
          id: node.id || '',
          label,
          value: val,
          disabled: !!node.disabled,
        };
      }

      function collectControls(winEl) {
        const selector = 'button, [role="button"], [role="tab"], input:not([type="hidden"]), textarea, select, a[href]';
        const nodes = Array.from(winEl.querySelectorAll(selector));
        return nodes.filter((n) => {
          if (n.classList && n.classList.contains('hidden')) return false;
          if (n.style && n.style.display === 'none') return false;
          if (n.closest && n.closest('.hidden')) return false;
          return true;
        });
      }

      function inspectWindow(app) {
        const { winId, el } = getWindowEl(app);
        if (!el) return { ok: false, text: 'Unknown TinCan window: ' + app };
        if (!isWindowOpen(el)) openWindow(winId);
        const nodes = collectControls(el);
        const items = nodes.map((n, idx) => {
          const info = describeControl(n);
          info.ref = '@' + (idx + 1);
          return { ref: info.ref, node: n, info };
        });
        inspectCache.set(winId, items);
        const lines = items.slice(0, 80).map((it) => {
          const idPart = it.info.id ? (' #' + it.info.id) : '';
          const valPart = it.info.value ? (' = "' + it.info.value + '"') : '';
          const disPart = it.info.disabled ? ' [disabled]' : '';
          return it.ref.padEnd(5) + ('[' + it.info.type + ']').padEnd(11) + it.info.label + idPart + valPart + disPart;
        });
        const extra = items.length > 80 ? ('\n… +' + (items.length - 80) + ' more controls') : '';
        return {
          ok: true,
          text: 'Controls in ' + (CANONICAL_ALIAS[winId] || winId) + ' (' + items.length + '):\n' + (lines.join('\n') || '(none)') + extra,
          data: { winId, count: items.length, controls: items.map((i) => i.info) },
        };
      }

      function findControl(winId, winEl, target) {
        const q = String(target || '').trim();
        if (!q) return null;
        if (!inspectCache.has(winId)) inspectWindow(winId);
        const cached = inspectCache.get(winId) || [];
        if (/^@\d+$/.test(q)) {
          const hit = cached.find((i) => i.ref === q);
          return hit ? hit.node : null;
        }
        if (q.startsWith('#')) {
          const byId = winEl.querySelector(q);
          if (byId) return byId;
        }
        // Try exact id match without #
        const directId = winEl.querySelector('[id="' + q.replace(/"/g, '\\"') + '"]');
        if (directId) return directId;
        // Try scoped CSS selector (only inside winEl — never outside!)
        if (/[.\[\]>:=]/.test(q)) {
          try {
            const bySel = winEl.querySelector(q);
            if (bySel) return bySel;
          } catch (e) {}
        }
        // Fuzzy match by label, aria-label, title, placeholder, or textContent
        const ql = q.toLowerCase();
        const nodes = collectControls(winEl);
        let partial = null;
        for (const n of nodes) {
          const info = describeControl(n);
          const hay = [
            info.label,
            n.getAttribute('aria-label') || '',
            n.getAttribute('title') || '',
            n.getAttribute('placeholder') || '',
            (n.textContent || '').replace(/\s+/g, ' ').trim(),
          ].map((x) => x.toLowerCase());
          if (hay.some((h) => h === ql)) return n;
          if (!partial && hay.some((h) => h.includes(ql))) partial = n;
        }
        return partial;
      }

      function clickControl(app, target) {
        const { winId, el } = getWindowEl(app);
        if (!el) return { ok: false, text: 'Unknown TinCan window: ' + app };
        if (!isWindowOpen(el)) openWindow(winId);
        const ctrl = findControl(winId, el, target);
        if (!ctrl) return { ok: false, text: 'Control not found in ' + (CANONICAL_ALIAS[winId] || winId) + ': ' + target + ' (run `os inspect ' + (CANONICAL_ALIAS[winId] || winId) + '` to see controls)' };
        if (ctrl.disabled) return { ok: false, text: 'Control is disabled: ' + describeControl(ctrl).label };
        flashElement(ctrl);
        if (typeof ctrl.focus === 'function') ctrl.focus();
        if (typeof ctrl.click === 'function') ctrl.click();
        else if (typeof Event === 'function') ctrl.dispatchEvent(new Event('click', { bubbles: true }));
        const info = describeControl(ctrl);
        return {
          ok: true,
          text: 'Clicked "' + info.label + '" in ' + (CANONICAL_ALIAS[winId] || winId) + '.',
          data: { winId, control: info },
        };
      }

      function typeControl(app, target, text) {
        const { winId, el } = getWindowEl(app);
        if (!el) return { ok: false, text: 'Unknown TinCan window: ' + app };
        if (!isWindowOpen(el)) openWindow(winId);
        const ctrl = findControl(winId, el, target);
        if (!ctrl) return { ok: false, text: 'Input not found in ' + (CANONICAL_ALIAS[winId] || winId) + ': ' + target };
        const tag = (ctrl.tagName || '').toLowerCase();
        if (tag !== 'input' && tag !== 'textarea' && !ctrl.isContentEditable) {
          return { ok: false, text: 'Target is not a text input: ' + describeControl(ctrl).label };
        }
        flashElement(ctrl);
        if (typeof ctrl.focus === 'function') ctrl.focus();
        if (ctrl.isContentEditable) ctrl.textContent = String(text);
        else ctrl.value = String(text);
        if (typeof Event === 'function') {
          ctrl.dispatchEvent(new Event('input', { bubbles: true }));
          ctrl.dispatchEvent(new Event('change', { bubbles: true }));
        }
        const info = describeControl(ctrl);
        return {
          ok: true,
          text: 'Typed "' + String(text).slice(0, 60) + '" into "' + info.label + '" in ' + (CANONICAL_ALIAS[winId] || winId) + '.',
          data: { winId, control: info },
        };
      }

      function selectControl(app, target, optionText) {
        const { winId, el } = getWindowEl(app);
        if (!el) return { ok: false, text: 'Unknown TinCan window: ' + app };
        if (!isWindowOpen(el)) openWindow(winId);
        const ctrl = findControl(winId, el, target);
        if (!ctrl || (ctrl.tagName || '').toLowerCase() !== 'select') {
          return { ok: false, text: 'Dropdown <select> not found in ' + (CANONICAL_ALIAS[winId] || winId) + ': ' + target };
        }
        const want = String(optionText || '').trim().toLowerCase();
        const opts = Array.from(ctrl.options || []);
        const match = opts.find((o) => o.value.toLowerCase() === want || (o.textContent || '').trim().toLowerCase() === want)
          || opts.find((o) => o.value.toLowerCase().includes(want) || (o.textContent || '').trim().toLowerCase().includes(want));
        if (!match) {
          return { ok: false, text: 'Option "' + optionText + '" not found. Available: ' + opts.map((o) => o.textContent.trim()).join(', ') };
        }
        flashElement(ctrl);
        ctrl.value = match.value;
        if (typeof Event === 'function') ctrl.dispatchEvent(new Event('change', { bubbles: true }));
        return {
          ok: true,
          text: 'Selected "' + match.textContent.trim() + '" in ' + (CANONICAL_ALIAS[winId] || winId) + '.',
          data: { winId, value: match.value, label: match.textContent.trim() },
        };
      }

      function readWindow(app, selector) {
        const { winId, el } = getWindowEl(app);
        if (!el) return { ok: false, text: 'Unknown TinCan window: ' + app };
        let targetEl = el;
        if (selector) {
          try {
            const sub = el.querySelector(selector);
            if (!sub) return { ok: false, text: 'Selector not found inside ' + winId + ': ' + selector };
            targetEl = sub;
          } catch (e) {
            return { ok: false, text: 'Invalid selector: ' + selector };
          }
        }
        const text = (targetEl.innerText || targetEl.textContent || '').replace(/\n{3,}/g, '\n\n').trim().slice(0, 2400);
        return {
          ok: true,
          text: text || '(empty)',
          data: { winId, length: text.length },
        };
      }

      function tokenize(line) {
        const out = [];
        let cur = '';
        let q = null;
        for (let i = 0; i < line.length; i++) {
          const ch = line[i];
          if (q) {
            if (ch === '\\' && i + 1 < line.length) { cur += line[++i]; continue; }
            if (ch === q) { q = null; continue; }
            cur += ch;
          } else if (ch === '"' || ch === "'") {
            q = ch;
          } else if (/\s/.test(ch)) {
            if (cur) { out.push(cur); cur = ''; }
          } else {
            cur += ch;
          }
        }
        if (cur) out.push(cur);
        return out;
      }

      const OS_HELP = [
        'os windows                              list all TinCan apps & open/closed state',
        'os open <app>                           open & focus an app window (tv, workstation, nodes, arena, …)',
        'os close <app>                          close/minimize an app window',
        'os maximize <app>                       maximize or restore an app window',
        'os popout <app>                         pop out an app into its own browser window',
        'os new <app>                            open a fresh parallel window instance',
        'os inspect <app>                        list every visible button, tab, input & dropdown with @refs',
        'os click <app> "<label|#id|@ref>"       click any button/tab inside <app>',
        'os type <app> "<label|#id|@ref>" "<tx>" type into an input/textarea inside <app>',
        'os select <app> "<label|#id|@ref>" "<o>" pick a dropdown option inside <app>',
        'os read <app> [selector]                read visible text from <app>',
      ].join('\n');

      function exec(cmdLine) {
        const parts = tokenize(String(cmdLine || '').trim());
        if (parts.length && parts[0].toLowerCase() === 'os') parts.shift();
        const sub = (parts[0] || 'help').toLowerCase();
        if (sub === 'help' || sub === '-h' || sub === '--help') return { ok: true, text: OS_HELP };
        if (sub === 'windows' || sub === 'ls' || sub === 'list' || sub === 'apps') return listWindows();
        if (sub === 'open' || sub === 'show') return openWindow(parts[1]);
        if (sub === 'close' || sub === 'hide' || sub === 'min' || sub === 'minimize') return closeWindow(parts[1]);
        if (sub === 'focus') return focusWindow(parts[1]);
        if (sub === 'maximize' || sub === 'max' || sub === 'restore') return maximizeWin(parts[1]);
        if (sub === 'popout' || sub === 'pop-out' || sub === 'detach') return popoutWin(parts[1]);
        if (sub === 'new' || sub === 'instance') return newInstance(parts[1]);
        if (sub === 'inspect' || sub === 'buttons' || sub === 'controls') return inspectWindow(parts[1]);
        if (sub === 'click' || sub === 'press') return clickControl(parts[1], parts.slice(2).join(' '));
        if (sub === 'type' || sub === 'fill' || sub === 'input') return typeControl(parts[1], parts[2], parts.slice(3).join(' '));
        if (sub === 'select' || sub === 'choose') return selectControl(parts[1], parts[2], parts.slice(3).join(' '));
        if (sub === 'read' || sub === 'text') return readWindow(parts[1], parts.slice(2).join(' '));
        return { ok: false, text: 'Unknown os subcommand "' + sub + '". Run `os help` for usage.' };
      }

      // Live browser <-> server bridge loop so PTY harnesses (`tincan-os`) can drive this tab.
      let bridgeStarted = false;
      function startBridgeLoop() {
        if (bridgeStarted || typeof fetch !== 'function' || typeof window === 'undefined') return;
        if (window.location && window.location.protocol === 'file:') return;
        bridgeStarted = true;
        const getPeer = () => (typeof myPeerId !== 'undefined' && myPeerId) || localStorage.getItem('tincan_peer_id') || 'default';
        async function pump() {
          while (bridgeStarted) {
            try {
              const peer = getPeer();
              const r = await fetch('/api/os/poll?peer_id=' + encodeURIComponent(peer), { cache: 'no-store' });
              if (r.ok) {
                const d = await r.json();
                const items = (d && Array.isArray(d.commands)) ? d.commands : [];
                for (const item of items) {
                  let res;
                  try { res = exec(item.command); }
                  catch (e) { res = { ok: false, text: String(e && e.message ? e.message : e) }; }
                  fetch('/api/os/result', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ req_id: item.req_id, ok: !!res.ok, text: res.text || '', data: res.data || null }),
                  }).catch(() => {});
                }
              } else {
                await new Promise((res) => setTimeout(res, 2500));
              }
            } catch (e) {
              await new Promise((res) => setTimeout(res, 3000));
            }
          }
        }
        setTimeout(() => { pump().catch(() => {}); }, 800);
      }

      if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
        window.addEventListener('load', startBridgeLoop);
      }

      return {
        version: 1,
        resolveWindowId,
        listWindows,
        open: openWindow,
        close: closeWindow,
        focus: focusWindow,
        maximize: maximizeWin,
        popout: popoutWin,
        newInstance,
        inspect: inspectWindow,
        click: clickControl,
        type: typeControl,
        select: selectControl,
        read: readWindow,
        exec,
        startBridgeLoop,
      };
    })();
"""


def apply_os_bridge(html: str) -> str:
    """Inject OS bridge CSS & JS into Mesh OS HTML (idempotent)."""
    if OS_BRIDGE_CSS_SLOT in html:
        html = html.replace(OS_BRIDGE_CSS_SLOT, OS_BRIDGE_CSS, 1)
    elif "tc-os-agent-ring" not in html and "</style>" in html:
        html = html.replace("</style>", OS_BRIDGE_CSS + "\n  </style>", 1)
    if OS_BRIDGE_JS_SLOT in html:
        html = html.replace(OS_BRIDGE_JS_SLOT, OS_BRIDGE_JS, 1)
    elif "window.TinCanOS = (" not in html and "</body>" in html:
        html = html.replace("</body>", f"  <script>\n{OS_BRIDGE_JS}\n  </script>\n</body>", 1)
    return html
