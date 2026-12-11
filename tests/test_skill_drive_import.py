"""Tests for multi-harness hard-drive skill scanning and importing into TinCan Space."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer
from pathlib import Path

from iot_federated_agent_memory import (
    skill_graph_ui,
    skill_scanner,
    skills_registry,
    tincan_cli,
)


def _write_skill(
    root: Path,
    folder: str,
    *,
    name: str | None = None,
    description: str = "Harness test skill",
    filename: str = "SKILL.md",
    raw_frontmatter: bool = True,
    extra_files: dict[str, str] | None = None,
) -> Path:
    d = root / folder
    d.mkdir(parents=True, exist_ok=True)
    if raw_frontmatter:
        md = f"---\nname: {name or folder}\ndescription: {description}\n---\n\n# {name or folder}\n\nSteps here.\n"
    else:
        md = f"# {name or folder}\n\n{description}\n"
    (d / filename).write_text(md, encoding="utf-8")
    for rel, content in (extra_files or {}).items():
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    return d


def test_scan_discovers_expanded_ai_harnesses(tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    _write_skill(fake_home / ".claude" / "skills", "claude-sk")
    _write_skill(fake_home / ".copilot" / "skills", "copilot-sk")
    _write_skill(fake_home / ".config" / "opencode" / "skills", "opencode-sk1")
    _write_skill(fake_home / ".config" / "opencode" / "skill", "opencode-sk2")
    _write_skill(fake_home / ".cline" / "skills", "cline-sk")
    _write_skill(fake_home / ".roo" / "skills", "roo-sk")
    _write_skill(fake_home / ".kiro" / "skills", "kiro-sk")
    _write_skill(fake_home / ".goose" / "skills", "goose-sk")
    _write_skill(fake_home / ".claude" / "plugins" / "demo-plug" / "skills", "claude-plug-sk")

    report = skill_scanner.scan_local_skills(home=str(fake_home), include_builtin=False)
    names = {s["name"]: s["source"] for s in report["skills"]}
    assert names["claude-sk"] == "claude"
    assert names["copilot-sk"] == "copilot"
    assert names["opencode-sk1"] == "opencode"
    assert names["opencode-sk2"] == "opencode"
    assert names["cline-sk"] == "cline"
    assert names["roo-sk"] == "roo"
    assert names["kiro-sk"] == "kiro"
    assert names["goose-sk"] == "goose"
    assert "claude-plug-sk" not in names
    assert report["harnesses"]["opencode"] == 2
    assert report["harnesses"]["copilot"] == 1

    with_plugins = skill_scanner.scan_local_skills(home=str(fake_home), include_builtin=True)
    plug_names = {s["name"]: s["source"] for s in with_plugins["skills"]}
    assert plug_names["claude-plug-sk"] == "claude-plugin:demo-plug"


def test_import_local_skill_to_space_copies_companions_excludes_secrets_and_normalizes(tmp_path: Path) -> None:
    src_root = tmp_path / "harness"
    space_skills = tmp_path / ".space" / "skills"

    # Lowercase skill.md with no YAML frontmatter + companion script + secret .env
    sk_dir = _write_skill(
        src_root,
        "My Cool Skill!",
        filename="skill.md",
        raw_frontmatter=False,
        description="Plain markdown skill from another harness.",
        extra_files={
            "scripts/helper.py": "print('hello')\n",
            "references/guide.md": "# Guide\n",
            ".env": "OPENAI_API_KEY=sk-proj-secret12345678901234567890\n",
            "private.pem": "-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----\n",
        },
    )

    meta = skills_registry.import_skill_directory(sk_dir, space_skills, origin_harness="cursor")
    assert meta.name == "My-Cool-Skill"
    assert meta.source == "space"
    target = space_skills / meta.name
    assert (target / "SKILL.md").is_file()
    assert (target / "scripts" / "helper.py").is_file()
    assert (target / "references" / "guide.md").is_file()
    assert not (target / ".env").exists()
    assert not (target / "private.pem").exists()

    # Must be discoverable by TinCan's strict Skills Registry
    discovered = skills_registry.discover_skills([space_skills])
    assert [m.name for m in discovered] == ["My-Cool-Skill"]

    # Without overwrite -> skipped in batch importer
    res_skip = skills_registry.import_local_skills_to_space([str(sk_dir)], space_skills, overwrite=False)
    assert res_skip["imported_count"] == 0
    assert res_skip["skipped_count"] == 1

    # With overwrite -> imported
    res_over = skills_registry.import_local_skills_to_space([str(sk_dir)], space_skills, overwrite=True)
    assert res_over["imported_count"] == 1
    assert res_over["error_count"] == 0


def test_server_scan_and_import_local_endpoints(tmp_path: Path, monkeypatch) -> None:
    import server as srv

    src_root = tmp_path / "drive_skills"
    sk_a = _write_skill(src_root, "alpha-harness-skill", description="Alpha from Claude")
    sk_b = _write_skill(src_root, "beta-harness-skill", description="Beta plain", raw_frontmatter=False)

    monkeypatch.setenv("TINCAN_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(srv, "_SHARED_SKILL_STORE", None)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.MeshGatewayHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    def _http(path: str, *, method: str = "GET", body: dict | None = None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}{path}",
            data=data,
            headers={"Content-Type": "application/json"} if data is not None else {},
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    try:
        q = urllib.parse.urlencode({"root": str(src_root)})
        st, scan1 = _http(f"/api/skills/scan?{q}")
        assert st == 200
        assert scan1["count"] == 2
        assert all(sk["in_space"] is False for sk in scan1["skills"])
        assert "harnesses" in scan1
        assert "space_root" in scan1

        st, imp = _http(
            "/api/skills/import-local",
            method="POST",
            body={
                "paths": [str(sk_a), str(sk_b)],
                "sources": {str(sk_a): "claude", str(sk_b): "cursor"},
            },
        )
        assert st == 200
        assert imp["ok"] is True
        assert imp["imported_count"] == 2
        assert imp["error_count"] == 0
        imported_names = {s["name"] for s in imp["skills"]}
        assert "alpha-harness-skill" in imported_names
        assert "beta-harness-skill" in imported_names

        # Re-scan now marks both as in_space=True
        st, scan2 = _http(f"/api/skills/scan?{q}")
        assert st == 200
        assert all(sk["in_space"] is True for sk in scan2["skills"])
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_skill_graph_ui_contains_scan_drive_modal_and_valid_js() -> None:
    html = skill_graph_ui.render_sgl_html()
    assert 'id="sglScanDriveBtn"' in html
    assert 'id="sglScanModal"' in html
    assert 'id="sglScanImportBtn"' in html
    assert "/api/skills/import-local" in html

    js = skill_graph_ui.render_sgl_script()
    assert "openScanModal" in js
    assert "runDriveScan" in js
    assert "importSelectedDriveSkills" in js

    # Syntax-check the generated JS with node if available
    proc = subprocess.run(["node", "--check", "-"], input=js, text=True, capture_output=True)
    assert proc.returncode == 0, f"JS syntax error: {proc.stderr}"


def test_cli_skills_import_drive(tmp_path: Path) -> None:
    src_root = tmp_path / "local_harness"
    dest_space = tmp_path / ".space" / "skills"
    _write_skill(src_root, "cli-imported-skill", description="From CLI import-drive")

    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = tincan_cli.main([
            "skills",
            "import-drive",
            "--root",
            str(src_root),
            "--dest",
            str(dest_space),
            "--json",
        ])
    assert rc == 0
    payload = json.loads(buf.getvalue())
    assert payload["imported_count"] == 1
    assert payload["imported"][0]["name"] == "cli-imported-skill"
    assert (dest_space / "cli-imported-skill" / "SKILL.md").is_file()


def test_cli_skills_import_drive_remote_bundle(tmp_path: Path, monkeypatch) -> None:
    import server as srv

    src_root = tmp_path / "mac_harnesses"
    _write_skill(
        src_root,
        "remote-sync-skill",
        description="Synced to cloud TinCan Space",
        extra_files={
            "scripts/run.sh": "echo ok\n",
            ".env": "SECRET_KEY=sk-proj-123456789012345678901234\n",
        },
    )
    _write_skill(
        src_root,
        "plain-remote-skill",
        description="No frontmatter remote skill",
        raw_frontmatter=False,
    )

    monkeypatch.setenv("TINCAN_DATA_DIR", str(tmp_path / "remote_data"))
    monkeypatch.setattr(srv, "_SHARED_SKILL_STORE", None)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), srv.MeshGatewayHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    try:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = tincan_cli.main([
                "skills",
                "import-drive",
                "--root",
                str(src_root),
                "--remote",
                "--remote-url",
                f"http://127.0.0.1:{port}",
                "--json",
            ])
        assert rc == 0
        payload = json.loads(buf.getvalue())
        assert payload["imported_count"] == 2
        assert payload["error_count"] == 0

        space_dir = tmp_path / "remote_data" / ".space" / "skills"
        assert (space_dir / "remote-sync-skill" / "SKILL.md").is_file()
        assert (space_dir / "remote-sync-skill" / "scripts" / "run.sh").is_file()
        assert not (space_dir / "remote-sync-skill" / ".env").exists()
        assert (space_dir / "plain-remote-skill" / "SKILL.md").is_file()

        # Re-run without --overwrite -> both skipped cleanly
        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = tincan_cli.main([
                "skills",
                "import-drive",
                "--root",
                str(src_root),
                "--remote",
                "--remote-url",
                f"http://127.0.0.1:{port}",
                "--json",
            ])
        assert rc2 == 0
        payload2 = json.loads(buf2.getvalue())
        assert payload2["imported_count"] == 0
        assert payload2["skipped_count"] == 2
    finally:
        httpd.shutdown()
        httpd.server_close()
