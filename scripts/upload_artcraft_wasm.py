#!/usr/bin/env python3
"""Upload compiled ArtCraft WASM bundles from wasm_dist/<app>/ to Railway S3 under wasm/<app>/."""

from __future__ import annotations

import mimetypes
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from iot_federated_agent_memory.s3_storage import get_s3_credentials, s3_put_object  # noqa: E402

CTYPE_MAP = {
    ".wasm": "application/wasm",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".webp": "image/webp",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
}


def main() -> int:
    wasm_root = os.path.join(ROOT, "wasm_dist")
    if not os.path.isdir(wasm_root):
        print(f"No wasm_dist directory at {wasm_root}", file=sys.stderr)
        return 1
    creds = get_s3_credentials()
    if not creds:
        print("S3 credentials not configured in environment (run via `railway run python3 scripts/upload_artcraft_wasm.py`).", file=sys.stderr)
        return 1

    uploaded = 0
    failed = 0
    for app_id in sorted(os.listdir(wasm_root)):
        app_dir = os.path.join(wasm_root, app_id)
        if not os.path.isdir(app_dir):
            continue
        index_file = os.path.join(app_dir, "index.html")
        if not os.path.isfile(index_file):
            continue
        app_count = 0
        for dirpath, _dirnames, filenames in os.walk(app_dir):
            for fname in sorted(filenames):
                full_path = os.path.join(dirpath, fname)
                rel = os.path.relpath(full_path, app_dir).replace(os.sep, "/")
                key = f"wasm/{app_id}/{rel}"
                ext = os.path.splitext(fname)[1].lower()
                ctype = CTYPE_MAP.get(ext) or mimetypes.guess_type(fname)[0] or "application/octet-stream"
                try:
                    res = s3_put_object(full_path, key, content_type=ctype, creds=creds)
                    if res:
                        uploaded += 1
                        app_count += 1
                    else:
                        failed += 1
                except Exception as exc:
                    print(f"[FAIL] {key}: {exc}", file=sys.stderr)
                    failed += 1
        print(f"[OK] {app_id}: uploaded {app_count} files")

    print(f"Done: {uploaded} files uploaded, {failed} failed.")
    return 0 if failed == 0 and uploaded > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
