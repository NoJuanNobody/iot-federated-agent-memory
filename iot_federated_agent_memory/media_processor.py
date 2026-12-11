"""Media probing, validation, transformation, packaging, and local preview caching.

Supports zero-dependency pure-Python probing and 3D/CAD geometric transforms in
minimal environments (e.g. `.venv`), while progressively enabling:
- Pillow (>= 10.4.0) for raster image resizing, EXIF baking/stripping, animated GIF/WebP
- pillow-heif / macOS sips / FFmpeg for HEIC/HEIF
- Pillow (>= 11.3) / pillow-avif-plugin / FFmpeg for AVIF
- FFmpeg / FFprobe for video, audio (-14 LUFS loudnorm, 128-bin waveform peaks), and AV muxing
- glb_rigger & file_inspector for GLB/GLTF/OBJ/STL/PLY/DXF
"""

from __future__ import annotations

import base64
import copy
import gzip
import hashlib
import html
import importlib.util
import io
import json
import math
import os
import posixpath
import re
import shutil
import struct
import subprocess
import tempfile
import threading
import urllib.parse
import wave
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Literal, Optional, Sequence, Tuple, Union

from . import file_inspector
from .glb_rigger import (
    _compute_world_matrices,
    _mat4_identity,
    _mat4_mul,
    _mat4_transform_dir,
    _mat4_transform_point,
    _read_vec3_f32,
    _write_vec3_f32,
    pack_glb,
    parse_glb,
)

# ---------------------------------------------------------------------------
# Constants & Pixel Guards
# ---------------------------------------------------------------------------

MAX_SOURCE_PIXELS = 100_000_000
MAX_OUTPUT_PIXELS = 67_108_864
MIN_DIM = 16
MAX_RASTER_DIM = 8192
MAX_VIDEO_DIM = 4096
FFMPEG_TIMEOUT_SEC = 120
DEFAULT_PREVIEW_CACHE_BYTES = 256 * 1024 * 1024

_EXTRA_MEDIA_MIMES: Dict[str, str] = {
    ".heic": "image/heic",
    ".heif": "image/heif",
    ".spz": "application/octet-stream",
    ".exr": "image/x-exr",
}

_FORMAT_TO_MIME: Dict[str, str] = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "webp": "image/webp",
    "avif": "image/avif",
    "gif": "image/gif",
    "svg": "image/svg+xml",
    "heic": "image/heic",
    "heif": "image/heif",
    "mp4": "video/mp4",
    "webm": "video/webm",
    "mov": "video/quicktime",
    "mkv": "video/x-matroska",
    "wav": "audio/wav",
    "mp3": "audio/mpeg",
    "ogg": "audio/ogg",
    "flac": "audio/flac",
    "m4a": "audio/mp4",
    "glb": "model/gltf-binary",
    "gltf": "model/gltf+json",
    "dxf": "application/dxf",
    "pdf": "application/pdf",
}

_FORMAT_TO_PIL: Dict[str, str] = {
    "png": "PNG",
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "webp": "WEBP",
    "avif": "AVIF",
    "gif": "GIF",
    "bmp": "BMP",
    "tif": "TIFF",
    "tiff": "TIFF",
}

_VALID_ASPECT_MODES = {"original", "preset", "free"}
_VALID_FIT_MODES = {"contain", "cover", "fill", "pad"}
_VALID_RESAMPLE_FILTERS = {"lanczos", "bicubic", "bilinear", "nearest"}
_VALID_UPSCALE_POLICIES = {"allow_warn", "clamp_to_source", "reject"}
_VALID_EVEN_ALIGN = {2, 8, 16}

_IMAGE_EXTS = {
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg",
    ".avif", ".heic", ".heif", ".bmp", ".tif", ".tiff", ".ico",
}
_VIDEO_EXTS = {".mp4", ".m4v", ".webm", ".mov", ".ogv", ".mkv"}
_AUDIO_EXTS = {".wav", ".mp3", ".ogg", ".m4a", ".flac", ".aac", ".opus"}
_MODEL3D_EXTS = {".glb", ".gltf", ".obj", ".stl", ".ply", ".spz"}
_VECTOR_EXTS = {".dxf"}
_DOCUMENT_EXTS = {".pdf"}

# Optional Pillow import (always enforces Image.MAX_IMAGE_PIXELS)
try:
    from PIL import Image, ImageOps, ImageSequence, features as _pil_features

    Image.MAX_IMAGE_PIXELS = MAX_SOURCE_PIXELS
    _HAS_PILLOW = True
    _PILLOW_VERSION: Optional[str] = getattr(Image, "__version__", None)
    try:
        Image.init()
    except Exception:
        pass
except Exception:
    Image = None  # type: ignore[assignment]
    ImageOps = None  # type: ignore[assignment]
    ImageSequence = None  # type: ignore[assignment]
    _pil_features = None  # type: ignore[assignment]
    _HAS_PILLOW = False
    _PILLOW_VERSION = None

# Optional HEIF / AVIF / PDF plugins
_HAS_PILLOW_HEIF = False
if _HAS_PILLOW:
    try:
        import pillow_heif  # type: ignore[import-not-found]

        pillow_heif.register_heif_opener()
        _HAS_PILLOW_HEIF = True
    except Exception:
        _HAS_PILLOW_HEIF = False

_HAS_PILLOW_AVIF_PLUGIN = False
if _HAS_PILLOW:
    try:
        import pillow_avif  # type: ignore[import-not-found]  # noqa: F401

        _HAS_PILLOW_AVIF_PLUGIN = True
    except Exception:
        _HAS_PILLOW_AVIF_PLUGIN = False


# ---------------------------------------------------------------------------
# Exceptions (mapped cleanly to HTTP status codes by server.py)
# ---------------------------------------------------------------------------

class MediaError(Exception):
    """Base error for media probing, validation, and transformation."""

    status_code: int = 500

    def __init__(
        self,
        message: str,
        *,
        status_code: Optional[int] = None,
        code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        if status_code is not None:
            self.status_code = int(status_code)
        self.code = code or self.__class__.__name__
        self.details = details or {}


class MediaValidationError(MediaError):
    """Invalid input bytes, bomb guard, corrupt container (422) or bad spec (400)."""

    status_code: int = 422

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 422,
        code: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message, status_code=status_code, code=code, details=details)


class UnsupportedCodecError(MediaError):
    """Unsupported media container or codec (HTTP 415)."""

    status_code: int = 415


class CapabilityUnavailableError(MediaError):
    """Required native/optional encoder or tool is absent (HTTP 501)."""

    status_code: int = 501


# ---------------------------------------------------------------------------
# Data Contracts (§3.1 & §3.2)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class MediaProbeResult:
    modality: Literal["image", "video", "audio", "model3d", "vector", "document", "unknown"]
    mime_type: str
    ext: str
    size_bytes: int
    sha256: str
    # Raster / Video dimensions (post-EXIF / post-display-rotation)
    width: Optional[int] = None
    height: Optional[int] = None
    aspect_ratio: Optional[float] = None
    exif_orientation: int = 1
    has_alpha: bool = False
    is_animated: bool = False
    frame_count: int = 1
    # Video / Audio streams
    duration_sec: Optional[float] = None
    fps: Optional[float] = None
    video_codec: Optional[str] = None
    audio_codec: Optional[str] = None
    sample_rate: Optional[int] = None
    channels: Optional[int] = None
    lufs_integrated: Optional[float] = None
    waveform_peaks: Optional[List[float]] = None
    # 3D Mesh (.glb/.gltf/.obj/.stl/.ply/.spz)
    vertex_count: Optional[int] = None
    bounds_min: Optional[List[float]] = None
    bounds_max: Optional[List[float]] = None
    max_texture_px: Optional[int] = None
    is_rigged: bool = False
    draco_compressed: bool = False
    splat_sh_degree: Optional[int] = None
    # Vector / Document (.dxf / .pdf)
    dxf_segment_count: Optional[int] = None
    dxf_circle_count: Optional[int] = None
    pdf_page_count: Optional[int] = None
    pdf_page_size_pt: Optional[List[float]] = None
    warnings: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["warnings"] = list(self.warnings)
        return d


@dataclass
class MediaTransformSpec:
    target_width: Optional[int] = None
    target_height: Optional[int] = None
    scale_factor: Optional[float] = None
    aspect_mode: Literal["original", "preset", "free"] = "original"
    aspect_ratio: Optional[str] = None
    fit_mode: Literal["contain", "cover", "fill", "pad"] = "contain"
    pad_color: str = "#00000000"
    crop_norm: Optional[Dict[str, float]] = None
    resample_filter: Literal["lanczos", "bicubic", "bilinear", "nearest"] = "lanczos"
    upscale_policy: Literal["allow_warn", "clamp_to_source", "reject"] = "allow_warn"
    output_format: Optional[str] = None
    quality: int = 90
    strip_exif: bool = True
    preserve_icc: bool = True
    video_fps: Optional[int] = None
    video_even_align: int = 2
    trim_start_sec: Optional[float] = None
    trim_end_sec: Optional[float] = None
    audio_sample_rate: Optional[int] = None
    audio_channels: Optional[int] = None
    audio_lufs: Optional[float] = None
    audio_tempo: Optional[float] = None
    mesh_scale: Optional[List[float]] = None
    mesh_target_height_m: Optional[float] = None
    mesh_max_texture_px: Optional[int] = None
    mesh_pot_textures: bool = False
    dxf_unit_scale: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def spec_sha256(self) -> str:
        payload = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "MediaTransformSpec":
        if data is None:
            return cls()
        if not isinstance(data, dict):
            raise MediaValidationError("Transform spec must be a JSON object.", status_code=400)

        def _opt_int(val: Any, name: str) -> Optional[int]:
            if val is None or val == "":
                return None
            if isinstance(val, bool):
                raise MediaValidationError(f"{name} must be an integer, got boolean.", status_code=400)
            if isinstance(val, float):
                if not math.isfinite(val) or not val.is_integer():
                    raise MediaValidationError(f"{name} must be a finite integer.", status_code=400)
                return int(val)
            try:
                return int(val)
            except (TypeError, ValueError) as exc:
                raise MediaValidationError(f"{name} must be an integer.", status_code=400) from exc

        def _opt_float(val: Any, name: str) -> Optional[float]:
            if val is None or val == "":
                return None
            if isinstance(val, bool):
                raise MediaValidationError(f"{name} must be a number, got boolean.", status_code=400)
            try:
                f = float(val)
            except (TypeError, ValueError) as exc:
                raise MediaValidationError(f"{name} must be a finite number.", status_code=400) from exc
            if not math.isfinite(f):
                raise MediaValidationError(f"{name} must be finite (no NaN/Infinity).", status_code=400)
            return f

        crop_raw = data.get("crop_norm")
        crop_norm: Optional[Dict[str, float]] = None
        if crop_raw is not None:
            if not isinstance(crop_raw, dict):
                raise MediaValidationError("crop_norm must be an object {x, y, w, h}.", status_code=400)
            crop_norm = {}
            for k in ("x", "y", "w", "h"):
                if k not in crop_raw:
                    raise MediaValidationError(f"crop_norm missing required key '{k}'.", status_code=400)
                v = _opt_float(crop_raw[k], f"crop_norm.{k}")
                assert v is not None
                crop_norm[k] = v

        mesh_scale_raw = data.get("mesh_scale")
        mesh_scale: Optional[List[float]] = None
        if mesh_scale_raw is not None:
            if isinstance(mesh_scale_raw, (int, float)) and not isinstance(mesh_scale_raw, bool):
                sv = _opt_float(mesh_scale_raw, "mesh_scale")
                assert sv is not None
                mesh_scale = [sv, sv, sv]
            elif isinstance(mesh_scale_raw, (list, tuple)) and len(mesh_scale_raw) == 3:
                mesh_scale = [
                    float(_opt_float(mesh_scale_raw[i], f"mesh_scale[{i}]"))  # type: ignore[arg-type]
                    for i in range(3)
                ]
            else:
                raise MediaValidationError(
                    "mesh_scale must be a 3-element list [sx, sy, sz] or scalar.",
                    status_code=400,
                )

        qual_val = data.get("quality", 90)
        quality = _opt_int(qual_val, "quality")
        if quality is None:
            quality = 90

        even_val = data.get("video_even_align", 2)
        video_even_align = _opt_int(even_val, "video_even_align")
        if video_even_align is None:
            video_even_align = 2

        out_fmt = data.get("output_format")
        if out_fmt is not None:
            out_fmt = str(out_fmt).strip().lstrip(".").lower() or None

        aspect_ratio = data.get("aspect_ratio")
        if aspect_ratio is not None:
            aspect_ratio = str(aspect_ratio).strip() or None

        return cls(
            target_width=_opt_int(data.get("target_width"), "target_width"),
            target_height=_opt_int(data.get("target_height"), "target_height"),
            scale_factor=_opt_float(data.get("scale_factor"), "scale_factor"),
            aspect_mode=str(data.get("aspect_mode") or "original").strip().lower(),  # type: ignore[arg-type]
            aspect_ratio=aspect_ratio,
            fit_mode=str(data.get("fit_mode") or "contain").strip().lower(),  # type: ignore[arg-type]
            pad_color=str(data.get("pad_color") or "#00000000").strip(),
            crop_norm=crop_norm,
            resample_filter=str(data.get("resample_filter") or "lanczos").strip().lower(),  # type: ignore[arg-type]
            upscale_policy=str(data.get("upscale_policy") or "allow_warn").strip().lower(),  # type: ignore[arg-type]
            output_format=out_fmt,
            quality=quality,
            strip_exif=bool(data.get("strip_exif", True)),
            preserve_icc=bool(data.get("preserve_icc", True)),
            video_fps=_opt_int(data.get("video_fps"), "video_fps"),
            video_even_align=video_even_align,
            trim_start_sec=_opt_float(data.get("trim_start_sec"), "trim_start_sec"),
            trim_end_sec=_opt_float(data.get("trim_end_sec"), "trim_end_sec"),
            audio_sample_rate=_opt_int(data.get("audio_sample_rate"), "audio_sample_rate"),
            audio_channels=_opt_int(data.get("audio_channels"), "audio_channels"),
            audio_lufs=_opt_float(data.get("audio_lufs"), "audio_lufs"),
            audio_tempo=_opt_float(data.get("audio_tempo"), "audio_tempo"),
            mesh_scale=mesh_scale,
            mesh_target_height_m=_opt_float(data.get("mesh_target_height_m"), "mesh_target_height_m"),
            mesh_max_texture_px=_opt_int(data.get("mesh_max_texture_px"), "mesh_max_texture_px"),
            mesh_pot_textures=bool(data.get("mesh_pot_textures", False)),
            dxf_unit_scale=_opt_float(data.get("dxf_unit_scale"), "dxf_unit_scale"),
        )


def _check_finite_positive(val: Optional[Union[int, float]], name: str) -> None:
    if val is None:
        return
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise MediaValidationError(f"{name} must be numeric.", status_code=400)
    if not math.isfinite(float(val)) or float(val) <= 0.0:
        raise MediaValidationError(f"{name} must be finite and > 0.", status_code=400)


def _parse_aspect_ratio_str(ratio_str: str) -> float:
    s = ratio_str.strip()
    if ":" in s:
        parts = s.split(":", 1)
        try:
            a = float(parts[0].strip())
            b = float(parts[1].strip())
        except ValueError as exc:
            raise MediaValidationError(f"Invalid aspect_ratio '{ratio_str}'.", status_code=400) from exc
        if not math.isfinite(a) or not math.isfinite(b) or a <= 0 or b <= 0:
            raise MediaValidationError(f"Invalid aspect_ratio '{ratio_str}'.", status_code=400)
        return a / b
    try:
        r = float(s)
    except ValueError as exc:
        raise MediaValidationError(f"Invalid aspect_ratio '{ratio_str}'.", status_code=400) from exc
    if not math.isfinite(r) or r <= 0:
        raise MediaValidationError(f"Invalid aspect_ratio '{ratio_str}'.", status_code=400)
    return r


def _parse_rgba_hex(color_str: str) -> Tuple[int, int, int, int]:
    s = (color_str or "#00000000").strip()
    if not s.startswith("#"):
        raise MediaValidationError(f"pad_color '{color_str}' must be #RRGGBB or #RRGGBBAA.", status_code=400)
    hex_part = s[1:]
    if len(hex_part) == 6:
        hex_part += "ff"
    elif len(hex_part) != 8:
        raise MediaValidationError(f"pad_color '{color_str}' must be #RRGGBB or #RRGGBBAA.", status_code=400)
    try:
        r = int(hex_part[0:2], 16)
        g = int(hex_part[2:4], 16)
        b = int(hex_part[4:6], 16)
        a = int(hex_part[6:8], 16)
    except ValueError as exc:
        raise MediaValidationError(f"Invalid hex in pad_color '{color_str}'.", status_code=400) from exc
    return (r, g, b, a)


def validate_transform_spec(
    spec: MediaTransformSpec,
    *,
    modality: Optional[str] = None,
) -> MediaTransformSpec:
    """Validate MediaTransformSpec fields and raise HTTP 400 MediaValidationError on violations."""
    is_video = modality == "video" or (spec.output_format or "").lower() in ("mp4", "webm", "mov", "mkv")
    max_dim = MAX_VIDEO_DIM if is_video else MAX_RASTER_DIM

    for name, val in (
        ("target_width", spec.target_width),
        ("target_height", spec.target_height),
        ("scale_factor", spec.scale_factor),
        ("mesh_target_height_m", spec.mesh_target_height_m),
        ("mesh_max_texture_px", spec.mesh_max_texture_px),
        ("dxf_unit_scale", spec.dxf_unit_scale),
    ):
        _check_finite_positive(val, name)

    if spec.target_width is not None:
        if spec.target_width < MIN_DIM or spec.target_width > max_dim:
            raise MediaValidationError(
                f"target_width {spec.target_width} outside [{MIN_DIM}, {max_dim}].",
                status_code=400,
            )
    if spec.target_height is not None:
        if spec.target_height < MIN_DIM or spec.target_height > max_dim:
            raise MediaValidationError(
                f"target_height {spec.target_height} outside [{MIN_DIM}, {max_dim}].",
                status_code=400,
            )
    if spec.target_width is not None and spec.target_height is not None:
        if spec.target_width * spec.target_height > MAX_OUTPUT_PIXELS:
            raise MediaValidationError(
                f"Target output pixel area exceeds MAX_OUTPUT_PIXELS ({MAX_OUTPUT_PIXELS}).",
                status_code=400,
            )

    if spec.mesh_scale is not None:
        if not isinstance(spec.mesh_scale, (list, tuple)) or len(spec.mesh_scale) != 3:
            raise MediaValidationError("mesh_scale must have 3 elements [sx, sy, sz].", status_code=400)
        for idx, sv in enumerate(spec.mesh_scale):
            _check_finite_positive(sv, f"mesh_scale[{idx}]")

    if spec.aspect_mode not in _VALID_ASPECT_MODES:
        raise MediaValidationError(f"Unsupported aspect_mode '{spec.aspect_mode}'.", status_code=400)
    if spec.aspect_ratio is not None:
        _parse_aspect_ratio_str(spec.aspect_ratio)

    if spec.fit_mode not in _VALID_FIT_MODES:
        raise MediaValidationError(f"Unsupported fit_mode '{spec.fit_mode}'.", status_code=400)
    _parse_rgba_hex(spec.pad_color)

    if spec.resample_filter not in _VALID_RESAMPLE_FILTERS:
        raise MediaValidationError(f"Unsupported resample_filter '{spec.resample_filter}'.", status_code=400)
    if spec.upscale_policy not in _VALID_UPSCALE_POLICIES:
        raise MediaValidationError(f"Unsupported upscale_policy '{spec.upscale_policy}'.", status_code=400)

    if spec.crop_norm is not None:
        if not isinstance(spec.crop_norm, dict):
            raise MediaValidationError("crop_norm must be a dict.", status_code=400)
        vals: Dict[str, float] = {}
        for k in ("x", "y", "w", "h"):
            if k not in spec.crop_norm:
                raise MediaValidationError(f"crop_norm missing '{k}'.", status_code=400)
            v = spec.crop_norm[k]
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
                raise MediaValidationError(f"crop_norm.{k} must be finite.", status_code=400)
            vals[k] = float(v)
        if vals["x"] < 0.0 or vals["y"] < 0.0 or vals["w"] <= 0.0 or vals["h"] <= 0.0:
            raise MediaValidationError(
                "crop_norm requires x >= 0, y >= 0, w > 0, h > 0.",
                status_code=400,
            )
        if vals["x"] + vals["w"] > 1.0001 or vals["y"] + vals["h"] > 1.0001:
            raise MediaValidationError(
                "crop_norm x+w and y+h must not exceed 1.0.",
                status_code=400,
            )
        if vals["x"] + vals["w"] > 1.0:
            vals["w"] = max(1e-6, 1.0 - vals["x"])
        if vals["y"] + vals["h"] > 1.0:
            vals["h"] = max(1e-6, 1.0 - vals["y"])
        spec.crop_norm = vals

    if isinstance(spec.quality, bool) or not isinstance(spec.quality, int) or not (1 <= spec.quality <= 100):
        raise MediaValidationError("quality must be an integer in [1, 100].", status_code=400)

    if spec.video_even_align not in _VALID_EVEN_ALIGN:
        raise MediaValidationError("video_even_align must be 2, 8, or 16.", status_code=400)

    if spec.video_fps is not None:
        _check_finite_positive(spec.video_fps, "video_fps")
        if spec.video_fps > 240:
            raise MediaValidationError("video_fps exceeds 240.", status_code=400)

    if spec.trim_start_sec is not None:
        if not math.isfinite(spec.trim_start_sec) or spec.trim_start_sec < 0.0:
            raise MediaValidationError("trim_start_sec must be finite and >= 0.", status_code=400)
    if spec.trim_end_sec is not None:
        if not math.isfinite(spec.trim_end_sec) or spec.trim_end_sec <= 0.0:
            raise MediaValidationError("trim_end_sec must be finite and > 0.", status_code=400)
        if spec.trim_start_sec is not None and spec.trim_end_sec <= spec.trim_start_sec:
            raise MediaValidationError("trim_end_sec must be > trim_start_sec.", status_code=400)

    if spec.audio_sample_rate is not None:
        if not (8000 <= spec.audio_sample_rate <= 96000):
            raise MediaValidationError("audio_sample_rate must be in [8000, 96000].", status_code=400)
    if spec.audio_channels is not None:
        if spec.audio_channels not in (1, 2):
            raise MediaValidationError("audio_channels must be 1 or 2.", status_code=400)
    if spec.audio_lufs is not None:
        if not math.isfinite(spec.audio_lufs) or not (-70.0 <= spec.audio_lufs <= -1.0):
            raise MediaValidationError("audio_lufs must be finite and in [-70.0, -1.0].", status_code=400)
    if spec.audio_tempo is not None:
        if not math.isfinite(spec.audio_tempo) or not (0.25 <= spec.audio_tempo <= 4.0):
            raise MediaValidationError("audio_tempo must be finite and in [0.25, 4.0].", status_code=400)

    return spec


# ---------------------------------------------------------------------------
# Capability Discovery
# ---------------------------------------------------------------------------

def _find_sips() -> Optional[str]:
    if os.path.isfile("/usr/bin/sips") and os.access("/usr/bin/sips", os.X_OK):
        return "/usr/bin/sips"
    return shutil.which("sips")


def _pillow_has_avif() -> bool:
    if not _HAS_PILLOW or Image is None:
        return False
    if _HAS_PILLOW_AVIF_PLUGIN:
        return True
    try:
        if _pil_features is not None and _pil_features.check("avif"):
            return True
    except Exception:
        pass
    return "AVIF" in getattr(Image, "SAVE", {})


def _ffmpeg_encoders_text() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return ""
    try:
        res = subprocess.run(
            [ffmpeg, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=10,
            shell=False,
        )
        return res.stdout or ""
    except Exception:
        return ""


def probe_capabilities() -> Dict[str, Any]:
    """Report available media processing backends without raising."""
    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    sips_path = _find_sips()
    has_pypdfium2 = importlib.util.find_spec("pypdfium2") is not None

    has_avif = _pillow_has_avif()
    if not has_avif and ffmpeg_path:
        enc = _ffmpeg_encoders_text()
        if "libaom-av1" in enc or "libsvtav1" in enc:
            has_avif = True

    has_heif = _HAS_PILLOW_HEIF or bool(sips_path)
    if not has_heif and ffmpeg_path:
        enc = _ffmpeg_encoders_text()
        if "libheif" in enc:
            has_heif = True

    return {
        "pillow": _HAS_PILLOW,
        "pillow_version": _PILLOW_VERSION,
        "avif": has_avif,
        "heif": has_heif,
        "ffmpeg": bool(ffmpeg_path),
        "ffprobe": bool(ffprobe_path),
        "sips": bool(sips_path),
        "glb_rigger": True,
        "pypdfium2": has_pypdfium2,
    }


# ---------------------------------------------------------------------------
# Pure-Python Header Probers & Subprocess Helpers
# ---------------------------------------------------------------------------

def _guess_mime_and_ext(raw: bytes, path: str = "", mime_type: Optional[str] = None) -> Tuple[str, str]:
    ext = posixpath.splitext((path or "").strip().lower())[1]
    if not ext:
        if raw.startswith(b"\x89PNG\r\n\x1a\n"):
            ext = ".png"
        elif raw.startswith(b"\xff\xd8\xff"):
            ext = ".jpg"
        elif raw.startswith(b"GIF87a") or raw.startswith(b"GIF89a"):
            ext = ".gif"
        elif len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            ext = ".webp"
        elif len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
            ext = ".wav"
        elif raw.startswith(b"glTF"):
            ext = ".glb"
        elif raw.startswith(b"%PDF-"):
            ext = ".pdf"
        elif raw.startswith(b"fLaC"):
            ext = ".flac"
        elif raw.startswith(b"OggS"):
            ext = ".ogg"
        elif raw.startswith(b"ID3"):
            ext = ".mp3"
        elif raw.lstrip().startswith(b"<svg") or (raw.lstrip().startswith(b"<?xml") and b"<svg" in raw[:2048]):
            ext = ".svg"
        elif len(raw) >= 12 and raw[4:8] == b"ftyp":
            brand = raw[8:12]
            if brand in (b"heic", b"heix", b"hevc", b"hevx"):
                ext = ".heic"
            elif brand in (b"mif1", b"msf1"):
                ext = ".heif"
            elif brand in (b"avif", b"avis"):
                ext = ".avif"
            elif brand in (b"M4A ", b"M4B "):
                ext = ".m4a"
            elif brand == b"qt  ":
                ext = ".mov"
            else:
                ext = ".mp4"
        elif raw.startswith(b"\x1a\x45\xdf\xa3"):
            ext = ".webm" if b"webm" in raw[:128].lower() else ".mkv"
        elif raw.startswith(b"NGSP") or (raw.startswith(b"\x1f\x8b") and path.lower().endswith(".spz")):
            ext = ".spz"

    if mime_type and mime_type != "application/octet-stream":
        resolved_mime = mime_type
    elif ext in _EXTRA_MEDIA_MIMES:
        resolved_mime = _EXTRA_MEDIA_MIMES[ext]
    else:
        resolved_mime = file_inspector.guess_mime_type(path or f"file{ext}")
    return ext, resolved_mime


def _check_pixel_budget(w: Optional[int], h: Optional[int]) -> None:
    if w is not None and h is not None:
        if w <= 0 or h <= 0:
            raise MediaValidationError(f"Invalid image dimensions {w}x{h}.", status_code=422)
        if w * h > MAX_SOURCE_PIXELS:
            raise MediaValidationError(
                f"Image dimensions {w}x{h} ({w * h:,} px) exceed MAX_SOURCE_PIXELS ({MAX_SOURCE_PIXELS:,}).",
                status_code=422,
            )


def _probe_png_header(raw: bytes) -> Tuple[int, int, bool, bool]:
    if len(raw) < 24 or raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
        raise MediaValidationError("Corrupt or truncated PNG header.", status_code=422)
    w, h = struct.unpack_from(">II", raw, 16)
    color_type = raw[25] if len(raw) > 25 else 2
    has_alpha = color_type in (4, 6)
    is_animated = False
    pos = 8
    while pos + 12 <= len(raw):
        clen = struct.unpack_from(">I", raw, pos)[0]
        ctype = raw[pos + 4 : pos + 8]
        if ctype == b"tRNS":
            has_alpha = True
        elif ctype == b"acTL":
            is_animated = True
        elif ctype == b"IDAT" or ctype == b"IEND":
            break
        pos += 12 + clen
    return w, h, has_alpha, is_animated


def _parse_tiff_orientation(tiff_data: bytes) -> int:
    if len(tiff_data) < 8:
        return 1
    endian_tag = tiff_data[:2]
    if endian_tag == b"II":
        endian = "<"
    elif endian_tag == b"MM":
        endian = ">"
    else:
        return 1
    if struct.unpack_from(f"{endian}H", tiff_data, 2)[0] != 42:
        return 1
    ifd_off = struct.unpack_from(f"{endian}I", tiff_data, 4)[0]
    if ifd_off + 2 > len(tiff_data):
        return 1
    num_entries = struct.unpack_from(f"{endian}H", tiff_data, ifd_off)[0]
    for i in range(num_entries):
        entry_off = ifd_off + 2 + i * 12
        if entry_off + 12 > len(tiff_data):
            break
        tag, field_type, count = struct.unpack_from(f"{endian}HHI", tiff_data, entry_off)
        if tag == 0x0112 and field_type == 3 and count >= 1:
            orient = struct.unpack_from(f"{endian}H", tiff_data, entry_off + 8)[0]
            if 1 <= orient <= 8:
                return orient
    return 1


def _probe_jpeg_header(raw: bytes) -> Tuple[int, int, int]:
    """Return (raw_width, raw_height, exif_orientation)."""
    if len(raw) < 4 or raw[:2] != b"\xff\xd8":
        raise MediaValidationError("Corrupt JPEG header.", status_code=422)
    orientation = 1
    pos = 2
    n = len(raw)
    sof_markers = {
        0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
        0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF,
    }
    while pos + 2 <= n:
        if raw[pos] != 0xFF:
            pos += 1
            continue
        while pos < n and raw[pos] == 0xFF:
            pos += 1
        if pos >= n:
            break
        marker = raw[pos]
        pos += 1
        if marker in (0xD8, 0xD9, 0x00) or (0xD0 <= marker <= 0xD7):
            continue
        if marker == 0xDA:  # SOS
            break
        if pos + 2 > n:
            break
        seg_len = struct.unpack_from(">H", raw, pos)[0]
        if seg_len < 2 or pos + seg_len > n:
            break
        seg_data = raw[pos + 2 : pos + seg_len]
        if marker == 0xE1 and seg_data.startswith(b"Exif\x00\x00"):
            orientation = _parse_tiff_orientation(seg_data[6:])
        elif marker in sof_markers and len(seg_data) >= 5:
            h, w = struct.unpack_from(">HH", seg_data, 1)
            return w, h, orientation
        pos += seg_len
    raise MediaValidationError("Truncated or invalid JPEG frame header.", status_code=422)


def _probe_webp_header(raw: bytes) -> Tuple[int, int, bool, bool, int]:
    if len(raw) < 20 or raw[:4] != b"RIFF" or raw[8:12] != b"WEBP":
        raise MediaValidationError("Corrupt WebP header.", status_code=422)
    chunk = raw[12:16]
    has_alpha = False
    is_animated = False
    frames = 1
    if chunk == b"VP8X" and len(raw) >= 30:
        flags = raw[20]
        has_alpha = bool(flags & 0x10)
        is_animated = bool(flags & 0x02)
        w = 1 + int.from_bytes(raw[24:27], "little")
        h = 1 + int.from_bytes(raw[27:30], "little")
        if is_animated:
            anmf_count = raw[30:].count(b"ANMF")
            frames = max(1, anmf_count)
        return w, h, has_alpha, is_animated, frames
    if chunk == b"VP8L" and len(raw) >= 25 and raw[20] == 0x2F:
        bits = struct.unpack_from("<I", raw, 21)[0]
        w = (bits & 0x3FFF) + 1
        h = ((bits >> 14) & 0x3FFF) + 1
        has_alpha = bool((bits >> 28) & 1)
        return w, h, has_alpha, False, 1
    if chunk == b"VP8 " and len(raw) >= 30 and raw[23:26] == b"\x9d\x01\x2a":
        w_raw, h_raw = struct.unpack_from("<HH", raw, 26)
        return (w_raw & 0x3FFF), (h_raw & 0x3FFF), False, False, 1
    raise MediaValidationError("Unsupported or corrupt WebP bitstream.", status_code=422)


def _probe_gif_header(raw: bytes) -> Tuple[int, int, int, bool]:
    if len(raw) < 13 or raw[:6] not in (b"GIF87a", b"GIF89a"):
        raise MediaValidationError("Corrupt GIF header.", status_code=422)
    w, h = struct.unpack_from("<HH", raw, 6)
    packed = raw[10]
    has_gct = bool(packed & 0x80)
    gct_size = 3 * (1 << ((packed & 0x07) + 1)) if has_gct else 0
    pos = 13 + gct_size
    frames = 0
    has_alpha = False
    n = len(raw)

    def _skip_subblocks(idx: int) -> int:
        while idx < n:
            sz = raw[idx]
            idx += 1
            if sz == 0:
                return idx
            idx += sz
        return n

    while pos < n:
        blk = raw[pos]
        pos += 1
        if blk == 0x3B:  # trailer
            break
        if blk == 0x21:  # extension
            if pos >= n:
                break
            label = raw[pos]
            pos += 1
            if label == 0xF9 and pos + 5 <= n:
                # Graphic Control Extension: bit 0 is transparent color flag
                blk_sz = raw[pos]
                if blk_sz >= 4 and (raw[pos + 1] & 0x01):
                    has_alpha = True
            pos = _skip_subblocks(pos)
        elif blk == 0x2C:  # image descriptor
            frames += 1
            if pos + 9 > n:
                break
            l_packed = raw[pos + 8]
            pos += 9
            if l_packed & 0x80:
                pos += 3 * (1 << ((l_packed & 0x07) + 1))
            if pos < n:
                pos += 1  # LZW min code size
            pos = _skip_subblocks(pos)
        else:
            break
    frames = max(1, frames)
    return w, h, frames, has_alpha


def _parse_svg_length(val: Optional[str]) -> Optional[float]:
    if not val:
        return None
    m = re.match(r"^\s*([+-]?(?:\d+\.?\d*|\.\d+))\s*(px|pt|cm|mm|in|pc)?\s*$", val, re.IGNORECASE)
    if not m:
        return None
    num = float(m.group(1))
    unit = (m.group(2) or "px").lower()
    scale = {"px": 1.0, "pt": 96.0 / 72.0, "pc": 16.0, "in": 96.0, "cm": 96.0 / 2.54, "mm": 96.0 / 25.4}.get(unit, 1.0)
    return num * scale


def _parse_svg_root_defused(raw: bytes) -> ET.Element:
    txt = raw.decode("utf-8", errors="replace").lstrip("\ufeff \t\r\n")
    if not txt:
        raise MediaValidationError("Empty SVG document.", status_code=422)
    upper = txt.upper()
    if "<!ENTITY" in upper:
        raise MediaValidationError("SVG contains forbidden ENTITY declaration.", status_code=422)
    if "<!DOCTYPE" in upper:
        raise MediaValidationError("SVG contains forbidden DOCTYPE declaration.", status_code=422)
    try:
        root = ET.fromstring(txt)
    except ET.ParseError as exc:
        raise MediaValidationError(f"Malformed SVG XML: {exc}", status_code=422) from exc
    local_tag = root.tag.split("}", 1)[-1].lower()
    if local_tag != "svg":
        raise MediaValidationError("XML root element is not <svg>.", status_code=422)
    return root


def _probe_svg_dims(root: ET.Element) -> Tuple[Optional[int], Optional[int]]:
    w_f = _parse_svg_length(root.attrib.get("width"))
    h_f = _parse_svg_length(root.attrib.get("height"))
    vb = root.attrib.get("viewBox") or root.attrib.get("viewbox")
    vb_vals: Optional[List[float]] = None
    if vb:
        parts = re.split(r"[\s,]+", vb.strip())
        if len(parts) == 4:
            try:
                vb_vals = [float(p) for p in parts]
            except ValueError:
                vb_vals = None
    if w_f is None and vb_vals and vb_vals[2] > 0:
        w_f = vb_vals[2]
    if h_f is None and vb_vals and vb_vals[3] > 0:
        h_f = vb_vals[3]
    w = max(1, int(round(w_f))) if w_f and w_f > 0 else None
    h = max(1, int(round(h_f))) if h_f and h_f > 0 else None
    return w, h


def _bucket_peaks_from_samples(samples: Sequence[float], buckets: int = 128) -> List[float]:
    if not samples:
        return [0.0] * buckets
    n = len(samples)
    peaks: List[float] = []
    for i in range(buckets):
        start = int(i * n / buckets)
        end = int((i + 1) * n / buckets)
        if end <= start:
            end = min(n, start + 1)
        m = 0.0
        for v in samples[start:end]:
            av = abs(v)
            if av > m:
                m = av
        peaks.append(round(min(1.0, m), 4))
    return peaks


def _probe_wav_meta(raw: bytes) -> Dict[str, Any]:
    if len(raw) < 44 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise MediaValidationError("Corrupt WAV header.", status_code=422)
    try:
        with wave.open(io.BytesIO(raw), "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            nf = wf.getnframes()
            dur = round(nf / float(sr), 4) if sr > 0 else 0.0
            frames = wf.readframes(min(nf, sr * 120))
    except wave.Error as exc:
        raise MediaValidationError(f"Unsupported or corrupt WAV stream: {exc}", status_code=422) from exc

    peaks: List[float] = [0.0] * 128
    if frames and ch > 0 and sw in (1, 2, 3, 4):
        step_frames = max(1, (len(frames) // (ch * sw)) // 8192)
        stride = ch * sw * step_frames
        norm_samples: List[float] = []
        if sw == 1:
            for off in range(0, len(frames) - sw + 1, stride):
                val = (frames[off] - 128) / 128.0
                norm_samples.append(abs(val))
        elif sw == 2:
            for off in range(0, len(frames) - 1, stride):
                val = struct.unpack_from("<h", frames, off)[0] / 32768.0
                norm_samples.append(abs(val))
        elif sw == 3:
            for off in range(0, len(frames) - 2, stride):
                b0, b1, b2 = frames[off], frames[off + 1], frames[off + 2]
                raw_i = b0 | (b1 << 8) | (b2 << 16)
                if raw_i & 0x800000:
                    raw_i -= 0x1000000
                norm_samples.append(abs(raw_i / 8388608.0))
        elif sw == 4:
            for off in range(0, len(frames) - 3, stride):
                val = struct.unpack_from("<i", frames, off)[0] / 2147483648.0
                norm_samples.append(abs(val))
        peaks = _bucket_peaks_from_samples(norm_samples, 128)

    return {
        "channels": ch,
        "sample_rate": sr,
        "duration_sec": dur,
        "audio_codec": f"pcm_s{sw * 8}le",
        "waveform_peaks": peaks,
    }


def _probe_mp4_boxes(raw: bytes) -> Dict[str, Any]:
    """Minimal pure-Python ISO BMFF (MP4/MOV) metadata probe."""
    out: Dict[str, Any] = {}

    def _walk(start: int, end: int) -> None:
        pos = start
        while pos + 8 <= end:
            sz, btype = struct.unpack_from(">I4s", raw, pos)
            hdr = 8
            if sz == 1 and pos + 16 <= end:
                sz = struct.unpack_from(">Q", raw, pos + 8)[0]
                hdr = 16
            elif sz == 0:
                sz = end - pos
            if sz < hdr or pos + sz > end:
                break
            body_start = pos + hdr
            body_end = pos + sz
            if btype in (b"moov", b"trak", b"mdia", b"minf", b"stbl"):
                _walk(body_start, body_end)
            elif btype == b"mvhd" and body_end - body_start >= 20:
                ver = raw[body_start]
                if ver == 0 and body_end - body_start >= 20:
                    ts, dur = struct.unpack_from(">II", raw, body_start + 12)
                    if ts > 0:
                        out["duration_sec"] = round(dur / float(ts), 4)
                elif ver == 1 and body_end - body_start >= 32:
                    ts, dur = struct.unpack_from(">IQ", raw, body_start + 20)
                    if ts > 0:
                        out["duration_sec"] = round(dur / float(ts), 4)
            elif btype == b"tkhd" and body_end - body_start >= 84:
                ver = raw[body_start]
                w_off = body_start + (88 if ver == 1 else 76)
                if w_off + 8 <= body_end:
                    w_fp, h_fp = struct.unpack_from(">II", raw, w_off)
                    w = int(round(w_fp / 65536.0))
                    h = int(round(h_fp / 65536.0))
                    if w > 0 and h > 0 and "width" not in out:
                        out["width"] = w
                        out["height"] = h
            elif btype == b"stsd" and body_end - body_start >= 16:
                codec_tag = raw[body_start + 12 : body_start + 16].decode("latin1", errors="replace").strip()
                if codec_tag in ("avc1", "hvc1", "hev1", "av01", "vp09", "mp4v"):
                    out.setdefault("video_codec", codec_tag)
                elif codec_tag in ("mp4a", "Opus", "alac", "fLaC"):
                    out.setdefault("audio_codec", codec_tag)
            pos = body_end

    _walk(0, len(raw))
    return out


def _probe_spz_header(raw: bytes) -> Dict[str, Any]:
    """Parse NGSP Gaussian Splat (.spz) header (raw or gzip-compressed)."""
    data = raw
    if raw.startswith(b"\x1f\x8b"):
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
                data = gz.read(64)
        except Exception as exc:
            raise MediaValidationError(f"Corrupt gzip-compressed .spz file: {exc}", status_code=422) from exc
    if len(data) < 16 or data[:4] != b"NGSP":
        raise MediaValidationError("Invalid .spz file: missing NGSP magic header.", status_code=422)
    version, num_points = struct.unpack_from("<II", data, 4)
    sh_degree = data[12]
    fractional_bits = data[13]
    flags = data[14]
    return {
        "version": version,
        "vertex_count": num_points,
        "splat_sh_degree": sh_degree,
        "fractional_bits": fractional_bits,
        "flags": flags,
    }


def _probe_pdf_summary(raw: bytes) -> Tuple[Optional[int], Optional[List[float]]]:
    if not raw.startswith(b"%PDF-"):
        raise MediaValidationError("Invalid PDF header.", status_code=422)
    page_count: Optional[int] = None
    # Check /Pages dictionary /Count first
    pages_matches = re.findall(rb"/Type\s*/Pages\b[^>]{0,400}?/Count\s+(\d+)", raw, flags=re.DOTALL)
    if pages_matches:
        try:
            page_count = max(int(m) for m in pages_matches)
        except ValueError:
            page_count = None
    if page_count is None:
        leaf_pages = len(re.findall(rb"/Type\s*/Page(?![sA-Za-z0-9])", raw))
        if leaf_pages > 0:
            page_count = leaf_pages

    media_box: Optional[List[float]] = None
    mb_match = re.search(
        rb"/MediaBox\s*\[\s*([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s+([+-]?\d*\.?\d+)\s*\]",
        raw,
    )
    if mb_match:
        x0, y0, x1, y1 = (float(mb_match.group(i)) for i in range(1, 5))
        media_box = [round(abs(x1 - x0), 3), round(abs(y1 - y0), 3)]
    return page_count, media_box


def _run_subprocess_temp(
    args_fn,
    *,
    input_bytes: bytes,
    input_suffix: str,
    timeout: int = FFMPEG_TIMEOUT_SEC,
) -> Tuple[subprocess.CompletedProcess, Optional[bytes]]:
    """Run subprocess with shell=False inside a 0700 TemporaryDirectory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        os.chmod(tmpdir, 0o700)
        in_path = os.path.join(tmpdir, f"input{input_suffix}")
        with open(in_path, "wb") as f:
            f.write(input_bytes)
        cmd, out_path = args_fn(tmpdir, in_path)
        proc = subprocess.run(
            cmd,
            capture_output=True,
            timeout=timeout,
            shell=False,
        )
        out_bytes = None
        if out_path and os.path.isfile(out_path):
            with open(out_path, "rb") as of:
                out_bytes = of.read()
        return proc, out_bytes


def _probe_with_ffprobe(raw: bytes, ext: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """Return (ffprobe_available, parsed_json_or_none)."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return False, None
    suffix = ext if ext.startswith(".") else f".{ext or 'bin'}"

    def _build_cmd(tmpdir: str, in_path: str):
        return (
            [
                ffprobe,
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                in_path,
            ],
            None,
        )

    try:
        proc, _ = _run_subprocess_temp(_build_cmd, input_bytes=raw, input_suffix=suffix)
    except subprocess.TimeoutExpired as exc:
        raise MediaError("ffprobe timed out.", status_code=504) from exc
    if proc.returncode != 0:
        return True, None
    try:
        return True, json.loads(proc.stdout.decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return True, None


def _compute_ffmpeg_waveform_peaks(raw: bytes, ext: str, buckets: int = 128) -> Optional[List[float]]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    suffix = ext if ext.startswith(".") else f".{ext or 'bin'}"

    def _build_cmd(tmpdir: str, in_path: str):
        return (
            [
                ffmpeg,
                "-v",
                "error",
                "-i",
                in_path,
                "-vn",
                "-ac",
                "1",
                "-ar",
                "8000",
                "-f",
                "f32le",
                "-",
            ],
            None,
        )

    try:
        proc, _ = _run_subprocess_temp(_build_cmd, input_bytes=raw, input_suffix=suffix)
    except subprocess.TimeoutExpired:
        return None
    if proc.returncode != 0 or not proc.stdout:
        return None
    pcm = proc.stdout
    count = len(pcm) // 4
    if count <= 0:
        return None
    samples = struct.unpack_from(f"<{count}f", pcm, 0)
    return _bucket_peaks_from_samples(samples, buckets=buckets)


def _probe_embedded_image_dims(img_bytes: bytes) -> Optional[Tuple[int, int]]:
    try:
        if img_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            w, h, _, _ = _probe_png_header(img_bytes)
            return w, h
        if img_bytes.startswith(b"\xff\xd8\xff"):
            w, h, _ = _probe_jpeg_header(img_bytes)
            return w, h
        if len(img_bytes) >= 12 and img_bytes[:4] == b"RIFF" and img_bytes[8:12] == b"WEBP":
            w, h, _, _, _ = _probe_webp_header(img_bytes)
            return w, h
        if img_bytes[:6] in (b"GIF87a", b"GIF89a"):
            w, h, _, _ = _probe_gif_header(img_bytes)
            return w, h
    except Exception:
        pass
    if _HAS_PILLOW and Image is not None:
        try:
            with Image.open(io.BytesIO(img_bytes)) as im:
                return im.size
        except Exception:
            pass
    return None


def _decode_data_uri(uri: str) -> bytes:
    if not uri.startswith("data:"):
        raise MediaValidationError("Only embedded data: URIs are supported.", status_code=422)
    header, sep, b64_or_raw = uri.partition(",")
    if not sep:
        raise MediaValidationError("Malformed data: URI.", status_code=422)
    if ";base64" in header.lower():
        try:
            cleaned_b64 = re.sub(r"\s+", "", b64_or_raw)
            return base64.b64decode(cleaned_b64, validate=True)
        except Exception as exc:
            raise MediaValidationError(f"Malformed base64 data: URI: {exc}", status_code=422) from exc
    return urllib.parse.unquote_to_bytes(b64_or_raw)


def _probe_gltf_or_glb(gltf: Dict[str, Any], bin_data: bytearray) -> Dict[str, Any]:
    meshes = gltf.get("meshes") or []
    accessors = gltf.get("accessors") or []
    nodes = gltf.get("nodes") or []
    world_mats = _compute_world_matrices(gltf)

    draco = "KHR_draco_mesh_compression" in (gltf.get("extensionsRequired") or []) or \
            "KHR_draco_mesh_compression" in (gltf.get("extensionsUsed") or [])
    is_rigged = bool(gltf.get("skins"))

    total_verts = 0
    all_min = [float("inf"), float("inf"), float("inf")]
    all_max = [float("-inf"), float("-inf"), float("-inf")]
    has_bounds = False

    def _accumulate_prim(prim: Dict[str, Any], m_world: List[float]) -> None:
        nonlocal total_verts, has_bounds, draco, is_rigged
        if "KHR_draco_mesh_compression" in (prim.get("extensions") or {}):
            draco = True
        attrs = prim.get("attributes") or {}
        if "JOINTS_0" in attrs or "WEIGHTS_0" in attrs:
            is_rigged = True
        if "POSITION" not in attrs:
            return
        pos_idx = int(attrs["POSITION"])
        if not (0 <= pos_idx < len(accessors)):
            return
        acc = accessors[pos_idx]
        cnt = int(acc.get("count", 0))
        total_verts += cnt
        if (
            not draco
            and int(acc.get("componentType", 0)) == 5126
            and acc.get("type") == "VEC3"
            and "bufferView" in acc
            and "sparse" not in acc
            and bin_data
        ):
            try:
                pts = _read_vec3_f32(gltf, bin_data, pos_idx)
                for p in pts:
                    wp = _mat4_transform_point(m_world, p)
                    for axis in range(3):
                        if wp[axis] < all_min[axis]:
                            all_min[axis] = wp[axis]
                        if wp[axis] > all_max[axis]:
                            all_max[axis] = wp[axis]
                    has_bounds = True
                return
            except Exception:
                pass
        if "min" in acc and "max" in acc and len(acc["min"]) == 3 and len(acc["max"]) == 3:
            mn = acc["min"]
            mx = acc["max"]
            corners = [
                (mn[0], mn[1], mn[2]), (mx[0], mn[1], mn[2]),
                (mn[0], mx[1], mn[2]), (mx[0], mx[1], mn[2]),
                (mn[0], mn[1], mx[2]), (mx[0], mn[1], mx[2]),
                (mn[0], mx[1], mx[2]), (mx[0], mx[1], mx[2]),
            ]
            for c in corners:
                wc = _mat4_transform_point(m_world, c)
                for axis in range(3):
                    if wc[axis] < all_min[axis]:
                        all_min[axis] = wc[axis]
                    if wc[axis] > all_max[axis]:
                        all_max[axis] = wc[axis]
            has_bounds = True

    visited_meshes = set()
    for n_idx, node in enumerate(nodes):
        if "mesh" in node:
            m_idx = int(node["mesh"])
            visited_meshes.add(m_idx)
            if 0 <= m_idx < len(meshes):
                m_world = world_mats.get(n_idx, _mat4_identity())
                for prim in meshes[m_idx].get("primitives") or []:
                    _accumulate_prim(prim, m_world)
    for m_idx, mesh in enumerate(meshes):
        if m_idx not in visited_meshes:
            for prim in mesh.get("primitives") or []:
                _accumulate_prim(prim, _mat4_identity())

    max_tex: Optional[int] = None
    bvs = gltf.get("bufferViews") or []
    for img in gltf.get("images") or []:
        img_bytes: Optional[bytes] = None
        if "bufferView" in img:
            bv_idx = int(img["bufferView"])
            if 0 <= bv_idx < len(bvs):
                bv = bvs[bv_idx]
                off = int(bv.get("byteOffset", 0))
                ln = int(bv.get("byteLength", 0))
                img_bytes = bytes(bin_data[off : off + ln])
        elif isinstance(img.get("uri"), str) and img["uri"].startswith("data:"):
            try:
                img_bytes = _decode_data_uri(img["uri"])
            except Exception:
                img_bytes = None
        if img_bytes:
            dims = _probe_embedded_image_dims(img_bytes)
            if dims:
                m_dim = max(dims[0], dims[1])
                max_tex = m_dim if max_tex is None else max(max_tex, m_dim)

    return {
        "vertex_count": total_verts,
        "bounds_min": [round(v, 6) for v in all_min] if has_bounds else None,
        "bounds_max": [round(v, 6) for v in all_max] if has_bounds else None,
        "max_texture_px": max_tex,
        "is_rigged": is_rigged,
        "draco_compressed": draco,
    }


# ---------------------------------------------------------------------------
# Public Probe Function
# ---------------------------------------------------------------------------

def probe_media_bytes(
    raw: bytes,
    path: str = "",
    mime_type: Optional[str] = None,
) -> MediaProbeResult:
    """Probe any media asset (raster, video, audio, 3D, vector, PDF) safely."""
    if not raw:
        raise MediaValidationError("Empty (0-byte) media payload.", status_code=422)

    sha256 = hashlib.sha256(raw).hexdigest()
    size_bytes = len(raw)
    ext, resolved_mime = _guess_mime_and_ext(raw, path=path, mime_type=mime_type)
    warnings: List[str] = []

    # ---- Vector: .dxf ----
    if ext == ".dxf":
        dxf_info = file_inspector._inspect_dxf(raw)
        segs = dxf_info.get("segments") or []
        circs = dxf_info.get("circles") or []
        seg_count = int(dxf_info.get("segment_count", len(segs)))
        circ_count = int(dxf_info.get("circle_count", len(circs)))
        bounds = dxf_info.get("bounds") or [0.0, 0.0, 100.0, 100.0]
        return MediaProbeResult(
            modality="vector",
            mime_type=resolved_mime,
            ext=ext,
            size_bytes=size_bytes,
            sha256=sha256,
            bounds_min=[float(bounds[0]), float(bounds[1]), 0.0],
            bounds_max=[float(bounds[2]), float(bounds[3]), 0.0],
            dxf_segment_count=seg_count,
            dxf_circle_count=circ_count,
            warnings=tuple(warnings),
        )

    # ---- Document: .pdf ----
    if ext == ".pdf" or raw.startswith(b"%PDF-"):
        page_count, page_size = _probe_pdf_summary(raw)
        return MediaProbeResult(
            modality="document",
            mime_type="application/pdf",
            ext=".pdf",
            size_bytes=size_bytes,
            sha256=sha256,
            pdf_page_count=page_count,
            pdf_page_size_pt=page_size,
            warnings=tuple(warnings),
        )

    # ---- 3D Models ----
    if ext in _MODEL3D_EXTS or raw.startswith(b"glTF") or raw.startswith(b"NGSP"):
        if ext == ".spz" or raw.startswith(b"NGSP"):
            spz = _probe_spz_header(raw)
            return MediaProbeResult(
                modality="model3d",
                mime_type=resolved_mime,
                ext=".spz",
                size_bytes=size_bytes,
                sha256=sha256,
                vertex_count=spz["vertex_count"],
                splat_sh_degree=spz["splat_sh_degree"],
                warnings=tuple(warnings),
            )
        if ext == ".glb" or raw.startswith(b"glTF"):
            try:
                gltf, bin_data = parse_glb(raw)
            except ValueError as exc:
                raise MediaValidationError(f"Invalid GLB container: {exc}", status_code=422) from exc
            info = _probe_gltf_or_glb(gltf, bin_data)
            return MediaProbeResult(
                modality="model3d",
                mime_type="model/gltf-binary",
                ext=".glb",
                size_bytes=size_bytes,
                sha256=sha256,
                vertex_count=info["vertex_count"],
                bounds_min=info["bounds_min"],
                bounds_max=info["bounds_max"],
                max_texture_px=info["max_texture_px"],
                is_rigged=info["is_rigged"],
                draco_compressed=info["draco_compressed"],
                warnings=tuple(warnings),
            )
        if ext == ".gltf":
            try:
                gltf = json.loads(raw.decode("utf-8"))
            except Exception as exc:
                raise MediaValidationError(f"Invalid glTF JSON: {exc}", status_code=422) from exc
            bin_data = bytearray()
            buffers = gltf.get("buffers") or []
            if buffers and isinstance(buffers[0].get("uri"), str) and buffers[0]["uri"].startswith("data:"):
                try:
                    bin_data = bytearray(_decode_data_uri(buffers[0]["uri"]))
                except Exception:
                    pass
            info = _probe_gltf_or_glb(gltf, bin_data)
            return MediaProbeResult(
                modality="model3d",
                mime_type="model/gltf+json",
                ext=".gltf",
                size_bytes=size_bytes,
                sha256=sha256,
                vertex_count=info["vertex_count"],
                bounds_min=info["bounds_min"],
                bounds_max=info["bounds_max"],
                max_texture_px=info["max_texture_px"],
                is_rigged=info["is_rigged"],
                draco_compressed=info["draco_compressed"],
                warnings=tuple(warnings),
            )
        if ext in (".obj", ".stl", ".ply"):
            try:
                glb_bytes = file_inspector.mesh_bytes_to_glb(raw, ext)
                gltf, bin_data = parse_glb(glb_bytes)
                info = _probe_gltf_or_glb(gltf, bin_data)
            except Exception as exc:
                raise MediaValidationError(f"Invalid {ext} mesh: {exc}", status_code=422) from exc
            return MediaProbeResult(
                modality="model3d",
                mime_type=resolved_mime,
                ext=ext,
                size_bytes=size_bytes,
                sha256=sha256,
                vertex_count=info["vertex_count"],
                bounds_min=info["bounds_min"],
                bounds_max=info["bounds_max"],
                warnings=tuple(warnings),
            )

    # ---- SVG ----
    if ext == ".svg" or resolved_mime == "image/svg+xml":
        root = _parse_svg_root_defused(raw)
        w, h = _probe_svg_dims(root)
        ar = round(w / float(h), 6) if (w and h and h > 0) else None
        return MediaProbeResult(
            modality="image",
            mime_type="image/svg+xml",
            ext=".svg",
            size_bytes=size_bytes,
            sha256=sha256,
            width=w,
            height=h,
            aspect_ratio=ar,
            has_alpha=True,
            warnings=tuple(warnings),
        )

    # ---- Raster Images ----
    if ext in _IMAGE_EXTS or resolved_mime.startswith("image/"):
        w: Optional[int] = None
        h: Optional[int] = None
        orientation = 1
        has_alpha = False
        is_animated = False
        frame_count = 1

        # 1. Pure-Python header pre-check (guards decompression bombs BEFORE Pillow decode)
        if ext == ".png" or raw.startswith(b"\x89PNG\r\n\x1a\n"):
            w, h, has_alpha, is_animated = _probe_png_header(raw)
            _check_pixel_budget(w, h)
        elif ext in (".jpg", ".jpeg") or raw.startswith(b"\xff\xd8\xff"):
            w, h, orientation = _probe_jpeg_header(raw)
            _check_pixel_budget(w, h)
            if orientation in (5, 6, 7, 8):
                w, h = h, w
        elif ext == ".webp" or (len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"):
            w, h, has_alpha, is_animated, frame_count = _probe_webp_header(raw)
            _check_pixel_budget(w, h)
        elif ext == ".gif" or raw[:6] in (b"GIF87a", b"GIF89a"):
            w, h, frame_count, has_alpha = _probe_gif_header(raw)
            is_animated = frame_count > 1
            _check_pixel_budget(w, h)

        # 2. Enrich via Pillow when available (or handle BMP/TIFF/AVIF/HEIC)
        if _HAS_PILLOW and Image is not None and ext not in (".heic", ".heif"):
            try:
                with Image.open(io.BytesIO(raw)) as im:
                    pw, ph = im.size
                    _check_pixel_budget(pw, ph)
                    exif = im.getexif()
                    if exif:
                        orient_val = exif.get(274, 1)
                        if isinstance(orient_val, int) and 1 <= orient_val <= 8:
                            orientation = orient_val
                    if orientation in (5, 6, 7, 8):
                        w, h = ph, pw
                    else:
                        w, h = pw, ph
                    has_alpha = has_alpha or ("A" in im.getbands()) or ("transparency" in im.info)
                    n_frames = int(getattr(im, "n_frames", 1) or 1)
                    frame_count = max(frame_count, n_frames)
                    is_animated = is_animated or bool(getattr(im, "is_animated", False)) or frame_count > 1
            except MediaValidationError:
                raise
            except Image.DecompressionBombError as exc:
                raise MediaValidationError(f"Image exceeds pixel limit: {exc}", status_code=422) from exc
            except Exception as exc:
                if ext not in (".avif",):
                    raise MediaValidationError(f"Corrupt or unreadable image ({ext}): {exc}", status_code=422) from exc

        # 3. HEIC / AVIF fallback via ffprobe / sips if dimensions still unknown
        if (w is None or h is None) and ext in (".heic", ".heif", ".avif"):
            _, fp = _probe_with_ffprobe(raw, ext)
            if fp:
                for st in fp.get("streams") or []:
                    if st.get("codec_type") == "video":
                        sw = st.get("width")
                        sh = st.get("height")
                        if sw and sh:
                            w, h = int(sw), int(sh)
                            _check_pixel_budget(w, h)
                            break
            if (w is None or h is None) and ext in (".heic", ".heif"):
                sips = _find_sips()
                if sips:
                    def _sips_cmd(tmpdir: str, in_path: str):
                        return ([sips, "-g", "pixelWidth", "-g", "pixelHeight", in_path], None)
                    try:
                        proc, _ = _run_subprocess_temp(_sips_cmd, input_bytes=raw, input_suffix=ext)
                        txt = proc.stdout.decode("utf-8", errors="replace")
                        mw = re.search(r"pixelWidth:\s*(\d+)", txt)
                        mh = re.search(r"pixelHeight:\s*(\d+)", txt)
                        if mw and mh:
                            w, h = int(mw.group(1)), int(mh.group(1))
                            _check_pixel_budget(w, h)
                    except Exception:
                        pass

        ar = round(w / float(h), 6) if (w and h and h > 0) else None
        return MediaProbeResult(
            modality="image",
            mime_type=resolved_mime,
            ext=ext or ".bin",
            size_bytes=size_bytes,
            sha256=sha256,
            width=w,
            height=h,
            aspect_ratio=ar,
            exif_orientation=orientation,
            has_alpha=has_alpha,
            is_animated=is_animated,
            frame_count=frame_count,
            warnings=tuple(warnings),
        )

    # ---- Video ----
    if ext in _VIDEO_EXTS or resolved_mime.startswith("video/"):
        w = None
        h = None
        dur = None
        fps = None
        vcodec = None
        acodec = None
        sr = None
        ch = None
        peaks = None

        has_ffprobe, fp = _probe_with_ffprobe(raw, ext)
        if has_ffprobe and fp is None:
            raise MediaValidationError(f"Corrupt or unreadable {ext} video stream.", status_code=422)
        if fp:
            fmt = fp.get("format") or {}
            if fmt.get("duration") is not None:
                try:
                    dur = round(float(fmt["duration"]), 4)
                except ValueError:
                    pass
            for st in fp.get("streams") or []:
                ctype = st.get("codec_type")
                if ctype == "video" and vcodec is None:
                    vcodec = st.get("codec_name")
                    sw = st.get("width")
                    sh = st.get("height")
                    rot = 0
                    tags = st.get("tags") or {}
                    if "rotate" in tags:
                        try:
                            rot = int(float(tags["rotate"])) % 360
                        except ValueError:
                            pass
                    for sd in st.get("side_data_list") or []:
                        if "rotation" in sd:
                            try:
                                rot = int(round(abs(float(sd["rotation"])))) % 360
                            except ValueError:
                                pass
                    if sw and sh:
                        w, h = int(sw), int(sh)
                        if rot in (90, 270):
                            w, h = h, w
                    fr = st.get("avg_frame_rate") or st.get("r_frame_rate")
                    if fr and "/" in fr:
                        num, den = fr.split("/", 1)
                        try:
                            d_f = float(den)
                            if d_f > 0:
                                fps = round(float(num) / d_f, 4)
                        except ValueError:
                            pass
                    if dur is None and st.get("duration") is not None:
                        try:
                            dur = round(float(st["duration"]), 4)
                        except ValueError:
                            pass
                elif ctype == "audio" and acodec is None:
                    acodec = st.get("codec_name")
                    if st.get("sample_rate"):
                        sr = int(st["sample_rate"])
                    if st.get("channels"):
                        ch = int(st["channels"])
            if acodec:
                peaks = _compute_ffmpeg_waveform_peaks(raw, ext)
        else:
            # Pure-Python MP4 box fallback
            if ext in (".mp4", ".m4v", ".mov"):
                box_info = _probe_mp4_boxes(raw)
                if not box_info and not (len(raw) >= 12 and raw[4:8] == b"ftyp"):
                    raise MediaValidationError(f"Corrupt or truncated {ext} video.", status_code=422)
                w = box_info.get("width")
                h = box_info.get("height")
                dur = box_info.get("duration_sec")
                vcodec = box_info.get("video_codec")
                acodec = box_info.get("audio_codec")
            else:
                warnings.append("ffprobe unavailable; limited video metadata.")

        if fp is not None and vcodec is None and acodec is None:
            raise MediaValidationError(f"No valid media streams found in {ext} file.", status_code=422)

        ar = round(w / float(h), 6) if (w and h and h > 0) else None
        return MediaProbeResult(
            modality="video",
            mime_type=resolved_mime,
            ext=ext or ".mp4",
            size_bytes=size_bytes,
            sha256=sha256,
            width=w,
            height=h,
            aspect_ratio=ar,
            duration_sec=dur,
            fps=fps,
            video_codec=vcodec,
            audio_codec=acodec,
            sample_rate=sr,
            channels=ch,
            waveform_peaks=peaks,
            warnings=tuple(warnings),
        )

    # ---- Audio ----
    if ext in _AUDIO_EXTS or resolved_mime.startswith("audio/"):
        dur = None
        acodec = None
        sr = None
        ch = None
        peaks = None

        if ext == ".wav" or (len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE"):
            wav_info = _probe_wav_meta(raw)
            dur = wav_info["duration_sec"]
            acodec = wav_info["audio_codec"]
            sr = wav_info["sample_rate"]
            ch = wav_info["channels"]
            peaks = wav_info["waveform_peaks"]
        else:
            has_ffprobe, fp = _probe_with_ffprobe(raw, ext)
            if has_ffprobe and fp is None:
                raise MediaValidationError(f"Corrupt or unreadable {ext} audio stream.", status_code=422)
            if fp:
                fmt = fp.get("format") or {}
                if fmt.get("duration") is not None:
                    try:
                        dur = round(float(fmt["duration"]), 4)
                    except ValueError:
                        pass
                for st in fp.get("streams") or []:
                    if st.get("codec_type") == "audio":
                        acodec = st.get("codec_name")
                        if st.get("sample_rate"):
                            sr = int(st["sample_rate"])
                        if st.get("channels"):
                            ch = int(st["channels"])
                        if dur is None and st.get("duration") is not None:
                            try:
                                dur = round(float(st["duration"]), 4)
                            except ValueError:
                                pass
                        break
                if acodec is None:
                    raise MediaValidationError(f"No audio stream found in {ext} file.", status_code=422)
                peaks = _compute_ffmpeg_waveform_peaks(raw, ext)
            else:
                if ext == ".m4a":
                    box_info = _probe_mp4_boxes(raw)
                    dur = box_info.get("duration_sec")
                    acodec = box_info.get("audio_codec")
                warnings.append("ffprobe unavailable; audio waveform peaks omitted.")

        return MediaProbeResult(
            modality="audio",
            mime_type=resolved_mime,
            ext=ext or ".wav",
            size_bytes=size_bytes,
            sha256=sha256,
            duration_sec=dur,
            audio_codec=acodec,
            sample_rate=sr,
            channels=ch,
            waveform_peaks=peaks,
            warnings=tuple(warnings),
        )

    # ---- Unknown ----
    return MediaProbeResult(
        modality="unknown",
        mime_type=resolved_mime,
        ext=ext,
        size_bytes=size_bytes,
        sha256=sha256,
        warnings=tuple(warnings),
    )


# ---------------------------------------------------------------------------
# Dimension Resolution (§3.2 & §4 M2)
# ---------------------------------------------------------------------------

def _align_even(val: int, align: int, min_val: int, max_val: int) -> int:
    if align <= 1:
        return max(min_val, min(max_val, val))
    rounded = int(round(val / float(align))) * align
    if rounded < min_val:
        rounded = ((min_val + align - 1) // align) * align
    if rounded > max_val:
        rounded = (max_val // align) * align
    return max(min_val, min(max_val, rounded))


def resolve_target_dimensions(
    src_w: int,
    src_h: int,
    spec: MediaTransformSpec,
    even_align: int = 1,
    *,
    max_dim: int = MAX_RASTER_DIM,
) -> Tuple[int, int, Dict[str, Any]]:
    """Compute target (width, height, metadata) respecting crop, aspect, fit, upscale, and alignment."""
    if src_w <= 0 or src_h <= 0:
        raise MediaValidationError(f"Source dimensions must be positive, got {src_w}x{src_h}.", status_code=422)
    if even_align not in (1, 2, 8, 16):
        raise MediaValidationError("even_align must be 1, 2, 8, or 16.", status_code=400)

    validate_transform_spec(spec, modality="video" if max_dim == MAX_VIDEO_DIM else None)
    warnings: List[str] = []

    # 1. Normalized crop box in source space
    crop_x = 0
    crop_y = 0
    crop_w = src_w
    crop_h = src_h
    if spec.crop_norm is not None:
        cx = spec.crop_norm["x"]
        cy = spec.crop_norm["y"]
        cw = spec.crop_norm["w"]
        ch = spec.crop_norm["h"]
        crop_x = max(0, min(src_w - 1, int(round(cx * src_w))))
        crop_y = max(0, min(src_h - 1, int(round(cy * src_h))))
        crop_w = max(1, min(src_w - crop_x, int(round(cw * src_w))))
        crop_h = max(1, min(src_h - crop_y, int(round(ch * src_h))))

    src_aspect = crop_w / float(crop_h)
    target_aspect = src_aspect
    if spec.aspect_mode == "preset" and spec.aspect_ratio:
        target_aspect = _parse_aspect_ratio_str(spec.aspect_ratio)
    elif spec.aspect_mode == "free" and spec.target_width and spec.target_height:
        target_aspect = spec.target_width / float(spec.target_height)

    # 2. Raw desired dimensions
    tw = spec.target_width
    th = spec.target_height
    if tw is not None and th is not None:
        if spec.fit_mode == "contain":
            # Fit proportionally inside (tw, th)
            if spec.aspect_mode == "preset" and spec.aspect_ratio:
                use_ar = target_aspect
            else:
                use_ar = src_aspect
            if tw / float(th) > use_ar:
                out_h = th
                out_w = max(1, int(round(th * use_ar)))
            else:
                out_w = tw
                out_h = max(1, int(round(tw / use_ar)))
        else:
            # cover / fill / pad output canvas matches requested box
            out_w = tw
            out_h = th
    elif tw is not None:
        out_w = tw
        out_h = max(1, int(round(tw / target_aspect)))
    elif th is not None:
        out_h = th
        out_w = max(1, int(round(th * target_aspect)))
    elif spec.scale_factor is not None:
        out_w = max(1, int(round(crop_w * spec.scale_factor)))
        out_h = max(1, int(round(crop_w * spec.scale_factor / target_aspect))) if (
            spec.aspect_mode == "preset" and spec.aspect_ratio
        ) else max(1, int(round(crop_h * spec.scale_factor)))
    elif spec.aspect_mode == "preset" and spec.aspect_ratio:
        if src_aspect > target_aspect:
            out_h = crop_h
            out_w = max(1, int(round(crop_h * target_aspect)))
        else:
            out_w = crop_w
            out_h = max(1, int(round(crop_w / target_aspect)))
    else:
        out_w, out_h = crop_w, crop_h

    # 3. Upscale policy
    upscaled = out_w > crop_w or out_h > crop_h
    if upscaled:
        if spec.upscale_policy == "reject":
            raise MediaValidationError(
                f"Upscaling ({crop_w}x{crop_h} -> {out_w}x{out_h}) rejected by upscale_policy='reject'.",
                status_code=400,
            )
        if spec.upscale_policy == "clamp_to_source":
            ratio = min(crop_w / float(out_w), crop_h / float(out_h))
            out_w = max(1, int(math.floor(out_w * ratio)))
            out_h = max(1, int(math.floor(out_h * ratio)))
            warnings.append("clamped_to_source")
            upscaled = False
        else:
            warnings.append("upscaled_above_source")

    # 4. Enforce [MIN_DIM .. max_dim] and MAX_OUTPUT_PIXELS
    if out_w < MIN_DIM or out_h < MIN_DIM or out_w > max_dim or out_h > max_dim:
        clamped_w = max(MIN_DIM, min(max_dim, out_w))
        clamped_h = max(MIN_DIM, min(max_dim, out_h))
        if (clamped_w, clamped_h) != (out_w, out_h):
            warnings.append(f"clamped_to_bounds_{MIN_DIM}_{max_dim}")
            out_w, out_h = clamped_w, clamped_h

    if out_w * out_h > MAX_OUTPUT_PIXELS:
        scale_down = math.sqrt(MAX_OUTPUT_PIXELS / float(out_w * out_h))
        out_w = max(MIN_DIM, int(math.floor(out_w * scale_down)))
        out_h = max(MIN_DIM, int(math.floor(out_h * scale_down)))
        warnings.append("clamped_to_max_output_pixels")

    # 5. Even alignment (mod-2 / mod-8 / mod-16)
    if even_align > 1:
        aligned_w = _align_even(out_w, even_align, MIN_DIM, max_dim)
        aligned_h = _align_even(out_h, even_align, MIN_DIM, max_dim)
        if aligned_w * aligned_h > MAX_OUTPUT_PIXELS:
            aligned_w = max(even_align, aligned_w - even_align)
        if (aligned_w, aligned_h) != (out_w, out_h):
            warnings.append(f"even_aligned_mod_{even_align}")
            out_w, out_h = aligned_w, aligned_h

    return out_w, out_h, {
        "crop_box": (crop_x, crop_y, crop_x + crop_w, crop_y + crop_h),
        "cropped_source": (crop_w, crop_h),
        "upscaled": upscaled,
        "even_align": even_align,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Raster & SVG Image Transforms
# ---------------------------------------------------------------------------

def _sanitize_and_scale_svg(raw: bytes, spec: MediaTransformSpec) -> bytes:
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    root = _parse_svg_root_defused(raw)
    src_w, src_h = _probe_svg_dims(root)

    dangerous_tags = {
        "script", "foreignobject", "iframe", "object", "embed", "applet",
        "meta", "link", "base", "style",
        "animate", "set", "animatetransform", "animatemotion", "animatecolor",
        "mpath", "discard",
    }
    uri_attrs = {"href", "xlink:href", "src", "action", "formaction", "data", "poster"}
    css_or_pres_attrs = {
        "style", "fill", "stroke", "filter", "clip-path", "mask",
        "marker-start", "marker-mid", "marker-end", "background",
    }
    safe_raster_data_re = re.compile(
        r"^data:image/(?:png|jpeg|jpg|gif|webp|avif)(?:;base64)?,",
        re.IGNORECASE,
    )

    def _is_unsafe_uri(val: str) -> bool:
        raw_s = html.unescape(val or "")
        compact = re.sub(r"[\x00-\x20\x7f]+", "", raw_s)
        if not compact:
            return False
        low = compact.lower()
        unquoted = re.sub(r"[\x00-\x20\x7f]+", "", urllib.parse.unquote(raw_s)).lower()

        for candidate in (low, unquoted):
            if candidate.startswith("//") or candidate.startswith("/\\") or candidate.startswith("\\\\") or candidate.startswith("\\"):
                return True

        if low.startswith("#") and unquoted.startswith("#"):
            return ":" in low or ":" in unquoted

        if low.startswith("data:") or unquoted.startswith("data:"):
            hdr_low = low.split(",", 1)[0] + "," if "," in low else low
            hdr_unq = unquoted.split(",", 1)[0] + "," if "," in unquoted else unquoted
            return not (safe_raster_data_re.match(hdr_low) and safe_raster_data_re.match(hdr_unq))

        # Allow only safe relative non-scheme paths without ':'
        if ":" in low or ":" in unquoted:
            return True
        return False

    def _normalize_css(val: str) -> str:
        s = html.unescape(val or "")
        s = re.sub(r"/\*.*?\*/", "", s, flags=re.DOTALL)

        def _hex_repl(m: re.Match) -> str:
            try:
                cp = int(m.group(1), 16)
                return chr(cp) if 0 < cp <= 0x10FFFF else ""
            except ValueError:
                return ""

        s = re.sub(r"\\([0-9a-fA-F]{1,6})[ \t\r\n\f]?", _hex_repl, s)
        s = re.sub(r"\\([^\n\r\f0-9a-fA-F])", r"\1", s)
        return s

    def _is_unsafe_css(val: str) -> bool:
        norm = _normalize_css(val)
        compact = re.sub(r"[\x00-\x20\x7f]+", "", norm).lower()
        if not compact:
            return False
        if (
            "expression(" in compact
            or re.search(r"expression\s*\(", norm, re.IGNORECASE)
            or "-moz-binding" in compact
            or "@import" in compact
            or "javascript:" in compact
            or "vbscript:" in compact
            or "behavior:" in compact
            or "data:text/html" in compact
            or "data:image/svg+xml" in compact
        ):
            return True
        url_starts = re.findall(r"url\s*\(", norm, re.IGNORECASE)
        url_matches = list(re.finditer(r"url\s*\(([^)]*)\)", norm, re.IGNORECASE))
        if len(url_starts) != len(url_matches) or ("url(" in compact and not url_matches):
            return True
        for m in url_matches:
            inner = m.group(1).strip()
            if (len(inner) >= 2) and ((inner[0] == inner[-1] == '"') or (inner[0] == inner[-1] == "'")):
                inner = inner[1:-1].strip()
            if _is_unsafe_uri(inner):
                return True
            inner_compact = re.sub(r"[\x00-\x20\x7f]+", "", inner).lower()
            if not (inner_compact.startswith("#") or safe_raster_data_re.match(inner_compact)):
                return True
        return False

    def _clean_attrs(elem: ET.Element) -> None:
        for attr_k in list(elem.attrib.keys()):
            attr_local = attr_k.split("}", 1)[-1].lower()
            attr_unprefixed = attr_local.split(":", 1)[-1]
            attr_val = elem.attrib[attr_k]
            if attr_local.startswith("on") or attr_unprefixed.startswith("on"):
                del elem.attrib[attr_k]
                continue
            if attr_local in uri_attrs or attr_unprefixed in uri_attrs:
                if _is_unsafe_uri(attr_val):
                    del elem.attrib[attr_k]
                continue
            if attr_local in css_or_pres_attrs or attr_unprefixed in css_or_pres_attrs:
                if _is_unsafe_css(attr_val) or (
                    attr_unprefixed == "background"
                    and "url(" not in attr_val.lower()
                    and _is_unsafe_uri(attr_val)
                ):
                    del elem.attrib[attr_k]
                continue

    def _clean_elem(parent: ET.Element) -> None:
        to_remove: List[ET.Element] = []
        for child in list(parent):
            local = child.tag.split("}", 1)[-1].lower()
            if local in dangerous_tags:
                to_remove.append(child)
                continue
            _clean_attrs(child)
            _clean_elem(child)
        for ch in to_remove:
            parent.remove(ch)

    _clean_attrs(root)
    _clean_elem(root)

    # Apply viewBox crop / target scaling
    if src_w and src_h:
        vb_str = root.attrib.get("viewBox") or root.attrib.get("viewbox")
        vb = [0.0, 0.0, float(src_w), float(src_h)]
        if vb_str:
            parts = re.split(r"[\s,]+", vb_str.strip())
            if len(parts) == 4:
                try:
                    vb = [float(p) for p in parts]
                except ValueError:
                    pass
        if spec.crop_norm is not None:
            cn = spec.crop_norm
            vb = [
                vb[0] + cn["x"] * vb[2],
                vb[1] + cn["y"] * vb[3],
                cn["w"] * vb[2],
                cn["h"] * vb[3],
            ]
            root.attrib["viewBox"] = f"{vb[0]:g} {vb[1]:g} {vb[2]:g} {vb[3]:g}"
        elif "viewBox" not in root.attrib and "viewbox" not in root.attrib:
            root.attrib["viewBox"] = f"0 0 {src_w} {src_h}"

        if any(x is not None for x in (spec.target_width, spec.target_height, spec.scale_factor)) or spec.aspect_mode == "preset":
            out_w, out_h, _ = resolve_target_dimensions(src_w, src_h, spec)
            root.attrib["width"] = str(out_w)
            root.attrib["height"] = str(out_h)

    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _decode_heic_to_png_bytes(raw: bytes, ext: str) -> bytes:
    """Decode HEIC/HEIF using pillow-heif -> macOS sips -> FFmpeg, or raise 415."""
    if _HAS_PILLOW and _HAS_PILLOW_HEIF and Image is not None:
        try:
            with Image.open(io.BytesIO(raw)) as im:
                im = ImageOps.exif_transpose(im)
                buf = io.BytesIO()
                im.save(buf, format="PNG")
                return buf.getvalue()
        except Exception:
            pass

    sips = _find_sips()
    if sips:
        def _sips_cmd(tmpdir: str, in_path: str):
            out_path = os.path.join(tmpdir, "decoded.png")
            return ([sips, "-s", "format", "png", in_path, "--out", out_path], out_path)
        try:
            proc, out_bytes = _run_subprocess_temp(_sips_cmd, input_bytes=raw, input_suffix=ext)
            if proc.returncode == 0 and out_bytes:
                return out_bytes
        except Exception:
            pass

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        def _ff_cmd(tmpdir: str, in_path: str):
            out_path = os.path.join(tmpdir, "decoded.png")
            return ([ffmpeg, "-v", "error", "-y", "-i", in_path, "-frames:v", "1", out_path], out_path)
        try:
            proc, out_bytes = _run_subprocess_temp(_ff_cmd, input_bytes=raw, input_suffix=ext)
            if proc.returncode == 0 and out_bytes:
                return out_bytes
        except Exception:
            pass

    raise UnsupportedCodecError(
        "HEIC/HEIF decoding requires pillow-heif, macOS /usr/bin/sips, or FFmpeg with HEIF support.",
        status_code=415,
    )


def _decode_avif_to_png_bytes(raw: bytes) -> bytes:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        def _ff_cmd(tmpdir: str, in_path: str):
            out_path = os.path.join(tmpdir, "decoded.png")
            return ([ffmpeg, "-v", "error", "-y", "-i", in_path, "-frames:v", "1", out_path], out_path)
        try:
            proc, out_bytes = _run_subprocess_temp(_ff_cmd, input_bytes=raw, input_suffix=".avif")
            if proc.returncode == 0 and out_bytes:
                return out_bytes
        except Exception:
            pass
    raise UnsupportedCodecError(
        "AVIF decoding requires Pillow >= 11.3, pillow-avif-plugin, or FFmpeg with AV1 support.",
        status_code=415,
    )


def _encode_avif_via_ffmpeg(png_bytes: bytes, quality: int) -> bytes:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise CapabilityUnavailableError(
            "AVIF encoding requires Pillow >= 11.3, pillow-avif-plugin, or FFmpeg with libaom-av1/libsvtav1.",
            status_code=501,
        )
    enc_txt = _ffmpeg_encoders_text()
    codec = "libsvtav1" if "libsvtav1" in enc_txt else ("libaom-av1" if "libaom-av1" in enc_txt else None)
    if not codec:
        raise CapabilityUnavailableError(
            "AVIF encoding requires Pillow >= 11.3, pillow-avif-plugin, or FFmpeg with libaom-av1/libsvtav1.",
            status_code=501,
        )
    crf = str(max(1, min(63, int(round(63 - (quality / 100.0) * 53)))))

    def _ff_cmd(tmpdir: str, in_path: str):
        out_path = os.path.join(tmpdir, "out.avif")
        return (
            [ffmpeg, "-v", "error", "-y", "-i", in_path, "-c:v", codec, "-crf", crf, "-still-picture", "1", out_path],
            out_path,
        )

    proc, out_bytes = _run_subprocess_temp(_ff_cmd, input_bytes=png_bytes, input_suffix=".png")
    if proc.returncode != 0 or not out_bytes:
        raise CapabilityUnavailableError(
            f"FFmpeg AVIF encoding failed ({codec}): {proc.stderr.decode('utf-8', errors='replace')[:300]}",
            status_code=501,
        )
    return out_bytes


def _transform_pil_frame(
    frame: "Image.Image",
    spec: MediaTransformSpec,
    crop_box: Tuple[int, int, int, int],
    out_w: int,
    out_h: int,
    pil_resample: int,
    pad_rgba: Tuple[int, int, int, int],
    need_opaque: bool,
) -> "Image.Image":
    assert Image is not None
    # Work in RGBA for accurate alpha-preserving resize/pad/composite
    work = frame.convert("RGBA")
    if crop_box != (0, 0, work.width, work.height):
        work = work.crop(crop_box)

    if spec.fit_mode == "fill":
        if (work.width, work.height) != (out_w, out_h):
            work = work.resize((out_w, out_h), resample=pil_resample)
    elif spec.fit_mode == "cover":
        scale = max(out_w / float(work.width), out_h / float(work.height))
        rw = max(out_w, int(round(work.width * scale)))
        rh = max(out_h, int(round(work.height * scale)))
        if (work.width, work.height) != (rw, rh):
            work = work.resize((rw, rh), resample=pil_resample)
        left = max(0, (rw - out_w) // 2)
        top = max(0, (rh - out_h) // 2)
        work = work.crop((left, top, left + out_w, top + out_h))
    elif spec.fit_mode == "pad":
        scale = min(out_w / float(work.width), out_h / float(work.height))
        rw = max(1, min(out_w, int(round(work.width * scale))))
        rh = max(1, min(out_h, int(round(work.height * scale))))
        if (work.width, work.height) != (rw, rh):
            work = work.resize((rw, rh), resample=pil_resample)
        bg = Image.new("RGBA", (out_w, out_h), pad_rgba)
        ox = (out_w - rw) // 2
        oy = (out_h - rh) // 2
        bg.alpha_composite(work, (ox, oy))
        work = bg
    else:  # "contain"
        if (work.width, work.height) != (out_w, out_h):
            work = work.resize((out_w, out_h), resample=pil_resample)

    if need_opaque:
        bg_rgb = Image.new("RGB", work.size, pad_rgba[:3])
        bg_rgb.paste(work, mask=work.split()[3])
        return bg_rgb
    return work


def transform_image_bytes(
    raw: bytes,
    spec: MediaTransformSpec,
    source_ext: str = "",
) -> Tuple[bytes, MediaProbeResult]:
    """Transform raster or SVG image bytes according to MediaTransformSpec."""
    if not raw:
        raise MediaValidationError("Empty (0-byte) image payload.", status_code=422)
    validate_transform_spec(spec, modality="image")

    ext, mime = _guess_mime_and_ext(raw, path=f"file{source_ext}" if source_ext else "")
    if source_ext:
        norm_src = "." + source_ext.strip().lstrip(".").lower()
        if norm_src in _IMAGE_EXTS:
            ext = norm_src
            mime = _EXTRA_MEDIA_MIMES.get(ext) or file_inspector.guess_mime_type(f"file{ext}")

    # ---- SVG Branch ----
    if ext == ".svg" or mime == "image/svg+xml":
        sanitized_svg = _sanitize_and_scale_svg(raw, spec)
        out_fmt = (spec.output_format or "svg").lower()
        if out_fmt == "svg":
            return sanitized_svg, probe_media_bytes(sanitized_svg, path="image.svg", mime_type="image/svg+xml")
        raise CapabilityUnavailableError(
            f"SVG raster export to '.{out_fmt}' requires an SVG rasterizer (cairosvg/rsvg-convert), which is unavailable.",
            status_code=501,
        )

    # Probe upfront (checks pixel bomb guard & corrupt headers)
    probe_in = probe_media_bytes(raw, path=f"image{ext}", mime_type=mime)

    # ---- HEIC / HEIF Decode ----
    working_bytes = raw
    working_ext = ext
    if ext in (".heic", ".heif"):
        working_bytes = _decode_heic_to_png_bytes(raw, ext)
        working_ext = ".png"
    elif ext == ".avif" and not _pillow_has_avif():
        working_bytes = _decode_avif_to_png_bytes(raw)
        working_ext = ".png"

    if not _HAS_PILLOW or Image is None or ImageOps is None or ImageSequence is None:
        # Pure-Python fallback: if sips is available on macOS and no Pillow, handle simple resize?
        # Usually Pillow >= 10.4.0 is installed for raster, else return 501.
        raise CapabilityUnavailableError(
            "Pillow is required for raster image transformations.",
            status_code=501,
        )

    Image.MAX_IMAGE_PIXELS = MAX_SOURCE_PIXELS
    out_fmt = (spec.output_format or working_ext.lstrip(".") or "png").lower()
    if out_fmt == "jpg":
        out_fmt = "jpeg"
    if out_fmt == "svg":
        raise UnsupportedCodecError("Converting raster image to vector SVG is not supported.", status_code=415)
    if out_fmt in ("heic", "heif"):
        raise UnsupportedCodecError(f"Encoding to '.{out_fmt}' is not supported; export png, jpg, webp, or avif.", status_code=415)

    resample_map = {
        "lanczos": Image.Resampling.LANCZOS,
        "bicubic": Image.Resampling.BICUBIC,
        "bilinear": Image.Resampling.BILINEAR,
        "nearest": Image.Resampling.NEAREST,
    }
    pil_resample = resample_map[spec.resample_filter]
    pad_rgba = _parse_rgba_hex(spec.pad_color)

    try:
        with Image.open(io.BytesIO(working_bytes)) as im:
            _check_pixel_budget(im.width, im.height)
            icc_profile = im.info.get("icc_profile") if spec.preserve_icc else None
            raw_exif = im.info.get("exif")
            n_frames = int(getattr(im, "n_frames", 1) or 1)
            is_anim = n_frames > 1 and out_fmt in ("gif", "webp")

            # Compute oriented source dimensions
            exif_obj = im.getexif()
            orient = int(exif_obj.get(274, 1)) if exif_obj else 1
            if orient in (5, 6, 7, 8):
                src_w, src_h = im.height, im.width
            else:
                src_w, src_h = im.width, im.height

            out_w, out_h, dim_info = resolve_target_dimensions(src_w, src_h, spec)
            crop_box = dim_info["crop_box"]
            need_opaque = out_fmt in ("jpeg", "bmp")

            # Prepare EXIF if strip_exif is False
            save_exif: Optional[bytes] = None
            if not spec.strip_exif and raw_exif and out_fmt in ("jpeg", "webp", "png", "tiff"):
                try:
                    ex = im.getexif()
                    if 274 in ex:
                        ex[274] = 1
                    save_exif = ex.tobytes()
                except Exception:
                    save_exif = raw_exif

            out_buf = io.BytesIO()
            if is_anim:
                frames_out: List[Image.Image] = []
                durations: List[int] = []
                loop = int(im.info.get("loop", 0) or 0)
                for fr in ImageSequence.Iterator(im):
                    dur = int(fr.info.get("duration", im.info.get("duration", 100)) or 100)
                    durations.append(dur)
                    fr_t = ImageOps.exif_transpose(fr)
                    proc_fr = _transform_pil_frame(
                        fr_t, spec, crop_box, out_w, out_h, pil_resample, pad_rgba, need_opaque
                    )
                    if out_fmt == "gif":
                        proc_fr = proc_fr.convert("RGBA").convert("P", palette=Image.Palette.ADAPTIVE)
                    frames_out.append(proc_fr)

                save_kwargs: Dict[str, Any] = {
                    "format": _FORMAT_TO_PIL[out_fmt],
                    "save_all": True,
                    "append_images": frames_out[1:],
                    "duration": durations,
                    "loop": loop,
                }
                if out_fmt == "gif":
                    save_kwargs["disposal"] = 2
                else:
                    save_kwargs["quality"] = spec.quality
                frames_out[0].save(out_buf, **save_kwargs)
            else:
                im_t = ImageOps.exif_transpose(im)
                out_im = _transform_pil_frame(
                    im_t, spec, crop_box, out_w, out_h, pil_resample, pad_rgba, need_opaque
                )

                if out_fmt == "avif":
                    if _pillow_has_avif():
                        kw: Dict[str, Any] = {"format": "AVIF", "quality": spec.quality}
                        if icc_profile:
                            kw["icc_profile"] = icc_profile
                        out_im.save(out_buf, **kw)
                    else:
                        tmp_png = io.BytesIO()
                        out_im.save(tmp_png, format="PNG")
                        avif_bytes = _encode_avif_via_ffmpeg(tmp_png.getvalue(), spec.quality)
                        res_probe = probe_media_bytes(avif_bytes, path="image.avif", mime_type="image/avif")
                        if dim_info["warnings"]:
                            res_probe = MediaProbeResult(
                                **{**res_probe.to_dict(), "warnings": tuple(list(res_probe.warnings) + dim_info["warnings"])}
                            )
                        return avif_bytes, res_probe
                else:
                    pil_fmt = _FORMAT_TO_PIL.get(out_fmt)
                    if not pil_fmt:
                        raise UnsupportedCodecError(f"Unsupported output image format '{out_fmt}'.", status_code=415)
                    save_kwargs = {"format": pil_fmt}
                    if out_fmt in ("jpeg", "webp"):
                        save_kwargs["quality"] = spec.quality
                    if out_fmt == "gif":
                        out_im = out_im.convert("RGBA").convert("P", palette=Image.Palette.ADAPTIVE)
                    if icc_profile and out_fmt in ("jpeg", "png", "webp", "tiff"):
                        save_kwargs["icc_profile"] = icc_profile
                    if save_exif and out_fmt in ("jpeg", "webp", "png", "tiff"):
                        save_kwargs["exif"] = save_exif
                    out_im.save(out_buf, **save_kwargs)

            out_bytes = out_buf.getvalue()
    except MediaError:
        raise
    except Image.DecompressionBombError as exc:
        raise MediaValidationError(f"Image decompression bomb rejected: {exc}", status_code=422) from exc
    except Exception as exc:
        raise MediaValidationError(f"Failed to transform image: {exc}", status_code=422) from exc

    out_ext = "jpg" if out_fmt == "jpeg" else out_fmt
    res_probe = probe_media_bytes(
        out_bytes,
        path=f"image.{out_ext}",
        mime_type=_FORMAT_TO_MIME.get(out_ext, "application/octet-stream"),
    )
    merged_warnings = tuple(list(res_probe.warnings) + list(dim_info["warnings"]) + list(probe_in.warnings))
    if merged_warnings != res_probe.warnings:
        d = res_probe.to_dict()
        d["warnings"] = merged_warnings
        res_probe = MediaProbeResult(**d)
    return out_bytes, res_probe


# ---------------------------------------------------------------------------
# Video, Audio & Muxing (FFmpeg)
# ---------------------------------------------------------------------------

def _require_ffmpeg() -> str:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise CapabilityUnavailableError("FFmpeg is not installed on this host.", status_code=501)
    return ffmpeg


def _ffmpeg_sws_flag(resample_filter: str) -> str:
    return {
        "lanczos": "lanczos",
        "bicubic": "bicubic",
        "bilinear": "bilinear",
        "nearest": "neighbor",
    }.get(resample_filter, "lanczos")


def transform_video_bytes(
    raw: bytes,
    spec: MediaTransformSpec,
    source_ext: str = "",
) -> Tuple[bytes, MediaProbeResult]:
    """Transcode/resize/crop/trim video bytes via FFmpeg with mod-2/8/16 and faststart."""
    if not raw:
        raise MediaValidationError("Empty (0-byte) video payload.", status_code=422)
    validate_transform_spec(spec, modality="video")
    ffmpeg = _require_ffmpeg()

    ext, mime = _guess_mime_and_ext(raw, path=f"video{source_ext}" if source_ext else "")
    if source_ext:
        ext = "." + source_ext.strip().lstrip(".").lower()

    probe_in = probe_media_bytes(raw, path=f"video{ext}", mime_type=mime)
    src_w = probe_in.width or 1280
    src_h = probe_in.height or 720
    out_w, out_h, dim_info = resolve_target_dimensions(
        src_w, src_h, spec, even_align=spec.video_even_align, max_dim=MAX_VIDEO_DIM
    )

    out_fmt = (spec.output_format or ext.lstrip(".") or "mp4").lower()
    if out_fmt not in ("mp4", "webm", "mov", "mkv"):
        out_fmt = "mp4"

    sws = _ffmpeg_sws_flag(spec.resample_filter)
    vf_parts: List[str] = ["setsar=1"]

    if spec.crop_norm is not None:
        cx, cy, cx2, cy2 = dim_info["crop_box"]
        cx = max(0, min(cx, max(0, src_w - 2)))
        cy = max(0, min(cy, max(0, src_h - 2)))
        cw = min(src_w - cx, max(2, cx2 - cx)) if src_w >= 2 else max(1, src_w - cx)
        ch = min(src_h - cy, max(2, cy2 - cy)) if src_h >= 2 else max(1, src_h - cy)
        vf_parts.append(f"crop={cw}:{ch}:{cx}:{cy}")

    if spec.fit_mode == "cover":
        vf_parts.append(
            f"scale={out_w}:{out_h}:force_original_aspect_ratio=increase:flags={sws},"
            f"crop={out_w}:{out_h}"
        )
    elif spec.fit_mode == "pad":
        r, g, b, _ = _parse_rgba_hex(spec.pad_color)
        hex_rgb = f"0x{r:02x}{g:02x}{b:02x}"
        vf_parts.append(
            f"scale={out_w}:{out_h}:force_original_aspect_ratio=decrease:flags={sws},"
            f"pad={out_w}:{out_h}:(ow-iw)/2:(oh-ih)/2:{hex_rgb}"
        )
    else:
        vf_parts.append(f"scale={out_w}:{out_h}:flags={sws}")

    vf_parts.append("format=yuv420p")
    vf_str = ",".join(vf_parts)

    crf = str(max(14, min(38, int(round(38 - (spec.quality / 100.0) * 20)))))

    def _build_cmd(tmpdir: str, in_path: str):
        out_path = os.path.join(tmpdir, f"out.{out_fmt}")
        cmd = [ffmpeg, "-v", "error", "-y"]
        if spec.trim_start_sec is not None:
            cmd.extend(["-ss", f"{spec.trim_start_sec:.3f}"])
        if spec.trim_end_sec is not None:
            cmd.extend(["-to", f"{spec.trim_end_sec:.3f}"])
        cmd.extend(["-i", in_path, "-vf", vf_str])
        if spec.video_fps is not None:
            cmd.extend(["-r", str(spec.video_fps)])
        if out_fmt == "webm":
            cmd.extend(["-c:v", "libvpx-vp9", "-crf", crf, "-b:v", "0"])
            if probe_in.audio_codec:
                cmd.extend(["-c:a", "libopus", "-b:a", "128k"])
        else:
            cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", crf, "-pix_fmt", "yuv420p", "-movflags", "+faststart"])
            if probe_in.audio_codec:
                cmd.extend(["-c:a", "aac", "-b:a", "128k"])
        cmd.append(out_path)
        return cmd, out_path

    try:
        proc, out_bytes = _run_subprocess_temp(_build_cmd, input_bytes=raw, input_suffix=ext or ".mp4")
    except subprocess.TimeoutExpired as exc:
        raise MediaError("Video transform timed out.", status_code=504) from exc

    if proc.returncode != 0 or not out_bytes:
        err = proc.stderr.decode("utf-8", errors="replace")[:400]
        raise MediaValidationError(f"FFmpeg video transform failed: {err}", status_code=422)

    res_probe = probe_media_bytes(out_bytes, path=f"video.{out_fmt}", mime_type=_FORMAT_TO_MIME.get(out_fmt, "video/mp4"))
    merged_w = tuple(list(res_probe.warnings) + list(dim_info["warnings"]))
    if merged_w != res_probe.warnings:
        d = res_probe.to_dict()
        d["warnings"] = merged_w
        res_probe = MediaProbeResult(**d)
    return out_bytes, res_probe


def _build_atempo_chain(tempo: float) -> List[str]:
    """Chain FFmpeg atempo filters (each stage supports [0.5, 2.0]) for [0.25, 4.0]."""
    filters: List[str] = []
    t = float(tempo)
    while t > 2.0 + 1e-6:
        filters.append("atempo=2.0")
        t /= 2.0
    while t < 0.5 - 1e-6:
        filters.append("atempo=0.5")
        t /= 0.5
    filters.append(f"atempo={t:.6f}")
    return filters


def transform_audio_bytes(
    raw: bytes,
    spec: MediaTransformSpec,
    source_ext: str = "",
) -> Tuple[bytes, MediaProbeResult]:
    """Resample, remix channels, trim, tempo-shift, loudnorm, and transcode audio via FFmpeg."""
    if not raw:
        raise MediaValidationError("Empty (0-byte) audio payload.", status_code=422)
    validate_transform_spec(spec, modality="audio")
    ffmpeg = _require_ffmpeg()

    ext, _ = _guess_mime_and_ext(raw, path=f"audio{source_ext}" if source_ext else "")
    if source_ext:
        ext = "." + source_ext.strip().lstrip(".").lower()

    out_fmt = (spec.output_format or ext.lstrip(".") or "wav").lower()
    if out_fmt not in ("wav", "mp3", "ogg", "flac", "m4a"):
        raise UnsupportedCodecError(f"Unsupported audio output format '{out_fmt}'.", status_code=415)

    af_filters: List[str] = []
    if spec.audio_tempo is not None and abs(spec.audio_tempo - 1.0) > 1e-4:
        af_filters.extend(_build_atempo_chain(spec.audio_tempo))
    if spec.audio_lufs is not None:
        af_filters.append(f"loudnorm=I={spec.audio_lufs:.1f}:TP=-1.5:LRA=11")

    def _build_cmd(tmpdir: str, in_path: str):
        out_path = os.path.join(tmpdir, f"out.{out_fmt}")
        cmd = [ffmpeg, "-v", "error", "-y"]
        if spec.trim_start_sec is not None:
            cmd.extend(["-ss", f"{spec.trim_start_sec:.3f}"])
        if spec.trim_end_sec is not None:
            cmd.extend(["-to", f"{spec.trim_end_sec:.3f}"])
        cmd.extend(["-i", in_path, "-vn"])
        if af_filters:
            cmd.extend(["-af", ",".join(af_filters)])
        if spec.audio_sample_rate is not None:
            eff_sr = spec.audio_sample_rate
            if out_fmt == "ogg" and "libvorbis" not in _ffmpeg_encoders_text() and "libopus" in _ffmpeg_encoders_text():
                opus_rates = (8000, 12000, 16000, 24000, 48000)
                if eff_sr not in opus_rates:
                    eff_sr = min(opus_rates, key=lambda r: abs(r - eff_sr))
            cmd.extend(["-ar", str(eff_sr)])
        if spec.audio_channels is not None:
            cmd.extend(["-ac", str(spec.audio_channels)])

        if out_fmt == "wav":
            cmd.extend(["-c:a", "pcm_s16le"])
        elif out_fmt == "mp3":
            cmd.extend(["-c:a", "libmp3lame", "-b:a", "192k"])
        elif out_fmt == "ogg":
            enc_txt = _ffmpeg_encoders_text()
            if "libvorbis" in enc_txt:
                cmd.extend(["-c:a", "libvorbis", "-q:a", "5"])
            elif "libopus" in enc_txt:
                cmd.extend(["-c:a", "libopus", "-b:a", "128k"])
            else:
                cmd.extend(["-c:a", "vorbis", "-strict", "-2"])
        elif out_fmt == "flac":
            cmd.extend(["-c:a", "flac"])
        elif out_fmt == "m4a":
            cmd.extend(["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"])
        cmd.append(out_path)
        return cmd, out_path

    try:
        proc, out_bytes = _run_subprocess_temp(_build_cmd, input_bytes=raw, input_suffix=ext or ".wav")
    except subprocess.TimeoutExpired as exc:
        raise MediaError("Audio transform timed out.", status_code=504) from exc

    if proc.returncode != 0 or not out_bytes:
        err = proc.stderr.decode("utf-8", errors="replace")[:400]
        raise MediaValidationError(f"FFmpeg audio transform failed: {err}", status_code=422)

    res_probe = probe_media_bytes(
        out_bytes,
        path=f"audio.{out_fmt}",
        mime_type=_FORMAT_TO_MIME.get(out_fmt, "audio/wav"),
    )
    return out_bytes, res_probe


def mux_av_bytes(
    video_bytes: bytes,
    audio_bytes: bytes,
    spec: Optional[MediaTransformSpec] = None,
) -> Tuple[bytes, MediaProbeResult]:
    """Mux separate video and audio streams via FFmpeg into faststart MP4 (or WebM)."""
    if not video_bytes or not audio_bytes:
        raise MediaValidationError("Both video_bytes and audio_bytes must be non-empty.", status_code=422)
    ffmpeg = _require_ffmpeg()
    eff_spec = validate_transform_spec(spec or MediaTransformSpec(), modality="video")
    lufs = eff_spec.audio_lufs if eff_spec.audio_lufs is not None else -14.0
    out_fmt = (eff_spec.output_format or "mp4").lower()
    if out_fmt not in ("mp4", "webm"):
        out_fmt = "mp4"

    with tempfile.TemporaryDirectory() as tmpdir:
        os.chmod(tmpdir, 0o700)
        v_path = os.path.join(tmpdir, "video_in.mp4")
        a_path = os.path.join(tmpdir, "audio_in.wav")
        out_path = os.path.join(tmpdir, f"muxed.{out_fmt}")
        with open(v_path, "wb") as vf:
            vf.write(video_bytes)
        with open(a_path, "wb") as af:
            af.write(audio_bytes)

        cmd = [
            ffmpeg, "-v", "error", "-y",
            "-i", v_path,
            "-i", a_path,
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-af", f"loudnorm=I={lufs:.1f}:TP=-1.5:LRA=11",
            "-shortest",
        ]
        if out_fmt == "webm":
            cmd.extend(["-c:v", "libvpx-vp9", "-c:a", "libopus", "-b:a", "128k"])
        else:
            cmd.extend(["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"])
        cmd.append(out_path)

        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=FFMPEG_TIMEOUT_SEC, shell=False)
        except subprocess.TimeoutExpired as exc:
            raise MediaError("AV muxing timed out.", status_code=504) from exc

        if proc.returncode != 0 or not os.path.isfile(out_path):
            # Fallback: re-encode video stream if -c:v copy incompatible with container
            if out_fmt == "mp4":
                cmd_re = [
                    ffmpeg, "-v", "error", "-y",
                    "-i", v_path, "-i", a_path,
                    "-map", "0:v:0", "-map", "1:a:0",
                    "-vf", "setsar=1,format=yuv420p",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                    "-af", f"loudnorm=I={lufs:.1f}:TP=-1.5:LRA=11",
                    "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart",
                    out_path,
                ]
                proc = subprocess.run(cmd_re, capture_output=True, timeout=FFMPEG_TIMEOUT_SEC, shell=False)
        if proc.returncode != 0 or not os.path.isfile(out_path):
            err = proc.stderr.decode("utf-8", errors="replace")[:400]
            raise MediaValidationError(f"FFmpeg mux failed: {err}", status_code=422)

        with open(out_path, "rb") as f:
            out_bytes = f.read()

    return out_bytes, probe_media_bytes(out_bytes, path=f"muxed.{out_fmt}", mime_type=_FORMAT_TO_MIME[out_fmt])


def extract_video_poster_bytes(
    raw: bytes,
    w: Optional[int] = None,
    h: Optional[int] = None,
    fmt: str = "webp",
) -> bytes:
    """Extract a poster frame from a video and optionally resize/encode it."""
    if not raw:
        raise MediaValidationError("Empty (0-byte) video payload.", status_code=422)
    ffmpeg = _require_ffmpeg()

    def _build_cmd(tmpdir: str, in_path: str):
        out_path = os.path.join(tmpdir, "poster.png")
        return (
            [ffmpeg, "-v", "error", "-y", "-i", in_path, "-frames:v", "1", out_path],
            out_path,
        )

    try:
        proc, png_bytes = _run_subprocess_temp(_build_cmd, input_bytes=raw, input_suffix=".mp4")
    except subprocess.TimeoutExpired as exc:
        raise MediaError("Poster extraction timed out.", status_code=504) from exc

    if proc.returncode != 0 or not png_bytes:
        raise MediaValidationError(
            f"Could not extract poster frame: {proc.stderr.decode('utf-8', errors='replace')[:300]}",
            status_code=422,
        )

    out_fmt = (fmt or "webp").strip().lstrip(".").lower()
    if w is None and h is None and out_fmt == "png":
        return png_bytes
    spec = MediaTransformSpec(
        target_width=w,
        target_height=h,
        fit_mode="contain",
        output_format=out_fmt,
    )
    out_bytes, _ = transform_image_bytes(png_bytes, spec, source_ext=".png")
    return out_bytes


# ---------------------------------------------------------------------------
# 3D Mesh Transforms (.glb / .gltf / .obj / .stl / .ply / .spz)
# ---------------------------------------------------------------------------

def _clone_vec3_accessor(gltf: Dict[str, Any], bin_data: bytearray, acc_idx: int) -> int:
    """Clone a FLOAT VEC3 accessor into a fresh bufferView so mutations never alias."""
    src_acc = gltf["accessors"][acc_idx]
    pts = _read_vec3_f32(gltf, bin_data, acc_idx)
    raw_bytes = b"".join(struct.pack("<3f", *p) for p in pts)
    while len(bin_data) % 4 != 0:
        bin_data.append(0)
    bv_off = len(bin_data)
    bin_data.extend(raw_bytes)
    while len(bin_data) % 4 != 0:
        bin_data.append(0)

    src_bv = gltf["bufferViews"][src_acc["bufferView"]]
    new_bv: Dict[str, Any] = {
        "buffer": 0,
        "byteOffset": bv_off,
        "byteLength": len(raw_bytes),
    }
    if "target" in src_bv:
        new_bv["target"] = src_bv["target"]
    bvs = gltf.setdefault("bufferViews", [])
    bvs.append(new_bv)
    new_bv_idx = len(bvs) - 1

    new_acc = copy.deepcopy(src_acc)
    new_acc["bufferView"] = new_bv_idx
    new_acc.pop("byteOffset", None)
    accs = gltf.setdefault("accessors", [])
    accs.append(new_acc)
    return len(accs) - 1


def _validate_glb_geometry_for_transform(gltf: Dict[str, Any]) -> None:
    ext_req = set(gltf.get("extensionsRequired") or [])
    ext_used = set(gltf.get("extensionsUsed") or [])
    if "KHR_draco_mesh_compression" in ext_req or "KHR_draco_mesh_compression" in ext_used:
        raise MediaValidationError("Draco-compressed GLB meshes cannot be transformed in-place.", status_code=422)
    if "KHR_mesh_quantization" in ext_req or "KHR_mesh_quantization" in ext_used:
        raise MediaValidationError("Quantized GLB meshes (KHR_mesh_quantization) are not supported for transform.", status_code=422)

    accessors = gltf.get("accessors") or []
    for mesh in gltf.get("meshes") or []:
        for prim in mesh.get("primitives") or []:
            p_ext = prim.get("extensions") or {}
            if "KHR_draco_mesh_compression" in p_ext:
                raise MediaValidationError("Draco-compressed GLB primitive rejected.", status_code=422)
            attrs = prim.get("attributes") or {}
            for attr_name in ("POSITION", "NORMAL"):
                if attr_name not in attrs:
                    continue
                idx = int(attrs[attr_name])
                if not (0 <= idx < len(accessors)):
                    raise MediaValidationError(f"Invalid {attr_name} accessor index {idx}.", status_code=422)
                acc = accessors[idx]
                if "sparse" in acc:
                    raise MediaValidationError(f"Sparse {attr_name} accessors are not supported.", status_code=422)
                if int(acc.get("componentType", 0)) != 5126 or acc.get("type") != "VEC3":
                    raise MediaValidationError(
                        f"Expected FLOAT (5126) VEC3 for {attr_name}, got {acc.get('componentType')} / {acc.get('type')}.",
                        status_code=422,
                    )
                if "bufferView" not in acc:
                    raise MediaValidationError(f"{attr_name} accessor missing bufferView.", status_code=422)


def _largest_pot_leq(n: int) -> int:
    if n <= 1:
        return 1
    p = 1
    while p * 2 <= n:
        p *= 2
    return p


def _downscale_glb_textures(
    gltf: Dict[str, Any],
    bin_data: bytearray,
    max_px: Optional[int],
    pot_textures: bool,
) -> None:
    if max_px is None and not pot_textures:
        return
    images = gltf.get("images") or []
    bvs = gltf.get("bufferViews") or []
    for img in images:
        img_bytes: Optional[bytes] = None
        mime = (img.get("mimeType") or "").lower()
        is_bv = "bufferView" in img
        if is_bv:
            bv_idx = int(img["bufferView"])
            bv = bvs[bv_idx]
            off = int(bv.get("byteOffset", 0))
            ln = int(bv.get("byteLength", 0))
            img_bytes = bytes(bin_data[off : off + ln])
        elif isinstance(img.get("uri"), str) and img["uri"].startswith("data:"):
            img_bytes = _decode_data_uri(img["uri"])
            if not mime and ";" in img["uri"]:
                mime = img["uri"][5:].split(";", 1)[0].lower()
        if not img_bytes:
            continue

        dims = _probe_embedded_image_dims(img_bytes)
        if not dims:
            continue
        w, h = dims
        target_w, target_h = w, h
        if max_px is not None and max(w, h) > max_px:
            scale = max_px / float(max(w, h))
            target_w = max(MIN_DIM, int(round(w * scale)))
            target_h = max(MIN_DIM, int(round(h * scale)))
        if pot_textures:
            cap = max_px if max_px is not None else max(target_w, target_h)
            target_w = max(MIN_DIM, _largest_pot_leq(min(target_w, cap)))
            target_h = max(MIN_DIM, _largest_pot_leq(min(target_h, cap)))

        if (target_w, target_h) == (w, h):
            continue

        out_fmt = "jpeg" if "jpeg" in mime or "jpg" in mime else ("webp" if "webp" in mime else "png")
        tx_spec = MediaTransformSpec(
            target_width=target_w,
            target_height=target_h,
            fit_mode="fill",
            output_format=out_fmt,
        )
        new_bytes, _ = transform_image_bytes(img_bytes, tx_spec, source_ext=f".{out_fmt}")
        if is_bv:
            while len(bin_data) % 4 != 0:
                bin_data.append(0)
            new_off = len(bin_data)
            bin_data.extend(new_bytes)
            while len(bin_data) % 4 != 0:
                bin_data.append(0)
            bvs.append({"buffer": 0, "byteOffset": new_off, "byteLength": len(new_bytes)})
            img["bufferView"] = len(bvs) - 1
            img["mimeType"] = _FORMAT_TO_MIME[out_fmt]
        else:
            b64 = base64.b64encode(new_bytes).decode("ascii")
            img["uri"] = f"data:{_FORMAT_TO_MIME[out_fmt]};base64,{b64}"


def transform_3d_bytes(
    raw: bytes,
    ext: str,
    spec: MediaTransformSpec,
) -> Tuple[bytes, MediaProbeResult]:
    """Scale/normalize/downscale-textures for .glb, .gltf, .obj, .stl, .ply; reject .spz with 415."""
    if not raw:
        raise MediaValidationError("Empty (0-byte) 3D payload.", status_code=422)
    validate_transform_spec(spec, modality="model3d")

    norm_ext = ("." + (ext or "").strip().lstrip(".").lower()) if ext else ""
    if not norm_ext:
        norm_ext, _ = _guess_mime_and_ext(raw)

    if norm_ext == ".spz" or raw.startswith(b"NGSP"):
        raise UnsupportedCodecError(
            "Destructive .spz Gaussian splat re-encoding is unsupported; adjust viewport render-scale / point-budget instead.",
            status_code=415,
        )

    if norm_ext in (".obj", ".stl", ".ply"):
        try:
            glb_bytes = file_inspector.mesh_bytes_to_glb(raw, norm_ext)
        except Exception as exc:
            raise MediaValidationError(f"Failed to parse {norm_ext} mesh: {exc}", status_code=422) from exc
    elif norm_ext == ".gltf":
        try:
            gltf_doc = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            raise MediaValidationError(f"Malformed glTF JSON: {exc}", status_code=422) from exc
        buffers = gltf_doc.get("buffers") or []
        bin_chunk = bytearray()
        if buffers:
            if len(buffers) > 1:
                raise MediaValidationError("Multi-buffer .gltf files must be packed into .glb first.", status_code=422)
            uri = buffers[0].get("uri")
            if not uri or not isinstance(uri, str) or not uri.startswith("data:"):
                raise MediaValidationError(
                    "External .bin buffer URIs in .gltf are unsupported; embed data: URI or use .glb.",
                    status_code=422,
                )
            try:
                bin_chunk = bytearray(_decode_data_uri(uri))
            except MediaValidationError:
                raise
            except Exception as exc:
                raise MediaValidationError(f"Malformed glTF embedded buffer data URI: {exc}", status_code=422) from exc
        glb_bytes = pack_glb(gltf_doc, bytes(bin_chunk))
    elif norm_ext == ".glb" or raw.startswith(b"glTF"):
        glb_bytes = raw
    else:
        raise UnsupportedCodecError(f"Unsupported 3D format '{norm_ext}'.", status_code=415)

    try:
        gltf, bin_data = parse_glb(glb_bytes)
    except ValueError as exc:
        raise MediaValidationError(f"Invalid GLB binary: {exc}", status_code=422) from exc

    _validate_glb_geometry_for_transform(gltf)

    nodes = gltf.get("nodes") or []
    meshes = gltf.get("meshes") or []
    skins = gltf.get("skins") or []
    joint_set = {int(j) for sk in skins for j in (sk.get("joints") or [])}

    world_mats = _compute_world_matrices(gltf)

    # Identify mesh-node pairs; if a mesh is shared by multiple nodes, clone the mesh per extra node
    # so baking each node's world TRS never interferes with another node.
    mesh_node_refs: List[Tuple[int, int, List[float]]] = []
    seen_meshes: Dict[int, int] = {}
    for n_idx, node in enumerate(nodes):
        if "mesh" not in node:
            continue
        m_idx = int(node["mesh"])
        if not (0 <= m_idx < len(meshes)):
            continue
        m_world = world_mats.get(n_idx, _mat4_identity())
        if m_idx in seen_meshes:
            # Clone mesh object (primitives will clone shared accessors below)
            cloned_mesh = copy.deepcopy(meshes[m_idx])
            meshes.append(cloned_mesh)
            m_idx = len(meshes) - 1
            node["mesh"] = m_idx
        else:
            seen_meshes[m_idx] = n_idx
        mesh_node_refs.append((n_idx, m_idx, m_world))
        # Clear TRS on non-joint mesh nodes and non-joint ancestor nodes since m_world is baked into vertices
        if n_idx not in joint_set:
            for tr_k in ("translation", "rotation", "scale", "matrix"):
                node.pop(tr_k, None)

    # Clear TRS on non-joint parent/container nodes of mesh nodes so baked m_world isn't double-applied
    parent_of: Dict[int, int] = {}
    for p_idx, p_node in enumerate(nodes):
        for ch_idx in p_node.get("children") or []:
            parent_of[int(ch_idx)] = p_idx
    for n_idx, _, _ in mesh_node_refs:
        cur = parent_of.get(n_idx)
        seen_anc = set()
        while cur is not None and cur not in seen_anc and 0 <= cur < len(nodes):
            seen_anc.add(cur)
            if cur not in joint_set:
                for tr_k in ("translation", "rotation", "scale", "matrix"):
                    nodes[cur].pop(tr_k, None)
            cur = parent_of.get(cur)

    # Also handle orphan meshes not referenced by any node
    for m_idx in range(len(meshes)):
        if m_idx not in seen_meshes and not any(r[1] == m_idx for r in mesh_node_refs):
            mesh_node_refs.append((-1, m_idx, _mat4_identity()))

    # Clone shared POSITION / NORMAL accessors before mutation so nothing double-scales
    seen_pos_acc: set = set()
    seen_nrm_acc: set = set()
    prim_work_list: List[Tuple[Dict[str, Any], List[float]]] = []

    for _, m_idx, m_world in mesh_node_refs:
        for prim in meshes[m_idx].get("primitives") or []:
            attrs = prim.get("attributes") or {}
            if "POSITION" not in attrs:
                continue
            pos_idx = int(attrs["POSITION"])
            if pos_idx in seen_pos_acc:
                pos_idx = _clone_vec3_accessor(gltf, bin_data, pos_idx)
                attrs["POSITION"] = pos_idx
            seen_pos_acc.add(pos_idx)

            if "NORMAL" in attrs:
                nrm_idx = int(attrs["NORMAL"])
                if nrm_idx in seen_nrm_acc:
                    nrm_idx = _clone_vec3_accessor(gltf, bin_data, nrm_idx)
                    attrs["NORMAL"] = nrm_idx
                seen_nrm_acc.add(nrm_idx)

            prim_work_list.append((prim, m_world))

    # Step 1: Bake pre-scale node world TRS into vertices & normals, collect Y bounds
    baked_positions: Dict[int, List[Tuple[float, float, float]]] = {}
    baked_normals: Dict[int, List[Tuple[float, float, float]]] = {}
    min_y = float("inf")
    max_y = float("-inf")

    for prim, m_world in prim_work_list:
        attrs = prim["attributes"]
        pos_idx = int(attrs["POSITION"])
        raw_pts = _read_vec3_f32(gltf, bin_data, pos_idx)
        w_pts = [_mat4_transform_point(m_world, p) for p in raw_pts]
        baked_positions[pos_idx] = w_pts
        for _, py, _ in w_pts:
            if py < min_y:
                min_y = py
            if py > max_y:
                max_y = py
        if "NORMAL" in attrs:
            nrm_idx = int(attrs["NORMAL"])
            raw_nrm = _read_vec3_f32(gltf, bin_data, nrm_idx)
            w_nrm = [_mat4_transform_dir(m_world, n) for n in raw_nrm]
            baked_normals[nrm_idx] = w_nrm

    # Step 2: Determine effective (sx, sy, sz) scale vector
    sx, sy, sz = 1.0, 1.0, 1.0
    if spec.scale_factor is not None:
        sx = sy = sz = float(spec.scale_factor)
    if spec.mesh_scale is not None:
        sx *= float(spec.mesh_scale[0])
        sy *= float(spec.mesh_scale[1])
        sz *= float(spec.mesh_scale[2])
    if spec.mesh_target_height_m is not None:
        if not baked_positions:
            raise MediaValidationError("GLB contains no vertex POSITION data.", status_code=422)
        span_y = (max_y - min_y) * sy
        if span_y < 1e-6:
            raise MediaValidationError(
                "Cannot normalize mesh_target_height_m on zero-height mesh (max_y - min_y < 1e-6).",
                status_code=422,
            )
        k = float(spec.mesh_target_height_m) / span_y
        sx *= k
        sy *= k
        sz *= k

    # Step 3: Apply scale to baked positions & inverse-transpose normals + write back (preserving byteStride)
    inv_sx = 1.0 / sx
    inv_sy = 1.0 / sy
    inv_sz = 1.0 / sz

    for pos_idx, w_pts in baked_positions.items():
        scaled_pts = [(x * sx, y * sy, z * sz) for (x, y, z) in w_pts]
        _write_vec3_f32(gltf, bin_data, pos_idx, scaled_pts)

    for nrm_idx, w_nrm in baked_normals.items():
        scaled_nrms: List[Tuple[float, float, float]] = []
        for nx, ny, nz in w_nrm:
            tx, ty, tz = nx * inv_sx, ny * inv_sy, nz * inv_sz
            mag = math.sqrt(tx * tx + ty * ty + tz * tz)
            if mag < 1e-12:
                scaled_nrms.append((0.0, 1.0, 0.0))
            else:
                scaled_nrms.append((tx / mag, ty / mag, tz / mag))
        _write_vec3_f32(gltf, bin_data, nrm_idx, scaled_nrms)

    # Step 4: Scale rigged skins (inverseBindMatrices translations, joint translations, anim translation keyframes)
    if (sx, sy, sz) != (1.0, 1.0, 1.0):
        for sk in skins:
            if "inverseBindMatrices" in sk:
                ibm_acc_idx = int(sk["inverseBindMatrices"])
                ibm_acc = gltf["accessors"][ibm_acc_idx]
                if int(ibm_acc.get("componentType", 0)) == 5126 and ibm_acc.get("type") == "MAT4":
                    bv = gltf["bufferViews"][ibm_acc["bufferView"]]
                    stride = int(bv.get("byteStride") or 64)
                    base = int(bv.get("byteOffset", 0)) + int(ibm_acc.get("byteOffset", 0))
                    for i in range(int(ibm_acc["count"])):
                        mat = list(struct.unpack_from("<16f", bin_data, base + i * stride))
                        mat[12] *= sx
                        mat[13] *= sy
                        mat[14] *= sz
                        struct.pack_into("<16f", bin_data, base + i * stride, *mat)

        for j_idx in joint_set:
            if 0 <= j_idx < len(nodes):
                jnode = nodes[j_idx]
                if "translation" in jnode and len(jnode["translation"]) == 3:
                    tx, ty, tz = jnode["translation"]
                    jnode["translation"] = [float(tx) * sx, float(ty) * sy, float(tz) * sz]

        scaled_anim_acc: set = set()
        for anim in gltf.get("animations") or []:
            samplers = anim.get("samplers") or []
            for ch in anim.get("channels") or []:
                target = ch.get("target") or {}
                if target.get("path") == "translation" and int(target.get("node", -1)) in joint_set:
                    s_idx = int(ch["sampler"])
                    if 0 <= s_idx < len(samplers):
                        out_acc_idx = int(samplers[s_idx]["output"])
                        if out_acc_idx not in scaled_anim_acc:
                            scaled_anim_acc.add(out_acc_idx)
                            out_acc = gltf["accessors"][out_acc_idx]
                            if int(out_acc.get("componentType", 0)) == 5126 and out_acc.get("type") == "VEC3":
                                kpts = _read_vec3_f32(gltf, bin_data, out_acc_idx)
                                s_kpts = [(x * sx, y * sy, z * sz) for (x, y, z) in kpts]
                                _write_vec3_f32(gltf, bin_data, out_acc_idx, s_kpts)

    # Step 5: Downscale embedded textures if requested
    _downscale_glb_textures(gltf, bin_data, spec.mesh_max_texture_px, spec.mesh_pot_textures)

    out_bytes = pack_glb(gltf, bytes(bin_data))
    return out_bytes, probe_media_bytes(out_bytes, path="model.glb", mime_type="model/gltf-binary")


# ---------------------------------------------------------------------------
# DXF CAD Scaling & SVG Export
# ---------------------------------------------------------------------------

def transform_dxf_bytes(
    raw: bytes,
    spec: MediaTransformSpec,
) -> Tuple[bytes, MediaProbeResult]:
    """Scale DXF LINE/CIRCLE geometry by dxf_unit_scale / scale_factor, or export sanitized SVG."""
    if not raw:
        raise MediaValidationError("Empty (0-byte) DXF payload.", status_code=422)
    validate_transform_spec(spec, modality="vector")

    scale = 1.0
    if spec.dxf_unit_scale is not None:
        scale = float(spec.dxf_unit_scale)
    elif spec.scale_factor is not None:
        scale = float(spec.scale_factor)

    out_fmt = (spec.output_format or "dxf").lower()
    if out_fmt == "svg":
        info = file_inspector._inspect_dxf(raw)
        segs = [(s[0] * scale, s[1] * scale, s[2] * scale, s[3] * scale) for s in (info.get("segments") or [])]
        circs = [(c[0] * scale, c[1] * scale, c[2] * scale) for c in (info.get("circles") or [])]
        xs = [x for s in segs for x in (s[0], s[2])] + [x for cx, _, r in circs for x in (cx - r, cx + r)]
        ys = [y for s in segs for y in (s[1], s[3])] + [y for _, cy, r in circs for y in (cy - r, cy + r)]
        if xs and ys:
            min_x, min_y, max_x, max_y = min(xs), min(ys), max(xs), max(ys)
        else:
            min_x, min_y, max_x, max_y = 0.0, 0.0, 100.0, 100.0
        vb_w = max(1e-3, max_x - min_x)
        vb_h = max(1e-3, max_y - min_y)
        pad = max(vb_w, vb_h) * 0.05
        vx, vy, vw, vh = min_x - pad, min_y - pad, vb_w + 2 * pad, vb_h + 2 * pad
        w_attr = spec.target_width or int(max(64, min(2048, round(vw))))
        h_attr = spec.target_height or int(max(64, min(2048, round(vh))))
        stroke_w = max(vw, vh) * 0.003

        svg_el = ET.Element(
            "svg",
            {
                "xmlns": "http://www.w3.org/2000/svg",
                "viewBox": f"{vx:g} {vy:g} {vw:g} {vh:g}",
                "width": str(w_attr),
                "height": str(h_attr),
            },
        )
        g_el = ET.SubElement(
            svg_el,
            "g",
            {
                "fill": "none",
                "stroke": "#111111",
                "stroke-width": f"{stroke_w:g}",
                "transform": f"translate(0, {min_y + max_y:g}) scale(1, -1)",
            },
        )
        for x1, y1, x2, y2 in segs:
            ET.SubElement(g_el, "line", {"x1": f"{x1:g}", "y1": f"{y1:g}", "x2": f"{x2:g}", "y2": f"{y2:g}"})
        for cx, cy, r in circs:
            ET.SubElement(g_el, "circle", {"cx": f"{cx:g}", "cy": f"{cy:g}", "r": f"{abs(r):g}"})

        svg_bytes = ET.tostring(svg_el, encoding="utf-8", xml_declaration=True)
        return svg_bytes, probe_media_bytes(svg_bytes, path="drawing.svg", mime_type="image/svg+xml")

    if out_fmt != "dxf":
        raise UnsupportedCodecError(f"Unsupported DXF export format '{out_fmt}'.", status_code=415)

    # Scale DXF LINE/CIRCLE (and coordinate group codes 10,20,30,11,21,31,40 inside those entities)
    lines = raw.decode("utf-8", errors="replace").splitlines()
    out_lines = list(lines)
    n_pairs = len(lines) // 2
    idx = 0
    while idx < n_pairs:
        code = lines[2 * idx].strip()
        val = lines[2 * idx + 1].strip()
        if code == "0" and val in ("LINE", "CIRCLE", "ARC", "POINT"):
            j = idx + 1
            while j < n_pairs and lines[2 * j].strip() != "0":
                c = lines[2 * j].strip()
                if c in ("10", "20", "30", "11", "21", "31", "40"):
                    try:
                        scaled_v = float(lines[2 * j + 1].strip()) * scale
                        out_lines[2 * j + 1] = f"{scaled_v:.6f}".rstrip("0").rstrip(".") or "0"
                    except ValueError:
                        pass
                j += 1
            idx = j
            continue
        idx += 1

    out_bytes = ("\n".join(out_lines) + ("\n" if raw.endswith(b"\n") else "")).encode("utf-8")
    return out_bytes, probe_media_bytes(out_bytes, path="drawing.dxf", mime_type="application/dxf")


# ---------------------------------------------------------------------------
# Thread-Safe Atomic Bounded Disk LRU Preview Cache (§3.4)
# ---------------------------------------------------------------------------

def _sanitize_cache_token(tok: str, fallback: str = "x") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "", (tok or "").strip())
    return cleaned or fallback


class LocalMediaPreviewCache:
    """Thread-safe bounded disk LRU cache for resized preview thumbnails/proxies."""

    def __init__(
        self,
        cache_dir: Union[str, Path],
        *,
        max_bytes: int = DEFAULT_PREVIEW_CACHE_BYTES,
    ) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.max_bytes = max(1, int(max_bytes))
        self._lock = threading.Lock()
        self._seq = 0
        self._entries: Dict[str, Tuple[int, int]] = {}  # filename -> (size_bytes, lru_seq)
        self._total_bytes = 0
        self._scan_existing()

    def _scan_existing(self) -> None:
        items: List[Tuple[float, str, int]] = []
        for entry in self.cache_dir.iterdir():
            if not entry.is_file() or entry.name.startswith(".tmp_"):
                continue
            try:
                st = entry.stat()
                items.append((st.st_mtime, entry.name, st.st_size))
            except OSError:
                continue
        items.sort(key=lambda x: x[0])
        for _, name, sz in items:
            self._seq += 1
            self._entries[name] = (sz, self._seq)
            self._total_bytes += sz
        self._evict_if_needed(protected=None)

    def _filename(self, source_sha256: str, spec_sha256: str, ext: str) -> str:
        s_sha = _sanitize_cache_token(source_sha256, "src")
        p_sha = _sanitize_cache_token(spec_sha256, "spec")
        s_ext = _sanitize_cache_token(ext.lstrip("."), "webp").lower()
        return f"{s_sha}_{p_sha}.{s_ext}"

    def _evict_if_needed(self, protected: Optional[str]) -> None:
        if self._total_bytes <= self.max_bytes:
            return
        # Evict oldest sequence entries first
        ordered = sorted(self._entries.items(), key=lambda kv: kv[1][1])
        for fname, (sz, _) in ordered:
            if self._total_bytes <= self.max_bytes:
                break
            if fname == protected and len(self._entries) > 1:
                continue
            fpath = self.cache_dir / fname
            try:
                fpath.unlink(missing_ok=True)
            except OSError:
                pass
            self._entries.pop(fname, None)
            self._total_bytes = max(0, self._total_bytes - sz)

    def get(self, source_sha256: str, spec_sha256: str, ext: str = "webp") -> Optional[bytes]:
        fname = self._filename(source_sha256, spec_sha256, ext)
        fpath = self.cache_dir / fname
        with self._lock:
            if fname not in self._entries and not fpath.is_file():
                return None
            try:
                data = fpath.read_bytes()
            except OSError:
                old = self._entries.pop(fname, None)
                if old:
                    self._total_bytes = max(0, self._total_bytes - old[0])
                return None
            self._seq += 1
            self._entries[fname] = (len(data), self._seq)
            return data

    def put(self, source_sha256: str, spec_sha256: str, ext: str, data: bytes) -> Path:
        fname = self._filename(source_sha256, spec_sha256, ext)
        final_path = self.cache_dir / fname
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        # Write atomically to sibling temp file before acquiring lock for rename/accounting
        fd, tmp_name = tempfile.mkstemp(prefix=".tmp_", suffix=".part", dir=str(self.cache_dir))
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                try:
                    os.fsync(f.fileno())
                except OSError:
                    pass
            with self._lock:
                os.replace(tmp_path, final_path)
                old = self._entries.pop(fname, None)
                if old:
                    self._total_bytes = max(0, self._total_bytes - old[0])
                self._seq += 1
                self._entries[fname] = (len(data), self._seq)
                self._total_bytes += len(data)
                self._evict_if_needed(protected=fname if len(data) <= self.max_bytes else None)
        except Exception:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise
        return final_path

    def stats(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "cache_dir": str(self.cache_dir),
                "entries": len(self._entries),
                "total_bytes": self._total_bytes,
                "max_bytes": self.max_bytes,
            }
