"""Integration tests for Milestone M4: SGL HTTP routes, Mesh OS / Zen Shell wiring, and Talk /skill & /loop."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import socket
import subprocess
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

import server
from iot_federated_agent_memory import mesh_os_ui, talk_unified_ui, zen_shell
from iot_federated_agent_memory.skill_graph_engine import DEFAULT_SGL_GRAPH
from iot_federated_agent_memory.skill_graph_ui import render_sgl_script
from iot_federated_agent_memory.tincan_core import TinCanIdentity


def _http_json(
    url: str,
    *,
    method: str = "GET",
    payload: Any = None,
) -> tuple[int, dict[str, Any], dict[str, str]]:
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, json.loads(raw) if raw else {}, hdrs
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        hdrs = {k.lower(): v for k, v in err.headers.items()}
        return err.code, json.loads(raw) if raw else {}, hdrs


def _http_text(url: str) -> tuple[int, str, dict[str, str]]:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=10) as resp:
        hdrs = {k.lower(): v for k, v in resp.headers.items()}
        return resp.status, resp.read().decode("utf-8"), hdrs


def _make_skill_md(name: str, desc: str = "Integration skill", author_tc: str = "", body: str = "# Guide\nRun cleanly.") -> str:
    lines = [
        "---",
        f"name: {name}",
        f"description: {desc}",
        "allowed-tools: Read, Grep",
        "version: 1.0.0",
    ]
    if author_tc:
        lines.append(f"author_tc: {author_tc}")
    lines.extend(["---", "", body, ""])
    return "\n".join(lines)


def _canonical_sha256_hex(content: str) -> str:
    """Matches skills_registry.compute_skill_digest for single-file SKILL.md."""
    payload = content.replace("\r\n", "\n").encode("utf-8")
    return hashlib.sha256(f"SKILL.md\0{len(payload)}\0".encode("utf-8") + payload).hexdigest()


def _write_contacts_json(contacts_path: Path, entries: dict[str, str]) -> None:
    contacts_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        alias: {"address": address, "pinned_at": 1730000000.0, "metadata": {}}
        for alias, address in entries.items()
    }
    contacts_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _sign_skill_digest(identity: TinCanIdentity, sha256_hex: str) -> str:
    sig_bytes = identity.signing_key.sign(sha256_hex.encode("utf-8")).signature
    return base64.b64encode(sig_bytes).decode("ascii")


@pytest.fixture()
def isolated_sgl_http(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    home_dir = tmp_path / "home"
    data_dir = tmp_path / "data"
    spaces_dir = tmp_path / "spaces"
    tin_can_dir = home_dir / ".tin-can"
    for d in (home_dir, data_dir, spaces_dir, tin_can_dir):
        d.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("HOME", str(home_dir))
    monkeypatch.setenv("TINCAN_DIR", str(tin_can_dir))
    monkeypatch.setenv("TINCAN_DATA_DIR", str(data_dir))
    monkeypatch.setenv("AGENT_SPACES_DIR", str(spaces_dir))
    monkeypatch.setenv("TINCAN_OFFLINE", "1")
    monkeypatch.setenv("TINCAN_LOCAL_NODE", "1")
    monkeypatch.delenv("TINCAN_UPSTREAM_RELAY", raising=False)
    monkeypatch.delenv("RAILWAY_VOLUME_MOUNT_PATH", raising=False)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.MeshGatewayHandler)
    port = srv.server_address[1]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        yield {
            "base_url": f"http://127.0.0.1:{port}",
            "port": port,
            "home_dir": home_dir,
            "data_dir": data_dir,
            "tin_can_dir": tin_can_dir,
            "space_root": data_dir / ".space",
        }
    finally:
        srv.shutdown()
        srv.server_close()


# ---------------------------------------------------------------------------
# 1. HTTP Route Integration Tests (server.py)
# ---------------------------------------------------------------------------


def test_sgl_single_window_route_serves_mesh_shell(isolated_sgl_http: dict[str, Any]) -> None:
    status, html_text, hdrs = _http_text(f"{isolated_sgl_http['base_url']}/sgl")
    assert status == 200
    assert "text/html" in hdrs.get("content-type", "")
    assert 'id="win-sgl"' in html_text
    assert "window.location.pathname === '/sgl'" in html_text


def test_skills_discovery_bundle_import_and_traversal_guards(isolated_sgl_http: dict[str, Any]) -> None:
    base = isolated_sgl_http["base_url"]

    st, body, _ = _http_json(f"{base}/api/skills")
    assert st == 200 and body["ok"] is True
    names = {s["name"] for s in body["skills"]}
    assert "tincan" in names

    st_b, b_body, _ = _http_json(f"{base}/api/skills/tincan")
    assert st_b == 200 and b_body["ok"] is True
    assert b_body["skill"]["meta"]["name"] == "tincan"
    assert b_body["skill"]["body"]

    st_miss, miss_body, _ = _http_json(f"{base}/api/skills/nonexistent-skill-xyz")
    assert st_miss == 404 and miss_body["ok"] is False

    st_trav, trav_body, _ = _http_json(f"{base}/api/skills/..%2Fevil")
    assert st_trav == 400 and trav_body["ok"] is False

    custom_name = "m4-custom-skill"
    md = _make_skill_md(custom_name, "Custom imported skill", body="# Custom Body\nStep 1.")
    st_imp, imp_body, _ = _http_json(
        f"{base}/api/skills/import",
        method="POST",
        payload={"name": custom_name, "content": md},
    )
    assert st_imp == 201 and imp_body["ok"] is True
    assert imp_body["skill"]["name"] == custom_name
    assert imp_body["skill"]["source"] == "space"

    st_after, after_body, _ = _http_json(f"{base}/api/skills")
    assert st_after == 200
    imported = [s for s in after_body["skills"] if s["name"] == custom_name]
    assert len(imported) == 1 and imported[0]["source"] == "space"

    st_bad, bad_body, _ = _http_json(
        f"{base}/api/skills/import",
        method="POST",
        payload={"name": "../escape", "content": md},
    )
    assert st_bad == 400 and bad_body["ok"] is False


def test_signed_skill_import_verifies_against_isolated_contacts(isolated_sgl_http: dict[str, Any]) -> None:
    base = isolated_sgl_http["base_url"]
    identity = TinCanIdentity.generate()
    contacts_file = isolated_sgl_http["tin_can_dir"] / "contacts.json"
    _write_contacts_json(contacts_file, {"trusted-m4": identity.address})

    name = "m4-signed-skill"
    md = _make_skill_md(name, "Signed M4 skill", author_tc=identity.address)
    sig_b64 = _sign_skill_digest(identity, _canonical_sha256_hex(md))

    st, body, _ = _http_json(
        f"{base}/api/skills/import",
        method="POST",
        payload={"name": name, "content": md, "sig_b64": sig_b64},
    )
    assert st == 201 and body["ok"] is True
    assert body["skill"]["trust"] in ("TOFU_PINNED", "VERIFIED")

    st_get, get_body, _ = _http_json(f"{base}/api/skills/{name}")
    assert st_get == 200
    assert get_body["skill"]["meta"]["trust"] in ("TOFU_PINNED", "VERIFIED")


def test_skills_routes_coexist_with_skill_scanner(isolated_sgl_http: dict[str, Any]) -> None:
    base = isolated_sgl_http["base_url"]

    st_scan, scan_body, _ = _http_json(f"{base}/api/skills/scan")
    assert st_scan == 200
    assert "roots" in scan_body or "skills" in scan_body or "count" in scan_body

    st_cat, cat_body, _ = _http_json(f"{base}/api/skills/catalog")
    assert st_cat == 200
    assert "skills" in cat_body

    st_dl, _, _ = _http_json(f"{base}/api/skills/download/does-not-exist")
    assert st_dl == 404


def test_sgl_graphs_plan_run_hitl_resume_and_abort(isolated_sgl_http: dict[str, Any]) -> None:
    base = isolated_sgl_http["base_url"]

    # Import a clean SAFE skill so only the explicit hitl_gate pauses the graph
    safe_md = _make_skill_md("m4-safe-skill", "Safe M4 skill")
    st_s, _, _ = _http_json(
        f"{base}/api/skills/import",
        method="POST",
        payload={"name": "m4-safe-skill", "content": safe_md},
    )
    assert st_s == 201

    # Custom graph stored in isolated .space/sgl/*.sgl.json
    sgl_dir = isolated_sgl_http["space_root"] / "sgl"
    sgl_dir.mkdir(parents=True, exist_ok=True)
    custom_graph = {
        "schema": "tincan.sgl/v1",
        "graph_id": "loop:m4-custom",
        "title": "M4 Custom Graph",
        "blast_threshold": 5,
        "max_budget_tincan": 20.0,
        "nodes": [
            {"id": "spec", "kind": "authored", "inline": "spec text"},
            {"id": "build", "kind": "skill", "skill_ref": "m4-safe-skill", "model": "gemini-brain", "trust_policy": "allow_unsigned"},
            {"id": "gate", "kind": "hitl_gate", "prompt": "Approve M4 deploy?"},
            {"id": "ship", "kind": "fan_in"},
        ],
        "edges": [
            {"id": "e1", "from": {"node": "spec", "port": "out"}, "to": {"node": "build", "port": "in"}, "kind": "data"},
            {"id": "e2", "from": {"node": "build", "port": "out"}, "to": {"node": "gate", "port": "in"}, "kind": "hitl"},
            {"id": "e3", "from": {"node": "gate", "port": "out"}, "to": {"node": "ship", "port": "in"}, "kind": "data"},
        ],
    }
    (sgl_dir / "custom.sgl.json").write_text(json.dumps(custom_graph), encoding="utf-8")

    st_g, g_body, _ = _http_json(f"{base}/api/sgl/graphs")
    assert st_g == 200 and g_body["ok"] is True
    for g in g_body["graphs"]:
        assert g["id"] and g["graph_id"] and g["id"] == g["graph_id"]
    gids = {g["graph_id"] for g in g_body["graphs"]}
    assert DEFAULT_SGL_GRAPH["graph_id"] in gids
    assert "loop:m4-custom" in gids

    # Plan valid
    st_p, p_body, _ = _http_json(
        f"{base}/api/sgl/plan",
        method="POST",
        payload={"graph_id": "loop:m4-custom"},
    )
    assert st_p == 200 and p_body["ok"] is True
    assert p_body["plan"]["graph_id"] == "loop:m4-custom"
    assert len(p_body["plan"]["merkle_root"]) >= 16

    # Plan validation errors
    st_neg, _, _ = _http_json(
        f"{base}/api/sgl/plan",
        method="POST",
        payload={"graph_id": "loop:m4-custom", "budget_cap": -1},
    )
    assert st_neg == 400

    st_empty, _, _ = _http_json(
        f"{base}/api/sgl/plan",
        method="POST",
        payload={"graph": {"schema": "tincan.sgl/v1", "graph_id": "bad", "nodes": []}},
    )
    assert st_empty == 400

    st_unk, _, _ = _http_json(
        f"{base}/api/sgl/plan",
        method="POST",
        payload={"graph_id": "loop:does-not-exist"},
    )
    assert st_unk == 404

    # Run -> PAUSED_HITL -> visible in GET /api/actions -> Approve -> COMPLETED
    st_r, r_body, _ = _http_json(
        f"{base}/api/sgl/run",
        method="POST",
        payload={"graph_id": "loop:m4-custom", "budget_cap": 20.0, "channel": "#architecture"},
    )
    assert st_r == 200 and r_body["ok"] is True
    run1 = r_body["run"]
    assert run1["status"] == "PAUSED_HITL"
    run_id_1 = run1["run_id"]

    st_act, act_body, _ = _http_json(f"{base}/api/actions")
    assert st_act == 200
    assert any(
        a.get("action_type") == "sgl_hitl" and a.get("sender_alias") == f"sgl:{run_id_1}"
        for a in act_body.get("actions", [])
    )

    st_res, res_body, _ = _http_json(
        f"{base}/api/sgl/runs/{run_id_1}/resume",
        method="POST",
        payload={"decision": "approve"},
    )
    assert st_res == 200 and res_body["ok"] is True
    assert res_body["run"]["status"] == "COMPLETED"

    # Double resume -> 400
    st_dup, _, _ = _http_json(
        f"{base}/api/sgl/runs/{run_id_1}/resume",
        method="POST",
        payload={"decision": "approve"},
    )
    assert st_dup == 400

    # Abort flow
    st_r2, r2_body, _ = _http_json(
        f"{base}/api/sgl/run",
        method="POST",
        payload={"graph_id": "loop:m4-custom"},
    )
    assert st_r2 == 200 and r2_body["run"]["status"] == "PAUSED_HITL"
    run_id_2 = r2_body["run"]["run_id"]

    st_ab, ab_body, _ = _http_json(
        f"{base}/api/sgl/runs/{run_id_2}/resume",
        method="POST",
        payload={"decision": "abort"},
    )
    assert st_ab == 200 and ab_body["run"]["status"] == "ABORTED"

    # Resume error paths
    st_miss_run, _, _ = _http_json(
        f"{base}/api/sgl/runs/sgl-missing-999/resume",
        method="POST",
        payload={"decision": "approve"},
    )
    assert st_miss_run == 404

    st_bad_dec, _, _ = _http_json(
        f"{base}/api/sgl/runs/{run_id_2}/resume",
        method="POST",
        payload={"decision": "maybe"},
    )
    assert st_bad_dec == 400

    st_bad_rid, _, _ = _http_json(
        f"{base}/api/sgl/runs/..%2Fevil/resume",
        method="POST",
        payload={"decision": "approve"},
    )
    assert st_bad_rid == 400


def test_sgl_malformed_json_and_bad_content_length(isolated_sgl_http: dict[str, Any]) -> None:
    port = isolated_sgl_http["port"]
    base = isolated_sgl_http["base_url"]

    # Non-dict JSON
    st_arr, _, _ = _http_json(f"{base}/api/sgl/plan", method="POST", payload=[1, 2, 3])
    assert st_arr == 400

    # Raw TCP malformed JSON & duplicate Content-Length
    raw_reqs = [
        b"POST /api/sgl/plan HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: 4\r\nConnection: close\r\n\r\n{bad",
        b"POST /api/sgl/plan HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: 2\r\nContent-Length: 2\r\nConnection: close\r\n\r\n{}",
        b"POST /api/sgl/plan HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: -5\r\nConnection: close\r\n\r\n",
    ]
    for raw_req in raw_reqs:
        with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
            sock.sendall(raw_req)
            resp = b""
            while True:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                resp += chunk
        status_line = resp.split(b"\r\n", 1)[0].decode("ascii", errors="replace")
        assert " 400 " in status_line

    # Server stays healthy for subsequent requests
    st_ok, body_ok, _ = _http_json(f"{base}/api/sgl/graphs")
    assert st_ok == 200 and body_ok["ok"] is True


def test_offline_proxy_and_custom_server_router_dispatch(
    isolated_sgl_http: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    base = isolated_sgl_http["base_url"]
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-dummy-key-should-not-hit-network")
    monkeypatch.setenv("TINCAN_OFFLINE", "1")

    safe_md = _make_skill_md("m4-offline-safe", "Safe offline skill")
    st_s, _, _ = _http_json(
        f"{base}/api/skills/import",
        method="POST",
        payload={"name": "m4-offline-safe", "content": safe_md},
    )
    assert st_s == 201

    dag = {
        "schema": "tincan.sgl/v1",
        "graph_id": "loop:m4-offline-check",
        "nodes": [
            {"id": "src", "kind": "authored", "inline": "hello"},
            {"id": "gen", "kind": "skill", "skill_ref": "m4-offline-safe", "model": "gemini-brain", "trust_policy": "allow_unsigned"},
        ],
        "edges": [
            {"id": "e1", "from": {"node": "src", "port": "out"}, "to": {"node": "gen", "port": "in"}, "kind": "data"},
        ],
    }
    st, body, _ = _http_json(f"{base}/api/sgl/run", method="POST", payload={"graph": dag})
    assert st == 200 and body["run"]["status"] == "COMPLETED"
    assert "[Simulated gemini-brain via offline SGL router]" in str(body["run"]["node_states"]["gen"]["output"])

    # Now inject a mock router onto server.router (distinct from _DEFAULT_ROUTER)
    dispatched: list[str] = []

    class _MockRouter:
        providers: dict[str, Any] = {}

        def route_request(self, model: str = "gemini-brain", **_kw: Any) -> dict[str, Any]:
            return {"alias": model, "provider": "mock", "model": "mock-m4", "requires_key": False, "api_key": None}

        def dispatch_completion(self, alias: str = "gemini-brain", **_kw: Any) -> dict[str, Any]:
            dispatched.append(alias)
            return {
                "id": "mock-resp-1",
                "model": alias,
                "choices": [{"message": {"role": "assistant", "content": "Mock router executed"}}],
                "usage": {"total_tokens": 10, "cost": 0.001},
            }

    monkeypatch.setattr(server, "router", _MockRouter())
    st2, body2, _ = _http_json(
        f"{base}/api/sgl/run",
        method="POST",
        payload={"graph": dag, "mutated_ids": ["gen"]},
    )
    assert st2 == 200 and body2["run"]["status"] == "COMPLETED"
    assert dispatched == ["gemini-brain"]
    assert body2["run"]["node_states"]["gen"]["output"] == "Mock router executed"


# ---------------------------------------------------------------------------
# 2. Mesh OS & Zen Shell Wiring Tests
# ---------------------------------------------------------------------------


def test_mesh_os_and_zen_shell_win_sgl_wiring() -> None:
    html_ui = mesh_os_ui.MESH_OS_HTML_UI
    assert 'id="win-sgl"' in html_ui
    assert 'data-tc-titlebar="win-sgl"' in html_ui
    assert 'id="dockBtn-win-sgl"' in html_ui
    assert "'win-sgl'" in html_ui
    assert "window.location.pathname === '/sgl'" in html_ui
    # Preserved node_studio_ui overflow fix
    assert ".tc-ns-host .window-body" in html_ui
    assert "overflow: hidden !important" in html_ui

    m_routes = re.search(r"var\s+singleRoutes\s*=\s*\[(.*?)\];", zen_shell.ZEN_HEAD, re.DOTALL)
    assert m_routes and "'/sgl'" in m_routes.group(1)
    assert 'data-tool="win-sgl"' in zen_shell.ZEN_BODY
    m_tools = re.search(r"const\s+TOOLS\s*=\s*\[(.*?)\];", zen_shell.ZEN_BODY, re.DOTALL)
    assert m_tools and "'win-sgl'" in m_tools.group(1)
    m_slash = re.search(r"const\s+SLASH\s*=\s*\[(.*?)\];", zen_shell.ZEN_BODY, re.DOTALL)
    assert m_slash and "'/sgl'" in m_slash.group(1) and "'/loop'" in m_slash.group(1) and "'win-sgl'" in m_slash.group(1)


def test_sgl_ui_and_talk_ui_js_node_syntax() -> None:
    for js in (render_sgl_script(), talk_unified_ui.render_talk_unified_script()):
        proc = subprocess.run(["node", "--check"], input=js, text=True, capture_output=True)
        assert proc.returncode == 0, proc.stderr


# ---------------------------------------------------------------------------
# 3. Talk /skill, /loop & Inline SGL HITL Card Node VM Tests
# ---------------------------------------------------------------------------


def _run_talk_vm(snippet: str) -> dict[str, Any]:
    script = talk_unified_ui.render_talk_unified_script()
    i0 = script.index("let chatMsgCount = 0;")
    i1 = script.index("setTimeout(() => { refreshCommsPeopleRoster(); }", i0)
    slice_js = script[i0:i1]
    harness = f"""
    function makeEl(id, extra) {{
      const classes = new Set();
      const attrs = {{}};
      return Object.assign({{
        id, value: '', innerText: '', innerHTML: '', placeholder: '',
        scrollTop: 0, scrollHeight: 0, clientHeight: 400, children: [],
        style: {{}}, dataset: {{}},
        setAttribute(k, v) {{ attrs[k] = String(v); }},
        getAttribute(k) {{ return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; }},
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
    const __elems = {{
      chatChannelsList: makeEl('chatChannelsList'),
      chatPeopleList: makeEl('chatPeopleList'),
      chatActiveTargetBanner: makeEl('chatActiveTargetBanner'),
      chatChannelSelect: makeEl('chatChannelSelect', {{ value: 'room' }}),
      chatDirectPeerInput: makeEl('chatDirectPeerInput'),
      chatMessagesList: makeEl('chatMessagesList'),
      chatCounterBadge: makeEl('chatCounterBadge'),
      chatInput: makeEl('chatInput'),
      roomInput: makeEl('roomInput', {{ value: 'main' }}),
      talkSlashPalette: makeEl('talkSlashPalette'),
      talkMentionPalette: makeEl('talkMentionPalette'),
      talkThreadDrawer: makeEl('talkThreadDrawer'),
    }};
    __elems.talkSlashPalette.classList.add('hidden');
    const document = {{
      getElementById(id) {{ return __elems[id] || null; }},
      querySelector() {{ return null; }},
      createElement() {{ return makeEl('dyn'); }},
    }};
    const window = {{ prompt: () => 'arch' }};
    const myPeerId = 'peer-self';
    const currentRoom = 'main';
    const __fetchCalls = [];
    let __fetchHandler = async () => ({{ ok: true, status: 200, json: async () => ({{}}) }});
    const fetch = async (url, opts) => {{
      __fetchCalls.push({{ url, opts: opts || {{}} }});
      return __fetchHandler(url, opts || {{}});
    }};
    {slice_js}
    (async () => {{
      {snippet}
    }})().catch((err) => {{ console.error(err); process.exit(1); }});
    """
    proc = subprocess.run(["node", "-e", harness], text=True, capture_output=True)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.strip().splitlines()[-1])


def test_talk_slash_palette_and_skill_loop_handlers() -> None:
    out = _run_talk_vm(
        """
        const inp = __elems.chatInput;
        inp.value = '/';
        onTalkComposerInput(inp);
        onTalkComposerKeydown({ key: 'Tab', preventDefault() {} });
        const firstTab = inp.value;

        inp.value = '/';
        onTalkComposerInput(inp);
        onTalkComposerKeydown({ key: 'ArrowDown', preventDefault() {} });
        onTalkComposerKeydown({ key: 'Tab', preventDefault() {} });
        const secondTab = inp.value;

        __fetchHandler = async (url, opts) => {
          if (url === '/api/skills/tincan') {
            return {
              ok: true, status: 200,
              json: async () => ({ ok: true, skill: { meta: { name: 'tincan', risk: 'SAFE', trust: 'VERIFIED', description: 'TinCan CLI' }, body: '# TinCan' } }),
            };
          }
          if (url === '/api/skills/missing-999') {
            return { ok: false, status: 404, json: async () => ({ ok: false, error: 'Skill not found' }) };
          }
          if (url === '/api/sgl/plan') {
            return { ok: true, status: 200, json: async () => ({ ok: true, plan: { graph_id: 'loop:talk-feature-ship', merkle_root: 'abcdef123456', dirty_nodes: ['a'], cache_hits: [], est_spend_tincan: 1.5, requires_hitl: true } }) };
          }
          if (url === '/api/sgl/run') {
            return { ok: true, status: 200, json: async () => ({ ok: true, run: { run_id: 'r-m4', graph_id: 'loop:talk-feature-ship', status: 'PAUSED_HITL', paused_at_node: 'human_signoff', total_spend_tincan: 1.25 } }) };
          }
          return { ok: true, status: 200, json: async () => ({ actions: [] }) };
        };

        inp.value = '/skill';
        await sendChatMessage();
        inp.value = '/skill tincan';
        await sendChatMessage();
        inp.value = '/skill missing-999';
        await sendChatMessage();
        inp.value = '/loop';
        await sendChatMessage();
        inp.value = '/loop run loop:talk-feature-ship --budget -3';
        await sendChatMessage();
        inp.value = '/loop plan loop:talk-feature-ship';
        await sendChatMessage();
        inp.value = '/loop run loop:talk-feature-ship --budget 25 --hitl #architecture';
        await sendChatMessage();

        console.log(JSON.stringify({
          firstTab,
          secondTab,
          urls: __fetchCalls.map((c) => c.url),
          html: __elems.chatMessagesList.innerHTML,
          inputVal: inp.value,
        }));
        """
    )
    assert out["firstTab"] == "/call "
    assert out["secondTab"] == "/huddle "
    assert out["inputVal"] == ""
    assert "/api/tincan/send" not in out["urls"]
    assert "/api/skills/tincan" in out["urls"]
    assert "/api/sgl/plan" in out["urls"]
    assert "/api/sgl/run" in out["urls"]
    assert "PAUSED_HITL" in out["html"]
    assert "r-m4" in out["html"]
    assert "Invalid --budget value" in out["html"]


def test_talk_sgl_hitl_cards_resume_coexist_and_xss_safe() -> None:
    out = _run_talk_vm(
        """
        let actions = [
          { id: 'action-0', seq: 0, sender: 'tc:alice', sender_alias: 'alice', command: 'tincan say ok', action_type: 'command', status: 'pending_approval' },
          { id: 'action-1', seq: 1, sender: 'sgl:loop:talk-feature-ship', sender_alias: 'sgl:r-"xss', command: 'SGL HITL [r-"xss] <script>bad()</script>', action_type: 'sgl_hitl', status: 'pending_approval' },
          { id: 'action-2', seq: 2, sender: 'sgl:loop:talk-feature-ship', sender_alias: 'sgl:r-ok', command: 'SGL HITL [r-ok] node=gate', action_type: 'sgl_hitl', status: 'pending_approval' },
        ];
        __fetchHandler = async (url, opts) => {
          if (url === '/api/actions' && (!opts.method || opts.method === 'GET')) {
            return { ok: true, status: 200, json: async () => ({ status: 'ok', actions }) };
          }
          if (url === '/api/sgl/runs/r-ok/resume') {
            actions = actions.filter((a) => a.sender_alias !== 'sgl:r-ok');
            return { ok: true, status: 200, json: async () => ({ ok: true, run: { run_id: 'r-ok', status: 'COMPLETED' } }) };
          }
          return { ok: true, status: 200, json: async () => ({ status: 'ok' }) };
        };
        await refreshTalkHitlActions();
        const beforeHtml = __elems.chatMessagesList.innerHTML;

        const btn = makeEl('approve-ok');
        btn.setAttribute('data-talk-action', 'sgl-hitl');
        btn.setAttribute('data-sgl-run-id', 'r-ok');
        btn.setAttribute('data-sgl-decision', 'approve');
        _talkElAction(btn, {});
        await new Promise((r) => globalThis.setImmediate(r));
        await new Promise((r) => globalThis.setImmediate(r));

        console.log(JSON.stringify({
          beforeHtml,
          afterHtml: __elems.chatMessagesList.innerHTML,
          urls: __fetchCalls.map((c) => `${c.opts.method || 'GET'} ${c.url}`),
        }));
        """
    )
    assert "Approve &amp; Run" in out["beforeHtml"]
    assert "Approve &amp; Resume" in out["beforeHtml"]
    assert "<script>bad()" not in out["beforeHtml"]
    assert 'r-"xss' not in out["beforeHtml"]
    assert "&lt;script&gt;bad()&lt;/script&gt;" in out["beforeHtml"]
    assert "POST /api/sgl/runs/r-ok/resume" in out["urls"]
    assert "COMPLETED" in out["afterHtml"]
