"""Tests for merged Node Studio + TinCan Skill Graph Loop UI and /api/space/assets."""

from __future__ import annotations

import json
import re
import subprocess
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from iot_federated_agent_memory import node_studio_ui


def test_merged_node_studio_sgl_markup_and_js_syntax() -> None:
    html = node_studio_ui.render_node_studio_html()

    # Left drawer: References, 3D Assets (Space), Skills Palette (replaces Prompts)
    assert "References" in html
    assert "3D Assets (Space)" in html
    assert "Skills Palette" in html
    assert 'id="nsSkillPaletteSearch"' in html
    assert 'id="nsLibSkillsCount"' in html

    # Node Studio HUD-style control node buttons
    assert 'id="nsSglControlRow"' in html
    assert 'id="nsSglGraphSelect"' in html
    assert 'id="nsAddVerifyBtn"' in html
    assert 'id="nsAddRepairBtn"' in html
    assert 'id="nsAddHitlBtn"' in html
    assert 'id="nsAddFanInBtn"' in html
    assert 'id="nsSglPlanBtn"' in html
    assert 'id="nsSglRunBtn"' in html

    # Right-side collapsible pill <-> Blast Radius & Budget + Node Inspector drawer
    assert 'id="nsRightPillWrap"' in html
    assert 'id="nsRightDrawer"' in html
    assert 'id="nsRightSec-blast"' in html
    assert 'id="nsRightSec-inspector"' in html
    assert 'id="nsInspectorBody"' in html

    # Inspector supports obvious Text editing and full SKILL.md reading
    assert "TEXT NODE" in html
    assert "SKILL NODE" in html
    assert "fetchAndShowSkillBody" in html
    assert "updateSelectedTextNode" in html
    assert "/api/space/assets" in html
    assert "/api/sgl/graphs" in html

    # Validate JS syntax of every inline <script> block with Node
    scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
    assert scripts, "Expected inline script blocks in Node Studio HTML"
    for idx, src in enumerate(scripts):
        if not src.strip():
            continue
        proc = subprocess.run(["node", "--check", "-"], input=src, text=True, capture_output=True)
        assert proc.returncode == 0, f"JS syntax error in script #{idx}: {proc.stderr}"


def test_space_assets_endpoint_lists_generated_3d_and_media(tmp_path: Path, monkeypatch) -> None:
    import server as srv
    from iot_federated_agent_memory.agent_space import AgentSpaceManager

    sm = AgentSpaceManager(base_dir=str(tmp_path / "spaces"))
    sp = sm.get_or_create_space("user", "tester")
    sp.write_file("outputs/shrine.spz", "splat-bytes")
    sp.write_file("outputs/hero.glb", "glb-bytes")
    sp.write_file("outputs/frame.png", "png-bytes")
    sp.write_file("notes/ignore.txt", "plain text")

    monkeypatch.setattr(srv, "_get_space_manager", lambda: sm)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.MeshGatewayHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/api/space/assets?scope=user&owner_id=tester",
            timeout=5,
        ) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
        assert data["ok"] is True
        assert data["count"] == 3
        names = [a["name"] for a in data["assets"]]
        assert "shrine" in names
        assert "hero" in names
        assert "frame" in names
        assert "ignore" not in names
        # 3D assets prioritized ahead of 2D images
        assert data["assets"][0]["kind"] in ("splat", "mesh3d")
        assert data["assets"][0]["from_space"] is True
    finally:
        httpd.shutdown()
        httpd.server_close()
