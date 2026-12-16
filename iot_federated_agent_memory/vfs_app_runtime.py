"""Managed VFS App Builder & Localhost Subprocess Runtime for TinCan Mesh OS.

Provides sandboxed per-owner app scaffolding, safe file read/write with strict
path-traversal containment, bounded port allocation on 127.0.0.1, subprocess
lifecycle management with concurrency caps and idle TTL reaping, and a
thread-safe 500-line log ring buffer.
"""

from __future__ import annotations

import atexit
import collections
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import weakref
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Tuple, Union


class VFSAppError(ValueError):
    """Raised on invalid VFS app parameters, path traversal, or runtime errors."""


_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_META_FILENAME = ".tincan-app.json"
_LOG_RING_MAX_LINES = 500


_STATIC_INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>__APP_NAME__ — TinCan VFS App</title>
  <link rel="stylesheet" href="styles.css" />
</head>
<body>
  <main class="tc-shell">
    <header class="tc-header">
      <span class="tc-badge">TinCan VFS Runtime</span>
      <h1 id="appTitle">__APP_NAME__</h1>
      <p class="tc-sub">Served locally from your isolated TinCan Mesh workspace.</p>
    </header>
    <section class="tc-card">
      <div class="tc-row">
        <span>Status</span>
        <strong id="statusPill" class="tc-ok">Live</strong>
      </div>
      <div class="tc-row">
        <span>Interactions</span>
        <strong id="counterVal">0</strong>
      </div>
      <button id="pingBtn" class="tc-btn" type="button">Test Interaction</button>
    </section>
  </main>
  <script src="app.js"></script>
</body>
</html>
"""

_STATIC_STYLES_CSS = """:root {
  --bg: #f4f7f5;
  --surface: #ffffff;
  --ink: #111815;
  --muted: #52635b;
  --accent: #10b981;
  --border: #d7e2dc;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: var(--bg);
  color: var(--ink);
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
}
.tc-shell { width: 100%; max-width: 560px; }
.tc-header { margin-bottom: 18px; }
.tc-badge {
  display: inline-block;
  font-size: 12px;
  font-weight: 600;
  color: #065f46;
  background: rgba(16, 185, 129, 0.14);
  border: 1px solid rgba(16, 185, 129, 0.35);
  border-radius: 999px;
  padding: 4px 10px;
}
h1 { margin: 10px 0 6px; font-size: 28px; letter-spacing: -0.02em; }
.tc-sub { margin: 0; color: var(--muted); font-size: 14px; }
.tc-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  padding: 20px;
  display: grid;
  gap: 14px;
}
.tc-row { display: flex; justify-content: space-between; font-size: 14px; }
.tc-ok { color: var(--accent); }
.tc-btn {
  appearance: none;
  border: 0;
  border-radius: 10px;
  background: var(--ink);
  color: #ffffff;
  font-weight: 600;
  padding: 10px 14px;
  cursor: pointer;
}
.tc-btn:hover { opacity: 0.92; }
"""

_STATIC_APP_JS = """(function () {
  var count = 0;
  var btn = document.getElementById("pingBtn");
  var val = document.getElementById("counterVal");
  if (btn && val) {
    btn.addEventListener("click", function () {
      count += 1;
      val.textContent = String(count);
    });
  }
})();
"""

_PYTHON_SERVER_PY = """\"\"\"TinCan VFS Python HTTP starter app (__APP_NAME__).\"\"\"

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP_NAME = "__APP_NAME__"
HOST = "127.0.0.1"
PORT = int(os.environ.get("PORT", "4170"))


class AppHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        print(f"[{APP_NAME}] {self.address_string()} - {fmt % args}", flush=True)

    def do_GET(self) -> None:
        if self.path in ("/api/status", "/health"):
            payload = json.dumps(
                {"ok": True, "app": APP_NAME, "runtime": "python-http", "powered_by": "TinCan"}
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        html = (
            "<!doctype html><html lang='en'><head><meta charset='utf-8'/>"
            f"<title>{APP_NAME} — TinCan Python App</title>"
            "<style>body{font-family:system-ui,sans-serif;background:#f4f7f5;color:#111815;"
            "display:grid;place-items:center;min-height:100vh;margin:0;padding:24px;}"
            ".card{background:#fff;border:1px solid #d7e2dc;border-radius:14px;padding:24px;"
            "max-width:520px;width:100%;}.badge{color:#065f46;background:rgba(16,185,129,.14);"
            "padding:4px 10px;border-radius:999px;font-size:12px;font-weight:600;}</style>"
            f"</head><body><main class='card'><span class='badge'>TinCan Python HTTP</span>"
            f"<h1>{APP_NAME}</h1><p>Running on 127.0.0.1:{PORT}. Try <code>/api/status</code>.</p>"
            "</main></body></html>"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), AppHandler)
    print(f"[{APP_NAME}] TinCan Python HTTP listening on http://{HOST}:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
"""

_VITE_PACKAGE_JSON = """{
  "name": "__APP_NAME__",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite --host 127.0.0.1",
    "build": "vite build"
  }
}
"""

VFS_APP_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "static-html": {
        "label": "Static HTML / JS",
        "runtime": "static",
        "description": "Zero-build TinCan-styled HTML/CSS/JS web app served on 127.0.0.1.",
        "files": {
            "index.html": _STATIC_INDEX_HTML,
            "styles.css": _STATIC_STYLES_CSS,
            "app.js": _STATIC_APP_JS,
        },
    },
    "python-http": {
        "label": "Python HTTP App",
        "runtime": "python",
        "description": "Self-contained Python HTTP server binding strictly to 127.0.0.1.",
        "files": {
            "server.py": _PYTHON_SERVER_PY,
        },
    },
    "vite-web": {
        "label": "Vite / Modern Web SPA",
        "runtime": "static",
        "description": "Modern TinCan SPA starter served statically or ready for Vite.",
        "files": {
            "index.html": _STATIC_INDEX_HTML,
            "styles.css": _STATIC_STYLES_CSS,
            "app.js": _STATIC_APP_JS,
            "package.json": _VITE_PACKAGE_JSON,
        },
    },
}


def _sanitize_identifier(value: str, label: str) -> str:
    if not isinstance(value, str):
        raise VFSAppError(f"Invalid {label}: must be a string")
    cleaned = value.strip()
    if not cleaned:
        raise VFSAppError(f"Invalid {label}: must not be empty")
    if ".." in cleaned or "/" in cleaned or "\\" in cleaned or "\x00" in cleaned:
        raise VFSAppError(f"Invalid {label}: path traversal characters are forbidden")
    if not _SAFE_NAME_RE.match(cleaned):
        raise VFSAppError(
            f"Invalid {label} '{cleaned}': must start with alphanumeric and contain only [A-Za-z0-9._-]"
        )
    return cleaned


def _resolve_contained_path(base_dir: Path, rel_path: str) -> Tuple[Path, str]:
    if not isinstance(rel_path, str):
        raise VFSAppError("Invalid rel_path: must be a string")
    raw = rel_path.strip()
    if not raw or "\x00" in raw or "\\" in raw:
        raise VFSAppError(f"Invalid rel_path: {rel_path!r}")
    p = Path(raw)
    if p.is_absolute() or raw.startswith("/"):
        raise VFSAppError(f"Absolute paths are forbidden: {rel_path!r}")
    if any(part in ("..", "") for part in p.parts):
        raise VFSAppError(f"Path traversal is forbidden: {rel_path!r}")
    base_resolved = base_dir.resolve()
    target = (base_resolved / p).resolve()
    try:
        target.relative_to(base_resolved)
    except ValueError as exc:
        raise VFSAppError(f"Path escapes app workspace: {rel_path!r}") from exc
    if target == base_resolved:
        raise VFSAppError("rel_path must point to a file, not the app root")
    norm_rel = p.as_posix()
    if norm_rel == _META_FILENAME:
        raise VFSAppError(f"Cannot overwrite reserved metadata file {_META_FILENAME}")
    return target, norm_rel


@dataclass
class _ManagedProcess:
    owner_id: str
    app_name: str
    template: str
    port: int
    process: subprocess.Popen
    started_at: float
    last_activity: float
    logs: Deque[str] = field(default_factory=lambda: collections.deque(maxlen=_LOG_RING_MAX_LINES))
    log_lock: threading.Lock = field(default_factory=threading.Lock)
    reader_thread: Optional[threading.Thread] = None

    def is_alive(self) -> bool:
        return self.process.poll() is None

    def append_log(self, line: str) -> None:
        with self.log_lock:
            self.logs.append(line)

    def tail_logs(self, tail: int = 200) -> List[str]:
        n = max(0, int(tail))
        with self.log_lock:
            if n == 0:
                return []
            return list(self.logs)[-n:]


def _atexit_stop_manager(manager_ref: "weakref.ref[VFSAppManager]") -> None:
    mgr = manager_ref()
    if mgr is not None:
        try:
            mgr.stop_all()
        except Exception:
            pass


class VFSAppManager:
    """Manages per-owner VFS app directories and isolated localhost subprocesses."""

    def __init__(
        self,
        root_dir: Optional[Union[str, Path]] = None,
        port_min: int = 4170,
        port_max: int = 4299,
        max_concurrent_per_owner: int = 3,
        idle_ttl_sec: int = 1800,
    ) -> None:
        if root_dir is None:
            env_root = os.environ.get("TINCAN_VFS_APPS_DIR")
            root_path = Path(env_root) if env_root else (Path.home() / ".tincan" / "vfs_apps")
        else:
            root_path = Path(root_dir)
        if port_min < 1024 or port_max > 65535 or port_min > port_max:
            raise VFSAppError(f"Invalid port range: {port_min}..{port_max}")
        if max_concurrent_per_owner < 1:
            raise VFSAppError("max_concurrent_per_owner must be >= 1")

        self.root_dir: Path = root_path.expanduser().resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.port_min: int = int(port_min)
        self.port_max: int = int(port_max)
        self.max_concurrent_per_owner: int = int(max_concurrent_per_owner)
        self.idle_ttl_sec: int = int(idle_ttl_sec)

        self._lock = threading.RLock()
        self._running: Dict[Tuple[str, str], _ManagedProcess] = {}
        self._log_archive: Dict[Tuple[str, str], List[str]] = {}

        atexit.register(_atexit_stop_manager, weakref.ref(self))

    # ------------------------------------------------------------------
    # Path & metadata helpers
    # ------------------------------------------------------------------

    def _app_id(self, owner_id: str, app_name: str) -> str:
        return f"{owner_id}/{app_name}"

    def _owner_dir(self, owner_id: str) -> Path:
        owner = _sanitize_identifier(owner_id, "owner_id")
        base = self.root_dir.resolve()
        odir = (base / owner).resolve()
        try:
            odir.relative_to(base)
        except ValueError as exc:
            raise VFSAppError("Owner directory escapes root_dir") from exc
        return odir

    def _app_dir(self, owner_id: str, app_name: str) -> Tuple[str, str, Path]:
        owner = _sanitize_identifier(owner_id, "owner_id")
        name = _sanitize_identifier(app_name, "app_name")
        odir = self._owner_dir(owner)
        adir = (odir / name).resolve()
        try:
            adir.relative_to(odir)
        except ValueError as exc:
            raise VFSAppError("App directory escapes owner directory") from exc
        return owner, name, adir

    def _meta_path(self, app_dir: Path) -> Path:
        return app_dir / _META_FILENAME

    def _read_meta(self, owner_id: str, app_name: str, app_dir: Path) -> Dict[str, Any]:
        mp = self._meta_path(app_dir)
        if mp.is_file():
            try:
                data = json.loads(mp.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                pass
        template = "python-http" if (app_dir / "server.py").is_file() else "static-html"
        return {
            "app_id": self._app_id(owner_id, app_name),
            "owner_id": owner_id,
            "name": app_name,
            "template": template,
            "created_at": time.time(),
            "updated_at": time.time(),
        }

    def _write_meta(self, app_dir: Path, meta: Dict[str, Any]) -> None:
        self._meta_path(app_dir).write_text(json.dumps(meta, indent=2), encoding="utf-8")

    def _list_app_files(self, app_dir: Path) -> List[str]:
        if not app_dir.is_dir():
            return []
        files: List[str] = []
        base = app_dir.resolve()
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(base).as_posix()
            if rel == _META_FILENAME or "__pycache__" in path.parts:
                continue
            files.append(rel)
        return files

    # ------------------------------------------------------------------
    # Port allocation & subprocess helpers
    # ------------------------------------------------------------------

    def _is_port_free(self, port: int) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
                return True
            except OSError:
                return False

    def _allocate_port_locked(self) -> int:
        used_ports = {mp.port for mp in self._running.values() if mp.is_alive()}
        for port in range(self.port_min, self.port_max + 1):
            if port in used_ports:
                continue
            if self._is_port_free(port):
                return port
        raise VFSAppError(
            f"No free TCP ports available in managed range {self.port_min}-{self.port_max}"
        )

    def _wait_for_tcp_ready(self, port: int, proc: subprocess.Popen, timeout_sec: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout_sec
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                return False
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                    return True
            except OSError:
                time.sleep(0.05)
        return False

    def _terminate_managed_locked(self, key: Tuple[str, str], mp: _ManagedProcess) -> None:
        self._log_archive[key] = mp.tail_logs(_LOG_RING_MAX_LINES)
        proc = mp.process
        if proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=3.0)
            except subprocess.TimeoutExpired:
                try:
                    proc.kill()
                    proc.wait(timeout=2.0)
                except Exception:
                    pass
            except Exception:
                pass
        if proc.stdout is not None:
            try:
                proc.stdout.close()
            except Exception:
                pass

    def _prune_stale_locked(self) -> None:
        now = time.monotonic()
        stale_keys: List[Tuple[str, str]] = []
        for key, mp in self._running.items():
            if not mp.is_alive():
                stale_keys.append(key)
            elif self.idle_ttl_sec > 0 and (now - mp.last_activity) > self.idle_ttl_sec:
                stale_keys.append(key)
        for key in stale_keys:
            mp = self._running.pop(key, None)
            if mp is not None:
                self._terminate_managed_locked(key, mp)

    def _start_log_reader(self, mp: _ManagedProcess) -> None:
        def _reader() -> None:
            stream = mp.process.stdout
            if stream is None:
                return
            try:
                for raw_line in stream:
                    mp.append_log(raw_line.rstrip("\r\n"))
            except Exception:
                pass

        t = threading.Thread(
            target=_reader,
            name=f"vfs-log-{mp.owner_id}-{mp.app_name}",
            daemon=True,
        )
        mp.reader_thread = t
        t.start()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def list_apps(self, owner_id: str) -> Dict[str, Any]:
        owner = _sanitize_identifier(owner_id, "owner_id")
        odir = self._owner_dir(owner)
        with self._lock:
            self._prune_stale_locked()
            apps: List[Dict[str, Any]] = []
            if odir.is_dir():
                for child in sorted(odir.iterdir()):
                    if not child.is_dir():
                        continue
                    try:
                        name = _sanitize_identifier(child.name, "app_name")
                    except VFSAppError:
                        continue
                    meta = self._read_meta(owner, name, child)
                    mp = self._running.get((owner, name))
                    running = mp is not None and mp.is_alive()
                    apps.append(
                        {
                            "app_id": meta.get("app_id") or self._app_id(owner, name),
                            "owner_id": owner,
                            "name": name,
                            "template": meta.get("template", "static-html"),
                            "status": "running" if running else "stopped",
                            "port": mp.port if running and mp else None,
                            "pid": mp.process.pid if running and mp else None,
                            "preview_url": f"/localhost/{mp.port}/" if running and mp else None,
                            "files": self._list_app_files(child),
                            "created_at": meta.get("created_at"),
                            "updated_at": meta.get("updated_at"),
                        }
                    )
            return {
                "ok": True,
                "owner_id": owner,
                "templates": list(VFS_APP_TEMPLATES.keys()),
                "apps": apps,
            }

    def scaffold_app(
        self,
        owner_id: str,
        app_name: str,
        template: str = "static-html",
    ) -> Dict[str, Any]:
        owner, name, adir = self._app_dir(owner_id, app_name)
        tpl = VFS_APP_TEMPLATES.get(template)
        if tpl is None:
            raise VFSAppError(
                f"Unknown template '{template}'. Available: {', '.join(VFS_APP_TEMPLATES.keys())}"
            )
        adir.mkdir(parents=True, exist_ok=True)
        for rel_path, content_tpl in tpl["files"].items():
            target, _ = _resolve_contained_path(adir, rel_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            rendered = content_tpl.replace("__APP_NAME__", name)
            target.write_text(rendered, encoding="utf-8")

        now = time.time()
        app_id = self._app_id(owner, name)
        meta = {
            "app_id": app_id,
            "owner_id": owner,
            "name": name,
            "template": template,
            "created_at": now,
            "updated_at": now,
        }
        self._write_meta(adir, meta)
        return {
            "ok": True,
            "app_id": app_id,
            "owner_id": owner,
            "name": name,
            "template": template,
            "files": self._list_app_files(adir),
            "status": "stopped",
        }

    def write_app_file(
        self,
        owner_id: str,
        app_name: str,
        rel_path: str,
        content: str,
    ) -> Dict[str, Any]:
        owner, name, adir = self._app_dir(owner_id, app_name)
        if not adir.is_dir():
            raise VFSAppError(f"App '{name}' does not exist for owner '{owner}'")
        if not isinstance(content, str):
            raise VFSAppError("File content must be a string")
        target, norm_rel = _resolve_contained_path(adir, rel_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        meta = self._read_meta(owner, name, adir)
        meta["updated_at"] = time.time()
        self._write_meta(adir, meta)
        return {
            "ok": True,
            "app_id": meta.get("app_id") or self._app_id(owner, name),
            "owner_id": owner,
            "name": name,
            "rel_path": norm_rel,
            "bytes": len(content.encode("utf-8")),
        }

    def read_app_file(
        self,
        owner_id: str,
        app_name: str,
        rel_path: str,
    ) -> Dict[str, Any]:
        owner, name, adir = self._app_dir(owner_id, app_name)
        if not adir.is_dir():
            raise VFSAppError(f"App '{name}' does not exist for owner '{owner}'")
        target, norm_rel = _resolve_contained_path(adir, rel_path)
        if not target.is_file():
            raise VFSAppError(f"File '{norm_rel}' not found in app '{name}'")
        text = target.read_text(encoding="utf-8")
        return {
            "ok": True,
            "app_id": self._app_id(owner, name),
            "owner_id": owner,
            "name": name,
            "rel_path": norm_rel,
            "content": text,
        }

    def start_app(self, owner_id: str, app_name: str) -> Dict[str, Any]:
        owner, name, adir = self._app_dir(owner_id, app_name)
        if not adir.is_dir():
            raise VFSAppError(f"App '{name}' does not exist for owner '{owner}'")
        meta = self._read_meta(owner, name, adir)
        template = str(meta.get("template") or "static-html")
        app_id = str(meta.get("app_id") or self._app_id(owner, name))
        key = (owner, name)

        with self._lock:
            self._prune_stale_locked()
            existing = self._running.get(key)
            if existing is not None and existing.is_alive():
                existing.last_activity = time.monotonic()
                return {
                    "ok": True,
                    "app_id": app_id,
                    "owner_id": owner,
                    "name": name,
                    "template": existing.template,
                    "status": "running",
                    "port": existing.port,
                    "pid": existing.process.pid,
                    "preview_url": f"/localhost/{existing.port}/",
                }

            active_for_owner = sum(
                1 for (o, _), mp in self._running.items() if o == owner and mp.is_alive()
            )
            if active_for_owner >= self.max_concurrent_per_owner:
                raise VFSAppError(
                    f"Owner '{owner}' reached max concurrent running apps "
                    f"({self.max_concurrent_per_owner}). Stop an existing app first."
                )

            port = self._allocate_port_locked()
            env = os.environ.copy()
            env["PORT"] = str(port)
            env["HOST"] = "127.0.0.1"
            env["PYTHONUNBUFFERED"] = "1"

            if template == "python-http":
                server_script = adir / "server.py"
                if not server_script.is_file():
                    raise VFSAppError(f"python-http app '{name}' is missing server.py")
                cmd = [sys.executable, "-u", str(server_script)]
            else:
                cmd = [
                    sys.executable,
                    "-u",
                    "-m",
                    "http.server",
                    str(port),
                    "--bind",
                    "127.0.0.1",
                    "--directory",
                    str(adir),
                ]

            proc = subprocess.Popen(
                cmd,
                cwd=str(adir),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                start_new_session=True,
            )
            now_mono = time.monotonic()
            mp = _ManagedProcess(
                owner_id=owner,
                app_name=name,
                template=template,
                port=port,
                process=proc,
                started_at=now_mono,
                last_activity=now_mono,
            )
            self._start_log_reader(mp)

            ready = self._wait_for_tcp_ready(port, proc, timeout_sec=5.0)
            if not ready:
                self._terminate_managed_locked(key, mp)
                tail = "\n".join(mp.tail_logs(20))
                raise VFSAppError(
                    f"App '{name}' failed to listen on 127.0.0.1:{port} within 5s"
                    + (f":\n{tail}" if tail else "")
                )

            self._running[key] = mp
            return {
                "ok": True,
                "app_id": app_id,
                "owner_id": owner,
                "name": name,
                "template": template,
                "status": "running",
                "port": port,
                "pid": proc.pid,
                "preview_url": f"/localhost/{port}/",
            }

    def stop_app(self, owner_id: str, app_name: str) -> Dict[str, Any]:
        owner, name, _ = self._app_dir(owner_id, app_name)
        key = (owner, name)
        with self._lock:
            mp = self._running.pop(key, None)
            if mp is not None:
                self._terminate_managed_locked(key, mp)
        return {
            "ok": True,
            "app_id": self._app_id(owner, name),
            "owner_id": owner,
            "name": name,
            "status": "stopped",
            "port": None,
            "pid": None,
        }

    def restart_app(self, owner_id: str, app_name: str) -> Dict[str, Any]:
        self.stop_app(owner_id, app_name)
        return self.start_app(owner_id, app_name)

    def get_logs(
        self,
        owner_id: str,
        app_name: str,
        tail: int = 200,
    ) -> Dict[str, Any]:
        owner, name, _ = self._app_dir(owner_id, app_name)
        key = (owner, name)
        n = max(0, int(tail))
        with self._lock:
            self._prune_stale_locked()
            mp = self._running.get(key)
            if mp is not None and mp.is_alive():
                mp.last_activity = time.monotonic()
                return {
                    "ok": True,
                    "app_id": self._app_id(owner, name),
                    "owner_id": owner,
                    "name": name,
                    "status": "running",
                    "port": mp.port,
                    "pid": mp.process.pid,
                    "lines": mp.tail_logs(n),
                }
            archived = self._log_archive.get(key, [])
            return {
                "ok": True,
                "app_id": self._app_id(owner, name),
                "owner_id": owner,
                "name": name,
                "status": "stopped",
                "port": None,
                "pid": None,
                "lines": archived[-n:] if n > 0 else [],
            }

    def is_managed_port(self, port: int) -> bool:
        with self._lock:
            self._prune_stale_locked()
            return any(mp.port == port and mp.is_alive() for mp in self._running.values())

    def stop_all(self) -> None:
        with self._lock:
            items = list(self._running.items())
            self._running.clear()
            for key, mp in items:
                self._terminate_managed_locked(key, mp)
