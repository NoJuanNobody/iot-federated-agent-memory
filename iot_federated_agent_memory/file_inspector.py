"""Universal stdlib file inspector, MIME resolver, and lightweight 3D/CAD/office previewer.

Handles every file category inside TinCan's Workstation Viewer & Pages static server:
- Accurate MIME types (.glb, .gltf, .obj, .stl, .ply, .svg, .webp, .woff2, .wasm, .pdf, etc.)
- Archives: .zip, .whl, .jar, .epub, .3mf, .tar, .tar.gz, .tgz, .gz
- Office docs: .docx, .xlsx, .pptx
- Databases: .sqlite, .sqlite3, .db, .space
- 3D meshes -> binary .glb conversion: .obj, .stl (ASCII & binary), .ply (ASCII)
- CAD wireframe extraction: .dxf
- Universal Hex + ASCII dump + magic-byte signature detection for arbitrary binary files
"""

from __future__ import annotations

import base64
import gzip
import hashlib
import io
import json
import mimetypes
import os
import posixpath
import re
import sqlite3
import struct
import tarfile
import tempfile
import xml.etree.ElementTree as ET
import zipfile
import zlib
from typing import Any, Dict, List, Optional, Tuple

from .glb_rigger import pack_glb

_EXTRA_MIMES: Dict[str, str] = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".xhtml": "application/xhtml+xml; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "application/javascript; charset=utf-8",
    ".cjs": "application/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".ipynb": "application/json; charset=utf-8",
    ".map": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".heic": "image/heic",
    ".heif": "image/heif",
    ".exr": "image/x-exr",
    ".ico": "image/x-icon",
    ".bmp": "image/bmp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".wasm": "application/wasm",
    ".pdf": "application/pdf",
    ".glb": "model/gltf-binary",
    ".gltf": "model/gltf+json",
    ".spz": "model/x-spz",
    ".obj": "text/plain; charset=utf-8",
    ".stl": "model/stl",
    ".ply": "text/plain; charset=utf-8",
    ".usdz": "model/vnd.usdz+zip",
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".ogv": "video/ogg",
    ".mkv": "video/x-matroska",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
    ".flac": "audio/flac",
    ".aac": "audio/aac",
    ".opus": "audio/opus",
    ".md": "text/markdown; charset=utf-8",
    ".markdown": "text/markdown; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".tsv": "text/tab-separated-values; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".log": "text/plain; charset=utf-8",
    ".xml": "application/xml; charset=utf-8",
    ".yaml": "text/yaml; charset=utf-8",
    ".yml": "text/yaml; charset=utf-8",
    ".toml": "text/plain; charset=utf-8",
    ".py": "text/x-python; charset=utf-8",
    ".dxf": "application/dxf",
    ".fountain": "text/plain; charset=utf-8",
    ".zip": "application/zip",
    ".tar": "application/x-tar",
    ".gz": "application/gzip",
    ".tgz": "application/gzip",
    ".sqlite": "application/vnd.sqlite3",
    ".db": "application/vnd.sqlite3",
    ".space": "application/vnd.sqlite3",
}

_SIGNATURES: List[Tuple[bytes, str]] = [
    (b"glTF", "glTF 2.0 Binary (.glb)"),
    (b"%PDF-", "PDF Document"),
    (b"\x89PNG\r\n\x1a\n", "PNG Image"),
    (b"\xff\xd8\xff", "JPEG Image"),
    (b"GIF8", "GIF Image"),
    (b"PK\x03\x04", "ZIP / Office OpenXML Archive"),
    (b"\x1f\x8b", "Gzip Compressed Stream"),
    (b"SQLite format 3\x00", "SQLite 3 Database"),
    (b"\x00asm", "WebAssembly Binary (.wasm)"),
    (b"\x7fELF", "ELF Executable / Shared Object"),
    (b"\xcf\xfa\xed\xfe", "Mach-O 64-bit Binary"),
    (b"MZ", "PE / DOS Executable"),
    (b"RIFF", "RIFF Media (WAV / WebP / AVI)"),
    (b"ID3", "MP3 Audio (ID3 Tag)"),
    (b"\x93NUMPY", "NumPy Array (.npy)"),
]


def guess_mime_type(path: str, stored_mime: str = "") -> str:
    """Resolve an accurate MIME type from extension before falling back to stored/stdlib."""
    ext = posixpath.splitext((path or "").strip().lower())[1]
    if ext in _EXTRA_MIMES:
        return _EXTRA_MIMES[ext]
    if stored_mime and stored_mime != "application/octet-stream":
        return stored_mime
    guessed = mimetypes.guess_type(path or "")[0]
    return guessed or "application/octet-stream"


def detect_magic_signature(raw: bytes) -> str:
    """Identify binary header signature if recognized."""
    for sig, label in _SIGNATURES:
        if raw.startswith(sig):
            return label
    if len(raw) > 265 and raw[257:262] == b"ustar":
        return "POSIX Tar Archive"
    return "Raw Binary Stream"


def format_hex_dump(raw: bytes, *, max_bytes: int = 4096) -> str:
    """Return classic offset + 16-byte hex + ASCII inspector text."""
    view = raw[:max_bytes]
    lines: List[str] = []
    for off in range(0, len(view), 16):
        chunk = view[off : off + 16]
        left = " ".join(f"{b:02x}" for b in chunk[:8])
        right = " ".join(f"{b:02x}" for b in chunk[8:])
        hex_col = f"{left:<23}  {right:<23}"
        ascii_col = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{off:08x}  {hex_col}  |{ascii_col}|")
    if len(raw) > max_bytes:
        lines.append(f"... ({len(raw) - max_bytes:,} more bytes; download file for full binary)")
    return "\n".join(lines)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _col_letters_to_idx(ref: str) -> int:
    idx = 0
    for ch in ref:
        if "A" <= ch <= "Z":
            idx = idx * 26 + (ord(ch) - ord("A") + 1)
        elif ch.isdigit():
            break
    return max(0, idx - 1)


def _inspect_office_zip(zf: zipfile.ZipFile, ext: str) -> Optional[Dict[str, Any]]:
    names = set(zf.namelist())
    if ext == ".docx" or "word/document.xml" in names:
        xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
        paragraphs: List[str] = []
        for p in root.iter():
            if _strip_ns(p.tag) == "p":
                txt = "".join(el.text or "" for el in p.iter() if _strip_ns(el.tag) == "t").strip()
                if txt:
                    paragraphs.append(txt)
        return {"kind": "docx", "paragraphs": paragraphs[:400], "total_paragraphs": len(paragraphs)}

    if ext == ".xlsx" or "xl/workbook.xml" in names:
        shared: List[str] = []
        if "xl/sharedStrings.xml" in names:
            sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sroot:
                if _strip_ns(si.tag) == "si":
                    shared.append("".join(t.text or "" for t in si.iter() if _strip_ns(t.tag) == "t"))
        sheet_names: List[str] = []
        if "xl/workbook.xml" in names:
            wroot = ET.fromstring(zf.read("xl/workbook.xml"))
            for sh in wroot.iter():
                if _strip_ns(sh.tag) == "sheet" and sh.attrib.get("name"):
                    sheet_names.append(sh.attrib["name"])
        sheet_paths = sorted(n for n in names if re.match(r"^xl/worksheets/sheet\d+\.xml$", n))
        sheets: List[Dict[str, Any]] = []
        for idx, spath in enumerate(sheet_paths[:10]):
            sroot = ET.fromstring(zf.read(spath))
            rows: List[List[str]] = []
            for row_el in sroot.iter():
                if _strip_ns(row_el.tag) != "row":
                    continue
                row_vals: Dict[int, str] = {}
                max_col = -1
                for c in row_el:
                    if _strip_ns(c.tag) != "c":
                        continue
                    col_idx = _col_letters_to_idx(c.attrib.get("r", "A1"))
                    ctype = c.attrib.get("t", "")
                    val_txt = ""
                    v_el = next((ch for ch in c if _strip_ns(ch.tag) == "v"), None)
                    is_el = next((ch for ch in c if _strip_ns(ch.tag) == "is"), None)
                    if is_el is not None:
                        val_txt = "".join(t.text or "" for t in is_el.iter() if _strip_ns(t.tag) == "t")
                    elif v_el is not None and v_el.text is not None:
                        if ctype == "s":
                            try:
                                val_txt = shared[int(v_el.text)]
                            except Exception:
                                val_txt = v_el.text
                        elif ctype == "b":
                            val_txt = "TRUE" if v_el.text == "1" else "FALSE"
                        else:
                            val_txt = v_el.text
                    row_vals[col_idx] = val_txt
                    max_col = max(max_col, col_idx)
                if max_col >= 0:
                    rows.append([row_vals.get(ci, "") for ci in range(min(max_col + 1, 40))])
                if len(rows) >= 200:
                    break
            sname = sheet_names[idx] if idx < len(sheet_names) else os.path.basename(spath)
            sheets.append({"name": sname, "rows": rows})
        return {"kind": "xlsx", "sheets": sheets}

    if ext == ".pptx" or any(re.match(r"^ppt/slides/slide\d+\.xml$", n) for n in names):
        slide_paths = sorted(
            (n for n in names if re.match(r"^ppt/slides/slide\d+\.xml$", n)),
            key=lambda p: int(re.search(r"(\d+)\.xml$", p).group(1)),  # type: ignore[union-attr]
        )
        slides: List[Dict[str, Any]] = []
        for spath in slide_paths[:60]:
            m = re.search(r"(\d+)\.xml$", spath)
            snum = int(m.group(1)) if m else len(slides) + 1
            sroot = ET.fromstring(zf.read(spath))
            texts: List[str] = []
            for p in sroot.iter():
                if _strip_ns(p.tag) == "p":
                    line = "".join(t.text or "" for t in p.iter() if _strip_ns(t.tag) == "t").strip()
                    if line:
                        texts.append(line)
            slides.append({"slide": snum, "texts": texts})
        return {"kind": "pptx", "slides": slides}

    if ext == ".odt" or "content.xml" in names:
        root = ET.fromstring(zf.read("content.xml"))
        paras = [
            "".join(el.itertext()).strip()
            for el in root.iter()
            if _strip_ns(el.tag) in ("p", "h")
        ]
        paras = [p for p in paras if p]
        return {"kind": "docx", "paragraphs": paras[:400], "total_paragraphs": len(paras)}

    return None


def _inspect_sqlite(raw: bytes) -> Dict[str, Any]:
    with tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False) as tf:
        tf.write(raw)
        tmp_path = tf.name
    try:
        conn = sqlite3.connect(f"file:{tmp_path}?mode=ro", uri=True)
        cur = conn.execute(
            "SELECT name, type, sql FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )
        tables: List[Dict[str, Any]] = []
        for tname, ttype, tsql in cur.fetchall()[:40]:
            qname = '"' + tname.replace('"', '""') + '"'
            try:
                cnt = int(conn.execute(f"SELECT COUNT(*) FROM {qname}").fetchone()[0])
            except Exception:
                cnt = 0
            try:
                rows_cur = conn.execute(f"SELECT * FROM {qname} LIMIT 25")
                cols = [d[0] for d in (rows_cur.description or [])]
                sample = [
                    [
                        (f"<{len(v)} bytes>" if isinstance(v, (bytes, bytearray)) else v)
                        for v in row
                    ]
                    for row in rows_cur.fetchall()
                ]
            except Exception:
                cols, sample = [], []
            tables.append({
                "name": tname,
                "type": ttype,
                "row_count": cnt,
                "columns": cols,
                "rows": sample,
                "sql": tsql or "",
            })
        conn.close()
        return {"kind": "sqlite", "tables": tables}
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def mesh_bytes_to_glb(raw: bytes, ext: str) -> bytes:
    """Convert .obj, .stl (binary or ASCII), or ASCII .ply into a valid binary .glb for model-viewer."""
    norm_ext = ("." + ext.lstrip(".")).lower()
    positions: List[Tuple[float, float, float]] = []
    normals: List[Tuple[float, float, float]] = []
    indices: List[int] = []

    if norm_ext == ".obj":
        txt = raw.decode("utf-8", errors="replace")
        raw_verts: List[Tuple[float, float, float]] = []
        for line in txt.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if parts[0] == "v" and len(parts) >= 4:
                raw_verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif parts[0] == "f" and len(parts) >= 4:
                f_idx: List[int] = []
                for tok in parts[1:]:
                    v_str = tok.split("/")[0]
                    vi = int(v_str)
                    vi = (len(raw_verts) + vi) if vi < 0 else (vi - 1)
                    if 0 <= vi < len(raw_verts):
                        f_idx.append(vi)
                for k in range(1, len(f_idx) - 1):
                    positions.extend([raw_verts[f_idx[0]], raw_verts[f_idx[k]], raw_verts[f_idx[k + 1]]])
        if not positions and raw_verts:
            positions = raw_verts

    elif norm_ext == ".stl":
        is_ascii = raw.lstrip().lower().startswith(b"solid") and b"facet" in raw[:4096].lower()
        if not is_ascii and len(raw) >= 84:
            tri_count = struct.unpack_from("<I", raw, 80)[0]
            if 84 + tri_count * 50 <= len(raw):
                off = 84
                for _ in range(min(tri_count, 250000)):
                    nx, ny, nz = struct.unpack_from("<3f", raw, off)
                    v1 = struct.unpack_from("<3f", raw, off + 12)
                    v2 = struct.unpack_from("<3f", raw, off + 24)
                    v3 = struct.unpack_from("<3f", raw, off + 36)
                    positions.extend([v1, v2, v3])
                    normals.extend([(nx, ny, nz)] * 3)
                    off += 50
            else:
                is_ascii = True
        if is_ascii:
            txt = raw.decode("utf-8", errors="replace")
            cur_n = (0.0, 1.0, 0.0)
            tri: List[Tuple[float, float, float]] = []
            for line in txt.splitlines():
                p = line.strip().split()
                if len(p) >= 5 and p[0].lower() == "facet" and p[1].lower() == "normal":
                    cur_n = (float(p[2]), float(p[3]), float(p[4]))
                elif len(p) >= 4 and p[0].lower() == "vertex":
                    tri.append((float(p[1]), float(p[2]), float(p[3])))
                    if len(tri) == 3:
                        positions.extend(tri)
                        normals.extend([cur_n] * 3)
                        tri = []

    elif norm_ext == ".ply":
        head_end = raw.find(b"end_header")
        if head_end < 0:
            raise ValueError("Invalid PLY header")
        header = raw[:head_end].decode("ascii", errors="replace")
        if "ascii" not in header.lower():
            raise ValueError("Only ASCII .ply conversion is supported inline; hex preview available.")
        nl = raw.find(b"\n", head_end)
        body_lines = raw[nl + 1 :].decode("utf-8", errors="replace").splitlines()
        n_verts = 0
        n_faces = 0
        for hline in header.splitlines():
            hp = hline.strip().split()
            if len(hp) >= 3 and hp[0] == "element":
                if hp[1] == "vertex":
                    n_verts = int(hp[2])
                elif hp[1] == "face":
                    n_faces = int(hp[2])
        raw_verts = []
        idx_cursor = 0
        for line in body_lines:
            if len(raw_verts) >= n_verts:
                break
            p = line.strip().split()
            if len(p) >= 3:
                raw_verts.append((float(p[0]), float(p[1]), float(p[2])))
            idx_cursor += 1
        for line in body_lines[idx_cursor : idx_cursor + n_faces]:
            p = line.strip().split()
            if not p:
                continue
            cnt = int(p[0])
            f_idx = [int(x) for x in p[1 : 1 + cnt] if 0 <= int(x) < len(raw_verts)]
            for k in range(1, len(f_idx) - 1):
                positions.extend([raw_verts[f_idx[0]], raw_verts[f_idx[k]], raw_verts[f_idx[k + 1]]])
    else:
        raise ValueError(f"Unsupported 3D conversion extension: {norm_ext}")

    if not positions:
        raise ValueError(f"No triangles or vertices found in {norm_ext} mesh.")

    if len(normals) != len(positions):
        normals = []
        for i in range(0, len(positions) - 2, 3):
            a, b, c = positions[i], positions[i + 1], positions[i + 2]
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            mag = (nx * nx + ny * ny + nz * nz) ** 0.5 or 1.0
            n = (nx / mag, ny / mag, nz / mag)
            normals.extend([n, n, n])
        while len(normals) < len(positions):
            normals.append((0.0, 1.0, 0.0))

    indices = list(range(len(positions)))
    pos_b = b"".join(struct.pack("<3f", *p) for p in positions)
    nrm_b = b"".join(struct.pack("<3f", *n) for n in normals)
    idx_b = b"".join(struct.pack("<I", i) for i in indices)

    xs = [p[0] for p in positions]
    ys = [p[1] for p in positions]
    zs = [p[2] for p in positions]
    blob = bytearray(pos_b)
    nrm_off = len(blob)
    blob.extend(nrm_b)
    idx_off = len(blob)
    blob.extend(idx_b)

    gltf: Dict[str, Any] = {
        "asset": {"version": "2.0", "generator": "tincan-mesh-converter"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "ConvertedMesh", "mesh": 0}],
        "meshes": [
            {
                "primitives": [
                    {
                        "attributes": {"POSITION": 0, "NORMAL": 1},
                        "indices": 2,
                        "material": 0,
                    }
                ]
            }
        ],
        "materials": [
            {
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.85, 0.88, 0.90, 1.0],
                    "metallicFactor": 0.1,
                    "roughnessFactor": 0.55,
                }
            }
        ],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_b), "target": 34962},
            {"buffer": 0, "byteOffset": nrm_off, "byteLength": len(nrm_b), "target": 34962},
            {"buffer": 0, "byteOffset": idx_off, "byteLength": len(idx_b), "target": 34963},
        ],
        "accessors": [
            {
                "bufferView": 0, "componentType": 5126, "count": len(positions), "type": "VEC3",
                "min": [min(xs), min(ys), min(zs)], "max": [max(xs), max(ys), max(zs)],
            },
            {"bufferView": 1, "componentType": 5126, "count": len(normals), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5125, "count": len(indices), "type": "SCALAR"},
        ],
    }
    return pack_glb(gltf, bytes(blob))


def _inspect_dxf(raw: bytes) -> Dict[str, Any]:
    lines = raw.decode("utf-8", errors="replace").splitlines()
    pairs: List[Tuple[str, str]] = []
    for i in range(0, len(lines) - 1, 2):
        pairs.append((lines[i].strip(), lines[i + 1].strip()))
    segments: List[Tuple[float, float, float, float]] = []
    circles: List[Tuple[float, float, float]] = []

    i = 0
    while i < len(pairs):
        code, val = pairs[i]
        if code == "0" and val in ("LINE", "CIRCLE"):
            props: Dict[str, float] = {}
            j = i + 1
            while j < len(pairs) and pairs[j][0] != "0":
                c, v = pairs[j]
                if c in ("10", "20", "11", "21", "40"):
                    try:
                        props[c] = float(v)
                    except ValueError:
                        pass
                j += 1
            if val == "LINE" and all(k in props for k in ("10", "20", "11", "21")):
                segments.append((props["10"], props["20"], props["11"], props["21"]))
            elif val == "CIRCLE" and all(k in props for k in ("10", "20", "40")):
                circles.append((props["10"], props["20"], props["40"]))
            i = j
            continue
        i += 1

    xs = [x for s in segments for x in (s[0], s[2])] + [x for cx, _, r in circles for x in (cx - r, cx + r)]
    ys = [y for s in segments for y in (s[1], s[3])] + [y for _, cy, r in circles for y in (cy - r, cy + r)]
    bounds = [min(xs), min(ys), max(xs), max(ys)] if xs and ys else [0.0, 0.0, 100.0, 100.0]
    return {
        "kind": "dxf",
        "segments": segments[:1500],
        "circles": circles[:500],
        "segment_count": len(segments),
        "circle_count": len(circles),
        "bounds": bounds,
    }


def _probe_png_dim(raw: bytes) -> Optional[Dict[str, Any]]:
    """Pure-Python PNG IHDR (+ tRNS/acTL) header reader."""
    if len(raw) < 29 or raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
        return None
    width, height = struct.unpack_from(">II", raw, 16)
    if width <= 0 or height <= 0:
        return None
    color_type = raw[25]
    has_alpha = color_type in (4, 6)
    is_animated = False
    frame_count = 1
    pos = 8
    limit = min(len(raw), 131072)
    chunks_seen = 0
    while pos + 12 <= limit and chunks_seen < 64:
        chunk_len = struct.unpack_from(">I", raw, pos)[0]
        chunk_type = raw[pos + 4 : pos + 8]
        data_start = pos + 8
        if chunk_type == b"tRNS":
            has_alpha = True
        elif chunk_type == b"acTL" and chunk_len >= 8 and data_start + 4 <= len(raw):
            is_animated = True
            frame_count = max(1, struct.unpack_from(">I", raw, data_start)[0])
        elif chunk_type in (b"IDAT", b"IEND"):
            break
        next_pos = pos + 12 + chunk_len
        if next_pos <= pos:
            break
        pos = next_pos
        chunks_seen += 1
    return {
        "width": width,
        "height": height,
        "has_alpha": has_alpha,
        "is_animated": is_animated,
        "frame_count": frame_count,
    }


def _probe_jpeg_dim(raw: bytes) -> Optional[Dict[str, Any]]:
    """Pure-Python JPEG SOF + EXIF TIFF Orientation (0x0112) header reader."""
    if len(raw) < 4 or raw[:2] != b"\xff\xd8":
        return None
    width: Optional[int] = None
    height: Optional[int] = None
    exif_orientation = 1
    pos = 2
    n = len(raw)
    sof_markers = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}

    while pos < n:
        while pos < n and raw[pos] != 0xFF:
            pos += 1
        while pos < n and raw[pos] == 0xFF:
            pos += 1
        if pos >= n:
            break
        marker = raw[pos]
        pos += 1
        if marker == 0xD9 or marker == 0xDA:
            break
        if marker in (0x00, 0x01, 0xD8) or (0xD0 <= marker <= 0xD7):
            continue
        if pos + 2 > n:
            break
        seg_len = struct.unpack_from(">H", raw, pos)[0]
        if seg_len < 2:
            break
        seg_data = pos + 2
        seg_end = min(n, pos + seg_len)

        if marker == 0xE1 and seg_data + 14 <= seg_end and raw[seg_data : seg_data + 6] == b"Exif\x00\x00":
            tiff_start = seg_data + 6
            bo = raw[tiff_start : tiff_start + 2]
            endian = "<" if bo == b"II" else (">" if bo == b"MM" else "")
            if endian and tiff_start + 8 <= seg_end:
                magic = struct.unpack_from(endian + "H", raw, tiff_start + 2)[0]
                if magic == 42:
                    ifd0_off = struct.unpack_from(endian + "I", raw, tiff_start + 4)[0]
                    ifd_pos = tiff_start + ifd0_off
                    if ifd_pos + 2 <= seg_end:
                        entry_count = struct.unpack_from(endian + "H", raw, ifd_pos)[0]
                        for idx in range(min(entry_count, 128)):
                            ep = ifd_pos + 2 + idx * 12
                            if ep + 12 > seg_end:
                                break
                            tag, ftype, cnt = struct.unpack_from(endian + "HHI", raw, ep)
                            if tag == 0x0112:
                                val = (
                                    struct.unpack_from(endian + "H", raw, ep + 8)[0]
                                    if ftype == 3 and cnt == 1
                                    else struct.unpack_from(endian + "I", raw, ep + 8)[0]
                                )
                                if 1 <= val <= 8:
                                    exif_orientation = val
                                break

        if marker in sof_markers and seg_data + 5 <= seg_end:
            h, w = struct.unpack_from(">HH", raw, seg_data + 1)
            if w > 0 and h > 0:
                width, height = w, h

        pos += seg_len

    if width is None or height is None:
        return None
    if exif_orientation in (5, 6, 7, 8):
        width, height = height, width
    return {
        "width": width,
        "height": height,
        "exif_orientation": exif_orientation,
        "has_alpha": False,
        "is_animated": False,
        "frame_count": 1,
    }


def _probe_webp_dim(raw: bytes) -> Optional[Dict[str, Any]]:
    """Pure-Python WebP (VP8 / VP8L / VP8X) header reader."""
    if len(raw) < 20 or raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
        return None
    chunk = raw[12:16]
    has_alpha = False
    is_animated = False
    frame_count = 1
    width: Optional[int] = None
    height: Optional[int] = None

    if chunk == b"VP8 " and len(raw) >= 30:
        if (raw[20] & 0x01) == 0 and raw[23:26] == b"\x9d\x01\x2a":
            w_raw, h_raw = struct.unpack_from("<HH", raw, 26)
            width = w_raw & 0x3FFF
            height = h_raw & 0x3FFF
    elif chunk == b"VP8L" and len(raw) >= 25:
        if raw[20] == 0x2F:
            bits = struct.unpack_from("<I", raw, 21)[0]
            width = (bits & 0x3FFF) + 1
            height = ((bits >> 14) & 0x3FFF) + 1
            has_alpha = bool((bits >> 28) & 1)
    elif chunk == b"VP8X" and len(raw) >= 30:
        flags = raw[20]
        has_alpha = bool(flags & 0x10)
        is_animated = bool(flags & 0x02)
        width = 1 + (raw[24] | (raw[25] << 8) | (raw[26] << 16))
        height = 1 + (raw[27] | (raw[28] << 8) | (raw[29] << 16))
        if is_animated:
            anmf_count = 0
            pos = 12
            n = len(raw)
            while pos + 8 <= n:
                cid = raw[pos : pos + 4]
                csz = struct.unpack_from("<I", raw, pos + 4)[0]
                if cid == b"ANMF":
                    anmf_count += 1
                step = 8 + csz + (csz & 1)
                if step < 8:
                    break
                pos += step
            frame_count = max(1, anmf_count)

    if not width or not height:
        return None
    return {
        "width": width,
        "height": height,
        "has_alpha": has_alpha,
        "is_animated": is_animated,
        "frame_count": frame_count,
    }


def _probe_gif_dim(raw: bytes) -> Optional[Dict[str, Any]]:
    """Pure-Python GIF87a/GIF89a dimensions & animation frame counter."""
    if len(raw) < 13 or raw[:6] not in (b"GIF87a", b"GIF89a"):
        return None
    width, height = struct.unpack_from("<HH", raw, 6)
    if width <= 0 or height <= 0:
        return None
    packed = raw[10]
    pos = 13
    if packed & 0x80:
        gct_size = 3 * (1 << ((packed & 0x07) + 1))
        pos += gct_size

    frame_count = 0
    has_alpha = False
    n = len(raw)
    while pos < n:
        intro = raw[pos]
        pos += 1
        if intro == 0x3B:  # Trailer
            break
        if intro == 0x21:  # Extension
            if pos >= n:
                break
            label = raw[pos]
            pos += 1
            if label == 0xF9 and pos + 2 <= n:
                blk_sz = raw[pos]
                if blk_sz >= 1 and pos + 1 < n and (raw[pos + 1] & 0x01):
                    has_alpha = True
            while pos < n:
                blk_sz = raw[pos]
                pos += 1
                if blk_sz == 0:
                    break
                pos += blk_sz
        elif intro == 0x2C:  # Image Descriptor
            if pos + 9 > n:
                break
            frame_count += 1
            lct_packed = raw[pos + 8]
            pos += 9
            if lct_packed & 0x80:
                pos += 3 * (1 << ((lct_packed & 0x07) + 1))
            if pos >= n:
                break
            pos += 1  # LZW min code size
            while pos < n:
                blk_sz = raw[pos]
                pos += 1
                if blk_sz == 0:
                    break
                pos += blk_sz
        else:
            break

    frame_count = max(1, frame_count)
    return {
        "width": width,
        "height": height,
        "has_alpha": has_alpha,
        "is_animated": frame_count > 1,
        "frame_count": frame_count,
    }


def _parse_svg_length(val: Optional[str]) -> Optional[float]:
    if not val:
        return None
    m = re.match(r"^\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*([a-zA-Z%]*)\s*$", str(val))
    if not m:
        return None
    num = float(m.group(1))
    unit = (m.group(2) or "px").lower()
    if num <= 0 or unit == "%":
        return None
    factors = {
        "px": 1.0,
        "pt": 96.0 / 72.0,
        "pc": 16.0,
        "in": 96.0,
        "cm": 96.0 / 2.54,
        "mm": 96.0 / 25.4,
    }
    return num * factors.get(unit, 1.0)


def _probe_svg_dim(raw: bytes) -> Optional[Dict[str, Any]]:
    """Pure-Python SVG width/height/viewBox header reader."""
    if not raw:
        return None
    text = raw[:262144].decode("utf-8", errors="replace")
    if "<svg" not in text.lower():
        return None
    w_attr: Optional[str] = None
    h_attr: Optional[str] = None
    vb_attr: Optional[str] = None

    if "<!ENTITY" not in text.upper():
        try:
            root = ET.fromstring(text)
            if _strip_ns(root.tag).lower() == "svg":
                w_attr = root.attrib.get("width")
                h_attr = root.attrib.get("height")
                vb_attr = root.attrib.get("viewBox") or root.attrib.get("viewbox")
        except Exception:
            pass

    if w_attr is None and h_attr is None and vb_attr is None:
        m_tag = re.search(r"<svg\b([^>]*)>", text, re.IGNORECASE | re.DOTALL)
        if not m_tag:
            return None
        attrs = m_tag.group(1)
        mw = re.search(r'\bwidth\s*=\s*["\']([^"\']+)["\']', attrs, re.IGNORECASE)
        mh = re.search(r'\bheight\s*=\s*["\']([^"\']+)["\']', attrs, re.IGNORECASE)
        mv = re.search(r'\bviewBox\s*=\s*["\']([^"\']+)["\']', attrs, re.IGNORECASE)
        w_attr = mw.group(1) if mw else None
        h_attr = mh.group(1) if mh else None
        vb_attr = mv.group(1) if mv else None

    vb_vals: Optional[List[float]] = None
    if vb_attr:
        parts = [p for p in re.split(r"[\s,]+", vb_attr.strip()) if p]
        if len(parts) == 4:
            try:
                vb_vals = [float(x) for x in parts]
            except ValueError:
                vb_vals = None

    w_px = _parse_svg_length(w_attr)
    h_px = _parse_svg_length(h_attr)
    if vb_vals and vb_vals[2] > 0 and vb_vals[3] > 0:
        if w_px is None and h_px is None:
            w_px, h_px = vb_vals[2], vb_vals[3]
        elif w_px is not None and h_px is None:
            h_px = w_px * (vb_vals[3] / vb_vals[2])
        elif h_px is not None and w_px is None:
            w_px = h_px * (vb_vals[2] / vb_vals[3])

    if w_px is None and h_px is None and vb_vals is None:
        return None
    return {
        "width": max(1, int(round(w_px))) if w_px else None,
        "height": max(1, int(round(h_px))) if h_px else None,
        "viewBox": vb_vals,
        "has_alpha": True,
        "is_animated": False,
        "frame_count": 1,
    }


def _probe_wav_meta(raw: bytes) -> Optional[Dict[str, Any]]:
    """Pure-Python RIFF/WAVE metadata + 128-bucket normalized waveform peaks."""
    if len(raw) < 12 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        return None
    sample_rate: Optional[int] = None
    channels: Optional[int] = None
    bits_per_sample: Optional[int] = None
    audio_format: Optional[int] = None
    byte_rate: Optional[int] = None
    block_align: Optional[int] = None
    data_offset: Optional[int] = None
    data_size = 0

    pos = 12
    n = len(raw)
    while pos + 8 <= n:
        cid = raw[pos : pos + 4]
        csz = struct.unpack_from("<I", raw, pos + 4)[0]
        body = pos + 8
        if cid == b"fmt " and csz >= 16 and body + 16 <= n:
            audio_format, channels, sample_rate, byte_rate, block_align, bits_per_sample = struct.unpack_from(
                "<HHIIHH", raw, body
            )
        elif cid == b"data":
            data_offset = body
            data_size = min(csz, max(0, n - body))
            break
        step = 8 + csz + (csz & 1)
        if step < 8:
            break
        pos += step

    if not sample_rate or not channels:
        return None

    bytes_per_sample = (bits_per_sample or 0) // 8
    frame_bytes = (block_align or (channels * bytes_per_sample)) if (block_align or bytes_per_sample) else 0
    total_frames = (data_size // frame_bytes) if (frame_bytes > 0 and data_size > 0) else 0
    if total_frames > 0 and sample_rate > 0:
        duration_sec = round(total_frames / float(sample_rate), 4)
    elif byte_rate and byte_rate > 0 and data_size > 0:
        duration_sec = round(data_size / float(byte_rate), 4)
    else:
        duration_sec = 0.0

    buckets = 128
    peaks = [0.0] * buckets
    if data_offset is not None and total_frames > 0 and bytes_per_sample in (1, 2, 3, 4) and audio_format in (1, 3):
        for b_idx in range(buckets):
            f_start = (b_idx * total_frames) // buckets
            f_end = ((b_idx + 1) * total_frames) // buckets
            if f_end <= f_start:
                f_end = min(total_frames, f_start + 1)
            span = f_end - f_start
            step = max(1, span // 128)
            peak = 0.0
            for fi in range(f_start, f_end, step):
                foff = data_offset + fi * frame_bytes
                for ch in range(channels):
                    soff = foff + ch * bytes_per_sample
                    if soff + bytes_per_sample > n:
                        break
                    val = 0.0
                    if audio_format == 1:
                        if bytes_per_sample == 1:
                            val = abs(raw[soff] - 128) / 128.0
                        elif bytes_per_sample == 2:
                            val = abs(struct.unpack_from("<h", raw, soff)[0]) / 32768.0
                        elif bytes_per_sample == 3:
                            b0, b1, b2 = raw[soff], raw[soff + 1], raw[soff + 2]
                            s24 = b0 | (b1 << 8) | (b2 << 16)
                            if s24 & 0x800000:
                                s24 -= 0x1000000
                            val = abs(s24) / 8388608.0
                        elif bytes_per_sample == 4:
                            val = abs(struct.unpack_from("<i", raw, soff)[0]) / 2147483648.0
                    elif audio_format == 3 and bytes_per_sample == 4:
                        val = abs(struct.unpack_from("<f", raw, soff)[0])
                    if val > peak:
                        peak = val
            peaks[b_idx] = round(min(1.0, max(0.0, peak)), 4)

    return {
        "sample_rate": sample_rate,
        "channels": channels,
        "bits_per_sample": bits_per_sample,
        "audio_format": audio_format,
        "duration_sec": duration_sec,
        "audio_codec": "pcm_f32le" if audio_format == 3 else "pcm",
        "waveform_peaks": peaks,
    }


def _iter_mp4_boxes(raw: bytes, start: int, end: int):
    pos = start
    while pos + 8 <= end:
        size = struct.unpack_from(">I", raw, pos)[0]
        box_type = raw[pos + 4 : pos + 8]
        hdr_len = 8
        if size == 1:
            if pos + 16 > end:
                break
            size = struct.unpack_from(">Q", raw, pos + 8)[0]
            hdr_len = 16
        elif size == 0:
            size = end - pos
        if size < hdr_len:
            break
        box_end = min(end, pos + size)
        yield box_type, pos + hdr_len, box_end
        if box_end <= pos:
            break
        pos = box_end


def _probe_mp4_meta(raw: bytes) -> Optional[Dict[str, Any]]:
    """Pure-Python ISO BMFF (MP4/MOV/M4A) mvhd/tkhd/stsd header reader."""
    if len(raw) < 12:
        return None
    has_ftyp = raw[4:8] == b"ftyp"
    found_moov = False
    duration_sec: Optional[float] = None
    timescale: Optional[int] = None
    width: Optional[int] = None
    height: Optional[int] = None
    video_codec: Optional[str] = None
    audio_codec: Optional[str] = None
    codec_hints: List[str] = []

    video_map = {
        b"avc1": "h264",
        b"avc3": "h264",
        b"hev1": "hevc",
        b"hvc1": "hevc",
        b"vp08": "vp8",
        b"vp09": "vp9",
        b"av01": "av1",
        b"mp4v": "mp4v",
    }
    audio_map = {
        b"mp4a": "aac",
        b"Opus": "opus",
        b"fLaC": "flac",
        b"ac-3": "ac3",
        b"ec-3": "eac3",
        b"alac": "alac",
    }

    def _walk(start: int, end: int, depth: int = 0) -> None:
        nonlocal found_moov, duration_sec, timescale, width, height, video_codec, audio_codec
        if depth > 8:
            return
        for btype, bstart, bend in _iter_mp4_boxes(raw, start, end):
            if btype == b"moov":
                found_moov = True
                _walk(bstart, bend, depth + 1)
            elif btype in (b"trak", b"mdia", b"minf", b"stbl"):
                _walk(bstart, bend, depth + 1)
            elif btype == b"mvhd" and bstart + 4 <= bend:
                ver = raw[bstart]
                if ver == 0 and bstart + 20 <= bend:
                    ts, dur = struct.unpack_from(">II", raw, bstart + 12)
                    if ts > 0:
                        timescale = ts
                        duration_sec = round(dur / float(ts), 4)
                elif ver == 1 and bstart + 32 <= bend:
                    ts, dur = struct.unpack_from(">IQ", raw, bstart + 20)
                    if ts > 0:
                        timescale = ts
                        duration_sec = round(dur / float(ts), 4)
            elif btype == b"tkhd" and bstart + 4 <= bend:
                ver = raw[bstart]
                mat_off = bstart + (40 if ver == 0 else 52)
                dim_off = bstart + (76 if ver == 0 else 88)
                if dim_off + 8 <= bend:
                    w_fp, h_fp = struct.unpack_from(">II", raw, dim_off)
                    w = int(round(w_fp / 65536.0))
                    h = int(round(h_fp / 65536.0))
                    if w > 0 and h > 0 and width is None:
                        a, b, _, c, d = struct.unpack_from(">5i", raw, mat_off)
                        if a == 0 and d == 0 and b != 0 and c != 0:
                            w, h = h, w
                        width, height = w, h
            elif btype == b"stsd" and bstart + 8 <= bend:
                entry_count = struct.unpack_from(">I", raw, bstart + 4)[0]
                ep = bstart + 8
                for _ in range(min(entry_count, 16)):
                    if ep + 8 > bend:
                        break
                    esz = struct.unpack_from(">I", raw, ep)[0]
                    efourcc = raw[ep + 4 : ep + 8]
                    if esz < 8:
                        break
                    tag = efourcc.decode("ascii", errors="replace").strip()
                    if tag and tag not in codec_hints:
                        codec_hints.append(tag)
                    if efourcc in video_map and video_codec is None:
                        video_codec = video_map[efourcc]
                    if efourcc in audio_map and audio_codec is None:
                        audio_codec = audio_map[efourcc]
                    ep += esz

    _walk(0, len(raw))
    if not (has_ftyp or found_moov):
        return None
    return {
        "duration_sec": duration_sec,
        "timescale": timescale,
        "width": width,
        "height": height,
        "video_codec": video_codec,
        "audio_codec": audio_codec,
        "codec_hints": codec_hints,
    }


def _probe_glb_summary(raw: bytes) -> Optional[Dict[str, Any]]:
    """Pure-Python binary glTF 2.0 (.glb) JSON/BIN summary reader."""
    if len(raw) < 20 or raw[:4] != b"glTF":
        return None
    version, total_len = struct.unpack_from("<II", raw, 4)
    if version != 2:
        return None
    limit = min(len(raw), total_len)
    off = 12
    gltf: Optional[Dict[str, Any]] = None
    bin_chunk = b""
    while off + 8 <= limit:
        clen, ctype = struct.unpack_from("<II", raw, off)
        off += 8
        cdata = raw[off : off + clen]
        off += clen
        if ctype == 0x4E4F534A:
            try:
                gltf = json.loads(cdata.decode("utf-8").rstrip("\x00 "))
            except Exception:
                return None
        elif ctype == 0x004E4942:
            bin_chunk = cdata
    if not isinstance(gltf, dict):
        return None

    meshes = gltf.get("meshes") or []
    accessors = gltf.get("accessors") or []
    buffer_views = gltf.get("bufferViews") or []
    images = gltf.get("images") or []
    skins = gltf.get("skins") or []
    ext_used = set(gltf.get("extensionsUsed") or []) | set(gltf.get("extensionsRequired") or [])
    draco_compressed = "KHR_draco_mesh_compression" in ext_used

    primitive_count = 0
    vertex_count = 0
    seen_pos: set = set()
    bmin = [float("inf"), float("inf"), float("inf")]
    bmax = [float("-inf"), float("-inf"), float("-inf")]
    has_bounds = False

    for mesh in meshes:
        if not isinstance(mesh, dict):
            continue
        for prim in mesh.get("primitives") or []:
            if not isinstance(prim, dict):
                continue
            primitive_count += 1
            if "KHR_draco_mesh_compression" in (prim.get("extensions") or {}):
                draco_compressed = True
            attrs = prim.get("attributes") or {}
            pos_idx = attrs.get("POSITION")
            if isinstance(pos_idx, int) and 0 <= pos_idx < len(accessors) and pos_idx not in seen_pos:
                seen_pos.add(pos_idx)
                acc = accessors[pos_idx]
                vertex_count += int(acc.get("count") or 0)
                amin = acc.get("min")
                amax = acc.get("max")
                if isinstance(amin, list) and len(amin) == 3 and isinstance(amax, list) and len(amax) == 3:
                    has_bounds = True
                    for k in range(3):
                        bmin[k] = min(bmin[k], float(amin[k]))
                        bmax[k] = max(bmax[k], float(amax[k]))
                elif acc.get("componentType") == 5126 and acc.get("type") == "VEC3" and bin_chunk:
                    bv_idx = acc.get("bufferView")
                    if isinstance(bv_idx, int) and 0 <= bv_idx < len(buffer_views):
                        bv = buffer_views[bv_idx]
                        stride = int(bv.get("byteStride") or 12)
                        base = int(bv.get("byteOffset", 0)) + int(acc.get("byteOffset", 0))
                        cnt = int(acc.get("count") or 0)
                        for vi in range(cnt):
                            voff = base + vi * stride
                            if voff + 12 > len(bin_chunk):
                                break
                            x, y, z = struct.unpack_from("<fff", bin_chunk, voff)
                            has_bounds = True
                            bmin[0] = min(bmin[0], x); bmin[1] = min(bmin[1], y); bmin[2] = min(bmin[2], z)
                            bmax[0] = max(bmax[0], x); bmax[1] = max(bmax[1], y); bmax[2] = max(bmax[2], z)

    max_tex: Optional[int] = None
    for img in images:
        if not isinstance(img, dict):
            continue
        img_bytes = b""
        bv_idx = img.get("bufferView")
        if isinstance(bv_idx, int) and 0 <= bv_idx < len(buffer_views) and bin_chunk:
            bv = buffer_views[bv_idx]
            boff = int(bv.get("byteOffset", 0))
            blen = int(bv.get("byteLength", 0))
            img_bytes = bin_chunk[boff : boff + blen]
        elif isinstance(img.get("uri"), str) and img["uri"].startswith("data:") and ";base64," in img["uri"]:
            try:
                img_bytes = base64.b64decode(img["uri"].split(";base64,", 1)[1])
            except Exception:
                img_bytes = b""
        if img_bytes:
            dim = _probe_png_dim(img_bytes) or _probe_jpeg_dim(img_bytes) or _probe_webp_dim(img_bytes)
            if dim and dim.get("width") and dim.get("height"):
                side = max(int(dim["width"]), int(dim["height"]))
                max_tex = side if max_tex is None else max(max_tex, side)

    return {
        "vertex_count": vertex_count,
        "primitive_count": primitive_count,
        "mesh_count": len(meshes),
        "texture_count": len(images),
        "max_texture_px": max_tex,
        "is_rigged": bool(skins),
        "draco_compressed": draco_compressed,
        "bounds_min": [round(v, 6) for v in bmin] if has_bounds else None,
        "bounds_max": [round(v, 6) for v in bmax] if has_bounds else None,
    }


def _probe_spz_summary(raw: bytes) -> Optional[Dict[str, Any]]:
    """Pure-Python Niantic/World Labs .spz header reader (gzip NGSP magic)."""
    if len(raw) < 16:
        return None
    header = raw
    if raw[:2] == b"\x1f\x8b":
        try:
            decomp = zlib.decompressobj(16 + zlib.MAX_WBITS)
            header = decomp.decompress(raw, 64)
        except Exception:
            return None
    if len(header) < 16 or header[:4] != b"NGSP":
        return None
    _, version, num_points, sh_degree, fractional_bits, flags, _ = struct.unpack_from("<4sIIBBBB", header, 0)
    return {
        "version": version,
        "num_points": num_points,
        "vertex_count": num_points,
        "fractional_bits": fractional_bits,
        "sh_degree": sh_degree,
        "splat_sh_degree": sh_degree,
        "flags": flags,
    }


def _probe_pdf_summary(raw: bytes) -> Optional[Dict[str, Any]]:
    """Pure-Python PDF page count & page 1 /MediaBox [w_pt, h_pt] reader."""
    if len(raw) < 8 or not raw.lstrip().startswith(b"%PDF-"):
        return None
    text = raw.decode("latin-1", errors="replace")
    page_count: Optional[int] = None

    counts = [
        int(m.group(1))
        for m in re.finditer(r"/Type\s*/Pages\b[^>]*?/Count\s+(\d+)", text, re.DOTALL)
    ]
    if not counts:
        counts = [
            int(m.group(1))
            for m in re.finditer(r"/Count\s+(\d+)[^>]*?/Type\s*/Pages\b", text, re.DOTALL)
        ]
    if counts:
        page_count = max(counts)
    else:
        leaves = re.findall(r"/Type\s*/Page(?![a-zA-Z0-9])", text)
        if leaves:
            page_count = len(leaves)

    page_size_pt: Optional[List[float]] = None
    mb = re.search(
        r"/MediaBox\s*\[\s*([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)\s*\]",
        text,
    )
    if mb:
        try:
            x1, y1, x2, y2 = (float(mb.group(i)) for i in range(1, 5))
            page_size_pt = [round(abs(x2 - x1), 2), round(abs(y2 - y1), 2)]
        except ValueError:
            page_size_pt = None

    return {
        "pdf_page_count": page_count,
        "pdf_page_size_pt": page_size_pt,
    }


def probe_media_summary(raw: bytes, path: str = "") -> Dict[str, Any]:
    """Pure-Python media header probe summary attached by inspect_binary_file()."""
    ext = posixpath.splitext((path or "").strip().lower())[1]
    mime = guess_mime_type(path)
    summary: Dict[str, Any] = {
        "ext": ext,
        "mime_type": mime,
        "size_bytes": len(raw),
        "modality": "unknown",
    }
    if not raw:
        return summary

    if raw[:8] == b"\x89PNG\r\n\x1a\n" or ext == ".png":
        summary["modality"] = "image"
        res = _probe_png_dim(raw)
        if res:
            summary.update(res)
    elif raw[:2] == b"\xff\xd8" or ext in (".jpg", ".jpeg"):
        summary["modality"] = "image"
        res = _probe_jpeg_dim(raw)
        if res:
            summary.update(res)
    elif (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP") or ext == ".webp":
        summary["modality"] = "image"
        res = _probe_webp_dim(raw)
        if res:
            summary.update(res)
    elif raw[:6] in (b"GIF87a", b"GIF89a") or ext == ".gif":
        summary["modality"] = "image"
        res = _probe_gif_dim(raw)
        if res:
            summary.update(res)
    elif ext == ".svg" or mime == "image/svg+xml":
        summary["modality"] = "image"
        res = _probe_svg_dim(raw)
        if res:
            summary.update(res)
    elif ext in (".avif", ".heic", ".heif", ".exr", ".bmp", ".tif", ".tiff", ".ico"):
        summary["modality"] = "image"
    elif (raw[:4] == b"RIFF" and raw[8:12] == b"WAVE") or ext == ".wav":
        summary["modality"] = "audio"
        res = _probe_wav_meta(raw)
        if res:
            summary.update(res)
    elif ext in (".mp3", ".ogg", ".flac", ".m4a", ".aac", ".opus"):
        summary["modality"] = "audio"
        if ext == ".m4a":
            res = _probe_mp4_meta(raw)
            if res:
                summary.update(res)
    elif ext in (".mp4", ".m4v", ".mov", ".webm", ".ogv", ".mkv") or (len(raw) >= 8 and raw[4:8] == b"ftyp"):
        summary["modality"] = "video"
        res = _probe_mp4_meta(raw)
        if res:
            summary.update(res)
    elif raw[:4] == b"glTF" or ext == ".glb":
        summary["modality"] = "model3d"
        res = _probe_glb_summary(raw)
        if res:
            summary.update(res)
    elif ext == ".spz":
        summary["modality"] = "model3d"
        res = _probe_spz_summary(raw)
        if res:
            summary.update(res)
    elif ext in (".gltf", ".obj", ".stl", ".ply", ".usdz"):
        summary["modality"] = "model3d"
    elif ext == ".dxf":
        summary["modality"] = "vector"
        dxf_info = _inspect_dxf(raw)
        summary["dxf_segment_count"] = dxf_info["segment_count"]
        summary["dxf_circle_count"] = dxf_info["circle_count"]
        summary["bounds"] = dxf_info["bounds"]
    elif raw.lstrip().startswith(b"%PDF-") or ext == ".pdf":
        summary["modality"] = "document"
        res = _probe_pdf_summary(raw)
        if res:
            summary.update(res)

    if summary.get("width") and summary.get("height"):
        summary["aspect_ratio"] = round(summary["width"] / float(summary["height"]), 6)
    return summary


def inspect_binary_file(raw: bytes, path: str) -> Dict[str, Any]:
    """Produce a safe, rich JSON-serializable inspection payload for any file type."""
    ext = posixpath.splitext((path or "").strip().lower())[1]
    base: Dict[str, Any] = {
        "ok": True,
        "path": path,
        "ext": ext,
        "size_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "mime_type": guess_mime_type(path),
        "signature": detect_magic_signature(raw),
        "media_probe": probe_media_summary(raw, path),
    }

    if ext in (".obj", ".stl", ".ply"):
        try:
            glb = mesh_bytes_to_glb(raw, ext)
            return {**base, "kind": "model_glb", "glb_b64": base64.b64encode(glb).decode("ascii")}
        except Exception as exc:
            base["conversion_note"] = str(exc)

    if ext == ".dxf":
        try:
            return {**base, **_inspect_dxf(raw)}
        except Exception as exc:
            base["inspect_error"] = str(exc)

    if raw.startswith(b"SQLite format 3\x00") or ext in (".sqlite", ".sqlite3", ".db", ".space"):
        try:
            return {**base, **_inspect_sqlite(raw)}
        except Exception as exc:
            base["inspect_error"] = str(exc)

    if zipfile.is_zipfile(io.BytesIO(raw)):
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                office = _inspect_office_zip(zf, ext)
                if office is not None:
                    return {**base, **office}
                entries = [
                    {"name": info.filename, "size": info.file_size, "compressed": info.compress_size}
                    for info in zf.infolist()[:500]
                ]
                return {**base, "kind": "archive", "format": "zip", "entry_count": len(zf.infolist()), "entries": entries}
        except Exception as exc:
            base["inspect_error"] = str(exc)

    if ext in (".tar", ".tgz", ".tbz2") or path.lower().endswith((".tar.gz", ".tar.bz2", ".tar.xz")):
        try:
            with tarfile.open(fileobj=io.BytesIO(raw), mode="r:*") as tf:
                members = tf.getmembers()
                entries = [{"name": m.name, "size": m.size, "is_dir": m.isdir()} for m in members[:500]]
                return {**base, "kind": "archive", "format": "tar", "entry_count": len(members), "entries": entries}
        except Exception as exc:
            base["inspect_error"] = str(exc)

    if ext == ".gz" and raw.startswith(b"\x1f\x8b"):
        try:
            unpacked = gzip.decompress(raw)
            try:
                text_preview = unpacked[:32768].decode("utf-8")
                return {**base, "kind": "gzip_text", "uncompressed_bytes": len(unpacked), "text_preview": text_preview}
            except UnicodeDecodeError:
                return {**base, "kind": "hex", "hex_dump": format_hex_dump(unpacked), "uncompressed_bytes": len(unpacked)}
        except Exception as exc:
            base["inspect_error"] = str(exc)

    return {**base, "kind": "hex", "hex_dump": format_hex_dump(raw)}
