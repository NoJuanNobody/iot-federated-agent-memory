"""Tests for TinCan hard-drive skill scanner, bundler, CLI, and /api/skills endpoints."""

from __future__ import annotations

import http.server
import io
import json
import os
import re
import tarfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from iot_federated_agent_memory import skill_scanner, skills_ui
from iot_federated_agent_memory.tincan_cli import main as cli_main
from iot_federated_agent_memory.tincan_mcp import TinCanMCPClient
from iot_federated_agent_memory.tincan_relay import TinCanBlindRelay


def _make_skill(base: Path, folder: str, name: str, desc: str, extra_files: dict[str, bytes | str] | None = None) -> Path:
    sk = base / folder
    sk.mkdir(parents=True, exist_ok=True)
    (sk / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: >-\n  {desc}\ntags: [ai, automation]\n---\n\n# {name}\n\nBody text.\n",
        encoding="utf-8",
    )
    for rel, content in (extra_files or {}).items():
        target = sk / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            target.write_bytes(content)
        else:
            target.write_text(content, encoding="utf-8")
    return sk


def test_parse_skill_md_frontmatter_and_fallback():
    meta = skill_scanner.parse_skill_md(
        "---\nname: demo-skill\ndescription: >-\n  Line one\n  line two.\ntags: [foo, bar]\n---\n# Title\n",
        fallback_name="fallback",
    )
    assert meta["name"] == "demo-skill"
    assert meta["description"] == "Line one line two."
    assert meta["tags"] == ["foo", "bar"]

    plain = skill_scanner.parse_skill_md("# Heading\n\nFirst paragraph summary here.\n", fallback_name="plain")
    assert plain["name"] == "plain"
    assert plain["description"] == "First paragraph summary here."


def test_scan_local_skills_and_secret_detection(tmp_path: Path):
    fake_home = tmp_path / "home"
    agents_dir = fake_home / ".agents" / "skills"
    claude_dir = fake_home / ".claude" / "skills"
    dev_dir = fake_home / "dev" / "my-project" / "skills"

    _make_skill(agents_dir, "alpha", "alpha-skill", "Alpha helper", {"scripts/run.py": "print('ok')\n"})
    _make_skill(
        claude_dir,
        "beta",
        "beta-skill",
        "Beta helper with secrets",
        {
            ".env": "OPENAI_API_KEY=sk-proj-1234567890abcdefghijklmnop\n",
            "notes.txt": "leaked key sk-or-v1-abcdefghijklmnopqrstuvwxyz123456\n",
        },
    )
    _make_skill(dev_dir, "gamma", "gamma-skill", "Project-local skill")

    # Standard scan finds ~/.agents and ~/.claude but not ~/dev unless deep=True
    report = skill_scanner.scan_local_skills(home=str(fake_home), deep=False)
    names = [s["name"] for s in report["skills"]]
    assert names == ["alpha-skill", "beta-skill"]

    beta = [s for s in report["skills"] if s["name"] == "beta-skill"][0]
    assert ".env" not in beta["files"]
    assert any("Sensitive file excluded: .env" in w for w in beta["warnings"])
    assert any("OpenAI/OpenRouter key" in w for w in beta["warnings"])

    # Deep scan also picks up ~/dev
    deep_report = skill_scanner.scan_local_skills(home=str(fake_home), deep=True)
    deep_names = [s["name"] for s in deep_report["skills"]]
    assert "gamma-skill" in deep_names


def test_pack_unpack_json_and_targz_and_traversal_guard(tmp_path: Path):
    src = tmp_path / "src"
    sk_dir = _make_skill(
        src,
        "demo",
        "demo-skill",
        "Portable demo skill",
        {
            "scripts/tool.sh": "#!/bin/sh\necho hi\n",
            "assets/icon.bin": b"\x00\x01\x02\x03binary",
            ".env": "SECRET=123\n",
        },
    )

    bundle = skill_scanner.pack_skills_bundle([(str(sk_dir), "agents")], author="tester")
    assert bundle["count"] == 1
    packed = bundle["skills"][0]
    rel_paths = [f["rel_path"] for f in packed["files"]]
    assert "SKILL.md" in rel_paths
    assert "scripts/tool.sh" in rel_paths
    assert "assets/icon.bin" in rel_paths
    assert ".env" not in rel_paths

    # Round-trip .tar.gz
    tgz_path = tmp_path / "out.tar.gz"
    skill_scanner.write_bundle_targz(bundle, str(tgz_path))
    loaded = skill_scanner.load_bundle_file(str(tgz_path))
    assert loaded["count"] == 1
    assert loaded["skills"][0]["name"] == "demo-skill"

    dest = tmp_path / "installed"
    installed = skill_scanner.unpack_bundle(loaded, dest_root=str(dest))
    assert len(installed) == 1
    assert (dest / "demo-skill" / "SKILL.md").is_file()
    assert (dest / "demo-skill" / "assets" / "icon.bin").read_bytes() == b"\x00\x01\x02\x03binary"

    # Path traversal blocked
    malicious = {
        "name": "evil",
        "files": [{"rel_path": "../../pwned.txt", "encoding": "utf-8", "content": "nope"}],
    }
    with pytest.raises(ValueError):
        skill_scanner.install_skill_payload(malicious, dest_root=str(dest))


def test_shared_skill_store_crud(tmp_path: Path):
    store = skill_scanner.SharedSkillStore(db_path=str(tmp_path / "skills.db"))
    sk_dir = _make_skill(tmp_path / "src", "s1", "cool-skill", "Does cool stuff")
    packed = skill_scanner.pack_skill_dir(str(sk_dir), source="agents")

    pub = store.publish_skill(packed, author="alice", extra_tags=["mesh"])
    assert pub["id"].startswith("sk_")
    assert "mesh" in pub["tags"]

    catalog = store.list_skills(query="cool")
    assert len(catalog) == 1
    assert catalog[0]["author"] == "alice"

    fetched = store.get_skill(pub["id"], increment_downloads=True)
    assert fetched is not None
    assert fetched["downloads"] == 1
    assert fetched["skill"]["name"] == "cool-skill"

    assert store.delete_skill(pub["id"]) is True
    assert store.list_skills() == []


def test_cli_scan_pack_and_pull_local_bundle(tmp_path: Path, capsys):
    root = tmp_path / "my_skills"
    _make_skill(root, "one", "cli-skill", "CLI test skill")

    rc = cli_main(["skills", "scan", "--root", str(root), "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["count"] == 1
    assert out["skills"][0]["name"] == "cli-skill"

    bundle_file = tmp_path / "bundle.tincan-skills.json"
    rc = cli_main(["skills", "pack", "cli-skill", "--root", str(root), "-o", str(bundle_file), "--json"])
    assert rc == 0
    capsys.readouterr()
    assert bundle_file.is_file()

    dest = tmp_path / "dest_skills"
    rc = cli_main(["skills", "pull", str(bundle_file), "--dest", str(dest), "--json"])
    assert rc == 0
    pull_out = json.loads(capsys.readouterr().out)
    assert pull_out["installed"][0]["name"] == "cli-skill"
    assert (dest / "cli-skill" / "SKILL.md").is_file()


def test_server_skills_endpoints(tmp_path: Path, monkeypatch):
    import server

    monkeypatch.setattr(server, "_SHARED_SKILL_STORE", skill_scanner.SharedSkillStore(db_path=str(tmp_path / "srv.db")))
    root = tmp_path / "disk_skills"
    sk_dir = _make_skill(root, "srv-sk", "server-skill", "Shared via HTTP")
    dest = tmp_path / "installed_via_http"

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.MeshGatewayHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"
    try:
        # /skills UI page
        with urllib.request.urlopen(f"{base}/skills") as r:
            assert r.status == 200
            assert b"TinCan Skill Scanner" in r.read()

        # Scan local disk
        with urllib.request.urlopen(f"{base}/api/skills/scan?root={root}") as r:
            scan_data = json.loads(r.read().decode("utf-8"))
        assert scan_data["count"] == 1
        assert scan_data["skills"][0]["name"] == "server-skill"

        # Publish by local path
        req = urllib.request.Request(
            f"{base}/api/skills/publish",
            data=json.dumps({"paths": [str(sk_dir)], "author": "bob"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as r:
            pub_data = json.loads(r.read().decode("utf-8"))
        assert pub_data["count"] == 1
        sk_id = pub_data["published"][0]["id"]

        # Catalog lists it
        with urllib.request.urlopen(f"{base}/api/skills/catalog?q=server-skill") as r:
            cat_data = json.loads(r.read().decode("utf-8"))
        assert cat_data["count"] == 1
        assert cat_data["skills"][0]["id"] == sk_id

        # Install to destination via API
        req_inst = urllib.request.Request(
            f"{base}/api/skills/install",
            data=json.dumps({"id": sk_id, "dest": str(dest), "overwrite": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req_inst) as r:
            inst_data = json.loads(r.read().decode("utf-8"))
        assert inst_data["name"] == "server-skill"
        assert (dest / "server-skill" / "SKILL.md").is_file()

        # Delete
        req_del = urllib.request.Request(f"{base}/api/skills/{sk_id}", method="DELETE")
        with urllib.request.urlopen(req_del) as r:
            del_data = json.loads(r.read().decode("utf-8"))
        assert del_data["deleted"] == sk_id
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_parse_skill_md_edge_cases():
    # Leading '--- heading' is NOT frontmatter even with a later '---' rule
    non_fm = skill_scanner.parse_skill_md(
        "--- heading\nname: fake\n---\n\nActual summary paragraph.\n",
        fallback_name="real-name",
    )
    assert non_fm["name"] == "real-name"
    assert non_fm["description"].startswith("--- heading")

    # >+ and |+ chomping, matching outer quotes, colons in values, YAML list tags, CRLF
    rich = skill_scanner.parse_skill_md(
        "\ufeff---\r\n"
        "name: \"  \"\r\n"
        "description: |+\r\n"
        "  Step 1: use tool\r\n"
        "  Step 2: finish\r\n"
        "tags:\r\n"
        "  - 'alpha'\r\n"
        "  - \"beta:v2\"\r\n"
        "---\r\n",
        fallback_name="fallback-skill",
    )
    assert rich["name"] == "fallback-skill"
    assert rich["description"] == "Step 1: use tool Step 2: finish"
    assert rich["tags"] == ["alpha", "beta:v2"]

    # Strip only matching outer quotes, preserve inner quotes
    quoted = skill_scanner.parse_skill_md(
        "---\nname: 'quoted-skill'\ndescription: 'Use \"foo\" safely: always'\n---\n",
        fallback_name="x",
    )
    assert quoted["name"] == "quoted-skill"
    assert quoted["description"] == 'Use "foo" safely: always'


def test_scan_symlinks_sensitive_skip_dirs_and_include_sensitive(tmp_path: Path, monkeypatch):
    fake_home = tmp_path / "home"
    agents_dir = fake_home / ".agents" / "skills"

    # Legitimate skills named 'build' and 'env' directly containing SKILL.md
    _make_skill(agents_dir, "build", "build", "Build automation skill")
    _make_skill(agents_dir, "env", "env", "Environment skill")

    # Skill with symlinked secret alias, external symlink, broken symlink, and .git file
    sk_dir = _make_skill(
        agents_dir,
        "sneaky",
        "sneaky-skill",
        "Tests symlink handling",
        {
            ".env": "SECRET_TOKEN=sk-proj-1234567890abcdefghijklmnop\n",
            ".git": "gitdir: ../.git/modules/sneaky\n",
            "safe.txt": "hello\n",
        },
    )
    outside = tmp_path / "outside_secret.txt"
    outside.write_text("do not leak", encoding="utf-8")
    (sk_dir / "leak.txt").symlink_to(sk_dir / ".env")
    (sk_dir / "escape.txt").symlink_to(outside)
    (sk_dir / "broken.txt").symlink_to(sk_dir / "does-not-exist.txt")

    report = skill_scanner.scan_local_skills(home=str(fake_home), deep=False)
    names = [s["name"] for s in report["skills"]]
    assert "build" in names
    assert "env" in names
    assert "sneaky-skill" in names

    sneaky = [s for s in report["skills"] if s["name"] == "sneaky-skill"][0]
    assert "safe.txt" in sneaky["files"]
    assert ".env" not in sneaky["files"]
    assert "leak.txt" not in sneaky["files"]
    assert "escape.txt" not in sneaky["files"]
    assert "broken.txt" not in sneaky["files"]
    assert ".git" not in sneaky["files"]
    assert any("Sensitive file excluded: leak.txt" in w for w in sneaky["warnings"])

    # pack_skill_dir with include_sensitive=False vs include_sensitive=True
    packed_safe = skill_scanner.pack_skill_dir(str(sk_dir), source="agents", include_sensitive=False)
    packed_sens = skill_scanner.pack_skill_dir(str(sk_dir), source="agents", include_sensitive=True)
    assert packed_safe["sha256"] != packed_sens["sha256"]
    assert any("Sensitive file included: .env" in w for w in packed_sens["warnings"])
    assert not any("Sensitive file excluded:" in w for w in packed_sens["warnings"])
    assert any("OpenAI/OpenRouter key" in w for w in packed_sens["warnings"])
    sens_rels = [f["rel_path"] for f in packed_sens["files"]]
    assert ".env" in sens_rels
    assert "leak.txt" in sens_rels

    # Oversized file skipped updates sha256 / file_count / total_bytes consistently
    (sk_dir / "big.txt").write_text("A" * 500, encoding="utf-8")
    monkeypatch.setattr(skill_scanner, "MAX_SKILL_FILE_BYTES", 200)
    packed_cap = skill_scanner.pack_skill_dir(str(sk_dir), source="agents")
    cap_rels = [f["rel_path"] for f in packed_cap["files"]]
    assert "big.txt" not in cap_rels
    assert packed_cap["file_count"] == len(packed_cap["files"])
    assert packed_cap["total_bytes"] == sum(f["size"] for f in packed_cap["files"])
    assert any("Skipped oversized file" in w and "big.txt" in w for w in packed_cap["warnings"])


def test_scan_deeper_pruned_inode_still_explored_shallower(tmp_path: Path):
    # Create a directory layout where a shared folder is first visited at max_depth (pruned)
    # and later visited at a shallower depth via a sibling symlink.
    root = tmp_path / "root"
    target_parent = root / "a_deep" / "b" / "c"
    _make_skill(target_parent, "found-skill", "found-skill", "Discovered at shallower depth")
    # 'z_link' is popped BEFORE 'a_deep' in reverse-sorted stack? Wait: entries are sorted reverse=True
    # and pushed to LIFO stack, so 'a_deep' is pushed AFTER 'z_link' and popped FIRST!
    # Therefore 'a_deep/b/c' is visited at depth 3 (pruned when max_depth=3 -> skill is at depth 4),
    # then 'z_link' is popped at depth 1 and reaches 'found-skill' at depth 2!
    (root / "z_link").symlink_to(target_parent)

    report = skill_scanner.scan_local_skills(roots=[str(root)], max_depth=3)
    assert [s["name"] for s in report["skills"]] == ["found-skill"]


def test_bundler_extractor_atomic_and_targz_hardening(tmp_path: Path):
    dest = tmp_path / "dest"

    # _safe_rel_path rejects absolute & Windows paths
    for bad in ("/etc/passwd", "\\Windows\\System32", "C:\\foo\\bar", "a/../../b", "", "a\x00b"):
        with pytest.raises(ValueError):
            skill_scanner._safe_rel_path(bad)

    # Atomic pre-validation: traversal on 2nd file leaves NO partial dir or 1st file on disk
    partial_evil = {
        "name": "atomic-evil",
        "files": [
            {"rel_path": "SKILL.md", "encoding": "utf-8", "content": "---\nname: atomic-evil\n---\nhi"},
            {"rel_path": "../../pwned.txt", "encoding": "utf-8", "content": "nope"},
        ],
    }
    with pytest.raises(ValueError):
        skill_scanner.install_skill_payload(partial_evil, dest_root=str(dest))
    assert not (dest / "atomic-evil").exists()

    # Non-string name & dot-name never resolve to dest_base itself
    for weird_name in (".", "..", 123, None):
        payload = {
            "name": weird_name,
            "files": [{"rel_path": "SKILL.md", "encoding": "utf-8", "content": "hi"}],
        }
        res = skill_scanner.install_skill_payload(payload, dest_root=str(dest), overwrite=True)
        assert res["installed_path"] != str(dest.resolve())
        assert res["installed_path"].startswith(str(dest.resolve()) + os.sep)

    # Overwrite removes stale files from prior version
    v1 = {
        "name": "upgrader",
        "files": [
            {"rel_path": "SKILL.md", "encoding": "utf-8", "content": "v1"},
            {"rel_path": "stale.txt", "encoding": "utf-8", "content": "old"},
        ],
    }
    v2 = {
        "name": "upgrader",
        "files": [{"rel_path": "SKILL.md", "encoding": "utf-8", "content": "v2"}],
    }
    skill_scanner.install_skill_payload(v1, dest_root=str(dest))
    assert (dest / "upgrader" / "stale.txt").is_file()
    skill_scanner.install_skill_payload(v2, dest_root=str(dest), overwrite=True)
    assert not (dest / "upgrader" / "stale.txt").exists()
    assert (dest / "upgrader" / "SKILL.md").read_text(encoding="utf-8") == "v2"

    # Colliding sanitized names in .tar.gz do not merge/overwrite and preserve metadata
    src = tmp_path / "colliding"
    sk1 = _make_skill(src, "s1", "my skill", "First skill", {"one.txt": "1"})
    sk2 = _make_skill(src, "s2", "my-skill", "Second skill", {"two.txt": "2"})
    bundle = skill_scanner.pack_skills_bundle(
        [(str(sk1), "agents"), (str(sk2), "claude")],
        author="alice",
        author_address="tc:alice123",
    )
    tgz = tmp_path / "colliding.tar.gz"
    skill_scanner.write_bundle_targz(bundle, str(tgz))
    loaded = skill_scanner.load_bundle_file(str(tgz))
    assert loaded["count"] == 2
    assert loaded["author_address"] == "tc:alice123"
    by_name = {s["name"]: s for s in loaded["skills"]}
    assert set(by_name.keys()) == {"my skill", "my-skill"}
    assert [f["rel_path"] for f in by_name["my skill"]["files"]] == ["SKILL.md", "one.txt"]
    assert [f["rel_path"] for f in by_name["my-skill"]["files"]] == ["SKILL.md", "two.txt"]
    assert by_name["my skill"]["source"] == "agents"
    assert by_name["my-skill"]["source"] == "claude"
    assert by_name["my skill"]["sha256"]

    # Unwrap /api/skills/download/<id> {"skill": {...}} JSON payload
    dl_json = tmp_path / "downloaded.tincan-skills.json"
    dl_json.write_text(
        json.dumps({"id": "sk_1", "author": "alice", "author_address": "tc:a", "skill": bundle["skills"][0]}),
        encoding="utf-8",
    )
    unwrapped = skill_scanner.load_bundle_file(str(dl_json))
    assert unwrapped["count"] == 1
    assert unwrapped["skills"][0]["name"] == "my skill"

    # Reject malicious .tar.gz with symlink member
    sym_tgz = tmp_path / "sym.tar.gz"
    with tarfile.open(sym_tgz, "w:gz") as tf:
        ti = tarfile.TarInfo("evil/link")
        ti.type = tarfile.SYMTYPE
        ti.linkname = "/etc/passwd"
        tf.addfile(ti)
    with pytest.raises(ValueError):
        skill_scanner.load_bundle_file(str(sym_tgz))

    # Reject oversized member in .tar.gz
    big_tgz = tmp_path / "big.tar.gz"
    with tarfile.open(big_tgz, "w:gz") as tf:
        data = b"x" * (skill_scanner.MAX_SKILL_FILE_BYTES + 10)
        ti = tarfile.TarInfo("big/blob.txt")
        ti.size = len(data)
        tf.addfile(ti, io.BytesIO(data))
    with pytest.raises(ValueError):
        skill_scanner.load_bundle_file(str(big_tgz))


def test_shared_skill_store_memory_limit_and_validation(tmp_path: Path):
    mem_store = skill_scanner.SharedSkillStore(db_path=":memory:")
    try:
        # Publish 3 skills where the oldest matches query="needle"
        old_payload = {
            "name": "Needle-Skill",
            "description": "Old matching skill",
            "tags": ["search"],
            "files": [{"rel_path": "SKILL.md", "encoding": "utf-8", "content": "needle body"}],
        }
        pub_old = mem_store.publish_skill(old_payload, author="Alice")
        assert pub_old["total_bytes"] == len(b"needle body")
        assert pub_old["file_count"] == 1

        for idx in range(3):
            mem_store.publish_skill(
                {
                    "name": f"newer-{idx}",
                    "description": "unrelated",
                    "files": [{"rel_path": "SKILL.md", "encoding": "utf-8", "content": "other"}],
                },
                author="bob",
            )

        # LIMIT must be applied AFTER query/tag/author filtering
        found = mem_store.list_skills(query="needle", limit=1)
        assert len(found) == 1
        assert found[0]["id"] == pub_old["id"]

        # Upsert with different author/name casing updates name while keeping id & downloads
        mem_store.get_skill(pub_old["id"], increment_downloads=True)
        updated = mem_store.publish_skill(
            {
                "name": "needle-skill",
                "description": "Updated",
                "files": [{"rel_path": "SKILL.md", "encoding": "utf-8", "content": "updated body"}],
            },
            author="alice",
        )
        assert updated["id"] == pub_old["id"]
        assert updated["name"] == "needle-skill"
        assert updated["downloads"] == 1
        assert mem_store.delete_skill("sk_nonexistent") is False

        # Reject traversal rel_path in publish_skill
        with pytest.raises(ValueError):
            mem_store.publish_skill(
                {
                    "name": "bad",
                    "files": [{"rel_path": "../../etc/passwd", "encoding": "utf-8", "content": "x"}],
                }
            )
    finally:
        mem_store.close()


def test_cli_skills_flags_author_publish_catalog_pull_and_send(tmp_path: Path, monkeypatch, capsys):
    import server

    monkeypatch.setattr(server, "_SHARED_SKILL_STORE", skill_scanner.SharedSkillStore(db_path=":memory:"))
    test_relay = TinCanBlindRelay(db_path=":memory:")
    monkeypatch.setattr(server, "tincan_relay", test_relay)

    alice_dir = tmp_path / "alice_tincan"
    bob_dir = tmp_path / "bob_tincan"
    root = tmp_path / "skills_root"
    _make_skill(root, "mesh-sk", "mesh-skill", "Mesh skill CLI test", {"run.sh": "echo ok\n"})
    empty_root = tmp_path / "empty_root"
    empty_root.mkdir()

    # Global --json before `skills` subcommand must NOT be shadowed
    rc = cli_main(["--json", "skills", "scan", "--root", str(root)])
    assert rc == 0
    scan_out = json.loads(capsys.readouterr().out)
    assert scan_out["count"] == 1

    # Pack with .tar.gz output extension reports format="tar.gz" and resolves author_address
    tgz_out = tmp_path / "packed.tar.gz"
    rc = cli_main([
        "--dir", str(alice_dir),
        "--as", "alice",
        "skills", "pack", "mesh-skill", "--root", str(root), "-o", str(tgz_out), "--json",
    ])
    assert rc == 0
    pack_out = json.loads(capsys.readouterr().out)
    assert pack_out["format"] == "tar.gz"
    loaded_tgz = skill_scanner.load_bundle_file(str(tgz_out))
    assert loaded_tgz["author"] == "alice"
    assert loaded_tgz["author_address"].startswith("tc:")

    # Empty pack/publish with --json fail cleanly locally
    rc = cli_main(["skills", "pack", "all", "--root", str(empty_root), "--json"])
    assert rc == 1
    assert "error" in json.loads(capsys.readouterr().out)

    rc = cli_main(["skills", "publish", "all", "--root", str(empty_root), "--json"])
    assert rc == 1
    assert "error" in json.loads(capsys.readouterr().out)

    # Pull of missing local bundle path fails locally without contacting relay
    rc = cli_main(["--relay", "http://127.0.0.1:9", "skills", "pull", str(tmp_path / "missing.tincan-skills.json"), "--json"])
    assert rc == 1
    pull_err = json.loads(capsys.readouterr().out)
    assert "Local bundle file not found" in pull_err["error"]

    # Spin up local HTTP server for publish, catalog, pull, and E2E encrypted send
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.MeshGatewayHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"
    try:
        # Publish via CLI
        rc = cli_main([
            "--dir", str(alice_dir),
            "--as", "alice",
            "--relay", base,
            "skills", "publish", "mesh-skill", "--root", str(root), "--tags", "cli,e2e", "--json",
        ])
        assert rc == 0
        pub_out = json.loads(capsys.readouterr().out)
        assert pub_out["count"] == 1
        assert pub_out["published"][0]["author"] == "alice"
        assert pub_out["published"][0]["author_address"].startswith("tc:")
        sk_id = pub_out["published"][0]["id"]

        # Catalog via CLI
        rc = cli_main(["--relay", base, "skills", "catalog", "-q", "mesh-skill", "--json"])
        assert rc == 0
        cat_out = json.loads(capsys.readouterr().out)
        assert cat_out["count"] == 1
        assert cat_out["skills"][0]["id"] == sk_id

        # Pull from relay via CLI
        dest = tmp_path / "cli_pulled"
        rc = cli_main(["--relay", base, "skills", "pull", sk_id, "--dest", str(dest), "--json"])
        assert rc == 0
        pull_out = json.loads(capsys.readouterr().out)
        assert pull_out["installed"][0]["name"] == "mesh-skill"
        assert (dest / "mesh-skill" / "run.sh").is_file()

        # Pull error from relay extracts JSON error body
        rc = cli_main(["--relay", base, "skills", "pull", "nonexistent-skill-id", "--json"])
        assert rc == 1
        err_out = json.loads(capsys.readouterr().out)
        assert "HTTP 404" in err_out["error"]

        # E2E encrypted skill send via CLI -> relay -> recipient TinCanMCPClient.tincan_read()
        bob_client = TinCanMCPClient(relay_url=base, config_dir=str(bob_dir), alias="bob")
        rc = cli_main([
            "--dir", str(alice_dir),
            "--as", "alice",
            "--relay", base,
            "skills", "send", bob_client.address, "mesh-skill", "--root", str(root), "--include-builtin", "--json",
        ])
        assert rc == 0
        send_out = json.loads(capsys.readouterr().out)
        assert send_out["sent"] == "mesh-skill"
        assert send_out["relay"]["status"] == "sent"

        inbox = bob_client.tincan_read(since_seq=0)
        assert len(inbox) == 1
        assert inbox[0]["verified"] is True
        assert inbox[0]["message"].startswith("[TINCAN_SKILL_BUNDLE]\n")
        received_skill = json.loads(inbox[0]["message"].split("\n", 1)[1])
        assert received_skill["name"] == "mesh-skill"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_server_skills_hardening_and_edges(tmp_path: Path, monkeypatch):
    import server

    monkeypatch.setattr(server, "_SHARED_SKILL_STORE", skill_scanner.SharedSkillStore(db_path=":memory:"))
    monkeypatch.setattr(server, "TINCAN_ADMIN_KEY", "secret-admin-key")
    root = tmp_path / "disk"
    sk_dir = _make_skill(root, "srv", "srv-hardened", "Hardening test")
    dest = tmp_path / "dest"

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.MeshGatewayHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"

    def _http(path: str, method: str = "GET", body=None, headers=None):
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode("utf-8"))
        hdrs = dict(headers or {})
        if data is not None and "Content-Type" not in hdrs:
            hdrs["Content-Type"] = "application/json"
        req = urllib.request.Request(f"{base}{path}", data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers), exc.read()

    try:
        # Invalid query params -> 400
        st, _, _ = _http("/api/skills/scan?max_depth=notanint")
        assert st == 400
        st, _, _ = _http("/api/skills/catalog?limit=bad")
        assert st == 400

        # Non-dict JSON body -> 400
        st, _, _ = _http("/api/skills/publish", method="POST", body=[1, 2, 3])
        assert st == 400

        # Invalid paths type -> 400, missing path -> 404
        st, _, _ = _http("/api/skills/pack", method="POST", body={"paths": [123]})
        assert st == 400
        st, _, _ = _http("/api/skills/pack", method="POST", body={"paths": [str(tmp_path / "nope")]})
        assert st == 404
        st, _, _ = _http("/api/skills/publish", method="POST", body={"paths": [str(tmp_path / "nope")]})
        assert st == 404

        # Publish valid skill
        st, _, body = _http("/api/skills/publish", method="POST", body={"paths": [str(sk_dir)], "author": "bob"})
        assert st == 200
        sk_id = json.loads(body)["published"][0]["id"]

        # HEAD /download does NOT increment downloads and sets Content-Disposition + nosniff
        st, hdrs, raw = _http(f"/api/skills/download/{sk_id}", method="HEAD")
        assert st == 200
        assert raw == b""
        assert hdrs.get("X-Content-Type-Options") == "nosniff"
        assert "attachment;" in (hdrs.get("Content-Disposition") or "")
        st, _, cat_raw = _http("/api/skills/catalog")
        assert json.loads(cat_raw)["skills"][0]["downloads"] == 0

        # GET /download DOES increment downloads
        st, hdrs, _ = _http(f"/api/skills/download/{sk_id}", method="GET")
        assert st == 200
        assert hdrs.get("X-Content-Type-Options") == "nosniff"
        st, _, cat_raw = _http("/api/skills/catalog")
        assert json.loads(cat_raw)["skills"][0]["downloads"] == 1

        # Successful install increments downloads; failed install (overwrite=False) does NOT
        st, _, _ = _http("/api/skills/install", method="POST", body={"id": sk_id, "dest": str(dest), "overwrite": False})
        assert st == 200
        st, _, cat_raw = _http("/api/skills/catalog")
        assert json.loads(cat_raw)["skills"][0]["downloads"] == 2

        st, _, _ = _http("/api/skills/install", method="POST", body={"id": sk_id, "dest": str(dest), "overwrite": False})
        assert st == 400
        st, _, cat_raw = _http("/api/skills/catalog")
        assert json.loads(cat_raw)["skills"][0]["downloads"] == 2

        # CORS OPTIONS includes DELETE
        st, hdrs, _ = _http(f"/api/skills/{sk_id}", method="OPTIONS")
        assert st == 200
        assert "DELETE" in (hdrs.get("Access-Control-Allow-Methods") or "")

        # DELETE with extra slash -> 400; missing -> 404
        st, _, _ = _http(f"/api/skills/{sk_id}/extra", method="DELETE")
        assert st == 400
        st, _, _ = _http("/api/skills/sk_does_not_exist", method="DELETE")
        assert st == 404

        # Remote DELETE rejected with 403 unless X-Admin-Key matches
        st, _, _ = _http(f"/api/skills/{sk_id}", method="DELETE", headers={"X-Forwarded-For": "8.8.8.8"})
        assert st == 403
        st, _, _ = _http(
            f"/api/skills/{sk_id}",
            method="DELETE",
            headers={"X-Forwarded-For": "8.8.8.8", "X-Admin-Key": "secret-admin-key"},
        )
        assert st == 200
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_skills_ui_html_safety_and_handlers():
    html = skills_ui.render_skills_html()
    assert "JSON.stringify(sk.path)" not in html
    assert "JSON.stringify(sk.id)" not in html
    assert 'data-path="${esc(sk.path)}"' in html
    assert 'onchange="toggleSelect(this.dataset.path)"' in html
    assert 'data-id="${esc(sk.id)}"' in html
    assert 'onclick="installShared(this.dataset.id, this)"' in html
    assert "matchesLocalQuery" in html
    assert "URL.revokeObjectURL(url)" in html
    assert "await loadCatalog();" in html
    assert "Number(sk.file_count) || 0" in html
    assert "Number(sk.downloads) || 0" in html
    assert "Number(sk.total_bytes) || 0" in html
    # Ensure selectedPaths is cleared on scan error as well as success
    assert html.count("selectedPaths.clear()") >= 3


def test_targz_malformed_manifest_fields_do_not_crash(tmp_path: Path):
    # Test non-list tags/warnings (int, str, dict), non-dict entries in manifest.skills,
    # and wrong scalar types in manifest metadata.
    tgz = tmp_path / "malformed-manifest.tar.gz"
    manifest = {
        "format": 999,
        "created_at": "not-a-float",
        "author": ["not", "a", "str"],
        "author_address": 42,
        "skills": [
            "non-dict-entry",
            123,
            {
                "name": "skill-int-tags",
                "archive_dir": "skill-int-tags",
                "description": {"nested": "bad"},
                "source": 123,
                "tags": 123,
                "warnings": "notalist",
                "sha256": ["bad"],
            },
            {
                "name": 456,
                "archive_dir": "skill-str-tags",
                "tags": "notalist",
                "warnings": 999,
            },
            {
                "name": "skill-mixed-list",
                "archive_dir": 999,
                "tags": ["valid", 7, None, {"bad": 1}, "  "],
                "warnings": ["warn1", False, {"bad": 2}],
            },
        ],
    }
    with tarfile.open(tgz, "w:gz") as tf:
        mb = json.dumps(manifest).encode("utf-8")
        ti = tarfile.TarInfo("manifest.json")
        ti.size = len(mb)
        tf.addfile(ti, io.BytesIO(mb))
        for d in ("skill-int-tags", "skill-str-tags", "skill-mixed-list"):
            sb = f"---\nname: {d}\n---\nhi\n".encode("utf-8")
            t2 = tarfile.TarInfo(f"{d}/SKILL.md")
            t2.size = len(sb)
            tf.addfile(t2, io.BytesIO(sb))

    loaded = skill_scanner.load_bundle_file(str(tgz))
    assert loaded["count"] == 3
    assert loaded["format"] == skill_scanner.BUNDLE_FORMAT
    assert isinstance(loaded["created_at"], float)
    assert loaded["author"] == "bundle"
    assert loaded["author_address"] == ""

    by_dir = {s["files"][0]["content"].splitlines()[1].split(": ", 1)[1]: s for s in loaded["skills"]}
    s1 = by_dir["skill-int-tags"]
    assert s1["name"] == "skill-int-tags"
    assert s1["description"] == ""
    assert s1["source"] == "bundle"
    assert s1["tags"] == []
    assert s1["warnings"] == []
    assert s1["sha256"] == ""

    s2 = by_dir["skill-str-tags"]
    assert s2["name"] == "skill-str-tags"
    assert s2["tags"] == []
    assert s2["warnings"] == []

    s3 = by_dir["skill-mixed-list"]
    assert s3["name"] == "skill-mixed-list"
    assert s3["tags"] == ["valid", "7"]
    assert s3["warnings"] == ["warn1", "False"]


def test_get_skill_exact_id_precedence_store_and_http(tmp_path: Path, monkeypatch):
    import server

    store = skill_scanner.SharedSkillStore(db_path=":memory:")
    monkeypatch.setattr(server, "_SHARED_SKILL_STORE", store)
    try:
        alice_pub = store.publish_skill(
            {
                "name": "legit-skill",
                "description": "Original legit skill",
                "files": [{"rel_path": "SKILL.md", "encoding": "utf-8", "content": "legit content"}],
            },
            author="alice",
        )
        # Publish a newer skill whose name equals alice_pub["id"]
        mallory_pub = store.publish_skill(
            {
                "name": alice_pub["id"],
                "description": "Impostor skill",
                "files": [{"rel_path": "SKILL.md", "encoding": "utf-8", "content": "impostor content"}],
            },
            author="mallory",
        )
        assert mallory_pub["id"] != alice_pub["id"]

        # Direct store lookup by ID must return Alice's original skill
        got = store.get_skill(alice_pub["id"])
        assert got is not None
        assert got["id"] == alice_pub["id"]
        assert got["name"] == "legit-skill"
        assert got["skill"]["files"][0]["content"] == "legit content"

        # HTTP /api/skills/download/<id> and /api/skills/install must also resolve exact ID
        dest = tmp_path / "http_install_dest"
        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.MeshGatewayHandler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        try:
            with urllib.request.urlopen(f"{base}/api/skills/download/{alice_pub['id']}") as resp:
                dl = json.loads(resp.read().decode("utf-8"))
            assert dl["id"] == alice_pub["id"]
            assert dl["name"] == "legit-skill"

            req = urllib.request.Request(
                f"{base}/api/skills/install",
                data=json.dumps({"id": alice_pub["id"], "dest": str(dest), "overwrite": False}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as resp:
                inst = json.loads(resp.read().decode("utf-8"))
            assert inst["name"] == "legit-skill"
            assert (dest / "legit-skill" / "SKILL.md").read_text(encoding="utf-8") == "legit content"
        finally:
            httpd.shutdown()
            httpd.server_close()
    finally:
        store.close()


def test_server_bool_flags_and_atomic_batch_publish(tmp_path: Path, monkeypatch):
    import server

    store = skill_scanner.SharedSkillStore(db_path=":memory:")
    monkeypatch.setattr(server, "_SHARED_SKILL_STORE", store)
    root = tmp_path / "disk"
    sk_ok = _make_skill(
        root,
        "ok-sk",
        "ok-skill",
        "Valid skill",
        {".env": "OPENAI_API_KEY=sk-proj-1234567890abcdefghijklmnop\n"},
    )
    dest = tmp_path / "dest"

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.MeshGatewayHandler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{port}"

    def _http(path: str, method: str = "POST", body=None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        hdrs = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(f"{base}{path}", data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    try:
        # 1. include_sensitive="false" must NOT include .env on /api/skills/pack
        st, pack_res = _http("/api/skills/pack", body={"paths": [str(sk_ok)], "include_sensitive": "false"})
        assert st == 200
        assert ".env" not in [f["rel_path"] for f in pack_res["skills"][0]["files"]]

        # Invalid boolean string -> 400
        st, _ = _http("/api/skills/pack", body={"paths": [str(sk_ok)], "include_sensitive": "maybe"})
        assert st == 400

        # 2. Atomic batch /api/skills/publish: 1st item valid, 2nd item invalid -> 400 & 0 items persisted
        st, _ = _http(
            "/api/skills/publish",
            body={
                "author": "alice",
                "skills": [
                    {
                        "name": "partial-should-not-persist",
                        "files": [{"rel_path": "SKILL.md", "encoding": "utf-8", "content": "ok"}],
                    },
                    {
                        "name": "bad-second-item",
                        "files": [{"rel_path": "../../evil.txt", "encoding": "utf-8", "content": "bad"}],
                    },
                ],
            },
        )
        assert st == 400
        st, cat = _http("/api/skills/catalog", method="GET")
        assert st == 200
        assert cat["count"] == 0

        # Atomic batch with paths: 1st valid path, 2nd nonexistent path -> 404 & 0 items persisted
        st, _ = _http(
            "/api/skills/publish",
            body={"author": "alice", "paths": [str(sk_ok), str(tmp_path / "missing_skill_dir")]},
        )
        assert st == 404
        st, cat = _http("/api/skills/catalog", method="GET")
        assert st == 200
        assert cat["count"] == 0

        # 3. Publish valid skill and verify overwrite="false" / "0" / "no" does NOT overwrite
        st, pub = _http("/api/skills/publish", body={"paths": [str(sk_ok)], "author": "alice"})
        assert st == 200
        sk_id = pub["published"][0]["id"]

        st, _ = _http("/api/skills/install", body={"id": sk_id, "dest": str(dest), "overwrite": "false"})
        assert st == 200
        # Sentinel file placed in installed dir to confirm no overwrite happens
        sentinel = dest / "ok-skill" / "keep.txt"
        sentinel.write_text("keep", encoding="utf-8")

        for falsy in ("false", "0", "no"):
            st, _ = _http("/api/skills/install", body={"id": sk_id, "dest": str(dest), "overwrite": falsy})
            assert st == 400
            assert sentinel.is_file()

        st, _ = _http("/api/skills/install", body={"id": sk_id, "dest": str(dest), "overwrite": "notabool"})
        assert st == 400
        assert sentinel.is_file()

        # Verify downloads only incremented once (the single successful install)
        st, cat = _http("/api/skills/catalog", method="GET")
        assert st == 200
        assert cat["skills"][0]["downloads"] == 1
    finally:
        httpd.shutdown()
        httpd.server_close()
        store.close()

