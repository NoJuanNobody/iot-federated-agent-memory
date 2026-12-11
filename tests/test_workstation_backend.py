"""Integration and unit tests for Workstation backend routes in server.py."""

import json
import os
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch

import pytest

# Ensure this worktree has highest priority in sys.path
WORKTREE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if WORKTREE_DIR in sys.path:
    sys.path.remove(WORKTREE_DIR)
sys.path.insert(0, WORKTREE_DIR)

PARENT_DIR = os.path.dirname(os.path.dirname(WORKTREE_DIR))
while PARENT_DIR in sys.path:
    sys.path.remove(PARENT_DIR)

for mod in list(sys.modules.keys()):
    if mod.startswith("iot_federated_agent_memory") or mod == "server":
        del sys.modules[mod]

import server
from iot_federated_agent_memory.agent_space import AgentSpaceManager
from iot_federated_agent_memory.ai_gateway import DynamicAIGatewayRouter


class _FakeNotesRouter:
    """Fake AI router returning queued completion JSON replies and recording calls."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []
        self.nanogpt_key = None

    def dispatch_completion(self, alias, messages, temperature=0.7, max_tokens=1024):
        self.calls.append({"alias": alias, "messages": messages, "temperature": temperature})
        content = self.replies.pop(0) if self.replies else ""
        return {"choices": [{"message": {"role": "assistant", "content": content}}]}


@pytest.fixture
def live_ws_server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.MeshGatewayHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    httpd.shutdown()
    httpd.server_close()


def _http_req(url: str, method: str = "GET", payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, raw, dict(resp.headers)
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        return err.code, raw, dict(err.headers)


def test_workstation_single_window_route(live_ws_server):
    assert "/workstation" in server.SINGLE_WINDOW_ROUTES
    status, body, headers = _http_req(f"{live_ws_server}/workstation", method="GET")
    assert status == 200
    assert "text/html" in headers.get("Content-Type", "")
    assert "TinCan Mesh OS" in body


def test_workstation_status_endpoint(live_ws_server, tmp_path, monkeypatch):
    monkeypatch.delenv("NANOGPT_API_KEY", raising=False)
    monkeypatch.delenv("HYPER3D_API_KEY", raising=False)
    monkeypatch.delenv("RODIN_API_KEY", raising=False)
    for k in ("RAILWAY_ENVIRONMENT", "RAILWAY_ENVIRONMENT_NAME", "RAILWAY_PROJECT_ID", "RAILWAY_SERVICE_ID"):
        monkeypatch.delenv(k, raising=False)

    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("TINCAN_DRIVE_ROOT", str(fake_home))
    monkeypatch.delenv("TINCAN_DRIVE_MIRROR", raising=False)

    sm = AgentSpaceManager(base_dir=str(tmp_path / "spaces"))
    sp = sm.get_or_create_space("user", "ws-tester")
    sp.write_file("/hello.txt", "world", updated_by="test")
    monkeypatch.setattr(server, "_space_manager", sm)

    offline_router = DynamicAIGatewayRouter(openrouter_key="", hyper3d_key=None, nanogpt_key="")
    monkeypatch.setattr(server, "router", offline_router)

    seen_flags = []
    orig_get_ng = offline_router.get_nanogpt_models

    def spy_get_ng(force_refresh=False, include_live_public=False):
        seen_flags.append((force_refresh, include_live_public))
        return orig_get_ng(force_refresh=force_refresh, include_live_public=include_live_public)

    monkeypatch.setattr(offline_router, "get_nanogpt_models", spy_get_ng)

    status, raw, _ = _http_req(f"{live_ws_server}/api/workstation/status?scope=user&owner_id=ws-tester")
    assert status == 200
    data = json.loads(raw)

    assert set(data.keys()) >= {"rodin", "rodin_tiers", "nanogpt", "space", "drive_mirror"}
    assert data["rodin_tiers"] == {"Sketch": 0.25, "Regular": 0.50, "Smooth": 0.75, "Detail": 1.00}
    assert data["rodin"]["tier_pricing_usd"] == data["rodin_tiers"]

    assert data["nanogpt"]["configured"] is False
    assert data["nanogpt"]["total_count"] >= 10
    assert data["nanogpt"]["tee_count"] >= 2
    assert data["nanogpt"]["heretic_count"] >= 5
    assert seen_flags == [(False, False)]

    assert data["space"]["scope"] == "user"
    assert data["space"]["owner_id"] == "ws-tester"
    assert data["space"]["file_count"] == len(sp.list_files())
    assert data["space"]["merkle_root"] == sp.compute_merkle_root()

    assert data["drive_mirror"]["connected"] is True
    assert data["drive_mirror"]["available"] is True
    assert data["drive_mirror"]["root_name"] == "home"

    # On Railway, drive mirror is disabled and root_name is withheld.
    monkeypatch.setenv("RAILWAY_ENVIRONMENT", "production")
    status_rw, raw_rw, _ = _http_req(f"{live_ws_server}/api/workstation/status")
    assert status_rw == 200
    rw_data = json.loads(raw_rw)
    assert rw_data["drive_mirror"]["connected"] is False
    assert rw_data["drive_mirror"]["root_name"] is None


def test_rodin_spend_cap_guardrail(live_ws_server, tmp_path, monkeypatch):
    sm = AgentSpaceManager(base_dir=str(tmp_path / "spaces"))
    monkeypatch.setattr(server, "_space_manager", sm)

    dispatch_calls = []

    def spy_dispatch(ai_router, prompt, images=None, tier="Regular", geometry_file_format="glb", material="PBR", quality="medium", mesh_mode="Quad"):
        dispatch_calls.append({"prompt": prompt, "tier": tier})
        return {
            "uuid": "rodin-task-test",
            "subscription_key": "sub-test",
            "prompt": prompt,
            "tier": tier,
            "format": geometry_file_format,
            "status": "Done",
            "cost_usd": server._estimate_rodin_tier_cost(tier),
            "glb_bytes_b64": "Z2xURg==",
        }

    with patch.object(server, "_dispatch_rodin", side_effect=spy_dispatch):
        # Detail ($1.00) must be blocked when max_cost_usd=0.50 WITHOUT calling _dispatch_rodin
        code, raw, _ = _http_req(
            f"{live_ws_server}/api/3d/generate",
            method="POST",
            payload={"prompt": "detailed mech", "tier": "Detail", "max_cost_usd": 0.50, "owner_id": "budget-user"},
        )
        assert code == 400
        err = json.loads(raw)
        assert err["budget_exceeded"] is True
        assert err["estimated_cost_usd"] == pytest.approx(1.00)
        assert err["max_cost_usd"] == pytest.approx(0.50)
        assert "error" in err
        assert dispatch_calls == []

        # Smooth ($0.75) also blocked on /api/rodin/generate when max_cost_usd=0.50
        code_smooth, raw_smooth, _ = _http_req(
            f"{live_ws_server}/api/rodin/generate",
            method="POST",
            payload={"prompt": "smooth vase", "tier": "Smooth", "max_cost_usd": 0.50},
        )
        assert code_smooth == 400
        assert json.loads(raw_smooth)["budget_exceeded"] is True
        assert dispatch_calls == []

        # Invalid max_cost_usd rejected cleanly
        code_bad, _, _ = _http_req(
            f"{live_ws_server}/api/3d/generate",
            method="POST",
            payload={"prompt": "x", "tier": "Sketch", "max_cost_usd": "not-a-number"},
        )
        assert code_bad == 400
        assert dispatch_calls == []

        # Sketch ($0.25) is allowed under max_cost_usd=0.50
        code_ok, raw_ok, _ = _http_req(
            f"{live_ws_server}/api/3d/generate",
            method="POST",
            payload={"prompt": "sketch cube", "tier": "Sketch", "max_cost_usd": 0.50, "owner_id": "budget-user"},
        )
        assert code_ok == 200
        ok_data = json.loads(raw_ok)
        assert ok_data["tier"] == "Sketch"
        assert len(dispatch_calls) == 1

        # Exact cap boundary Regular ($0.50) with max_cost_usd=0.50 is allowed
        code_eq, _, _ = _http_req(
            f"{live_ws_server}/api/3d/generate",
            method="POST",
            payload={"prompt": "regular cube", "tier": "Regular", "max_cost_usd": 0.50, "owner_id": "budget-user"},
        )
        assert code_eq == 200
        assert len(dispatch_calls) == 2


def test_space_notes_http_roundtrip_propose_commit_revert(live_ws_server, tmp_path, monkeypatch):
    sm = AgentSpaceManager(base_dir=str(tmp_path / "spaces"))
    sp = sm.get_or_create_space("user", "notes-tester")
    sp.write_file("/doc/story.md", "# Title\n\nThe cat sat.\n", updated_by="seed")
    sp.write_file("/doc/legacy.txt", "obsolete line\n", updated_by="seed")
    initial_merkle = sp.compute_merkle_root()

    plan_json = json.dumps({
        "summary": "Swap cat for dog, add ending, remove legacy",
        "edits": [
            {"path": "/doc/story.md", "op": "patch", "target": "The cat sat.", "replacement": "The dog sat."},
            {"path": "/doc/ending.md", "op": "write", "content": "The end.\n"},
            {"path": "/doc/legacy.txt", "op": "delete"},
        ],
        "skipped": [],
        "conflicts": [],
    })
    conflict_plan_json = json.dumps({
        "summary": "Will conflict",
        "edits": [{"path": "/doc/story.md", "op": "write", "content": "overwrite\n"}],
        "skipped": [],
        "conflicts": [],
    })
    fake_router = _FakeNotesRouter(f"```json\n{plan_json}\n```", conflict_plan_json)

    monkeypatch.setattr(server, "_space_manager", sm)
    monkeypatch.setattr(server, "router", fake_router)

    # 1. Empty pending notes -> propose returns 400 EditPlanError
    code, raw, _ = _http_req(
        f"{live_ws_server}/api/space/notes/propose",
        method="POST",
        payload={"scope": "user", "owner_id": "notes-tester"},
    )
    assert code == 400
    assert "No pending notes" in json.loads(raw)["error"]

    # 2. Add notes via POST /api/space/notes
    code, raw, _ = _http_req(
        f"{live_ws_server}/api/space/notes",
        method="POST",
        payload={
            "action": "add",
            "scope": "user",
            "owner_id": "notes-tester",
            "body": "Cat should be a dog",
            "kind": "edit",
            "path": "/doc/story.md",
            "author": "alice",
        },
    )
    assert code == 200
    n1 = json.loads(raw)["note"]
    assert n1["kind"] == "edit"

    code, raw, _ = _http_req(
        f"{live_ws_server}/api/space/notes",
        method="POST",
        payload={"action": "add", "scope": "user", "owner_id": "notes-tester", "body": "Discard me"},
    )
    assert code == 200
    n_drop = json.loads(raw)["note"]

    # Invalid kind -> 400
    code, _, _ = _http_req(
        f"{live_ws_server}/api/space/notes",
        method="POST",
        payload={"action": "add", "scope": "user", "owner_id": "notes-tester", "body": "bad", "kind": "nonsense"},
    )
    assert code == 400

    # Drop note -> 200; dropping again -> 404
    code, raw, _ = _http_req(
        f"{live_ws_server}/api/space/notes",
        method="POST",
        payload={"action": "drop", "scope": "user", "owner_id": "notes-tester", "note_id": n_drop["note_id"]},
    )
    assert code == 200
    assert json.loads(raw)["dropped"] is True

    code, _, _ = _http_req(
        f"{live_ws_server}/api/space/notes",
        method="POST",
        payload={"action": "drop", "scope": "user", "owner_id": "notes-tester", "note_id": n_drop["note_id"]},
    )
    assert code == 404

    # Banned peer enforcement on POST /api/space/notes
    monkeypatch.setitem(server.banned_peers, "bad-actor", {"reason": "abuse"})
    code, raw, _ = _http_req(
        f"{live_ws_server}/api/space/notes",
        method="POST",
        payload={"action": "add", "scope": "user", "owner_id": "bad-actor", "body": "spam"},
    )
    assert code == 403
    assert json.loads(raw)["banned"] is True

    # 3. GET /api/space/notes (pending vs all)
    code, raw, _ = _http_req(f"{live_ws_server}/api/space/notes?scope=user&owner_id=notes-tester")
    assert code == 200
    listed = json.loads(raw)
    assert [n["note_id"] for n in listed["notes"]] == [n1["note_id"]]
    assert listed["merkle_root"] == initial_merkle
    assert listed["versions"] == []

    code, raw_all, _ = _http_req(f"{live_ws_server}/api/space/notes?scope=user&owner_id=notes-tester&status=all")
    assert code == 200
    assert len(json.loads(raw_all)["notes"]) == 2

    # 4. Propose with inline note_body + path & verify unified diff_preview without mutating VFS
    code, raw, _ = _http_req(
        f"{live_ws_server}/api/space/notes/propose",
        method="POST",
        payload={
            "scope": "user",
            "owner_id": "notes-tester",
            "note_body": "Add ending and remove legacy",
            "path": "/doc/ending.md",
        },
    )
    assert code == 200
    plan = json.loads(raw)
    assert fake_router.calls[0]["alias"] == "nanogpt/TEE/deepseek-v4.1-flash"
    assert sp.compute_merkle_root() == initial_merkle  # propose must not mutate VFS

    previews = {p["path"]: p for p in plan["diff_preview"]}
    assert set(previews.keys()) == {"/doc/story.md", "/doc/ending.md", "/doc/legacy.txt"}
    assert "-The cat sat." in previews["/doc/story.md"]["diff"]
    assert "+The dog sat." in previews["/doc/story.md"]["diff"]
    assert "--- /dev/null" in previews["/doc/ending.md"]["diff"]
    assert "+The end." in previews["/doc/ending.md"]["diff"]
    assert "+++ /dev/null" in previews["/doc/legacy.txt"]["diff"]
    assert "-obsolete line" in previews["/doc/legacy.txt"]["diff"]

    # 5. Commit the proposed plan
    code, raw, _ = _http_req(
        f"{live_ws_server}/api/space/notes/commit",
        method="POST",
        payload={"scope": "user", "owner_id": "notes-tester", "plan_id": plan["plan_id"], "author": "alice"},
    )
    assert code == 200
    ver = json.loads(raw)
    assert sp.read_file("/doc/story.md")["content"] == "# Title\n\nThe dog sat.\n"
    assert sp.read_file("/doc/ending.md")["content"] == "The end.\n"
    with pytest.raises(FileNotFoundError):
        sp.read_file("/doc/legacy.txt")
    assert sp.compute_merkle_root() == ver["merkle_root"]

    # Re-committing same plan_id returns 409; missing plan_id returns 400; unknown plan_id returns 404
    code, _, _ = _http_req(
        f"{live_ws_server}/api/space/notes/commit",
        method="POST",
        payload={"scope": "user", "owner_id": "notes-tester", "plan_id": plan["plan_id"]},
    )
    assert code == 409

    code, _, _ = _http_req(
        f"{live_ws_server}/api/space/notes/commit",
        method="POST",
        payload={"scope": "user", "owner_id": "notes-tester"},
    )
    assert code == 400

    code, _, _ = _http_req(
        f"{live_ws_server}/api/space/notes/commit",
        method="POST",
        payload={"scope": "user", "owner_id": "notes-tester", "plan_id": "plan_missing"},
    )
    assert code == 404

    # 6. Revert the committed version -> restores VFS & reopens notes
    code, raw, _ = _http_req(
        f"{live_ws_server}/api/space/notes/revert",
        method="POST",
        payload={"scope": "user", "owner_id": "notes-tester", "version_id": ver["version_id"], "author": "alice"},
    )
    assert code == 200
    rev = json.loads(raw)
    assert rev["reverted"] is True
    assert rev["merkle_root"] == initial_merkle
    assert sp.read_file("/doc/story.md")["content"] == "# Title\n\nThe cat sat.\n"
    assert sp.read_file("/doc/legacy.txt")["content"] == "obsolete line\n"
    with pytest.raises(FileNotFoundError):
        sp.read_file("/doc/ending.md")

    # Re-reverting same version returns 409
    code, _, _ = _http_req(
        f"{live_ws_server}/api/space/notes/revert",
        method="POST",
        payload={"scope": "user", "owner_id": "notes-tester", "version_id": ver["version_id"]},
    )
    assert code == 409

    # 7. Stale-space conflict on commit -> 409
    code, raw, _ = _http_req(
        f"{live_ws_server}/api/space/notes/propose",
        method="POST",
        payload={"scope": "user", "owner_id": "notes-tester", "model": "nanogpt/TEE/deepseek-v4.1-flash"},
    )
    assert code == 200
    plan2 = json.loads(raw)
    sp.write_file("/doc/story.md", "concurrent change", updated_by="peer")
    code, raw, _ = _http_req(
        f"{live_ws_server}/api/space/notes/commit",
        method="POST",
        payload={"scope": "user", "owner_id": "notes-tester", "plan_id": plan2["plan_id"]},
    )
    assert code == 409
    assert "changed since" in json.loads(raw)["error"]


def _http_req_bytes(url: str, method: str = "GET", payload=None, headers=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    hdrs = dict(headers or {})
    if data is not None and "Content-Type" not in hdrs:
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15.0) as resp:
            return resp.status, resp.read(), {k.lower(): v for k, v in resp.headers.items()}
    except urllib.error.HTTPError as err:
        return err.code, err.read(), {k.lower(): v for k, v in err.headers.items()}


def _make_png_bytes(width: int = 120, height: int = 80, color=(20, 120, 210, 255)) -> bytes:
    import io
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGBA", (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


def test_media_capabilities_probe_preview_transform_export_roundtrip(live_ws_server, tmp_path, monkeypatch):
    import base64
    from PIL import Image
    import io

    sm = AgentSpaceManager(base_dir=str(tmp_path / "spaces"))
    monkeypatch.setattr(server, "_space_manager", sm)
    monkeypatch.setattr(server, "_get_space_manager", lambda: sm)
    monkeypatch.setattr(server, "_media_preview_cache", None)

    # 1. GET /api/media/capabilities
    st_cap, raw_cap, _ = _http_req(f"{live_ws_server}/api/media/capabilities")
    assert st_cap == 200
    caps = json.loads(raw_cap)
    assert caps["ok"] is True
    assert caps["pillow"] is True
    assert "probe_capabilities" in caps or "formats" in caps or "ffmpeg" in caps

    # Ensure _FastAPIRouteHandler /app compatibility kept /api/media/capabilities registered
    assert any(
        r == "/api/media/capabilities" or getattr(r, "path", None) == "/api/media/capabilities"
        for r in getattr(server.app, "routes", [])
    )

    # 2. Write a 120x80 PNG into .space and probe via POST /api/media/probe
    sp = sm.get_or_create_space("user", "media-tester")
    png_bytes = _make_png_bytes(120, 80)
    sp.write_file("/art/hero.png", png_bytes, mime_type="image/png", updated_by="test")
    orig_sha = sp.read_file("/art/hero.png", as_text=False)["sha256"]

    st_pr, raw_pr, _ = _http_req(
        f"{live_ws_server}/api/media/probe",
        method="POST",
        payload={"scope": "user", "owner_id": "media-tester", "path": "/art/hero.png"},
    )
    assert st_pr == 200
    pr = json.loads(raw_pr)
    assert pr["ok"] is True
    assert pr["probe"]["width"] == 120
    assert pr["probe"]["height"] == 80
    assert pr["probe"]["modality"] == "image"
    meta_row = sp.get_media_meta("/art/hero.png")
    assert meta_row is not None
    assert meta_row["probe"]["width"] == 120 and meta_row["probe"]["height"] == 80

    # Validation error on 0-byte bytes_b64 -> 422, SSRF URL -> 403
    st_empty, _, _ = _http_req(
        f"{live_ws_server}/api/media/probe",
        method="POST",
        payload={"bytes_b64": ""},
    )
    assert st_empty in (400, 422)
    st_ssrf, _, _ = _http_req(
        f"{live_ws_server}/api/media/probe",
        method="POST",
        payload={"url": "http://169.254.169.254/latest/meta-data/"},
    )
    assert st_ssrf == 403

    # 3. GET /api/media/preview -> resized WebP cached on disk, returns ETag & 304
    prev_url = (
        f"{live_ws_server}/api/media/preview?scope=user&owner_id=media-tester"
        f"&path=/art/hero.png&w=64&h=64&fit=contain&format=webp&v={orig_sha}"
    )
    st_pv, pv_bytes, pv_hdrs = _http_req_bytes(prev_url)
    assert st_pv == 200
    assert pv_hdrs.get("content-type", "").startswith("image/webp")
    assert pv_hdrs.get("x-content-type-options") == "nosniff"
    assert pv_hdrs.get("etag")
    cache_dir = tmp_path / "spaces" / ".media_cache"
    assert cache_dir.is_dir() and any(cache_dir.rglob("*"))

    st_pv_304, pv_304_bytes, _ = _http_req_bytes(prev_url, headers={"If-None-Match": pv_hdrs["etag"]})
    assert st_pv_304 == 304
    assert pv_304_bytes == b""

    # SVG preview & export emit CSP sandbox + nosniff
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><rect width="32" height="32"/></svg>'
    sp.write_file("/art/badge.svg", svg_bytes, mime_type="image/svg+xml", updated_by="test")
    st_svg_pv, _, svg_pv_hdrs = _http_req_bytes(
        f"{live_ws_server}/api/media/preview?scope=user&owner_id=media-tester&path=/art/badge.svg&format=svg"
    )
    assert st_svg_pv == 200
    assert svg_pv_hdrs.get("x-content-type-options") == "nosniff"
    assert svg_pv_hdrs.get("content-security-policy") == "sandbox"

    # 4. POST /api/media/transform -> metadata_only, save_copy, overwrite + 409 + restore backup
    st_meta, raw_meta, _ = _http_req(
        f"{live_ws_server}/api/media/transform",
        method="POST",
        payload={
            "scope": "user",
            "owner_id": "media-tester",
            "path": "/art/hero.png",
            "mode": "metadata_only",
            "spec": {"target_width": 60, "target_height": 40, "fit": "contain"},
        },
    )
    assert st_meta == 200
    assert json.loads(raw_meta)["mode"] == "metadata_only"

    st_copy, raw_copy, _ = _http_req(
        f"{live_ws_server}/api/media/transform",
        method="POST",
        payload={
            "scope": "user",
            "owner_id": "media-tester",
            "path": "/art/hero.png",
            "mode": "save_copy",
            "save_path": "/art/hero_thumb.webp",
            "spec": {
                "crop_norm": {"x": 0.0, "y": 0.0, "w": 0.5, "h": 0.5},
                "target_width": 40,
                "target_height": 40,
                "fit_mode": "cover",
                "aspect_mode": "free",
                "output_format": "webp",
            },
        },
    )
    assert st_copy == 200
    d_copy = json.loads(raw_copy)
    assert d_copy["ok"] is True
    assert d_copy["path"] == "/art/hero_thumb.webp"
    assert d_copy["probe"]["width"] == 40 and d_copy["probe"]["height"] == 40
    assert d_copy["raw_url"].startswith("/api/space/file?raw=1&")

    # Overwrite with stale expected_sha256 -> 409 Conflict
    st_stale, _, _ = _http_req(
        f"{live_ws_server}/api/media/transform",
        method="POST",
        payload={
            "scope": "user",
            "owner_id": "media-tester",
            "path": "/art/hero.png",
            "mode": "overwrite",
            "expected_sha256": "deadbeef" * 8,
            "spec": {"target_width": 50, "target_height": 50, "fit": "cover"},
        },
    )
    assert st_stale == 409

    # Overwrite with matching If-Match -> 200 + backup_id created & restorable
    st_ow, ow_bytes, _ = _http_req_bytes(
        f"{live_ws_server}/api/media/transform",
        method="POST",
        payload={
            "scope": "user",
            "owner_id": "media-tester",
            "path": "/art/hero.png",
            "mode": "overwrite",
            "spec": {"target_width": 50, "target_height": 50, "fit_mode": "cover", "aspect_mode": "free", "output_format": "png"},
        },
        headers={"If-Match": f'"{orig_sha}"'},
    )
    assert st_ow == 200
    d_ow = json.loads(ow_bytes.decode("utf-8"))
    assert d_ow["ok"] is True
    assert d_ow["backup_id"]
    new_rec = sp.read_file("/art/hero.png", as_text=False)
    im_after = Image.open(io.BytesIO(base64.b64decode(new_rec["content_b64"])))
    assert im_after.size == (50, 50)
    sp.restore_file_backup("/art/hero.png", d_ow["backup_id"])
    restored_rec = sp.read_file("/art/hero.png", as_text=False)
    assert restored_rec["sha256"] == orig_sha

    # 5. POST /api/media/export -> Content-Disposition attachment & nosniff
    st_ex, ex_bytes, ex_hdrs = _http_req_bytes(
        f"{live_ws_server}/api/media/export",
        method="POST",
        payload={
            "scope": "user",
            "owner_id": "media-tester",
            "path": "/art/hero.png",
            "spec": {"target_width": 32, "target_height": 32, "output_format": "png"},
        },
    )
    assert st_ex == 200
    assert ex_hdrs.get("x-content-type-options") == "nosniff"
    assert "attachment" in ex_hdrs.get("content-disposition", "")
    assert "hero_32x21.png" in ex_hdrs.get("content-disposition", "")
    assert Image.open(io.BytesIO(ex_bytes)).size == (32, 21)

    st_ex_svg, _, ex_svg_hdrs = _http_req_bytes(
        f"{live_ws_server}/api/media/export",
        method="POST",
        payload={
            "scope": "user",
            "owner_id": "media-tester",
            "path": "/art/badge.svg",
            "spec": {"output_format": "svg"},
        },
    )
    assert st_ex_svg == 200
    assert ex_svg_hdrs.get("x-content-type-options") == "nosniff"
    assert ex_svg_hdrs.get("content-security-policy") == "sandbox"


def test_image_generate_resolution_forwarding_post_resize_and_b64_cap(live_ws_server, tmp_path, monkeypatch):
    import base64
    import io
    from PIL import Image

    # 1. Direct unit test of DynamicAIGatewayRouter.dispatch_image_generation resolution forwarding to NanoGPT
    rtr = DynamicAIGatewayRouter(openrouter_key="", hyper3d_key=None, nanogpt_key="ng-test-key")
    seen_payloads = []
    sample_png = _make_png_bytes(64, 64)

    class _FakeResp:
        def __init__(self, body_dict):
            self._raw = json.dumps(body_dict).encode("utf-8")

        def read(self):
            return self._raw

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def _fake_urlopen(req, timeout=60.0):
        seen_payloads.append(json.loads(req.data.decode("utf-8")))
        return _FakeResp({"data": [{"b64_json": base64.b64encode(sample_png).decode("ascii")}]})

    with patch("urllib.request.urlopen", side_effect=_fake_urlopen):
        res_with = rtr.dispatch_image_generation(
            "alpine skyline",
            model="nano-banana-pro",
            aspect_ratio="16:9",
            resolution="2K",
            gateway="nanogpt",
        )
        assert res_with["image_b64"]
        assert seen_payloads[-1]["aspect_ratio"] == "16:9"
        assert seen_payloads[-1]["resolution"] == "2k"

        res_default = rtr.dispatch_image_generation(
            "alpine skyline",
            model="nano-banana-pro",
            aspect_ratio="1:1",
            gateway="nanogpt",
        )
        assert res_default["image_b64"]
        assert "resolution" not in seen_payloads[-1]

    # Also verify OpenRouter preserves uppercase 2K in image_config
    or_rtr = DynamicAIGatewayRouter(openrouter_key="or-test-key", hyper3d_key=None, nanogpt_key="")
    or_payloads = []

    def _fake_or_urlopen(req, timeout=60.0):
        or_payloads.append(json.loads(req.data.decode("utf-8")))
        data_uri = "data:image/png;base64," + base64.b64encode(sample_png).decode("ascii")
        return _FakeResp({"choices": [{"message": {"images": [{"image_url": {"url": data_uri}}]}}]})

    with patch("urllib.request.urlopen", side_effect=_fake_or_urlopen):
        or_res = or_rtr.dispatch_image_generation(
            "alpine skyline",
            aspect_ratio="16:9",
            resolution="2k",
            gateway="openrouter",
        )
        assert or_res["ok"] is True
        assert or_payloads[-1]["image_config"] == {"aspect_ratio": "16:9", "image_size": "2K"}

    # 2. HTTP /api/image/generate post-resize + probe + fs_media_meta + >2MiB image_b64 omission
    sm = AgentSpaceManager(base_dir=str(tmp_path / "spaces"))
    monkeypatch.setattr(server, "_space_manager", sm)
    monkeypatch.setattr(server, "_get_space_manager", lambda: sm)

    fake_router = DynamicAIGatewayRouter(openrouter_key="", hyper3d_key=None, nanogpt_key="ng-test-key")
    monkeypatch.setattr(server, "router", fake_router)
    gen_calls = []

    def _fake_gen(prompt, *, model=None, aspect_ratio=None, resolution=None, gateway=None, timeout=60.0):
        gen_calls.append({"resolution": resolution, "aspect_ratio": aspect_ratio})
        png_data = _make_png_bytes(100, 60)
        return {
            "ok": True,
            "provider": "nanogpt",
            "model": model or "nano-banana",
            "mime_type": "image/png",
            "ext": ".png",
            "image_bytes": png_data,
            "image_b64": base64.b64encode(png_data).decode("ascii"),
            "simulated": False,
        }

    monkeypatch.setattr(fake_router, "dispatch_image_generation", _fake_gen)

    st, raw, _ = _http_req(
        f"{live_ws_server}/api/image/generate",
        method="POST",
        payload={
            "prompt": "poster",
            "scope": "user",
            "owner_id": "img-tester",
            "aspect_ratio": "16:9",
            "resolution": "4K",
            "target_width": 48,
            "target_height": 32,
            "fit_mode": "cover",
        },
    )
    assert st == 200
    d = json.loads(raw)
    assert gen_calls[-1] == {"resolution": "4K", "aspect_ratio": "16:9"}
    assert d["probe"]["width"] == 48 and d["probe"]["height"] == 32
    assert d["raw_url"].startswith("/api/space/file?raw=1&")
    sp = sm.get_or_create_space("user", "img-tester")
    assert sp.get_media_meta(d["path"])["probe"]["width"] == 48

    # > 2 MiB output omits image_b64 unless include_b64=True
    big_png = _make_png_bytes(10, 10) + b"\x00" * (2 * 1024 * 1024 + 512)
    monkeypatch.setattr(
        fake_router,
        "dispatch_image_generation",
        lambda *a, **kw: {
            "ok": True,
            "provider": "nanogpt",
            "model": "nano-banana",
            "mime_type": "image/png",
            "ext": ".png",
            "image_bytes": big_png,
            "image_b64": base64.b64encode(big_png).decode("ascii"),
            "simulated": False,
        },
    )
    st_big, raw_big, _ = _http_req(
        f"{live_ws_server}/api/image/generate",
        method="POST",
        payload={"prompt": "huge", "scope": "user", "owner_id": "img-tester"},
    )
    assert st_big == 200
    d_big = json.loads(raw_big)
    assert "image_b64" not in d_big
    assert d_big["raw_url"].startswith("/api/space/file?raw=1&")

    st_inc, raw_inc, _ = _http_req(
        f"{live_ws_server}/api/image/generate",
        method="POST",
        payload={"prompt": "huge2", "scope": "user", "owner_id": "img-tester", "include_b64": True},
    )
    assert st_inc == 200
    assert "image_b64" in json.loads(raw_inc)


def test_space_file_post_forwards_mime_type_and_fallback_vfs_backup_meta(live_ws_server, tmp_path, monkeypatch):
    import base64

    sm = AgentSpaceManager(base_dir=str(tmp_path / "spaces"))
    monkeypatch.setattr(server, "_space_manager", sm)
    monkeypatch.setattr(server, "_get_space_manager", lambda: sm)

    raw_b64 = base64.b64encode(b"CUSTOMWEBPBYTES").decode("ascii")
    st, raw, _ = _http_req(
        f"{live_ws_server}/api/space/file",
        method="POST",
        payload={
            "scope": "user",
            "owner_id": "mime-tester",
            "path": "/assets/custom.bin",
            "content_b64": raw_b64,
            "mime_type": "image/webp",
        },
    )
    assert st == 200
    sp = sm.get_or_create_space("user", "mime-tester")
    assert sp.read_file("/assets/custom.bin", as_text=False)["mime_type"] == "image/webp"

    # FallbackSingleFileSpaceVFS backup + media_meta parity
    fb = server.FallbackSingleFileSpaceVFS(str(tmp_path / "fallback.space"), "user", "fb-tester")
    fb.write_file("/clip/shot.png", _make_png_bytes(16, 16), mime_type="image/png", updated_by="test")
    v1_sha = fb.read_file("/clip/shot.png", as_text=False)["sha256"]
    fb.set_media_meta("/clip/shot.png", v1_sha, {"kind": "image", "mime_type": "image/png", "width": 16, "height": 16})
    assert fb.get_media_meta("/clip/shot.png")["probe"]["width"] == 16
    bk = fb.save_file_backup("/clip/shot.png")
    assert bk and fb.list_file_backups("/clip/shot.png")[0]["backup_id"] == bk["backup_id"]
    fb.write_file("/clip/shot.png", _make_png_bytes(8, 8), mime_type="image/png", updated_by="test")
    # write_file clears stale fs_media_meta
    assert fb.get_media_meta("/clip/shot.png") is None
    fb.restore_file_backup("/clip/shot.png", bk["backup_id"])
    assert fb.read_file("/clip/shot.png", as_text=False)["sha256"] == v1_sha


def test_omni_route_mux_real_ffmpeg_or_fallback_and_body_size_limits(live_ws_server, tmp_path, monkeypatch):
    mp_mod = server.media_processor

    sm = AgentSpaceManager(base_dir=str(tmp_path / "spaces"))
    monkeypatch.setattr(server, "_space_manager", sm)
    monkeypatch.setattr(server, "_get_space_manager", lambda: sm)
    sp = sm.get_or_create_space("user", "mux-tester")
    sp.write_file("/v.mp4", b"\x00\x00\x00\x18ftypmp42" + b"V" * 64, mime_type="video/mp4", updated_by="test")
    sp.write_file("/a.mp3", b"ID3" + b"A" * 64, mime_type="audio/mpeg", updated_by="test")

    # 1. Graceful fallback when ffmpeg unavailable
    def _raise_unavail(*a, **kw):
        raise mp_mod.CapabilityUnavailableError("ffmpeg missing")

    monkeypatch.setattr(mp_mod, "mux_av_bytes", _raise_unavail)
    st_fb, raw_fb, _ = _http_req(
        f"{live_ws_server}/api/omni/route",
        method="POST",
        payload={
            "command": '/mux "scene 1"',
            "scope": "user",
            "owner_id": "mux-tester",
            "video_path": "/v.mp4",
            "audio_path": "/a.mp3",
        },
    )
    assert st_fb == 200
    d_fb = json.loads(raw_fb)
    assert d_fb["ok"] is True
    assert d_fb["simulated"] is True

    # 2. Real mux execution path (simulated output of mux_av_bytes saved to .space)
    muxed_fake = b"\x00\x00\x00\x18ftypmp42" + b"MUXEDOUT" * 8
    mux_probe = mp_mod.MediaProbeResult(
        modality="video",
        mime_type="video/mp4",
        ext=".mp4",
        size_bytes=len(muxed_fake),
        sha256="a" * 64,
        width=64,
        height=64,
    )
    monkeypatch.setattr(mp_mod, "mux_av_bytes", lambda vb, ab, spec=None, **kw: (muxed_fake, mux_probe))
    st_mx, raw_mx, _ = _http_req(
        f"{live_ws_server}/api/omni/route",
        method="POST",
        payload={
            "command": '/mux "scene 2"',
            "scope": "user",
            "owner_id": "mux-tester",
            "video_path": "/v.mp4",
            "audio_path": "/a.mp3",
        },
    )
    assert st_mx == 200
    d_mx = json.loads(raw_mx)
    assert d_mx["ok"] is True
    assert d_mx["simulated"] is False
    assert d_mx["result"]["video_raw_url"].startswith("/api/space/file?raw=1&")

    # 3. 413 Payload Too Large checks via oversized Content-Length header on socket
    import socket
    from urllib.parse import urlparse

    parsed = urlparse(live_ws_server)
    for route, over_len in (
        ("/api/media/transform", 16 * 1024 * 1024 + 1),
        ("/api/3d/generate", 16 * 1024 * 1024 + 1),
        ("/api/media/probe", 64 * 1024 * 1024 + 1),
        ("/api/space/file", 64 * 1024 * 1024 + 1),
        ("/api/file/inspect", 64 * 1024 * 1024 + 1),
    ):
        with socket.create_connection((parsed.hostname, parsed.port), timeout=5) as sock:
            req_raw = (
                f"POST {route} HTTP/1.1\r\n"
                f"Host: {parsed.netloc}\r\n"
                f"Content-Type: application/json\r\n"
                f"Content-Length: {over_len}\r\n"
                f"Connection: close\r\n\r\n"
            ).encode("ascii")
            sock.sendall(req_raw)
            first_line = sock.recv(1024).decode("latin-1").splitlines()[0]
            assert "413" in first_line, (route, first_line)
