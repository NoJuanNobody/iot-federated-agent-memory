"""Exhaustive tests for Pillar 1: Apple-Style Cmd+K App Grid & Imported ArtCraft Logos."""

from __future__ import annotations

import json
import pathlib
import re
import shutil
import subprocess
import urllib.request

import pytest

from iot_federated_agent_memory.artcraft_window_ui import ARTCRAFT_APPS
from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI
from iot_federated_agent_memory.zen_shell import apply_zen_shell

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
ICONS_DIR = REPO_ROOT / "assets" / "app-icons"

REQUIRED_ARTCRAFT_SLUGS = [app_id for app_id, _, _, _ in ARTCRAFT_APPS]
REQUIRED_CORE_SLUGS = [
    "tv",
    "talk",
    "call",
    "board",
    "workstation",
    "copilot",
    "ai-hub",
    "3dstudio",
    "node-studio",
    "terminal",
    "arena",
    "network",
    "quests",
    "billing",
    "browser",
    "localhost",
    "docs",
    "perf",
    "moderator",
]


def test_all_15_artcraft_icons_imported_locally():
    assert ICONS_DIR.is_dir(), f"Missing icons directory: {ICONS_DIR}"
    missing = []
    for slug in REQUIRED_ARTCRAFT_SLUGS:
        png = ICONS_DIR / f"{slug}.png"
        svg = ICONS_DIR / f"{slug}.svg"
        if not (png.is_file() or svg.is_file()):
            missing.append(slug)
            continue
        chosen = png if png.is_file() else svg
        raw = chosen.read_bytes()
        assert len(raw) > 100, f"Icon too small/empty: {chosen}"
        if chosen.suffix == ".png":
            assert raw.startswith(b"\x89PNG"), f"Invalid PNG magic bytes: {chosen}"
        else:
            assert b"<svg" in raw.lower(), f"Invalid SVG content: {chosen}"
    assert missing == [], f"Missing imported ArtCraft icons: {missing}"


def test_all_core_os_app_icons_exist():
    assert ICONS_DIR.is_dir(), f"Missing icons directory: {ICONS_DIR}"
    missing = []
    for slug in REQUIRED_CORE_SLUGS:
        if not ((ICONS_DIR / f"{slug}.svg").is_file() or (ICONS_DIR / f"{slug}.png").is_file()):
            missing.append(slug)
    assert missing == [], f"Missing Core OS app icons: {missing}"


def test_zen_launcher_apple_grid_markup_and_categories():
    html = apply_zen_shell(MESH_OS_HTML_UI)
    assert 'id="zenLauncher"' in html
    assert 'id="zenCategories"' in html or "zl-cats" in html
    assert "zl-grid" in html
    assert "zl-tile" in html
    assert "zl-icon" in html
    # Category pills
    for cat in ("All", "Core OS", "ArtCraft Suite", "Dev & Perf", "Docs"):
        assert cat in html, f"Missing Cmd+K category pill: {cat}"
    # View mode toggle (Apple Grid default + optional list)
    assert "zenViewToggle" in html or "zl-view-toggle" in html
    # Icon asset URLs wired for all 15 ArtCraft apps
    for slug in REQUIRED_ARTCRAFT_SLUGS:
        assert f"/assets/app-icons/{slug}." in html, f"Missing ArtCraft icon ref in launcher: {slug}"
    # New first-class windows wired into launcher
    assert "win-docs" in html
    assert "win-perf" in html


def test_zen_launcher_js_syntax_and_2d_keyboard_navigation():
    html = apply_zen_shell(MESH_OS_HTML_UI)
    assert "ArrowRight" in html and "ArrowLeft" in html
    assert "ArrowDown" in html and "ArrowUp" in html
    # Validate all inline <script> blocks inside zen shell
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.DOTALL)
    node = shutil.which("node")
    if node:
        # Check last script (zen shell launcher script)
        zen_scripts = [s for s in scripts if "zenLauncher" in s and "TOOLS" in s]
        assert zen_scripts, "Could not locate Zen launcher script block"
        chk = subprocess.run([node, "--check", "-"], input=zen_scripts[0], text=True, capture_output=True, check=False)
        assert chk.returncode == 0, f"Zen launcher JS syntax error:\n{chk.stderr}"


def test_http_app_icons_endpoint_serves_all_artcraft_and_core_icons():
    import test_adversarial_ui_usability as ux_mod

    with ux_mod._live_server() as (host, port):
        base = f"http://{host}:{port}"
        for slug in REQUIRED_ARTCRAFT_SLUGS + ["workstation", "node-studio", "ai-hub", "docs", "perf"]:
            ext = "png" if (ICONS_DIR / f"{slug}.png").is_file() else "svg"
            url = f"{base}/assets/app-icons/{slug}.{ext}"
            with urllib.request.urlopen(url, timeout=5) as resp:
                assert resp.status == 200
                ctype = resp.headers.get("Content-Type", "")
                data = resp.read()
                if ext == "png":
                    assert "image/png" in ctype
                    assert data.startswith(b"\x89PNG")
                else:
                    assert "image/svg+xml" in ctype
                    assert b"<svg" in data.lower()
        # Path traversal must be rejected
        req = urllib.request.Request(f"{base}/assets/app-icons/..%2F..%2Fserver.py")
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(req, timeout=5)
        assert exc.value.code in (400, 403, 404)
