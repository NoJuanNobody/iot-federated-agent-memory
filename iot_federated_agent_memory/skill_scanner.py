"""Hard-drive skill scanner, portable bundler, and shared mesh skill catalog for TinCan.

Discovers agent skills (folders containing ``SKILL.md`` plus companion scripts,
references, and resources) across well-known AI harness directories
(``~/.agents/skills``, ``~/.claude/skills``, ``~/.gemini/skills``,
``~/.cursor/skills``, ``~/.codex/skills``, ``~/.tincan/skills``, etc.) and
optional deep project roots on the user's hard drive.

Nothing in :func:`scan_local_skills` modifies or deletes files on disk.
Before packing or publishing skills to share with others, every skill is
audited for accidental secrets (API keys, private keys, ``.env`` files) and
sensitive files are excluded by default.
"""

from __future__ import annotations

import base64
import contextlib
import glob
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import stat
import tarfile
import tempfile
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from . import drive_mirror

BUNDLE_FORMAT = "tincan.skills.bundle.v1"

# Directories never descended into while scanning for skills.
SCAN_SKIP_DIRS = frozenset(drive_mirror.SKIP_DIR_NAMES) | frozenset({
    ".Trash", ".Spotlight-V100", ".fseventsd", ".vol", "Movies", "Music",
    "Photos Library.photoslibrary", "venv", ".venv", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", ".cache", "node_modules",
})

# Files inside a skill directory that should never be bundled by default.
SENSITIVE_FILENAMES = frozenset({
    ".env", ".env.local", ".env.production", ".env.development",
    "id_rsa", "id_ed25519", "id_ecdsa", "credentials.json", "secrets.json",
    ".npmrc", ".netrc", ".pypirc", "service-account.json",
})
SENSITIVE_EXTENSIONS = frozenset({".pem", ".key", ".p12", ".pfx", ".keystore"})
IGNORED_SKILL_SUBDIRS = frozenset({
    ".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".DS_Store",
})

MAX_SKILL_FILE_BYTES = 2 * 1024 * 1024  # 2 MiB per file inside a skill
MAX_SKILL_TOTAL_BYTES = 10 * 1024 * 1024  # 10 MiB per skill bundle
MAX_BUNDLE_TOTAL_BYTES = 50 * 1024 * 1024  # 50 MiB per multi-skill archive

_SECRET_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("OpenAI/OpenRouter key", re.compile(r"\bsk-(?:or-v1-|ant-|proj-)?[A-Za-z0-9_\-]{20,}\b")),
    ("GitHub token", re.compile(r"\b(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z\-_]{30,}\b")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Slack token", re.compile(r"\bxox[baprs]-[0-9A-Za-z\-]{20,}\b")),
    ("Private key block", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
)


@dataclass
class SkillRecord:
    """Metadata for a discovered skill on the local hard drive."""
    name: str
    description: str
    path: str
    skill_md_path: str
    source: str
    tags: List[str] = field(default_factory=list)
    file_count: int = 1
    total_bytes: int = 0
    sha256: str = ""
    modified_at: float = 0.0
    is_builtin: bool = False
    warnings: List[str] = field(default_factory=list)
    files: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# Hidden directories allowed to be descended into during deep scans (project-local harness dirs).
_ALLOWED_HIDDEN_HARNESS_DIRS = frozenset({
    ".agents", ".claude", ".gemini", ".cursor", ".codex", ".copilot",
    ".opencode", ".windsurf", ".codeium", ".cline", ".roo", ".kilocode",
    ".kiro", ".goose", ".amp", ".continue", ".trae", ".aider", ".qwen",
    ".github", ".tincan",
})


def default_skill_roots(
    home: Optional[str] = None,
    include_builtin: bool = False,
) -> List[Tuple[str, str, bool]]:
    """Return ``(path, source_label, is_builtin)`` tuples for known AI harness skill dirs."""
    home_dir = os.path.realpath(os.path.expanduser(home or "~"))
    candidates: List[Tuple[str, str, bool]] = [
        (os.path.join(home_dir, ".agents", "skills"), "agents", False),
        (os.path.join(home_dir, ".claude", "skills"), "claude", False),
        (os.path.join(home_dir, ".gemini", "skills"), "gemini", False),
        (os.path.join(home_dir, ".gemini", "config", "skills"), "gemini-config", False),
        (os.path.join(home_dir, ".gemini", "antigravity", "skills"), "antigravity", False),
        (os.path.join(home_dir, ".cursor", "skills"), "cursor", False),
        (os.path.join(home_dir, ".codex", "skills"), "codex", False),
        (os.path.join(home_dir, ".copilot", "skills"), "copilot", False),
        (os.path.join(home_dir, ".opencode", "skills"), "opencode", False),
        (os.path.join(home_dir, ".config", "opencode", "skills"), "opencode", False),
        (os.path.join(home_dir, ".config", "opencode", "skill"), "opencode", False),
        (os.path.join(home_dir, ".windsurf", "skills"), "windsurf", False),
        (os.path.join(home_dir, ".codeium", "windsurf", "skills"), "windsurf", False),
        (os.path.join(home_dir, ".cline", "skills"), "cline", False),
        (os.path.join(home_dir, ".roo", "skills"), "roo", False),
        (os.path.join(home_dir, ".kilocode", "skills"), "kilocode", False),
        (os.path.join(home_dir, ".kiro", "skills"), "kiro", False),
        (os.path.join(home_dir, ".goose", "skills"), "goose", False),
        (os.path.join(home_dir, ".config", "goose", "skills"), "goose", False),
        (os.path.join(home_dir, ".amp", "skills"), "amp", False),
        (os.path.join(home_dir, ".config", "amp", "skills"), "amp", False),
        (os.path.join(home_dir, ".continue", "skills"), "continue", False),
        (os.path.join(home_dir, ".trae", "skills"), "trae", False),
        (os.path.join(home_dir, ".aider", "skills"), "aider", False),
        (os.path.join(home_dir, ".qwen", "skills"), "qwen", False),
        (os.path.join(home_dir, ".tincan", "skills"), "tincan", False),
    ]
    # Plugin skill folders (e.g. ~/.gemini/config/plugins/<plugin>/skills, ~/.claude/plugins/*/skills)
    plugin_glob = os.path.join(home_dir, ".gemini", "config", "plugins", "*", "skills")
    for p in sorted(glob.glob(plugin_glob)):
        plugin_name = os.path.basename(os.path.dirname(p))
        candidates.append((p, f"plugin:{plugin_name}", True))

    for claude_glob in (
        os.path.join(home_dir, ".claude", "plugins", "*", "skills"),
        os.path.join(home_dir, ".claude", "plugins", "*", "*", "skills"),
    ):
        for p in sorted(glob.glob(claude_glob)):
            plugin_name = os.path.basename(os.path.dirname(p))
            candidates.append((p, f"claude-plugin:{plugin_name}", True))

    if include_builtin:
        candidates.append((
            os.path.join(home_dir, ".gemini", "antigravity-cli", "builtin", "skills"),
            "builtin",
            True,
        ))
    else:
        candidates = [c for c in candidates if not c[2]]

    seen: set[str] = set()
    existing: List[Tuple[str, str, bool]] = []
    for p, src, builtin in candidates:
        if not os.path.isdir(p):
            continue
        rp = os.path.realpath(p)
        if rp in seen:
            continue
        seen.add(rp)
        existing.append((p, src, builtin))
    return existing


def _strip_matching_quotes(value: str) -> str:
    s = value.strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


def parse_skill_md(text: str, fallback_name: str = "unnamed-skill") -> Dict[str, Any]:
    """Parse YAML frontmatter and fallback summary from a ``SKILL.md`` file."""
    meta: Dict[str, Any] = {
        "name": fallback_name,
        "description": "",
        "tags": [],
    }
    stripped = text.lstrip("\ufeff")
    body = stripped
    lines = stripped.splitlines()

    if lines and lines[0].strip() == "---":
        end_idx = None
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                end_idx = idx
                break
        if end_idx is not None:
            fm_lines = lines[1:end_idx]
            body = "\n".join(lines[end_idx + 1 :])
            i = 0
            while i < len(fm_lines):
                line = fm_lines[i]
                m = re.match(r"^([A-Za-z0-9_\-]+)\s*:\s*(.*)$", line)
                if not m:
                    i += 1
                    continue
                key = m.group(1).strip().lower()
                val = m.group(2).strip()
                if val in (">-", ">", ">+", "|", "|-", "|+"):
                    block: List[str] = []
                    i += 1
                    while i < len(fm_lines) and (fm_lines[i].startswith(" ") or fm_lines[i].startswith("\t") or fm_lines[i].strip() == ""):
                        block.append(fm_lines[i].strip())
                        i += 1
                    joined = " ".join(b for b in block if b).strip()
                    if key in ("name", "description"):
                        meta[key] = joined
                    continue
                if key == "tags":
                    if val.startswith("[") and val.endswith("]"):
                        items = [_strip_matching_quotes(x) for x in val[1:-1].split(",") if x.strip()]
                        meta["tags"] = [x for x in items if x]
                    elif val:
                        items = [_strip_matching_quotes(x) for x in val.split(",") if x.strip()]
                        meta["tags"] = [x for x in items if x]
                    else:
                        items = []
                        i += 1
                        while i < len(fm_lines) and re.match(r"^\s*-\s+(.+)$", fm_lines[i]):
                            item = _strip_matching_quotes(re.match(r"^\s*-\s+(.+)$", fm_lines[i]).group(1))
                            if item:
                                items.append(item)
                            i += 1
                        meta["tags"] = items
                        continue
                elif key in ("name", "description") and val:
                    meta[key] = _strip_matching_quotes(val)
                i += 1

    if not meta["description"]:
        for para in re.split(r"\n\s*\n", body.strip()):
            clean = para.strip()
            if not clean or clean.startswith("#") or clean.startswith("```"):
                continue
            meta["description"] = re.sub(r"\s+", " ", clean)[:280]
            break

    parsed_name = str(meta.get("name") or "").strip()
    meta["name"] = parsed_name if parsed_name else (fallback_name.strip() or "unnamed-skill")
    return meta


def _is_sensitive_file(rel_path: str) -> bool:
    base = os.path.basename(rel_path)
    lower = base.lower()
    if lower in SENSITIVE_FILENAMES or lower.startswith(".env."):
        return True
    _, ext = os.path.splitext(lower)
    return ext in SENSITIVE_EXTENSIONS


def _scan_text_for_secrets(text: str, rel_path: str) -> List[str]:
    warnings: List[str] = []
    for label, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            warnings.append(f"Possible {label} in {rel_path}")
    return warnings


def _collect_skill_files(skill_dir: str, include_sensitive: bool = False) -> Tuple[List[str], List[str]]:
    """Return ``(relative_paths, warnings)`` for files inside ``skill_dir``."""
    rel_paths: List[str] = []
    warnings: List[str] = []
    root_real = os.path.realpath(skill_dir)
    for cur_root, dirs, files in os.walk(root_real):
        dirs[:] = sorted(d for d in dirs if d not in IGNORED_SKILL_SUBDIRS and not d.startswith(".git"))
        for fname in sorted(files):
            if fname in (".DS_Store", ".git"):
                continue
            full = os.path.join(cur_root, fname)
            try:
                l_st = os.lstat(full)
            except OSError:
                continue
            resolved_rel: Optional[str] = None
            if stat.S_ISLNK(l_st.st_mode):
                # Only include symlinks that stay within the skill directory and resolve to a regular file
                target = os.path.realpath(full)
                if not (target == root_real or target.startswith(root_real + os.sep)):
                    continue
                try:
                    t_st = os.stat(target)
                except OSError:
                    continue
                if not stat.S_ISREG(t_st.st_mode):
                    continue
                resolved_rel = os.path.relpath(target, root_real).replace(os.sep, "/")
            elif not stat.S_ISREG(l_st.st_mode):
                continue

            rel = os.path.relpath(full, root_real).replace(os.sep, "/")
            is_sensitive = _is_sensitive_file(rel) or (
                resolved_rel is not None and _is_sensitive_file(resolved_rel)
            )
            if is_sensitive:
                warnings.append(
                    f"Sensitive file excluded: {rel}"
                    if not include_sensitive
                    else f"Sensitive file included: {rel}"
                )
                if not include_sensitive:
                    continue
            rel_paths.append(rel)
    return rel_paths, warnings


def inspect_skill_dir(
    skill_dir: str,
    source: str = "local",
    is_builtin: bool = False,
    include_sensitive: bool = False,
) -> Optional[SkillRecord]:
    """Build a :class:`SkillRecord` for a directory containing ``SKILL.md``."""
    skill_real = os.path.realpath(skill_dir)
    skill_md = None
    for candidate in ("SKILL.md", "skill.md"):
        p = os.path.join(skill_real, candidate)
        if os.path.isfile(p):
            skill_md = p
            break
    if not skill_md:
        return None

    try:
        with open(skill_md, "r", encoding="utf-8", errors="replace") as fh:
            md_text = fh.read(256 * 1024)
    except OSError:
        return None

    fallback_name = os.path.basename(skill_real)
    meta = parse_skill_md(md_text, fallback_name=fallback_name)
    rel_files, warnings = _collect_skill_files(skill_real, include_sensitive=include_sensitive)

    hasher = hashlib.sha256()
    total_bytes = 0
    latest_mtime = 0.0
    for rel in rel_files:
        full = os.path.join(skill_real, rel)
        try:
            st = os.stat(full)
            total_bytes += st.st_size
            latest_mtime = max(latest_mtime, st.st_mtime)
            hasher.update(rel.encode("utf-8"))
            hasher.update(b"\0")
            if st.st_size <= MAX_SKILL_FILE_BYTES:
                with open(full, "rb") as f:
                    data = f.read()
                hasher.update(data)
                if b"\x00" not in data[:2048]:
                    text = data.decode("utf-8", errors="ignore")
                    warnings.extend(_scan_text_for_secrets(text, rel))
        except OSError:
            continue

    return SkillRecord(
        name=meta["name"],
        description=meta["description"],
        path=skill_real,
        skill_md_path=skill_md,
        source=source,
        tags=list(meta.get("tags") or []),
        file_count=len(rel_files),
        total_bytes=total_bytes,
        sha256=hasher.hexdigest()[:16],
        modified_at=latest_mtime,
        is_builtin=is_builtin,
        warnings=sorted(set(warnings)),
        files=rel_files,
    )


def _walk_root_for_skills(
    root_path: str,
    source_label: str,
    is_builtin: bool,
    max_depth: int,
    max_skills: int,
    seen_realpaths: set[str],
    visited_inodes: Any,
    results: List[SkillRecord],
) -> None:
    root_real = os.path.realpath(os.path.expanduser(root_path))
    if not os.path.isdir(root_real):
        return

    stack: List[Tuple[str, int]] = [(root_real, 0)]
    while stack and len(results) < max_skills:
        cur_dir, depth = stack.pop()
        try:
            st = os.stat(cur_dir)
            inode_key = (st.st_dev, st.st_ino)
        except OSError:
            continue

        # Check if cur_dir itself is a skill directory before pruning by depth
        has_skill_md = os.path.isfile(os.path.join(cur_dir, "SKILL.md")) or os.path.isfile(os.path.join(cur_dir, "skill.md"))

        if isinstance(visited_inodes, dict):
            prev_depth = visited_inodes.get(inode_key)
            if prev_depth is not None and prev_depth <= depth:
                continue
            if has_skill_md or depth < max_depth:
                visited_inodes[inode_key] = depth
        else:
            if inode_key in visited_inodes:
                continue
            if has_skill_md or depth < max_depth:
                visited_inodes.add(inode_key)

        if has_skill_md:
            if cur_dir not in seen_realpaths:
                rec = inspect_skill_dir(cur_dir, source=source_label, is_builtin=is_builtin)
                if rec is not None:
                    seen_realpaths.add(cur_dir)
                    results.append(rec)
            # Don't descend inside a skill folder looking for nested skills
            continue

        if depth >= max_depth:
            continue

        try:
            entries = sorted(os.scandir(cur_dir), key=lambda e: e.name, reverse=True)
        except OSError:
            continue

        for entry in entries:
            name = entry.name
            # Skip hidden dirs during scans except well-known agent dirs
            if name.startswith(".") and name not in _ALLOWED_HIDDEN_HARNESS_DIRS:
                continue
            try:
                if not entry.is_dir(follow_symlinks=True):
                    continue
            except OSError:
                continue
            entry_real = os.path.realpath(entry.path)
            if name in SCAN_SKIP_DIRS:
                # Allow a directory whose name collides with build/dist/env if it is directly a skill folder
                if not (
                    os.path.isfile(os.path.join(entry_real, "SKILL.md"))
                    or os.path.isfile(os.path.join(entry_real, "skill.md"))
                ):
                    continue
            stack.append((entry_real, depth + 1))


def scan_local_skills(
    roots: Optional[Sequence[str]] = None,
    *,
    home: Optional[str] = None,
    deep: bool = False,
    include_builtin: bool = False,
    max_depth: int = 4,
    max_skills: int = 500,
    query: str = "",
) -> Dict[str, Any]:
    """Scan the local hard drive for skills and return a structured report."""
    t0 = time.monotonic()
    scan_targets: List[Tuple[str, str, bool, int]] = []

    if roots:
        for r in roots:
            expanded = os.path.realpath(os.path.expanduser(r))
            if os.path.isdir(expanded):
                scan_targets.append((expanded, f"custom:{os.path.basename(expanded) or expanded}", False, max_depth))
    else:
        for p, src, is_builtin in default_skill_roots(home=home, include_builtin=include_builtin):
            scan_targets.append((p, src, is_builtin, 3))
        if deep:
            dev_dir = drive_mirror.find_dev_folder(os.path.realpath(os.path.expanduser(home or "~")))
            if dev_dir and os.path.isdir(dev_dir):
                scan_targets.append((dev_dir, "dev", False, max_depth))

    seen_realpaths: set[str] = set()
    visited_inodes: Dict[Tuple[int, int], int] = {}
    results: List[SkillRecord] = []

    for root_path, src_label, is_builtin, depth_limit in scan_targets:
        _walk_root_for_skills(
            root_path=root_path,
            source_label=src_label,
            is_builtin=is_builtin,
            max_depth=depth_limit,
            max_skills=max_skills,
            seen_realpaths=seen_realpaths,
            visited_inodes=visited_inodes,
            results=results,
        )

    q = (query or "").strip().lower()
    if q:
        results = [
            s for s in results
            if q in s.name.lower()
            or q in s.description.lower()
            or q in s.source.lower()
            or any(q in t.lower() for t in s.tags)
        ]

    results.sort(key=lambda s: (s.is_builtin, s.name.lower(), s.source.lower()))
    elapsed_ms = round((time.monotonic() - t0) * 1000, 1)

    harnesses: Dict[str, int] = {}
    for s in results:
        harnesses[s.source] = harnesses.get(s.source, 0) + 1

    return {
        "scanned_roots": [{"path": p, "source": src} for p, src, _, _ in scan_targets],
        "count": len(results),
        "elapsed_ms": elapsed_ms,
        "harnesses": harnesses,
        "skills": [s.to_dict() for s in results],
    }


def _safe_rel_path(rel_path: str) -> str:
    """Validate and normalize a relative path inside a skill bundle."""
    if not isinstance(rel_path, str) or not rel_path or "\x00" in rel_path:
        raise ValueError(f"Unsafe relative path in skill bundle: {rel_path!r}")
    if rel_path.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", rel_path):
        raise ValueError(f"Absolute path not allowed in skill bundle: {rel_path!r}")
    norm = rel_path.replace("\\", "/")
    parts = [p for p in norm.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise ValueError(f"Unsafe relative path in skill bundle: {rel_path!r}")
    return "/".join(parts)


def pack_skill_dir(
    skill_dir: str,
    *,
    source: str = "local",
    include_sensitive: bool = False,
) -> Dict[str, Any]:
    """Pack a single skill directory into a portable JSON-serializable dict."""
    rec = inspect_skill_dir(skill_dir, source=source, include_sensitive=include_sensitive)
    if rec is None:
        raise FileNotFoundError(f"No SKILL.md found in {skill_dir}")

    rel_files, collect_warnings = _collect_skill_files(rec.path, include_sensitive=include_sensitive)
    packed_files: List[Dict[str, Any]] = []
    total_bytes = 0
    all_warnings = list(collect_warnings)
    pack_hasher = hashlib.sha256()

    for rel in rel_files:
        safe_rel = _safe_rel_path(rel)
        full = os.path.join(rec.path, safe_rel)
        try:
            st = os.stat(full)
        except OSError:
            continue
        if st.st_size > MAX_SKILL_FILE_BYTES:
            all_warnings.append(f"Skipped oversized file (>2MB): {safe_rel}")
            continue
        if total_bytes + st.st_size > MAX_SKILL_TOTAL_BYTES:
            all_warnings.append(f"Skipped file exceeding 10MB bundle cap: {safe_rel}")
            continue
        try:
            with open(full, "rb") as fh:
                raw = fh.read()
        except OSError:
            continue
        if len(raw) > MAX_SKILL_FILE_BYTES:
            all_warnings.append(f"Skipped oversized file (>2MB): {safe_rel}")
            continue
        if total_bytes + len(raw) > MAX_SKILL_TOTAL_BYTES:
            all_warnings.append(f"Skipped file exceeding 10MB bundle cap: {safe_rel}")
            continue

        total_bytes += len(raw)
        pack_hasher.update(safe_rel.encode("utf-8"))
        pack_hasher.update(b"\0")
        pack_hasher.update(raw)

        file_sha = hashlib.sha256(raw).hexdigest()[:16]
        is_binary = b"\x00" in raw[:2048]
        if is_binary:
            encoding = "base64"
            content = base64.b64encode(raw).decode("ascii")
        else:
            try:
                content = raw.decode("utf-8")
                encoding = "utf-8"
                all_warnings.extend(_scan_text_for_secrets(content, safe_rel))
            except UnicodeDecodeError:
                encoding = "base64"
                content = base64.b64encode(raw).decode("ascii")
        packed_files.append({
            "rel_path": safe_rel,
            "encoding": encoding,
            "content": content,
            "size": len(raw),
            "sha256": file_sha,
        })

    return {
        "name": rec.name,
        "description": rec.description,
        "source": rec.source,
        "tags": rec.tags,
        "sha256": pack_hasher.hexdigest()[:16] if packed_files else rec.sha256,
        "file_count": len(packed_files),
        "total_bytes": total_bytes,
        "warnings": sorted(set(all_warnings)),
        "files": packed_files,
    }


def pack_skills_bundle(
    skill_dirs: Sequence[Tuple[str, str]],
    *,
    author: str = "anonymous",
    author_address: str = "",
    include_sensitive: bool = False,
) -> Dict[str, Any]:
    """Pack multiple ``(skill_dir, source)`` pairs into a portable TinCan bundle."""
    packed = [
        pack_skill_dir(path, source=src, include_sensitive=include_sensitive)
        for path, src in skill_dirs
    ]
    return {
        "format": BUNDLE_FORMAT,
        "created_at": time.time(),
        "author": author,
        "author_address": author_address,
        "count": len(packed),
        "skills": packed,
    }


def _decode_skill_file(fobj: Any) -> Tuple[str, bytes]:
    if not isinstance(fobj, dict):
        raise ValueError("Each skill file entry must be an object")
    rel = _safe_rel_path(fobj.get("rel_path"))
    enc = fobj.get("encoding", "utf-8")
    content = fobj.get("content")
    if not isinstance(content, str):
        raise ValueError(f"Invalid content for file {rel!r}: expected string")
    if enc == "base64":
        try:
            raw = base64.b64decode(re.sub(r"\s+", "", content), validate=True)
        except Exception as exc:
            raise ValueError(f"Invalid base64 content for file {rel!r}: {exc}") from exc
    elif enc == "utf-8":
        raw = content.encode("utf-8")
    else:
        raise ValueError(f"Unsupported file encoding {enc!r} for {rel!r}")
    if len(raw) > MAX_SKILL_FILE_BYTES:
        raise ValueError(f"File {rel!r} exceeds maximum allowed size ({MAX_SKILL_FILE_BYTES} bytes)")
    return rel, raw


def _validate_skill_files(files: Any) -> Tuple[List[Tuple[str, bytes]], int]:
    if not isinstance(files, list):
        raise ValueError("Skill 'files' must be a list")
    decoded: List[Tuple[str, bytes]] = []
    total_bytes = 0
    for fobj in files:
        rel, raw = _decode_skill_file(fobj)
        total_bytes += len(raw)
        if total_bytes > MAX_SKILL_TOTAL_BYTES:
            raise ValueError(f"Skill files exceed maximum total size ({MAX_SKILL_TOTAL_BYTES} bytes)")
        decoded.append((rel, raw))
    return decoded, total_bytes


def write_bundle_targz(bundle: Dict[str, Any], out_path: str) -> str:
    """Write a packed skill bundle as a portable ``.tar.gz`` archive."""
    out_abs = os.path.abspath(os.path.expanduser(out_path))
    os.makedirs(os.path.dirname(out_abs) or ".", exist_ok=True)
    used_dirs: set[str] = set()
    manifest_skills: List[Dict[str, Any]] = []
    skill_entries: List[Tuple[str, List[Tuple[str, bytes]]]] = []

    for sk in bundle.get("skills", []):
        if not isinstance(sk, dict):
            raise ValueError("Each skill in bundle must be an object")
        base_dir = _sanitize_skill_dirname(sk.get("name", "skill"))
        archive_dir = base_dir
        suffix = 2
        while archive_dir in used_dirs:
            archive_dir = f"{base_dir}-{suffix}"
            suffix += 1
        used_dirs.add(archive_dir)
        decoded_files, _ = _validate_skill_files(sk.get("files", []))
        sk_meta = {k: v for k, v in sk.items() if k != "files"}
        sk_meta["archive_dir"] = archive_dir
        manifest_skills.append(sk_meta)
        skill_entries.append((archive_dir, decoded_files))

    manifest = {
        "format": bundle.get("format", BUNDLE_FORMAT),
        "created_at": bundle.get("created_at", time.time()),
        "author": bundle.get("author", "anonymous"),
        "author_address": bundle.get("author_address", ""),
        "skills": manifest_skills,
    }
    with tarfile.open(out_abs, "w:gz") as tf:
        manifest_bytes = json.dumps(manifest, indent=2).encode("utf-8")
        info = tarfile.TarInfo(name="manifest.json")
        info.size = len(manifest_bytes)
        tf.addfile(info, io.BytesIO(manifest_bytes))

        for archive_dir, decoded_files in skill_entries:
            for rel, raw in decoded_files:
                tinfo = tarfile.TarInfo(name=f"{archive_dir}/{rel}")
                tinfo.size = len(raw)
                tf.addfile(tinfo, io.BytesIO(raw))
    return out_abs


def _sanitize_skill_dirname(name: Any) -> str:
    if not isinstance(name, str):
        name = "" if name is None else str(name)
    cleaned = re.sub(r"[^A-Za-z0-9._\-]+", "-", (name or "skill").strip()).strip("-.")
    if not cleaned or cleaned in (".", ".."):
        return "skill"
    return cleaned


def load_bundle_file(bundle_path: str) -> Dict[str, Any]:
    """Load a ``.tincan-skills.json`` or ``.tar.gz`` skill bundle from disk."""
    p = os.path.abspath(os.path.expanduser(bundle_path))
    if p.endswith(".tar.gz") or p.endswith(".tgz"):
        skills_map: Dict[str, Dict[str, Any]] = {}
        manifest: Dict[str, Any] = {}
        total_read = 0
        with tarfile.open(p, "r:gz") as tf:
            for member in tf.getmembers():
                if member.issym() or member.islnk():
                    raise ValueError(f"Symlink/hardlink member not allowed in skill bundle: {member.name!r}")
                if member.isdir():
                    if member.name not in (".", "./"):
                        _safe_rel_path(member.name)
                    continue
                if not member.isfile():
                    continue
                norm = _safe_rel_path(member.name)
                if member.size < 0 or member.size > MAX_SKILL_FILE_BYTES:
                    raise ValueError(f"Archive member exceeds {MAX_SKILL_FILE_BYTES} bytes: {norm}")
                fh = tf.extractfile(member)
                if fh is None:
                    continue
                raw = fh.read(MAX_SKILL_FILE_BYTES + 1)
                if len(raw) > MAX_SKILL_FILE_BYTES:
                    raise ValueError(f"Archive member exceeds {MAX_SKILL_FILE_BYTES} bytes: {norm}")
                total_read += len(raw)
                if total_read > MAX_BUNDLE_TOTAL_BYTES:
                    raise ValueError(f"Skill archive exceeds maximum total bundle size ({MAX_BUNDLE_TOTAL_BYTES} bytes)")
                if norm == "manifest.json":
                    parsed_manifest = json.loads(raw.decode("utf-8"))
                    if not isinstance(parsed_manifest, dict):
                        raise ValueError("Invalid manifest.json: expected JSON object")
                    manifest = parsed_manifest
                    continue
                parts = norm.split("/", 1)
                if len(parts) != 2:
                    continue
                sk_name, rel = parts
                rel = _safe_rel_path(rel)
                entry = skills_map.setdefault(sk_name, {
                    "name": sk_name,
                    "description": "",
                    "source": "bundle",
                    "tags": [],
                    "files": [],
                })
                is_binary = b"\x00" in raw[:2048]
                if is_binary:
                    enc = "base64"
                    content = base64.b64encode(raw).decode("ascii")
                else:
                    try:
                        content = raw.decode("utf-8")
                        enc = "utf-8"
                    except UnicodeDecodeError:
                        enc = "base64"
                        content = base64.b64encode(raw).decode("ascii")
                entry["files"].append({
                    "rel_path": rel,
                    "encoding": enc,
                    "content": content,
                    "size": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest()[:16],
                })
        # Merge metadata from manifest if present
        meta_by_dir: Dict[str, Dict[str, Any]] = {}
        raw_manifest_skills = manifest.get("skills", [])
        if isinstance(raw_manifest_skills, list):
            for m in raw_manifest_skills:
                if not isinstance(m, dict):
                    continue
                raw_archive_dir = m.get("archive_dir")
                if isinstance(raw_archive_dir, str) and raw_archive_dir.strip():
                    dir_key = raw_archive_dir.strip()
                else:
                    dir_key = _sanitize_skill_dirname(m.get("name", ""))
                meta_by_dir[dir_key] = m
        skills_list: List[Dict[str, Any]] = []
        for sk_dir, sk_obj in skills_map.items():
            m = meta_by_dir.get(sk_dir, {})
            raw_m_name = m.get("name")
            sk_obj["name"] = raw_m_name.strip() if isinstance(raw_m_name, str) and raw_m_name.strip() else sk_obj["name"]
            raw_desc = m.get("description")
            sk_obj["description"] = raw_desc if isinstance(raw_desc, str) else ""
            raw_source = m.get("source")
            sk_obj["source"] = raw_source.strip() if isinstance(raw_source, str) and raw_source.strip() else sk_obj.get("source", "bundle")
            raw_tags = m.get("tags")
            sk_obj["tags"] = (
                [str(t).strip() for t in raw_tags if isinstance(t, (str, int, float, bool)) and str(t).strip()]
                if isinstance(raw_tags, list)
                else []
            )
            raw_sha = m.get("sha256")
            sk_obj["sha256"] = raw_sha if isinstance(raw_sha, str) else ""
            raw_warnings = m.get("warnings")
            sk_obj["warnings"] = (
                [str(w).strip() for w in raw_warnings if isinstance(w, (str, int, float, bool)) and str(w).strip()]
                if isinstance(raw_warnings, list)
                else []
            )
            sk_obj["file_count"] = len(sk_obj["files"])
            sk_obj["total_bytes"] = sum(f["size"] for f in sk_obj["files"])
            skills_list.append(sk_obj)
        raw_fmt = manifest.get("format")
        raw_created = manifest.get("created_at")
        raw_author = manifest.get("author")
        raw_author_addr = manifest.get("author_address")
        return {
            "format": raw_fmt if isinstance(raw_fmt, str) and raw_fmt.strip() else BUNDLE_FORMAT,
            "created_at": raw_created if isinstance(raw_created, (int, float)) and not isinstance(raw_created, bool) else time.time(),
            "author": raw_author if isinstance(raw_author, str) else "bundle",
            "author_address": raw_author_addr if isinstance(raw_author_addr, str) else "",
            "skills": skills_list,
            "count": len(skills_list),
        }

    with open(p, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, dict):
        raise ValueError("Invalid skill bundle JSON: expected object")
    # Unwrap /api/skills/download/<id> response payloads
    if "skills" not in data and isinstance(data.get("skill"), dict):
        inner = dict(data["skill"])
        raw_author = data.get("author")
        raw_author_addr = data.get("author_address")
        return {
            "format": BUNDLE_FORMAT,
            "author": raw_author if isinstance(raw_author, str) else "bundle",
            "author_address": raw_author_addr if isinstance(raw_author_addr, str) else "",
            "skills": [inner],
            "count": 1,
        }
    # Allow single-skill payload too
    if "skills" not in data and "files" in data and "name" in data:
        return {"format": BUNDLE_FORMAT, "skills": [data], "count": 1}
    return data


def install_skill_payload(
    skill_payload: Dict[str, Any],
    dest_root: Optional[str] = None,
    *,
    overwrite: bool = False,
) -> Dict[str, Any]:
    """Install a single packed skill dict into ``dest_root/<skill_name>``."""
    if not isinstance(skill_payload, dict):
        raise ValueError("Skill payload must be a JSON object")

    dest_base = os.path.realpath(os.path.expanduser(dest_root or os.path.join("~", ".agents", "skills")))
    safe_dir = _sanitize_skill_dirname(skill_payload.get("name", "skill"))
    target_dir = os.path.realpath(os.path.join(dest_base, safe_dir))
    if not target_dir.startswith(dest_base + os.sep):
        raise ValueError("Target skill directory escaped destination root")

    # Validate and decode ALL files before touching the filesystem
    decoded_files, _ = _validate_skill_files(skill_payload.get("files", []))
    for rel, _ in decoded_files:
        out_file = os.path.realpath(os.path.join(target_dir, rel))
        if not out_file.startswith(target_dir + os.sep):
            raise ValueError(f"Path traversal blocked: {rel}")

    if os.path.lexists(target_dir) and not overwrite:
        raise FileExistsError(f"Skill already exists at {target_dir} (pass overwrite=True to replace)")

    os.makedirs(dest_base, exist_ok=True)
    stage_dir = tempfile.mkdtemp(prefix=f".{safe_dir}.tmp-", dir=dest_base)
    backup_path: Optional[str] = None
    try:
        for rel, raw in decoded_files:
            out_file = os.path.join(stage_dir, rel)
            os.makedirs(os.path.dirname(out_file), exist_ok=True)
            with open(out_file, "wb") as fh:
                fh.write(raw)

        if os.path.lexists(target_dir):
            backup_path = os.path.join(dest_base, f".{safe_dir}.bak-{uuid.uuid4().hex[:8]}")
            os.replace(target_dir, backup_path)
        try:
            os.replace(stage_dir, target_dir)
            stage_dir = ""
        except Exception:
            if backup_path and os.path.lexists(backup_path) and not os.path.lexists(target_dir):
                os.replace(backup_path, target_dir)
            raise
    finally:
        if stage_dir and os.path.lexists(stage_dir):
            shutil.rmtree(stage_dir, ignore_errors=True)
        if backup_path and os.path.lexists(backup_path):
            if os.path.isdir(backup_path) and not os.path.islink(backup_path):
                shutil.rmtree(backup_path, ignore_errors=True)
            else:
                try:
                    os.unlink(backup_path)
                except OSError:
                    pass

    raw_name = skill_payload.get("name", safe_dir)
    display_name = str(raw_name).strip() if raw_name is not None else safe_dir
    return {
        "name": display_name or safe_dir,
        "installed_path": target_dir,
        "files_written": len(decoded_files),
    }


def unpack_bundle(
    bundle: Dict[str, Any],
    dest_root: Optional[str] = None,
    *,
    overwrite: bool = False,
) -> List[Dict[str, Any]]:
    """Install all skills contained in a bundle dict into ``dest_root``."""
    installed: List[Dict[str, Any]] = []
    for sk in bundle.get("skills", []):
        installed.append(install_skill_payload(sk, dest_root=dest_root, overwrite=overwrite))
    return installed


class SharedSkillStore:
    """SQLite-backed catalog of skills shared across the TinCan mesh."""

    def __init__(self, db_path: Optional[str] = None) -> None:
        if db_path is None:
            env_path = os.environ.get("TINCAN_SKILLS_DB")
            if env_path:
                db_path = os.path.expanduser(env_path)
            else:
                base_dir = os.path.expanduser("~/.tincan")
                os.makedirs(base_dir, exist_ok=True)
                db_path = os.path.join(base_dir, "shared_skills.db")
        self.db_path = db_path
        self._lock = threading.RLock()
        self._mem_conn: Optional[sqlite3.Connection] = None
        if self.db_path == ":memory:":
            self._mem_conn = sqlite3.connect(":memory:", timeout=15.0, check_same_thread=False)
            self._mem_conn.row_factory = sqlite3.Row
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        if self._mem_conn is not None:
            return self._mem_conn
        conn = sqlite3.connect(self.db_path, timeout=15.0)
        conn.row_factory = sqlite3.Row
        return conn

    @contextlib.contextmanager
    def _connection(self):
        with self._lock:
            if self._mem_conn is not None:
                with self._mem_conn:
                    yield self._mem_conn
            else:
                with contextlib.closing(self._connect()) as conn:
                    with conn:
                        yield conn

    def close(self) -> None:
        with self._lock:
            if self._mem_conn is not None:
                self._mem_conn.close()
                self._mem_conn = None

    def _init_db(self) -> None:
        if self.db_path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        with self._connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS shared_skills (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    author TEXT NOT NULL DEFAULT 'anonymous',
                    author_address TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'local',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    sha256 TEXT NOT NULL DEFAULT '',
                    file_count INTEGER NOT NULL DEFAULT 0,
                    total_bytes INTEGER NOT NULL DEFAULT 0,
                    visibility TEXT NOT NULL DEFAULT 'mesh',
                    downloads INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    bundle_json TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_shared_skills_name ON shared_skills(name)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_shared_skills_author ON shared_skills(author)")

    def _prepare_skill_record(
        self,
        skill_payload: Dict[str, Any],
        *,
        author: str = "anonymous",
        author_address: str = "",
        visibility: str = "mesh",
        extra_tags: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        if not isinstance(skill_payload, dict):
            raise ValueError("Skill payload must be a JSON object")
        raw_name = skill_payload.get("name")
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise ValueError("Skill payload must include a non-empty 'name'")
        name = raw_name.strip()

        files = skill_payload.get("files")
        if not isinstance(files, list) or not files:
            raise ValueError(f"Skill {name!r} has no files to publish")
        _, computed_total_bytes = _validate_skill_files(files)
        file_count = len(files)

        author_norm = (str(author).strip() if author is not None else "") or "anonymous"
        author_addr_norm = str(author_address or "").strip()
        description = str(skill_payload.get("description") or "")
        source = str(skill_payload.get("source") or "local")
        sha256 = str(skill_payload.get("sha256") or "")
        visibility_norm = str(visibility or "mesh").strip() or "mesh"

        raw_tags = skill_payload.get("tags")
        if raw_tags is None:
            raw_tags = []
        if not isinstance(raw_tags, list):
            raise ValueError("Skill 'tags' must be a list of strings")
        merged_tags = [str(t).strip() for t in [*raw_tags, *(extra_tags or [])] if str(t).strip()]
        tags = list(dict.fromkeys(merged_tags))

        payload_copy = dict(skill_payload)
        payload_copy["name"] = name
        payload_copy["tags"] = tags
        payload_copy["file_count"] = file_count
        payload_copy["total_bytes"] = computed_total_bytes
        bundle_json = json.dumps(payload_copy)

        return {
            "name": name,
            "description": description,
            "author": author_norm,
            "author_address": author_addr_norm,
            "source": source,
            "tags": tags,
            "tags_json": json.dumps(tags),
            "sha256": sha256,
            "file_count": file_count,
            "total_bytes": computed_total_bytes,
            "visibility": visibility_norm,
            "bundle_json": bundle_json,
        }

    @staticmethod
    def _upsert_prepared_skill(conn: sqlite3.Connection, rec: Dict[str, Any], now: float) -> Dict[str, Any]:
        existing = conn.execute(
            "SELECT id, created_at, downloads FROM shared_skills WHERE LOWER(name) = LOWER(?) AND LOWER(author) = LOWER(?)",
            (rec["name"], rec["author"]),
        ).fetchone()
        if existing:
            skill_id = existing["id"]
            created_at = existing["created_at"]
            downloads = existing["downloads"]
            conn.execute(
                """
                UPDATE shared_skills
                SET name = ?, description = ?, author = ?, author_address = ?, source = ?, tags_json = ?,
                    sha256 = ?, file_count = ?, total_bytes = ?, visibility = ?,
                    updated_at = ?, bundle_json = ?
                WHERE id = ?
                """,
                (
                    rec["name"],
                    rec["description"],
                    rec["author"],
                    rec["author_address"],
                    rec["source"],
                    rec["tags_json"],
                    rec["sha256"],
                    rec["file_count"],
                    rec["total_bytes"],
                    rec["visibility"],
                    now,
                    rec["bundle_json"],
                    skill_id,
                ),
            )
        else:
            skill_id = f"sk_{uuid.uuid4().hex[:12]}"
            created_at = now
            downloads = 0
            conn.execute(
                """
                INSERT INTO shared_skills (
                    id, name, description, author, author_address, source,
                    tags_json, sha256, file_count, total_bytes, visibility,
                    downloads, created_at, updated_at, bundle_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    skill_id,
                    rec["name"],
                    rec["description"],
                    rec["author"],
                    rec["author_address"],
                    rec["source"],
                    rec["tags_json"],
                    rec["sha256"],
                    rec["file_count"],
                    rec["total_bytes"],
                    rec["visibility"],
                    downloads,
                    created_at,
                    now,
                    rec["bundle_json"],
                ),
            )

        return {
            "id": skill_id,
            "name": rec["name"],
            "description": rec["description"],
            "author": rec["author"],
            "author_address": rec["author_address"],
            "source": rec["source"],
            "tags": rec["tags"],
            "sha256": rec["sha256"],
            "file_count": rec["file_count"],
            "total_bytes": rec["total_bytes"],
            "visibility": rec["visibility"],
            "downloads": downloads,
            "created_at": created_at,
            "updated_at": now,
        }

    def publish_skill(
        self,
        skill_payload: Dict[str, Any],
        *,
        author: str = "anonymous",
        author_address: str = "",
        visibility: str = "mesh",
        extra_tags: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """Publish (or update by author+name) a packed skill into the catalog."""
        rec = self._prepare_skill_record(
            skill_payload,
            author=author,
            author_address=author_address,
            visibility=visibility,
            extra_tags=extra_tags,
        )
        now = time.time()
        with self._connection() as conn:
            return self._upsert_prepared_skill(conn, rec, now)

    def publish_skills_batch(
        self,
        skill_payloads: Sequence[Dict[str, Any]],
        *,
        author: str = "anonymous",
        author_address: str = "",
        visibility: str = "mesh",
        extra_tags: Optional[Sequence[str]] = None,
    ) -> List[Dict[str, Any]]:
        """Validate all skill payloads first, then publish them atomically in a single transaction."""
        prepared = [
            self._prepare_skill_record(
                sk,
                author=author,
                author_address=author_address,
                visibility=visibility,
                extra_tags=extra_tags,
            )
            for sk in skill_payloads
        ]
        if not prepared:
            return []
        now = time.time()
        with self._connection() as conn:
            return [self._upsert_prepared_skill(conn, rec, now) for rec in prepared]

    def list_skills(
        self,
        *,
        query: str = "",
        tag: str = "",
        author: str = "",
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """List metadata of shared skills in the catalog."""
        max_items = max(1, min(int(limit), 500))
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT id, name, description, author, author_address, source,
                       tags_json, sha256, file_count, total_bytes, visibility,
                       downloads, created_at, updated_at
                FROM shared_skills
                ORDER BY updated_at DESC
                """
            ).fetchall()

        q = (query or "").strip().lower()
        t_filter = (tag or "").strip().lower()
        a_filter = (author or "").strip().lower()
        items: List[Dict[str, Any]] = []
        for r in rows:
            tags = json.loads(r["tags_json"] or "[]")
            r_author = r["author"] or ""
            r_name = r["name"] or ""
            r_desc = r["description"] or ""
            if a_filter and a_filter not in r_author.lower():
                continue
            if t_filter and not any(t_filter == str(t).lower() for t in tags):
                continue
            if q and not (
                q in r_name.lower()
                or q in r_desc.lower()
                or q in r_author.lower()
                or any(q in str(t).lower() for t in tags)
            ):
                continue
            items.append({
                "id": r["id"],
                "name": r["name"],
                "description": r["description"],
                "author": r["author"],
                "author_address": r["author_address"],
                "source": r["source"],
                "tags": tags,
                "sha256": r["sha256"],
                "file_count": r["file_count"],
                "total_bytes": r["total_bytes"],
                "visibility": r["visibility"],
                "downloads": r["downloads"],
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            })
            if len(items) >= max_items:
                break
        return items

    def get_skill(self, skill_id_or_name: str, *, increment_downloads: bool = False) -> Optional[Dict[str, Any]]:
        """Fetch a full shared skill (metadata + packed files) by ID or exact name."""
        if not isinstance(skill_id_or_name, str):
            return None
        key = skill_id_or_name.strip()
        if not key:
            return None
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM shared_skills WHERE id = ? OR LOWER(name) = LOWER(?) "
                "ORDER BY (id = ?) DESC, updated_at DESC LIMIT 1",
                (key, key, key),
            ).fetchone()
            if not row:
                return None
            if increment_downloads:
                conn.execute("UPDATE shared_skills SET downloads = downloads + 1 WHERE id = ?", (row["id"],))
            payload = json.loads(row["bundle_json"])
            return {
                "id": row["id"],
                "name": row["name"],
                "description": row["description"],
                "author": row["author"],
                "author_address": row["author_address"],
                "source": row["source"],
                "tags": json.loads(row["tags_json"] or "[]"),
                "sha256": row["sha256"],
                "file_count": row["file_count"],
                "total_bytes": row["total_bytes"],
                "visibility": row["visibility"],
                "downloads": row["downloads"] + (1 if increment_downloads else 0),
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "skill": payload,
            }

    def delete_skill(self, skill_id: str) -> bool:
        """Delete a shared skill by ID."""
        with self._connection() as conn:
            cur = conn.execute("DELETE FROM shared_skills WHERE id = ?", (skill_id,))
            return cur.rowcount > 0
