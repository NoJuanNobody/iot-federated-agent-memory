"""Unit & DSP contract suite for iot_federated_agent_memory.media_processor."""

from __future__ import annotations

import concurrent.futures
import gzip
import io
import json
import math
import os
import shutil
import struct
import subprocess
import tempfile
import wave
import zlib

import pytest
from PIL import Image

from iot_federated_agent_memory import media_processor as mp
from iot_federated_agent_memory.glb_rigger import pack_glb, parse_glb, rig_glb_bytes


# ---------------------------------------------------------------------------
# Synthetic Fixture Builders
# ---------------------------------------------------------------------------

def _make_png_bytes(w: int, h: int, *, mode: str = "RGB", color=(16, 122, 71)) -> bytes:
    im = Image.new(mode, (w, h), color)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _make_12000x12000_png_header() -> bytes:
    """Minimal PNG header claiming 12000x12000 (144M px > MAX_SOURCE_PIXELS) without allocating pixels."""
    ihdr_data = struct.pack(">IIBBBBB", 12000, 12000, 8, 2, 0, 0, 0)
    ihdr_crc = zlib.crc32(b"IHDR" + ihdr_data) & 0xFFFFFFFF
    ihdr = struct.pack(">I", 13) + b"IHDR" + ihdr_data + struct.pack(">I", ihdr_crc)
    iend_crc = zlib.crc32(b"IEND") & 0xFFFFFFFF
    iend = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", iend_crc)
    return b"\x89PNG\r\n\x1a\n" + ihdr + iend


def _make_jpeg_with_exif_orientation(w: int, h: int, orientation: int = 6) -> bytes:
    im = Image.new("RGB", (w, h), (20, 80, 140))
    # Draw distinct top-left patch to verify exif_transpose rotates pixels
    for x in range(min(w, 10)):
        for y in range(min(h, 10)):
            im.putpixel((x, y), (240, 30, 30))
    exif = im.getexif()
    exif[274] = orientation
    buf = io.BytesIO()
    im.save(buf, format="JPEG", exif=exif.tobytes(), quality=95)
    return buf.getvalue()


def _make_animated_gif(w: int = 64, h: int = 48, frames: int = 3) -> bytes:
    imgs = [
        Image.new("RGB", (w, h), (i * 70 % 255, 120, 180))
        for i in range(frames)
    ]
    buf = io.BytesIO()
    imgs[0].save(
        buf,
        format="GIF",
        save_all=True,
        append_images=imgs[1:],
        duration=[80, 100, 120],
        loop=0,
    )
    return buf.getvalue()


def _make_wav_bytes(duration_sec: float = 0.25, sr: int = 16000, channels: int = 1, freq: float = 440.0) -> bytes:
    n_frames = int(duration_sec * sr)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray()
        for i in range(n_frames):
            val = int(16000 * math.sin(2.0 * math.pi * freq * i / sr))
            for _ in range(channels):
                frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return buf.getvalue()


def _make_spz_bytes(num_points: int = 1234, sh_degree: int = 2, gzipped: bool = True) -> bytes:
    header = struct.pack("<4sIIBBB", b"NGSP", 2, num_points, sh_degree, 12, 0) + b"\x00"
    payload = header + (b"\x00" * 32)
    if gzipped:
        return gzip.compress(payload)
    return payload


def _make_pdf_bytes(pages: int = 2, w_pt: float = 612.0, h_pt: float = 792.0) -> bytes:
    return (
        b"%PDF-1.4\n"
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        + f"2 0 obj << /Type /Pages /Count {pages} /Kids [3 0 R] /MediaBox [0 0 {w_pt} {h_pt}] >> endobj\n".encode("ascii")
        + b"3 0 obj << /Type /Page /Parent 2 0 R >> endobj\n"
        + b"%%EOF\n"
    )


def _make_dxf_bytes() -> bytes:
    return (
        "0\nSECTION\n2\nENTITIES\n"
        "0\nLINE\n8\n0\n10\n0.0\n20\n0.0\n11\n10.0\n21\n0.0\n"
        "0\nCIRCLE\n8\n0\n10\n5.0\n20\n5.0\n40\n2.5\n"
        "0\nENDSEC\n0\nEOF\n"
    ).encode("utf-8")


def _make_box_glb(
    *,
    size: tuple = (1.0, 2.0, 1.0),
    node_rotation=None,
    interleaved_stride: bool = False,
    shared_accessor: bool = False,
    embed_texture_px: int | None = None,
) -> bytes:
    hx, hy, hz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    pts = [
        (-hx, 0.0, -hz), (hx, 0.0, -hz), (hx, size[1], -hz), (-hx, size[1], -hz),
        (-hx, 0.0, hz), (hx, 0.0, hz), (hx, size[1], hz), (-hx, size[1], hz),
    ]
    nrms = [(0.0, 1.0, 0.0) if i >= 4 else (0.0, 0.0, -1.0) for i in range(8)]
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)] * 2
    indices = [0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7]

    blob = bytearray()
    if interleaved_stride:
        # 32-byte stride: vec3 pos (12) + vec3 nrm (12) + vec2 uv (8)
        for p, n, u in zip(pts, nrms, uvs):
            blob.extend(struct.pack("<3f3f2f", *p, *n, *u))
        idx_off = len(blob)
        idx_bytes = b"".join(struct.pack("<H", i) for i in indices)
        blob.extend(idx_bytes)
        bvs = [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pts) * 32, "byteStride": 32, "target": 34962},
            {"buffer": 0, "byteOffset": idx_off, "byteLength": len(idx_bytes), "target": 34963},
        ]
        accs = [
            {
                "bufferView": 0, "byteOffset": 0, "componentType": 5126, "count": len(pts), "type": "VEC3",
                "min": [-hx, 0.0, -hz], "max": [hx, size[1], hz],
            },
            {"bufferView": 0, "byteOffset": 12, "componentType": 5126, "count": len(nrms), "type": "VEC3"},
            {"bufferView": 0, "byteOffset": 24, "componentType": 5126, "count": len(uvs), "type": "VEC2"},
            {"bufferView": 1, "componentType": 5123, "count": len(indices), "type": "SCALAR"},
        ]
        prims = [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3}]
    else:
        pos_b = b"".join(struct.pack("<3f", *p) for p in pts)
        nrm_b = b"".join(struct.pack("<3f", *n) for n in nrms)
        idx_b = b"".join(struct.pack("<H", i) for i in indices)
        p_off = 0
        blob.extend(pos_b)
        n_off = len(blob)
        blob.extend(nrm_b)
        i_off = len(blob)
        blob.extend(idx_b)
        bvs = [
            {"buffer": 0, "byteOffset": p_off, "byteLength": len(pos_b), "target": 34962},
            {"buffer": 0, "byteOffset": n_off, "byteLength": len(nrm_b), "target": 34962},
            {"buffer": 0, "byteOffset": i_off, "byteLength": len(idx_b), "target": 34963},
        ]
        accs = [
            {
                "bufferView": 0, "componentType": 5126, "count": len(pts), "type": "VEC3",
                "min": [-hx, 0.0, -hz], "max": [hx, size[1], hz],
            },
            {"bufferView": 1, "componentType": 5126, "count": len(nrms), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5123, "count": len(indices), "type": "SCALAR"},
        ]
        prims = [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2}]
        if shared_accessor:
            prims.append({"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2})

    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "Box", "mesh": 0}],
        "meshes": [{"primitives": prims}],
        "buffers": [{"byteLength": len(blob)}],
        "bufferViews": bvs,
        "accessors": accs,
    }
    if node_rotation is not None:
        gltf["nodes"][0]["rotation"] = list(node_rotation)

    if embed_texture_px is not None:
        png_bytes = _make_png_bytes(embed_texture_px, embed_texture_px)
        while len(blob) % 4 != 0:
            blob.append(0)
        tex_off = len(blob)
        blob.extend(png_bytes)
        bvs.append({"buffer": 0, "byteOffset": tex_off, "byteLength": len(png_bytes)})
        gltf["images"] = [{"bufferView": len(bvs) - 1, "mimeType": "image/png"}]
        gltf["textures"] = [{"source": 0}]
        gltf["materials"] = [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}]
        prims[0]["material"] = 0

    return pack_glb(gltf, bytes(blob))


def _make_ffmpeg_sample_video(w: int = 129, h: int = 73, with_audio: bool = True) -> bytes:
    ffmpeg = shutil.which("ffmpeg")
    assert ffmpeg is not None
    # Note: libx264 needs even dims if generating raw; generate 128x72 or 130x74
    vw = w + (w % 2)
    vh = h + (h % 2)
    with tempfile.TemporaryDirectory() as td:
        out_p = os.path.join(td, "sample.mp4")
        cmd = [
            ffmpeg, "-v", "error", "-y",
            "-f", "lavfi", "-i", f"testsrc=size={vw}x{vh}:rate=24:duration=0.6",
        ]
        if with_audio:
            cmd.extend(["-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=0.6"])
        cmd.extend(["-c:v", "libx264", "-pix_fmt", "yuv420p"])
        if with_audio:
            cmd.extend(["-c:a", "aac", "-shortest"])
        cmd.append(out_p)
        proc = subprocess.run(cmd, capture_output=True, timeout=30, shell=False)
        assert proc.returncode == 0, proc.stderr.decode("utf-8", errors="replace")
        with open(out_p, "rb") as f:
            return f.read()


# ---------------------------------------------------------------------------
# 1. Capabilities & Probing Tests
# ---------------------------------------------------------------------------

def test_probe_capabilities_structure():
    caps = mp.probe_capabilities()
    expected_keys = {
        "pillow", "pillow_version", "avif", "heif",
        "ffmpeg", "ffprobe", "sips", "glb_rigger", "pypdfium2",
    }
    assert expected_keys.issubset(caps.keys())
    assert caps["glb_rigger"] is True
    assert caps["pillow"] is True


def test_probe_zero_byte_corrupt_and_bomb_rejected_422():
    with pytest.raises(mp.MediaValidationError) as exc0:
        mp.probe_media_bytes(b"", path="empty.png")
    assert exc0.value.status_code == 422

    with pytest.raises(mp.MediaValidationError) as exc_bad:
        mp.probe_media_bytes(b"not a valid png file at all", path="corrupt.png")
    assert exc_bad.value.status_code == 422

    bomb_png = _make_12000x12000_png_header()
    with pytest.raises(mp.MediaValidationError) as exc_bomb:
        mp.probe_media_bytes(bomb_png, path="bomb.png")
    assert exc_bomb.value.status_code == 422
    assert "MAX_SOURCE_PIXELS" in str(exc_bomb.value)

    with pytest.raises(mp.MediaValidationError) as exc_tx_bomb:
        mp.transform_image_bytes(bomb_png, mp.MediaTransformSpec(target_width=64), source_ext=".png")
    assert exc_tx_bomb.value.status_code == 422


def test_probe_all_formats_pure_and_enriched():
    # PNG with alpha
    png = _make_png_bytes(120, 80, mode="RGBA", color=(10, 20, 30, 128))
    p_png = mp.probe_media_bytes(png, path="a.png")
    assert p_png.modality == "image"
    assert (p_png.width, p_png.height) == (120, 80)
    assert p_png.has_alpha is True
    assert p_png.to_dict()["warnings"] == []

    # JPEG with EXIF Orientation 6 (90 CW -> width & height swap post-orientation)
    jpg = _make_jpeg_with_exif_orientation(160, 100, orientation=6)
    p_jpg = mp.probe_media_bytes(jpg, path="photo.jpg")
    assert p_jpg.exif_orientation == 6
    assert (p_jpg.width, p_jpg.height) == (100, 160)

    # WebP
    im = Image.new("RGBA", (90, 45), (255, 0, 0, 200))
    wbuf = io.BytesIO()
    im.save(wbuf, format="WEBP")
    p_webp = mp.probe_media_bytes(wbuf.getvalue(), path="img.webp")
    assert (p_webp.width, p_webp.height) == (90, 45)

    # Animated GIF
    gif = _make_animated_gif(64, 48, frames=3)
    p_gif = mp.probe_media_bytes(gif, path="anim.gif")
    assert p_gif.is_animated is True
    assert p_gif.frame_count == 3
    assert (p_gif.width, p_gif.height) == (64, 48)

    # SVG
    svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="180"></svg>'
    p_svg = mp.probe_media_bytes(svg, path="vec.svg")
    assert p_svg.modality == "image"
    assert (p_svg.width, p_svg.height) == (320, 180)

    # WAV + 128-bin waveform_peaks
    wav = _make_wav_bytes(0.25, sr=16000, channels=1)
    p_wav = mp.probe_media_bytes(wav, path="tone.wav")
    assert p_wav.modality == "audio"
    assert p_wav.sample_rate == 16000
    assert p_wav.channels == 1
    assert p_wav.duration_sec == pytest.approx(0.25, abs=0.02)
    assert isinstance(p_wav.waveform_peaks, list) and len(p_wav.waveform_peaks) == 128
    assert max(p_wav.waveform_peaks) > 0.1

    # SPZ
    spz = _make_spz_bytes(num_points=4321, sh_degree=3)
    p_spz = mp.probe_media_bytes(spz, path="scene.spz")
    assert p_spz.modality == "model3d"
    assert p_spz.vertex_count == 4321
    assert p_spz.splat_sh_degree == 3

    # DXF
    dxf = _make_dxf_bytes()
    p_dxf = mp.probe_media_bytes(dxf, path="plan.dxf")
    assert p_dxf.modality == "vector"
    assert p_dxf.dxf_segment_count == 1
    assert p_dxf.dxf_circle_count == 1

    # PDF
    pdf = _make_pdf_bytes(pages=4, w_pt=612, h_pt=792)
    p_pdf = mp.probe_media_bytes(pdf, path="doc.pdf")
    assert p_pdf.modality == "document"
    assert p_pdf.pdf_page_count == 4
    assert p_pdf.pdf_page_size_pt == [612.0, 792.0]


# ---------------------------------------------------------------------------
# 2. Spec Validation & Dimension Resolution
# ---------------------------------------------------------------------------

def test_spec_validation_rejects_bad_numbers_and_bounds():
    for bad in [
        {"target_width": 0},
        {"target_width": -10},
        {"target_width": 8},
        {"target_width": 9000},
        {"target_width": 8192, "target_height": 8193},
        {"scale_factor": float("nan")},
        {"scale_factor": float("inf")},
        {"scale_factor": -1.0},
        {"crop_norm": {"x": 0.5, "y": 0.0, "w": 0.6, "h": 0.5}},
        {"crop_norm": {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.5}},
        {"quality": 101},
        {"audio_tempo": 5.0},
        {"audio_channels": 5},
        {"audio_sample_rate": 4000},
        {"video_even_align": 4},
        {"trim_start_sec": 2.0, "trim_end_sec": 1.0},
        {"mesh_scale": [1.0, -2.0, 1.0]},
    ]:
        with pytest.raises(mp.MediaValidationError) as exc:
            spec = mp.MediaTransformSpec.from_dict(bad)
            mp.validate_transform_spec(spec)
        assert exc.value.status_code == 400

    with pytest.raises(mp.MediaValidationError) as exc_vid:
        mp.validate_transform_spec(mp.MediaTransformSpec(target_width=4097), modality="video")
    assert exc_vid.value.status_code == 400


def test_resolve_target_dimensions_policies_and_alignment():
    # Crop + aspect preset + contain
    spec = mp.MediaTransformSpec(
        target_width=400,
        target_height=400,
        fit_mode="contain",
        crop_norm={"x": 0.0, "y": 0.0, "w": 0.5, "h": 1.0},
    )
    w, h, info = mp.resolve_target_dimensions(800, 400, spec)
    # Cropped source is 400x400 -> contain in 400x400 -> 400x400
    assert (w, h) == (400, 400)
    assert info["cropped_source"] == (400, 400)

    # Upscale reject
    with pytest.raises(mp.MediaValidationError) as exc_up:
        mp.resolve_target_dimensions(100, 100, mp.MediaTransformSpec(target_width=300, upscale_policy="reject"))
    assert exc_up.value.status_code == 400

    # Upscale clamp_to_source
    cw, ch, cinfo = mp.resolve_target_dimensions(
        100, 100, mp.MediaTransformSpec(target_width=300, upscale_policy="clamp_to_source")
    )
    assert (cw, ch) == (100, 100)
    assert "clamped_to_source" in cinfo["warnings"]

    # Video mod-16 alignment
    vw, vh, vinfo = mp.resolve_target_dimensions(
        1920, 1080, mp.MediaTransformSpec(target_width=645, target_height=363, fit_mode="fill"),
        even_align=16, max_dim=mp.MAX_VIDEO_DIM,
    )
    assert vw % 16 == 0 and vh % 16 == 0
    assert "even_aligned_mod_16" in vinfo["warnings"]


# ---------------------------------------------------------------------------
# 3. Raster & SVG Transform Tests
# ---------------------------------------------------------------------------

def test_svg_xss_sanitization_and_scaling():
    dirty_svg = (
        b'<?xml version="1.0"?>'
        b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        b'width="200" height="100" onload="alert(1)">'
        b'<script>alert("xss")</script>'
        b'<a href="javascript:alert(2)"><rect width="50" height="50" onclick="evil()"/></a>'
        b'<image xlink:href="https://evil.example/pixel.png" width="10" height="10"/>'
        b'<animate attributeName="onbegin" to="alert(1)" />'
        b'<set attributeName="href" to="javascript:alert(1)" />'
        b'<animateTransform attributeName="xlink:href" values="https://evil.example/a;javascript:alert(3)" />'
        b'<animateMotion values="vbscript:evil" />'
        b'</svg>'
    )
    spec = mp.MediaTransformSpec(target_width=400, target_height=200, output_format="svg")
    out_svg, probe = mp.transform_image_bytes(dirty_svg, spec, source_ext=".svg")
    txt = out_svg.decode("utf-8")
    assert "<script" not in txt.lower()
    assert "onload" not in txt.lower()
    assert "onclick" not in txt.lower()
    assert "onbegin" not in txt.lower()
    assert "<animate" not in txt.lower()
    assert "<set" not in txt.lower()
    assert "javascript:" not in txt.lower()
    assert "vbscript:" not in txt.lower()
    assert "https://evil.example" not in txt.lower()
    assert (probe.width, probe.height) == (400, 200)

    # Raster export from SVG returns 501 without rasterizer
    with pytest.raises(mp.CapabilityUnavailableError) as exc_svg_rast:
        mp.transform_image_bytes(dirty_svg, mp.MediaTransformSpec(output_format="png"), source_ext=".svg")
    assert exc_svg_rast.value.status_code == 501


def test_svg_sanitizer_adversarial_bypasses():
    # 1. Root <svg> href / xlink:href / style, child CSS url(http://...) / expression(...),
    #    <style> tag @import / url(javascript:...) / expression(...), presentation url(http://...),
    #    <animate>/<set> targeting style/fill, and data:image/svg+xml URIs must all be stripped.
    adversarial_svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        b'href="javascript:alert(1)" xlink:href="https://evil.test/root" '
        b'style="background:url(javascript:alert(1));background-image:url(http://evil.test/bg)">'
        b'<style>@import url("http://evil.test/x.css"); rect { fill: url(javascript:alert(1)); width: expression(alert(1)); }</style>'
        b'<rect width="10" height="10" style="fill: url(http://evil.test/leak.svg#a); width: expression(alert(2))" '
        b'fill="url(http://evil.test/p.svg#x)" filter="url(https://evil.test/f.svg#y)">'
        b'<animate attributeName="style" to="background:url(http://evil.test/anim)" />'
        b'<set attributeName="style" to="width:expression(alert(3))" />'
        b'<animate attributeName="fill" to="url(http://evil.test/animfill)" />'
        b'</rect>'
        b'<image href="data:image/svg+xml,&lt;svg onload=alert(1)&gt;" width="10" height="10"/>'
        b'<use href="https://evil.test/sprite.svg#x"/>'
        b'</svg>'
    )
    out_svg, _ = mp.transform_image_bytes(
        adversarial_svg, mp.MediaTransformSpec(output_format="svg"), source_ext=".svg"
    )
    txt = out_svg.decode("utf-8").lower()
    assert "javascript:" not in txt
    assert "evil.test" not in txt
    assert "expression(" not in txt
    assert "@import" not in txt
    assert "data:image/svg+xml" not in txt

    # 2. <!ENTITY> after >4096-byte XML comment must still be rejected (422), not expanded
    padded_entity_svg = (
        b'<?xml version="1.0"?><!-- ' + (b"A" * 5000) + b" -->"
        b'<!DOCTYPE svg [<!ENTITY a "1234567890"><!ENTITY b "&a;&a;&a;&a;&a;">]>'
        b'<svg xmlns="http://www.w3.org/2000/svg"><text>&b;</text></svg>'
    )
    with pytest.raises(mp.MediaValidationError) as exc_ent:
        mp.transform_image_bytes(
            padded_entity_svg, mp.MediaTransformSpec(output_format="svg"), source_ext=".svg"
        )
    assert exc_ent.value.status_code == 422

    # 3. <!DOCTYPE> after >4096-byte comment (without <!ENTITY>) must also be rejected (422)
    padded_doctype_svg = (
        b'<?xml version="1.0"?><!-- ' + (b"B" * 5000) + b" -->"
        b'<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">'
        b'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect width="10" height="10"/></svg>'
    )
    with pytest.raises(mp.MediaValidationError) as exc_dt:
        mp.transform_image_bytes(
            padded_doctype_svg, mp.MediaTransformSpec(output_format="svg"), source_ext=".svg"
        )
    assert exc_dt.value.status_code == 422

    # 4. CSS escape obfuscation, extra dangerous tags, protocol-relative/file URIs, and safe geometry preservation
    mixed_svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        b'viewBox="0 0 120 60" width="120" height="60">'
        b'<defs><linearGradient id="grad1"><stop offset="0%" stop-color="#107a47"/></linearGradient></defs>'
        b'<iframe src="https://evil.test/frame"/><object data="file:///etc/passwd"/><embed src="//evil.test/e"/>'
        b'<animateColor attributeName="fill" to="red"/><mpath href="#p"/><discard begin="1s"/>'
        b'<rect x="4" y="5" width="40" height="20" fill="url(#grad1)" stroke="#111111" '
        b'style="fill: \\75\\72\\6c(http://evil.test/esc); width: expr\\65ssion(alert(1))"/>'
        b'<path d="M 10 10 L 50 40 Z" fill="#107a47" clip-path="url(#clip1)" '
        b'marker-end="url(//evil.test/m.svg#a)" filter="url(data:text/html,xss)"/>'
        b'<image href="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=" width="8" height="8"/>'
        b'<image xlink:href="data:application/xhtml+xml,%3Chtml/%3E" width="8" height="8"/>'
        b'</svg>'
    )
    safe_out, safe_probe = mp.transform_image_bytes(
        mixed_svg, mp.MediaTransformSpec(target_width=240, target_height=120, output_format="svg"), source_ext=".svg"
    )
    safe_txt = safe_out.decode("utf-8")
    safe_low = safe_txt.lower()
    for bad_tok in (
        "<iframe", "<object", "<embed", "<animatecolor", "<mpath", "<discard",
        "evil.test", "file://", "expression(", "data:text/html", "data:application/xhtml+xml",
    ):
        assert bad_tok not in safe_low
    # Safe SVG geometry & local/raster references preserved
    assert 'viewbox="0 0 120 60"' in safe_low or 'viewBox="0 0 120 60"' in safe_txt
    assert 'width="240"' in safe_txt and 'height="120"' in safe_txt
    assert "<rect" in safe_low and "<path" in safe_low
    assert 'd="M 10 10 L 50 40 Z"' in safe_txt
    assert "url(#grad1)" in safe_txt
    assert "url(#clip1)" in safe_txt
    assert "data:image/png;base64," in safe_txt
    assert (safe_probe.width, safe_probe.height) == (240, 120)


def test_raster_exif_bake_strip_pad_and_animated_gif():
    # EXIF orientation 6 baked & stripped
    jpg = _make_jpeg_with_exif_orientation(160, 100, orientation=6)
    out_jpg, probe_jpg = mp.transform_image_bytes(
        jpg,
        mp.MediaTransformSpec(target_width=50, strip_exif=True, output_format="jpeg"),
        source_ext=".jpg",
    )
    assert probe_jpg.exif_orientation == 1
    assert (probe_jpg.width, probe_jpg.height) == (50, 80)

    # RGBA -> JPEG pad compositing onto explicit red background
    rgba = _make_png_bytes(100, 50, mode="RGBA", color=(0, 255, 0, 0))
    out_pad, probe_pad = mp.transform_image_bytes(
        rgba,
        mp.MediaTransformSpec(
            target_width=100, target_height=100, fit_mode="pad", pad_color="#ff0000ff", output_format="jpg"
        ),
        source_ext=".png",
    )
    assert (probe_pad.width, probe_pad.height) == (100, 100)
    with Image.open(io.BytesIO(out_pad)) as im_pad:
        r, g, b = im_pad.getpixel((5, 5))
        assert r > 230 and g < 20 and b < 20

    # Animated GIF frame preservation
    gif = _make_animated_gif(64, 48, frames=3)
    out_gif, probe_gif = mp.transform_image_bytes(
        gif,
        mp.MediaTransformSpec(target_width=32, target_height=24, output_format="gif"),
        source_ext=".gif",
    )
    assert probe_gif.is_animated is True
    assert probe_gif.frame_count == 3
    assert (probe_gif.width, probe_gif.height) == (32, 24)


def test_heic_and_avif_fallbacks_when_missing(monkeypatch):
    # Force HEIC backends absent -> 415
    monkeypatch.setattr(mp, "_HAS_PILLOW_HEIF", False)
    monkeypatch.setattr(mp, "_find_sips", lambda: None)
    monkeypatch.setattr(mp.shutil, "which", lambda name: None)

    with pytest.raises(mp.UnsupportedCodecError) as exc_heic:
        mp.transform_image_bytes(b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic", mp.MediaTransformSpec(), source_ext=".heic")
    assert exc_heic.value.status_code == 415

    # Force AVIF backends absent -> 501 on AVIF output
    monkeypatch.setattr(mp, "_pillow_has_avif", lambda: False)
    png = _make_png_bytes(64, 64)
    with pytest.raises(mp.CapabilityUnavailableError) as exc_avif:
        mp.transform_image_bytes(png, mp.MediaTransformSpec(output_format="avif"), source_ext=".png")
    assert exc_avif.value.status_code == 501


# ---------------------------------------------------------------------------
# 4. FFmpeg Video / Audio / Mux & Missing-FFmpeg 501 Tests
# ---------------------------------------------------------------------------

def test_missing_ffmpeg_returns_501(monkeypatch):
    monkeypatch.setattr(mp.shutil, "which", lambda name: None)
    wav = _make_wav_bytes(0.1)
    with pytest.raises(mp.CapabilityUnavailableError) as exc_a:
        mp.transform_audio_bytes(wav, mp.MediaTransformSpec(audio_sample_rate=24000))
    assert exc_a.value.status_code == 501

    with pytest.raises(mp.CapabilityUnavailableError) as exc_v:
        mp.transform_video_bytes(b"\x00\x00\x00\x18ftypmp42", mp.MediaTransformSpec(target_width=320))
    assert exc_v.value.status_code == 501

    with pytest.raises(mp.CapabilityUnavailableError) as exc_m:
        mp.mux_av_bytes(b"v", b"a")
    assert exc_m.value.status_code == 501


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_ffmpeg_video_audio_and_mux_roundtrip():
    # Video mod-2 enforcement & fps/scale
    vid = _make_ffmpeg_sample_video(128, 72, with_audio=True)
    p_vid = mp.probe_media_bytes(vid, path="sample.mp4")
    assert p_vid.modality == "video"
    assert (p_vid.width, p_vid.height) == (128, 72)

    tx_vid, p_tx_vid = mp.transform_video_bytes(
        vid,
        mp.MediaTransformSpec(target_width=95, target_height=53, fit_mode="fill", video_even_align=2, video_fps=15),
        source_ext=".mp4",
    )
    assert p_tx_vid.width % 2 == 0 and p_tx_vid.height % 2 == 0
    assert abs(p_tx_vid.width - 95) <= 1 and abs(p_tx_vid.height - 53) <= 1
    assert "even_aligned_mod_2" in p_tx_vid.warnings

    # Poster extraction
    poster = mp.extract_video_poster_bytes(vid, w=64, h=36, fmt="webp")
    p_poster = mp.probe_media_bytes(poster, path="poster.webp")
    assert (p_poster.width, p_poster.height) == (64, 36)

    # Audio resample, tempo, -14 LUFS, and multi-format export
    wav = _make_wav_bytes(0.4, sr=16000, channels=1)
    for fmt in ("wav", "mp3", "ogg", "flac", "m4a"):
        tx_aud, p_aud = mp.transform_audio_bytes(
            wav,
            mp.MediaTransformSpec(
                audio_sample_rate=44100,
                audio_channels=2,
                audio_lufs=-14.0,
                audio_tempo=0.5,
                output_format=fmt,
            ),
            source_ext=".wav",
        )
        assert len(tx_aud) > 100
        assert p_aud.modality == "audio"
        assert p_aud.channels == 2
        assert isinstance(p_aud.waveform_peaks, list) and len(p_aud.waveform_peaks) == 128

    # Real AV mux
    silent_vid = _make_ffmpeg_sample_video(128, 72, with_audio=False)
    muxed, p_mux = mp.mux_av_bytes(silent_vid, wav)
    assert p_mux.modality == "video"
    assert p_mux.video_codec is not None
    assert p_mux.audio_codec is not None

    # Extreme edge crop bounds must clamp safely within source dimensions
    edge_crop_vid, p_edge = mp.transform_video_bytes(
        vid,
        mp.MediaTransformSpec(
            crop_norm={"x": 0.999, "y": 0.999, "w": 0.001, "h": 0.001},
            target_width=32,
            target_height=32,
            fit_mode="fill",
            video_even_align=2,
        ),
        source_ext=".mp4",
    )
    assert len(edge_crop_vid) > 100
    assert (p_edge.width, p_edge.height) == (32, 32)


# ---------------------------------------------------------------------------
# 5. 3D Mesh (.glb/.gltf/.spz) & DXF Transform Tests
# ---------------------------------------------------------------------------

def test_3d_glb_shared_accessor_rotation_stride_and_errors():
    # 1. Shared accessor must NOT double-scale
    shared_glb = _make_box_glb(size=(1.0, 2.0, 1.0), shared_accessor=True)
    scaled_shared, p_shared = mp.transform_3d_bytes(
        shared_glb, ".glb", mp.MediaTransformSpec(mesh_scale=[2.0, 3.0, 4.0])
    )
    assert p_shared.bounds_min == pytest.approx([-1.0, 0.0, -2.0], abs=1e-4)
    assert p_shared.bounds_max == pytest.approx([1.0, 6.0, 2.0], abs=1e-4)

    # 2. Pre-scale TRS rotation baked BEFORE non-uniform mesh_scale
    # Rotate box (width=1, height=2, depth=1) by +90 deg around Z -> lies along X (X in [-2, 0], Y in [-0.5, 0.5])
    q_z90 = [0.0, 0.0, math.sin(math.pi / 4), math.cos(math.pi / 4)]
    rot_glb = _make_box_glb(size=(1.0, 2.0, 1.0), node_rotation=q_z90)
    scaled_rot, p_rot = mp.transform_3d_bytes(
        rot_glb, ".glb", mp.MediaTransformSpec(mesh_scale=[2.0, 1.0, 1.0])
    )
    # After rotation, X span was 2.0 -> scaled by 2.0 -> X span 4.0; Y span stays 1.0
    assert (p_rot.bounds_max[0] - p_rot.bounds_min[0]) == pytest.approx(4.0, abs=1e-3)
    assert (p_rot.bounds_max[1] - p_rot.bounds_min[1]) == pytest.approx(1.0, abs=1e-3)

    # 3. Interleaved byteStride preserved
    stride_glb = _make_box_glb(size=(1.0, 2.0, 1.0), interleaved_stride=True)
    out_stride, p_stride = mp.transform_3d_bytes(
        stride_glb, ".glb", mp.MediaTransformSpec(mesh_target_height_m=4.0)
    )
    g_st, _ = parse_glb(out_stride)
    assert g_st["bufferViews"][0]["byteStride"] == 32
    assert (p_stride.bounds_max[1] - p_stride.bounds_min[1]) == pytest.approx(4.0, abs=1e-4)

    # 4. Zero-height guard -> 422
    flat_glb = _make_box_glb(size=(2.0, 0.0, 2.0))
    with pytest.raises(mp.MediaValidationError) as exc_zh:
        mp.transform_3d_bytes(flat_glb, ".glb", mp.MediaTransformSpec(mesh_target_height_m=1.5))
    assert exc_zh.value.status_code == 422

    # 5. Draco & quantized & sparse rejection -> 422
    g_draco, b_draco = parse_glb(shared_glb)
    g_draco["extensionsRequired"] = ["KHR_draco_mesh_compression"]
    with pytest.raises(mp.MediaValidationError) as exc_dr:
        mp.transform_3d_bytes(pack_glb(g_draco, b_draco), ".glb", mp.MediaTransformSpec(scale_factor=2.0))
    assert exc_dr.value.status_code == 422

    g_quant, b_quant = parse_glb(shared_glb)
    g_quant["extensionsRequired"] = ["KHR_mesh_quantization"]
    with pytest.raises(mp.MediaValidationError) as exc_qt:
        mp.transform_3d_bytes(pack_glb(g_quant, b_quant), ".glb", mp.MediaTransformSpec(scale_factor=2.0))
    assert exc_qt.value.status_code == 422

    # 6. .spz rejection -> 415
    with pytest.raises(mp.UnsupportedCodecError) as exc_spz:
        mp.transform_3d_bytes(_make_spz_bytes(), ".spz", mp.MediaTransformSpec(scale_factor=2.0))
    assert exc_spz.value.status_code == 415

    # 7. Malformed .gltf base64 data URI -> 422
    bad_gltf = json.dumps({
        "asset": {"version": "2.0"},
        "buffers": [{"byteLength": 4, "uri": "data:application/octet-stream;base64,!!!not-base64!!!"}],
    }).encode("utf-8")
    with pytest.raises(mp.MediaValidationError) as exc_gltf:
        mp.transform_3d_bytes(bad_gltf, ".gltf", mp.MediaTransformSpec(scale_factor=2.0))
    assert exc_gltf.value.status_code == 422


def test_3d_glb_rigged_ibm_and_texture_downscale():
    # Build rigged GLB from static box and scale by 2x
    static_glb = _make_box_glb(size=(1.0, 2.0, 1.0), embed_texture_px=256)
    rigged_glb, _ = rig_glb_bytes(static_glb, rig_type="humanoid", animation="walk")
    g_before, b_before = parse_glb(rigged_glb)
    ibm_acc_b = g_before["accessors"][g_before["skins"][0]["inverseBindMatrices"]]
    bv_b = g_before["bufferViews"][ibm_acc_b["bufferView"]]
    m0_before = struct.unpack_from("<16f", b_before, bv_b.get("byteOffset", 0))

    scaled_rigged, p_rig = mp.transform_3d_bytes(
        rigged_glb,
        ".glb",
        mp.MediaTransformSpec(scale_factor=2.0, mesh_max_texture_px=64, mesh_pot_textures=True),
    )
    assert p_rig.is_rigged is True
    assert p_rig.max_texture_px == 64

    g_after, b_after = parse_glb(scaled_rigged)
    ibm_acc_a = g_after["accessors"][g_after["skins"][0]["inverseBindMatrices"]]
    bv_a = g_after["bufferViews"][ibm_acc_a["bufferView"]]
    m0_after = struct.unpack_from("<16f", b_after, bv_a.get("byteOffset", 0))
    assert m0_after[12] == pytest.approx(m0_before[12] * 2.0, abs=1e-4)
    assert m0_after[13] == pytest.approx(m0_before[13] * 2.0, abs=1e-4)
    assert m0_after[14] == pytest.approx(m0_before[14] * 2.0, abs=1e-4)


def test_dxf_scale_and_svg_export():
    dxf = _make_dxf_bytes()
    scaled_dxf, p_dxf = mp.transform_dxf_bytes(dxf, mp.MediaTransformSpec(dxf_unit_scale=10.0))
    assert p_dxf.bounds_max[0] == pytest.approx(100.0, abs=1e-4)
    assert p_dxf.dxf_segment_count == 1 and p_dxf.dxf_circle_count == 1

    svg_bytes, p_svg = mp.transform_dxf_bytes(
        dxf, mp.MediaTransformSpec(dxf_unit_scale=2.0, output_format="svg")
    )
    assert p_svg.mime_type == "image/svg+xml"
    assert b"<line" in svg_bytes and b"<circle" in svg_bytes


# ---------------------------------------------------------------------------
# 6. LocalMediaPreviewCache Concurrency & LRU Eviction
# ---------------------------------------------------------------------------

def test_local_media_preview_cache_concurrency_and_lru_eviction():
    with tempfile.TemporaryDirectory() as td:
        cache = mp.LocalMediaPreviewCache(td, max_bytes=1024)

        # Concurrently write & read the same key across 12 threads
        payload = b"x" * 300

        def _worker(idx: int):
            cache.put("sha_same", "spec_same", "webp", payload)
            got = cache.get("sha_same", "spec_same", "webp")
            assert got == payload
            return idx

        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
            res = list(pool.map(_worker, range(36)))
        assert len(res) == 36

        # Test bounded LRU eviction (max_bytes=1024, insert 4 x 400-byte entries)
        for i in range(4):
            cache.put(f"src_{i}", "spec_x", "webp", bytes([65 + i]) * 400)
        stats = cache.stats()
        assert stats["total_bytes"] <= 1024
        # Oldest entries (src_0, src_1) should have been evicted; newest (src_2, src_3) remain
        assert cache.get("src_0", "spec_x", "webp") is None
        assert cache.get("src_3", "spec_x", "webp") == bytes([68]) * 400
