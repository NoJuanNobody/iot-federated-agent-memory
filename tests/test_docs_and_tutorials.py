"""Exhaustive tests for Pillars 3 & 4: Unified Workflow Docs Hub & Interactive Tutorials w/ Live Verification."""

from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import urllib.request

from iot_federated_agent_memory.docs_ui import (
    WORKFLOW_DOCS_DIR,
    list_workflow_docs,
    render_docs_window_html,
)
from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI
from iot_federated_agent_memory.tutorials_engine import (
    TUTORIAL_TRACKS,
    TutorialsEngine,
)
from iot_federated_agent_memory.window_chrome import (
    apply_window_chrome,
    expand_titlebars,
    legacy_palette_classes,
)

REQUIRED_DOC_SLUGS = [
    "01-getting-started-cmdk",
    "02-vfs-app-development",
    "03-node-studio",
    "04-ai-hub",
    "05-workstation-and-3d",
    "06-artcraft-suite",
    "07-performance-graph",
]


def test_all_7_workflow_markdown_docs_exist_and_cover_key_topics():
    assert WORKFLOW_DOCS_DIR.is_dir(), f"Missing docs dir: {WORKFLOW_DOCS_DIR}"
    docs = list_workflow_docs()
    slugs = [d["slug"] for d in docs]
    for req in REQUIRED_DOC_SLUGS:
        assert req in slugs, f"Missing workflow doc: {req}"
    by_slug = {d["slug"]: d for d in docs}
    assert "Node Studio" in by_slug["03-node-studio"]["content"]
    assert "Space Notes" in by_slug["03-node-studio"]["content"] or "Note" in by_slug["03-node-studio"]["content"]
    assert "AI Hub" in by_slug["04-ai-hub"]["content"]
    assert "Workstation" in by_slug["05-workstation-and-3d"]["content"]
    assert "localhost" in by_slug["02-vfs-app-development"]["content"].lower()
    assert "Performance Graph" in by_slug["07-performance-graph"]["content"]


def test_docs_ui_celadon_compliance_unique_ids_and_js_syntax():
    html = render_docs_window_html()
    assert 'id="win-docs"' in html
    assert legacy_palette_classes(html) == []
    expanded = expand_titlebars(html)
    assert 'data-tc-titlebar="win-docs"' in expanded
    chromed = apply_window_chrome(f"<!doctype html><html><head></head><body>{html}</body></html>")
    assert legacy_palette_classes(chromed.split("<body>", 1)[1]) == []
    assert 'id="win-docs"' in MESH_OS_HTML_UI
    # Check JS syntax
    m = re.search(r'<script\s+id="docsUiScript"[^>]*>(.*?)</script>', html, flags=re.DOTALL)
    assert m, "Missing docsUiScript block"
    node = shutil.which("node")
    if node:
        chk = subprocess.run([node, "--check", "-"], input=m.group(1), text=True, capture_output=True, check=False)
        assert chk.returncode == 0, f"docsUiScript JS syntax error:\n{chk.stderr}"


def test_tutorials_engine_all_4_tracks_and_live_verification(tmp_path):
    assert len(TUTORIAL_TRACKS) >= 4
    track_ids = [t["id"] for t in TUTORIAL_TRACKS]
    for expected in ("vfs-localhost-app", "node-studio-pipeline", "ai-hub-routing", "workstation-artcraft"):
        assert expected in track_ids, f"Missing tutorial track: {expected}"

    engine = TutorialsEngine(state_dir=tmp_path / "tutorials")
    for track in TUTORIAL_TRACKS:
        for step in track["steps"]:
            res = engine.verify_step(peer_id="peer-verify", track_id=track["id"], step_id=step["id"])
            assert "ok" in res
            assert "passed" in res
            assert "latency_ms" in res
            assert isinstance(res["message"], str) and res["message"]
            assert res["passed"] is True, f"Step {track['id']}/{step['id']} failed: {res}"

    prog = engine.get_progress("peer-verify")
    assert prog["completed_steps"] >= sum(len(t["steps"]) for t in TUTORIAL_TRACKS)


def test_http_docs_and_tutorials_routes():
    import test_adversarial_ui_usability as ux_mod

    with ux_mod._live_server() as (host, port):
        base = f"http://{host}:{port}"
        with urllib.request.urlopen(f"{base}/docs", timeout=8) as resp:
            assert resp.status == 200
            body = resp.read().decode("utf-8")
            assert 'id="win-docs"' in body

        with urllib.request.urlopen(f"{base}/api/docs", timeout=8) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert len(data["docs"]) >= 7

        with urllib.request.urlopen(f"{base}/api/tutorials", timeout=8) as resp:
            assert resp.status == 200
            tdata = json.loads(resp.read().decode("utf-8"))
            assert len(tdata["tracks"]) >= 4

        req = urllib.request.Request(
            f"{base}/api/tutorials/verify",
            data=json.dumps({"peer_id": "http-peer", "track_id": "node-studio-pipeline", "step_id": "open-node-studio"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            assert resp.status == 200
            vres = json.loads(resp.read().decode("utf-8"))
            assert vres["passed"] is True
