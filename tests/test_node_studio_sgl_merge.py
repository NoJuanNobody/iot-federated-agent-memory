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


def test_atlas_splat_never_fakes_torii_gate_when_live_key_and_reads_space_vfs_urls(tmp_path: Path, monkeypatch) -> None:
    import server as srv
    from iot_federated_agent_memory.agent_space import AgentSpaceManager

    sm = AgentSpaceManager(base_dir=str(tmp_path / "spaces"))
    sp = sm.get_or_create_space("user", "roomtester")
    sp.write_file("outputs/room_01.jpg", "fake-jpg-bytes-1")
    sp.write_file("outputs/room_02.jpg", "fake-jpg-bytes-2")
    monkeypatch.setattr(srv, "_get_space_manager", lambda: sm)

    uploaded = []

    class _FakeLiveAtlasRouter:
        worldlabs_key = "wlt-live-test-key"
        ATLAS_BASE_URL = "https://api.atlas.worldlabs.ai/api/v2"
        ATLAS_TASKS = ("images2PosedRGBD", "posedImages2Splats", "atlasGenerate", "splats2Mesh", "atlasChisel", "atlasTextToImage")

        def upload_atlas_asset(self, file_bytes: bytes, *, mime_type: str = "image/jpeg", filename: str = "input.jpg"):
            uploaded.append((filename, len(file_bytes)))
            aid = f"wlt_asset_{len(uploaded)}"
            return {"ok": True, "asset_id": aid, "id": aid, "filename": filename, "mime_type": mime_type, "simulated": False}

        def submit_atlas_task(self, task_name: str, request_body: dict, *, idempotency_key=None):
            if task_name == "images2PosedRGBD":
                frames = [
                    {
                        "imageAsset": {"assetId": f"wlt_asset_{i+1}"},
                        "depth": {"depthAsset": {"assetId": f"depth_{i+1}"}},
                        "camera": {"width": 1280, "height": 720},
                    }
                    for i in range(len(request_body.get("frames") or []))
                ]
                return {"ok": True, "id": "op_pose_1", "operation_id": "op_pose_1", "done": True, "status": "SUCCEEDED", "response": {"frames": frames}}
            if task_name == "posedImages2Splats":
                return {"ok": True, "id": "op_splat_real_1", "operation_id": "op_splat_real_1", "done": False, "status": "RUNNING", "response": None}
            return {"ok": False, "error": {"message": "unexpected task"}}

    fake_router = _FakeLiveAtlasRouter()

    # 1. With live key and 0 photos -> MUST return HTTP 422, NEVER silently simulate a Torii gate!
    code0, res0 = srv._omni_route(
        {"command": "/atlas splat this is my room", "scope": "user", "owner_id": "roomtester", "references": []},
        ai_router=fake_router,
    )
    assert code0 == 422
    assert res0["ok"] is False
    assert res0["result"]["simulated"] is False
    assert "0 input photos" in res0["error"]

    # 2. With /api/space/file relative URLs -> MUST read bytes from Space VFS, upload both, pose, and submit real async splat job!
    code1, res1 = srv._omni_route(
        {
            "command": "/atlas splat this is my room",
            "scope": "user",
            "owner_id": "roomtester",
            "references": [
                {"type": "image", "name": "room_01.jpg", "url": "/api/space/file?raw=1&scope=user&owner_id=roomtester&path=outputs/room_01.jpg"},
                {"type": "image", "name": "room_02.jpg", "url": "/api/space/file?raw=1&scope=user&owner_id=roomtester&path=outputs/room_02.jpg"},
            ],
        },
        ai_router=fake_router,
    )
    assert code1 == 200
    assert res1["ok"] is True
    assert res1["async"] is True
    assert res1["operation_id"] == "op_splat_real_1"
    assert res1["result"]["simulated"] is False
    assert res1["result"]["input_frame_count"] == 2
    assert len(uploaded) == 2

    # 3. With pre-uploaded asset_id references (1-by-1 upload flow -> zero 413!) -> skips re-upload and runs live splat!
    uploaded.clear()
    code2, res2 = srv._omni_route(
        {
            "command": "/atlas splat my room",
            "scope": "user",
            "owner_id": "roomtester",
            "references": [
                {"type": "image", "name": "IMG_8021.jpg", "asset_id": "pre_wlt_1"},
                {"type": "image", "name": "IMG_8022.jpg", "asset_id": "pre_wlt_2"},
            ],
        },
        ai_router=fake_router,
    )
    assert code2 == 200
    assert res2["ok"] is True
    assert res2["async"] is True
    assert res2["result"]["input_frame_count"] == 2
    assert len(uploaded) == 0  # Already uploaded 1-by-1!

    # 4. _atlas_upload_asset resizes oversized images and returns preview_data_url
    import base64, io
    from PIL import Image

    im = Image.new("RGB", (2000, 1000), color=(40, 120, 80))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    st_up, res_up = srv._atlas_upload_asset(
        {"data_b64": base64.b64encode(buf.getvalue()).decode("ascii"), "filename": "room_big.png", "mime_type": "image/png"},
        ai_router=fake_router,
    )
    assert st_up == 200
    assert res_up["mime_type"] == "image/jpeg"
    assert res_up["filename"] == "room_big.jpg"
    assert res_up["preview_data_url"].startswith("data:image/jpeg;base64,")
