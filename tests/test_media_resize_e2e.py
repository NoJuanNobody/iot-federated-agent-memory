"""End-to-end HTTP, headless browser, and container verification for TinCan Workstation Image & Media Resizing.

Exclusive M7 test file (`tests/test_sgl_e2e.py` is left untouched).
Exercises:
  1. Live ephemeral `server.py` (`MeshGatewayHandler`) HTTP flows across:
     - `/nodes`, `/3dstudio`, `/workstation`
     - `/api/media/capabilities`, `/api/media/probe`, `/api/media/preview` (+ ETag 304 & SVG CSP sandbox)
     - `/api/media/transform` (`metadata_only`, `save_copy`, `overwrite` + `expected_sha256` 409 Conflict + `backup_id`)
     - `/api/media/export` (`Content-Disposition: attachment` + `X-Content-Type-Options: nosniff`)
     - `/api/space/file?raw=1` (full 200, RFC 7233 `Range` 206/416, SVG CSP sandbox)
     - `.spz` pure-Python probing and 415 non-destructive guidance
     - SSRF 403 blocking on remote probe URLs
  2. Real headless Chromium browser E2E checks (via `playwright.sync_api` or Node `playwright` + cached Chromium):
     - `/nodes`: live `<video>` and `<model-viewer>` DOM node identity preservation (`elBefore === elAfter`)
       during `.ns-resize-handle` drag, DPR canvas scaling (`canvas.width / rect.width >= 1`), zero console errors.
     - `/3dstudio`: `#wsMediaStage` and `#wsTransformBar` visibility, export download flow, zero console errors.
     - `/workstation`: `.spz` preview branch in `#win-agentspace` (`#finder3dContainer` / `#finderSplatControls` / `#finderMediaToolbar`),
       HTTP `Content-Disposition: attachment` download flow, zero console errors.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import site
import socket
import struct
import subprocess
import sys
import time
from typing import Any, Iterator
import urllib.error
import urllib.parse
import urllib.request
import zlib

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Minimal Media Fixture Generators (pure-Python + optional ffmpeg/Pillow)
# ---------------------------------------------------------------------------

def _make_png_bytes(width: int = 120, height: int = 80, rgba: tuple[int, int, int, int] = (16, 122, 71, 255)) -> bytes:
    """Create a valid RGBA PNG using Pillow if present or pure-Python zlib fallback."""
    try:
        from PIL import Image
        img = Image.new("RGBA", (width, height), rgba)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        row = bytes([0]) + bytes(rgba) * width
        raw = row * height

        def _chunk(tag: bytes, data: bytes) -> bytes:
            crc = zlib.crc32(tag + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

        ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
        return (
            b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(raw, level=6))
            + _chunk(b"IEND", b"")
        )


def _make_svg_bytes() -> bytes:
    return (
        b'<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80" viewBox="0 0 120 80">'
        b'<rect x="4" y="4" width="112" height="72" fill="#107a47" rx="8"/>'
        b"</svg>"
    )


def _make_wav_bytes(sample_rate: int = 44100, duration_sec: float = 0.25) -> bytes:
    n_samples = max(1, int(sample_rate * duration_sec))
    pcm = struct.pack("<" + "h" * n_samples, *([4096 if i % 40 < 20 else -4096 for i in range(n_samples)]))
    byte_rate = sample_rate * 2
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(pcm),
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        sample_rate,
        byte_rate,
        2,
        16,
        b"data",
        len(pcm),
    )
    return header + pcm


def _make_spz_bytes(num_points: int = 16, sh_degree: int = 0) -> bytes:
    header = struct.pack("<IIII", 0x5053474E, 2, num_points, sh_degree)
    return gzip.compress(header + b"\x00" * 64)


def _make_minimal_glb_bytes() -> bytes:
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from iot_federated_agent_memory.agent_space import generate_minimal_glb_bytes
    return generate_minimal_glb_bytes("e2e_cube")


def _make_mp4_bytes(tmp_dir: Path) -> bytes:
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        out_mp4 = tmp_dir / "tiny_e2e.mp4"
        proc = subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=0x107a47:s=160x120:r=15:d=0.5",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(out_mp4),
            ],
            capture_output=True,
            timeout=20,
        )
        if proc.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 0:
            return out_mp4.read_bytes()
    return b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 64


# ---------------------------------------------------------------------------
# HTTP & Ephemeral Server Helpers
# ---------------------------------------------------------------------------

def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http_bytes(
    url: str,
    *,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 15.0,
) -> tuple[int, bytes, dict[str, str]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers: dict[str, str] = {"Accept": "*/*"}
    if data is not None:
        req_headers["Content-Type"] = "application/json"
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.status), resp.read(), {k.lower(): v for k, v in resp.headers.items()}
    except urllib.error.HTTPError as err:
        return int(err.code), err.read(), {k.lower(): v for k, v in err.headers.items()}


@dataclass
class EphemeralMediaServer:
    base_url: str
    port: int
    root_dir: Path
    spaces_dir: Path
    owner_id: str
    proc: subprocess.Popen[str]
    stdout_log: Path
    stderr_log: Path


def _stop_server(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=3)


@pytest.fixture(scope="module")
def ephemeral_media_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[EphemeralMediaServer]:
    root = tmp_path_factory.mktemp("tincan_media_e2e")
    port = _free_port()
    home_dir = root / "home"
    data_dir = root / "data"
    cfg_dir = root / "cfg"
    spaces_dir = root / "spaces"
    for d in (home_dir, data_dir, cfg_dir, spaces_dir, home_dir / ".tin-can"):
        d.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env.pop("TINCAN_UPSTREAM_RELAY", None)
    env.pop("RAILWAY_VOLUME_MOUNT_PATH", None)
    user_site = site.getusersitepackages()
    py_parts = [str(REPO_ROOT)]
    if user_site and Path(user_site).is_dir():
        py_parts.append(user_site)
    if env.get("PYTHONPATH"):
        py_parts.append(env["PYTHONPATH"])

    owner_id = "e2e-media"
    env.update(
        {
            "HOME": str(home_dir),
            "TINCAN_DATA_DIR": str(data_dir),
            "TINCAN_CONFIG_DIR": str(cfg_dir),
            "AGENT_SPACES_DIR": str(spaces_dir),
            "TINCAN_HOST": "127.0.0.1",
            "PORT": str(port),
            "TINCAN_LOCAL_NODE": "1",
            "TINCAN_LOCAL_ALIAS": "media-e2e-operator",
            "TINCAN_LOCAL_NODE_ID": owner_id,
            "TINCAN_LOCAL_TC_ADDRESS": "tc:mediae2e01test",
            "TINCAN_OFFLINE": "1",
            "TINCAN_S3_DISABLED": "1",
            "PYTHONPATH": os.pathsep.join(py_parts),
            "PYTHONUNBUFFERED": "1",
        }
    )

    stdout_log = root / "server_stdout.log"
    stderr_log = root / "server_stderr.log"
    out_fh = stdout_log.open("w", encoding="utf-8")
    err_fh = stderr_log.open("w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, str(REPO_ROOT / "server.py")],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=out_fh,
        stderr=err_fh,
        text=True,
    )
    out_fh.close()
    err_fh.close()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.monotonic() + 15.0
    last_err = ""
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            pytest.fail(
                f"Ephemeral server.py exited early (rc={proc.returncode}):\n"
                f"STDOUT:\n{stdout_log.read_text(errors='replace')}\n"
                f"STDERR:\n{stderr_log.read_text(errors='replace')}"
            )
        try:
            st_id, raw_id, _ = _http_bytes(f"{base_url}/api/local/identity", timeout=1.5)
            st_cap, _, _ = _http_bytes(f"{base_url}/api/media/capabilities", timeout=1.5)
            if st_id == 200 and st_cap == 200 and json.loads(raw_id.decode("utf-8")).get("local_node") is True:
                break
            last_err = f"identity={st_id}, caps={st_cap}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(0.15)
    else:
        _stop_server(proc)
        pytest.fail(f"server.py on {base_url} did not become ready ({last_err})")

    # Seed representative media assets into the active .space
    seed_files = [
        ("/media/hero.png", _make_png_bytes(120, 80), "image/png"),
        ("/media/badge.svg", _make_svg_bytes(), "image/svg+xml"),
        ("/media/tone.wav", _make_wav_bytes(), "audio/wav"),
        ("/media/model.glb", _make_minimal_glb_bytes(), "model/gltf-binary"),
        ("/media/world.spz", _make_spz_bytes(16, 0), "application/octet-stream"),
        ("/media/clip.mp4", _make_mp4_bytes(root), "video/mp4"),
    ]
    for vfs_path, raw_bytes, mime_type in seed_files:
        st_up, up_body, _ = _http_bytes(
            f"{base_url}/api/space/file",
            method="POST",
            payload={
                "scope": "user",
                "owner_id": owner_id,
                "path": vfs_path,
                "content": base64.b64encode(raw_bytes).decode("ascii"),
                "is_base64": True,
                "mime_type": mime_type,
                "updated_by": "e2e-seed",
            },
        )
        assert st_up == 200, f"Failed to seed {vfs_path}: {st_up} {up_body!r}"

    handle = EphemeralMediaServer(
        base_url=base_url,
        port=port,
        root_dir=root,
        spaces_dir=spaces_dir,
        owner_id=owner_id,
        proc=proc,
        stdout_log=stdout_log,
        stderr_log=stderr_log,
    )
    try:
        yield handle
    finally:
        _stop_server(proc)


# ---------------------------------------------------------------------------
# Playwright Discovery & Headless Runner (sync_api or Node + cached Chromium)
# ---------------------------------------------------------------------------

def _find_cached_chromium_executable() -> str | None:
    cache_roots = [
        Path.home() / "Library" / "Caches" / "ms-playwright",
        Path.home() / ".cache" / "ms-playwright",
    ]
    for root in cache_roots:
        if not root.is_dir():
            continue
        # Prefer headless shell, then full Chromium
        for pattern in (
            "chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell",
            "chromium_headless_shell-*/chrome-linux/headless_shell",
            "chromium-*/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
            "chromium-*/chrome-mac/Chromium.app/Contents/MacOS/Chromium",
            "chromium-*/chrome-linux/chrome",
        ):
            matches = sorted(root.glob(pattern), reverse=True)
            for m in matches:
                if m.is_file() and os.access(m, os.X_OK):
                    return str(m)
    return None


def _discover_node_playwright() -> tuple[str | None, str | None]:
    node_bin = shutil.which("node")
    if not node_bin:
        return None, None

    candidates: list[str] = []
    for env_key in ("TINCAN_PLAYWRIGHT_NODE_PATH", "NODE_PATH"):
        raw = os.environ.get(env_key, "").strip()
        if raw:
            candidates.extend(p for p in raw.split(os.pathsep) if p)

    cli_nm = Path.home() / ".local" / "lib" / "node_modules" / "@playwright" / "cli" / "node_modules"
    if cli_nm.is_dir():
        candidates.append(str(cli_nm))

    npx_root = Path.home() / ".npm" / "_npx"
    if npx_root.is_dir():
        for nm in sorted(npx_root.glob("*/node_modules")):
            if str(nm) not in candidates:
                candidates.append(str(nm))

    candidates.append("")
    seen: set[str] = set()
    for cand in candidates:
        if cand in seen:
            continue
        seen.add(cand)
        if cand and not Path(cand).exists():
            continue
        env = os.environ.copy()
        if cand:
            env["NODE_PATH"] = cand
        try:
            proc = subprocess.run(
                [node_bin, "-e", "require.resolve('playwright')"],
                env=env,
                capture_output=True,
                text=True,
                timeout=8,
            )
            if proc.returncode == 0:
                return node_bin, cand
        except Exception:
            continue
    return node_bin, None


_HAS_PY_PLAYWRIGHT = False
try:
    import playwright.sync_api  # type: ignore # noqa: F401
    _HAS_PY_PLAYWRIGHT = True
except Exception:
    _HAS_PY_PLAYWRIGHT = False

_NODE_BIN, _PW_NODE_PATH = _discover_node_playwright()
_CACHED_CHROMIUM_EXE = _find_cached_chromium_executable()
_BROWSER_RUNNER_AVAILABLE = _HAS_PY_PLAYWRIGHT or bool(_NODE_BIN and _PW_NODE_PATH is not None)

requires_browser_runner = pytest.mark.skipif(
    not _BROWSER_RUNNER_AVAILABLE,
    reason="Neither playwright.sync_api nor Node playwright package is installed in this environment",
)


_NODE_PW_WRAPPER = r"""
const { chromium } = require('playwright');
const payload = JSON.parse(process.env.TINCAN_PW_PAYLOAD || '{}');

(async () => {
  const launchOpts = {
    headless: true,
    args: ['--disable-gpu-sandbox', '--no-sandbox'],
  };
  if (payload.executablePath) {
    launchOpts.executablePath = payload.executablePath;
  }
  const browser = await chromium.launch(launchOpts);
  const consoleErrors = [];
  const pageErrors = [];
  const server5xx = [];
  try {
    const context = await browser.newContext({
      viewport: payload.viewport || { width: 1440, height: 900 },
      deviceScaleFactor: payload.deviceScaleFactor || 2,
      acceptDownloads: true,
    });
    const page = await context.newPage();

    // Abort external CDN calls cleanly in offline E2E runs so CDN timeouts/errors don't pollute consoleErrors
    await page.route(/^https:\/\/(cdn\.tailwindcss\.com|esm\.sh|cdn\.jsdelivr\.net|unpkg\.com)\//, (route) => {
      const u = route.request().url();
      if (u.includes('cdn.tailwindcss.com')) {
        return route.fulfill({ status: 200, contentType: 'application/javascript', body: 'window.tailwind = window.tailwind || {};' });
      }
      return route.fulfill({ status: 200, contentType: 'application/javascript', body: 'export default {};' });
    });

    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        consoleErrors.push(msg.text());
      }
    });
    page.on('pageerror', (err) => {
      pageErrors.push(String(err && err.stack ? err.stack : err));
    });
    page.on('response', (res) => {
      if (res.status() >= 500) {
        server5xx.push({ url: res.url(), status: res.status() });
      }
    });

    const testFn = __TEST_FN__;
    const data = await testFn({ browser, context, page, payload, consoleErrors, pageErrors, server5xx });
    process.stdout.write(
      '__PW_E2E__' + JSON.stringify({ ok: true, data: data || {}, consoleErrors, pageErrors, server5xx }) + '\n'
    );
  } finally {
    await browser.close();
  }
})().catch((err) => {
  process.stderr.write(String(err && err.stack ? err.stack : err) + '\n');
  process.exit(1);
});
"""


def _run_browser_test(async_fn_js: str, payload: dict[str, Any], *, timeout: float = 45.0) -> dict[str, Any]:
    if not _NODE_BIN or _PW_NODE_PATH is None:
        pytest.skip("Node playwright unavailable")

    run_payload = dict(payload)
    if _CACHED_CHROMIUM_EXE:
        run_payload.setdefault("executablePath", _CACHED_CHROMIUM_EXE)

    script_js = _NODE_PW_WRAPPER.replace("__TEST_FN__", async_fn_js)
    env = os.environ.copy()
    env["HOME"] = str(Path.home())
    if _PW_NODE_PATH:
        env["NODE_PATH"] = _PW_NODE_PATH
    env["TINCAN_PW_PAYLOAD"] = json.dumps(run_payload)

    proc = subprocess.run(
        [_NODE_BIN, "-"],
        input=script_js,
        env=env,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    assert proc.returncode == 0, (
        f"Headless Chromium E2E run failed (rc={proc.returncode}):\n"
        f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    parsed: dict[str, Any] | None = None
    for line in proc.stdout.splitlines():
        if line.startswith("__PW_E2E__"):
            parsed = json.loads(line[len("__PW_E2E__"):])
            break
    assert parsed is not None, f"Missing __PW_E2E__ result marker:\n{proc.stdout}\n{proc.stderr}"
    assert parsed["consoleErrors"] == [], f"Console errors detected: {parsed['consoleErrors']}"
    assert parsed["pageErrors"] == [], f"Page errors detected: {parsed['pageErrors']}"
    assert parsed["server5xx"] == [], f"Server 5xx responses detected: {parsed['server5xx']}"
    return parsed["data"]


# ---------------------------------------------------------------------------
# Group 1: Live Ephemeral Server HTTP E2E Tests
# ---------------------------------------------------------------------------

class TestMediaResizeHttpE2E:
    def test_http_routes_render_expected_workstation_and_studio_surfaces(
        self, ephemeral_media_server: EphemeralMediaServer
    ) -> None:
        base = ephemeral_media_server.base_url

        for path, markers in (
            ("/nodes", ('id="nsDotCanvas"', 'id="nsNodeTransformPopover"', 'id="nsUndoBtn"')),
            ("/3dstudio", ('id="win-workstation"', 'id="wsMediaStage"', 'id="wsTransformBar"')),
            ("/workstation", ('id="win-agentspace"', 'id="finder3dContainer"', 'id="finderMediaToolbar"')),
        ):
            st, raw, hdrs = _http_bytes(f"{base}{path}")
            assert st == 200, (path, st)
            assert "text/html" in hdrs.get("content-type", "")
            html = raw.decode("utf-8", errors="replace")
            for marker in markers:
                assert marker in html, f"{path} missing {marker}"

        st_cap, raw_cap, _ = _http_bytes(f"{base}/api/media/capabilities")
        assert st_cap == 200
        caps = json.loads(raw_cap.decode("utf-8"))
        assert caps["ok"] is True
        assert set(caps.keys()) >= {"pillow", "ffmpeg", "ffprobe", "sips", "glb_rigger"}

    def test_http_probe_preview_transform_conflict_backup_export_and_range(
        self, ephemeral_media_server: EphemeralMediaServer
    ) -> None:
        base = ephemeral_media_server.base_url
        owner = ephemeral_media_server.owner_id

        # 1. Probe PNG from .space
        st_pr, raw_pr, _ = _http_bytes(
            f"{base}/api/media/probe",
            method="POST",
            payload={"scope": "user", "owner_id": owner, "path": "/media/hero.png"},
        )
        assert st_pr == 200
        pr = json.loads(raw_pr.decode("utf-8"))
        assert pr["ok"] is True
        assert pr["probe"]["modality"] == "image"
        assert pr["probe"]["width"] == 120 and pr["probe"]["height"] == 80
        orig_sha = pr["probe"]["sha256"]

        # 2. Preview thumbnail + ETag 304 + nosniff
        pv_url = (
            f"{base}/api/media/preview?scope=user&owner_id={urllib.parse.quote(owner)}"
            f"&path={urllib.parse.quote('/media/hero.png')}&w=60&h=40&format=png"
        )
        st_pv, pv_bytes, pv_hdrs = _http_bytes(pv_url)
        assert st_pv == 200
        assert pv_bytes.startswith(b"\x89PNG\r\n\x1a\n")
        assert pv_hdrs.get("x-content-type-options") == "nosniff"
        etag = pv_hdrs.get("etag")
        assert etag

        st_304, _, _ = _http_bytes(pv_url, headers={"If-None-Match": etag})
        assert st_304 == 304

        # SVG preview + raw must carry Content-Security-Policy: sandbox
        st_svg_pv, _, svg_pv_hdrs = _http_bytes(
            f"{base}/api/media/preview?scope=user&owner_id={urllib.parse.quote(owner)}"
            f"&path={urllib.parse.quote('/media/badge.svg')}&format=svg"
        )
        assert st_svg_pv == 200
        assert svg_pv_hdrs.get("content-security-policy") == "sandbox"
        assert svg_pv_hdrs.get("x-content-type-options") == "nosniff"

        raw_svg_url = (
            f"{base}/api/space/file?raw=1&scope=user&owner_id={urllib.parse.quote(owner)}"
            f"&path={urllib.parse.quote('/media/badge.svg')}"
        )
        st_raw_svg, _, raw_svg_hdrs = _http_bytes(raw_svg_url)
        assert st_raw_svg == 200
        assert raw_svg_hdrs.get("content-security-policy") == "sandbox"

        # 3. Raw streaming RFC 7233 Range 206 & 416
        raw_png_url = (
            f"{base}/api/space/file?raw=1&scope=user&owner_id={urllib.parse.quote(owner)}"
            f"&path={urllib.parse.quote('/media/hero.png')}"
        )
        st_206, part_bytes, part_hdrs = _http_bytes(raw_png_url, headers={"Range": "bytes=0-15"})
        assert st_206 == 206
        assert len(part_bytes) == 16
        assert part_bytes.startswith(b"\x89PNG\r\n\x1a\n")
        assert part_hdrs.get("content-range", "").startswith("bytes 0-15/")

        st_416, _, _ = _http_bytes(raw_png_url, headers={"Range": "bytes=9999999-"})
        assert st_416 == 416

        # 4. Transform: save_copy
        st_cp, raw_cp, _ = _http_bytes(
            f"{base}/api/media/transform",
            method="POST",
            payload={
                "scope": "user",
                "owner_id": owner,
                "path": "/media/hero.png",
                "mode": "save_copy",
                "spec": {
                    "target_width": 64,
                    "target_height": 48,
                    "fit_mode": "cover",
                    "aspect_mode": "free",
                    "output_format": "png",
                },
            },
        )
        assert st_cp == 200
        cp = json.loads(raw_cp.decode("utf-8"))
        assert cp["ok"] is True
        assert cp["mode"] == "save_copy"
        assert cp["path"] != "/media/hero.png"
        assert cp["probe"]["width"] == 64 and cp["probe"]["height"] == 48
        st_cp_raw, cp_raw_bytes, _ = _http_bytes(f"{base}{cp['raw_url']}")
        assert st_cp_raw == 200 and cp_raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")

        # 5. Transform: overwrite with stale expected_sha256 -> 409 Conflict
        st_409, raw_409, _ = _http_bytes(
            f"{base}/api/media/transform",
            method="POST",
            payload={
                "scope": "user",
                "owner_id": owner,
                "path": "/media/hero.png",
                "mode": "overwrite",
                "expected_sha256": "0" * 64,
                "spec": {"target_width": 48, "target_height": 32, "fit_mode": "cover", "aspect_mode": "free"},
            },
        )
        assert st_409 == 409
        assert json.loads(raw_409.decode("utf-8"))["current_sha256"] == orig_sha

        # 6. Transform: overwrite with matching expected_sha256 -> 200 + backup_id
        st_ow, raw_ow, _ = _http_bytes(
            f"{base}/api/media/transform",
            method="POST",
            payload={
                "scope": "user",
                "owner_id": owner,
                "path": "/media/hero.png",
                "mode": "overwrite",
                "expected_sha256": orig_sha,
                "spec": {
                    "target_width": 48,
                    "target_height": 32,
                    "fit_mode": "cover",
                    "aspect_mode": "free",
                    "output_format": "png",
                },
            },
        )
        assert st_ow == 200
        ow = json.loads(raw_ow.decode("utf-8"))
        assert ow["ok"] is True
        assert ow["backup_id"]
        assert ow["probe"]["width"] == 48 and ow["probe"]["height"] == 32

        # 7. Export -> Content-Disposition: attachment + nosniff
        st_ex, ex_bytes, ex_hdrs = _http_bytes(
            f"{base}/api/media/export",
            method="POST",
            payload={
                "scope": "user",
                "owner_id": owner,
                "path": "/media/hero.png",
                "spec": {"target_width": 32, "target_height": 32, "fit_mode": "fill", "aspect_mode": "free", "output_format": "png"},
            },
        )
        assert st_ex == 200
        assert ex_bytes.startswith(b"\x89PNG\r\n\x1a\n")
        assert ex_hdrs.get("x-content-type-options") == "nosniff"
        assert "attachment" in ex_hdrs.get("content-disposition", "")
        assert "hero_32x32.png" in ex_hdrs.get("content-disposition", "")

        # 8. .spz probe (pure-Python NGSP) & non-destructive 415 transform guidance
        st_spz_pr, raw_spz_pr, _ = _http_bytes(
            f"{base}/api/media/probe",
            method="POST",
            payload={"scope": "user", "owner_id": owner, "path": "/media/world.spz"},
        )
        assert st_spz_pr == 200
        spz_pr = json.loads(raw_spz_pr.decode("utf-8"))["probe"]
        assert spz_pr["modality"] == "model3d"
        assert spz_pr["vertex_count"] == 16
        assert spz_pr["splat_sh_degree"] == 0

        st_spz_tx, _, _ = _http_bytes(
            f"{base}/api/media/transform",
            method="POST",
            payload={
                "scope": "user",
                "owner_id": owner,
                "path": "/media/world.spz",
                "mode": "save_copy",
                "spec": {"mesh_scale": [2.0, 2.0, 2.0]},
            },
        )
        assert st_spz_tx == 415

        # 9. SSRF guard on remote probe URL
        st_ssrf, _, _ = _http_bytes(
            f"{base}/api/media/probe",
            method="POST",
            payload={"url": "http://127.0.0.1:80/secret.png"},
        )
        assert st_ssrf == 403


# ---------------------------------------------------------------------------
# Group 2: Live Headless Chromium Browser E2E Tests
# ---------------------------------------------------------------------------

class TestMediaResizeBrowserE2E:
    @requires_browser_runner
    def test_browser_nodes_resize_preserves_video_and_model_viewer_dom_identity_and_dpr_canvas(
        self, ephemeral_media_server: EphemeralMediaServer
    ) -> None:
        owner = ephemeral_media_server.owner_id
        glb_b64 = base64.b64encode(_make_minimal_glb_bytes()).decode("ascii")
        video_url = (
            f"{ephemeral_media_server.base_url}/api/space/file?raw=1"
            f"&scope=user&owner_id={urllib.parse.quote(owner)}"
            f"&path={urllib.parse.quote('/media/clip.mp4')}"
        )
        audio_url = (
            f"{ephemeral_media_server.base_url}/api/space/file?raw=1"
            f"&scope=user&owner_id={urllib.parse.quote(owner)}"
            f"&path={urllib.parse.quote('/media/tone.wav')}"
        )

        data = _run_browser_test(
            r"""
            async ({ page, payload }) => {
              await page.goto(`${payload.baseUrl}/nodes`, { waitUntil: 'domcontentloaded' });
              await page.waitForFunction(
                () => Boolean(window.TinCanNodeStudio && typeof window.TinCanNodeStudio.applyGraphState === 'function'),
                null,
                { timeout: 15000 }
              );

              await page.evaluate(({ videoUrl, audioUrl, glbB64 }) => {
                window.TinCanNodeStudio.applyGraphState({
                  schema: 'tincan.node_studio.graph.v1',
                  zoom: 1,
                  panX: 0,
                  panY: 0,
                  nodes: [
                    {
                      id: 'v1',
                      type: 'VIDEO',
                      modality: 'video',
                      morphingStatus: 'video',
                      label: 'E2E Video',
                      x: 60,
                      y: 80,
                      width: 320,
                      height: 250,
                      aspectLocked: true,
                      content: { videoUrl, vfsPath: '/media/clip.mp4', fps: 15 },
                      metadata: { prompt: 'E2E video clip', resolution: '160x120' },
                      filters: {},
                      transform: {}
                    },
                    {
                      id: 'm1',
                      type: '3D MESH',
                      modality: '3d',
                      morphingStatus: 'mesh3d',
                      label: 'E2E Mesh',
                      x: 420,
                      y: 80,
                      width: 320,
                      height: 326,
                      aspectLocked: true,
                      content: { glbB64, glbPath: '/media/model.glb', tier: 'Regular' },
                      metadata: { prompt: 'E2E 3D mesh' },
                      filters: {},
                      transform: {}
                    },
                    {
                      id: 'a1',
                      type: 'AUDIO',
                      modality: 'audio',
                      morphingStatus: 'audio',
                      label: 'E2E Audio',
                      x: 780,
                      y: 80,
                      width: 320,
                      height: 256,
                      aspectLocked: false,
                      content: {
                        audioUrl,
                        vfsPath: '/media/tone.wav',
                        waveformPeaks: Array.from({ length: 64 }, (_, i) => ((i % 8) + 1) / 8)
                      },
                      metadata: { prompt: 'E2E audio waveform' },
                      filters: {},
                      transform: {}
                    }
                  ],
                  edges: []
                });
              }, { videoUrl: payload.videoUrl, audioUrl: payload.audioUrl, glbB64: payload.glbB64 });

              await page.locator('#nsCanvasNode-v1 video.ns-video-player').waitFor({ state: 'attached', timeout: 10000 });
              await page.locator('#nsCanvasNode-m1 model-viewer.ns-model-viewer').waitFor({ state: 'attached', timeout: 10000 });
              await page.locator('#nsCanvasNode-a1 canvas.ns-audio-wave-canvas').waitFor({ state: 'attached', timeout: 10000 });
              await page.waitForTimeout(150);

              const before = await page.evaluate(() => {
                window.__e2eVideoBefore = document.querySelector('#nsCanvasNode-v1 video.ns-video-player');
                window.__e2eMvBefore = document.querySelector('#nsCanvasNode-m1 model-viewer.ns-model-viewer');
                const vCard = document.getElementById('nsCanvasNode-v1');
                const mCard = document.getElementById('nsCanvasNode-m1');
                const waveCanvas = document.querySelector('#nsCanvasNode-a1 canvas.ns-audio-wave-canvas');
                const wireCanvas = document.querySelector('#nsCanvasNode-m1 canvas.ns-mesh-wire-canvas');
                const waveRect = waveCanvas ? waveCanvas.getBoundingClientRect() : { width: 0, height: 0 };
                const wireRect = wireCanvas ? wireCanvas.getBoundingClientRect() : { width: 0, height: 0 };
                return {
                  hasVideoEl: Boolean(window.__e2eVideoBefore),
                  hasMvEl: Boolean(window.__e2eMvBefore),
                  vRect: vCard.getBoundingClientRect(),
                  mRect: mCard.getBoundingClientRect(),
                  dpr: window.devicePixelRatio || 1,
                  waveRatio: waveRect.width > 0 ? (waveCanvas.width / waveRect.width) : 0,
                  wireRatio: wireRect.width > 0 ? (wireCanvas.width / wireRect.width) : 0,
                };
              });

              // Drag SE resize handle on video node
              const vHandle = page.locator('#nsCanvasNode-v1 .ns-resize-handle--se');
              const vhBox = await vHandle.boundingBox();
              await page.mouse.move(vhBox.x + vhBox.width / 2, vhBox.y + vhBox.height / 2);
              await page.mouse.down();
              await page.mouse.move(vhBox.x + vhBox.width / 2 + 80, vhBox.y + vhBox.height / 2 + 60, { steps: 5 });
              await page.mouse.up();

              // Drag SE resize handle on 3D mesh node
              const mHandle = page.locator('#nsCanvasNode-m1 .ns-resize-handle--se');
              const mhBox = await mHandle.boundingBox();
              await page.mouse.move(mhBox.x + mhBox.width / 2, mhBox.y + mhBox.height / 2);
              await page.mouse.down();
              await page.mouse.move(mhBox.x + mhBox.width / 2 + 72, mhBox.y + mhBox.height / 2 + 72, { steps: 5 });
              await page.mouse.up();

              await page.waitForTimeout(100);

              const after = await page.evaluate(() => {
                const vAfter = document.querySelector('#nsCanvasNode-v1 video.ns-video-player');
                const mAfter = document.querySelector('#nsCanvasNode-m1 model-viewer.ns-model-viewer');
                const vCard = document.getElementById('nsCanvasNode-v1');
                const mCard = document.getElementById('nsCanvasNode-m1');
                const wireCanvas = document.querySelector('#nsCanvasNode-m1 canvas.ns-mesh-wire-canvas');
                const wireRect = wireCanvas ? wireCanvas.getBoundingClientRect() : { width: 0, height: 0 };
                return {
                  videoSameNode: Boolean(vAfter && vAfter === window.__e2eVideoBefore),
                  mvSameNode: Boolean(mAfter && mAfter === window.__e2eMvBefore),
                  vRect: vCard.getBoundingClientRect(),
                  mRect: mCard.getBoundingClientRect(),
                  wireRatioAfter: wireRect.width > 0 ? (wireCanvas.width / wireRect.width) : 0,
                };
              });

              return { before, after };
            }
            """,
            {
                "baseUrl": ephemeral_media_server.base_url,
                "videoUrl": video_url,
                "audioUrl": audio_url,
                "glbB64": glb_b64,
            },
        )

        assert data["before"]["hasVideoEl"] is True
        assert data["before"]["hasMvEl"] is True
        assert data["after"]["videoSameNode"] is True
        assert data["after"]["mvSameNode"] is True
        assert data["after"]["vRect"]["width"] > data["before"]["vRect"]["width"]
        assert data["after"]["mRect"]["width"] > data["before"]["mRect"]["width"]
        assert data["before"]["dpr"] == 2
        assert data["before"]["waveRatio"] >= 1.5
        assert data["before"]["wireRatio"] >= 1.5
        assert data["after"]["wireRatioAfter"] >= 1.5

    @requires_browser_runner
    def test_browser_3dstudio_media_stage_transform_bar_and_export_download(
        self, ephemeral_media_server: EphemeralMediaServer
    ) -> None:
        owner = ephemeral_media_server.owner_id
        data = _run_browser_test(
            r"""
            async ({ page, payload }) => {
              await page.goto(`${payload.baseUrl}/3dstudio?peer=${encodeURIComponent(payload.owner)}`, { waitUntil: 'domcontentloaded' });
              await page.waitForFunction(
                () => !document.documentElement.classList.contains('zen-boot') &&
                      Boolean(window.TinCanWorkstation && typeof window.TinCanWorkstation.openWithContext === 'function'),
                null,
                { timeout: 15000 }
              );

              await page.evaluate((ownerId) => {
                window.TinCanWorkstation.openWithContext({
                  scope: 'user',
                  owner_id: ownerId,
                  path: '/media/hero.png',
                });
              }, payload.owner);

              await page.locator('#win-workstation').waitFor({ state: 'visible', timeout: 10000 });
              await page.locator('#wsMediaStage').waitFor({ state: 'visible', timeout: 10000 });
              await page.locator('#wsTransformBar').waitFor({ state: 'visible', timeout: 10000 });

              // Navigate context list into /media and click /media/hero.png via real UI clicks
              await page.locator('#wsContextList .ws-ctx-row[data-path="/media"]').waitFor({ state: 'visible', timeout: 10000 });
              await page.click('#wsContextList .ws-ctx-row[data-path="/media"]');
              await page.locator('#wsContextList .ws-ctx-row[data-path="/media/hero.png"]').waitFor({ state: 'visible', timeout: 10000 });
              await page.click('#wsContextList .ws-ctx-row[data-path="/media/hero.png"]');

              await page.waitForFunction(
                () => {
                  const img = document.getElementById('wsMediaImg');
                  return img && !img.classList.contains('hidden') && (img.getAttribute('src') || '').includes('/api/space/file');
                },
                null,
                { timeout: 10000 }
              );

              const rects = await page.evaluate(() => {
                const stage = document.getElementById('wsMediaStage').getBoundingClientRect();
                const bar = document.getElementById('wsTransformBar').getBoundingClientRect();
                return { stage, bar };
              });

              await page.fill('#wsTargetWidth', '40');
              await page.fill('#wsTargetHeight', '40');

              const [download] = await Promise.all([
                page.waitForEvent('download', { timeout: 10000 }),
                page.click('#wsDownloadExportBtn'),
              ]);
              const suggestedFilename = download.suggestedFilename();
              const dlPath = await download.path();
              const dlBytesLen = dlPath ? require('fs').statSync(dlPath).size : 0;

              return { rects, suggestedFilename, dlBytesLen };
            }
            """,
            {"baseUrl": ephemeral_media_server.base_url, "owner": owner},
        )

        assert data["rects"]["stage"]["width"] > 100 and data["rects"]["stage"]["height"] > 60
        assert data["rects"]["bar"]["width"] > 100 and data["rects"]["bar"]["height"] > 20
        assert data["suggestedFilename"].startswith("hero_") and data["suggestedFilename"].endswith(".png")
        assert data["dlBytesLen"] > 50

    @requires_browser_runner
    def test_browser_workstation_agentspace_spz_preview_and_attachment_download(
        self, ephemeral_media_server: EphemeralMediaServer
    ) -> None:
        owner = ephemeral_media_server.owner_id
        data = _run_browser_test(
            r"""
            async ({ page, payload }) => {
              await page.goto(`${payload.baseUrl}/workstation?peer=${encodeURIComponent(payload.owner)}`, { waitUntil: 'domcontentloaded' });
              await page.waitForFunction(
                () => !document.documentElement.classList.contains('zen-boot') &&
                      typeof window.openAgentSpaceFile === 'function',
                null,
                { timeout: 15000 }
              );

              await page.locator('#win-agentspace').waitFor({ state: 'visible', timeout: 10000 });
              await page.locator('#finderMediaToolbar').waitFor({ state: 'attached', timeout: 10000 });

              // Open .spz file and verify it routes to #finder3dContainer + #finderSplatControls (NOT #finderRichContainer)
              await page.evaluate(async () => {
                await window.openAgentSpaceFile('/media/world.spz');
              });
              await page.locator('#finder3dContainer').waitFor({ state: 'visible', timeout: 10000 });
              await page.locator('#finderSplatControls').waitFor({ state: 'visible', timeout: 10000 });

              const spzState = await page.evaluate(() => {
                const c3d = document.getElementById('finder3dContainer');
                const splatCtrl = document.getElementById('finderSplatControls');
                const rich = document.getElementById('finderRichContainer');
                const tb = document.getElementById('finderMediaToolbar');
                const status = document.getElementById('finderSplatStatus');
                return {
                  c3dVisible: Boolean(c3d && !c3d.classList.contains('hidden')),
                  splatCtrlVisible: Boolean(splatCtrl && !splatCtrl.classList.contains('hidden')),
                  richHidden: Boolean(rich && rich.classList.contains('hidden')),
                  toolbarPresent: Boolean(tb),
                  splatStatusText: status ? status.textContent : '',
                };
              });

              // Open /media/hero.png and trigger attachment download via #finderTransformExportBtn
              await page.evaluate(async () => {
                await window.openAgentSpaceFile('/media/hero.png');
              });
              await page.locator('#finderImageContainer').waitFor({ state: 'visible', timeout: 10000 });

              // Open transform drawer and click Download Export
              await page.click('#finderTransformToggleBtn');
              await page.locator('#finderTransformDrawer').waitFor({ state: 'visible', timeout: 10000 });
              await page.fill('#finderTransformWidth', '36');
              await page.fill('#finderTransformHeight', '24');

              const [exportDownload] = await Promise.all([
                page.waitForEvent('download', { timeout: 10000 }),
                page.click('#finderTransformExportBtn'),
              ]);
              const exportName = exportDownload.suggestedFilename();
              const exportPath = await exportDownload.path();
              const exportSize = exportPath ? require('fs').statSync(exportPath).size : 0;

              // Also verify HTTP /api/media/export Content-Disposition: attachment response headers directly in Chromium
              const expResp = await page.request.post(`${payload.baseUrl}/api/media/export`, {
                data: {
                  scope: 'user',
                  owner_id: payload.owner,
                  path: '/media/hero.png',
                  spec: { target_width: 36, target_height: 24, fit_mode: 'fill', aspect_mode: 'free', output_format: 'png' },
                },
              });
              const expDisp = expResp.headers()['content-disposition'] || '';

              return { spzState, exportName, exportSize, expStatus: expResp.status(), expDisp };
            }
            """,
            {"baseUrl": ephemeral_media_server.base_url, "owner": owner},
        )

        assert data["spzState"]["c3dVisible"] is True
        assert data["spzState"]["splatCtrlVisible"] is True
        assert data["spzState"]["richHidden"] is True
        assert data["spzState"]["toolbarPresent"] is True
        assert "Spark WebGL" in data["spzState"]["splatStatusText"]
        assert data["exportName"].startswith("hero_") and data["exportName"].endswith(".png")
        assert data["exportSize"] > 50
        assert data["expStatus"] == 200
        assert "attachment" in data["expDisp"]
        assert "hero_36x24.png" in data["expDisp"]
