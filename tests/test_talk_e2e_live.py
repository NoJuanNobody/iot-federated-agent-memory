"""Opaque-box 4-tier live E2E test suite for TinCan Talk Unified (Aeonik Celadon & Ink).

Covers all 14 Feature Inventory items (`PROJECT.md` F1-F14) and acceptance criteria
across:
  - Tier 1: Happy-path HTTP backend + live headless Chromium UI features
  - Tier 2: Boundary, cap, deduplication, validation (400/403), XSS & responsive checks
  - Tier 3: Cross-feature multi-peer workflows & Pop-Out PiP stage transfer
  - Tier 4: Realistic multi-peer engineering huddle, layout/console invariants & PNG QA

Isolation:
  - Spawns `server.py` on `127.0.0.1:<free_port>` with isolated `HOME`, `TINCAN_DATA_DIR`,
    `TINCAN_CONFIG_DIR`, `AGENT_SPACES_DIR`, `TINCAN_LOCAL_NODE=1`, `TINCAN_OFFLINE=1`,
    and `TINCAN_S3_DISABLED=1` so user `~/.tin-can`, `~/.tincan`, and repo DBs are
    never touched.
  - Preserves parent `HOME` when invoking Node Playwright so cached Chromium binaries
    remain reachable.
"""

from __future__ import annotations

import json
import os
import shutil
import site
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http_request(
    url: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    timeout: float = 8.0,
) -> tuple[int, dict[str, Any], dict[str, str]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers: dict[str, str] = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    elif method in ("POST", "PUT", "PATCH"):
        data = b""
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            body = json.loads(raw) if raw.strip() else {}
            return int(resp.status), body, resp_headers
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        resp_headers = {k.lower(): v for k, v in err.headers.items()}
        try:
            body = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError:
            body = {"raw": raw}
        return int(err.code), body, resp_headers


def _register_peer(
    base_url: str,
    peer_id: str,
    display_name: str,
    room: str,
    *,
    has_video: bool = False,
    has_audio: bool = False,
    has_screen: bool = False,
) -> dict[str, Any]:
    status, body, _ = _http_request(
        f"{base_url}/api/webrtc/register",
        method="POST",
        payload={
            "peer_id": peer_id,
            "display_name": display_name,
            "room": room,
            "has_video": has_video,
            "has_audio": has_audio,
            "has_screen": has_screen,
        },
    )
    assert status == 200, f"register failed ({status}): {body}"
    return body


def _send_signal(
    base_url: str,
    *,
    sender: str,
    signal_type: str,
    room: str,
    payload: dict[str, Any],
    receiver: str = "*",
) -> dict[str, Any]:
    status, body, _ = _http_request(
        f"{base_url}/api/webrtc/signal",
        method="POST",
        payload={
            "from": sender,
            "to": receiver,
            "type": signal_type,
            "room": room,
            "payload": payload,
        },
    )
    assert status == 200, f"signal {signal_type} failed ({status}): {body}"
    return body


def _reaction_count(reactions: dict[str, Any], msg_id: str, emoji: str) -> int:
    """Normalize reaction count across int or {count, senders} payload shapes."""
    msg_reactions = reactions.get(msg_id) or {}
    entry = msg_reactions.get(emoji)
    if entry is None:
        return 0
    if isinstance(entry, int):
        return entry
    if isinstance(entry, dict):
        if "count" in entry:
            return int(entry["count"])
        if "senders" in entry and isinstance(entry["senders"], list):
            return len(entry["senders"])
    if isinstance(entry, list):
        return len(entry)
    raise AssertionError(f"Unexpected reaction entry shape for {msg_id}/{emoji}: {entry!r}")


def _msg_fields(m: dict[str, Any]) -> dict[str, Any]:
    """Normalize chat history message dict across flat entries and signal envelopes."""
    payload = m.get("payload")
    return payload if isinstance(payload, dict) else m


def _discover_node_and_playwright() -> tuple[str | None, str | None]:
    """Locate Node.js and a resolvable `playwright` module without mutating state."""
    node_bin = shutil.which("node")
    if not node_bin:
        return None, None

    candidates: list[str] = []
    for env_key in ("TINCAN_PLAYWRIGHT_NODE_PATH", "NODE_PATH"):
        raw = os.environ.get(env_key, "").strip()
        if raw:
            candidates.extend(part for part in raw.split(os.pathsep) if part)

    known_npx = Path("/Users/alejandrolondono/.npm/_npx/e41f203b7505f1fb/node_modules")
    if known_npx.is_dir():
        candidates.append(str(known_npx))

    npx_root = Path.home() / ".npm" / "_npx"
    if npx_root.is_dir():
        for nm in sorted(npx_root.glob("*/node_modules")):
            if str(nm) not in candidates:
                candidates.append(str(nm))

    # Also test default Node module resolution without extra NODE_PATH
    candidates.append("")

    seen: set[str] = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        if candidate and not Path(candidate).exists():
            continue
        env = os.environ.copy()
        if candidate:
            env["NODE_PATH"] = candidate
        try:
            proc = subprocess.run(
                [node_bin, "-e", "require.resolve('playwright')"],
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=8,
            )
            if proc.returncode == 0:
                return node_bin, candidate
        except Exception:
            continue
    return node_bin, None


_NODE_BIN, _PLAYWRIGHT_NODE_PATH = _discover_node_and_playwright()
_PLAYWRIGHT_READY = bool(_NODE_BIN and _PLAYWRIGHT_NODE_PATH is not None)

requires_playwright = pytest.mark.skipif(
    not _PLAYWRIGHT_READY,
    reason="Node or Playwright module unavailable",
)


@dataclass
class EphemeralServerHandle:
    base_url: str
    port: int
    root_dir: Path
    home_dir: Path
    tin_can_dir: Path
    proc: subprocess.Popen[str]
    stdout_log: Path
    stderr_log: Path

    def reset_hitl_actions(self) -> None:
        qfile = self.tin_can_dir / "pending_actions.json"
        if qfile.exists():
            qfile.unlink()

    def seed_hitl_action(
        self,
        *,
        seq: int,
        sender: str,
        sender_alias: str,
        command_text: str,
        action_type: str = "command",
        sender_role: str = "peer",
    ) -> dict[str, Any]:
        from iot_federated_agent_memory.tincan_actions import enqueue_action

        return enqueue_action(
            seq=seq,
            sender=sender,
            sender_alias=sender_alias,
            command_text=command_text,
            config_dir=str(self.tin_can_dir),
            action_type=action_type,
            sender_role=sender_role,
        )


def _start_ephemeral_server(
    root: Path,
    *,
    extra_env: dict[str, str] | None = None,
    unset_env: tuple[str, ...] = (),
) -> EphemeralServerHandle:
    port = _free_port()
    home_dir = root / "home"
    data_dir = root / "data"
    cfg_dir = root / "cfg"
    spaces_dir = root / "spaces"
    tin_can_dir = home_dir / ".tin-can"
    for d in (home_dir, data_dir, cfg_dir, spaces_dir, tin_can_dir):
        d.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env.pop("TINCAN_UPSTREAM_RELAY", None)
    env.pop("RAILWAY_VOLUME_MOUNT_PATH", None)
    # Preserve user site-packages (e.g. pynacl) while isolating HOME for ~/.tin-can.
    user_base = site.getuserbase()
    user_site = site.getusersitepackages()
    pythonpath_parts = [str(REPO_ROOT)]
    if user_site and Path(user_site).is_dir():
        pythonpath_parts.append(user_site)
    if env.get("PYTHONPATH"):
        pythonpath_parts.append(env["PYTHONPATH"])
    if user_base:
        env.setdefault("PYTHONUSERBASE", user_base)
    env.update(
        {
            "HOME": str(home_dir),
            "TINCAN_DATA_DIR": str(data_dir),
            "TINCAN_CONFIG_DIR": str(cfg_dir),
            "AGENT_SPACES_DIR": str(spaces_dir),
            "TINCAN_HOST": "127.0.0.1",
            "PORT": str(port),
            "TINCAN_LOCAL_NODE": "1",
            "TINCAN_LOCAL_ALIAS": "e2e-operator",
            "TINCAN_LOCAL_NODE_ID": "local-e2e00001",
            "TINCAN_LOCAL_TC_ADDRESS": "tc:e2e00001test",
            "TINCAN_OFFLINE": "1",
            "TINCAN_S3_DISABLED": "1",
            "PYTHONPATH": os.pathsep.join(pythonpath_parts),
            "PYTHONUNBUFFERED": "1",
        }
    )
    if extra_env:
        env.update(extra_env)
    for k in unset_env:
        env.pop(k, None)

    stdout_log = root / "server_stdout.log"
    stderr_log = root / "server_stderr.log"
    out_fh = stdout_log.open("w", encoding="utf-8")
    err_fh = stderr_log.open("w", encoding="utf-8")

    proc = subprocess.Popen(
        [sys.executable, str(REPO_ROOT / "server.py")],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=out_fh,
        stderr=err_fh,
        text=True,
    )
    out_fh.close()
    err_fh.close()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 15.0
    last_err = ""
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            out_txt = stdout_log.read_text(encoding="utf-8", errors="replace")
            err_txt = stderr_log.read_text(encoding="utf-8", errors="replace")
            pytest.fail(
                f"Ephemeral server.py exited early (code={proc.returncode}):\n"
                f"--- STDOUT ---\n{out_txt}\n--- STDERR ---\n{err_txt}"
            )
        try:
            st_id, id_body, _ = _http_request(f"{base_url}/api/local/identity", timeout=1.5)
            st_mesh, _, _ = _http_request(f"{base_url}/api/mesh/state?room=main", timeout=1.5)
            if st_id == 200 and id_body.get("local_node") is True and st_mesh == 200:
                break
            last_err = f"identity={st_id} {id_body}, mesh={st_mesh}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(0.15)
    else:
        _stop_ephemeral_server(proc)
        out_txt = stdout_log.read_text(encoding="utf-8", errors="replace")
        err_txt = stderr_log.read_text(encoding="utf-8", errors="replace")
        pytest.fail(
            f"server.py on {base_url} did not become ready within 15s ({last_err}).\n"
            f"--- STDOUT ---\n{out_txt}\n--- STDERR ---\n{err_txt}"
        )

    return EphemeralServerHandle(
        base_url=base_url,
        port=port,
        root_dir=root,
        home_dir=home_dir,
        tin_can_dir=tin_can_dir,
        proc=proc,
        stdout_log=stdout_log,
        stderr_log=stderr_log,
    )


def _stop_ephemeral_server(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=3)


@pytest.fixture(scope="module")
def live_talk_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[EphemeralServerHandle]:
    root = tmp_path_factory.mktemp("talk_e2e")
    handle = _start_ephemeral_server(root)
    try:
        yield handle
    finally:
        _stop_ephemeral_server(handle.proc)


_NODE_HARNESS_TEMPLATE = r"""
const { chromium } = require('playwright');

const payload = JSON.parse(process.env.TINCAN_PW_PAYLOAD || '{}');

function installMediaShimsScript() {
  try {
    if (!navigator.mediaDevices) {
      Object.defineProperty(navigator, 'mediaDevices', { value: {}, configurable: true });
    }
    navigator.mediaDevices.getDisplayMedia = async () => {
      const canvas = document.createElement('canvas');
      canvas.width = 960;
      canvas.height = 540;
      const ctx = canvas.getContext('2d');
      if (ctx) {
        ctx.fillStyle = '#ecf1e6';
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.fillStyle = '#111111';
        ctx.font = 'bold 28px monospace';
        ctx.fillText('TinCan E2E Screen Share Stream', 48, 88);
        ctx.strokeStyle = '#16a34a';
        ctx.lineWidth = 4;
        ctx.strokeRect(24, 24, canvas.width - 48, canvas.height - 48);
      }
      const stream = canvas.captureStream(10);
      return stream;
    };
  } catch (err) {}
}

async function waitForIdentityAndBoot(page, { timeoutMs = 15000 } = {}) {
  await page.waitForFunction(
    () => !document.documentElement.classList.contains('zen-boot'),
    null,
    { timeout: timeoutMs }
  );
  await page.waitForFunction(
    () => typeof window.isIdentityVerified === 'function' && window.isIdentityVerified() === true,
    null,
    { timeout: timeoutMs }
  );
}

async function openCommsFromMesh(page) {
  await page.evaluate(() => {
    if (window.TinCanZen && typeof window.TinCanZen.openToolById === 'function') {
      window.TinCanZen.openToolById('chat');
    } else if (typeof window.focusChatWindow === 'function') {
      window.focusChatWindow();
    }
  });
  await page.locator('#win-comms').waitFor({ state: 'visible', timeout: 10000 });
  await page.waitForFunction(() => {
    const el = document.getElementById('win-comms');
    if (!el) return false;
    const r = el.getBoundingClientRect();
    return r.width > 200 && r.height > 200;
  });
}

(async () => {
  const browser = await chromium.launch({
    headless: true,
    args: [
      '--use-fake-ui-for-media-stream',
      '--use-fake-device-for-media-stream',
      '--disable-gpu-sandbox',
    ],
  });
  const consoleErrors = [];
  const pageErrors = [];
  const server5xx = [];
  try {
    const context = await browser.newContext({
      viewport: payload.viewport || { width: 1440, height: 900 },
      colorScheme: payload.colorScheme || 'light',
    });
    await context.addInitScript(installMediaShimsScript);
    const page = await context.newPage();
    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        consoleErrors.push(msg.text());
      }
    });
    page.on('pageerror', (err) => {
      pageErrors.push(String(err && err.stack ? err.stack : err));
    });
    page.on('response', (res) => {
      if (res.status() >= 500) {
        server5xx.push({ url: res.url(), status: res.status() });
      }
    });

    const testFn = __TEST_BODY__;
    const data = await testFn({
      browser,
      context,
      page,
      payload,
      waitForIdentityAndBoot,
      openCommsFromMesh,
      consoleErrors,
      pageErrors,
      server5xx,
    });
    process.stdout.write(
      '__PW_RESULT__' + JSON.stringify({
        ok: true,
        data: data || {},
        consoleErrors,
        pageErrors,
        server5xx,
      }) + '\n'
    );
  } finally {
    await browser.close();
  }
})().catch((err) => {
  process.stderr.write(String(err && err.stack ? err.stack : err) + '\n');
  process.exit(1);
});
"""


def _run_playwright_script(
    async_fn_js: str,
    payload: dict[str, Any],
    *,
    timeout: float = 60.0,
    assert_zero_errors: bool = True,
) -> dict[str, Any]:
    """Execute an async Node Playwright function with parent HOME preserved."""
    if not _PLAYWRIGHT_READY or not _NODE_BIN:
        pytest.skip("Node or Playwright module unavailable")

    script_js = _NODE_HARNESS_TEMPLATE.replace("__TEST_BODY__", async_fn_js)
    env = os.environ.copy()
    env["HOME"] = str(Path.home())
    if _PLAYWRIGHT_NODE_PATH:
        env["NODE_PATH"] = _PLAYWRIGHT_NODE_PATH
    env["TINCAN_PW_PAYLOAD"] = json.dumps(payload)

    proc = subprocess.run(
        [_NODE_BIN, "-"],
        input=script_js,
        env=env,
        cwd=str(REPO_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout,
    )
    if proc.returncode != 0:
        pytest.fail(
            f"Playwright Node execution failed (exit={proc.returncode}):\n"
            f"--- STDOUT ---\n{proc.stdout}\n--- STDERR ---\n{proc.stderr}"
        )

    result_obj: dict[str, Any] | None = None
    for line in proc.stdout.splitlines():
        if line.startswith("__PW_RESULT__"):
            result_obj = json.loads(line[len("__PW_RESULT__"):])
            break
    assert result_obj is not None, (
        f"Missing __PW_RESULT__ marker in Playwright stdout:\n{proc.stdout}\n{proc.stderr}"
    )

    if assert_zero_errors:
        assert result_obj["consoleErrors"] == [], (
            f"Browser console.error detected: {result_obj['consoleErrors']}"
        )
        assert result_obj["pageErrors"] == [], (
            f"Uncaught pageerror detected: {result_obj['pageErrors']}"
        )
        assert result_obj["server5xx"] == [], (
            f"HTTP 5xx responses detected: {result_obj['server5xx']}"
        )
    return result_obj["data"]


# ============================================================================
# TIER 1 — Feature Coverage (Opaque-Box Happy Paths)
# ============================================================================


def test_t1_http_chat_persistence_and_threads(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t1-chat-{uuid.uuid4().hex[:8]}"
    base = live_talk_server.base_url
    _register_peer(base, "peer-test-alice", "Alice", room)
    _register_peer(base, "peer-test-bob", "Bob", room)

    root_id = f"msg-{uuid.uuid4().hex[:8]}"
    reply_id = f"msg-{uuid.uuid4().hex[:8]}"

    _send_signal(
        base,
        sender="peer-test-alice",
        signal_type="chat",
        room=room,
        payload={
            "msg_id": root_id,
            "text": "Root design note",
            "sender": "Alice",
            "channel": "architecture",
            "timestamp": 1700000001000,
            "reply_to": None,
            "thread_id": None,
        },
    )
    _send_signal(
        base,
        sender="peer-test-bob",
        signal_type="chat",
        room=room,
        payload={
            "msg_id": reply_id,
            "text": "Threaded follow-up",
            "sender": "Bob",
            "channel": "architecture",
            "timestamp": 1700000002000,
            "reply_to": {"msg_id": root_id, "sender": "Alice", "snippet": "Root design note"},
            "thread_id": root_id,
        },
    )

    st, hist, _ = _http_request(
        f"{base}/api/webrtc/chat/history?room={room}&channel=architecture&limit=100"
    )
    assert st == 200, f"GET chat history failed ({st}): {hist}"
    assert hist["room"] == room
    assert hist["channel"] == "architecture"
    assert isinstance(hist["reactions"], dict)
    msgs = hist["messages"]
    assert len(msgs) == 2
    m0 = _msg_fields(msgs[0])
    m1 = _msg_fields(msgs[1])
    assert m0["msg_id"] == root_id
    assert m0["text"] == "Root design note"
    assert m1["msg_id"] == reply_id
    rt = m1.get("reply_to")
    assert (rt.get("msg_id") if isinstance(rt, dict) else rt) == root_id
    assert m1["thread_id"] == root_id

    # Channel isolation: #main in same room has zero messages
    st_main, hist_main, _ = _http_request(
        f"{base}/api/webrtc/chat/history?room={room}&channel=main&limit=100"
    )
    assert st_main == 200
    assert hist_main["messages"] == []


def test_t1_http_reaction_aggregation(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t1-react-{uuid.uuid4().hex[:8]}"
    base = live_talk_server.base_url
    _register_peer(base, "peer-test-alice", "Alice", room)
    _register_peer(base, "peer-test-bob", "Bob", room)

    msg_id = f"m-react-{uuid.uuid4().hex[:8]}"
    _send_signal(
        base,
        sender="peer-test-alice",
        signal_type="chat",
        room=room,
        payload={
            "msg_id": msg_id,
            "text": "React to this message",
            "sender": "Alice",
            "channel": "main",
            "timestamp": 1700000010000,
        },
    )
    _send_signal(
        base,
        sender="peer-test-alice",
        signal_type="reaction",
        room=room,
        payload={"msg_id": msg_id, "channel": "main", "emoji": "🔥", "action": "add", "sender": "peer-test-alice"},
    )
    _send_signal(
        base,
        sender="peer-test-bob",
        signal_type="reaction",
        room=room,
        payload={"msg_id": msg_id, "channel": "main", "emoji": "🔥", "action": "add", "sender": "peer-test-bob"},
    )
    _send_signal(
        base,
        sender="peer-test-alice",
        signal_type="reaction",
        room=room,
        payload={"msg_id": msg_id, "channel": "main", "emoji": "👍", "action": "add", "sender": "peer-test-alice"},
    )

    st, hist, _ = _http_request(f"{base}/api/webrtc/chat/history?room={room}&channel=main")
    assert st == 200
    reactions = hist["reactions"]
    assert _reaction_count(reactions, msg_id, "🔥") == 2
    assert _reaction_count(reactions, msg_id, "👍") == 1


def test_t1_http_ephemeral_signals_not_persisted(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t1-eph-{uuid.uuid4().hex[:8]}"
    base = live_talk_server.base_url
    _register_peer(base, "peer-test-alice", "Alice", room)
    _register_peer(base, "peer-test-bob", "Bob", room)

    _send_signal(
        base,
        sender="peer-test-alice",
        signal_type="typing",
        room=room,
        payload={"channel": "main", "recipient": "*", "sender": "peer-test-alice", "is_typing": True},
    )
    _send_signal(
        base,
        sender="peer-test-alice",
        signal_type="ink_stroke",
        room=room,
        payload={"points": [[0.1, 0.2], [0.5, 0.6]], "color": "#f59e0b", "sender": "peer-test-alice", "ttl_ms": 3500},
    )

    st_sig, sig_body, _ = _http_request(
        f"{base}/api/webrtc/signals?peer_id=peer-test-bob&room={room}&since_seq=0"
    )
    assert st_sig == 200
    sig_types = [s.get("type") for s in sig_body.get("signals", [])]
    assert "typing" in sig_types
    assert "ink_stroke" in sig_types

    st_hist, hist_body, _ = _http_request(f"{base}/api/webrtc/chat/history?room={room}&channel=main")
    assert st_hist == 200
    assert hist_body["messages"] == []


def test_t1_http_hitl_actions_get_and_post(live_talk_server: EphemeralServerHandle) -> None:
    base = live_talk_server.base_url
    live_talk_server.reset_hitl_actions()
    try:
        # Benign command for `trigger` (avoids macOS `open`), `Open Gemini` only for `dismiss`.
        live_talk_server.seed_hitl_action(
            seq=101,
            sender="peer-test-harper",
            sender_alias="@harper",
            command_text="echo hitl-approved-ok",
            action_type="command",
        )
        live_talk_server.seed_hitl_action(
            seq=102,
            sender="peer-test-harper",
            sender_alias="@harper",
            command_text="Open Gemini",
            action_type="command",
        )

        st_get, body_get, _ = _http_request(f"{base}/api/actions")
        assert st_get == 200, f"GET /api/actions failed ({st_get}): {body_get}"
        assert body_get.get("status") == "ok"
        seqs = {a["seq"]: a for a in body_get.get("actions", [])}
        assert 101 in seqs and seqs[101]["status"] == "pending_approval"
        assert 102 in seqs and seqs[102]["status"] == "pending_approval"

        st_trig, body_trig, _ = _http_request(
            f"{base}/api/actions",
            method="POST",
            payload={"action": "trigger", "seq": 101},
        )
        assert st_trig == 200, f"POST /api/actions trigger failed ({st_trig}): {body_trig}"
        assert body_trig.get("status") == "ok"
        assert "hitl-approved-ok" in json.dumps(body_trig)

        st_dis, body_dis, _ = _http_request(
            f"{base}/api/actions",
            method="POST",
            payload={"action": "dismiss", "seq": 102},
        )
        assert st_dis == 200, f"POST /api/actions dismiss failed ({st_dis}): {body_dis}"
        assert body_dis.get("status") == "ok"

        st_after, body_after, _ = _http_request(f"{base}/api/actions")
        assert st_after == 200
        remaining_seqs = {a["seq"] for a in body_after.get("actions", [])}
        assert 101 not in remaining_seqs
        assert 102 not in remaining_seqs
    finally:
        live_talk_server.reset_hitl_actions()


def test_t1_http_upstream_proxy_chat_history(tmp_path: Path) -> None:
    up_handle = _start_ephemeral_server(tmp_path / "upstream")
    local_handle = None
    try:
        room = f"proxy-rm-{uuid.uuid4().hex[:6]}"
        msg_id = f"proxy-msg-{uuid.uuid4().hex[:6]}"
        _register_peer(up_handle.base_url, "peer-test-up", "UpstreamPeer", room)
        _send_signal(
            up_handle.base_url,
            sender="peer-test-up",
            signal_type="chat",
            room=room,
            payload={
                "msg_id": msg_id,
                "text": "Upstream relay history item",
                "sender": "UpstreamPeer",
                "channel": "main",
                "timestamp": 1700000020000,
            },
        )

        local_handle = _start_ephemeral_server(
            tmp_path / "local_proxy",
            extra_env={
                "TINCAN_LOCAL_NODE": "1",
                "TINCAN_UPSTREAM_RELAY": up_handle.base_url,
            },
            unset_env=("TINCAN_OFFLINE",),
        )
        st, body, hdrs = _http_request(
            f"{local_handle.base_url}/api/webrtc/chat/history?room={room}&channel=main&limit=50"
        )
        assert st == 200, f"Proxy chat history failed ({st}): {body}"
        assert hdrs.get("x-tincan-proxied") == "upstream-relay"
        msg_ids = [_msg_fields(m).get("msg_id") for m in body.get("messages", [])]
        assert msg_id in msg_ids
    finally:
        if local_handle is not None:
            _stop_ephemeral_server(local_handle.proc)
        _stop_ephemeral_server(up_handle.proc)


@requires_playwright
def test_t1_ui_mesh_zen_boot_and_focus_chat_window(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t1-boot-{uuid.uuid4().hex[:6]}"
    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
          await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);

          const beforeOpen = await page.evaluate(() => {
            const win = document.getElementById('win-comms');
            const modal = document.getElementById('accountSetupModal');
            return {
              hasWin: Boolean(win),
              hiddenInZen: !win || win.style.display === 'none' || win.classList.contains('hidden') || win.getBoundingClientRect().width === 0,
              modalHidden: !modal || modal.classList.contains('hidden') || getComputedStyle(modal).display === 'none',
            };
          });

          await openCommsFromMesh(page);
          await page.evaluate(() => {
            if (typeof window.focusChatWindow === 'function') window.focusChatWindow();
          });

          const afterOpen = await page.evaluate(() => {
            const win = document.getElementById('win-comms');
            const inp = document.getElementById('chatInput');
            const rect = win ? win.getBoundingClientRect() : { width: 0, height: 0 };
            return {
              width: rect.width,
              height: rect.height,
              hasInput: Boolean(inp),
              activeId: document.activeElement ? document.activeElement.id : '',
            };
          });

          await page.goto(`${payload.baseUrl}/comms?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await page.locator('#win-comms').waitFor({ state: 'visible', timeout: 10000 });
          const singleRoute = await page.evaluate(() => {
            const win = document.getElementById('win-comms');
            const rect = win.getBoundingClientRect();
            return {
              tcSingle: document.body.classList.contains('tc-single'),
              width: rect.width,
              height: rect.height,
            };
          });
          return { beforeOpen, afterOpen, singleRoute };
        }
        """,
        {"baseUrl": live_talk_server.base_url, "room": room, "colorScheme": "light"},
    )
    assert data["beforeOpen"]["hasWin"] is True
    assert data["beforeOpen"]["hiddenInZen"] is True
    assert data["beforeOpen"]["modalHidden"] is True
    assert data["afterOpen"]["width"] > 600
    assert data["afterOpen"]["height"] > 400
    assert data["afterOpen"]["hasInput"] is True
    assert data["afterOpen"]["activeId"] == "chatInput"
    assert data["singleRoute"]["tcSingle"] is True
    assert data["singleRoute"]["width"] > 600


@requires_playwright
def test_t1_ui_aeonik_shell_tokens_fonts_and_titlebar(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t1-aeonik-{uuid.uuid4().hex[:6]}"
    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
          await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await openCommsFromMesh(page);
          await page.evaluate(() => document.fonts.ready);

          const styleCheck = await page.evaluate(() => {
            const win = document.getElementById('win-comms');
            const msgList = document.getElementById('chatMessagesList');
            const channels = document.getElementById('chatChannelsList');
            const badgeEl = document.getElementById('chatCounterBadge');
            const sealedEl = document.getElementById('talkSealedPillBtn');
            const hdrEl = win.querySelector('.tc-talk-section-hdr');
            const timeEl = win.querySelector('.tc-talk-msg-time');
            const tofuFooterEl = document.getElementById('talkTofuFooter');
            const winCs = getComputedStyle(win);
            const msgCs = getComputedStyle(msgList);
            const chCs = getComputedStyle(channels);
            const cardEl = win.querySelector('.tc-talk-card, .tc-talk-sidebar');
            const cardBg = cardEl ? getComputedStyle(cardEl).backgroundColor : '';
            const headerText = win.innerText || '';
            return {
              dataTheme: document.documentElement.getAttribute('data-theme'),
              hasTcDark: document.body.classList.contains('tc-dark'),
              winBg: winCs.backgroundColor,
              winColor: winCs.color,
              cardBg,
              msgFont: msgCs.fontFamily,
              chFont: chCs.fontFamily,
              badgeFont: badgeEl ? getComputedStyle(badgeEl).fontFamily : '',
              sealedFont: sealedEl ? getComputedStyle(sealedEl).fontFamily : '',
              sectionHdrFont: hdrEl ? getComputedStyle(hdrEl).fontFamily : '',
              msgTimeFont: timeEl ? getComputedStyle(timeEl).fontFamily : null,
              tofuFooterFont: tofuFooterEl ? getComputedStyle(tofuFooterEl).fontFamily : '',
              hasTalkTitle: /TinCan Talk/i.test(headerText),
              hasSealedBadge: /ED25519\s*SEALED/i.test(headerText),
              hasPopOut: /Pop\s*Out\s*PiP/i.test(headerText),
            };
          });

          const sealedBtn = page.locator('#win-comms #talkSealedPillBtn, #win-comms button, #win-comms [role="button"], #win-comms span').filter({ hasText: /ED25519\s*SEALED/i }).first();
          await sealedBtn.click();
          await page.waitForTimeout(150);
          const popoverText = await page.evaluate(() => {
            const win = document.getElementById('win-comms');
            const pop = win.querySelector('[data-tofu-popover], .tc-talk-tofu-popover, [role="dialog"], [class*="tofu"][class*="pop"]');
            return pop ? pop.innerText : win.innerText;
          });
          await sealedBtn.click();

          return { styleCheck, popoverText };
        }
        """,
        {"baseUrl": live_talk_server.base_url, "room": room, "colorScheme": "light"},
    )
    sc = data["styleCheck"]
    assert sc["dataTheme"] == "light"
    assert sc["hasTcDark"] is False
    assert sc["winBg"] == "rgb(236, 241, 230)", f"Expected #ecf1e6 shell, got {sc['winBg']}"
    assert sc["winColor"] == "rgb(17, 17, 17)", f"Expected #111111 ink, got {sc['winColor']}"
    assert sc["cardBg"] in ("rgb(244, 248, 240)", "rgb(255, 255, 255)"), (
        f"Expected #f4f8f0/#ffffff card surface, got {sc['cardBg']}"
    )
    assert "inter" in sc["msgFont"].lower(), f"Expected Inter body font on #chatMessagesList, got {sc['msgFont']}"
    assert "inter" in sc["chFont"].lower(), f"Expected Inter font on #chatChannelsList, got {sc['chFont']}"
    assert "jetbrains mono" in sc["badgeFont"].lower(), f"Expected JetBrains Mono on #chatCounterBadge, got {sc['badgeFont']}"
    assert "jetbrains mono" in sc["sealedFont"].lower(), f"Expected JetBrains Mono on #talkSealedPillBtn, got {sc['sealedFont']}"
    assert "jetbrains mono" in sc["sectionHdrFont"].lower(), f"Expected JetBrains Mono on .tc-talk-section-hdr, got {sc['sectionHdrFont']}"
    assert "jetbrains mono" in sc["tofuFooterFont"].lower(), f"Expected JetBrains Mono on #talkTofuFooter, got {sc['tofuFooterFont']}"
    if sc["msgTimeFont"] is not None:
        assert "jetbrains mono" in sc["msgTimeFont"].lower(), f"Expected JetBrains Mono on .tc-talk-msg-time, got {sc['msgTimeFont']}"
    assert sc["hasTalkTitle"] is True
    assert sc["hasSealedBadge"] is True
    assert sc["hasPopOut"] is True
    assert "tc:" in data["popoverText"] or "ED25519" in data["popoverText"].upper()


@requires_playwright
def test_t1_ui_dark_mode_toggle_roundtrip(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t1-theme-{uuid.uuid4().hex[:6]}"
    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
          await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await openCommsFromMesh(page);

          const snap = () => page.evaluate(() => {
            const win = document.getElementById('win-comms');
            const cs = getComputedStyle(win);
            const btn = win.querySelector('[data-tc-theme-toggle]');
            return {
              dataTheme: document.documentElement.getAttribute('data-theme'),
              tcDark: document.body.classList.contains('tc-dark'),
              ariaPressed: btn ? btn.getAttribute('aria-pressed') : null,
              bg: cs.backgroundColor,
              color: cs.color,
            };
          });

          const lightBefore = await snap();
          const toggle = page.locator('#win-comms [data-tc-theme-toggle]').first();
          await toggle.click();
          await page.waitForFunction(() => document.documentElement.getAttribute('data-theme') === 'dark');
          const darkState = await snap();

          await toggle.click();
          await page.waitForFunction(() => document.documentElement.getAttribute('data-theme') === 'light');
          const lightAfter = await snap();

          return { lightBefore, darkState, lightAfter };
        }
        """,
        {"baseUrl": live_talk_server.base_url, "room": room, "colorScheme": "light"},
    )
    assert data["lightBefore"]["dataTheme"] == "light"
    assert data["lightBefore"]["bg"] == "rgb(236, 241, 230)"
    assert data["darkState"]["dataTheme"] == "dark"
    assert data["darkState"]["tcDark"] is True
    assert data["darkState"]["ariaPressed"] == "true"
    assert data["darkState"]["bg"] != data["lightBefore"]["bg"]
    assert data["darkState"]["color"] != data["lightBefore"]["color"]
    assert data["lightAfter"]["dataTheme"] == "light"
    assert data["lightAfter"]["tcDark"] is False
    assert data["lightAfter"]["bg"] == "rgb(236, 241, 230)"


@requires_playwright
def test_t1_ui_left_rail_channels_people_and_huddle_minibar(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t1-rail-{uuid.uuid4().hex[:6]}"
    base = live_talk_server.base_url
    _register_peer(base, "peer-test-harper", "Harper", room, has_video=True, has_audio=True)
    _register_peer(base, "peer-test-idle", "IdlePeer", room, has_video=False, has_audio=False)
    _send_signal(
        base,
        sender="peer-test-harper",
        signal_type="chat",
        room=room,
        payload={
            "msg_id": f"rail-msg-{uuid.uuid4().hex[:6]}",
            "text": "Architecture review ping from Harper",
            "sender": "Harper",
            "channel": "architecture",
            "timestamp": int(time.time() * 1000),
        },
    )

    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
          await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await openCommsFromMesh(page);

          await page.waitForFunction(() => {
            const ch = document.getElementById('chatChannelsList');
            const ppl = document.getElementById('chatPeopleList');
            const unread = document.querySelector('#chatChannelsList [data-channel="architecture"] .tc-talk-unread-pill');
            return ch && ppl
              && /architecture/i.test(ch.innerText)
              && /Harper/i.test(ppl.innerText)
              && /IdlePeer/i.test(ppl.innerText)
              && Boolean(unread);
          }, null, { timeout: 15000 });

          // Hover Harper row to verify 1-click Call button becomes visible
          const harperRow = page.locator('#chatPeopleList .tc-talk-peer-row[data-dm-peer="peer-test-harper"], #chatPeopleList .tc-talk-peer-row').filter({ hasText: /Harper/i }).first();
          await harperRow.hover();
          await page.waitForTimeout(120);

          const beforeSwitch = await page.evaluate(() => {
            const ch = document.getElementById('chatChannelsList');
            const ppl = document.getElementById('chatPeopleList');
            const win = document.getElementById('win-comms');
            const unreadEl = ch ? ch.querySelector('[data-channel="architecture"] .tc-talk-unread-pill') : null;
            const idleRow = Array.from(ppl ? ppl.querySelectorAll('.tc-talk-peer-row') : [])
              .find((r) => /IdlePeer/i.test(r.innerText || ''));
            const harperRow = ppl
              ? (ppl.querySelector('.tc-talk-peer-row[data-dm-peer="peer-test-harper"]')
                 || Array.from(ppl.querySelectorAll('.tc-talk-peer-row')).find((r) => /Harper/i.test(r.innerText || '')))
              : null;
            const callBtn = harperRow ? harperRow.querySelector('.tc-talk-peer-call-btn, button') : null;
            const callBtnVisible = Boolean(
              callBtn && getComputedStyle(callBtn).display !== 'none' && callBtn.getBoundingClientRect().width > 0
            );
            return {
              channelsText: ch.innerText,
              peopleText: ppl.innerText,
              archUnreadText: unreadEl ? (unreadEl.innerText || '').trim() : '',
              idleRowText: idleRow ? (idleRow.innerText || '') : '',
              hoverCallVisible: callBtnVisible,
              hoverCallText: callBtn ? (callBtn.innerText || '').trim() : '',
              hasTofuFooter: /TOFU|Relay:/i.test(win.innerText),
            };
          });

          const archItem = page.locator('#chatChannelsList [data-channel="architecture"], #chatChannelsList button, #chatChannelsList div, #chatChannelsList li').filter({ hasText: /#?architecture/i }).first();
          await archItem.click();

          await page.waitForFunction(() => {
            const list = document.getElementById('chatMessagesList');
            const banner = document.getElementById('chatActiveTargetBanner');
            return list && banner && /architecture/i.test(banner.innerText) && /Architecture review ping from Harper/.test(list.innerText);
          }, null, { timeout: 10000 });

          const huddleBtn = page.locator('#win-comms #talkCtxHuddleBtn, #win-comms button').filter({ hasText: /Huddle/i }).first();
          await huddleBtn.click();
          await page.waitForFunction(() => {
            const dock = document.getElementById('talkHuddleMiniDock');
            return dock && !dock.classList.contains('hidden') && dock.getBoundingClientRect().height > 20;
          }, null, { timeout: 8000 });

          // Open and verify device switcher control & popover inside #talkHuddleMiniDock
          const devPickerBtn = page.locator('#talkHuddleMiniDock #talkDevicePickerBtn, #talkHuddleMiniDock button[title*="device" i]').first();
          const hasDevBtn = (await devPickerBtn.count()) > 0;
          let devicePopoverVisible = false;
          let hasMicAndCamSelect = false;
          if (hasDevBtn) {
            await devPickerBtn.click();
            await page.waitForTimeout(150);
            const devInfo = await page.evaluate(() => {
              const pop = document.getElementById('talkDevicePopover');
              const mic = document.getElementById('talkMicDeviceSelect');
              const cam = document.getElementById('talkCamDeviceSelect');
              return {
                visible: Boolean(pop && !pop.classList.contains('hidden') && getComputedStyle(pop).display !== 'none'),
                hasSelects: Boolean(mic && cam),
              };
            });
            devicePopoverVisible = devInfo.visible;
            hasMicAndCamSelect = devInfo.hasSelects;
            await page.evaluate(() => {
              if (typeof window.toggleTalkDevicePopover === 'function') window.toggleTalkDevicePopover(false);
            });
          }

          const miniBar = await page.evaluate(() => {
            const dock = document.getElementById('talkHuddleMiniDock');
            const txt = dock ? (dock.innerText || '') : '';
            const visible = Boolean(dock && !dock.classList.contains('hidden') && dock.getBoundingClientRect().height > 20);
            const hasMic = /\bMIC\b/.test(txt);
            const hasEar = /\bEAR\b/.test(txt);
            const hasCam = /\bCAM\b/.test(txt);
            const hasScr = /\bSCR\b/.test(txt);
            const hasEnd = /\bEND\b/.test(txt);
            return { visible, hasMic, hasEar, hasCam, hasScr, hasEnd };
          });

          return {
            beforeSwitch,
            miniBar,
            deviceSwitcher: { hasDevBtn, devicePopoverVisible, hasMicAndCamSelect },
          };
        }
        """,
        {"baseUrl": base, "room": room, "colorScheme": "light"},
    )
    for ch in ("main", "architecture", "cyberspace", "arena"):
        assert ch in data["beforeSwitch"]["channelsText"].lower()
    assert data["beforeSwitch"]["archUnreadText"].isdigit() and int(data["beforeSwitch"]["archUnreadText"]) >= 1, (
        f"Expected #architecture unread badge >= 1, got {data['beforeSwitch']['archUnreadText']!r}"
    )
    assert "harper" in data["beforeSwitch"]["peopleText"].lower()
    assert "idlepeer" in data["beforeSwitch"]["peopleText"].lower()
    assert "IDLE" in data["beforeSwitch"]["idleRowText"], (
        f"Expected IDLE badge on IdlePeer row, got {data['beforeSwitch']['idleRowText']!r}"
    )
    assert data["beforeSwitch"]["hoverCallVisible"] is True
    assert "call" in data["beforeSwitch"]["hoverCallText"].lower()
    assert data["beforeSwitch"]["hasTofuFooter"] is True
    assert all(data["miniBar"].values()), f"Missing Huddle Mini-Bar controls inside #talkHuddleMiniDock: {data['miniBar']}"
    assert data["deviceSwitcher"]["hasDevBtn"] is True
    assert data["deviceSwitcher"]["devicePopoverVisible"] is True
    assert data["deviceSwitcher"]["hasMicAndCamSelect"] is True


@requires_playwright
def test_t1_ui_collapsible_stage_ink_and_controls(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t1-stage-{uuid.uuid4().hex[:6]}"
    base = live_talk_server.base_url
    _register_peer(base, "peer-test-observer", "Observer", room)

    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
          await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await openCommsFromMesh(page);

          const huddleBtn = page.locator('#win-comms #talkCtxHuddleBtn, #win-comms button').filter({ hasText: /Huddle/i }).first();
          await huddleBtn.click();

          const shareBtn = page.locator('#win-comms #talkCtxShareBtn, #win-comms #talkDockScrBtn').first();
          await shareBtn.click();

          await page.waitForFunction(() => {
            const st = document.getElementById('screenShareStage');
            return st && !st.classList.contains('hidden') && st.getBoundingClientRect().height > 80;
          }, null, { timeout: 10000 });

          const frozenIds = await page.evaluate(() => {
            const ids = [
              'screenShareStage', 'screenShareContainer', 'remoteScreenVideo',
              'screenPointerOverlay', 'togglePeerClicksBtn', 'localVideo',
              'remoteVideo', 'roomPeersGrid', 'callStatusBadge',
              'cursorSyncBadge', 'muteBtn', 'camBtn', 'stopScreenBtn',
            ];
            return Object.fromEntries(ids.map((id) => [id, Boolean(document.getElementById(id))]));
          });

          const peerClicksBefore = await page.locator('#togglePeerClicksBtn').innerText();
          await page.locator('#togglePeerClicksBtn').click();
          const peerClicksAfter = await page.locator('#togglePeerClicksBtn').innerText();

          // Toggle Ink mode & draw stroke across stage overlay/canvas
          const inkBtn = page.locator('#win-comms #talkInkBtn, #win-comms button').filter({ hasText: /\bInk\b/i }).first();
          await inkBtn.click();
          const overlay = page.locator('#screenPointerOverlay');
          const box = await overlay.boundingBox();
          if (box && box.width > 20 && box.height > 20) {
            await page.mouse.move(box.x + box.width * 0.25, box.y + box.height * 0.35);
            await page.mouse.down();
            await page.mouse.move(box.x + box.width * 0.65, box.y + box.height * 0.55, { steps: 6 });
            await page.mouse.up();
          }
          await page.waitForTimeout(250);

          const activeRoom = await page.evaluate(() => {
            const r = document.getElementById('roomInput');
            return r && r.value ? String(r.value).trim() : '';
          });

          const inkPixels = await page.evaluate(() => {
            const canvases = Array.from(document.querySelectorAll('#screenShareStage canvas'));
            let nonZero = 0;
            for (const c of canvases) {
              const ctx = c.getContext('2d');
              if (!ctx || c.width === 0 || c.height === 0) continue;
              const img = ctx.getImageData(0, 0, c.width, c.height).data;
              for (let i = 3; i < img.length; i += 4) {
                if (img[i] > 0) { nonZero++; break; }
              }
            }
            return { canvasCount: canvases.length, nonZero };
          });

          // Trigger floating reaction if stage reaction pill exists
          const reactStageBtn = page.locator('#screenShareStage button, #win-comms [data-stage-reaction]').filter({ hasText: /🔥|👍/ }).first();
          if (await reactStageBtn.count()) {
            await reactStageBtn.click();
          }

          const stopShareBtn = page.locator('#win-comms #talkCtxShareBtn').filter({ hasText: /Stop\s*Share/i }).first();
          if (await stopShareBtn.count()) {
            await stopShareBtn.click();
          } else {
            await page.locator('#win-comms #talkDockScrBtn, #win-comms #talkDockEndBtn').first().click();
          }
          await page.waitForTimeout(200);
          return { frozenIds, peerClicksBefore, peerClicksAfter, inkPixels, activeRoom };
        }
        """,
        {"baseUrl": base, "room": room, "colorScheme": "light"},
    )
    missing = [k for k, v in data["frozenIds"].items() if not v]
    assert not missing, f"Missing frozen stage/video DOM IDs: {missing}"
    assert data["peerClicksBefore"] != data["peerClicksAfter"]
    assert data["inkPixels"]["canvasCount"] >= 1
    assert data["inkPixels"]["nonZero"] >= 1, "Ink stroke did not draw pixels onto stage canvas"

    # Also verify ink_stroke signal was emitted over relay in the active room
    active_room = (data.get("activeRoom") or "").strip() or room
    st_sig, sig_body, _ = _http_request(
        f"{base}/api/webrtc/signals?peer_id=peer-test-observer&room={urllib.parse.quote(active_room)}&since_seq=0"
    )
    assert st_sig == 200
    assert any(s.get("type") == "ink_stroke" for s in sig_body.get("signals", []))


@requires_playwright
def test_t1_ui_composer_slash_mention_and_stream(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t1-comp-{uuid.uuid4().hex[:6]}"
    base = live_talk_server.base_url
    _register_peer(base, "peer-test-harper", "Harper", room, has_audio=True)

    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
          await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await openCommsFromMesh(page);

          await page.waitForFunction(() => {
            const ppl = document.getElementById('chatPeopleList');
            return ppl && /Harper/i.test(ppl.innerText);
          }, null, { timeout: 12000 });

          const input = page.locator('#chatInput');
          await input.click();
          await input.fill('/');
          await input.dispatchEvent('input');
          await page.waitForFunction(() => {
            const sp = document.getElementById('talkSlashPalette');
            return sp && !sp.classList.contains('hidden') && sp.innerText.includes('/call');
          }, null, { timeout: 5000 });
          const slashText = await page.locator('#talkSlashPalette').innerText();

          await input.fill('');
          await input.type('@h');
          await page.waitForFunction(() => {
            const mp = document.getElementById('talkMentionPalette');
            return mp && !mp.classList.contains('hidden') && /harper/i.test(mp.innerText || '');
          }, null, { timeout: 5000 });
          const mentionText = await page.locator('#talkMentionPalette').innerText();

          await input.fill('');
          await input.type('Line 1');
          await page.keyboard.press('Shift+Enter');
          await input.type('Line 2');
          const midValue = await input.inputValue();
          const sentPrematurely = await page.evaluate(() =>
            /Line 1/.test(document.getElementById('chatMessagesList').innerText)
          );

          await page.keyboard.press('Enter');
          await page.waitForFunction(() => {
            const list = document.getElementById('chatMessagesList');
            return list && /Line 1/.test(list.innerText) && /Line 2/.test(list.innerText);
          }, null, { timeout: 10000 });

          // Hover message to check quick actions
          const msgEl = page.locator('#chatMessagesList .tc-talk-msg-row, #chatMessagesList').locator('text=Line 1').first();
          await msgEl.hover();
          await page.waitForTimeout(120);
          const winAfterHover = await page.evaluate(() => {
            const list = document.getElementById('chatMessagesList');
            const act = list ? list.querySelector('.tc-talk-msg-actions') : null;
            return act ? (act.innerText || '') : (list ? list.innerText : '');
          });

          const badgeText = await page.locator('#chatCounterBadge').innerText();

          // Reload page and confirm persistence from history / localStorage
          await page.reload({ waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await openCommsFromMesh(page);
          await page.waitForFunction(() => {
            const list = document.getElementById('chatMessagesList');
            return list && /Line 1/.test(list.innerText) && /Line 2/.test(list.innerText);
          }, null, { timeout: 10000 });

          return {
            hasSlashCmds: ['/call', '/huddle', '/screen', '/say', '/ask', '/hand'].every((c) => slashText.includes(c)),
            hasMentionHarper: /harper/i.test(mentionText),
            midValue,
            sentPrematurely,
            badgeText,
            winAfterHover,
          };
        }
        """,
        {"baseUrl": base, "room": room, "colorScheme": "light"},
    )
    assert data["hasSlashCmds"] is True
    assert data["hasMentionHarper"] is True
    assert "\n" in data["midValue"]
    assert data["sentPrematurely"] is False
    assert "0 messages" not in data["badgeText"].lower()
    hover_txt = data["winAfterHover"].lower()
    assert "reply" in hover_txt, f"Expected Reply quick-action on hover: {data['winAfterHover']!r}"
    assert "thread" in hover_txt, f"Expected Thread quick-action on hover: {data['winAfterHover']!r}"
    assert any(tok in hover_txt for tok in ("react", "👍")), (
        f"Expected reaction quick-action on hover: {data['winAfterHover']!r}"
    )

    st_hist, hist, _ = _http_request(f"{base}/api/webrtc/chat/history?room={room}&channel=main")
    assert st_hist == 200
    assert any("Line 1\nLine 2" in (_msg_fields(m).get("text") or "") for m in hist["messages"])


@requires_playwright
def test_t1_ui_huddle_thread_drawer(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t1-thread-{uuid.uuid4().hex[:6]}"
    base = live_talk_server.base_url

    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
          await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await openCommsFromMesh(page);

          const threadBtn = page.locator('#win-comms button').filter({ hasText: /\bThread\b/i }).first();
          await threadBtn.click();

          await page.waitForFunction(() => /HUDDLE THREAD/i.test(document.getElementById('win-comms').innerText));

          const drawerRect = await page.evaluate(() => {
            const win = document.getElementById('win-comms');
            const drawer = win.querySelector('#talkThreadDrawer, [data-thread-drawer], .tc-talk-thread, .tc-talk-drawer, aside:last-of-type');
            return drawer ? drawer.getBoundingClientRect() : null;
          });

          const drawerInput = page.locator(
            '#win-comms #talkThreadInput, #win-comms #talkThreadDrawer input, #win-comms #talkThreadDrawer textarea, #win-comms [data-thread-drawer] input, #win-comms [data-thread-drawer] textarea, #win-comms .tc-talk-thread input, #win-comms .tc-talk-thread textarea, #win-comms .tc-talk-drawer input, #win-comms .tc-talk-drawer textarea, #win-comms aside:last-of-type input, #win-comms aside:last-of-type textarea'
          ).first();
          await drawerInput.fill('Thread note persisted via drawer');
          await drawerInput.press('Enter');

          await page.waitForFunction(() =>
            /Thread note persisted via drawer/.test(document.getElementById('win-comms').innerText)
          , null, { timeout: 10000 });

          const closeBtn = page.locator(
            '#win-comms #talkThreadDrawer button, #win-comms [data-thread-drawer] button, #win-comms .tc-talk-thread button, #win-comms .tc-talk-drawer button, #win-comms aside:last-of-type button'
          ).filter({ hasText: /×|✕|Close/i }).first();
          await closeBtn.click();
          await page.waitForTimeout(150);

          const drawerVisibleAfterClose = await page.evaluate(() => {
            const win = document.getElementById('win-comms');
            const drawer = win.querySelector('#talkThreadDrawer, [data-thread-drawer], .tc-talk-thread, .tc-talk-drawer, aside:last-of-type');
            if (!drawer) return false;
            const r = drawer.getBoundingClientRect();
            return r.width > 10 && getComputedStyle(drawer).display !== 'none';
          });

          return { drawerRect, drawerVisibleAfterClose };
        }
        """,
        {"baseUrl": base, "room": room, "colorScheme": "light"},
    )
    assert data["drawerRect"] is not None
    assert 200 <= data["drawerRect"]["width"] <= 340
    assert data["drawerVisibleAfterClose"] is False

    st_hist, hist, _ = _http_request(f"{base}/api/webrtc/chat/history?room={room}&channel=main")
    assert st_hist == 200
    matching = [
        m for m in hist["messages"]
        if "Thread note persisted via drawer" in (_msg_fields(m).get("text") or "")
    ]
    assert len(matching) == 1
    assert _msg_fields(matching[0]).get("thread_id"), "Expected non-null thread_id on drawer reply"


@requires_playwright
@pytest.mark.parametrize("deep_link_suffix", ["#call", "?call=1", "?mode=video"])
def test_t1_ui_deep_links_expand_stage(
    live_talk_server: EphemeralServerHandle,
    deep_link_suffix: str,
) -> None:
    room = f"t1-dl-{uuid.uuid4().hex[:6]}"
    if deep_link_suffix.startswith("?"):
        target_url = f"{live_talk_server.base_url}/mesh?room={room}&{deep_link_suffix[1:]}"
    else:
        target_url = f"{live_talk_server.base_url}/mesh?room={room}{deep_link_suffix}"

    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot }) => {
          await page.goto(payload.targetUrl, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);

          await page.waitForFunction(() => {
            const win = document.getElementById('win-comms');
            if (!win) return false;
            const wr = win.getBoundingClientRect();
            if (wr.width <= 400) return false;
            const stages = ['talkVideoStageMount', 'talkLiveStageRoot', 'screenShareStage']
              .map((id) => document.getElementById(id))
              .filter(Boolean);
            return stages.some((el) => {
              const cs = getComputedStyle(el);
              const r = el.getBoundingClientRect();
              return !el.classList.contains('hidden') && cs.display !== 'none' && r.height > 40;
            });
          }, null, { timeout: 12000 });

          return await page.evaluate(() => {
            const stages = ['talkVideoStageMount', 'talkLiveStageRoot', 'screenShareStage']
              .map((id) => document.getElementById(id))
              .filter(Boolean);
            const visibleStage = stages.find((el) => {
              const cs = getComputedStyle(el);
              const r = el.getBoundingClientRect();
              return !el.classList.contains('hidden') && cs.display !== 'none' && r.height > 40;
            });
            return {
              roomVal: (document.getElementById('roomInput') || {}).value || '',
              stageHeight: visibleStage ? visibleStage.getBoundingClientRect().height : 0,
            };
          });
        }
        """,
        {"targetUrl": target_url, "colorScheme": "light"},
    )
    assert data["roomVal"] == room
    assert data["stageHeight"] > 40


# ============================================================================
# TIER 2 — Boundary & Corner Cases
# ============================================================================


def test_t2_ring_buffer_cap_200_and_limit_param(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t2-cap-{uuid.uuid4().hex[:8]}"
    base = live_talk_server.base_url
    _register_peer(base, "peer-test-cap", "CapSender", room)

    for idx in range(215):
        _send_signal(
            base,
            sender="peer-test-cap",
            signal_type="chat",
            room=room,
            payload={
                "msg_id": f"cap-{idx:03d}",
                "text": f"Message #{idx:03d}",
                "sender": "CapSender",
                "channel": "main",
                "timestamp": 1700001000000 + idx,
            },
        )

    st_all, body_all, _ = _http_request(
        f"{base}/api/webrtc/chat/history?room={room}&channel=main&limit=500"
    )
    assert st_all == 200
    msgs_all = body_all["messages"]
    assert len(msgs_all) == 200
    assert _msg_fields(msgs_all[0])["msg_id"] == "cap-015"
    assert _msg_fields(msgs_all[-1])["msg_id"] == "cap-214"

    st_10, body_10, _ = _http_request(
        f"{base}/api/webrtc/chat/history?room={room}&channel=main&limit=10"
    )
    assert st_10 == 200
    msgs_10 = body_10["messages"]
    assert len(msgs_10) == 10
    assert [_msg_fields(m)["msg_id"] for m in msgs_10] == [f"cap-{i:03d}" for i in range(205, 215)]

    for bad_limit in ("0", "abc", "-5"):
        st_bad, body_bad, _ = _http_request(
            f"{base}/api/webrtc/chat/history?room={room}&channel=main&limit={bad_limit}"
        )
        assert st_bad == 200
        assert isinstance(body_bad.get("messages"), list)


def test_t2_duplicate_msg_id_dedup(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t2-dup-{uuid.uuid4().hex[:8]}"
    base = live_talk_server.base_url
    _register_peer(base, "peer-test-dup", "DupSender", room)

    payload = {
        "msg_id": "dup-uuid-1",
        "text": "First",
        "sender": "DupSender",
        "channel": "main",
        "timestamp": 1700002000000,
    }
    _send_signal(base, sender="peer-test-dup", signal_type="chat", room=room, payload=payload)
    _send_signal(base, sender="peer-test-dup", signal_type="chat", room=room, payload={**payload, "text": "Duplicate"})

    st, body, _ = _http_request(f"{base}/api/webrtc/chat/history?room={room}&channel=main")
    assert st == 200
    assert len(body["messages"]) == 1
    assert _msg_fields(body["messages"][0])["text"] == "First"


def test_t2_reaction_toggle_and_invalid_inputs(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t2-react-{uuid.uuid4().hex[:8]}"
    base = live_talk_server.base_url
    _register_peer(base, "peer-test-a", "PeerA", room)

    _send_signal(
        base,
        sender="peer-test-a",
        signal_type="chat",
        room=room,
        payload={"msg_id": "m-tog-1", "text": "Toggle target", "sender": "PeerA", "channel": "main"},
    )
    # Add + duplicate add from same sender -> stays 1
    for _ in range(2):
        _send_signal(
            base,
            sender="peer-test-a",
            signal_type="reaction",
            room=room,
            payload={"msg_id": "m-tog-1", "channel": "main", "emoji": "👏", "action": "add", "sender": "peer-test-a"},
        )
    _, h1, _ = _http_request(f"{base}/api/webrtc/chat/history?room={room}&channel=main")
    assert _reaction_count(h1["reactions"], "m-tog-1", "👏") == 1

    # Remove / toggle drops count to 0
    _send_signal(
        base,
        sender="peer-test-a",
        signal_type="reaction",
        room=room,
        payload={"msg_id": "m-tog-1", "channel": "main", "emoji": "👏", "action": "toggle", "sender": "peer-test-a"},
    )
    _, h2, _ = _http_request(f"{base}/api/webrtc/chat/history?room={room}&channel=main")
    assert _reaction_count(h2["reactions"], "m-tog-1", "👏") == 0

    # Nonexistent msg_id does not 500
    st_ghost, _, _ = _http_request(
        f"{base}/api/webrtc/signal",
        method="POST",
        payload={
            "from": "peer-test-a",
            "type": "reaction",
            "room": room,
            "payload": {"msg_id": "does-not-exist", "channel": "main", "emoji": "🔥", "action": "add"},
        },
    )
    assert st_ghost in (200, 400)

    # Invalid POST /api/actions inputs -> 400 (never 500)
    for bad_payload in ({}, {"action": "trigger", "seq": 999999}, {"action": "unknown", "seq": 1}):
        st_act, body_act, _ = _http_request(f"{base}/api/actions", method="POST", payload=bad_payload)
        assert st_act == 400, f"Expected 400 for {bad_payload}, got {st_act}: {body_act}"


@pytest.mark.parametrize(
    ("method", "path", "payload", "expected_status"),
    [
        ("POST", "/api/webrtc/signal", {"type": "chat", "payload": {"text": "hi"}}, 400),
        ("POST", "/api/webrtc/signal", {"from": "peer-test-x"}, 400),
        ("POST", "/api/webrtc/register", {}, 400),
        ("POST", "/api/webrtc/register", {"peer_id": "peer-anon"}, 403),
        ("POST", "/api/webrtc/register", {"peer_id": "default-anon"}, 403),
        ("POST", "/api/webrtc/leave", {}, 400),
        ("GET", "/api/webrtc/signals", None, 400),
    ],
)
def test_t2_http_missing_fields_return_400(
    live_talk_server: EphemeralServerHandle,
    method: str,
    path: str,
    payload: dict[str, Any] | None,
    expected_status: int,
) -> None:
    st, body, _ = _http_request(f"{live_talk_server.base_url}{path}", method=method, payload=payload)
    assert st == expected_status, f"Expected {expected_status} on {method} {path}, got {st}: {body}"


@requires_playwright
def test_t2_ui_empty_channel_history_and_whitespace_guard(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t2-empty-{uuid.uuid4().hex[:6]}"
    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
          const outgoingChatPosts = [];
          page.on('request', (req) => {
            if (req.method() === 'POST' && req.url().includes('/api/webrtc/signal')) {
              const postData = req.postData() || '';
              if (postData.includes('"chat"')) outgoingChatPosts.push(postData);
            }
          });

          await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await openCommsFromMesh(page);

          const before = await page.evaluate(() => ({
            badge: (document.getElementById('chatCounterBadge') || {}).innerText || '',
            listText: (document.getElementById('chatMessagesList') || {}).innerText || '',
          }));

          const input = page.locator('#chatInput');
          await input.click();
          await input.fill('   ');
          await page.keyboard.press('Shift+Enter');
          await page.keyboard.type('  ');
          await page.keyboard.press('Enter');
          await page.waitForTimeout(250);

          const badgeAfter = await page.locator('#chatCounterBadge').innerText();
          return { before, badgeAfter, outgoingChatPosts };
        }
        """,
        {"baseUrl": live_talk_server.base_url, "room": room, "colorScheme": "light"},
    )
    assert "0" in data["before"]["badge"]
    assert "0" in data["badgeAfter"]
    assert data["outgoingChatPosts"] == []


@requires_playwright
def test_t2_ui_long_multiline_unicode_and_responsive_viewport(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t2-uni-{uuid.uuid4().hex[:6]}"
    long_text = (
        "日本語テスト 🚀🔥 "
        + ("Aeonik Celadon & Ink stream boundary verification. " * 10)
        + "<script>window.__xssFired=1;</script> `tc:ed25519_boundary`"
    )
    assert len(long_text) > 500

    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
          await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await openCommsFromMesh(page);

          const input = page.locator('#chatInput');
          await input.click();
          await input.fill(payload.longText);
          await page.keyboard.press('Enter');

          await page.waitForFunction(() => {
            const list = document.getElementById('chatMessagesList');
            return list && list.innerText.includes('日本語テスト');
          }, null, { timeout: 10000 });

          const msgMetrics = await page.evaluate(() => {
            const list = document.getElementById('chatMessagesList');
            return {
              xssFired: Boolean(window.__xssFired),
              hasEscapedScriptText: list.innerText.includes('<script>window.__xssFired=1;</script>'),
              overflowDelta: list.scrollWidth - list.clientWidth,
            };
          });

          await page.setViewportSize({ width: 1024, height: 768 });
          await page.evaluate(() => window.dispatchEvent(new Event('resize')));
          await page.waitForTimeout(200);

          const narrowLayout = await page.evaluate(() => {
            const win = document.getElementById('win-comms');
            const rect = win.getBoundingClientRect();
            return {
              left: rect.left,
              right: rect.right,
              docScrollWidth: document.documentElement.scrollWidth,
            };
          });

          return { msgMetrics, narrowLayout };
        }
        """,
        {"baseUrl": live_talk_server.base_url, "room": room, "longText": long_text, "colorScheme": "light"},
    )
    assert data["msgMetrics"]["xssFired"] is False
    assert data["msgMetrics"]["hasEscapedScriptText"] is True
    assert data["msgMetrics"]["overflowDelta"] <= 2
    assert data["narrowLayout"]["left"] >= 0
    assert data["narrowLayout"]["right"] <= 1024
    assert data["narrowLayout"]["docScrollWidth"] <= 1024


# ============================================================================
# TIER 3 — Cross-Feature Combinations
# ============================================================================


@requires_playwright
def test_t3_multi_peer_chat_thread_reaction_hitl_flow(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t3-combo-{uuid.uuid4().hex[:6]}"
    base = live_talk_server.base_url
    live_talk_server.reset_hitl_actions()
    _register_peer(base, "peer-test-harper", "Harper", room, has_audio=True)
    live_talk_server.seed_hitl_action(
        seq=201,
        sender="peer-test-harper",
        sender_alias="@harper",
        command_text="echo workflow-ok",
        action_type="command",
    )

    try:
        data = _run_playwright_script(
            r"""
            async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
              await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}&channel=architecture`, { waitUntil: 'domcontentloaded' });
              await waitForIdentityAndBoot(page);
              await openCommsFromMesh(page);

              const archItem = page.locator('#chatChannelsList [data-channel="architecture"], #chatChannelsList button, #chatChannelsList div, #chatChannelsList li').filter({ hasText: /#?architecture/i }).first();
              if (await archItem.count()) await archItem.click();

              // 1. Peer B typing signal
              await page.evaluate(async ({ baseUrl, room }) => {
                await fetch(`${baseUrl}/api/webrtc/signal`, {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({
                    from: 'peer-test-harper',
                    to: '*',
                    type: 'typing',
                    room,
                    payload: { channel: 'architecture', recipient: '*', sender: 'Harper', is_typing: true },
                  }),
                });
              }, { baseUrl: payload.baseUrl, room: payload.room });

              await page.waitForFunction(() => /typing/i.test(document.getElementById('win-comms').innerText), null, { timeout: 10000 });

              // 2. Peer B chat message
              await page.evaluate(async ({ baseUrl, room }) => {
                await fetch(`${baseUrl}/api/webrtc/signal`, {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({
                    from: 'peer-test-harper',
                    to: '*',
                    type: 'chat',
                    room,
                    payload: {
                      msg_id: 't3-root',
                      text: 'Review the CRDT merge patch',
                      sender: 'Harper',
                      channel: 'architecture',
                      timestamp: Date.now(),
                    },
                  }),
                });
              }, { baseUrl: payload.baseUrl, room: payload.room });

              await page.waitForFunction(() =>
                /Review the CRDT merge patch/.test(document.getElementById('chatMessagesList').innerText)
              , null, { timeout: 10000 });

              // 3. Browser user clicks Reply on Harper's message & sends reply
              const targetMsg = page.locator('#chatMessagesList').locator('text=Review the CRDT merge patch').first();
              await targetMsg.hover();
              const replyBtn = page.locator('#chatMessagesList button').filter({ hasText: /Reply/i }).first();
              await replyBtn.click();

              const input = page.locator('#chatInput');
              await input.fill('Looks solid — opening thread');
              await page.keyboard.press('Enter');
              await page.waitForFunction(() =>
                /Looks solid — opening thread/.test(document.getElementById('chatMessagesList').innerText)
              , null, { timeout: 10000 });

              // 4. Peer B sends 🔥 reaction on t3-root
              await page.evaluate(async ({ baseUrl, room }) => {
                await fetch(`${baseUrl}/api/webrtc/signal`, {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({
                    from: 'peer-test-harper',
                    to: '*',
                    type: 'reaction',
                    room,
                    payload: { msg_id: 't3-root', channel: 'architecture', emoji: '🔥', action: 'add', sender: 'peer-test-harper' },
                  }),
                });
              }, { baseUrl: payload.baseUrl, room: payload.room });

              await page.waitForFunction(() =>
                /🔥/.test(document.getElementById('chatMessagesList').innerText)
              , null, { timeout: 10000 });

              // 5. HITL card renders and user approves
              await page.waitForFunction(() =>
                /echo workflow-ok/.test(document.getElementById('win-comms').innerText)
              , null, { timeout: 12000 });

              const approveBtn = page.locator('#win-comms button').filter({ hasText: /Approve\s*&\s*Run/i }).first();
              await approveBtn.click();
              await page.waitForTimeout(300);

              return {
                streamText: await page.locator('#chatMessagesList').innerText(),
              };
            }
            """,
            {"baseUrl": base, "room": room, "colorScheme": "light"},
        )
        assert "Review the CRDT merge patch" in data["streamText"]
        assert "Looks solid — opening thread" in data["streamText"]
        assert "🔥" in data["streamText"]

        st_hist, hist, _ = _http_request(f"{base}/api/webrtc/chat/history?room={room}&channel=architecture")
        assert st_hist == 200
        replies = [
            m for m in hist["messages"]
            if "Looks solid" in (_msg_fields(m).get("text") or "")
        ]
        assert len(replies) == 1
        rt = _msg_fields(replies[0]).get("reply_to")
        assert (rt.get("msg_id") if isinstance(rt, dict) else rt) == "t3-root"

        st_act, act_body, _ = _http_request(f"{base}/api/actions")
        assert st_act == 200
        assert act_body.get("actions") == []
    finally:
        live_talk_server.reset_hitl_actions()


@requires_playwright
def test_t3_pip_stage_transfer_without_renegotiation(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t3-pip-{uuid.uuid4().hex[:6]}"
    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
          await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await openCommsFromMesh(page);

          await page.locator('#win-comms #talkCtxHuddleBtn, #win-comms button').filter({ hasText: /Huddle/i }).first().click();
          await page.locator('#win-comms #talkCtxShareBtn, #win-comms #talkDockScrBtn').first().click();
          await page.waitForFunction(() => {
            const st = document.getElementById('screenShareStage');
            return st && !st.classList.contains('hidden') && st.getBoundingClientRect().height > 80;
          }, null, { timeout: 10000 });

          await page.waitForFunction(() => {
            const lv = document.getElementById('localVideo');
            const rsv = document.getElementById('remoteScreenVideo');
            return Boolean(
              (lv && lv.srcObject && lv.srcObject.id)
              || (rsv && rsv.srcObject && rsv.srcObject.id)
            );
          }, null, { timeout: 10000 });

          await page.evaluate(() => {
            window.__stageNodeBefore = document.getElementById('screenShareStage');
            const lv = document.getElementById('localVideo');
            const rsv = document.getElementById('remoteScreenVideo');
            if (lv && lv.srcObject && lv.srcObject.id) {
              window.__streamElIdBefore = 'localVideo';
              window.__camStreamIdBefore = lv.srcObject.id;
            } else if (rsv && rsv.srcObject && rsv.srcObject.id) {
              window.__streamElIdBefore = 'remoteScreenVideo';
              window.__camStreamIdBefore = rsv.srcObject.id;
            } else {
              window.__streamElIdBefore = 'localVideo';
              window.__camStreamIdBefore = null;
            }
          });

          const popBtn = page.locator('#win-comms #talkPopOutPipBtn, #win-comms button').filter({ hasText: /Pop\s*Out\s*PiP/i }).first();
          await popBtn.click();

          await page.locator('#win-call').waitFor({ state: 'visible', timeout: 8000 });
          const pipCheck = await page.evaluate(() => {
            const winCall = document.getElementById('win-call');
            const winComms = document.getElementById('win-comms');
            const el = document.getElementById(window.__streamElIdBefore || 'localVideo');
            const afterId = el && el.srcObject ? el.srcObject.id : null;
            return {
              movedExactNode: Boolean(winCall && window.__stageNodeBefore && winCall.contains(window.__stageNodeBefore)),
              removedFromComms: Boolean(winComms && window.__stageNodeBefore && !winComms.contains(window.__stageNodeBefore)),
              hasStreamBefore: Boolean(window.__camStreamIdBefore),
              sameStreamId: Boolean(window.__camStreamIdBefore) && afterId === window.__camStreamIdBefore,
              miniBarStillInComms: /\bMIC\b|\bEND\b/i.test(winComms ? winComms.innerText : ''),
            };
          });

          // Toggle dark mode while popped out -> both windows follow
          await page.locator('#win-comms [data-tc-theme-toggle]').first().click();
          await page.waitForFunction(() => document.documentElement.getAttribute('data-theme') === 'dark');
          const darkPip = await page.evaluate(() => ({
            dataTheme: document.documentElement.getAttribute('data-theme'),
            tcDark: document.body.classList.contains('tc-dark'),
            callBg: getComputedStyle(document.getElementById('win-call')).backgroundColor,
            commsBg: getComputedStyle(document.getElementById('win-comms')).backgroundColor,
          }));

          // Dock back
          const dockBtn = page.locator('#win-call #talkDockBackBtn, #win-call button, #win-comms button').filter({ hasText: /Dock\s*Back|Dock\s*in\s*Talk|Dock/i }).first();
          if (await dockBtn.count()) {
            await dockBtn.click();
          } else {
            await popBtn.click();
          }
          await page.waitForTimeout(250);

          const dockedCheck = await page.evaluate(() => {
            const winCall = document.getElementById('win-call');
            const winComms = document.getElementById('win-comms');
            return {
              backInComms: Boolean(winComms && window.__stageNodeBefore && winComms.contains(window.__stageNodeBefore)),
              callHidden: !winCall || winCall.style.display === 'none' || winCall.classList.contains('hidden') || winCall.getBoundingClientRect().width === 0,
            };
          });

          return { pipCheck, darkPip, dockedCheck };
        }
        """,
        {"baseUrl": live_talk_server.base_url, "room": room, "colorScheme": "light"},
    )
    assert data["pipCheck"]["movedExactNode"] is True
    assert data["pipCheck"]["removedFromComms"] is True
    assert data["pipCheck"]["hasStreamBefore"] is True
    assert data["pipCheck"]["sameStreamId"] is True
    assert data["pipCheck"]["miniBarStillInComms"] is True
    assert data["darkPip"]["dataTheme"] == "dark"
    assert data["darkPip"]["tcDark"] is True
    assert data["dockedCheck"]["backInComms"] is True
    assert data["dockedCheck"]["callHidden"] is True


# ============================================================================
# TIER 4 — Real-World Application Scenario & Visual QA Screenshots
# ============================================================================


@requires_playwright
def test_t4_real_world_huddle_and_visual_qa_screenshots(
    live_talk_server: EphemeralServerHandle,
    tmp_path: Path,
) -> None:
    room = f"t4-huddle-{uuid.uuid4().hex[:6]}"
    base = live_talk_server.base_url
    live_talk_server.reset_hitl_actions()

    # Register realistic engineering huddle peers
    _register_peer(base, "peer-test-harper", "Harper", room, has_video=True, has_audio=True, has_screen=True)
    _register_peer(base, "peer-test-maya", "Maya", room, has_video=True, has_audio=True)
    _register_peer(base, "peer-test-agent", "@claude-brain", room)

    now_ms = int(time.time() * 1000)
    m1 = f"t4-m1-{uuid.uuid4().hex[:6]}"
    m2 = f"t4-m2-{uuid.uuid4().hex[:6]}"
    m3 = f"t4-m3-{uuid.uuid4().hex[:6]}"
    m4 = f"t4-m4-{uuid.uuid4().hex[:6]}"

    _send_signal(
        base,
        sender="peer-test-harper",
        signal_type="chat",
        room=room,
        payload={
            "msg_id": m1,
            "text": "Sharing the Aeonik Celadon & Ink unified Talk stage layout now.",
            "sender": "Harper",
            "channel": "architecture",
            "timestamp": now_ms - 90_000,
        },
    )
    _send_signal(
        base,
        sender="peer-test-harper",
        signal_type="chat",
        room=room,
        payload={
            "msg_id": m2,
            "text": "Notice how consecutive messages under 5m cluster cleanly without extra headers.",
            "sender": "Harper",
            "channel": "architecture",
            "timestamp": now_ms - 60_000,
        },
    )
    _send_signal(
        base,
        sender="peer-test-maya",
        signal_type="chat",
        room=room,
        payload={
            "msg_id": m3,
            "text": "Verified `GET /api/webrtc/chat/history?room=" + room + "&channel=architecture` returns 200 OK.",
            "sender": "Maya",
            "channel": "architecture",
            "timestamp": now_ms - 30_000,
        },
    )
    _send_signal(
        base,
        sender="peer-test-maya",
        signal_type="reaction",
        room=room,
        payload={"msg_id": m1, "channel": "architecture", "emoji": "🔥", "action": "add", "sender": "peer-test-maya"},
    )
    _send_signal(
        base,
        sender="peer-test-agent",
        signal_type="chat",
        room=room,
        payload={
            "msg_id": m4,
            "text": "Huddle thread summary initialized for @harper and @maya.",
            "sender": "@claude-brain",
            "channel": "architecture",
            "timestamp": now_ms - 10_000,
            "thread_id": m1,
        },
    )

    # Seed unclicked HITL card (`Open Gemini` is NEVER triggered, only rendered)
    live_talk_server.seed_hitl_action(
        seq=401,
        sender="peer-test-harper",
        sender_alias="@harper",
        command_text="Open Gemini",
        action_type="command",
    )

    screenshot_dir = Path(os.environ.get("TINCAN_E2E_SCREENSHOT_DIR") or (tmp_path / "screenshots"))
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    light_path = screenshot_dir / "talk_unified_light.png"
    dark_path = screenshot_dir / "talk_unified_dark.png"
    light_page_path = screenshot_dir / "talk_unified_light_page.png"
    dark_page_path = screenshot_dir / "talk_unified_dark_page.png"

    try:
        data = _run_playwright_script(
            r"""
            async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
              await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}&channel=architecture`, { waitUntil: 'domcontentloaded' });
              await waitForIdentityAndBoot(page);
              await openCommsFromMesh(page);
              await page.evaluate(() => document.fonts.ready);

              const archItem = page.locator('#chatChannelsList [data-channel="architecture"], #chatChannelsList button, #chatChannelsList div, #chatChannelsList li').filter({ hasText: /#?architecture/i }).first();
              if (await archItem.count()) await archItem.click();

              await page.waitForFunction(() => {
                const list = document.getElementById('chatMessagesList');
                return list && /Aeonik Celadon/.test(list.innerText) && /Harper/.test((document.getElementById('chatPeopleList') || {}).innerText || '');
              }, null, { timeout: 12000 });

              // Start Huddle + Share Screen + Open Thread Drawer + Draw Amber Ink
              await page.locator('#win-comms #talkCtxHuddleBtn, #win-comms button').filter({ hasText: /Huddle/i }).first().click();
              await page.locator('#win-comms #talkCtxShareBtn, #win-comms #talkDockScrBtn').first().click();
              await page.waitForFunction(() => {
                const st = document.getElementById('screenShareStage');
                return st && !st.classList.contains('hidden') && st.getBoundingClientRect().height > 80;
              }, null, { timeout: 10000 });

              const threadBtn = page.locator('#win-comms #talkCtxThreadBtn, #win-comms button').filter({ hasText: /\bThread\b/i }).first();
              await threadBtn.click();
              await page.waitForFunction(() => /HUDDLE THREAD/i.test(document.getElementById('win-comms').innerText));

              const inkBtn = page.locator('#win-comms #talkInkBtn, #win-comms button').filter({ hasText: /\bInk\b/i }).first();
              await inkBtn.click();
              const overlay = page.locator('#screenPointerOverlay');
              const ovBox = await overlay.boundingBox();
              if (ovBox && ovBox.width > 20 && ovBox.height > 20) {
                await page.mouse.move(ovBox.x + ovBox.width * 0.2, ovBox.y + ovBox.height * 0.4);
                await page.mouse.down();
                await page.mouse.move(ovBox.x + ovBox.width * 0.7, ovBox.y + ovBox.height * 0.6, { steps: 8 });
                await page.mouse.up();
              }
              await page.waitForTimeout(250);

              // Audit 3-column bounding boxes & non-overlap
              const layoutAudit = await page.evaluate(() => {
                const win = document.getElementById('win-comms');
                const wRect = win.getBoundingClientRect();
                const chRect = document.getElementById('chatChannelsList').getBoundingClientRect();
                const msgRect = document.getElementById('chatMessagesList').getBoundingClientRect();
                const drawer = win.querySelector('#talkThreadDrawer, [data-thread-drawer], .tc-talk-thread, .tc-talk-drawer, aside:last-of-type');
                const drRect = drawer ? drawer.getBoundingClientRect() : null;

                const requiredControls = [
                  { name: 'Pop Out PiP', sel: null, re: /Pop\s*Out\s*PiP/i },
                  { name: 'ED25519 SEALED', sel: null, re: /ED25519\s*SEALED/i },
                  { name: 'Send', sel: null, re: /\bSend\b/i },
                  { name: 'chatInput', sel: '#chatInput', re: null },
                  { name: 'Huddle', sel: null, re: /\bHuddle\b/i },
                  { name: 'Share Screen', sel: '#talkCtxShareBtn', re: /Share\s*Screen|Stop\s*Share/i },
                  { name: 'togglePeerClicksBtn', sel: '#togglePeerClicksBtn', re: null },
                  { name: 'Ink', sel: null, re: /\bInk\b/i },
                  { name: 'Fullscreen', sel: null, re: /Fullscreen/i },
                ];

                const controlBoxes = {};
                for (const item of requiredControls) {
                  let el = item.sel ? win.querySelector(item.sel) : null;
                  if (!el && item.re) {
                    el = Array.from(win.querySelectorAll('button, [role="button"], span'))
                      .find((n) => item.re.test(n.textContent || '') && n.getBoundingClientRect().width > 0);
                  }
                  const r = el ? el.getBoundingClientRect() : null;
                  controlBoxes[item.name] = r ? { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height } : null;
                }

                return {
                  winRect: { left: wRect.left, top: wRect.top, right: wRect.right, bottom: wRect.bottom, width: wRect.width, height: wRect.height },
                  leftRailRect: { left: chRect.left, right: chRect.right, width: chRect.width },
                  centerRect: { left: msgRect.left, right: msgRect.right, width: msgRect.width },
                  rightDrawerRect: drRect ? { left: drRect.left, right: drRect.right, width: drRect.width } : null,
                  controlBoxes,
                  lightTheme: document.documentElement.getAttribute('data-theme'),
                  lightBg: getComputedStyle(win).backgroundColor,
                };
              });

              await page.locator('#win-comms').screenshot({ path: payload.lightPath });
              await page.screenshot({ path: payload.lightPagePath });

              // Switch to dark mode & capture
              await page.locator('#win-comms [data-tc-theme-toggle]').first().click();
              await page.waitForFunction(() => document.documentElement.getAttribute('data-theme') === 'dark');
              await page.waitForTimeout(200);

              const darkAudit = await page.evaluate(() => {
                const win = document.getElementById('win-comms');
                return {
                  dataTheme: document.documentElement.getAttribute('data-theme'),
                  tcDark: document.body.classList.contains('tc-dark'),
                  bg: getComputedStyle(win).backgroundColor,
                };
              });

              await page.locator('#win-comms').screenshot({ path: payload.darkPath });
              await page.screenshot({ path: payload.darkPagePath });

              return { layoutAudit, darkAudit };
            }
            """,
            {
                "baseUrl": base,
                "room": room,
                "colorScheme": "light",
                "lightPath": str(light_path),
                "darkPath": str(dark_path),
                "lightPagePath": str(light_page_path),
                "darkPagePath": str(dark_page_path),
            },
            timeout=90.0,
        )

        la = data["layoutAudit"]
        wr = la["winRect"]
        assert wr["width"] >= 960 and wr["height"] >= 600
        assert wr["left"] >= 0 and wr["top"] >= 0
        assert wr["right"] <= 1440 and wr["bottom"] <= 900
        assert la["lightTheme"] == "light"
        assert la["lightBg"] == "rgb(236, 241, 230)"

        # Strict 3-column non-overlapping X order
        assert la["rightDrawerRect"] is not None
        assert la["leftRailRect"]["right"] <= la["centerRect"]["left"] + 4
        assert la["centerRect"]["right"] <= la["rightDrawerRect"]["left"] + 4

        # Every rubric control visible & inside #win-comms
        for name, box in la["controlBoxes"].items():
            assert box is not None, f"Missing required control: {name}"
            assert box["width"] > 0 and box["height"] > 0, f"Zero-size control: {name}"
            assert box["left"] >= wr["left"] - 2 and box["right"] <= wr["right"] + 2, (
                f"Control {name} clipped horizontally: {box} vs {wr}"
            )
            assert box["top"] >= wr["top"] - 2 and box["bottom"] <= wr["bottom"] + 2, (
                f"Control {name} clipped vertically: {box} vs {wr}"
            )

        assert data["darkAudit"]["dataTheme"] == "dark"
        assert data["darkAudit"]["tcDark"] is True
        assert data["darkAudit"]["bg"] != la["lightBg"]

        for png_file in (light_path, dark_path, light_page_path, dark_page_path):
            assert png_file.exists(), f"Missing screenshot: {png_file}"
            raw = png_file.read_bytes()
            assert len(raw) > 1024 and raw.startswith(PNG_MAGIC), f"Invalid PNG: {png_file}"
    finally:
        live_talk_server.reset_hitl_actions()


# ============================================================================
# TIER 5 REGRESSION TESTS — Live HTTP + Playwright (Bugs 1-9)
# ============================================================================


@pytest.mark.parametrize(
    "raw_body",
    [
        b"{bad-json",
        b"[]",
        b"123",
        b'"hello"',
    ],
)
def test_t5_http_webrtc_signal_malformed_or_non_dict_returns_400(
    live_talk_server: EphemeralServerHandle,
    raw_body: bytes,
) -> None:
    req = urllib.request.Request(
        f"{live_talk_server.base_url}/api/webrtc/signal",
        data=raw_body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            pytest.fail(f"Expected 400 for {raw_body!r}, got {resp.status}")
    except urllib.error.HTTPError as err:
        body = json.loads(err.read().decode("utf-8", errors="replace"))
        assert err.code == 400, f"Expected 400 for {raw_body!r}, got {err.code}: {body}"
        assert "error" in body


def _raw_post_with_headers(port: int, path: str, cl_headers: list[str], body: str = "{}") -> tuple[str, str]:
    cl_block = "".join(f"Content-Length: {val}\r\n" for val in cl_headers)
    raw_req = (
        f"POST {path} HTTP/1.1\r\n"
        f"Host: 127.0.0.1:{port}\r\n"
        f"Content-Type: application/json\r\n"
        f"{cl_block}"
        f"Connection: close\r\n\r\n"
        f"{body}"
    ).encode("latin-1")
    with socket.create_connection(("127.0.0.1", port), timeout=5.0) as sock:
        sock.settimeout(5.0)
        sock.sendall(raw_req)
        chunks: list[bytes] = []
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            chunks.append(chunk)
    raw_resp = b"".join(chunks).decode("utf-8", errors="replace")
    assert "\r\n\r\n" in raw_resp, f"Malformed HTTP response for {path} cl={cl_headers!r}: {raw_resp!r}"
    head, body_raw = raw_resp.split("\r\n\r\n", 1)
    return head.splitlines()[0], body_raw


@pytest.mark.parametrize("path", ["/api/webrtc/signal", "/api/webrtc/register"])
@pytest.mark.parametrize("bad_cl", ["", "abc", "-5", "+5", "1_0"])
def test_t5_http_invalid_content_length_returns_400_and_stays_healthy(
    live_talk_server: EphemeralServerHandle,
    path: str,
    bad_cl: str,
) -> None:
    status_line, body_raw = _raw_post_with_headers(live_talk_server.port, path, [bad_cl])
    assert " 400 " in status_line, f"Expected HTTP 400 for {path} Content-Length={bad_cl!r}, got {status_line!r}: {body_raw!r}"
    body = json.loads(body_raw)
    assert "Invalid Content-Length" in body.get("error", ""), f"Unexpected error payload: {body!r}"

    # Server must remain healthy after malformed Content-Length
    st_mesh, mesh_body, _ = _http_request(f"{live_talk_server.base_url}/api/mesh/state?room=main")
    assert st_mesh == 200 and isinstance(mesh_body, dict)
    reg_body = _register_peer(live_talk_server.base_url, f"peer-cl-ok-{uuid.uuid4().hex[:6]}", "CL Healthy", "main")
    assert reg_body.get("status") == "registered"


@pytest.mark.parametrize("path", ["/api/webrtc/signal", "/api/webrtc/register"])
def test_t5_http_duplicate_and_oversized_content_length_returns_error_and_stays_healthy(
    live_talk_server: EphemeralServerHandle,
    path: str,
) -> None:
    # Duplicate Content-Length headers -> 400
    dup_status, dup_body_raw = _raw_post_with_headers(live_talk_server.port, path, ["2", "2"])
    assert " 400 " in dup_status, f"Expected HTTP 400 for duplicate Content-Length on {path}, got {dup_status!r}: {dup_body_raw!r}"
    dup_body = json.loads(dup_body_raw)
    assert "Invalid Content-Length" in dup_body.get("error", ""), f"Unexpected error payload: {dup_body!r}"

    # Oversized Content-Length (> sys.maxsize / max body limit) -> 413 or 400 JSON cleanly without dropping socket
    huge_cl = "99999999999999999999"
    huge_status, huge_body_raw = _raw_post_with_headers(live_talk_server.port, path, [huge_cl])
    assert (" 413 " in huge_status or " 400 " in huge_status), (
        f"Expected HTTP 413 or 400 for oversized Content-Length on {path}, got {huge_status!r}: {huge_body_raw!r}"
    )
    huge_body = json.loads(huge_body_raw)
    assert "error" in huge_body and huge_body["error"], f"Unexpected oversized error payload: {huge_body!r}"

    # Subsequent requests return 200
    st_mesh, mesh_body, _ = _http_request(f"{live_talk_server.base_url}/api/mesh/state?room=main")
    assert st_mesh == 200 and isinstance(mesh_body, dict)
    reg_body = _register_peer(live_talk_server.base_url, f"peer-cl-huge-{uuid.uuid4().hex[:6]}", "CL Huge OK", "main")
    assert reg_body.get("status") == "registered"


@pytest.mark.parametrize("path", ["/api/webrtc/signal", "/api/webrtc/register"])
@pytest.mark.parametrize(
    ("cl_val", "expected_code"),
    [
        ("9" * 4305, 413),
        ("0" * 4305, 400),
        ("\xa05\xa0", 400),
    ],
)
def test_t5_http_extreme_digits_and_nbsp_content_length_returns_error_and_stays_healthy(
    live_talk_server: EphemeralServerHandle,
    path: str,
    cl_val: str,
    expected_code: int,
) -> None:
    status_line, body_raw = _raw_post_with_headers(live_talk_server.port, path, [cl_val], body="{bad}")
    assert f" {expected_code} " in status_line, (
        f"Expected HTTP {expected_code} for {path} len={len(cl_val)} cl={cl_val[:20]!r}, "
        f"got {status_line!r}: {body_raw!r}"
    )
    body = json.loads(body_raw)
    assert "error" in body and body["error"], f"Unexpected error payload: {body!r}"

    st_mesh, mesh_body, _ = _http_request(f"{live_talk_server.base_url}/api/mesh/state?room=main")
    assert st_mesh == 200 and isinstance(mesh_body, dict)


@pytest.mark.parametrize(
    ("cl_headers", "expected_code"),
    [
        (["99999999999999999999"], 413),
        (["abc"], 400),
        (["-5"], 400),
        (["2", "20"], 400),
    ],
)
def test_t5_http_actions_content_length_keepalive_no_desync(
    live_talk_server: EphemeralServerHandle,
    cl_headers: list[str],
    expected_code: int,
) -> None:
    cl_block = "".join(f"Content-Length: {val}\r\n" for val in cl_headers)
    pipelined_req = (
        f"POST /api/actions HTTP/1.1\r\n"
        f"Host: 127.0.0.1:{live_talk_server.port}\r\n"
        f"Content-Type: application/json\r\n"
        f"{cl_block}"
        f"Connection: keep-alive\r\n\r\n"
        f'{{"action":"dismiss"}}'
        f"GET /api/mesh/state?room=main HTTP/1.1\r\n"
        f"Host: 127.0.0.1:{live_talk_server.port}\r\n"
        f"Connection: close\r\n\r\n"
    ).encode("latin-1")

    with socket.create_connection(("127.0.0.1", live_talk_server.port), timeout=5.0) as sock:
        sock.settimeout(5.0)
        sock.sendall(pipelined_req)
        chunks: list[bytes] = []
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            chunks.append(chunk)

    raw_resp = b"".join(chunks).decode("utf-8", errors="replace")
    assert "\r\n\r\n" in raw_resp, f"Malformed HTTP response for POST /api/actions cl={cl_headers!r}: {raw_resp!r}"
    assert " 500 " not in raw_resp and " 501 " not in raw_resp, (
        f"Unexpected 500/501 desync for POST /api/actions cl={cl_headers!r}: {raw_resp!r}"
    )
    assert raw_resp.count("HTTP/") == 1, (
        f"Expected server to close keep-alive connection after 1 error response, got: {raw_resp!r}"
    )
    head, body_raw = raw_resp.split("\r\n\r\n", 1)
    assert f" {expected_code} " in head.splitlines()[0], (
        f"Expected HTTP {expected_code} for POST /api/actions cl={cl_headers!r}, got {head!r}: {body_raw!r}"
    )
    body = json.loads(body_raw)
    assert "error" in body and body["error"], f"Unexpected error payload: {body!r}"

    # Malformed JSON / non-dict on POST /api/actions must still return 400
    for bad_body in (b"{bad-json", b"[]"):
        req = urllib.request.Request(
            f"{live_talk_server.base_url}/api/actions",
            data=bad_body,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                pytest.fail(f"Expected 400 for {bad_body!r}, got {resp.status}")
        except urllib.error.HTTPError as err:
            err_payload = json.loads(err.read().decode("utf-8", errors="replace"))
            assert err.code == 400, f"Expected 400 for {bad_body!r}, got {err.code}: {err_payload}"
            assert "error" in err_payload

    # Server stays healthy for subsequent GET /api/mesh/state?room=main
    st_mesh, mesh_body, _ = _http_request(f"{live_talk_server.base_url}/api/mesh/state?room=main")
    assert st_mesh == 200 and isinstance(mesh_body, dict)


@requires_playwright
def test_t5_regressions_talk_and_moderator_live_e2e(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t5-reg-{uuid.uuid4().hex[:6]}"
    base = live_talk_server.base_url
    live_talk_server.reset_hitl_actions()

    _register_peer(base, "peer-t5-harper", "Harper", room, has_audio=True)
    _register_peer(base, "peer-t5-evil", 'Evil<img src=x onerror="window.__xssModPeer=1">', room, has_video=True)

    # Seed HITL card with leading '@' in sender_alias (Bug 9)
    live_talk_server.seed_hitl_action(
        seq=501,
        sender="peer-t5-harper",
        sender_alias="@harper",
        command_text="Open Gemini",
        action_type="command",
    )

    try:
        data = _run_playwright_script(
            r"""
            async ({ page, payload, waitForIdentityAndBoot, openCommsFromMesh }) => {
              await page.goto(`${payload.baseUrl}/mesh?room=${payload.room}&channel=architecture`, { waitUntil: 'domcontentloaded' });
              await waitForIdentityAndBoot(page);
              await openCommsFromMesh(page);

              // Seed a root + thread reply in #architecture so Bug 5 can verify thread count & drawer updates
              await page.evaluate(async ({ baseUrl, room }) => {
                await fetch(`${baseUrl}/api/webrtc/signal`, {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({
                    from: 'peer-t5-harper',
                    to: '*',
                    type: 'chat',
                    room,
                    payload: { msg_id: 'm-arch-root', text: 'Arch root msg', sender: 'Harper', channel: 'architecture', timestamp: Date.now() },
                  }),
                });
                await fetch(`${baseUrl}/api/webrtc/signal`, {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({
                    from: 'peer-t5-harper',
                    to: '*',
                    type: 'chat',
                    room,
                    payload: { msg_id: 'm-arch-thread-1', text: 'Arch thread reply', sender: 'Harper', channel: 'architecture', thread_id: 'm-arch-root', timestamp: Date.now() + 100 },
                  }),
                });
              }, { baseUrl: payload.baseUrl, room: payload.room });

              // Switch to #architecture and verify Bug 1 (Huddle preserves #roomInput)
              await page.locator('#chatChannelsList [data-channel="architecture"]').click();
              await page.waitForFunction(() => /Arch root msg/.test(document.getElementById('chatMessagesList').innerText), null, { timeout: 10000 });

              const roomBeforeHuddle = await page.locator('#roomInput').inputValue();
              await page.locator('#talkCtxHuddleBtn').click();
              await page.waitForTimeout(150);
              const roomAfterHuddle = await page.locator('#roomInput').inputValue();

              // Bug 9: HITL single '@' prefix
              await page.waitForFunction(() => /Peer Action from @harper/.test(document.getElementById('chatMessagesList').innerText), null, { timeout: 10000 });
              const hitlText = await page.locator('.tc-talk-hitl-card').first().innerText();

              // Bug 4: Dict-shaped reply_to renders cleanly + Bug 7: to: 'room' broadcast routing
              await page.evaluate(async ({ baseUrl, room }) => {
                await fetch(`${baseUrl}/api/webrtc/signal`, {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({
                    from: 'peer-t5-harper',
                    to: 'room',
                    type: 'chat',
                    room,
                    payload: {
                      msg_id: 'm-dict-reply',
                      text: 'Dict reply via room broadcast',
                      sender: 'Harper',
                      channel: 'architecture',
                      reply_to: { msg_id: 'm-unknown-root', sender: 'Harper', snippet: 'Initial architecture diagram' },
                      timestamp: Date.now() + 200,
                    },
                  }),
                });
              }, { baseUrl: payload.baseUrl, room: payload.room });

              await page.waitForFunction(() => /Dict reply via room broadcast/.test(document.getElementById('chatMessagesList').innerText), null, { timeout: 10000 });
              const replySpineText = await page.locator('.tc-talk-reply-spine').last().innerText();

              // Bug 5: Switch to #main, set reply + thread, switch back to #architecture -> stale state cleared
              await page.locator('#chatChannelsList [data-channel="main"]').click();
              await page.evaluate(() => {
                appendChatMessage('Harper', 'Main channel msg', false, Date.now(), 'channel:main', { msg_id: 'm-main-1' });
                setTalkReply('m-main-1');
                openTalkThread('m-main-1');
              });
              await page.locator('#chatChannelsList [data-channel="architecture"]').click();
              await page.waitForTimeout(150);
              const replyBannerVisibleAfterSwitch = await page.locator('#talkReplyBanner').isVisible();
              const threadBtnAfterSwitch = await page.locator('#talkCtxThreadBtn').innerText();
              const threadListAfterSwitch = await page.locator('#talkThreadList').innerText();

              // Bug 6: Direct Sealed P2P with empty peer must prompt, focus, preserve draft & not broadcast to '*'
              const directBroadcastRequests = [];
              page.on('request', (req) => {
                if (req.method() === 'POST' && req.url().includes('/api/webrtc/signal')) {
                  try {
                    const postJson = req.postDataJSON();
                    if (postJson && postJson.type === 'chat' && postJson.to === '*' && postJson.payload && postJson.payload.channel === 'direct') {
                      directBroadcastRequests.push(postJson);
                    }
                  } catch (e) {}
                }
              });
              await page.selectOption('#chatChannelSelect', 'direct');
              await page.fill('#chatDirectPeerInput', '');
              await page.fill('#chatInput', 'Draft without peer');
              await page.locator('#chatInput').press('Enter');
              await page.waitForTimeout(150);
              const emptyDirectCheck = await page.evaluate(() => ({
                draftVal: (document.getElementById('chatInput') || {}).value || '',
                focusedId: document.activeElement ? document.activeElement.id : '',
                bannerText: (document.getElementById('chatActiveTargetBanner') || {}).innerText || '',
                typingBarText: (document.getElementById('talkTypingBar') || {}).innerText || '',
              }));

              // Bug 6 (normal flow): Direct Sealed P2P dropdown + #chatDirectPeerInput
              await page.fill('#chatDirectPeerInput', 'peer-bob');
              await page.fill('#chatInput', 'Hello Bob via dropdown');
              await page.locator('#chatInput').press('Enter');
              await page.waitForFunction(() => /Hello Bob via dropdown/.test(document.getElementById('chatMessagesList').innerText), null, { timeout: 10000 });
              const directBanner = await page.locator('#chatActiveTargetBanner').innerText();

              // Bug 8: Background DM received while viewing #main persists across reload
              await page.locator('#chatChannelsList [data-channel="main"]').click();
              await page.evaluate(async ({ baseUrl, room }) => {
                await fetch(`${baseUrl}/api/webrtc/signal`, {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({
                    from: 'peer-t5-harper',
                    to: myPeerId,
                    type: 'chat',
                    room,
                    payload: {
                      msg_id: 'dm-persist-1',
                      channel: 'direct',
                      sender: 'Harper',
                      text: 'DM survives reload',
                      timestamp: Date.now() + 300,
                    },
                  }),
                });
                if (typeof pollSignals === 'function') await pollSignals(true);
              }, { baseUrl: payload.baseUrl, room: payload.room });
              await page.waitForFunction(
                (r) => (localStorage.getItem(`tincan_talk_cache_${r}_dm:peer-t5-harper`) || '').includes('DM survives reload'),
                payload.room,
                { timeout: 10000 }
              );

              await page.reload({ waitUntil: 'domcontentloaded' });
              await waitForIdentityAndBoot(page);
              await openCommsFromMesh(page);
              await page.evaluate(() => selectChatTarget('direct', 'peer-t5-harper', 'Harper'));
              const dmTextAfterReload = await page.locator('#chatMessagesList').innerText();

              // Bug 3: Moderator table escapes evil display_name (no XSS)
              await page.evaluate(async () => {
                if (typeof toggleWindow === 'function') toggleWindow('win-moderator');
                if (typeof pollMeshState === 'function') await pollMeshState(true);
              });
              await page.waitForFunction(() => /Evil/.test((document.getElementById('modMeshNodesTable') || {}).innerText || ''), null, { timeout: 10000 });
              const modXssResult = await page.evaluate(() => ({
                xssFired: Boolean(window.__xssModPeer),
                tableText: (document.getElementById('modMeshNodesTable') || {}).innerText || '',
              }));

              return {
                roomBeforeHuddle,
                roomAfterHuddle,
                hitlText,
                replySpineText,
                replyBannerVisibleAfterSwitch,
                threadBtnAfterSwitch,
                threadListAfterSwitch,
                emptyDirectCheck,
                directBroadcastCount: directBroadcastRequests.length,
                directBanner,
                dmTextAfterReload,
                modXssResult,
              };
            }
            """,
            {"baseUrl": base, "room": room, "colorScheme": "light"},
        )

        assert data["roomBeforeHuddle"] == room
        assert data["roomAfterHuddle"] == room
        assert "@harper" in data["hitlText"]
        assert "@@harper" not in data["hitlText"]
        assert data["replySpineText"] == "Replying to Harper: Initial architecture diagram"
        assert "[object Object]" not in data["replySpineText"]
        assert data["replyBannerVisibleAfterSwitch"] is False
        assert data["threadBtnAfterSwitch"] == "Thread (1)"
        assert "Arch thread reply" in data["threadListAfterSwitch"]
        assert data["directBroadcastCount"] == 0
        assert data["emptyDirectCheck"]["draftVal"] == "Draft without peer"
        assert data["emptyDirectCheck"]["focusedId"] == "chatDirectPeerInput"
        assert "Enter a Peer ID" in data["emptyDirectCheck"]["bannerText"]
        assert "Peer ID" in data["emptyDirectCheck"]["typingBarText"]
        assert "peer-bob" in data["directBanner"]
        assert "DM survives reload" in data["dmTextAfterReload"]
        assert data["modXssResult"]["xssFired"] is False
        assert "Evil" in data["modXssResult"]["tableText"]
    finally:
        live_talk_server.reset_hitl_actions()


@requires_playwright
def test_t5_standalone_call_hangup_keeps_stage_visible(live_talk_server: EphemeralServerHandle) -> None:
    room = f"t5-call-{uuid.uuid4().hex[:6]}"
    data = _run_playwright_script(
        r"""
        async ({ page, payload, waitForIdentityAndBoot }) => {
          await page.goto(`${payload.baseUrl}/call?room=${payload.room}`, { waitUntil: 'domcontentloaded' });
          await waitForIdentityAndBoot(page);
          await page.locator('#win-call').waitFor({ state: 'visible', timeout: 10000 });
          await page.waitForFunction(() => {
            const wc = document.getElementById('win-call');
            const sr = document.getElementById('talkLiveStageRoot');
            return Boolean(wc && sr && wc.contains(sr));
          }, null, { timeout: 10000 });

          const before = await page.evaluate(() => {
            const wc = document.getElementById('win-call');
            const sr = document.getElementById('talkLiveStageRoot');
            const db = document.getElementById('talkDockBackBtn');
            return {
              winCallVisible: Boolean(wc && !wc.classList.contains('hidden') && wc.getBoundingClientRect().height > 100),
              hasStage: Boolean(wc && sr && wc.contains(sr)),
              dockBackHidden: Boolean(!db || db.classList.contains('hidden') || getComputedStyle(db).display === 'none'),
            };
          });

          await page.evaluate(async () => {
            if (typeof hangupCall === 'function') await hangupCall();
          });
          await page.waitForTimeout(200);

          const after = await page.evaluate(() => {
            const wc = document.getElementById('win-call');
            const sr = document.getElementById('talkLiveStageRoot');
            const db = document.getElementById('talkDockBackBtn');
            return {
              winCallVisible: Boolean(wc && !wc.classList.contains('hidden') && wc.getBoundingClientRect().height > 100),
              hasStage: Boolean(wc && sr && wc.contains(sr)),
              dockBackHidden: Boolean(!db || db.classList.contains('hidden') || getComputedStyle(db).display === 'none'),
            };
          });

          return { before, after };
        }
        """,
        {"baseUrl": live_talk_server.base_url, "room": room, "colorScheme": "light"},
    )
    assert data["before"] == {"winCallVisible": True, "hasStage": True, "dockBackHidden": True}
    assert data["after"] == {"winCallVisible": True, "hasStage": True, "dockBackHidden": True}

