"""Seed Adversarial UI & Usability Test Suite for TinCan Mesh OS.

Continuously expanded and revised by the `tincan-ui-bug-hunter` agent.
Targets real-world power-user usability across:
  1. Home Folder Import & Text Asset workflows (safe local import, unicode/XSS,
     path-traversal rejection, text asset editing & saving).
  2. Video & Media Asset workflows (Watch Party playlist, HTTP 206 Range
     streaming, out-of-bounds 416 handling, missing media 404, resize handles).
  3. Aeonik Celadon & Ink style & embedded JS integrity.
"""

from __future__ import annotations

import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, Optional
import urllib.parse

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
AEONIK_UI_FILES = [
    REPO_ROOT / "iot_federated_agent_memory" / "workstation_ui.py",
    REPO_ROOT / "iot_federated_agent_memory" / "skill_graph_ui.py",
    REPO_ROOT / "iot_federated_agent_memory" / "talk_unified_ui.py",
    REPO_ROOT / "iot_federated_agent_memory" / "token_vault_ui.py",
    REPO_ROOT / "iot_federated_agent_memory" / "node_studio_ui.py",
]
FORBIDDEN_LEGACY_CLASSES = (
    "bg-slate-900",
    "bg-slate-950",
    "bg-gray-900",
    "text-cyan-400",
    "border-cyan-500",
    "shadow-cyan-500",
)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _req(
    port: int,
    method: str,
    path: str,
    body: Optional[Dict[str, Any]] = None,
    headers: Optional[Dict[str, str]] = None,
    raw_body: Optional[bytes] = None,
) -> Dict[str, Any]:
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=8.0)
    hdrs = dict(headers or {})
    payload = None
    if raw_body is not None:
        payload = raw_body
        hdrs.setdefault("Content-Type", "application/json")
    elif body is not None:
        payload = json.dumps(body).encode("utf-8")
        hdrs.setdefault("Content-Type", "application/json")
    try:
        conn.request(method, path, body=payload, headers=hdrs)
        resp = conn.getresponse()
        raw = resp.read()
        return {
            "status": resp.status,
            "headers": {k.lower(): v for k, v in resp.getheaders()},
            "body": raw.decode("utf-8", errors="replace"),
        }
    finally:
        conn.close()


@pytest.fixture(scope="module")
def ephemeral_tincan_server():
    port = _free_port()
    tmp_data = tempfile.mkdtemp(prefix="tincan_adv_pytest_")
    env = os.environ.copy()
    env["TINCAN_DATA_DIR"] = tmp_data
    env["PORT"] = str(port)
    env["PYTHONUNBUFFERED"] = "1"

    proc = subprocess.Popen(
        [sys.executable, str(REPO_ROOT / "server.py"), "--port", str(port)],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    ready = False
    deadline = time.time() + 15.0
    while time.time() < deadline:
        try:
            r = _req(port, "GET", "/")
            if r["status"] in (200, 301, 302):
                ready = True
                break
        except Exception:
            pass
        time.sleep(0.25)

    if not ready:
        proc.terminate()
        shutil.rmtree(tmp_data, ignore_errors=True)
        pytest.fail(f"Ephemeral TinCan server failed to start on port {port}")

    try:
        yield port
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        shutil.rmtree(tmp_data, ignore_errors=True)


class TestAdversarialHomeFolderAndTextAssets:
    """Adversarial usability tests for importing home folders and working on text assets."""

    @pytest.mark.parametrize(
        "bad_path",
        [
            "../../etc/passwd",
            "/etc/passwd",
            "notes/../../../.env",
            "..%2F..%2Fetc%2Fpasswd",
        ],
    )
    def test_space_file_rejects_path_traversal(self, ephemeral_tincan_server: int, bad_path: str):
        for extra in ({}, {"raw": "1"}):
            params = {"owner_id": "adv_user", "path": bad_path, **extra}
            q = urllib.parse.urlencode(params)
            res = _req(ephemeral_tincan_server, "GET", f"/api/space/file?{q}")
            assert res["status"] in (400, 403, 404), f"Path traversal GET ({extra}) returned unexpected status: {res}"
            assert "root:x:0:0" not in res["body"], "Leaked /etc/passwd via path traversal"

    def test_space_create_fork_run_reject_malformed_json_and_non_object_payloads_with_400(
        self, ephemeral_tincan_server: int
    ):
        for ep in ("/api/space/create", "/api/space/fork", "/api/space/run"):
            r_bad_json = _req(ephemeral_tincan_server, "POST", ep, raw_body=b"{malformed json")
            assert r_bad_json["status"] == 400, (
                f"POST {ep} must return 400 on malformed JSON (not 500), got {r_bad_json['status']}: {r_bad_json['body']}"
            )
            r_arr = _req(ephemeral_tincan_server, "POST", ep, raw_body=b'["not","an","object"]')
            assert r_arr["status"] == 400, (
                f"POST {ep} must return 400 on non-object JSON array (not 500), got {r_arr['status']}: {r_arr['body']}"
            )

    def test_text_asset_unicode_and_html_roundtrip(self, ephemeral_tincan_server: int):
        content = "# Café Note\r\n<script>window.__xss=1</script>\n日本語テスト 🚀\n"
        res = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={
                "owner_id": "adv_user",
                "path": "/notes/unicode_asset.md",
                "content": content,
            },
        )
        assert res["status"] == 200, f"Saving unicode/HTML text asset failed: {res}"
        q = urllib.parse.urlencode({"owner_id": "adv_user", "path": "/notes/unicode_asset.md"})
        read_res = _req(ephemeral_tincan_server, "GET", f"/api/space/file?{q}")
        assert read_res["status"] == 200, f"Reading back unicode text asset failed: {read_res}"
        parsed = json.loads(read_res["body"])
        assert parsed.get("content") == content, "Unicode/HTML/CRLF text asset corrupted on roundtrip"

        empty_res = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={"owner_id": "adv_user", "path": "/notes/empty_asset.txt", "content": ""},
        )
        assert empty_res["status"] == 200, f"Saving empty text asset failed: {empty_res}"
        q_empty = urllib.parse.urlencode({"owner_id": "adv_user", "path": "/notes/empty_asset.txt"})
        read_empty = _req(ephemeral_tincan_server, "GET", f"/api/space/file?{q_empty}")
        parsed_empty = json.loads(read_empty["body"])
        assert read_empty["status"] == 200 and parsed_empty.get("content") == "", (
            "0-byte text asset returned content=None instead of '', which hides #viewerEditBtn "
            f"and forces binary inspector in Space UI: {parsed_empty}"
        )

        # Filename with spaces, quotes, and HTML payload must roundtrip cleanly
        tricky_path = '/notes/draft "v2" <img onerror=1>.md'
        tricky_res = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={"owner_id": "adv_user", "path": tricky_path, "content": "# Tricky\n"},
        )
        assert tricky_res["status"] == 200, f"Saving tricky filename failed: {tricky_res}"
        q_tricky = urllib.parse.urlencode({"owner_id": "adv_user", "path": tricky_path})
        read_tricky = _req(ephemeral_tincan_server, "GET", f"/api/space/file?{q_tricky}")
        assert read_tricky["status"] == 200 and json.loads(read_tricky["body"]).get("content") == "# Tricky\n"

    def test_raw_html_asset_enforces_sandbox_csp_against_stored_xss(self, ephemeral_tincan_server: int):
        html_payload = "<!doctype html><html><body><script>window.__xss=1</script></body></html>"
        save_res = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={
                "owner_id": "adv_user",
                "path": "/notes/xss_probe.html",
                "content": html_payload,
            },
        )
        assert save_res["status"] == 200, f"Saving HTML asset failed: {save_res}"
        q = urllib.parse.urlencode({"raw": "1", "owner_id": "adv_user", "path": "/notes/xss_probe.html"})
        raw_res = _req(ephemeral_tincan_server, "GET", f"/api/space/file?{q}")
        assert raw_res["status"] == 200, f"Fetching raw HTML asset failed: {raw_res}"
        ctype = raw_res["headers"].get("content-type", "").lower()
        csp = raw_res["headers"].get("content-security-policy", "").lower()
        if "text/html" in ctype:
            assert "sandbox" in csp, (
                f"Stored XSS: /api/space/file?raw=1 served {ctype!r} without Content-Security-Policy: sandbox "
                f"(headers={raw_res['headers']})"
            )

    def test_space_file_malformed_base64_returns_400_not_500(self, ephemeral_tincan_server: int):
        res = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={
                "owner_id": "adv_user",
                "path": "/notes/malformed.bin",
                "content": "!!!not-valid-base64!!!",
                "is_base64": True,
            },
        )
        assert res["status"] == 400, f"Malformed base64 should return 400, got {res['status']}: {res['body']}"

    def test_drive_mirror_invalid_depth_returns_400_not_500(self, ephemeral_tincan_server: int):
        for bad_depth in ("abc", "", "1.5"):
            res = _req(ephemeral_tincan_server, "GET", f"/api/drive/mirror?depth={urllib.parse.quote(bad_depth)}")
            assert res["status"] == 400, (
                f"/api/drive/mirror?depth={bad_depth!r} must return 400 (not 500), got {res['status']}: {res['body']}"
            )
            assert json.loads(res["body"]).get("error"), "400 response must include JSON error message"
        for extreme_depth in ("-5", "999999"):
            res_ext = _req(ephemeral_tincan_server, "GET", f"/api/drive/mirror?depth={extreme_depth}")
            assert res_ext["status"] < 500, f"/api/drive/mirror?depth={extreme_depth} crashed with 5xx: {res_ext}"

    def test_home_folder_import_no_server_crash(self, ephemeral_tincan_server: int):
        with tempfile.TemporaryDirectory(prefix="tincan_sim_home_") as fake_home:
            hp = Path(fake_home)
            (hp / "readme.md").write_text("# My Home Asset\n", encoding="utf-8")
            (hp / "draft with spaces.txt").write_text("hello world\n", encoding="utf-8")
            (hp / "café_日本語.md").write_text("# Unicode asset\n", encoding="utf-8")
            (hp / ".env").write_text("SHOULD_NOT_LEAK=1\n", encoding="utf-8")
            nested = hp / "projects" / "deep"
            nested.mkdir(parents=True)
            (nested / "notes.txt").write_text("nested note\n", encoding="utf-8")
            (hp / "<img src=x onerror=alert(1)>.md").write_text("# XSS filename\n", encoding="utf-8")
            restricted = hp / "no_perm_dir"
            restricted.mkdir()
            (restricted / "secret.txt").write_text("SHOULD_NOT_LEAK_PERM=1\n", encoding="utf-8")
            try:
                (hp / "escape_symlink.txt").symlink_to("/etc/passwd")
                (hp / "dangling_symlink.md").symlink_to("/nonexistent/tincan_dangling_target")
            except OSError:
                pass
            os.chmod(restricted, 0o000)
            try:
                res = _req(
                    ephemeral_tincan_server,
                    "POST",
                    "/api/space/import",
                    body={"owner": "adv_user", "source_dir": str(hp)},
                )
            finally:
                os.chmod(restricted, 0o755)
            assert res["status"] < 500, f"/api/space/import crashed with 5xx: {res}"
            try:
                parsed = json.loads(res["body"])
            except Exception as exc:
                pytest.fail(f"/api/space/import returned non-JSON body on local folder payload: {exc} ({res['body'][:200]})")
            assert isinstance(parsed, dict), f"/api/space/import must return JSON object, got {type(parsed).__name__}"
            assert "SHOULD_NOT_LEAK" not in res["body"], "Home folder import leaked .env or restricted dir contents"
            assert "root:x:0:0" not in res["body"], "Home folder import followed symlink to /etc/passwd"

    def test_drive_mirror_blocks_sensitive_home_secrets(self):
        from iot_federated_agent_memory import drive_mirror

        with tempfile.TemporaryDirectory(prefix="tincan_sim_drive_") as fake_home:
            hp = Path(fake_home)
            (hp / "notes.md").write_text("# Safe Note\n", encoding="utf-8")
            (hp / ".env").write_text("OPENAI_API_KEY=sk-synthetic-secret-test\n", encoding="utf-8")
            ssh_dir = hp / ".ssh"
            ssh_dir.mkdir()
            (ssh_dir / "id_rsa").write_text("-----BEGIN SYNTHETIC PRIVATE KEY-----\n", encoding="utf-8")
            try:
                (hp / "escape_link.txt").symlink_to("/etc/passwd")
            except OSError:
                pass

            # Symlink escaping home root must always be blocked
            with pytest.raises(drive_mirror.MirrorAccessError):
                drive_mirror.read_text_preview(str(hp), "/escape_link.txt")

            # Sensitive secret dotfiles (.env, .ssh/id_rsa) must be blocked on both preview and raw reads
            for secret_rel in ("/.env", "/.ssh/id_rsa"):
                with pytest.raises(
                    drive_mirror.MirrorAccessError,
                    match=".",
                ):
                    drive_mirror.read_text_preview(str(hp), secret_rel)
                with pytest.raises(
                    drive_mirror.MirrorAccessError,
                    match=".",
                ):
                    drive_mirror.open_raw(str(hp), secret_rel)

    def test_space_file_rejects_null_byte_path_and_non_string_content(self, ephemeral_tincan_server: int):
        r_nul = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={
                "owner_id": "adv_user",
                "path": "/notes/null\x00byte.txt",
                "content": "hello",
            },
        )
        assert r_nul["status"] == 400, (
            f"POST /api/space/file must reject NUL bytes in path with 400, got {r_nul['status']}: {r_nul['body']}"
        )

        r_dict = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={
                "owner_id": "adv_user",
                "path": "/notes/non_string_content.txt",
                "content": {"unexpected": "dict"},
            },
        )
        assert r_dict["status"] == 400, (
            f"POST /api/space/file must reject non-string content with 400 (not 500), "
            f"got {r_dict['status']}: {r_dict['body']}"
        )

    def test_space_notes_rejects_non_string_body_without_500(self, ephemeral_tincan_server: int):
        res = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/notes",
            body={
                "owner_id": "adv_user",
                "action": "add",
                "body": {"nested": "not a string"},
            },
        )
        assert res["status"] == 400, (
            f"POST /api/space/notes crashed or accepted non-string body: {res['status']} {res['body']}"
        )

    @pytest.mark.parametrize("endpoint", ["/api/drive/ls", "/api/drive/file", "/api/drive/raw"])
    def test_drive_endpoints_reject_null_byte_paths_with_400_not_500(
        self, ephemeral_tincan_server: int, endpoint: str
    ):
        res = _req(ephemeral_tincan_server, "GET", f"{endpoint}?path=/foo%00bar")
        assert res["status"] == 400, (
            f"GET {endpoint}?path=/foo%00bar crashed or returned non-400: {res['status']} {res['body']}"
        )

    def test_space_file_patch_delete_and_unhashable_owner_return_4xx_not_500(
        self, ephemeral_tincan_server: int
    ):
        seed = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={"owner_id": "adv_user", "path": "/notes/patch_target.md", "content": "hello world\n"},
        )
        assert seed["status"] == 200

        r_miss = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={
                "owner_id": "adv_user",
                "path": "/notes/patch_target.md",
                "action": "patch",
                "target": "NON_EXISTENT_SNIPPET",
                "replacement": "new",
            },
        )
        assert 400 <= r_miss["status"] < 500, (
            f"POST /api/space/file patch with missing target should return 4xx, got {r_miss['status']}: {r_miss['body']}"
        )

        r_bad_target = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={
                "owner_id": "adv_user",
                "path": "/notes/patch_target.md",
                "action": "patch",
                "target": ["not", "a", "string"],
                "replacement": "new",
            },
        )
        assert r_bad_target["status"] == 400, (
            f"POST /api/space/file patch with non-string target should return 400, "
            f"got {r_bad_target['status']}: {r_bad_target['body']}"
        )

        r_del = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={
                "owner_id": "adv_user",
                "path": "/notes/does_not_exist_adv.md",
                "action": "delete",
            },
        )
        assert r_del["status"] == 404, (
            f"POST /api/space/file delete on missing file should return 404, got {r_del['status']}: {r_del['body']}"
        )

        r_owner = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/file",
            body={
                "owner_id": ["unhashable_list"],
                "path": "/notes/bad_owner.md",
                "content": "hi",
            },
        )
        assert r_owner["status"] == 400, (
            f"POST /api/space/file with non-string owner_id should return 400, "
            f"got {r_owner['status']}: {r_owner['body']}"
        )

    def test_space_notes_propose_commit_revert_reject_malformed_payloads_without_500(
        self, ephemeral_tincan_server: int
    ):
        r_bad_json = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/notes/propose",
            raw_body=b"{malformed json",
        )
        assert r_bad_json["status"] == 400, (
            f"POST /api/space/notes/propose must return 400 on malformed JSON, got {r_bad_json['status']}: {r_bad_json['body']}"
        )

        r_propose_bad_types = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/notes/propose",
            body={
                "owner_id": "adv_user",
                "note_ids": "not-a-list",
                "instruction": {"nested": "not-a-string"},
                "note_body": ["not-a-string"],
            },
        )
        assert 400 <= r_propose_bad_types["status"] < 500, (
            f"POST /api/space/notes/propose crashed with {r_propose_bad_types['status']} on non-string/non-list fields: "
            f"{r_propose_bad_types['body']}"
        )

        r_commit = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/notes/commit",
            body={"owner_id": "adv_user", "plan_id": {"bad": "dict"}},
        )
        assert r_commit["status"] in (400, 404), (
            f"POST /api/space/notes/commit crashed on non-string plan_id: {r_commit['status']} {r_commit['body']}"
        )

        r_revert = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/space/notes/revert",
            body={"owner_id": "adv_user", "version_id": ["bad_list"]},
        )
        assert r_revert["status"] in (400, 404), (
            f"POST /api/space/notes/revert crashed on non-string version_id: {r_revert['status']} {r_revert['body']}"
        )

    def test_drive_mirror_and_ls_handle_symlinks_permission_denied_and_clean_relpaths(self):
        from iot_federated_agent_memory import drive_mirror

        with tempfile.TemporaryDirectory(prefix="tincan_sim_home_adv_") as fake_home:
            hp = Path(fake_home)
            (hp / "notes.md").write_text("# Safe\n", encoding="utf-8")
            xss_name = "<img src=x onerror=alert(1)>.md"
            (hp / xss_name).write_text("# XSS filename\n", encoding="utf-8")
            restricted = hp / "restricted_dir"
            restricted.mkdir()
            (restricted / "hidden.txt").write_text("cant read\n", encoding="utf-8")
            loop_dir = hp / "loop_dir"
            loop_dir.mkdir()
            try:
                (hp / "escape_dir").symlink_to("/etc")
                (hp / "dangling.md").symlink_to("/nonexistent/tincan_dangling_target")
                (loop_dir / "self_loop").symlink_to(loop_dir)
            except OSError:
                pass

            os.chmod(restricted, 0o000)
            try:
                # gather_mirror must not hang on symlink cycles or crash on permission-denied dirs
                mirror = drive_mirror.gather_mirror(str(hp), max_depth=3)
                assert isinstance(mirror, dict) and "places" in mirror

                # list_dir on escaping symlink must raise MirrorAccessError
                with pytest.raises(drive_mirror.MirrorAccessError):
                    drive_mirror.list_dir(str(hp), "/escape_dir")

                # list_dir on permission-denied dir must return clean relative path (no ../.. host path leak)
                res = drive_mirror.list_dir(str(hp), "/restricted_dir")
                assert res.get("path") == "/restricted_dir", (
                    f"drive_mirror.list_dir leaked host traversal path on symlinked root (e.g. /var -> /private/var): "
                    f"{res.get('path')!r}"
                )
            finally:
                os.chmod(restricted, 0o755)

    def test_notebook_preview_escapes_base64_image_xss_and_uses_aeonik_chrome(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m_esc = re.search(r"function rangerEsc\(s\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        m_nb = re.search(r"function renderNotebookView\(view\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        m_csv = re.search(r"function _parseCsvRows\(text, delim\)\s*\{.*?\n    \}\s*\n\s*function renderCsvTableView\(view\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        assert m_esc and m_nb and m_csv, "Expected rangerEsc / renderNotebookView / renderCsvTableView in mesh_os_ui.py"

        node = shutil.which("node")
        assert node is not None, "Node.js is required for notebook XSS VM check"

        src_bundle = "\n".join([m_esc.group(0), m_nb.group(0), m_csv.group(0)])
        harness = r"""
const vm = require('vm');
const assert = require('assert');
const box = { innerHTML: '' };
const sandbox = {
  window: { addEventListener() {} },
  document: { getElementById(id) { return id === 'finderRichContainer' ? box : null; } },
  rangerExt: () => 'csv',
  rangerShowPane() {},
  renderTextView() {},
  console,
};
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);

const maliciousNb = JSON.stringify({
  cells: [{
    cell_type: 'code',
    execution_count: 1,
    source: ['print(1)'],
    outputs: [{ data: { 'image/png': '" onerror="window.__xss=1' } }],
  }],
  metadata: { kernelspec: { language: 'python' } },
});
sandbox.renderNotebookView({ path: '/notes/evil.ipynb', name: 'evil.ipynb', text: maliciousNb });
assert.ok(
  !box.innerHTML.includes('onerror="window.__xss=1'),
  'Stored XSS: renderNotebookView() interpolated unescaped image/png base64 into <img src>: ' + box.innerHTML
);
for (const legacy of ['bg-slate-950', 'bg-slate-900', 'text-cyan-300', 'text-cyan-200']) {
  assert.ok(
    !box.innerHTML.includes(legacy),
    'Aeonik Celadon violation: renderNotebookView() injected legacy class ' + legacy
  );
}

sandbox.renderCsvTableView({ path: '/notes/data.csv', name: 'data.csv', text: 'a,b\n1,2\n' });
for (const legacy of ['bg-slate-950', 'bg-slate-900', 'text-emerald-300']) {
  assert.ok(
    !box.innerHTML.includes(legacy),
    'Aeonik Celadon violation: renderCsvTableView() injected legacy class ' + legacy
  );
}
process.stdout.write('NOTEBOOK_AND_CSV_SAFE');
"""
        run = subprocess.run([node, "-e", harness], input=src_bundle, text=True, capture_output=True, check=False)
        assert run.returncode == 0, (
            f"Notebook XSS / Aeonik Celadon check failed:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
        )
        assert run.stdout.strip() == "NOTEBOOK_AND_CSV_SAFE"

    def test_drive_readonly_text_file_hides_edit_button_and_html_iframe_is_sandboxed(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m_iframe = re.search(r'<iframe\s+id="finderHtmlFrame"[^>]*>', MESH_OS_HTML_UI)
        assert m_iframe, "#finderHtmlFrame not found in mesh_os_ui.py"
        assert "sandbox=" in m_iframe.group(0), (
            f"Security bug: #finderHtmlFrame lacks sandbox attribute (allows same-origin JS execution on blob:/raw HTML preview): "
            f"{m_iframe.group(0)}"
        )

        m_show = re.search(r"function showFileInViewer\(view\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        assert m_show, "showFileInViewer() not found in mesh_os_ui.py"
        node = shutil.which("node")
        assert node is not None, "Node.js is required for showFileInViewer VM check"

        harness = r"""
const vm = require('vm');
const assert = require('assert');
function makeEl(id) {
  return {
    id, textContent: '', title: '', className: '', href: '',
    classList: {
      _set: new Set(),
      toggle(c, f) { if (f) this._set.add(c); else this._set.delete(c); },
      contains(c) { return this._set.has(c); }
    },
  };
}
const els = new Map();
const sandbox = {
  window: { addEventListener() {} },
  document: { getElementById(id) { if (!els.has(id)) els.set(id, makeEl(id)); return els.get(id); } },
  rangerView: null, rangerUrls: [], rangerRaw: false, rangerEditing: false,
  _finderMediaZoomMode: 'fit', _finderMediaZoomScale: 1.0, _finderHtmlViewportPreset: 'fit',
  driveState: { provider: 'server', rootLabel: '~' },
  URL: { revokeObjectURL() {} },
  rangerKind: () => 'markdown',
  rangerIcon: () => '📄',
  rangerFmtSize: () => '12 B',
  rangerFmtTime: () => 'now',
  renderViewerBody() {},
  updateFinderMediaToolbar() {},
  ideOnView() {},
  console,
};
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);
sandbox.showFileInViewer({
  source: 'drive',
  path: '/readme.md',
  name: 'readme.md',
  text: '# Home Folder Read-Only Note',
  binary: false,
  mime: 'text/markdown',
});
const editBtn = els.get('viewerEditBtn');
assert.ok(
  editBtn.classList.contains('hidden'),
  'Dead button UX bug: #viewerEditBtn (Edit) is visible on read-only Home Folder drive files even though toggleViewerEdit() silently no-ops for source !== space'
);
process.stdout.write('DRIVE_VIEWER_OK');
"""
        run = subprocess.run([node, "-e", harness], input=m_show.group(0), text=True, capture_output=True, check=False)
        assert run.returncode == 0, (
            f"Read-only Home Folder viewer edit button check failed:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
        )
        assert run.stdout.strip() == "DRIVE_VIEWER_OK"

    def test_switching_files_in_space_sidebar_preserves_unsaved_editor_buffer(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m_open = re.search(r"async function openAgentSpaceFile\(path\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        m_onview = re.search(r"function ideOnView\(view\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        m_act = re.search(r"async function ideActivate\(key\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        assert m_open and m_onview and m_act, "Expected openAgentSpaceFile / ideOnView / ideActivate in mesh_os_ui.py"

        node = shutil.which("node")
        assert node is not None, "Node.js is required for unsaved editor buffer VM check"

        src_bundle = "\n".join([m_open.group(0), m_onview.group(0), m_act.group(0)])
        harness = r"""
const vm = require('vm');
const assert = require('assert');
const els = new Map([
  ['activeFilePath', { textContent: '' }],
  ['agentspaceEditor', { value: '# Unsaved important user edits\n' }],
]);
const sandbox = {
  window: {},
  document: { getElementById(id) { return els.get(id) || null; } },
  currentSpaceScope: 'user',
  currentSpaceOwner: 'adv_user',
  currentSpaceFile: '/notes/draft.md',
  singleWindowParam: '',
  rangerEditing: true,
  ideClosedAll: false,
  ideActiveKey: 'space:/notes/draft.md',
  ideTabs: [{
    key: 'space:/notes/draft.md',
    source: 'space',
    path: '/notes/draft.md',
    name: 'draft.md',
    view: { source: 'space', path: '/notes/draft.md', name: 'draft.md', text: '# Original server content\n' },
    dirty: true,
    buffer: null,
  }],
  ideKey: (v) => (v.source || 'space') + ':' + v.path,
  ideRenderTabs() {},
  ideUpdateStatus() {},
  toggleViewerEdit() {},
  markRangerSelected() {},
  _findSpaceLsEntry: () => null,
  rangerExt: (p) => String(p).split('.').pop(),
  rangerKind: () => 'markdown',
  _buildSpaceRawUrl: () => '',
  _probeSpaceMedia: async () => null,
  showViewerError(p, msg) { throw new Error('Viewer error on ' + p + ': ' + msg); },
  showFileInViewer(view) { sandbox.ideOnView(view); },
  fetch: async (url) => {
    const isDraft = String(url).includes('draft.md');
    return {
      ok: true,
      status: 200,
      json: async () => ({
        path: isDraft ? '/notes/draft.md' : '/notes/other.md',
        content: isDraft ? '# Original server content\n' : '# Other file\n',
        mime_type: 'text/markdown',
        size_bytes: 20,
        sha256: 'abc',
        updated_at: 1700000000,
      }),
    };
  },
  console,
};
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);
(async () => {
  // User has unsaved edits in /notes/draft.md and clicks /notes/other.md in the Space sidebar
  await sandbox.openAgentSpaceFile('/notes/other.md');
  const draftTab = sandbox.ideTabs.find(t => t.key === 'space:/notes/draft.md');
  assert.strictEqual(
    draftTab.buffer,
    '# Unsaved important user edits\n',
    'Silent data loss: openAgentSpaceFile() overwrote #agentspaceEditor with "Loading..." without snapshotting dirty tab buffer'
  );
  // Switching back to draft.md must restore unsaved buffer rather than old server content
  await sandbox.ideActivate('space:/notes/draft.md');
  assert.strictEqual(
    els.get('agentspaceEditor').value,
    '# Unsaved important user edits\n',
    'Switching back to dirty tab lost unsaved edits and reverted to server content'
  );
  process.stdout.write('UNSAVED_BUFFER_PRESERVED_OK');
})().catch((err) => { console.error(err); process.exit(1); });
"""
        run = subprocess.run([node, "-e", harness], input=src_bundle, text=True, capture_output=True, check=False)
        assert run.returncode == 0, (
            f"Unsaved text asset buffer preservation check failed:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
        )
        assert run.stdout.strip() == "UNSAVED_BUFFER_PRESERVED_OK"

    def test_home_folder_browser_exposes_import_or_copy_to_space_workflow(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        has_import_api = "/api/space/import" in MESH_OS_HTML_UI
        has_copy_ui = bool(
            re.search(
                r"(import\s+(?:folder|to\s+space)|copy\s+to\s+space|importDrive|copyDriveToSpace)",
                MESH_OS_HTML_UI,
                flags=re.IGNORECASE,
            )
        )
        assert has_import_api or has_copy_ui, (
            "Home Folder Import usability gap: Space Finder (#win-space) browses Home Folder (~) read-only "
            "but exposes neither a UI button/action to import/copy Drive files into editable Space nor any client call to /api/space/import"
        )

    def test_switching_space_owner_and_page_unload_guard_unsaved_text_edits(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m_chg = re.search(r"function ideSpaceChanged\(\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        assert m_chg, "ideSpaceChanged() not found in mesh_os_ui.py"

        node = shutil.which("node")
        assert node is not None, "Node.js is required for ideSpaceChanged unsaved-edits VM check"

        harness = r"""
const vm = require('vm');
const assert = require('assert');
let confirmCalls = 0;
const sandbox = {
  currentSpaceScope: 'user',
  currentSpaceOwner: 'other_user',
  ideSpaceId: 'user:adv_user',
  ideActiveKey: 'space:/notes/unsaved.md',
  ideClosedAll: false,
  ideTabs: [{
    key: 'space:/notes/unsaved.md',
    source: 'space',
    path: '/notes/unsaved.md',
    name: 'unsaved.md',
    dirty: true,
    buffer: '# Critical unsaved draft\n',
  }],
  confirm() { confirmCalls++; return false; },
  ideShowEmpty() {},
  ideRenderTabs() {},
  ideUpdateStatus() {},
  console,
};
vm.runInNewContext(require('fs').readFileSync(0, 'utf8') + '\nideSpaceChanged();', sandbox);
const stillHasDirty = sandbox.ideTabs.some(t => t.key === 'space:/notes/unsaved.md' && t.dirty);
assert.ok(
  confirmCalls >= 1 || stillHasDirty,
  'Silent data loss: ideSpaceChanged() destroyed dirty Space text-asset tabs without prompting or preserving unsaved edits'
);
process.stdout.write('SPACE_SWITCH_DIRTY_GUARD_OK');
"""
        run = subprocess.run([node, "-e", harness], input=m_chg.group(0), text=True, capture_output=True, check=False)
        assert run.returncode == 0, (
            f"Space switch unsaved-edit guard check failed:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
        )
        assert run.stdout.strip() == "SPACE_SWITCH_DIRTY_GUARD_OK"

        has_unload_dirty_guard = bool(
            re.search(
                r"beforeunload.{0,400}(?:ideTabs|dirty|unsaved)",
                MESH_OS_HTML_UI,
                flags=re.DOTALL | re.IGNORECASE,
            )
        )
        assert has_unload_dirty_guard, (
            "Silent data loss: mesh_os_ui.py has no beforeunload dirty-tab guard to warn users before closing/reloading with unsaved text asset edits"
        )


class TestAdversarialVideoAndMediaAssets:
    """Adversarial usability tests for video & media asset workflows."""

    def test_playlist_endpoint_available(self, ephemeral_tincan_server: int):
        res = _req(ephemeral_tincan_server, "GET", "/api/playlist")
        assert res["status"] == 200, f"GET /api/playlist failed: {res}"
        parsed = json.loads(res["body"])
        assert isinstance(parsed, (list, dict))
        items = parsed if isinstance(parsed, list) else parsed.get("playlist", parsed.get("items", []))
        assert isinstance(items, list), f"GET /api/playlist did not return a playlist array: {parsed}"
        for bad_url in ("javascript:alert(1)", "data:text/html,<script>alert(1)</script>"):
            r_xss = _req(
                ephemeral_tincan_server,
                "POST",
                "/api/playlist/add",
                body={"url": bad_url, "title": "XSS Probe", "duration_seconds": 10},
            )
            assert r_xss["status"] == 400, (
                f"POST /api/playlist/add accepted unsafe scheme {bad_url!r} instead of rejecting with 400: "
                f"{r_xss['status']} {r_xss['body']}"
            )

    def test_missing_video_returns_404_not_500(self, ephemeral_tincan_server: int):
        res = _req(ephemeral_tincan_server, "GET", "/videos/nonexistent_adversarial_clip.mp4")
        assert res["status"] == 404, f"Expected 404 for missing MP4, got {res['status']}"

        res_head = _req(ephemeral_tincan_server, "HEAD", "/videos/nonexistent_adversarial_clip.mp4")
        assert res_head["status"] == 404, f"Expected 404 for HEAD missing MP4, got {res_head['status']}"

        res_range = _req(
            ephemeral_tincan_server,
            "GET",
            "/videos/nonexistent_adversarial_clip.mp4",
            headers={"Range": "bytes=0-1023"},
        )
        assert res_range["status"] == 404, (
            f"Expected 404 (not 416/500) for Range GET on missing MP4, got {res_range['status']}: {res_range['body'][:200]}"
        )

        res_nul = _req(ephemeral_tincan_server, "GET", "/videos/clip%00.mp4")
        assert res_nul["status"] in (400, 404), (
            f"Expected 400/404 for NUL-byte video path, got {res_nul['status']}: {res_nul['body'][:200]}"
        )

        q_miss = urllib.parse.urlencode({"raw": "1", "owner_id": "adv_user", "path": "/media/missing_clip.mp4"})
        res_space_miss = _req(
            ephemeral_tincan_server,
            "GET",
            f"/api/space/file?{q_miss}",
            headers={"Range": "bytes=0-1023"},
        )
        assert res_space_miss["status"] == 404, (
            f"Expected 404 for Range GET on missing Space video, got {res_space_miss['status']}: {res_space_miss['body'][:200]}"
        )

    def test_video_range_streaming_and_bounds(self, ephemeral_tincan_server: int):
        videos_dir = REPO_ROOT / "iot_federated_agent_memory" / "assets" / "videos"
        mp4s = sorted(videos_dir.glob("*.mp4")) if videos_dir.exists() else []
        if not mp4s:
            pytest.skip("No sample .mp4 files in assets/videos")
        name = mp4s[0].name
        r_ok = _req(ephemeral_tincan_server, "GET", f"/videos/{name}", headers={"Range": "bytes=0-1023"})
        assert r_ok["status"] == 206, f"Range request should return 206, got {r_ok['status']}"
        assert r_ok["headers"].get("content-range", "").startswith("bytes 0-1023/")
        assert r_ok["headers"].get("content-length") == "1024", (
            f"Range bytes=0-1023 must return Content-Length: 1024, got {r_ok['headers']}"
        )
        r_oob = _req(
            ephemeral_tincan_server,
            "GET",
            f"/videos/{name}",
            headers={"Range": "bytes=999999999-9999999999"},
        )
        assert r_oob["status"] == 416, f"Out-of-bounds Range should return 416, got {r_oob['status']}"
        assert r_oob["headers"].get("content-range", "").startswith("bytes */")
        r_bad = _req(
            ephemeral_tincan_server,
            "GET",
            f"/videos/{name}",
            headers={"Range": "bytes=abc-def"},
        )
        assert r_bad["status"] in (200, 400, 416), f"Malformed Range header returned unexpected status: {r_bad['status']}"
        r_rev = _req(
            ephemeral_tincan_server,
            "GET",
            f"/videos/{name}",
            headers={"Range": "bytes=500-100"},
        )
        assert r_rev["status"] in (200, 400, 416), f"Reversed Range header returned unexpected status: {r_rev['status']}"
        r_head = _req(ephemeral_tincan_server, "HEAD", f"/videos/{name}")
        assert r_head["status"] == 200, f"HEAD /videos/{name} failed: {r_head}"
        assert r_head["headers"].get("accept-ranges") == "bytes", (
            f"HEAD /videos/{name} missing Accept-Ranges: bytes header: {r_head['headers']}"
        )
        r_suffix = _req(
            ephemeral_tincan_server,
            "GET",
            f"/videos/{name}",
            headers={"Range": "bytes=-512"},
        )
        assert r_suffix["status"] in (200, 206), (
            f"Suffix Range request bytes=-512 failed: {r_suffix['status']} {r_suffix['body'][:200]}"
        )
        for trav in ("/videos/..%2f..%2fetc%2fpasswd", "/videos/../../server.py"):
            r_trav = _req(ephemeral_tincan_server, "GET", trav)
            assert r_trav["status"] in (400, 403, 404), (
                f"Video path traversal {trav} returned unexpected status {r_trav['status']}"
            )
            assert "root:x:0:0" not in r_trav["body"] and "def do_GET" not in r_trav["body"]

    def test_media_preview_and_transform_handle_traversal_corrupt_media_and_bad_specs_without_500(
        self, ephemeral_tincan_server: int
    ):
        for bad_path in ("../../etc/passwd", "/media/null%00byte.png"):
            r_prev = _req(
                ephemeral_tincan_server,
                "GET",
                f"/api/media/preview?owner_id=adv_user&path={bad_path}",
            )
            assert r_prev["status"] in (400, 403, 404), (
                f"GET /api/media/preview?path={bad_path} should return 4xx (not 500), "
                f"got {r_prev['status']}: {r_prev['body']}"
            )

        # Upload 0-byte MP4 and corrupt PNG, then request previews
        for mpath, mcontent in (
            ("/media/zero_byte.mp4", ""),
            ("/media/corrupt_img.png", "not-actually-a-valid-png-header"),
        ):
            s = _req(
                ephemeral_tincan_server,
                "POST",
                "/api/space/file",
                body={"owner_id": "adv_user", "path": mpath, "content": mcontent},
            )
            assert s["status"] == 200, f"Failed to seed {mpath}: {s}"
            q = urllib.parse.urlencode({"owner_id": "adv_user", "path": mpath})
            r_corrupt = _req(ephemeral_tincan_server, "GET", f"/api/media/preview?{q}")
            assert 400 <= r_corrupt["status"] < 500, (
                f"GET /api/media/preview on corrupt/0-byte media {mpath} crashed with {r_corrupt['status']}: "
                f"{r_corrupt['body']}"
            )

        # Non-dict spec and non-string save_path on /api/media/transform must return 400, not 500
        r_bad_spec = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/media/transform",
            body={"owner_id": "adv_user", "path": "/media/corrupt_img.png", "spec": ["not", "a", "dict"]},
        )
        assert r_bad_spec["status"] == 400, (
            f"POST /api/media/transform with non-dict spec should return 400, "
            f"got {r_bad_spec['status']}: {r_bad_spec['body']}"
        )

        r_bad_save = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/media/transform",
            body={
                "owner_id": "adv_user",
                "path": "/media/corrupt_img.png",
                "spec": {"target_width": 64},
                "save_path": 12345,
            },
        )
        assert 400 <= r_bad_save["status"] < 500, (
            f"POST /api/media/transform with non-string save_path crashed with {r_bad_save['status']}: "
            f"{r_bad_save['body']}"
        )

        # Invalid non-integer and extreme resize dimensions on /api/media/preview must return 4xx, never 5xx
        q_bad_dim = urllib.parse.urlencode({"owner_id": "adv_user", "path": "/media/corrupt_img.png", "w": "abc", "h": "def"})
        r_bad_dim = _req(ephemeral_tincan_server, "GET", f"/api/media/preview?{q_bad_dim}")
        assert r_bad_dim["status"] == 400, (
            f"GET /api/media/preview with non-integer w/h should return 400, got {r_bad_dim['status']}: {r_bad_dim['body']}"
        )

        q_huge_dim = urllib.parse.urlencode({"owner_id": "adv_user", "path": "/media/corrupt_img.png", "w": "999999", "h": "999999"})
        r_huge_dim = _req(ephemeral_tincan_server, "GET", f"/api/media/preview?{q_huge_dim}")
        assert 400 <= r_huge_dim["status"] < 500, (
            f"GET /api/media/preview with extreme dimensions w=999999 crashed with {r_huge_dim['status']}: {r_huge_dim['body']}"
        )

    def test_media_endpoints_reject_non_string_path_without_connection_drop(
        self, ephemeral_tincan_server: int
    ):
        for ep, payload in (
            ("/api/media/probe", {"owner_id": "adv_user", "path": 12345}),
            ("/api/media/transform", {"owner_id": "adv_user", "path": ["bad"], "spec": {}}),
            ("/api/media/export", {"owner_id": "adv_user", "path": {"bad": 1}, "spec": {}}),
        ):
            try:
                res = _req(ephemeral_tincan_server, "POST", ep, body=payload)
            except Exception as exc:
                pytest.fail(f"POST {ep} dropped connection / crashed handler on non-string path: {type(exc).__name__}: {exc}")
            assert res["status"] == 400, (
                f"POST {ep} should return 400 on non-string path, got {res['status']}: {res['body']}"
            )

    def test_playlist_mutations_reject_null_duration_and_malformed_json_without_500(
        self, ephemeral_tincan_server: int
    ):
        r_null = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/playlist/add",
            body={"url": "https://example.com/adversarial_clip.mp4", "duration_seconds": None},
        )
        assert r_null["status"] < 500, f"/api/playlist/add crashed on null duration_seconds: {r_null}"

        r_upd = _req(ephemeral_tincan_server, "POST", "/api/playlist/update", raw_body=b"{malformed json")
        assert r_upd["status"] == 400, f"/api/playlist/update crashed on malformed JSON: {r_upd}"

        r_rem = _req(ephemeral_tincan_server, "POST", "/api/playlist/remove", raw_body=b"{malformed json")
        assert r_rem["status"] == 400, f"/api/playlist/remove crashed on malformed JSON: {r_rem}"

    def test_playlist_rejects_non_positive_duration_and_non_string_url(
        self, ephemeral_tincan_server: int
    ):
        r_url = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/playlist/add",
            body={"url": {"bad": "dict"}, "duration_seconds": 15},
        )
        assert r_url["status"] == 400, (
            f"POST /api/playlist/add crashed on non-string url: {r_url['status']} {r_url['body']}"
        )

        for bad_dur in (-99, 0):
            r_dur = _req(
                ephemeral_tincan_server,
                "POST",
                "/api/playlist/add",
                body={
                    "url": f"https://example.com/adv_dur_{abs(bad_dur)}.mp4",
                    "duration_seconds": bad_dur,
                },
            )
            if r_dur["status"] == 200:
                stored = json.loads(r_dur["body"]).get("item", {}).get("duration_seconds")
                assert isinstance(stored, int) and stored > 0, (
                    f"POST /api/playlist/add stored non-positive duration_seconds={stored} for input {bad_dur}"
                )
            else:
                assert r_dur["status"] == 400, (
                    f"POST /api/playlist/add returned unexpected status for duration_seconds={bad_dur}: {r_dur}"
                )

        r_upd = _req(
            ephemeral_tincan_server,
            "POST",
            "/api/playlist/update",
            body={"video_id": "adv_dur_99", "duration_seconds": "not_an_int"},
        )
        assert r_upd["status"] == 400, (
            f"POST /api/playlist/update crashed on non-integer duration_seconds: {r_upd['status']} {r_upd['body']}"
        )

    def test_watch_party_playlist_escapes_xss_in_title_creator_and_blocks_javascript_urls(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m = re.search(
            r"function renderPlaylistUI\(\)\s*\{.*?\n    \}",
            MESH_OS_HTML_UI,
            flags=re.DOTALL,
        )
        assert m, "renderPlaylistUI() not found in mesh_os_ui.py"
        fn_src = m.group(0)

        node = shutil.which("node")
        assert node is not None, "Node.js is required for Watch Party XSS VM check"

        harness = r"""
const vm = require('vm');
const assert = require('assert');
function makeEl(id) {
  return {
    id,
    innerText: '',
    innerHTML: '',
    src: '',
    loop: false,
    _attrs: {},
    setAttribute(k, v) { this._attrs[k] = String(v); },
    getAttribute(k) { return this._attrs[k] || null; },
    play() { return Promise.resolve(); },
  };
}
const els = new Map([
  ['playlistCounterBadge', makeEl('playlistCounterBadge')],
  ['playlistQueue', makeEl('playlistQueue')],
  ['nowPlayingTitle', makeEl('nowPlayingTitle')],
  ['relayNativeVideo', makeEl('relayNativeVideo')],
]);
const sandbox = {
  window: { addEventListener() {} },
  document: { getElementById(id) { return els.get(id) || makeEl(id); } },
  playlistVideos: [{
    id: 'vid-xss-1',
    video_id: "bad');window.__xss=3;//",
    title: '<img src=x onerror=window.__xss=1>Demo',
    creator: '<svg onload=window.__xss=2>@evil',
    category: '<b>ad</b>',
    embed_url: 'javascript:alert(1)',
  }],
  currentVideoIdx: 0,
  autoRotateEnabled: true,
  isAdmin: true,
  adminAdWatchCompleted: false,
  currentAdMaxWatchedTime: 0,
  updateAdminAdIntelUI() {},
  console,
};
vm.runInNewContext(require('fs').readFileSync(0, 'utf8') + '\nrenderPlaylistUI();', sandbox);
const nowHtml = els.get('nowPlayingTitle').innerHTML;
const queueHtml = els.get('playlistQueue').innerHTML;
const vidSrc = els.get('relayNativeVideo').src;
assert.ok(!nowHtml.includes('<img src=x'), 'Stored XSS: #nowPlayingTitle rendered raw <img> tag from item.title: ' + nowHtml);
assert.ok(!nowHtml.includes('<svg onload='), 'Stored XSS: #nowPlayingTitle rendered raw <svg> tag from item.creator: ' + nowHtml);
assert.ok(!queueHtml.includes('<img src=x'), 'Stored XSS: #playlistQueue rendered raw <img> tag from v.title: ' + queueHtml);
assert.ok(!queueHtml.includes("window.__xss=3"), 'Stored XSS: #playlistQueue interpolated unescaped video_id into onclick: ' + queueHtml);
assert.ok(!String(vidSrc).toLowerCase().startsWith('javascript:'), 'Watch Party video src accepted javascript: URL: ' + vidSrc);
process.stdout.write('WATCH_PARTY_XSS_SAFE');
"""
        run = subprocess.run([node, "-e", harness], input=fn_src, text=True, capture_output=True, check=False)
        assert run.returncode == 0, (
            f"Watch Party playlist Stored XSS / unsafe URL check failed:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
        )
        assert run.stdout.strip() == "WATCH_PARTY_XSS_SAFE"

    def test_ranger_show_pane_pauses_video_and_audio_when_switching_to_text_asset(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m = re.search(
            r"const RANGER_PANES\s*=\s*\[.*?\];\s*function rangerShowPane\(id\)\s*\{.*?\n    \}",
            MESH_OS_HTML_UI,
            flags=re.DOTALL,
        )
        assert m, "rangerShowPane() not found in mesh_os_ui.py"
        fn_src = m.group(0)

        node = shutil.which("node")
        assert node is not None, "Node.js is required for mixed-media pause VM check"

        harness = r"""
const vm = require('vm');
const assert = require('assert');
function makeMediaEl(id) {
  return {
    id,
    paused: false,
    pauseCalls: 0,
    pause() { this.paused = true; this.pauseCalls++; },
    classList: {
      _set: new Set(),
      toggle(c, f) { if (f) this._set.add(c); else this._set.delete(c); },
      contains(c) { return this._set.has(c); }
    },
  };
}
const els = new Map([
  ['finderVideoContainer', makeMediaEl('finderVideoContainer')],
  ['finderAudioContainer', makeMediaEl('finderAudioContainer')],
  ['finderViewerContainer', makeMediaEl('finderViewerContainer')],
  ['finderCodeContainer', makeMediaEl('finderCodeContainer')],
  ['finderVideoPlayer', makeMediaEl('finderVideoPlayer')],
  ['finderAudioPlayer', makeMediaEl('finderAudioPlayer')],
]);
const sandbox = {
  window: { addEventListener() {} },
  document: { getElementById(id) { return els.get(id) || null; } },
  disposeFinderSparkViewer() {},
  console,
};
vm.runInNewContext(require('fs').readFileSync(0, 'utf8') + "\nrangerShowPane('finderViewerContainer');", sandbox);
assert.ok(els.get('finderVideoPlayer').pauseCalls >= 1, 'Switching from video to text asset did not pause #finderVideoPlayer (audio keeps playing invisibly)');
assert.ok(els.get('finderAudioPlayer').pauseCalls >= 1, 'Switching from audio to text asset did not pause #finderAudioPlayer (audio keeps playing invisibly)');
process.stdout.write('MIXED_MEDIA_PAUSED_OK');
"""
        run = subprocess.run([node, "-e", harness], input=fn_src, text=True, capture_output=True, check=False)
        assert run.returncode == 0, (
            f"Mixed-media pause check failed when switching from video/audio to text asset:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
        )
        assert run.stdout.strip() == "MIXED_MEDIA_PAUSED_OK"

    def test_ranger_split_resizer_clamps_narrow_viewports_without_overflow(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m_split = re.search(
            r"\(function initRangerSplit\(\)\s*\{.*?\}\)\(\);",
            MESH_OS_HTML_UI,
            flags=re.DOTALL,
        )
        assert m_split, "initRangerSplit() not found in mesh_os_ui.py"
        node = shutil.which("node")
        assert node is not None, "Node.js is required for split resizer VM check"

        harness = r"""
const vm = require('vm');
const assert = require('assert');
const props = {};
let ariaNow = '';
const split = {
  style: { setProperty(k, v) { props[k] = v; } },
  getBoundingClientRect() { return { width: 150, height: 400, left: 0 }; },
  closest() { return null; },
};
const handle = {
  setAttribute(k, v) { if (k === 'aria-valuenow') ariaNow = v; },
  addEventListener() {},
};
const sandbox = {
  window: { addEventListener() {} },
  document: {
    getElementById(id) {
      if (id === 'rangerSplit') return split;
      if (id === 'rangerSplitter') return handle;
      return null;
    },
    body: { style: {}, classList: { add() {}, remove() {} } },
  },
  localStorage: { getItem: () => null, setItem() {} },
  console,
};
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);
const val = parseFloat(props['--ranger-list-w'] || '0');
assert.ok(
  val > 0 && val <= 85,
  'Split-pane resizer overflow bug: on narrow 150px viewport, --ranger-list-w clamped to ' + props['--ranger-list-w'] + ' (> 85% / > 100%), crushing media/text viewer pane'
);
process.stdout.write('RANGER_SPLIT_CLAMP_OK');
"""
        run = subprocess.run([node, "-e", harness], input=m_split.group(0), text=True, capture_output=True, check=False)
        assert run.returncode == 0, (
            f"Split resizer narrow-viewport clamp check failed:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
        )
        assert run.stdout.strip() == "RANGER_SPLIT_CLAMP_OK"

    def test_space_finder_media_toolbar_enables_video_zoom_and_resizing(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m_tb = re.search(r"function updateFinderMediaToolbar\(view\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        m_zm = re.search(r"function _applyFinderMediaZoom\(\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        m_step = re.search(r"function stepFinderMediaZoom\(delta\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        assert m_tb and m_zm and m_step, "Expected media toolbar/zoom functions in mesh_os_ui.py"

        node = shutil.which("node")
        assert node is not None, "Node.js is required for video zoom/resize VM check"

        src_bundle = "\n".join([m_tb.group(0), m_zm.group(0), m_step.group(0)])
        harness = r"""
const vm = require('vm');
const assert = require('assert');
function makeEl(id) {
  return {
    id, textContent: '', value: '', style: {}, naturalWidth: 0, videoWidth: 1280, videoHeight: 720,
    classList: {
      _set: new Set(),
      add(c) { this._set.add(c); },
      remove(c) { this._set.delete(c); },
      toggle(c, f) { if (f) this._set.add(c); else this._set.delete(c); },
      contains(c) { return this._set.has(c); },
    },
  };
}
const els = new Map();
const sandbox = {
  document: {
    getElementById(id) { if (!els.has(id)) els.set(id, makeEl(id)); return els.get(id); },
    querySelector() { return null; },
  },
  rangerEditing: false,
  rangerRaw: false,
  rangerView: { source: 'space', path: '/media/demo.mp4', kind: 'video', mediaProbe: { width: 1280, height: 720 } },
  _finderMediaZoomMode: 'fit',
  _finderMediaZoomScale: 1.0,
  _finderHtmlViewportPreset: 'fit',
  _formatMediaProbeBadge: () => '1280x720',
  rangerExt: () => 'mp4',
  setFinderHtmlViewport() {},
  console,
};
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);
sandbox.updateFinderMediaToolbar(sandbox.rangerView);
const zoomGrp = els.get('finderMediaZoomGroup');
assert.strictEqual(
  zoomGrp.classList.contains('hidden'),
  false,
  'Video resize usability bug: #finderMediaZoomGroup is hidden for video assets in Space Finder'
);
sandbox.stepFinderMediaZoom(0.25);
const vid = els.get('finderVideoPlayer');
assert.ok(
  Boolean(vid.style.width || vid.style.transform),
  'Video resize usability bug: _applyFinderMediaZoom() does not scale or resize #finderVideoPlayer'
);
process.stdout.write('VIDEO_ZOOM_RESIZE_OK');
"""
        run = subprocess.run([node, "-e", harness], input=src_bundle, text=True, capture_output=True, check=False)
        assert run.returncode == 0, (
            f"Space Finder video zoom/resize check failed:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
        )
        assert run.stdout.strip() == "VIDEO_ZOOM_RESIZE_OK"

    def test_space_finder_media_players_surface_error_state_on_corrupt_or_unplayable_media(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m_body = re.search(r"function renderViewerBody\(\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        assert m_body, "renderViewerBody() not found in mesh_os_ui.py"

        # Check static HTML tags or JS for error handlers on Space Finder & Watch Party video/audio/image players
        missing_handlers = []
        for el_id in ("finderVideoPlayer", "finderAudioPlayer", "finderImagePreview", "relayNativeVideo"):
            m_tag = re.search(rf'<[^>]*id="{el_id}"[^>]*>', MESH_OS_HTML_UI)
            assert m_tag, f"#{el_id} not found in mesh_os_ui.py"
            has_inline_err = "onerror=" in m_tag.group(0)
            has_js_err = bool(
                re.search(
                    rf"{el_id}.{{0,240}}(?:\.onerror\s*=|addEventListener\(['\"]error['\"])",
                    MESH_OS_HTML_UI,
                    flags=re.DOTALL,
                )
            )
            if not (has_inline_err or has_js_err):
                missing_handlers.append(el_id)

        assert not missing_handlers, (
            f"Media playback error-handling gap: Space Finder & Watch Party media elements {missing_handlers} have no "
            f"onerror/error event handler to surface a clean error state when a 0-byte, corrupt, or unsupported-codec asset fails to load"
        )

    def test_minimizing_space_or_watch_party_window_pauses_active_media(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m_min = re.search(r"function minimizeWindow\(winId\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        assert m_min, "minimizeWindow() not found in mesh_os_ui.py"

        node = shutil.which("node")
        assert node is not None, "Node.js is required for minimizeWindow media-pause VM check"

        harness = r"""
const vm = require('vm');
const assert = require('assert');
function makeMedia(id) {
  return {
    id,
    paused: false,
    pauseCalls: 0,
    pause() { this.paused = true; this.pauseCalls++; },
  };
}
function makeWin(id, mediaChildren) {
  return {
    id,
    style: { display: 'flex' },
    classList: {
      _set: new Set(),
      add(c) { this._set.add(c); },
      remove(c) { this._set.delete(c); },
      contains(c) { return this._set.has(c); },
    },
    querySelectorAll(sel) {
      if (String(sel).includes('video') || String(sel).includes('audio')) return mediaChildren;
      return [];
    },
  };
}
const finderVid = makeMedia('finderVideoPlayer');
const finderAud = makeMedia('finderAudioPlayer');
const relayVid = makeMedia('relayNativeVideo');
const els = new Map([
  ['win-agentspace', makeWin('win-agentspace', [finderVid, finderAud])],
  ['win-playlist', makeWin('win-playlist', [relayVid])],
  ['finderVideoPlayer', finderVid],
  ['finderAudioPlayer', finderAud],
  ['relayNativeVideo', relayVid],
]);
const sandbox = {
  windowInstances: new Map(),
  closeWindowInstance() {},
  syncDockIndicators() {},
  document: { getElementById(id) { return els.get(id) || null; } },
  console,
};
vm.runInNewContext(
  require('fs').readFileSync(0, 'utf8') + "\nminimizeWindow('win-agentspace');\nminimizeWindow('win-playlist');",
  sandbox
);
assert.ok(
  finderVid.pauseCalls >= 1 && finderAud.pauseCalls >= 1,
  'Audio bleed UX bug: minimizing/closing #win-agentspace hides the window without pausing #finderVideoPlayer / #finderAudioPlayer'
);
assert.ok(
  relayVid.pauseCalls >= 1,
  'Audio bleed UX bug: minimizing/closing #win-playlist (Watch Party) hides the window without pausing #relayNativeVideo'
);
process.stdout.write('MINIMIZE_PAUSES_MEDIA_OK');
"""
        run = subprocess.run([node, "-e", harness], input=m_min.group(0), text=True, capture_output=True, check=False)
        assert run.returncode == 0, (
            f"Minimize window media-pause check failed:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
        )
        assert run.stdout.strip() == "MINIMIZE_PAUSES_MEDIA_OK"


class TestAeonikCeladonIntegrity:
    """Static style contract checks for Aeonik Celadon & Ink UI modules."""

    @pytest.mark.parametrize("ui_path", AEONIK_UI_FILES, ids=lambda p: p.name)
    def test_no_legacy_dark_slate_or_neon_classes(self, ui_path: Path):
        if not ui_path.exists():
            pytest.skip(f"{ui_path.name} not present")
        src = ui_path.read_text(encoding="utf-8", errors="replace")
        found = [cls for cls in FORBIDDEN_LEGACY_CLASSES if cls in src]
        assert not found, f"Legacy dark/neon classes found in {ui_path.name}: {found}"

    def test_skills_ui_follows_aeonik_celadon_palette_and_zen_chrome(self):
        from iot_federated_agent_memory.skills_ui import render_skills_html

        html = render_skills_html()
        assert "#0c0f12" not in html and "#14191f" not in html, (
            "skills_ui.py (/skills) uses legacy dark slate palette (#0c0f12 / #14191f) instead of Aeonik Celadon"
        )
        assert any(tok in html for tok in ("#dfe6d7", "#ecf1e6", "#f4f8f0")), (
            "skills_ui.py (/skills) is missing Aeonik Celadon light-mode palette tokens"
        )
        assert 'data-zen-window="true"' in html, "skills_ui.py (/skills) is missing data-zen-window=\"true\" chrome"

    def test_watch_party_edit_modals_use_aeonik_celadon_chrome(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        for modal_id in ("adminEditVideoModal", "adminEditSponsorModal"):
            m = re.search(rf'<div\s+id="{modal_id}"[^>]*>.*?</div>\s*</div>\s*</div>', MESH_OS_HTML_UI, flags=re.DOTALL)
            assert m, f"Watch Party modal #{modal_id} not found in mesh_os_ui.py"
            snippet = m.group(0)
            has_override = f"#{modal_id}" in MESH_OS_HTML_UI.split("</style>")[0]
            has_zen_modal = 'data-zen-modal="true"' in snippet or "aeonik-scope" in snippet
            has_legacy_dark = any(tok in snippet for tok in ("bg-slate-900", "bg-slate-950", "border-pink-700"))
            assert (has_zen_modal or has_override) and not has_legacy_dark, (
                f"Watch Party modal #{modal_id} leaks legacy dark-slate/neon-pink Tailwind classes "
                f"without data-zen-modal=\"true\" or Aeonik Celadon CSS overrides"
            )

    def test_terminal_quickstart_modal_has_zen_modal_and_dark_mode_rules(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m = re.search(r'<div\s+id="terminalQuickStartModal"[^>]*>', MESH_OS_HTML_UI)
        assert m, "#terminalQuickStartModal not found in mesh_os_ui.py"
        open_tag = m.group(0)
        assert 'data-zen-modal="true"' in open_tag, (
            "#terminalQuickStartModal is missing data-zen-modal=\"true\" chrome attribute"
        )
        css_head = MESH_OS_HTML_UI.split("</style>")[0]
        assert "#terminalQuickStartModal" in css_head and (
            'html[data-theme="dark"]' in css_head and "body.tc-dark" in css_head
        ), (
            "#terminalQuickStartModal lacks Aeonik dark-mode CSS overrides "
            "(renders hardcoded light #ecf1e6/#ffffff card in Dark Mode)"
        )

    def test_all_ui_embedded_scripts_pass_node_syntax_check_and_resize_handles_prevent_selection(self):
        import re
        from iot_federated_agent_memory import (
            mesh_os_ui,
            node_studio_ui,
            skill_graph_ui,
            skills_ui,
            talk_unified_ui,
            token_vault_ui,
            workstation_ui,
        )

        node = shutil.which("node")
        assert node is not None, "Node.js is required to syntax-check embedded UI scripts"

        html_sources = {
            "mesh_os_ui": mesh_os_ui.MESH_OS_HTML_UI,
            "workstation_ui": workstation_ui.render_workstation_window_html(),
            "node_studio_ui": node_studio_ui.render_node_studio_window_html(),
            "skill_graph_ui": skill_graph_ui.render_sgl_html(),
            "skills_ui": skills_ui.render_skills_html(),
            "token_vault_ui": token_vault_ui.render_token_vault_window_html(),
            "talk_unified_ui": talk_unified_ui.render_talk_unified_script(),
        }

        syntax_errors = []
        total_scripts_checked = 0
        for name, content in html_sources.items():
            scripts = (
                [content]
                if name == "talk_unified_ui"
                else [
                    m
                    for m in re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", content, flags=re.DOTALL)
                    if m.strip()
                ]
            )
            for idx, sc in enumerate(scripts):
                total_scripts_checked += 1
                with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
                    f.write(sc)
                    tmp_js = f.name
                try:
                    run = subprocess.run([node, "--check", tmp_js], capture_output=True, text=True)
                    if run.returncode != 0:
                        syntax_errors.append(f"{name}[{idx}]: {run.stderr.strip()[:300]}")
                finally:
                    os.unlink(tmp_js)

        assert total_scripts_checked >= 8, f"Expected >= 8 embedded scripts, only checked {total_scripts_checked}"
        assert not syntax_errors, "Embedded UI <script> syntax errors:\n" + "\n".join(syntax_errors)

        # Verify drag-resize handles disable text selection so dragging never highlights UI text
        for name, src in (
            ("mesh_os_ui", mesh_os_ui.MESH_OS_HTML_UI),
            ("node_studio_ui", node_studio_ui.render_node_studio_window_html()),
        ):
            assert "user-select: none" in src or "user-select:none" in src, (
                f"{name} is missing user-select: none rules for resize/drag handles"
            )

    def test_drive_places_and_watch_party_queue_do_not_inject_legacy_dark_slate_classes(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        m_drive = re.search(r"function renderDrivePlaces\(\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        assert m_drive, "renderDrivePlaces() not found in mesh_os_ui.py"
        drive_src = m_drive.group(0)
        drive_leaks = [
            tok for tok in ("bg-slate-900", "text-slate-300", "text-slate-600")
            if tok in drive_src
        ]
        assert not drive_leaks, (
            f"renderDrivePlaces() injects legacy dark-slate Tailwind classes into Aeonik Celadon Home Folder sidebar: {drive_leaks}"
        )

        m_pl = re.search(r"function renderPlaylistUI\(\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        assert m_pl, "renderPlaylistUI() not found in mesh_os_ui.py"
        pl_src = m_pl.group(0)
        pl_leaks = [
            tok for tok in ("bg-pink-950/60", "border-pink-700", "bg-slate-950/60", "bg-slate-900", "text-cyan-300")
            if tok in pl_src
        ]
        assert not pl_leaks, (
            f"renderPlaylistUI() injects legacy dark-slate/neon-pink Tailwind classes into Aeonik Celadon Watch Party queue: {pl_leaks}"
        )

        m_md = re.search(r"function rangerInlineMd\(s\)\s*\{.*?\n    \}", MESH_OS_HTML_UI, flags=re.DOTALL)
        assert m_md, "rangerInlineMd() not found in mesh_os_ui.py"
        md_src = m_md.group(0)
        assert "text-cyan-300" not in md_src, (
            "rangerInlineMd() renders markdown links with low-contrast neon text-cyan-300 on light Aeonik Celadon paper"
        )

    def test_designs_gallery_has_zen_chrome_and_dark_mode_parity(self):
        from iot_federated_agent_memory.designs_gallery import render_designs_gallery_html

        html = render_designs_gallery_html()
        assert 'data-zen-window="true"' in html or "<!--TC_TITLEBAR" in html, (
            "designs_gallery.py (/designs) is missing Aeonik Zen window chrome (data-zen-window=\"true\" / TC_TITLEBAR)"
        )
        assert 'html[data-theme="dark"]' in html or "body.tc-dark" in html, (
            "designs_gallery.py (/designs) lacks Aeonik dark-mode CSS parity (html[data-theme=\"dark\"] / body.tc-dark)"
        )

    def test_admin_treasury_dark_mode_and_arena_duel_zen_chrome_parity(self):
        from iot_federated_agent_memory.admin_treasury_ui import render_admin_treasury_window_html
        from iot_federated_agent_memory.arena_duel_ui import render_arena_duel

        treasury_html = render_admin_treasury_window_html()
        assert 'html[data-theme="dark"]' in treasury_html and "body.tc-dark" in treasury_html, (
            "admin_treasury_ui.py lacks Aeonik dark-mode CSS parity (hardcoded light palette in dark mode)"
        )
        arena_html = render_arena_duel()
        assert 'data-zen-window="true"' in arena_html or "<!--TC_TITLEBAR" in arena_html, (
            "arena_duel_ui.py is missing Aeonik Zen window chrome (data-zen-window=\"true\" / TC_TITLEBAR)"
        )

    def test_node_studio_and_skill_graph_modals_declare_zen_modal_chrome(self):
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI

        missing_zen_attr = []
        for modal_id in ("nsSplatViewerModal", "nsMeshViewerModal", "nsImageLightboxModal", "sglImportModal"):
            m = re.search(rf'<div[^>]*id="{modal_id}"[^>]*>', MESH_OS_HTML_UI)
            assert m, f"Modal #{modal_id} not found in mesh_os_ui.py"
            if 'data-zen-modal="true"' not in m.group(0):
                missing_zen_attr.append(modal_id)

        assert not missing_zen_attr, (
            f"Aeonik Zen modal chrome gap: modals {missing_zen_attr} are missing data-zen-modal=\"true\" "
            f"in Node Studio / Skill Graph UI"
        )

    def test_car_ui_has_zen_window_chrome_and_no_legacy_bleed(self):
        from iot_federated_agent_memory.car_ui import render_car_headunit_html

        html = render_car_headunit_html()
        assert 'data-zen-window="true"' in html or "<!--TC_TITLEBAR" in html, (
            "car_ui.py (/car) is missing Aeonik Zen window chrome (data-zen-window=\"true\" / TC_TITLEBAR)"
        )
        leaks = [cls for cls in FORBIDDEN_LEGACY_CLASSES if cls in html]
        assert not leaks, f"car_ui.py (/car) leaks legacy dark/neon classes: {leaks}"


def _extract_ws_script_for_vm() -> str:
    import re
    from iot_federated_agent_memory.workstation_ui import render_workstation_window_html

    html = render_workstation_window_html()
    m = re.search(r'<script\s+id="workstationUiScript"[^>]*>(.*?)</script>', html, flags=re.DOTALL)
    assert m, "workstationUiScript block missing"
    return m.group(1)


class TestAdversarialMentionArenaUsability:
    """AI-267 regression & bug-hunter scenarios for @-mention Arena and Honest Atlas."""

    @staticmethod
    def _run_ws_vm(body_js: str) -> str:
        node = shutil.which("node")
        assert node is not None, "Node.js is required for adversarial JS VM tests"
        script = _extract_ws_script_for_vm()
        harness = r"""
const vm = require('vm');
const assert = require('assert');

function makeElem(id) {
  let _innerHTML = '';
  const el = {
    id,
    value: '',
    src: '',
    textContent: id === 'wsOmniTraceLog' ? 'you@tincan:~/space$ ' : '',
    disabled: false,
    checked: true,
    dataset: {},
    style: {},
    _attrs: {},
    _candButtons: [],
    setAttribute(k, v) { this._attrs[k] = String(v); },
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null; },
    removeAttribute(k) { delete this._attrs[k]; },
    classList: {
      _set: new Set(id === 'win-workstation' ? ['hidden'] : []),
      add(c) { this._set.add(c); },
      remove(c) { this._set.delete(c); },
      toggle(c, force) {
        if (force === undefined) {
          if (this._set.has(c)) this._set.delete(c); else this._set.add(c);
        } else if (force) {
          this._set.add(c);
        } else {
          this._set.delete(c);
        }
      },
      contains(c) { return this._set.has(c); }
    },
    addEventListener() {},
    appendChild() {},
    removeChild() {},
    querySelector() { return null; },
    querySelectorAll(sel) {
      if (sel === '[data-ws-cand-key]') return this._candButtons;
      return [];
    },
    getBoundingClientRect() { return { width: 1080, height: 700 }; },
    focus() {},
    scrollIntoView() {}
  };
  Object.defineProperty(el, 'innerHTML', {
    get() { return _innerHTML; },
    set(v) {
      _innerHTML = String(v || '');
      this._candButtons = [];
      const re = /data-ws-cand-key="([^"]+)"/g;
      let m;
      while ((m = re.exec(_innerHTML)) !== null) {
        const key = m[1];
        this._candButtons.push({
          getAttribute(k) { return k === 'data-ws-cand-key' ? key : null; },
          onclick: null,
        });
      }
    }
  });
  return el;
}

const elements = new Map();
const document = {
  readyState: 'complete',
  head: makeElem('head'),
  body: makeElem('body'),
  getElementById(id) {
    if (!elements.has(id)) elements.set(id, makeElem(id));
    return elements.get(id);
  },
  querySelector() { return null; },
  querySelectorAll() { return []; },
  createElement(tag) { return makeElem(tag); },
  addEventListener() {}
};

const window = {
  document,
  addEventListener() {},
  location: { search: '', href: '' },
};

let mockFetch = async () => ({ ok: true, status: 200, json: async () => ({}) });
const sandbox = {
  window,
  document,
  console,
  setTimeout,
  clearTimeout,
  setInterval,
  clearInterval,
  AbortController,
  MutationObserver: function() { return { observe() {}, disconnect() {} }; },
  URLSearchParams,
  fetch: (...args) => mockFetch(...args),
};
sandbox.globalThis = sandbox;
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);

(async () => {
""" + body_js + r"""
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
"""
        run = subprocess.run([node, "-e", harness], input=script, text=True, capture_output=True, check=False)
        assert run.returncode == 0, f"Adversarial VM scenario failed:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
        return run.stdout.strip()

    def test_ambiguous_mention_did_you_mean_and_disables_dispatch(self) -> None:
        out = self._run_ws_vm(r"""
const api = window.TinCanWorkstation;
const st = api.getState();
st.arenaModelsCatalog = [
  { id: 'anthropic/claude-3.7-sonnet', name: 'Claude 3.7 Sonnet', gateway: 'openrouter' },
  { id: 'anthropic/claude-3.5-haiku', name: 'Claude 3.5 Haiku', gateway: 'openrouter' },
  { id: 'google/gemini-2.5-flash', name: 'Gemini 2.5 Flash', gateway: 'openrouter' },
];
const inp = document.getElementById('wsDirectiveInput');
const btn = document.getElementById('wsDispatchBtn');
const valBox = document.getElementById('wsMentionValidation');

inp.value = '@claude compare approaches';
inp.oninput();

assert.strictEqual(btn.disabled, true, 'Dispatch button must be disabled on ambiguous mention');
assert.strictEqual(btn.getAttribute('aria-disabled'), 'true');
assert.strictEqual(valBox.classList.contains('hidden'), false);
assert.ok(valBox.innerHTML.includes('Did you mean'), 'Validation must show Did you mean');

const candBtns = valBox.querySelectorAll('[data-ws-cand-key]');
assert.ok(candBtns.length >= 2, 'Expected candidate resolution buttons');
candBtns[0].onclick();

assert.strictEqual(btn.disabled, false, 'Dispatch button must re-enable after resolving ambiguity');
assert.ok(!inp.value.includes('@claude '), 'Ambiguous @claude token should be replaced');
process.stdout.write('ADV_AMBIGUOUS_OK');
""")
        assert out == "ADV_AMBIGUOUS_OK"

    def test_five_plus_mentions_capped_at_four_with_warning(self) -> None:
        out = self._run_ws_vm(r"""
const api = window.TinCanWorkstation;
const st = api.getState();
st.arenaModelsCatalog = [
  { id: 'anthropic/claude-3.7-sonnet', name: 'Claude 3.7 Sonnet', gateway: 'openrouter' },
  { id: 'google/gemini-2.5-flash', name: 'Gemini 2.5 Flash', gateway: 'openrouter' },
  { id: 'deepseek/deepseek-r1', name: 'DeepSeek R1', gateway: 'openrouter' },
  { id: 'nanogpt/TEE/gemma-4-26b-a4b-uncensored', name: 'Gemma 4 26B Uncensored', gateway: 'tee', tee: true },
  { id: 'openai/gpt-4o', name: 'GPT-4o', gateway: 'openrouter' },
];

const matchPayloads = [];
const chatPayloads = [];
mockFetch = async (url, opts) => {
  const body = opts && opts.body ? JSON.parse(opts.body) : {};
  if (String(url) === '/api/mesh/arena/match') {
    matchPayloads.push(body);
    return { ok: true, status: 201, json: async () => ({ match: { match_id: 'm_cap4' } }) };
  }
  if (String(url) === '/api/chat') {
    chatPayloads.push(body);
    return {
      ok: true,
      status: 200,
      json: async () => ({
        choices: [{ message: { content: 'Reply from ' + body.model } }],
        usage: { total_tokens: 42 },
        cost_usd: 0.001,
      }),
    };
  }
  return { ok: true, status: 200, json: async () => ({}) };
};

const inp = document.getElementById('wsDirectiveInput');
const btn = document.getElementById('wsDispatchBtn');
const valBox = document.getElementById('wsMentionValidation');

inp.value = '@claude-3.7-sonnet @gemini-2.5-flash @deepseek-r1 @gemma-4-26b-a4b-uncensored @gpt-4o compare speed';
inp.oninput();

assert.strictEqual(btn.disabled, false, '5+ valid mentions should show non-blocking warning, not disable');
assert.strictEqual(valBox.classList.contains('hidden'), false);
assert.ok(valBox.innerHTML.includes('Arena capped at 4 models'), 'Must show 4-model cap warning');

await api.dispatch();
assert.strictEqual(matchPayloads.length, 1);
assert.strictEqual(matchPayloads[0].models.length, 4, 'Match payload must cap at 4 models');
assert.strictEqual(chatPayloads.length, 4, 'Must fire only 4 /api/chat calls');
process.stdout.write('ADV_CAP4_OK');
""")
        assert out == "ADV_CAP4_OK"

    def test_single_side_502_error_shows_refunded_while_other_sides_render(self) -> None:
        out = self._run_ws_vm(r"""
const api = window.TinCanWorkstation;
const st = api.getState();
st.arenaModelsCatalog = [
  { id: 'anthropic/claude-3.7-sonnet', name: 'Claude 3.7 Sonnet', gateway: 'openrouter' },
  { id: 'google/gemini-2.5-flash', name: 'Gemini 2.5 Flash', gateway: 'openrouter' },
  { id: 'deepseek/deepseek-r1', name: 'DeepSeek R1', gateway: 'openrouter' },
];

const voteCalls = [];
mockFetch = async (url, opts) => {
  const body = opts && opts.body ? JSON.parse(opts.body) : {};
  if (String(url) === '/api/mesh/arena/match') {
    return { ok: true, status: 201, json: async () => ({ match: { match_id: 'm_partial_502' } }) };
  }
  if (String(url) === '/api/chat') {
    if (body.arena_side === 'B') {
      return {
        ok: false,
        status: 502,
        json: async () => ({ error: 'upstream provider 502', code: 'provider_error', refunded: true }),
      };
    }
    return {
      ok: true,
      status: 200,
      json: async () => ({
        choices: [{ message: { content: 'Settled output for ' + body.arena_side } }],
        usage: { total_tokens: 100 },
        cost_usd: 0.0025,
      }),
    };
  }
  if (String(url) === '/api/mesh/arena/vote') {
    voteCalls.push(body);
    return { ok: true, status: 200, json: async () => ({ ok: true }) };
  }
  return { ok: true, status: 200, json: async () => ({}) };
};

const inp = document.getElementById('wsDirectiveInput');
inp.value = '@claude-3.7-sonnet @gemini-2.5-flash @deepseek-r1 benchmark';
await api.dispatch();

const threadHtml = document.getElementById('wsInlineArenaThread').innerHTML;
assert.ok(threadHtml.includes('3-Way Arena'));
assert.ok(threadHtml.includes('Settled output for A'));
assert.ok(threadHtml.includes('Settled output for C'));
assert.ok(threadHtml.includes('Refunded'), 'Failed side B must show Refunded badge');
assert.ok(threadHtml.includes('upstream provider 502'));
assert.ok(threadHtml.includes('Total: $0.00500 · 200 tok'), 'Total must exclude failed/refunded side');
process.stdout.write('ADV_REFUND_OK');
""")
        assert out == "ADV_REFUND_OK"

    def test_network_offline_fallback_and_clean_error_no_fake_metrics(self) -> None:
        out = self._run_ws_vm(r"""
const api = window.TinCanWorkstation;
const st = api.getState();

mockFetch = async () => {
  throw new TypeError('Failed to fetch');
};

const models = await api.hydrateArenaModels();
assert.ok(Array.isArray(models) && models.length >= 3, 'Must fall back to FALLBACK_MODELS offline');

// 1. Offline Atlas dispatch must show FAILED + error, never fake numbers
const inp = document.getElementById('wsDirectiveInput');
inp.value = '/atlas pose /images/frame.jpg';
await api.dispatch();
assert.strictEqual(st.jobs[0].status, 'FAILED');
assert.ok(document.getElementById('wsAtlasEmptyState').classList.contains('is-error'));
assert.ok(!document.getElementById('wsOmniTraceLog').textContent.includes('893.4'));
assert.ok(!document.getElementById('wsOmniTraceLog').textContent.includes('98.4%'));

// 2. Offline Arena mention dispatch must render clean inline error without uncaught rejection
inp.value = '@claude-3.7-sonnet @gemini-2.5-flash offline test';
await api.dispatch();
const threadHtml = document.getElementById('wsInlineArenaThread').innerHTML;
assert.ok(threadHtml.includes('Failed to fetch'));
assert.ok(threadHtml.includes('Total: $0.00000 · 0 tok'));
process.stdout.write('ADV_OFFLINE_OK');
""")
        assert out == "ADV_OFFLINE_OK"

    def test_dark_mode_monochrome_rules_for_mentions_cards_and_tip(self) -> None:
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI
        from iot_federated_agent_memory.talk_unified_ui import (
            render_talk_unified_html,
            render_talk_unified_styles,
        )
        from iot_federated_agent_memory.window_chrome import legacy_palette_classes
        from iot_federated_agent_memory.workstation_ui import render_workstation_window_html

        ws_html = render_workstation_window_html()
        talk_styles = render_talk_unified_styles()
        talk_html = render_talk_unified_html()

        assert legacy_palette_classes(ws_html) == []
        assert legacy_palette_classes(talk_styles) == []
        assert legacy_palette_classes(talk_html) == []

        for marker in (
            ".ws-mention-popover",
            ".ws-mention-chip",
            ".ws-mention-validation",
            ".ws-inline-arena-card",
            ".ws-composer-tip",
        ):
            assert f'html[data-theme="dark"] .tc-ws-host {marker}' in ws_html
            assert f"body.tc-dark .tc-ws-host {marker}" in ws_html

        for marker in (
            ".tc-talk-palette",
            ".tc-talk-mention-chip",
            ".tc-talk-mention-val",
            ".tc-talk-arena-card",
            ".tc-talk-composer-tip",
        ):
            assert f'html[data-theme="dark"] #win-comms {marker}' in talk_styles
            assert f"body.tc-dark #win-comms {marker}" in talk_styles

        for marker in (
            ".board-mention-popover",
            ".board-mention-chip",
            ".board-mention-val",
            ".board-arena-card",
            ".board-composer-tip",
        ):
            assert f'html[data-theme="dark"] #win-board {marker}' in MESH_OS_HTML_UI
            assert f"body.tc-dark #win-board {marker}" in MESH_OS_HTML_UI

    def test_narrow_window_resize_stacks_inline_arena_columns_to_1fr(self) -> None:
        import re
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI
        from iot_federated_agent_memory.talk_unified_ui import render_talk_unified_styles
        from iot_federated_agent_memory.workstation_ui import render_workstation_window_html

        ws_html = render_workstation_window_html()
        talk_styles = render_talk_unified_styles()

        assert re.search(
            r"@media\s*\(max-width:\s*680px\)\s*\{[^}]*\.ws-inline-arena-grid\s*\{\s*grid-template-columns:\s*1fr;",
            ws_html,
            flags=re.DOTALL,
        )
        assert re.search(
            r"@container\s+wsbody\s*\(max-width:\s*680px\)\s*\{[^}]*\.ws-inline-arena-grid\s*\{\s*grid-template-columns:\s*1fr;",
            ws_html,
            flags=re.DOTALL,
        )
        assert re.search(
            r"@media\s*\(max-width:\s*680px\)\s*\{[^}]*#win-comms\s+\.tc-talk-arena-grid\s*\{\s*grid-template-columns:\s*1fr;",
            talk_styles,
            flags=re.DOTALL,
        )
        assert re.search(
            r"@media\s*\(max-width:\s*680px\)\s*\{[^}]*#win-board\s+\.board-arena-grid\s*\{\s*grid-template-columns:\s*1fr;",
            MESH_OS_HTML_UI,
            flags=re.DOTALL,
        )

    def test_billing_cost_precedence_blind_swap_and_less_than_two_vote_guard(self) -> None:
        out = self._run_ws_vm(r"""
const api = window.TinCanWorkstation;
const st = api.getState();
st.arenaModelsCatalog = [
  { id: 'anthropic/claude-3.7-sonnet', name: 'Claude 3.7 Sonnet', gateway: 'openrouter' },
  { id: 'google/gemini-2.5-flash', name: 'Gemini 2.5 Flash', gateway: 'openrouter' },
];
mockFetch = async (url, opts) => {
  const body = opts && opts.body ? JSON.parse(opts.body) : {};
  if (String(url) === '/api/mesh/arena/match') {
    return { ok: true, status: 201, json: async () => ({ match: { match_id: 'm_bill_prec' } }) };
  }
  if (String(url) === '/api/chat') {
    if (body.arena_side === 'B') {
      return { ok: false, status: 502, json: async () => ({ error: '502 timeout', refunded: true }) };
    }
    return {
      ok: true,
      status: 200,
      json: async () => ({
        choices: [{ message: { content: 'Authoritative billing check' } }],
        cost_usd: 0.0,
        billing: { cost_usd: 0.007125, total_tokens: 150 },
      }),
    };
  }
  return { ok: true, status: 200, json: async () => ({}) };
};

const inp = document.getElementById('wsDirectiveInput');
inp.value = '@claude-3.7-sonnet @gemini-2.5-flash billing precedence';
await api.dispatch();
const html = document.getElementById('wsInlineArenaThread').innerHTML;
assert.ok(html.includes('$0.00713'), 'Inline card must show billing.cost_usd ($0.00713), not $0.00000');
assert.ok(html.includes('150 tok'));
assert.ok(/data-ws-card-act="vote"[^>]*data-side="A"[^>]*disabled aria-disabled="true"/.test(html), 'Vote A must stay disabled when < 2 sides succeeded');
process.stdout.write('ADV_BILLING_PREC_OK');
""")
        assert out == "ADV_BILLING_PREC_OK"

    def test_talk_open_paren_mention_trigger_and_cross_ui_blind_billing_guards(self) -> None:
        from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI
        from iot_federated_agent_memory.talk_unified_ui import render_talk_unified_script

        talk_script = render_talk_unified_script()
        for src_name, src in (("talk_unified_ui.py", talk_script), ("mesh_os_ui.py", MESH_OS_HTML_UI)):
            assert "billing.cost_usd != null ? data.billing.cost_usd : data.cost_usd" in src, f"Missing billing precedence in {src_name}"
            assert "Blind — vote to reveal" in src, f"Missing blind swap redaction in {src_name}"
            assert "doneCount < 2" in src, f"Missing doneCount < 2 vote guard in {src_name}"

        node = shutil.which("node")
        assert node is not None
        harness = r"""
const vm = require('vm');
const assert = require('assert');
function makeEl(id) {
  return {
    id, value: '', innerHTML: '', textContent: '', style: {}, disabled: false,
    _attrs: {},
    setAttribute(k, v) { this._attrs[k] = String(v); },
    getAttribute(k) { return this._attrs[k] || null; },
    classList: {
      _set: new Set(['hidden']),
      add(c) { this._set.add(c); },
      remove(c) { this._set.delete(c); },
      toggle(c, f) { if (f) this._set.add(c); else this._set.delete(c); },
      contains(c) { return this._set.has(c); }
    },
    addEventListener() {}, querySelectorAll() { return []; }, scrollIntoView() {}
  };
}
const els = new Map([['chatInput', makeEl('chatInput')], ['talkMentionPalette', makeEl('talkMentionPalette')], ['talkSendBtn', makeEl('talkSendBtn')]]);
const document = {
  readyState: 'complete',
  getElementById(id) { if (!els.has(id)) els.set(id, makeEl(id)); return els.get(id); },
  querySelectorAll() { return []; }, addEventListener() {}
};
const window = { document, TinCanArenaModels: [{ id: 'anthropic/claude-3.7-sonnet', name: 'Claude 3.7 Sonnet', gateway: 'openrouter' }], addEventListener() {} };
const sandbox = {
  window, document, console, setTimeout, clearTimeout,
  setInterval: () => 0, clearInterval: () => {},
  localStorage: { getItem: () => '', setItem() {} },
  fetch: async () => ({ ok: true, status: 200, json: async () => ({}) }),
};
sandbox.globalThis = sandbox;
vm.runInNewContext(require('fs').readFileSync(0, 'utf8'), sandbox);

const chatInp = els.get('chatInput');
chatInp.value = 'compare (@cl';
sandbox.onTalkComposerInput(chatInp);
const pal = els.get('talkMentionPalette');
assert.strictEqual(pal.classList.contains('hidden'), false, 'Open-paren (@cl must trigger Talk mention palette');
assert.ok(pal.innerHTML.includes('claude-3.7-sonnet'), 'Talk palette must list matching model after open paren');
process.stdout.write('TALK_PAREN_OK');
process.exit(0);
"""
        run = subprocess.run([node, "-e", harness], input=talk_script, text=True, capture_output=True, check=False)
        assert run.returncode == 0, f"Talk open-paren VM test failed:\nSTDERR:\n{run.stderr}\nSTDOUT:\n{run.stdout}"
        assert run.stdout.strip() == "TALK_PAREN_OK"
