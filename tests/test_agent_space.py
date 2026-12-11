"""Comprehensive tests for Single-File Space VFS (*.space), Wasm Runner, and Agent Space Harness."""

import gzip
import io
import json
import os
import sqlite3
import struct
import tempfile
import zlib
import pytest

from iot_federated_agent_memory import file_inspector
from iot_federated_agent_memory.agent_space import (
    ARTCRAFT_WASM_APPS,
    MAX_BACKUP_BYTES,
    MAX_BACKUP_COUNT,
    AgentSpaceHarness,
    AgentSpaceManager,
    SingleFileSpaceVFS,
    WasmAndCodePlaygroundRunner,
    generate_minimal_glb_bytes,
    guess_mime_type,
)


@pytest.fixture
def temp_spaces_dir():
    with tempfile.TemporaryDirectory(prefix="test_spaces_") as tmpdir:
        yield tmpdir


def test_single_file_space_creation_user_and_topic(temp_spaces_dir):
    manager = AgentSpaceManager(base_dir=temp_spaces_dir)

    # 1. User space
    user_vfs = manager.get_space(scope="user", owner_id="alice")
    expected_user_path = os.path.join(temp_spaces_dir, "spaces", "users", "alice.space")
    assert user_vfs.space_path == expected_user_path
    assert os.path.isfile(expected_user_path)

    # Verify SQLite header
    with open(expected_user_path, "rb") as f:
        header = f.read(16)
    assert header.startswith(b"SQLite format 3\x00")

    # 2. Topic space
    topic_vfs = manager.get_space(scope="topic", owner_id="topic-mesh-42", title="Mesh Optimization", description="Topic space discussion")
    expected_topic_path = os.path.join(temp_spaces_dir, "spaces", "topics", "topic-mesh-42.space")
    assert topic_vfs.space_path == expected_topic_path
    assert os.path.isfile(expected_topic_path)

    # 3. Verify starter files seeded
    starter_files = [f["path"] for f in user_vfs.list_files()]
    assert "/README.md" in starter_files
    assert "/src/main.py" in starter_files
    assert "/src/app.js" in starter_files
    assert "/artcraft/drawing.dxf" in starter_files
    assert "/models3d/README.txt" in starter_files

    # Check DXF starter file
    dxf_rec = user_vfs.read_file("/artcraft/drawing.dxf")
    assert "SECTION" in dxf_rec["content"]
    assert "ENTITIES" in dxf_rec["content"]
    assert "EOF" in dxf_rec["content"]


def test_file_crud_and_patching(temp_spaces_dir):
    vfs = SingleFileSpaceVFS(scope="user", owner_id="tester", base_dir=temp_spaces_dir)

    # Write text file
    write_rec = vfs.write_file("/docs/spec.md", "# Specification\nTarget: alpha\n", mime_type="text/markdown", updated_by="developer")
    assert write_rec["path"] == "/docs/spec.md"
    assert write_rec["size_bytes"] > 0
    assert write_rec["mime_type"] == "text/markdown"

    # Read text file
    read_rec = vfs.read_file("/docs/spec.md", as_text=True)
    assert "Target: alpha" in read_rec["content"]
    assert read_rec["content_b64"] is not None

    # Patch file
    patched = vfs.patch_file("/docs/spec.md", target="alpha", replacement="beta", updated_by="agent")
    read_patched = vfs.read_file("/docs/spec.md", as_text=True)
    assert "Target: beta" in read_patched["content"]
    assert "Target: alpha" not in read_patched["content"]

    # Write binary file
    binary_payload = b"\x00\x01\x02\xff\xfe\xfd"
    vfs.write_file("/data/binary.dat", binary_payload, updated_by="sensor")
    bin_rec = vfs.read_file("/data/binary.dat", as_text=False)
    assert bin_rec["size_bytes"] == len(binary_payload)
    assert bin_rec["content"] is None  # as_text=False

    # List files with prefix
    docs_files = vfs.list_files(prefix="/docs")
    assert len(docs_files) == 1
    assert docs_files[0]["path"] == "/docs/spec.md"

    # Delete file
    del_res = vfs.delete_file("/docs/spec.md")
    assert del_res["deleted"] is True
    with pytest.raises(FileNotFoundError):
        vfs.read_file("/docs/spec.md")


def test_merkle_root_and_snapshots(temp_spaces_dir):
    vfs = SingleFileSpaceVFS(scope="user", owner_id="merkle_test", base_dir=temp_spaces_dir)
    m1 = vfs.compute_merkle_root()
    assert isinstance(m1, str)
    assert len(m1) == 64

    # Snapshot 1
    snap1 = vfs.create_snapshot(label="initial")
    assert snap1["merkle_root"] == m1
    assert len(snap1["manifest"]) > 0

    # Modify filesystem
    vfs.write_file("/notes/log.txt", "Entry 1\n")
    m2 = vfs.compute_merkle_root()
    assert m1 != m2

    # Snapshot 2
    snap2 = vfs.create_snapshot(label="after_log")
    assert snap2["merkle_root"] == m2

    snapshots = vfs.list_snapshots()
    assert len(snapshots) == 2
    assert snapshots[0]["label"] == "after_log"
    assert snapshots[1]["label"] == "initial"


def test_export_and_import_space_bytes(temp_spaces_dir):
    manager = AgentSpaceManager(base_dir=temp_spaces_dir)
    vfs_src = manager.get_space(scope="user", owner_id="source_user")
    vfs_src.write_file("/custom.json", json.dumps({"key": "value"}))

    space_bytes = vfs_src.export_space_bytes()
    assert isinstance(space_bytes, bytes)
    assert space_bytes.startswith(b"SQLite format 3\x00")

    # Import into target space
    vfs_dst = manager.get_space(scope="user", owner_id="dest_user")
    import_res = vfs_dst.import_space_bytes(space_bytes)
    assert import_res["imported"] is True

    # Verify custom.json is now in target space
    dst_rec = vfs_dst.read_file("/custom.json", as_text=True)
    assert json.loads(dst_rec["content"]) == {"key": "value"}

    # Test error handling on bad SQLite header
    with pytest.raises(ValueError, match="Invalid SQLite space file header"):
        vfs_dst.import_space_bytes(b"bad_header_bytes_1234567")


def test_playground_runner_python_sync_files(temp_spaces_dir):
    vfs = SingleFileSpaceVFS(scope="topic", owner_id="compute_topic", base_dir=temp_spaces_dir)
    runner = WasmAndCodePlaygroundRunner()

    py_script = (
        'import json, os\n'
        'print("[Runner Test] Executing Python calculation...")\n'
        'data = {"result": 42 * 2, "status": "calculated"}\n'
        'os.makedirs("output", exist_ok=True)\n'
        'with open("output/result.json", "w") as fp:\n'
        '    json.dump(data, fp)\n'
        'print("[Runner Test] File written: output/result.json")\n'
    )

    res = runner.execute(
        vfs=vfs,
        entrypoint="/src/compute.py",
        runtime="python",
        code_override=py_script,
    )

    assert res["exit_code"] == 0
    assert "[Runner Test]" in res["stdout"]
    assert "/output/result.json" in res["synced_files"]

    # Verify output file was automatically persisted into SQLite VFS
    out_rec = vfs.read_file("/output/result.json", as_text=True)
    parsed = json.loads(out_rec["content"])
    assert parsed["result"] == 84
    assert parsed["status"] == "calculated"

    # Verify execution was recorded in exec_runs table
    runs = vfs.list_exec_runs(limit=10)
    assert len(runs) >= 1
    assert runs[0]["entrypoint"] == "/src/compute.py"
    assert runs[0]["exit_code"] == 0


def test_playground_runner_artcraft_wasm_bridge(temp_spaces_dir):
    vfs = SingleFileSpaceVFS(scope="user", owner_id="cad_user", base_dir=temp_spaces_dir)
    runner = WasmAndCodePlaygroundRunner()

    # The starter drawing.dxf has already been seeded
    run_res = runner.execute(vfs=vfs, entrypoint="/artcraft/drawing.dxf", runtime="artcraft-wasm")
    assert run_res["exit_code"] == 0
    assert run_res["wasm_host_bridge"] is not None

    bridge = run_res["wasm_host_bridge"]
    assert bridge["app"] == "cadcraft"
    assert bridge["wasm_url"] == "/wasm/cadcraft/index.html?host=parent"
    assert bridge["open_message"]["type"] == "cadcraft:open"
    assert bridge["open_message"]["name"] == "drawing.dxf"
    assert bridge["open_message"]["bytes_b64"] is not None
    assert bridge["save_message_type"] == "cadcraft:save"
    assert bridge["ready_message_type"] == "cadcraft:ready"
    assert bridge["dirty_message_type"] == "cadcraft:dirty"
    assert bridge["coordinate_system"]["direction"] == "y-up"


def test_agent_space_harness_3d_rodin_and_artcraft(temp_spaces_dir):
    vfs = SingleFileSpaceVFS(scope="user", owner_id="creator_agent", base_dir=temp_spaces_dir)
    harness = AgentSpaceHarness(vfs=vfs)

    prompt = (
        "Generate a 3D robot mesh and stage a cadcraft dxf floorplan layout, "
        "then simulate a python physics calculation."
    )

    result = harness.run_agent(prompt=prompt, author="agent_test")
    assert result["turn_id"].startswith("turn_")
    assert len(result["rodin_assets"]) >= 1
    assert len(result["wasm_bridges"]) >= 1
    assert len(result["exec_results"]) >= 1

    # Check 3D mesh
    rodin_path = result["rodin_assets"][0]["path"]
    assert rodin_path.startswith("/models3d/")
    assert rodin_path.endswith(".glb")

    glb_rec = vfs.read_file(rodin_path, as_text=False)
    raw_glb = vfs.export_space_bytes()  # Just ensure space is consistent
    # Inspect raw GLB bytes
    import base64
    glb_bytes = base64.b64decode(glb_rec["content_b64"])
    assert glb_bytes[:4] == b"glTF"
    version = struct.unpack("<I", glb_bytes[4:8])[0]
    assert version == 2

    # Check agent turns logged
    turns = vfs.list_agent_turns()
    assert len(turns) >= 1
    assert turns[0]["prompt"] == prompt


def test_fork_file_and_fork_space(temp_spaces_dir):
    manager = AgentSpaceManager(base_dir=temp_spaces_dir)

    # 1. Fork file from topic to user
    topic_vfs = manager.get_space(scope="topic", owner_id="topic_alpha")
    topic_vfs.write_file("/shared/notes.txt", "Topic knowledge base entry")

    fork_file_res = manager.fork_file(
        from_scope="topic",
        from_id="topic_alpha",
        to_scope="user",
        to_id="user_charlie",
        path="/shared/notes.txt",
    )
    assert fork_file_res["forked"] is True

    user_vfs = manager.get_space(scope="user", owner_id="user_charlie")
    user_rec = user_vfs.read_file("/shared/notes.txt", as_text=True)
    assert user_rec["content"] == "Topic knowledge base entry"

    # 2. Fork whole space
    fork_space_res = manager.fork_space(
        from_scope="topic",
        from_id="topic_alpha",
        to_scope="user",
        to_id="user_charlie_full",
    )
    assert fork_space_res["scope"] == "user"
    assert fork_space_res["owner_id"] == "user_charlie_full"

    full_user_vfs = manager.get_space(scope="user", owner_id="user_charlie_full")
    assert full_user_vfs.read_file("/shared/notes.txt")["content"] == "Topic knowledge base entry"


def test_wasm_manifest_and_apps(temp_spaces_dir):
    manager = AgentSpaceManager(base_dir=temp_spaces_dir)
    manifest = manager.get_wasm_manifest()

    assert manifest["total_artcraft_apps"] == 15
    assert len(manifest["artcraft_apps"]) == 15

    for app_id, app_info in manifest["artcraft_apps"].items():
        assert app_info["app"] == app_id
        assert "extensions" in app_info
        assert "coordinate_system" in app_info
        assert app_info["bundle_url"] == f"/wasm/{app_id}/index.html?host=parent"
        assert app_info["ready_event"] == f"{app_id}:ready"
        assert app_info["open_event"] == f"{app_id}:open"
        assert app_info["save_event"] == f"{app_id}:save"
        assert app_info["dirty_event"] == f"{app_id}:dirty"

    runtimes = manifest["wasm_runtimes"]
    assert "pyodide-wasm" in runtimes
    assert "wasi-wasm" in runtimes
    assert "quickjs-wasm" in runtimes
    assert "three-glb-viewer" in runtimes


def test_generate_minimal_glb_bytes():
    glb = generate_minimal_glb_bytes("test_mesh")
    assert len(glb) > 100
    assert glb[:4] == b"glTF"
    version = struct.unpack("<I", glb[4:8])[0]
    length = struct.unpack("<I", glb[8:12])[0]
    assert version == 2
    assert length == len(glb)


def test_normalize_path_and_summary(temp_spaces_dir):
    vfs = SingleFileSpaceVFS(scope="user", owner_id="path_user", base_dir=temp_spaces_dir)
    assert vfs.normalize_path("foo/bar") == "/foo/bar"
    assert vfs.normalize_path("/foo/../bar") == "/bar"
    assert vfs.normalize_path("///a//b///c") == "/a/b/c"
    assert vfs.normalize_path("../../etc/passwd") == "/etc/passwd"

    summary = vfs.get_summary()
    assert summary["scope"] == "user"
    assert summary["owner_id"] == "path_user"
    assert summary["file_count"] >= 5
    assert len(summary["merkle_root"]) == 64
    assert isinstance(summary["recent_runs"], list)
    assert isinstance(summary["recent_turns"], list)


def test_manager_list_and_export_b64(temp_spaces_dir):
    manager = AgentSpaceManager(base_dir=temp_spaces_dir)
    s1 = manager.get_space(scope="user", owner_id="u1")
    s2 = manager.get_space(scope="topic", owner_id="t1")

    spaces = manager.list_spaces()
    assert len(spaces) >= 2
    scopes = {s["scope"] for s in spaces}
    assert "user" in scopes
    assert "topic" in scopes

    user_spaces = manager.list_spaces(scope="user")
    assert all(s["scope"] == "user" for s in user_spaces)

    # Export b64 and import b64
    b64_str = manager.export_space_b64("user", "u1")
    assert isinstance(b64_str, str)
    assert len(b64_str) > 0

    imp_res = manager.import_space("user", "u_clone", b64_str)
    assert imp_res["imported"] is True
    clone_space = manager.get_space("user", "u_clone")
    assert clone_space.compute_merkle_root() == s1.compute_merkle_root()


def test_playground_runner_timeout_and_wasm(temp_spaces_dir):
    vfs = SingleFileSpaceVFS(scope="user", owner_id="runner_edge", base_dir=temp_spaces_dir)
    runner = WasmAndCodePlaygroundRunner()

    # 1. Timeout handling
    loop_code = "import time\ntime.sleep(2.0)\nprint('done')\n"
    res_timeout = runner.execute(
        vfs=vfs,
        entrypoint="/src/loop.py",
        runtime="python",
        code_override=loop_code,
        timeout_sec=0.2,
    )
    assert res_timeout["exit_code"] == 124
    assert "timed out" in res_timeout["stderr"]

    # 2. Wasm validation
    wasm_magic = b"\x00asm\x01\x00\x00\x00"
    vfs.write_file("/bin/sample.wasm", wasm_magic)
    res_wasm = runner.execute(vfs=vfs, entrypoint="/bin/sample.wasm", runtime="wasm")
    assert res_wasm["exit_code"] == 0
    assert "[Wasm Module Validated]" in res_wasm["stdout"]

    # 3. Invalid Wasm
    vfs.write_file("/bin/corrupt.wasm", b"notwasmheader")
    res_corrupt = runner.execute(vfs=vfs, entrypoint="/bin/corrupt.wasm", runtime="wasm")
    assert res_corrupt["exit_code"] == 1
    assert "Invalid WebAssembly" in res_corrupt["stderr"]


def test_agent_space_harness_with_code_block_and_ai_router(temp_spaces_dir):
    vfs = SingleFileSpaceVFS(scope="user", owner_id="harness_code", base_dir=temp_spaces_dir)

    class MockAIRouter:
        def __init__(self):
            self.calls = []

        def dispatch_completion(self, alias, messages):
            self.calls.append({"alias": alias, "messages": messages})
            return {
                "choices": [{
                    "message": {
                        "role": "assistant",
                        "content": "Execution verified: computation ran successfully in isolated space VFS.",
                    }
                }]
            }

    mock_router = MockAIRouter()
    harness = AgentSpaceHarness(vfs=vfs, ai_router=mock_router)

    prompt = (
        "Here is the Python module to execute:\n"
        "```python\n"
        "x = 10 * 10\n"
        "print(f'COMPUTATION_RESULT={x}')\n"
        "```\n"
    )

    result = harness.run_agent(prompt=prompt, model_alias="gemini-brain")
    assert result["turn_id"].startswith("turn_")
    assert "/src/agent_code.py" in result["files_mutated"]
    assert len(result["exec_results"]) == 1
    assert "COMPUTATION_RESULT=100" in result["exec_results"][0]["stdout"]
    assert "Execution verified" in result["reply"]
    assert len(mock_router.calls) == 1


def test_guess_mime_type_media_extensions():
    expected = {
        "/img/a.webp": "image/webp",
        "/img/a.avif": "image/avif",
        "/img/a.heic": "image/heic",
        "/img/a.heif": "image/heif",
        "/img/a.exr": "image/x-exr",
        "/img/a.png": "image/png",
        "/img/a.svg": "image/svg+xml",
        "/vid/a.mp4": "video/mp4",
        "/vid/a.m4v": "video/mp4",
        "/vid/a.webm": "video/webm",
        "/vid/a.mov": "video/quicktime",
        "/aud/a.mp3": "audio/mpeg",
        "/aud/a.wav": "audio/wav",
        "/aud/a.ogg": "audio/ogg",
        "/aud/a.flac": "audio/flac",
        "/aud/a.m4a": "audio/mp4",
        "/m3d/a.spz": "model/x-spz",
        "/m3d/a.glb": "model/gltf-binary",
        "/m3d/a.gltf": "model/gltf+json",
        "/m3d/a.stl": "model/stl",
        "/m3d/a.ply": "text/plain; charset=utf-8",
        "/m3d/a.obj": "text/plain; charset=utf-8",
        "/cad/a.dxf": "application/dxf",
        "/doc/a.pdf": "application/pdf",
    }
    for path, mime in expected.items():
        assert guess_mime_type(path) == mime
        assert file_inspector.guess_mime_type(path) == mime
    # ArtCraft-specific extensions continue to resolve
    assert guess_mime_type("/proj/scene.artcraft") == "application/json"


def test_fs_media_meta_lifecycle_and_invalidation(temp_spaces_dir):
    vfs = SingleFileSpaceVFS(scope="user", owner_id="media_meta_user", base_dir=temp_spaces_dir)

    with vfs._connect() as conn:
        fk_enabled = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert fk_enabled == 1

    # Missing file cannot accept media meta
    with pytest.raises(FileNotFoundError):
        vfs.set_media_meta("/missing.png", "deadbeef", {"width": 10})

    w1 = vfs.write_file("/assets/hero.png", b"png-v1-bytes", mime_type="image/png")
    meta1 = vfs.set_media_meta(
        "/assets/hero.png",
        source_sha256=w1["sha256"],
        probe={"width": 640, "height": 480, "modality": "image"},
        transform={"target_width": 320, "target_height": 240},
    )
    assert meta1["source_sha256"] == w1["sha256"]

    got = vfs.get_media_meta("/assets/hero.png")
    assert got is not None
    assert got["probe"]["width"] == 640
    assert got["transform"] == {"target_width": 320, "target_height": 240}

    # Identical bytes keep fs_media_meta intact
    vfs.write_file("/assets/hero.png", b"png-v1-bytes", mime_type="image/png")
    assert vfs.get_media_meta("/assets/hero.png") is not None

    # Modified bytes invalidate fs_media_meta
    w2 = vfs.write_file("/assets/hero.png", b"png-v2-different-bytes", mime_type="image/png")
    assert w2["sha256"] != w1["sha256"]
    assert vfs.get_media_meta("/assets/hero.png") is None

    # Re-attach meta and delete_file removes both fs_files and fs_media_meta in one tx
    vfs.set_media_meta("/assets/hero.png", source_sha256=w2["sha256"], probe={"width": 800, "height": 600})
    assert vfs.get_media_meta("/assets/hero.png") is not None
    vfs.delete_file("/assets/hero.png")
    assert vfs.get_media_meta("/assets/hero.png") is None


def test_fs_file_backups_fifo_count_and_bytes_cap(temp_spaces_dir):
    assert MAX_BACKUP_COUNT == 10
    assert MAX_BACKUP_BYTES == 32 * 1024 * 1024

    vfs = SingleFileSpaceVFS(scope="user", owner_id="backup_cap_user", base_dir=temp_spaces_dir)

    # 1. Count cap: 12 backups -> pruned FIFO to 10 newest
    saved_ids = []
    for i in range(12):
        vfs.write_file("/assets/seq.bin", f"payload-{i:02d}".encode("utf-8"))
        rec = vfs.save_file_backup("/assets/seq.bin")
        assert rec is not None
        saved_ids.append(rec["backup_id"])

    listed = vfs.list_file_backups("/assets/seq.bin")
    assert len(listed) == MAX_BACKUP_COUNT
    listed_ids = [r["backup_id"] for r in listed]
    # Two oldest evicted
    assert saved_ids[0] not in listed_ids
    assert saved_ids[1] not in listed_ids
    assert saved_ids[-1] == listed_ids[0]

    # 2. Byte cap: 3 x 12 MiB = 36 MiB > 32 MiB -> oldest evicted so total <= 32 MiB
    vfs_bytes = SingleFileSpaceVFS(scope="user", owner_id="backup_bytes_user", base_dir=temp_spaces_dir)
    chunk_12mb = b"A" * (12 * 1024 * 1024)
    big_ids = []
    for idx in range(3):
        p = f"/assets/big_{idx}.bin"
        vfs_bytes.write_file(p, chunk_12mb[: len(chunk_12mb) - idx])
        bkp = vfs_bytes.save_file_backup(p)
        assert bkp is not None
        big_ids.append(bkp["backup_id"])

    remaining = vfs_bytes.list_file_backups()
    total_backup_bytes = sum(r["size_bytes"] for r in remaining)
    assert total_backup_bytes <= MAX_BACKUP_BYTES
    remaining_ids = {r["backup_id"] for r in remaining}
    assert big_ids[0] not in remaining_ids
    assert big_ids[1] in remaining_ids
    assert big_ids[2] in remaining_ids

    # Single file exceeding MAX_BACKUP_BYTES is skipped cleanly
    vfs_bytes.write_file("/assets/too_big.bin", b"X" * (MAX_BACKUP_BYTES + 1024))
    assert vfs_bytes.save_file_backup("/assets/too_big.bin") is None


def test_restore_file_backup_and_mismatch_error(temp_spaces_dir):
    import base64

    vfs = SingleFileSpaceVFS(scope="user", owner_id="restore_user", base_dir=temp_spaces_dir)
    v1_bytes = b"RIFF\x18\x00\x00\x00WEBPVP8 v1data"
    w1 = vfs.write_file("/media/banner.webp", v1_bytes, mime_type="image/webp")
    bkp = vfs.save_file_backup("/media/banner.webp")
    assert bkp is not None

    # Overwrite with v2 and attach metadata for v2
    v2_bytes = b"RIFF\x18\x00\x00\x00WEBPVP8 v2data-modified"
    w2 = vfs.write_file("/media/banner.webp", v2_bytes, mime_type="image/webp")
    vfs.set_media_meta("/media/banner.webp", source_sha256=w2["sha256"], probe={"width": 100, "height": 50})

    # Mismatch path or missing backup_id raises FileNotFoundError
    with pytest.raises(FileNotFoundError):
        vfs.restore_file_backup("/media/other.webp", bkp["backup_id"])
    with pytest.raises(FileNotFoundError):
        vfs.restore_file_backup("/media/banner.webp", "bkp_nonexistent")

    # Restore v1
    restored = vfs.restore_file_backup("/media/banner.webp", bkp["backup_id"], updated_by="undo-test")
    assert restored["restored"] is True
    assert restored["sha256"] == w1["sha256"]
    assert restored["updated_by"] == "undo-test"
    rec = vfs.read_file("/media/banner.webp", as_text=False)
    assert base64.b64decode(rec["content_b64"]) == v1_bytes
    assert rec["mime_type"] == "image/webp"
    # Meta for v2 was invalidated on restore
    assert vfs.get_media_meta("/media/banner.webp") is None


def _make_minimal_png(w: int, h: int, color_type: int = 6) -> bytes:
    ihdr = struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)
    ihdr_chunk = struct.pack(">I", len(ihdr)) + b"IHDR" + ihdr + struct.pack(">I", zlib.crc32(b"IHDR" + ihdr) & 0xFFFFFFFF)
    idat_raw = zlib.compress(b"\x00" * (h * (1 + w * 4)))
    idat_chunk = struct.pack(">I", len(idat_raw)) + b"IDAT" + idat_raw + struct.pack(">I", zlib.crc32(b"IDAT" + idat_raw) & 0xFFFFFFFF)
    iend_chunk = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND") & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + ihdr_chunk + idat_chunk + iend_chunk


def _make_jpeg_with_exif(raw_w: int, raw_h: int, orientation: int) -> bytes:
    # Build minimal little-endian TIFF EXIF APP1 with 1 IFD0 tag (0x0112 Orientation)
    tiff = bytearray(b"II")
    tiff.extend(struct.pack("<HI", 42, 8))
    tiff.extend(struct.pack("<H", 1))
    tiff.extend(struct.pack("<HHII", 0x0112, 3, 1, orientation))
    tiff.extend(struct.pack("<I", 0))
    app1_payload = b"Exif\x00\x00" + bytes(tiff)
    app1 = b"\xff\xe1" + struct.pack(">H", len(app1_payload) + 2) + app1_payload
    # SOF0 marker: precision=8, height, width, components=3
    sof0_payload = struct.pack(">BHHB", 8, raw_h, raw_w, 3) + b"\x01\x11\x00\x02\x11\x00\x03\x11\x00"
    sof0 = b"\xff\xc0" + struct.pack(">H", len(sof0_payload) + 2) + sof0_payload
    return b"\xff\xd8" + app1 + sof0 + b"\xff\xda\x00\x02\xff\xd9"


def test_file_inspector_pure_python_probes_and_dxf_counts():
    # 1. PNG
    png_bytes = _make_minimal_png(120, 80, color_type=6)
    p_png = file_inspector._probe_png_dim(png_bytes)
    assert p_png == {"width": 120, "height": 80, "has_alpha": True, "is_animated": False, "frame_count": 1}

    # 2. JPEG + EXIF Orientation 6 (90 CW -> swaps raw 100x50 to 50x100)
    jpg_bytes = _make_jpeg_with_exif(100, 50, orientation=6)
    p_jpg = file_inspector._probe_jpeg_dim(jpg_bytes)
    assert p_jpg is not None
    assert p_jpg["width"] == 50 and p_jpg["height"] == 100
    assert p_jpg["exif_orientation"] == 6

    # 3. WebP (VP8L & VP8X animated)
    vp8l_bits = (319 & 0x3FFF) | ((239 & 0x3FFF) << 14) | (1 << 28)  # 320x240 with alpha
    vp8l_body = b"\x2f" + struct.pack("<I", vp8l_bits)
    webp_vp8l = b"RIFF" + struct.pack("<I", 12 + len(vp8l_body)) + b"WEBPVP8L" + struct.pack("<I", len(vp8l_body)) + vp8l_body
    p_vp8l = file_inspector._probe_webp_dim(webp_vp8l)
    assert p_vp8l == {"width": 320, "height": 240, "has_alpha": True, "is_animated": False, "frame_count": 1}

    vp8x_body = bytes([0x12, 0, 0, 0]) + (639).to_bytes(3, "little") + (359).to_bytes(3, "little")
    anmf_chunk = b"ANMF" + struct.pack("<I", 0)
    webp_vp8x = (
        b"RIFF"
        + struct.pack("<I", 4 + 8 + len(vp8x_body) + 2 * len(anmf_chunk))
        + b"WEBPVP8X"
        + struct.pack("<I", len(vp8x_body))
        + vp8x_body
        + anmf_chunk
        + anmf_chunk
    )
    p_vp8x = file_inspector._probe_webp_dim(webp_vp8x)
    assert p_vp8x == {"width": 640, "height": 360, "has_alpha": True, "is_animated": True, "frame_count": 2}

    # 4. GIF (2 frames)
    gif_bytes = (
        b"GIF89a"
        + struct.pack("<HHBBB", 64, 32, 0x00, 0, 0)
        + b"\x21\xf9\x04\x01\x00\x00\x00\x00"
        + b"\x2c" + struct.pack("<HHHHB", 0, 0, 64, 32, 0) + b"\x02\x00"
        + b"\x2c" + struct.pack("<HHHHB", 0, 0, 64, 32, 0) + b"\x02\x00"
        + b"\x3b"
    )
    p_gif = file_inspector._probe_gif_dim(gif_bytes)
    assert p_gif == {"width": 64, "height": 32, "has_alpha": True, "is_animated": True, "frame_count": 2}

    # 5. SVG
    svg_bytes = b'<svg xmlns="http://www.w3.org/2000/svg" width="400" viewBox="0 0 800 400"><rect width="10" height="10"/></svg>'
    p_svg = file_inspector._probe_svg_dim(svg_bytes)
    assert p_svg is not None
    assert p_svg["width"] == 400 and p_svg["height"] == 200
    assert p_svg["viewBox"] == [0.0, 0.0, 800.0, 400.0]

    # 6. WAV + 128-bucket waveform_peaks
    sr = 8000
    samples = [16384 if (i % 16) < 8 else -16384 for i in range(1024)]
    pcm = struct.pack(f"<{len(samples)}h", *samples)
    fmt_chunk = b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, sr, sr * 2, 2, 16)
    data_chunk = b"data" + struct.pack("<I", len(pcm)) + pcm
    wav_bytes = b"RIFF" + struct.pack("<I", 4 + len(fmt_chunk) + len(data_chunk)) + b"WAVE" + fmt_chunk + data_chunk
    p_wav = file_inspector._probe_wav_meta(wav_bytes)
    assert p_wav is not None
    assert p_wav["sample_rate"] == 8000 and p_wav["channels"] == 1
    assert abs(p_wav["duration_sec"] - (1024 / 8000)) < 1e-3
    assert len(p_wav["waveform_peaks"]) == 128
    assert all(0.0 <= pk <= 1.0 for pk in p_wav["waveform_peaks"])
    assert max(p_wav["waveform_peaks"]) > 0.4

    # 7. MP4 (ftyp + moov/mvhd/trak/tkhd/stsd)
    def _box(btype: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", 8 + len(payload)) + btype + payload

    mvhd = _box(b"mvhd", struct.pack(">I", 0) + struct.pack(">IIII", 0, 0, 1000, 2500) + b"\x00" * 80)
    matrix = struct.pack(">9i", 0x00010000, 0, 0, 0, 0x00010000, 0, 0, 0, 0x40000000)
    tkhd_body = struct.pack(">I", 0) + b"\x00" * 36 + matrix + struct.pack(">II", 1280 << 16, 720 << 16)
    tkhd = _box(b"tkhd", tkhd_body)
    stsd = _box(b"stsd", struct.pack(">II", 0, 1) + _box(b"avc1", b"\x00" * 16))
    stbl = _box(b"stbl", stsd)
    minf = _box(b"minf", stbl)
    mdia = _box(b"mdia", minf)
    trak = _box(b"trak", tkhd + mdia)
    mp4_bytes = _box(b"ftyp", b"isom\x00\x00\x02\x00isom") + _box(b"moov", mvhd + trak)
    p_mp4 = file_inspector._probe_mp4_meta(mp4_bytes)
    assert p_mp4 is not None
    assert p_mp4["duration_sec"] == 2.5
    assert p_mp4["width"] == 1280 and p_mp4["height"] == 720
    assert p_mp4["video_codec"] == "h264"

    # 8. GLB
    glb_bytes = generate_minimal_glb_bytes("probe_tri")
    p_glb = file_inspector._probe_glb_summary(glb_bytes)
    assert p_glb is not None
    assert p_glb["vertex_count"] == 3 and p_glb["primitive_count"] == 1
    assert p_glb["is_rigged"] is False and p_glb["draco_compressed"] is False

    # 9. SPZ (gzipped NGSP header)
    spz_raw = struct.pack("<4sIIBBBB", b"NGSP", 2, 2000000, 3, 12, 0, 0) + b"\x00" * 16
    spz_gz = gzip.compress(spz_raw)
    p_spz = file_inspector._probe_spz_summary(spz_gz)
    assert p_spz is not None
    assert p_spz["version"] == 2 and p_spz["num_points"] == 2000000
    assert p_spz["sh_degree"] == 3 and p_spz["fractional_bits"] == 12
    assert file_inspector._probe_spz_summary(gzip.compress(b"BAD!1234567890123456")) is None

    # 10. PDF
    pdf_bytes = b"%PDF-1.4\n1 0 obj<</Type/Pages/Count 3/Kids[2 0 R]>>endobj\n2 0 obj<</Type/Page/MediaBox[0 0 612 792]>>endobj\n%%EOF"
    p_pdf = file_inspector._probe_pdf_summary(pdf_bytes)
    assert p_pdf == {"pdf_page_count": 3, "pdf_page_size_pt": [612.0, 792.0]}

    # 11. DXF segment_count & circle_count + inspect_binary_file media_probe
    dxf_bytes = b"0\nSECTION\n2\nENTITIES\n0\nLINE\n10\n0\n20\n0\n11\n10\n21\n5\n0\nCIRCLE\n10\n5\n20\n5\n40\n2\n0\nENDSEC\n0\nEOF\n"
    dxf_res = file_inspector.inspect_binary_file(dxf_bytes, "/cad/plan.dxf")
    assert dxf_res["kind"] == "dxf"
    assert dxf_res["segment_count"] == 1
    assert dxf_res["circle_count"] == 1
    assert dxf_res["bounds"] == [0.0, 0.0, 10.0, 7.0]
    assert dxf_res["media_probe"]["modality"] == "vector"
    assert dxf_res["media_probe"]["dxf_segment_count"] == 1

    png_res = file_inspector.inspect_binary_file(png_bytes, "/img/test.png")
    assert png_res["kind"] == "hex"
    assert png_res["media_probe"]["width"] == 120 and png_res["media_probe"]["height"] == 80


