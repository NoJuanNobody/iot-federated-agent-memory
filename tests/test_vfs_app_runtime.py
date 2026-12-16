"""Exhaustive tests for Pillar 2: VFS App Builder + Agent Runner + Managed Localhost -> In-App Browser."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

import pytest

from iot_federated_agent_memory.agent_runner import AgentRunner
from iot_federated_agent_memory.agent_space import AgentSpaceManager
from iot_federated_agent_memory.vfs_app_runtime import (
    VFSAppError,
    VFSAppManager,
    VFS_APP_TEMPLATES,
)


def _http_json(base: str, path: str, payload: dict | None = None, method: str | None = None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        f"{base}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method=method or ("POST" if data is not None else "GET"),
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_vfs_app_templates_and_scaffolding(tmp_path):
    assert "static-html" in VFS_APP_TEMPLATES
    assert "python-http" in VFS_APP_TEMPLATES
    mgr = VFSAppManager(root_dir=tmp_path / "vfs_apps", port_min=4210, port_max=4240)
    try:
        app = mgr.scaffold_app(owner_id="peer-alice", app_name="hello-world", template="static-html")
        assert app["app_id"]
        assert app["name"] == "hello-world"
        assert app["template"] == "static-html"
        assert "index.html" in app["files"]

        # Reject path traversal in app name or file write
        with pytest.raises(VFSAppError):
            mgr.scaffold_app(owner_id="peer-alice", app_name="../escape", template="static-html")
        with pytest.raises(VFSAppError):
            mgr.write_app_file(owner_id="peer-alice", app_name="hello-world", rel_path="../../evil.txt", content="nope")
    finally:
        mgr.stop_all()


def test_vfs_app_lifecycle_start_proxy_logs_restart_stop(tmp_path):
    mgr = VFSAppManager(root_dir=tmp_path / "vfs_apps", port_min=4241, port_max=4270, max_concurrent_per_owner=2)
    try:
        mgr.scaffold_app(owner_id="peer-bob", app_name="calc-app", template="static-html")
        mgr.write_app_file(
            owner_id="peer-bob",
            app_name="calc-app",
            rel_path="index.html",
            content="<!doctype html><html><head><title>Calc App</title></head><body><h1 id='appTitle'>Live VFS Calc</h1></body></html>",
        )
        started = mgr.start_app(owner_id="peer-bob", app_name="calc-app")
        assert started["status"] == "running"
        port = started["port"]
        assert 4241 <= port <= 4270
        assert started["preview_url"] == f"/localhost/{port}/"

        # Direct HTTP 200 verification on 127.0.0.1:<port>
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
            assert resp.status == 200
            body = resp.read().decode("utf-8")
            assert "Live VFS Calc" in body

        # Logs available
        logs = mgr.get_logs(owner_id="peer-bob", app_name="calc-app")
        assert isinstance(logs["lines"], list)
        assert logs["status"] == "running"

        # Restart keeps running cleanly
        restarted = mgr.restart_app(owner_id="peer-bob", app_name="calc-app")
        assert restarted["status"] == "running"

        # Concurrency cap enforced (max 2)
        mgr.scaffold_app(owner_id="peer-bob", app_name="app-2", template="static-html")
        mgr.start_app(owner_id="peer-bob", app_name="app-2")
        mgr.scaffold_app(owner_id="peer-bob", app_name="app-3", template="static-html")
        with pytest.raises(VFSAppError):
            mgr.start_app(owner_id="peer-bob", app_name="app-3")

        # Stop frees slot
        stopped = mgr.stop_app(owner_id="peer-bob", app_name="calc-app")
        assert stopped["status"] == "stopped"
    finally:
        mgr.stop_all()


def test_python_http_vfs_app_runs_and_serves_json(tmp_path):
    mgr = VFSAppManager(root_dir=tmp_path / "vfs_apps", port_min=4271, port_max=4295)
    try:
        mgr.scaffold_app(owner_id="peer-py", app_name="py-api", template="python-http")
        started = mgr.start_app(owner_id="peer-py", app_name="py-api")
        assert started["status"] == "running"
        port = started["port"]
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
            assert resp.status == 200
            body = resp.read().decode("utf-8")
            assert "TinCan" in body or "py-api" in body
    finally:
        mgr.stop_all()


def test_agent_runner_vfs_app_actions(tmp_path):
    mgr = VFSAppManager(root_dir=tmp_path / "vfs_apps", port_min=4280, port_max=4298)
    try:
        runner = AgentRunner(relay_url="http://127.0.0.1:0", agent_id="agent-builder", vfs_app_manager=mgr)
        res1 = runner.execute_vfs_app_action(
            {"action": "scaffold_app", "owner_id": "agent-builder", "app_name": "ai-demo", "template": "static-html"}
        )
        assert res1["ok"] is True
        res2 = runner.execute_vfs_app_action(
            {
                "action": "write_app_file",
                "owner_id": "agent-builder",
                "app_name": "ai-demo",
                "rel_path": "index.html",
                "content": "<h1>Built by AgentRunner</h1>",
            }
        )
        assert res2["ok"] is True
        res3 = runner.execute_vfs_app_action({"action": "start_app", "owner_id": "agent-builder", "app_name": "ai-demo"})
        assert res3["ok"] is True
        assert res3["preview_url"].startswith("/localhost/")
        res4 = runner.execute_vfs_app_action({"action": "stop_app", "owner_id": "agent-builder", "app_name": "ai-demo"})
        assert res4["ok"] is True
    finally:
        mgr.stop_all()


def test_http_vfs_apps_api_and_localhost_proxy_end_to_end(tmp_path, monkeypatch):
    import server as srv
    import test_adversarial_ui_usability as ux_mod

    temp_vfs = VFSAppManager(root_dir=tmp_path / "http_vfs_apps", port_min=4180, port_max=4209)
    monkeypatch.setattr(srv, "_vfs_app_manager", temp_vfs)
    monkeypatch.setattr(srv, "_get_vfs_app_manager", lambda: temp_vfs)

    try:
        with ux_mod._live_server() as (host, port):
            base = f"http://{host}:{port}"
            st, listing = _http_json(base, "/api/vfs-apps?owner_id=tester")
            assert st == 200
            assert "templates" in listing

            st, scaf = _http_json(
                base,
                "/api/vfs-apps/scaffold",
                {"owner_id": "tester", "app_name": "my-spa", "template": "static-html"},
            )
            assert st == 200 and scaf["ok"] is True

            st, started = _http_json(
                base,
                "/api/vfs-apps/my-spa/start",
                {"owner_id": "tester"},
            )
            assert st == 200 and started["status"] == "running"
            preview_url = started["preview_url"]
            assert preview_url.startswith("/localhost/")

            # Verify reverse proxy serves the VFS app through TinCan's own origin (for In-App Browser!)
            with urllib.request.urlopen(f"{base}{preview_url}", timeout=8) as resp:
                assert resp.status == 200
                html = resp.read().decode("utf-8", errors="replace")
                assert "my-spa" in html or "<html" in html.lower()

            st, logs = _http_json(base, "/api/vfs-apps/my-spa/logs?owner_id=tester")
            assert st == 200 and isinstance(logs["lines"], list)

            st, stopped = _http_json(base, "/api/vfs-apps/my-spa/stop", {"owner_id": "tester"})
            assert st == 200 and stopped["status"] == "stopped"
    finally:
        temp_vfs.stop_all()
