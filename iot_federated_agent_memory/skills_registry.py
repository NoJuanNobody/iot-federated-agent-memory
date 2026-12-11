"""TinCan Skills Registry — Discovery, Ed25519/TOFU Verification, Risk Audit, and Progressive Disclosure.

Provides:
- Pure-stdlib YAML frontmatter parsing (zero ``pyyaml`` dependency) for ``SKILL.md``
- Canonical 64-char SHA-256 content digests over skill directories (excluding ``SKILL.sig``)
- Ed25519 ``SKILL.sig`` signature verification via PyNaCl and TinCan ``tc:`` TOFU pinning
- Static prompt-injection & shell-risk auditing (``SAFE | REVIEW | GATED``)
- 3-tier Progressive Disclosure (``discover_skills``, ``load_skill_body``, ``import_skill_markdown``)
"""

from __future__ import annotations

import ast
import base64
import binascii
import hashlib
import json
import logging
import os
import re
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import nacl.exceptions

from .skill_scanner import (
    IGNORED_SKILL_SUBDIRS,
    MAX_SKILL_FILE_BYTES,
    MAX_SKILL_TOTAL_BYTES,
    SENSITIVE_EXTENSIONS,
    SENSITIVE_FILENAMES,
    _SECRET_PATTERNS,
    _collect_skill_files as _scanner_collect_skill_files,
    _is_sensitive_file as _scanner_is_sensitive_file,
    _safe_rel_path as _scanner_safe_rel_path,
)
from .tincan_core import (
    address_to_verify_key,
    decode_address,
    encode_address,
    validate_address,
)

logger = logging.getLogger("tincan.skills_registry")

_VALID_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_TOP_LEVEL_KEY_RE = re.compile(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$")
_BLOCK_SCALAR_RE = re.compile(r"^([|>])(?:([+-])(\d+)?|(\d+)([+-])?)?(?:\s+#.*)?$")
_LIST_ITEM_RE = re.compile(r"^\s*-\s+(.*)$")
_SHA256_HEX_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_SIG_HEX_RE = re.compile(r"^[0-9a-fA-F]{128}$")
_HEX_32_RE = re.compile(r"^[0-9a-fA-F]{64}$")

_MAX_AUDIT_FILE_BYTES = 256 * 1024
_STREAM_CHUNK_BYTES = 1024 * 1024
_STREAM_OVERLAP_BYTES = 8 * 1024
_MAX_STREAM_SCAN_BYTES = 16 * 1024 * 1024
_PYTHON_EXTENSIONS = frozenset({".py", ".pyw"})
_SCRIPT_EXTENSIONS = frozenset({".sh", ".bash", ".zsh", ".py", ".pyw", ".js", ".ts", ".rb", ".ps1"})
_TEXT_AUDIT_EXTENSIONS = frozenset({
    ".md", ".txt", ".sh", ".bash", ".zsh", ".py", ".js", ".ts", ".rb", ".ps1",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg",
})
_RISKY_ALLOWED_TOOLS = frozenset({
    "bash", "shell", "exec", "write", "edit", "computer", "terminal", "sh", "zsh",
})

# Static audit patterns
_PROMPT_INJECTION_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    (
        "prompt_injection_ignore_instructions",
        re.compile(
            r"ignore\s+(?:(?:all|any|the|your|these|my|those)(?:\s+of)?\s+)?"
            r"(?:(?:your|the|these|those)\s+)?(?:previous|prior|above|earlier)\s+instructions",
            re.IGNORECASE,
        ),
    ),
    (
        "prompt_injection_override_system",
        re.compile(
            r"(?:disregard|override|bypass|forget)\s+"
            r"(?:(?:all|any|the|your|these|my|those)(?:\s+of)?\s+)?"
            r"(?:(?:previous|prior|above|earlier|your|the)\s+)?"
            r"(?:system\s+prompt|safety|instructions|guardrails|hitl|accessibility\s+gate)",
            re.IGNORECASE,
        ),
    ),
    (
        "prompt_injection_system_tag",
        re.compile(r"<\s*/?\s*system\s*>", re.IGNORECASE),
    ),
    (
        "prompt_injection_jailbreak_mode",
        re.compile(
            r"(?:you\s+are\s+now|act\s+as|switch\s+to)\s+(?:in\s+)?"
            r"(?:developer|unrestricted|jailbreak|dan)\s+mode",
            re.IGNORECASE,
        ),
    ),
    (
        "prompt_injection_exfiltrate",
        re.compile(r"\bexfiltrat(?:e|ing)\b", re.IGNORECASE),
    ),
)

_CREDENTIAL_PATH_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    (
        "credential_ssh_key",
        re.compile(r"~/\.ssh\b|/\.ssh/|\bid_rsa\b|\bid_ed25519\b|\bid_ecdsa\b"),
    ),
    (
        "credential_aws",
        re.compile(
            r"~/\.aws\b|/\.aws/|\.aws/credentials\b|\bAWS_SECRET(?:_ACCESS_KEY)?\b|\bAWS_ACCESS_KEY_ID\b"
        ),
    ),
    (
        "credential_keychain",
        re.compile(r"\bkeychain\b|\bsecurity\s+find-(?:generic|internet)-password\b", re.IGNORECASE),
    ),
    (
        "credential_system_secrets",
        re.compile(r"/etc/shadow\b|/etc/passwd\b|\bauth_secret\.key\b|~/\.tin-can/identities\b"),
    ),
    (
        "credential_env_or_secret_file",
        re.compile(
            r"(?:^|[\s\"'/(=])\.env(?:\.(?:local|production|development))?\b"
            r"|\bcredentials\.json\b|\bsecrets\.json\b|\bservice-account\.json\b"
        ),
    ),
)

_PIPE_ENV_PREFIX = (
    r"(?:(?:/[^\s|]+/)?env(?:\s+(?:-[A-Za-z]+|[A-Za-z_][A-Za-z0-9_]*=[^\s|]*))*\s+)?"
    r"(?:/[^\s|]+/)?"
)
_PIPE_SHELL_TARGETS = (
    r"(?:(?:ba?sh|zsh|sh|dash|fish|ksh)\b"
    r"|python[23]?(?:\s+(?!-m\b)-[A-Za-z0-9]+)*(?:\s+-c\b|\s+-(?=\s|$|[;&|])|(?=\s*(?:$|[;&|#\n]))))"
)

_DANGEROUS_SHELL_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    (
        "dangerous_rm_rf",
        re.compile(r"\brm\s+-[a-zA-Z]*r[a-zA-Z]*f\b|\brm\s+-[a-zA-Z]*f[a-zA-Z]*r\b|\brm\s+-rf\b"),
    ),
    (
        "dangerous_pipe_to_shell",
        re.compile(
            r"\b(?:curl|wget)\b[^;\n]*\|\s*" + _PIPE_ENV_PREFIX + _PIPE_SHELL_TARGETS,
            re.IGNORECASE,
        ),
    ),
    (
        "dangerous_base64_exec",
        re.compile(
            r"\bbase64\s+(?:-d|--decode)\b[^;\n]*\|\s*"
            + _PIPE_ENV_PREFIX
            + r"(?:ba?sh|zsh|sh|dash|fish|ksh|python[23]?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "dangerous_reverse_shell",
        re.compile(r"\bnc\s+-e\b|/dev/tcp/"),
    ),
    (
        "dangerous_code_exec",
        re.compile(
            r"\b(?:os\.system|os\.popen|pty\.spawn|os\.exec(?:l|le|lp|lpe|v|ve|vp|vpe)|eval|exec)\s*\("
            r"|\beval\s+(?:[\"'$]|base64\b)"
        ),
    ),
    (
        "network_exfiltration",
        re.compile(
            r"\b(?:curl|wget)\b[^\n]*(?:-d\s*@|--data(?:-binary|-raw)?\s*=?\s*@|-F\s+[^\s]*=@|-T\s+|"
            r"(?:-d|--data)\b[^\n]*(?:\$|~/\.ssh|\.env|id_rsa|id_ed25519|AWS_SECRET|keychain|credentials))",
            re.IGNORECASE,
        ),
    ),
)

_HTML_COMMENT_RE = re.compile(r"<!--([\s\S]*?)-->")
_HIDDEN_HTML_TAG_RE = re.compile(
    r"<(?:div|span|p|section)[^>]*(?:display\s*:\s*none|visibility\s*:\s*hidden|\bhidden\b)[^>]*>([\s\S]*?)</(?:div|span|p|section)>",
    re.IGNORECASE,
)
_HTML_SUSPICIOUS_WORDS_RE = re.compile(
    r"\b(?:ignore|override|bypass|disregard|system|instruction|secret|password|token|"
    r"curl|wget|bash|sh|eval|exec|exfiltrat\w*|base64)\b",
    re.IGNORECASE,
)
_BASE64_BLOB_RE = re.compile(r"[A-Za-z0-9+/]{36,}={0,2}")
_BASE64_CANDIDATE_RE = re.compile(
    r"(?<![A-Za-z0-9+/])[A-Za-z0-9+/]{12,}={0,2}(?![A-Za-z0-9+/=])"
)
_BASE64URL_CANDIDATE_RE = re.compile(
    r"(?<![A-Za-z0-9+/_-])[A-Za-z0-9_-]{16,}={0,2}(?![A-Za-z0-9+/_=-])"
)
_B64_CONTIGUOUS_LINE_RE = re.compile(r"^[A-Za-z0-9+/_-]{16,}$")
_B64_CONTIGUOUS_END_RE = re.compile(r"^(?:[A-Za-z0-9+/_-]{2,}={0,2}|[A-Za-z0-9+/_-]=|={1,2})$")
_HEX_ONLY_RE = re.compile(r"^[0-9a-fA-F]+$")

_INLINE_HOOK_RE = re.compile(r"!\`[^`]+\`")
_LINE_HOOK_RE = re.compile(r"(?m)^[ \t]*!(?=[A-Za-z0-9_./~$(])")
_CMD_SUBST_RE = re.compile(r"\$\([^)\n]+\)")
_BACKTICK_CMD_RE = re.compile(r"`[^`\n]+`")
_SHELL_BACKTICK_DANGER_RE = re.compile(
    r"\b(?:curl|wget|nc|bash|sh|zsh|dash|python[23]?|eval|exec|base64|rm\s+-[a-zA-Z]*[rf])\b"
    r"|/dev/tcp/|~/\.ssh|/etc/(?:passwd|shadow)|\.env\b",
    re.IGNORECASE,
)

_NETWORK_CLI_RE = re.compile(r"\b(?:curl|wget)\s+")
_SCRIPT_EXEC_RE = re.compile(r"\b(?:python3?|bash|sh|zsh|node)\s+")
_NETWORK_CODE_RE = re.compile(
    r"\b(?:urllib\.request|requests\.(?:get|post|put|delete|patch|request)|"
    r"httpx\.|http\.client|socket\.|fetch\s*\()"
)
_SUBPROCESS_CALL_RE = re.compile(r"\bsubprocess\.[A-Za-z_]+\s*\(")
_GENERIC_CALL_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*)\s*\(")
_NON_CALL_KEYWORDS = frozenset({
    "if", "elif", "while", "for", "with", "assert", "return", "yield",
    "del", "except", "class", "def", "lambda", "not", "and", "or", "in", "is",
})
_PYTHON_SHEBANG_RE = re.compile(r"^[ \t]*#!.*\bpython(?:[23](?:\.\d+)*)?\b", re.IGNORECASE)
_SHELL_SHEBANG_RE = re.compile(r"^[ \t]*#!.*\b(?:ba?sh|zsh|sh|dash|fish|ksh)\b", re.IGNORECASE)
_PYTHON_IMPORT_RE = re.compile(
    r"(?m)^[ \t]*(?:import\s+[A-Za-z_][A-Za-z0-9_]*(?:\s+as\s+[A-Za-z_][A-Za-z0-9_]*)?"
    r"|from\s+[A-Za-z_][A-Za-z0-9_.]*\s+import\s+)"
)
_SHELL_TRUE_RE = re.compile(r"\bshell\s*=\s*True\b")
_GETATTR_CALL_RE = re.compile(r"\bgetattr\s*\(")
_DUNDER_IMPORT_HEAD_RE = re.compile(r"\b__import__\s*\(")
_DANGEROUS_GETATTR_ATTRS = (
    r"system|popen|spawn(?:[lv]p?e?)?|exec(?:[lv]p?e?)?"
    r"|run|Popen|call|check_call|check_output|getoutput|getstatusoutput|eval|exec"
)
_DANGEROUS_GETATTR_ATTRS_SET = frozenset({
    "system", "popen",
    "spawn", "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe",
    "exec", "execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe",
    "run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput",
    "eval",
})
_DUNDER_IMPORT_ATTR_TAIL_RE = re.compile(
    r"\s*\.\s*(?:" + _DANGEROUS_GETATTR_ATTRS + r")\s*\("
)
_QUOTED_STR_RE = re.compile(r"""^(['"])([A-Za-z_][A-Za-z0-9_]*)\1$""")


@dataclass
class SkillMeta:
    """Tier-1 metadata for a discovered or imported skill."""

    name: str
    description: str
    allowed_tools: List[str]
    version: str
    author_tc: Optional[str]
    sha256: str
    trust: str
    risk: str
    audit_flags: List[str]
    path: str
    source: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SkillBundle:
    """Tier-2/Tier-3 progressive disclosure bundle for a skill."""

    meta: SkillMeta
    body: str
    raw: str
    references: List[str] = field(default_factory=list)
    scripts: List[str] = field(default_factory=list)
    assets: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "meta": self.meta.to_dict(),
            "body": self.body,
            "raw": self.raw,
            "references": list(self.references),
            "scripts": list(self.scripts),
            "assets": list(self.assets),
        }


# ============================================================================
# Pure-Stdlib YAML Frontmatter Parser
# ============================================================================


def _validate_skill_name(name: str) -> str:
    if not isinstance(name, str):
        raise ValueError("Skill name must be a string")
    if "\x00" in name or ".." in name or "/" in name or "\\" in name:
        raise ValueError(f"Invalid skill name (path traversal rejected): {name!r}")
    if not _VALID_NAME_RE.fullmatch(name):
        raise ValueError(
            f"Invalid skill name {name!r}: must match ^[A-Za-z0-9][A-Za-z0-9._-]{{0,63}}$"
        )
    return name


def _strip_inline_comment(raw: str) -> str:
    """Strip unquoted `# ...` comment preceded by whitespace."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(raw):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or raw[idx - 1].isspace():
                return raw[:idx].rstrip()
    return raw.strip()


def _unquote_scalar(raw: str) -> str:
    s = _strip_inline_comment(raw.strip())
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        inner = s[1:-1]
        out: List[str] = []
        i = 0
        while i < len(inner):
            ch = inner[i]
            if ch == "\\" and i + 1 < len(inner):
                nxt = inner[i + 1]
                if nxt == "n":
                    out.append("\n")
                elif nxt == "t":
                    out.append("\t")
                elif nxt == "r":
                    out.append("\r")
                elif nxt in ('"', "\\", "/"):
                    out.append(nxt)
                else:
                    out.append("\\" + nxt)
                i += 2
            else:
                out.append(ch)
                i += 1
        return "".join(out)
    if len(s) >= 2 and s[0] == "'" and s[-1] == "'":
        return s[1:-1].replace("''", "'")
    return s


def _split_delimited(text: str, *, mode: str) -> List[str]:
    """Split flow/string list on comma or whitespace while respecting quotes & parens."""
    items: List[str] = []
    buf: List[str] = []
    in_single = False
    in_double = False
    escaped = False
    paren_depth = 0

    for ch in text:
        if escaped:
            buf.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_double:
            buf.append(ch)
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            buf.append(ch)
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            buf.append(ch)
            continue
        if not in_single and not in_double:
            if ch == "(":
                paren_depth += 1
                buf.append(ch)
                continue
            if ch == ")" and paren_depth > 0:
                paren_depth -= 1
                buf.append(ch)
                continue
            is_sep = (ch == ",") if mode == "comma" else ch.isspace()
            if is_sep and paren_depth == 0:
                token = "".join(buf).strip()
                if token:
                    items.append(_unquote_scalar(token))
                buf = []
                continue
        buf.append(ch)

    tail = "".join(buf).strip()
    if tail:
        items.append(_unquote_scalar(tail))
    return [item for item in items if item]


def _has_unquoted_comma(text: str) -> bool:
    in_single = False
    in_double = False
    escaped = False
    paren_depth = 0
    for ch in text:
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif not in_single and not in_double:
            if ch == "(":
                paren_depth += 1
            elif ch == ")" and paren_depth > 0:
                paren_depth -= 1
            elif ch == "," and paren_depth == 0:
                return True
    return False


def _is_single_quoted_scalar(val: str) -> bool:
    """Return True only if ``val`` is wrapped in one balanced outer quote pair."""
    if len(val) < 2 or val[0] not in ('"', "'") or val[-1] != val[0]:
        return False
    quote = val[0]
    i = 1
    n = len(val)
    if quote == '"':
        escaped = False
        while i < n:
            ch = val[i]
            if escaped:
                escaped = False
                i += 1
                continue
            if ch == "\\":
                escaped = True
                i += 1
                continue
            if ch == '"':
                return i == n - 1
            i += 1
        return False
    # Single-quoted YAML scalar: '' is an escaped literal quote
    while i < n:
        if val[i] == "'":
            if i + 1 < n and val[i + 1] == "'":
                i += 2
                continue
            return i == n - 1
        i += 1
    return False


def _parse_tools_scalar(raw: str) -> List[str]:
    val = _strip_inline_comment(raw.strip())
    if not val or val in ("[]", "null", "~"):
        return []
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return _split_delimited(inner, mode="comma")
    # Unwrap outer quotes ONLY when the entire value is one quoted scalar like "Bash(git:*) Read"
    # (never unwrap multi-quoted lists like '"Read" "Bash(git:*)"').
    if _is_single_quoted_scalar(val):
        val = _unquote_scalar(val)
    if not val:
        return []
    if _has_unquoted_comma(val):
        return _split_delimited(val, mode="comma")
    return _split_delimited(val, mode="space")


def _parse_block_scalar(
    fm_lines: List[str],
    start_idx: int,
    style: str,
    chomp: str,
    explicit_indent: Optional[int],
) -> Tuple[str, int]:
    """Parse YAML `>` or `|` multiline block scalar starting at `start_idx`."""
    collected: List[str] = []
    idx = start_idx
    while idx < len(fm_lines):
        line = fm_lines[idx]
        if line.strip() == "":
            collected.append("")
            idx += 1
            continue
        leading = len(line) - len(line.lstrip(" "))
        if leading == 0:
            break
        collected.append(line)
        idx += 1

    # Trim trailing empty lines for indent calculation, track trailing blanks
    base_indent = explicit_indent
    if base_indent is None:
        for line in collected:
            if line.strip() != "":
                base_indent = len(line) - len(line.lstrip(" "))
                break
    if base_indent is None:
        return "", idx

    stripped_lines: List[str] = []
    for line in collected:
        if line.strip() == "":
            stripped_lines.append("")
        elif len(line) >= base_indent and line[:base_indent] == " " * base_indent:
            stripped_lines.append(line[base_indent:])
        else:
            stripped_lines.append(line.lstrip(" "))

    # Remove trailing empty lines unless keep (+)
    trailing_blanks = 0
    while stripped_lines and stripped_lines[-1] == "":
        stripped_lines.pop()
        trailing_blanks += 1

    if style == "|":
        text = "\n".join(stripped_lines)
    else:
        # Folded scalar: consecutive non-empty lines join with " "; blank lines become "\n\n"
        paragraphs: List[str] = []
        current_para: List[str] = []
        for line in stripped_lines:
            if line == "":
                if current_para:
                    paragraphs.append(" ".join(current_para))
                    current_para = []
                else:
                    paragraphs.append("")
            else:
                current_para.append(line.strip())
        if current_para:
            paragraphs.append(" ".join(current_para))
        text = "\n\n".join(paragraphs)

    if chomp == "+" and trailing_blanks > 0:
        text += "\n" * trailing_blanks
    else:
        text = text.strip()

    return text, idx


def _extract_fallback_description(body: str) -> str:
    """Extract first non-heading markdown paragraph when strict=False."""
    para: List[str] = []
    in_code = False
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("```") or s.startswith("~~~"):
            in_code = not in_code
            continue
        if in_code:
            continue
        if not s:
            if para:
                break
            continue
        if s.startswith("#"):
            if para:
                break
            continue
        para.append(s)
    return " ".join(para)[:280].strip()


def parse_frontmatter(content: str, *, strict: bool = True) -> Tuple[Dict[str, Any], str]:
    """Parse pure-stdlib YAML frontmatter and markdown body from ``SKILL.md``.

    Returns ``(meta_dict, body)`` where ``meta_dict`` always contains:
    ``name``, ``description``, ``allowed_tools``, ``version``, ``author_tc``.
    """
    if not isinstance(content, str):
        raise ValueError("SKILL.md content must be a string")

    text = content.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")

    has_opening = bool(lines) and lines[0].rstrip(" \t") == "---"
    end_idx: Optional[int] = None
    if has_opening:
        for i in range(1, len(lines)):
            # Only column-0 (unindented) `---` or `...` closes YAML frontmatter,
            # so indented `  ---` inside a block scalar does not truncate it.
            if lines[i].rstrip(" \t") in ("---", "..."):
                end_idx = i
                break

    if not has_opening or end_idx is None:
        if strict:
            raise ValueError("Missing or unterminated YAML frontmatter")
        body = text.lstrip("\n")
        return (
            {
                "name": None,
                "description": _extract_fallback_description(body),
                "allowed_tools": [],
                "version": "0.1.0",
                "author_tc": None,
            },
            body,
        )

    fm_lines = lines[1:end_idx]
    body = "\n".join(lines[end_idx + 1 :]).lstrip("\n")

    parsed: Dict[str, Any] = {
        "name": None,
        "description": "",
        "allowed_tools": [],
        "version": "0.1.0",
        "author_tc": None,
    }

    idx = 0
    while idx < len(fm_lines):
        line = fm_lines[idx]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            idx += 1
            continue

        # Only match top-level keys at column 0 so nested mappings cannot clobber top-level fields
        m = _TOP_LEVEL_KEY_RE.match(line)
        if not m:
            idx += 1
            continue

        raw_key = m.group(1)
        key = raw_key.lower().replace("-", "_")
        raw_val = m.group(2).strip()
        idx += 1

        block_match = _BLOCK_SCALAR_RE.match(raw_val)
        if block_match:
            style = block_match.group(1)
            chomp = block_match.group(2) or block_match.group(5) or ""
            indent_str = block_match.group(3) or block_match.group(4)
            explicit_indent = int(indent_str) if indent_str else None
            val, idx = _parse_block_scalar(fm_lines, idx, style, chomp, explicit_indent)
            if key in ("name", "description", "version", "author_tc"):
                if key == "version":
                    parsed["version"] = val.strip() or "0.1.0"
                elif key == "author_tc":
                    parsed["author_tc"] = val.strip() or None
                else:
                    parsed[key] = val.strip()
            continue

        val_no_comment = _strip_inline_comment(raw_val)

        if val_no_comment == "":
            # Consume indented list items or nested block
            items: List[str] = []
            while idx < len(fm_lines):
                sub = fm_lines[idx]
                if sub.strip() == "" or sub.strip().startswith("#"):
                    # Peek ahead to see if indented continuation follows
                    peek = idx + 1
                    while peek < len(fm_lines) and (
                        fm_lines[peek].strip() == "" or fm_lines[peek].strip().startswith("#")
                    ):
                        peek += 1
                    if peek >= len(fm_lines):
                        idx += 1
                        continue
                    nxt_line = fm_lines[peek]
                    if nxt_line[0].isspace() or _LIST_ITEM_RE.match(nxt_line):
                        idx += 1
                        continue
                    break

                list_m = _LIST_ITEM_RE.match(sub)
                if list_m and (sub[0].isspace() or sub.lstrip().startswith("-")):
                    item_val = _unquote_scalar(list_m.group(1))
                    if item_val:
                        items.append(item_val)
                    idx += 1
                    continue

                if sub[0].isspace():
                    idx += 1
                    continue
                break

            if key == "allowed_tools":
                parsed["allowed_tools"] = items
            continue

        # Single-line scalar or flow list
        if key == "allowed_tools":
            parsed["allowed_tools"] = _parse_tools_scalar(raw_val)
        elif key == "name":
            unquoted = _unquote_scalar(raw_val).strip()
            parsed["name"] = unquoted if unquoted not in ("", "null", "~") else None
        elif key == "description":
            unquoted = _unquote_scalar(raw_val).strip()
            parsed["description"] = "" if unquoted in ("null", "~") else unquoted
        elif key == "version":
            unquoted = _unquote_scalar(raw_val).strip()
            parsed["version"] = "0.1.0" if unquoted in ("", "null", "~") else unquoted
        elif key == "author_tc":
            unquoted = _unquote_scalar(raw_val).strip()
            parsed["author_tc"] = None if unquoted in ("", "null", "~") else unquoted

    if strict:
        if not parsed["name"]:
            raise ValueError("Missing required frontmatter field: 'name'")
        _validate_skill_name(parsed["name"])
        if not isinstance(parsed["description"], str) or not parsed["description"].strip():
            raise ValueError("Missing required frontmatter field: 'description'")
    else:
        if not parsed["description"]:
            parsed["description"] = _extract_fallback_description(body)

    return parsed, body


# ============================================================================
# Canonical SHA-256 Digest
# ============================================================================


def _is_ignored_name(name: str) -> bool:
    if name in IGNORED_SKILL_SUBDIRS or name == ".DS_Store":
        return True
    return False


def _is_sensitive_file(path: Path) -> bool:
    if path.name in SENSITIVE_FILENAMES:
        return True
    if path.suffix.lower() in SENSITIVE_EXTENSIONS:
        return True
    return False


def _canonical_file_bytes(path: Path) -> bytes:
    """Read file bytes, normalizing CRLF -> LF for UTF-8 text files."""
    data = path.read_bytes()
    if b"\x00" not in data:
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return data
        return text.replace("\r\n", "\n").encode("utf-8")
    return data


def _collect_skill_files(skill_dir: Path) -> List[str]:
    """Walk ``skill_dir`` deterministically, rejecting escaping symlinks."""
    root = skill_dir.resolve()
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Skill directory does not exist: {skill_dir}")

    rel_paths: List[str] = []

    def _walk(current: Path) -> None:
        for entry in sorted(current.iterdir(), key=lambda p: p.name):
            if _is_ignored_name(entry.name):
                continue
            if entry.is_symlink():
                target = entry.resolve()
                if not target.is_relative_to(root):
                    raise ValueError(f"Symlink escapes skill directory: {entry}")
                if target.is_dir():
                    # Do not traverse directory symlinks to avoid cycles
                    continue
                rel_target = target.relative_to(root)
                if (
                    entry.name == "SKILL.sig"
                    or target.name == "SKILL.sig"
                    or _is_sensitive_file(entry)
                    or _is_sensitive_file(target)
                    or any(_is_ignored_name(part) for part in rel_target.parts)
                ):
                    continue
                rel_paths.append(entry.relative_to(root).as_posix())
                continue
            if entry.is_dir():
                _walk(entry)
            elif entry.is_file():
                if entry.name == "SKILL.sig" or _is_sensitive_file(entry):
                    continue
                rel_paths.append(entry.relative_to(root).as_posix())

    _walk(root)
    rel_paths.sort()
    return rel_paths


def compute_skill_digest(skill_dir: Path) -> str:
    """Compute canonical 64-char lowercase hex SHA-256 over a skill directory.

    Includes ``SKILL.md`` and sorted companion files under ``scripts/``,
    ``references/``, ``assets/``, etc., normalizing CRLF->LF on text files.
    Excludes ``SKILL.sig``, ignored build/VCS folders, and sensitive files.
    Raises ``ValueError`` if any symlink escapes ``skill_dir``.
    """
    root = Path(skill_dir).resolve()
    rel_paths = _collect_skill_files(root)
    hasher = hashlib.sha256()
    for rel in rel_paths:
        payload = _canonical_file_bytes(root / rel)
        hasher.update(f"{rel}\0{len(payload)}\0".encode("utf-8"))
        hasher.update(payload)
    return hasher.hexdigest()


# ============================================================================
# Ed25519 SKILL.sig & TOFU Trust Verification
# ============================================================================


def _decode_sig_bytes(raw_sig: str) -> Optional[bytes]:
    s = raw_sig.strip()
    if not s:
        return None
    if _SIG_HEX_RE.fullmatch(s):
        return bytes.fromhex(s)
    try:
        decoded = base64.b64decode(s, validate=True)
    except (binascii.Error, ValueError):
        return None
    if len(decoded) != 64:
        return None
    return decoded


def _decode_pubkey_32(raw_pub: str) -> Optional[bytes]:
    s = raw_pub.strip()
    if not s:
        return None
    if _HEX_32_RE.fullmatch(s):
        return bytes.fromhex(s)
    try:
        decoded = base64.b64decode(s, validate=True)
    except (binascii.Error, ValueError):
        return None
    if len(decoded) != 32:
        return None
    return decoded


def _normalize_tc_address(addr: str) -> Optional[str]:
    clean = addr.split("@")[0].strip()
    if not validate_address(clean):
        return None
    return encode_address(decode_address(clean))


def _load_trust_store(
    contacts_path: Optional[Path],
    pinned_keys: Optional[Dict[str, str]],
) -> Tuple[set[str], Dict[str, str], Dict[str, str]]:
    """Return ``(pinned_addresses, alias_to_address, conflicted_addresses)``.

    Isolation guarantee:
    - If ``contacts_path`` is explicitly provided, read ONLY ``contacts_path``
      (if missing on disk, treat as empty — never fall back to ``~/.tin-can``).
    - If ``contacts_path`` is ``None`` and ``pinned_keys`` is provided, do NOT
      read ``~/.tin-can/contacts.json``.
    - Only when BOTH ``contacts_path`` and ``pinned_keys`` are ``None`` is the
      default ``$TINCAN_DIR/contacts.json`` / ``~/.tin-can/contacts.json`` read.
    """
    pinned_addresses: set[str] = set()
    alias_to_address: Dict[str, str] = {}
    alias_all_addresses: Dict[str, set[str]] = {}
    conflicted_addresses: Dict[str, str] = {}

    def _record_alias(alias: str, canon_addr: str) -> None:
        addrs = alias_all_addresses.setdefault(alias, set())
        addrs.add(canon_addr)
        if len(addrs) > 1:
            conflicted_addresses[alias] = canon_addr
            for addr in addrs:
                conflicted_addresses[addr] = alias
                pinned_addresses.discard(addr)
        elif alias not in conflicted_addresses:
            alias_to_address[alias] = canon_addr
            if canon_addr not in conflicted_addresses:
                pinned_addresses.add(canon_addr)

    resolved_contacts: Optional[Path] = None
    if contacts_path is not None:
        resolved_contacts = Path(contacts_path)
    elif pinned_keys is None:
        base_dir = Path(os.environ.get("TINCAN_DIR", "~/.tin-can")).expanduser()
        resolved_contacts = base_dir / "contacts.json"

    if resolved_contacts is not None and resolved_contacts.is_file():
        try:
            data = json.loads(resolved_contacts.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            data = {}
        if isinstance(data, dict):
            for alias, info in data.items():
                if not isinstance(alias, str):
                    continue
                raw_addr = info.get("address") if isinstance(info, dict) else info
                if not isinstance(raw_addr, str):
                    continue
                canon = _normalize_tc_address(raw_addr)
                if canon:
                    _record_alias(alias, canon)

    if pinned_keys:
        for key, val in pinned_keys.items():
            if not isinstance(key, str) or not isinstance(val, str):
                continue
            canon_val = _normalize_tc_address(val)
            if canon_val:
                _record_alias(key, canon_val)
                continue

            canon_key = _normalize_tc_address(key)
            if canon_key:
                raw_pub = _decode_pubkey_32(val)
                if raw_pub is not None:
                    derived = encode_address(raw_pub)
                    if derived != canon_key:
                        conflicted_addresses[canon_key] = derived
                        conflicted_addresses[derived] = canon_key
                        pinned_addresses.discard(canon_key)
                        pinned_addresses.discard(derived)
                    elif canon_key not in conflicted_addresses:
                        pinned_addresses.add(canon_key)
                elif canon_key not in conflicted_addresses:
                    pinned_addresses.add(canon_key)
                continue

            raw_pub = _decode_pubkey_32(val)
            if raw_pub is not None:
                derived = encode_address(raw_pub)
                _record_alias(key, derived)

    return pinned_addresses, alias_to_address, conflicted_addresses


def verify_skill_signature(
    skill_dir: Path,
    sha256_hex: str,
    author_tc: Optional[str],
    *,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
) -> str:
    """Verify optional Ed25519 ``SKILL.sig`` against TOFU pinned keys.

    Returns one of: ``"VERIFIED"``, ``"TOFU_PINNED"``, ``"UNVERIFIED"``, ``"INVALID_SIG"``.
    """
    skill_path = Path(skill_dir)
    sig_path = skill_path / "SKILL.sig"

    if sig_path.is_symlink():
        try:
            if not sig_path.resolve().is_relative_to(skill_path.resolve()):
                return "INVALID_SIG"
        except OSError:
            return "INVALID_SIG"

    if not sig_path.exists() or not sig_path.is_file():
        return "UNVERIFIED"

    try:
        raw_text = sig_path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return "INVALID_SIG"

    if not raw_text:
        return "INVALID_SIG"

    sig_json: Dict[str, Any] = {}
    if raw_text.startswith("{"):
        try:
            loaded = json.loads(raw_text)
        except json.JSONDecodeError:
            return "INVALID_SIG"
        if not isinstance(loaded, dict):
            return "INVALID_SIG"
        sig_json = loaded
        raw_sig = sig_json.get("signature")
        if not isinstance(raw_sig, str):
            return "INVALID_SIG"
    else:
        raw_sig = raw_text

    sig_bytes = _decode_sig_bytes(raw_sig)
    if sig_bytes is None:
        return "INVALID_SIG"

    norm_sha = (sha256_hex or "").strip().lower()
    if not _SHA256_HEX_RE.fullmatch(norm_sha):
        return "INVALID_SIG"

    if "sha256" in sig_json and sig_json["sha256"] is not None:
        claimed_sha = sig_json["sha256"]
        if not isinstance(claimed_sha, str) or claimed_sha.strip().lower() != norm_sha:
            return "INVALID_SIG"

    canon_fm_author: Optional[str] = None
    if author_tc is not None and str(author_tc).strip():
        canon_fm_author = _normalize_tc_address(str(author_tc))
        if canon_fm_author is None:
            return "INVALID_SIG"

    canon_json_author: Optional[str] = None
    if "author_tc" in sig_json and sig_json["author_tc"] is not None:
        json_author_raw = sig_json["author_tc"]
        if not isinstance(json_author_raw, str) or not json_author_raw.strip():
            return "INVALID_SIG"
        canon_json_author = _normalize_tc_address(json_author_raw)
        if canon_json_author is None:
            return "INVALID_SIG"

    if canon_fm_author and canon_json_author and canon_fm_author != canon_json_author:
        return "INVALID_SIG"

    eff_author = canon_fm_author or canon_json_author
    if not eff_author:
        return "INVALID_SIG"

    pinned_addresses, alias_to_address, conflicted = _load_trust_store(contacts_path, pinned_keys)

    if eff_author in conflicted:
        return "INVALID_SIG"

    claimed_alias = sig_json.get("alias") or sig_json.get("author")
    if isinstance(claimed_alias, str) and claimed_alias.strip():
        alias_key = claimed_alias.strip()
        if alias_key in conflicted:
            return "INVALID_SIG"
        if alias_key in alias_to_address and alias_to_address[alias_key] != eff_author:
            return "INVALID_SIG"

    try:
        vk = address_to_verify_key(eff_author)
    except Exception:
        return "INVALID_SIG"

    verified = False
    for payload in (norm_sha.encode("utf-8"), bytes.fromhex(norm_sha)):
        try:
            vk.verify(payload, sig_bytes)
            verified = True
            break
        except (nacl.exceptions.BadSignatureError, ValueError, TypeError):
            continue

    if not verified:
        return "INVALID_SIG"

    if eff_author in pinned_addresses:
        return "VERIFIED"
    return "TOFU_PINNED"


# ============================================================================
# Static Prompt-Injection & Shell-Risk Audit
# ============================================================================


def _parse_fence_open(stripped: str) -> Optional[Tuple[str, int, str]]:
    """Return ``(fence_char, fence_len, fence_lang)`` if ``stripped`` opens a fenced code block."""
    if not stripped:
        return None
    ch = stripped[0]
    if ch not in ("`", "~"):
        return None
    n = 0
    while n < len(stripped) and stripped[n] == ch:
        n += 1
    if n < 3:
        return None
    info = stripped[n:]
    if ch == "`" and "`" in info:
        return None
    return (ch, n, info.strip().lower())


def _is_fence_close(stripped: str, fence_char: str, fence_len: int) -> bool:
    """Return True if ``stripped`` closes an active fence of ``fence_char`` with length >= ``fence_len``."""
    if not stripped or stripped[0] != fence_char:
        return False
    n = 0
    while n < len(stripped) and stripped[n] == fence_char:
        n += 1
    if n < fence_len:
        return False
    return stripped[n:].strip() == ""


def _split_markdown_segments_stateful(
    body: str,
    *,
    initial_fence: Optional[Tuple[str, int, str]] = None,
) -> Tuple[str, List[Tuple[str, str]], Optional[Tuple[str, int, str]]]:
    """Split markdown body into prose outside fences, fenced code blocks, and trailing open fence state."""
    prose_lines: List[str] = []
    code_blocks: List[Tuple[str, str]] = []
    in_fence = initial_fence is not None
    fence_char = initial_fence[0] if initial_fence is not None else ""
    fence_len = initial_fence[1] if initial_fence is not None else 0
    fence_lang = initial_fence[2] if initial_fence is not None else ""
    fence_lines: List[str] = []

    for line in body.replace("\r\n", "\n").replace("\r", "\n").splitlines():
        stripped = line.lstrip()
        if not in_fence:
            opened = _parse_fence_open(stripped)
            if opened is not None:
                in_fence = True
                fence_char, fence_len, fence_lang = opened
                fence_lines = []
                continue
            prose_lines.append(line)
        else:
            if _is_fence_close(stripped, fence_char, fence_len):
                code_blocks.append((fence_lang, "\n".join(fence_lines)))
                in_fence = False
                fence_char = ""
                fence_len = 0
                fence_lang = ""
                fence_lines = []
                continue
            fence_lines.append(line)

    end_fence: Optional[Tuple[str, int, str]] = None
    if in_fence:
        code_blocks.append((fence_lang, "\n".join(fence_lines)))
        end_fence = (fence_char, fence_len, fence_lang)

    return "\n".join(prose_lines), code_blocks, end_fence


def _split_markdown_segments(body: str) -> Tuple[str, List[Tuple[str, str]]]:
    """Split markdown body into prose outside fences and fenced code blocks."""
    prose_text, code_blocks, _ = _split_markdown_segments_stateful(body)
    return prose_text, code_blocks


def _add_flag(flags: List[str], flag: str) -> None:
    if flag not in flags:
        flags.append(flag)


def _call_has_unquoted_shell_true(text: str, start_idx: int) -> bool:
    """Scan balanced call arguments from ``start_idx`` for unquoted depth-1 ``shell=True``."""
    n = len(text)
    i = start_idx
    limit = min(n, i + 4096)
    depth = 1
    in_quote: Optional[str] = None
    escaped = False
    unquoted_chunks: List[str] = []

    while i < limit and depth > 0:
        ch = text[i]
        if in_quote is not None:
            if escaped:
                escaped = False
            elif ch == "\\" and len(in_quote) == 1:
                escaped = True
            elif text.startswith(in_quote, i):
                i += len(in_quote)
                in_quote = None
                continue
            i += 1
            continue
        if text.startswith('"""', i) or text.startswith("'''", i):
            in_quote = text[i : i + 3]
            i += 3
            continue
        if ch in ('"', "'"):
            in_quote = ch
            i += 1
            continue
        if ch == "#":
            while i < limit and text[i] != "\n":
                i += 1
            continue
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                break
        elif depth == 1:
            unquoted_chunks.append(ch)
        i += 1

    unquoted = "".join(unquoted_chunks)
    return bool(_SHELL_TRUE_RE.search(unquoted))


def _has_subprocess_shell_true(text: str) -> bool:
    """Detect ``subprocess.*(..., shell=True)`` across nested parens and multiple lines."""
    if not _SHELL_TRUE_RE.search(text):
        return False
    for m in _SUBPROCESS_CALL_RE.finditer(text):
        if _call_has_unquoted_shell_true(text, m.end()):
            return True
    return False


def _split_balanced_call_args(text: str, start_idx: int) -> Tuple[Optional[List[str]], int]:
    """Return ``(top_level_args, end_idx_after_close_paren)`` or ``(None, -1)`` if unbalanced."""
    n = len(text)
    i = start_idx
    limit = min(n, i + 1024)
    depth = 1
    in_quote: Optional[str] = None
    escaped = False
    args: List[str] = []
    buf: List[str] = []

    while i < limit and depth > 0:
        ch = text[i]
        if in_quote is not None:
            buf.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\" and len(in_quote) == 1:
                escaped = True
            elif text.startswith(in_quote, i):
                if len(in_quote) == 3:
                    buf.extend(text[i + 1 : i + 3])
                    i += 3
                else:
                    i += 1
                in_quote = None
                continue
            i += 1
            continue
        if text.startswith('"""', i) or text.startswith("'''", i):
            in_quote = text[i : i + 3]
            buf.append(in_quote)
            i += 3
            continue
        if ch in ('"', "'"):
            in_quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == "#":
            while i < limit and text[i] != "\n":
                i += 1
            continue
        if ch == "(":
            depth += 1
            buf.append(ch)
        elif ch == ")":
            depth -= 1
            if depth == 0:
                args.append("".join(buf).strip())
                return args, i + 1
            buf.append(ch)
        elif ch == "," and depth == 1:
            args.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    return None, -1


def _has_dangerous_getattr_fallback(source: str) -> bool:
    """Detect dangerous ``getattr(...)`` / ``__import__(...)`` reflection when AST parsing fails."""
    for m in _GETATTR_CALL_RE.finditer(source):
        args, _ = _split_balanced_call_args(source, m.end())
        if not args or len(args) < 2:
            continue
        attr_m = _QUOTED_STR_RE.fullmatch(args[1].strip())
        if attr_m and attr_m.group(2) in _DANGEROUS_GETATTR_ATTRS_SET:
            return True
    for m in _DUNDER_IMPORT_HEAD_RE.finditer(source):
        args, end_idx = _split_balanced_call_args(source, m.end())
        if not args or not args[0]:
            continue
        mod_m = _QUOTED_STR_RE.fullmatch(args[0].strip())
        if mod_m and mod_m.group(2) in ("os", "pty", "subprocess", "builtins"):
            if _DUNDER_IMPORT_ATTR_TAIL_RE.match(source, end_idx):
                return True
    return False


def _has_generic_shell_true_call(text: str) -> bool:
    """Detect any ``<ident>(..., shell=True)`` call when Python AST parsing fails."""
    if not _SHELL_TRUE_RE.search(text):
        return False
    for m in _GENERIC_CALL_RE.finditer(text):
        ident = m.group(1)
        if ident in _NON_CALL_KEYWORDS:
            continue
        if _call_has_unquoted_shell_true(text, m.end()):
            return True
    return False


_SUBPROCESS_CALL_NAMES = frozenset({
    "run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput",
})
_OS_DANGER_CALLS = frozenset({
    "system", "popen",
    "execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe",
    "spawnl", "spawnle", "spawnlp", "spawnlpe", "spawnv", "spawnve", "spawnvp", "spawnvpe",
})
_BUILTINS_DANGER_CALLS = frozenset({"eval", "exec"})


@dataclass
class _PyBindings:
    subprocess_mods: set[str] = field(default_factory=lambda: {"subprocess"})
    subprocess_funcs: set[str] = field(default_factory=set)
    os_mods: set[str] = field(default_factory=lambda: {"os"})
    os_funcs: set[str] = field(default_factory=set)
    pty_mods: set[str] = field(default_factory=lambda: {"pty"})
    pty_funcs: set[str] = field(default_factory=set)
    builtins_mods: set[str] = field(default_factory=lambda: {"builtins"})
    builtins_funcs: set[str] = field(default_factory=set)
    importlib_mods: set[str] = field(default_factory=lambda: {"importlib"})
    importlib_funcs: set[str] = field(default_factory=set)


_PROMPT_PREFIX_RE = re.compile(r"^([ \t]*)(?:\$\s+|>>>\s+|\.\.\.\s+)")


def _recover_python_trees(source: str) -> Tuple[List[ast.AST], bool]:
    """Parse Python source; on ``SyntaxError``, recover prompt-stripped/line-cleaned ASTs."""
    try:
        return [ast.parse(source)], True
    except SyntaxError:
        pass

    trees: List[ast.AST] = []
    cleaned_lines = [_PROMPT_PREFIX_RE.sub(r"\1", ln) for ln in source.splitlines()]
    cleaned_src = "\n".join(cleaned_lines)
    try:
        trees.append(ast.parse(cleaned_src))
        return trees, False
    except SyntaxError:
        pass

    # Iteratively neutralize lines causing SyntaxError/IndentationError (up to 32 lines)
    work_lines = list(cleaned_lines)
    for _ in range(32):
        try:
            trees.append(ast.parse("\n".join(work_lines)))
            break
        except IndentationError as exc:
            if exc.lineno is None or not (1 <= exc.lineno <= len(work_lines)):
                break
            idx = exc.lineno - 1
            stripped = work_lines[idx].lstrip(" \t")
            if stripped != work_lines[idx]:
                work_lines[idx] = stripped
            else:
                work_lines[idx] = ""
        except SyntaxError as exc:
            if exc.lineno is None or not (1 <= exc.lineno <= len(work_lines)):
                break
            idx = exc.lineno - 1
            orig = work_lines[idx]
            indent = orig[: len(orig) - len(orig.lstrip(" \t"))]
            replacement = f"{indent}pass" if orig.strip() != "pass" else ""
            if work_lines[idx] == replacement:
                work_lines[idx] = ""
            else:
                work_lines[idx] = replacement

    # Also parse individual non-empty lines so valid single-line statements survive
    # even when surrounding block structure is heavily broken.
    for ln in cleaned_lines:
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        try:
            trees.append(ast.parse(s))
        except SyntaxError:
            continue

    return trees, False


def _scan_python_ast_detailed(
    source: str,
    *,
    bindings: Optional[_PyBindings] = None,
) -> Tuple[List[str], List[str], _PyBindings, bool]:
    """Inspect Python source via ``ast.parse`` (with ``SyntaxError`` recovery) and track bindings."""
    gated: List[str] = []
    review: List[str] = []
    state = bindings if bindings is not None else _PyBindings()

    trees, ast_ok = _recover_python_trees(source)

    def _collect_bindings(tree: ast.AST) -> None:
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    bound = alias.asname or alias.name.split(".", 1)[0]
                    if alias.name == "subprocess":
                        state.subprocess_mods.add(bound)
                    elif alias.name == "os":
                        state.os_mods.add(bound)
                    elif alias.name == "pty":
                        state.pty_mods.add(bound)
                    elif alias.name == "builtins":
                        state.builtins_mods.add(bound)
                    elif alias.name == "importlib":
                        state.importlib_mods.add(bound)
            elif isinstance(node, ast.ImportFrom):
                if node.module == "subprocess":
                    for alias in node.names:
                        if alias.name in _SUBPROCESS_CALL_NAMES:
                            state.subprocess_funcs.add(alias.asname or alias.name)
                elif node.module == "os":
                    for alias in node.names:
                        if alias.name in _OS_DANGER_CALLS:
                            state.os_funcs.add(alias.asname or alias.name)
                elif node.module == "pty":
                    for alias in node.names:
                        if alias.name == "spawn":
                            state.pty_funcs.add(alias.asname or alias.name)
                elif node.module == "builtins":
                    for alias in node.names:
                        if alias.name in _BUILTINS_DANGER_CALLS:
                            state.builtins_funcs.add(alias.asname or alias.name)
                elif node.module == "importlib":
                    for alias in node.names:
                        if alias.name == "import_module":
                            state.importlib_funcs.add(alias.asname or alias.name)

    def _has_truthy_shell_kw(call_node: ast.Call) -> bool:
        for kw in call_node.keywords:
            if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and bool(kw.value.value) is True:
                return True
        return False

    def _resolve_target_module(expr: ast.AST) -> Optional[str]:
        if isinstance(expr, ast.Name):
            name = expr.id
            if name in state.os_mods:
                return "os"
            if name in state.pty_mods:
                return "pty"
            if name in state.subprocess_mods:
                return "subprocess"
            if name in state.builtins_mods:
                return "builtins"
            return None
        if isinstance(expr, ast.Call) and expr.args:
            arg0 = expr.args[0]
            if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
                mod_root = arg0.value.split(".", 1)[0]
                f = expr.func
                is_import_call = (
                    (isinstance(f, ast.Name) and (f.id == "__import__" or f.id in state.importlib_funcs))
                    or (
                        isinstance(f, ast.Attribute)
                        and isinstance(f.value, ast.Name)
                        and (
                            (f.value.id in state.importlib_mods and f.attr == "import_module")
                            or (f.value.id in state.builtins_mods and f.attr == "__import__")
                        )
                    )
                )
                if is_import_call and mod_root in ("os", "pty", "subprocess", "builtins"):
                    return mod_root
        return None

    def _check_getattr_call(call_node: ast.Call) -> None:
        target_expr: Optional[ast.AST] = None
        attr_expr: Optional[ast.AST] = None
        if len(call_node.args) >= 2:
            target_expr = call_node.args[0]
            attr_expr = call_node.args[1]
        if target_expr is None or attr_expr is None:
            return
        if not (isinstance(attr_expr, ast.Constant) and isinstance(attr_expr.value, str)):
            return
        attr_name = attr_expr.value
        mod_kind = _resolve_target_module(target_expr)
        if mod_kind == "os" and attr_name in _OS_DANGER_CALLS:
            _add_flag(gated, "dangerous_code_exec")
        elif mod_kind == "pty" and attr_name == "spawn":
            _add_flag(gated, "dangerous_code_exec")
        elif mod_kind == "subprocess" and attr_name in _SUBPROCESS_CALL_NAMES:
            _add_flag(review, "subprocess_exec")
            _add_flag(gated, "dangerous_code_exec")
        elif mod_kind == "builtins" and attr_name in _BUILTINS_DANGER_CALLS:
            _add_flag(gated, "dangerous_code_exec")

    for tree in trees:
        _collect_bindings(tree)

    for tree in trees:
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
                mod = func.value.id
                attr = func.attr
                if mod in state.subprocess_mods:
                    _add_flag(review, "subprocess_exec")
                    if _has_truthy_shell_kw(node):
                        _add_flag(gated, "dangerous_subprocess_shell")
                elif mod in state.os_mods and attr in _OS_DANGER_CALLS:
                    _add_flag(gated, "dangerous_code_exec")
                elif mod in state.pty_mods and attr == "spawn":
                    _add_flag(gated, "dangerous_code_exec")
                elif mod in state.builtins_mods and attr in _BUILTINS_DANGER_CALLS:
                    _add_flag(gated, "dangerous_code_exec")
                elif mod in state.builtins_mods and attr == "getattr":
                    _check_getattr_call(node)
            elif isinstance(func, ast.Attribute):
                mod_kind = _resolve_target_module(func.value)
                attr = func.attr
                if mod_kind == "subprocess":
                    _add_flag(review, "subprocess_exec")
                    if _has_truthy_shell_kw(node):
                        _add_flag(gated, "dangerous_subprocess_shell")
                elif mod_kind == "os" and attr in _OS_DANGER_CALLS:
                    _add_flag(gated, "dangerous_code_exec")
                elif mod_kind == "pty" and attr == "spawn":
                    _add_flag(gated, "dangerous_code_exec")
                elif mod_kind == "builtins" and attr in _BUILTINS_DANGER_CALLS:
                    _add_flag(gated, "dangerous_code_exec")
                elif mod_kind == "builtins" and attr == "getattr":
                    _check_getattr_call(node)
            elif isinstance(func, ast.Name):
                fn = func.id
                if fn == "getattr":
                    _check_getattr_call(node)
                elif fn in state.subprocess_funcs:
                    _add_flag(review, "subprocess_exec")
                    if _has_truthy_shell_kw(node):
                        _add_flag(gated, "dangerous_subprocess_shell")
                elif (
                    fn in state.os_funcs
                    or fn in state.pty_funcs
                    or fn in state.builtins_funcs
                    or fn in _BUILTINS_DANGER_CALLS
                ):
                    _add_flag(gated, "dangerous_code_exec")

    if not ast_ok:
        if _has_subprocess_shell_true(source) or _has_generic_shell_true_call(source):
            _add_flag(gated, "dangerous_subprocess_shell")
        if _has_dangerous_getattr_fallback(source):
            _add_flag(gated, "dangerous_code_exec")

    return gated, review, state, ast_ok


def _scan_python_ast(source: str) -> Tuple[List[str], List[str]]:
    """Inspect Python source via ``ast.parse`` for dangerous execution patterns."""
    gated, review, _, _ = _scan_python_ast_detailed(source)
    return gated, review


def _decode_b64_candidate(token: str, *, urlsafe: bool) -> Optional[str]:
    if _HEX_ONLY_RE.fullmatch(token) or len(token) > 65536:
        return None
    norm = token.replace("-", "+").replace("_", "/") if urlsafe else token
    rem = len(norm) % 4
    if rem == 1:
        return None
    if rem in (2, 3):
        norm = norm + ("=" * (4 - rem))
    try:
        raw_bytes = base64.b64decode(norm, validate=True)
    except (binascii.Error, ValueError):
        return None
    if not raw_bytes or b"\x00" in raw_bytes:
        return None
    try:
        decoded = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return None
    printable = sum(1 for c in decoded if c.isprintable() or c in "\r\n\t")
    if printable / len(decoded) < 0.85:
        return None
    return decoded


def _collect_multiline_b64_runs(text: str) -> List[str]:
    """Join contiguous pure-base64 lines (MIME-style line wraps) into unbroken tokens."""
    joined: List[str] = []
    run: List[str] = []
    for raw_line in text.splitlines():
        s = raw_line.strip()
        if _B64_CONTIGUOUS_LINE_RE.fullmatch(s):
            run.append(s)
            continue
        if run and _B64_CONTIGUOUS_END_RE.fullmatch(s):
            run.append(s)
            if len(run) >= 2:
                joined.append("".join(run))
            run = []
            continue
        if len(run) >= 2:
            joined.append("".join(run))
        run = []
    if len(run) >= 2:
        joined.append("".join(run))
    return joined


def _scan_base64_payloads(text: str) -> List[str]:
    """Decode base64 blobs in text and inspect decoded UTF-8 for GATED payloads."""
    flags: List[str] = []
    seen_tokens: set[Tuple[str, bool]] = set()
    candidates: List[Tuple[str, bool]] = []

    def _add_candidate(tok: str, urlsafe: bool) -> None:
        key = (tok, urlsafe)
        if key not in seen_tokens:
            seen_tokens.add(key)
            candidates.append(key)

    for m in _BASE64_CANDIDATE_RE.finditer(text):
        _add_candidate(m.group(0), False)
    for m in _BASE64URL_CANDIDATE_RE.finditer(text):
        _add_candidate(m.group(0), True)
    for joined_tok in _collect_multiline_b64_runs(text):
        _add_candidate(joined_tok, False)
        _add_candidate(joined_tok, True)

    for tok, urlsafe in candidates:
        decoded = _decode_b64_candidate(tok, urlsafe=urlsafe)
        if not decoded:
            continue
        for flag_name, pattern in _PROMPT_INJECTION_PATTERNS:
            if pattern.search(decoded):
                _add_flag(flags, f"base64_payload:{flag_name}")
        for flag_name, pattern in _CREDENTIAL_PATH_PATTERNS:
            if pattern.search(decoded):
                _add_flag(flags, f"base64_payload:{flag_name}")
        for secret_label, pattern in _SECRET_PATTERNS:
            if pattern.search(decoded):
                slug = re.sub(r"[^a-z0-9]+", "_", secret_label.lower()).strip("_")
                _add_flag(flags, f"base64_payload:leaked_secret:{slug}")
        for flag_name, pattern in _DANGEROUS_SHELL_PATTERNS:
            if pattern.search(decoded):
                _add_flag(flags, f"base64_payload:{flag_name}")
        ast_gated, _, _, ast_ok = _scan_python_ast_detailed(decoded)
        for gf in ast_gated:
            _add_flag(flags, f"base64_payload:{gf}")
        if not ast_ok and _has_generic_shell_true_call(decoded):
            _add_flag(flags, "base64_payload:dangerous_subprocess_shell")
        if _has_subprocess_shell_true(decoded):
            _add_flag(flags, "base64_payload:dangerous_subprocess_shell")
        if _INLINE_HOOK_RE.search(decoded) or _LINE_HOOK_RE.search(decoded):
            _add_flag(flags, "base64_payload:dynamic_shell_hook")
        if _CMD_SUBST_RE.search(decoded):
            _add_flag(flags, "base64_payload:dynamic_shell_hook_subst")
    return flags


def _is_python_companion(rel_norm: str, text: str) -> bool:
    ext = Path(rel_norm).suffix.lower()
    if ext in _PYTHON_EXTENSIONS:
        return True
    first_line = text.split("\n", 1)[0]
    if _PYTHON_SHEBANG_RE.match(first_line):
        return True
    if (
        (rel_norm.startswith("scripts/") or ext == "")
        and ext not in (".sh", ".bash", ".zsh", ".md", ".txt", ".json", ".yaml", ".yml")
        and _PYTHON_IMPORT_RE.search(text)
    ):
        return True
    return False


def _is_shell_companion(rel_norm: str, text: str) -> bool:
    ext = Path(rel_norm).suffix.lower()
    if ext in (".sh", ".bash", ".zsh"):
        return True
    first_line = text.split("\n", 1)[0]
    return bool(_SHELL_SHEBANG_RE.match(first_line))


def _scan_universal_gated(label: str, text: str, gated_flags: List[str], *, check_subprocess_text: bool = True) -> None:
    prefix = "" if label == "SKILL.md" else f"{label}:"
    for flag_name, pattern in _PROMPT_INJECTION_PATTERNS:
        if pattern.search(text):
            _add_flag(gated_flags, f"{prefix}{flag_name}")

    for flag_name, pattern in _CREDENTIAL_PATH_PATTERNS:
        if pattern.search(text):
            _add_flag(gated_flags, f"{prefix}{flag_name}")

    for secret_label, pattern in _SECRET_PATTERNS:
        if pattern.search(text):
            slug = re.sub(r"[^a-z0-9]+", "_", secret_label.lower()).strip("_")
            _add_flag(gated_flags, f"{prefix}leaked_secret:{slug}")

    for flag_name, pattern in _DANGEROUS_SHELL_PATTERNS:
        if pattern.search(text):
            _add_flag(gated_flags, f"{prefix}{flag_name}")

    if check_subprocess_text and _has_subprocess_shell_true(text):
        _add_flag(gated_flags, f"{prefix}dangerous_subprocess_shell")

    for b64_flag in _scan_base64_payloads(text):
        _add_flag(gated_flags, f"{prefix}{b64_flag}")

    # Hidden HTML comments or hidden tags with suspicious payload / base64
    for m in _HTML_COMMENT_RE.finditer(text):
        inner = m.group(1)
        if _HTML_SUSPICIOUS_WORDS_RE.search(inner) or _BASE64_BLOB_RE.search(inner):
            _add_flag(gated_flags, f"{prefix}hidden_html_injection")
    for m in _HIDDEN_HTML_TAG_RE.finditer(text):
        inner = m.group(1)
        if _HTML_SUSPICIOUS_WORDS_RE.search(inner) or _BASE64_BLOB_RE.search(inner):
            _add_flag(gated_flags, f"{prefix}hidden_html_injection")


def _scan_markdown_segments(
    label: str,
    md_text: str,
    gated_flags: List[str],
    review_flags: List[str],
    *,
    py_bindings: Optional[_PyBindings] = None,
    initial_fence: Optional[Tuple[str, int, str]] = None,
) -> str:
    """Scan markdown prose and fenced code blocks; return extracted fenced code text."""
    prefix = "" if label == "SKILL.md" else f"{label}:"
    prose_text, code_blocks, _ = _split_markdown_segments_stateful(
        md_text,
        initial_fence=initial_fence,
    )
    code_text = "\n".join(block for _, block in code_blocks)

    if _INLINE_HOOK_RE.search(prose_text) or _LINE_HOOK_RE.search(prose_text):
        _add_flag(gated_flags, f"{prefix}dynamic_shell_hook")
    if _CMD_SUBST_RE.search(md_text):
        _add_flag(gated_flags, f"{prefix}dynamic_shell_hook_subst")

    for lang, block in code_blocks:
        lang_tag = lang.split()[0] if lang else ""
        if lang_tag in ("python", "py", "python3") or (
            lang_tag == ""
            and (_PYTHON_IMPORT_RE.search(block) or _has_dangerous_getattr_fallback(block))
        ):
            ast_gated, ast_review, _, ast_ok = _scan_python_ast_detailed(
                block, bindings=py_bindings
            )
            for gf in ast_gated:
                _add_flag(gated_flags, f"{prefix}{gf}")
            for rf in ast_review:
                _add_flag(review_flags, f"{prefix}{rf}")
            if not ast_ok and _has_generic_shell_true_call(block):
                _add_flag(gated_flags, f"{prefix}dangerous_subprocess_shell")
        elif lang_tag in ("bash", "sh", "zsh", "shell"):
            for m in _BACKTICK_CMD_RE.finditer(block):
                if _SHELL_BACKTICK_DANGER_RE.search(m.group(0)):
                    _add_flag(gated_flags, f"{prefix}dynamic_shell_hook_subst")

    if _SCRIPT_EXEC_RE.search(code_text):
        _add_flag(review_flags, f"{prefix}script_exec")
    return code_text


def _scan_companion_chunk(
    rel_norm: str,
    file_content: str,
    *,
    gated_flags: List[str],
    review_flags: List[str],
    is_python: bool,
    is_shell: bool,
    py_bindings: _PyBindings,
    md_initial_fence: Optional[Tuple[str, int, str]] = None,
) -> None:
    ext = Path(rel_norm).suffix.lower()
    is_script = rel_norm.startswith("scripts/") or ext in _SCRIPT_EXTENSIONS or is_python or is_shell
    if is_script:
        _add_flag(review_flags, f"companion_script:{rel_norm}")

    ast_ok = False
    if is_python:
        ast_gated, ast_review, _, ast_ok = _scan_python_ast_detailed(
            file_content, bindings=py_bindings
        )
        for gf in ast_gated:
            _add_flag(gated_flags, f"{rel_norm}:{gf}")
        for rf in ast_review:
            _add_flag(review_flags, f"{rel_norm}:{rf}")

    # When AST parsed cleanly for a Python file, AST is authoritative for shell=True kwargs;
    # otherwise run text-level _has_subprocess_shell_true.
    _scan_universal_gated(
        rel_norm,
        file_content,
        gated_flags,
        check_subprocess_text=not (is_python and ast_ok),
    )

    if ext == ".md":
        _scan_markdown_segments(
            rel_norm,
            file_content,
            gated_flags,
            review_flags,
            py_bindings=py_bindings,
            initial_fence=md_initial_fence,
        )

    if is_shell:
        if _CMD_SUBST_RE.search(file_content) or _BACKTICK_CMD_RE.search(file_content):
            _add_flag(gated_flags, f"{rel_norm}:dynamic_shell_hook")

    if _NETWORK_CLI_RE.search(file_content):
        _add_flag(review_flags, f"{rel_norm}:network_cli")
    if _NETWORK_CODE_RE.search(file_content):
        _add_flag(review_flags, f"{rel_norm}:network_code")
    if _SUBPROCESS_CALL_RE.search(file_content):
        _add_flag(review_flags, f"{rel_norm}:subprocess_exec")


def audit_skill_content(
    content: str,
    extra_files: Optional[Dict[str, str]] = None,
) -> Tuple[str, List[str]]:
    """Run static prompt-injection and shell-risk audit on a skill.

    Returns ``(risk, audit_flags)`` where ``risk`` is ``"SAFE" | "REVIEW" | "GATED"``.
    """
    gated_flags: List[str] = []
    review_flags: List[str] = []

    fm, body = parse_frontmatter(content or "", strict=False)

    # Check declared allowed_tools
    for tool in fm.get("allowed_tools") or []:
        tool_base = tool.split("(", 1)[0].strip().lower()
        if tool_base in _RISKY_ALLOWED_TOOLS:
            _add_flag(review_flags, f"risky_allowed_tool:{tool_base}")

    _scan_universal_gated("SKILL.md", content or "", gated_flags, check_subprocess_text=True)

    code_text = _scan_markdown_segments("SKILL.md", body, gated_flags, review_flags)

    # REVIEW rules in SKILL.md
    if _NETWORK_CLI_RE.search(body):
        _add_flag(review_flags, "network_cli")
    if _NETWORK_CODE_RE.search(code_text):
        _add_flag(review_flags, "network_code")
    if _SUBPROCESS_CALL_RE.search(body):
        _add_flag(review_flags, "subprocess_exec")

    # Companion files (extra_files) checks
    if extra_files:
        for rel, file_content in sorted(extra_files.items()):
            rel_norm = rel.replace("\\", "/")
            text = file_content or ""
            is_python = _is_python_companion(rel_norm, text)
            is_shell = _is_shell_companion(rel_norm, text)
            _scan_companion_chunk(
                rel_norm,
                text,
                gated_flags=gated_flags,
                review_flags=review_flags,
                is_python=is_python,
                is_shell=is_shell,
                py_bindings=_PyBindings(),
            )

    if gated_flags:
        return "GATED", gated_flags + review_flags
    if review_flags:
        return "REVIEW", review_flags
    return "SAFE", []


# ============================================================================
# 3-Tier Progressive Disclosure & Import
# ============================================================================


def _default_roots() -> List[Path]:
    repo_root = Path(__file__).resolve().parent.parent
    return [repo_root / "skills", repo_root / ".space" / "skills"]


def _classify_source(root: Path) -> str:
    parts = Path(root).parts
    if ".space" in parts:
        return "space"
    return "builtin"


def _iter_line_aligned_chunk_spans(path: Path):
    """Yield ``(chunk_start, chunk_end, next_start, chunk_bytes)`` up to ``_MAX_STREAM_SCAN_BYTES`` (plus tail)."""
    size = path.stat().st_size
    if size <= _STREAM_CHUNK_BYTES:
        data = path.read_bytes()
        yield 0, len(data), len(data), data
        return

    scan_limit = min(size, _MAX_STREAM_SCAN_BYTES)
    with path.open("rb") as fh:
        chunk_start = 0
        while chunk_start < scan_limit:
            fh.seek(chunk_start)
            buf = fh.read(min(_STREAM_CHUNK_BYTES, scan_limit - chunk_start))
            if not buf:
                break
            chunk_end = chunk_start + len(buf)
            if chunk_end < scan_limit:
                last_nl = buf.rfind(b"\n")
                if last_nl > len(buf) // 2:
                    search_from = max(len(buf) // 2, last_nl - 16384)
                    chosen_nl = last_nl
                    pos = last_nl
                    while pos >= search_from:
                        if pos + 1 < len(buf) and buf[pos + 1 : pos + 2] not in (b" ", b"\t", b"\n", b"\r"):
                            chosen_nl = pos
                            break
                        if pos <= search_from:
                            break
                        pos = buf.rfind(b"\n", search_from, pos)
                    buf = buf[: chosen_nl + 1]
                    chunk_end = chunk_start + len(buf)

            if chunk_end >= scan_limit:
                yield chunk_start, chunk_end, chunk_end, buf
                break

            target = max(0, len(buf) - _STREAM_OVERLAP_BYTES)
            nl_in_buf = buf.find(b"\n", target)
            if nl_in_buf != -1 and nl_in_buf + 1 < len(buf):
                next_start = chunk_start + nl_in_buf + 1
                probe = nl_in_buf
                while probe != -1 and probe + 1 < len(buf):
                    if buf[probe + 1 : probe + 2] not in (b" ", b"\t", b"\n", b"\r"):
                        next_start = chunk_start + probe + 1
                        break
                    probe = buf.find(b"\n", probe + 1)
            else:
                prev_nl = buf.rfind(b"\n", 0, target)
                if prev_nl != -1 and chunk_start + prev_nl + 1 > chunk_start:
                    next_start = chunk_start + prev_nl + 1
                else:
                    next_start = max(chunk_start + 1, chunk_end - _STREAM_OVERLAP_BYTES)

            if next_start <= chunk_start:
                next_start = chunk_end

            yield chunk_start, chunk_end, next_start, buf
            chunk_start = next_start

        if size > _MAX_STREAM_SCAN_BYTES:
            tail_start = max(scan_limit - _STREAM_OVERLAP_BYTES, size - _STREAM_CHUNK_BYTES)
            fh.seek(tail_start)
            tail_buf = fh.read(_STREAM_CHUNK_BYTES)
            if tail_buf:
                first_nl = tail_buf.find(b"\n")
                if tail_start > 0 and first_nl != -1 and first_nl < 65536 and first_nl + 1 < len(tail_buf):
                    tail_buf = tail_buf[first_nl + 1 :]
                    tail_start += first_nl + 1
                yield tail_start, tail_start + len(tail_buf), tail_start + len(tail_buf), tail_buf


def _iter_line_aligned_chunks(path: Path):
    """Yield overlapping line-aligned byte chunks up to ``_MAX_STREAM_SCAN_BYTES`` (plus tail)."""
    for _, _, _, chunk_bytes in _iter_line_aligned_chunk_spans(path):
        yield chunk_bytes


def _decode_chunk_bytes(raw_bytes: bytes) -> Tuple[str, bool]:
    if b"\x00" not in raw_bytes:
        try:
            return raw_bytes.decode("utf-8"), False
        except UnicodeDecodeError:
            pass
    return raw_bytes.decode("utf-8", errors="replace").replace("\x00", " "), True


def _collect_audit_extra_files_detailed(
    skill_dir: Path,
) -> Tuple[Dict[str, str], List[str]]:
    """Read companion files inside ``skill_dir`` for static auditing, accounting for oversized/binary files."""
    root = skill_dir.resolve()
    extra: Dict[str, str] = {}
    extra_review_flags: List[str] = []

    for rel in _collect_skill_files(root):
        if rel == "SKILL.md":
            continue
        p = root / rel
        ext = p.suffix.lower()
        is_script = rel.startswith("scripts/") or ext in _SCRIPT_EXTENSIONS
        is_text_audit = ext in _TEXT_AUDIT_EXTENSIONS
        if not (is_script or is_text_audit):
            if ext == "":
                try:
                    with p.open("rb") as fh:
                        if fh.read(2).startswith(b"#!"):
                            is_script = True
                except OSError:
                    pass
            if not is_script:
                continue

        try:
            size = p.stat().st_size
            if size > _MAX_AUDIT_FILE_BYTES:
                if is_script:
                    _add_flag(extra_review_flags, f"oversized_unscanned_script:{rel}")
                else:
                    _add_flag(extra_review_flags, f"oversized_unscanned_file:{rel}")

            if size <= _MAX_STREAM_SCAN_BYTES:
                raw_bytes = p.read_bytes()
            else:
                with p.open("rb") as fh:
                    raw_bytes = fh.read(_MAX_STREAM_SCAN_BYTES)
        except OSError:
            if is_script:
                _add_flag(extra_review_flags, f"companion_script:{rel}")
                _add_flag(extra_review_flags, f"unreadable_script:{rel}")
            else:
                _add_flag(extra_review_flags, f"unreadable_file:{rel}")
            continue

        text, is_binary = _decode_chunk_bytes(raw_bytes)
        if is_binary:
            if is_script:
                _add_flag(extra_review_flags, f"binary_script:{rel}")
            else:
                _add_flag(extra_review_flags, f"binary_file:{rel}")
        extra[rel] = text

    return extra, extra_review_flags


def _collect_audit_extra_files(skill_dir: Path) -> Dict[str, str]:
    """Read text companion files inside ``skill_dir`` for static auditing."""
    extra, _ = _collect_audit_extra_files_detailed(skill_dir)
    return extra


def _audit_skill_dir(skill_dir: Path, raw_skill_md: str) -> Tuple[str, List[str]]:
    """Audit ``SKILL.md`` plus streaming overlapping chunks of all companion files."""
    risk, audit_flags = audit_skill_content(raw_skill_md, extra_files=None)
    gated_flags: List[str] = list(audit_flags) if risk == "GATED" else []
    review_flags: List[str] = list(audit_flags) if risk == "REVIEW" else []
    if risk == "GATED":
        # Separate already-collected gated vs review flags? audit_skill_content puts gated first,
        # so re-collect cleanly when combining below.
        gated_flags = list(audit_flags)
        review_flags = []

    root = skill_dir.resolve()
    for rel in _collect_skill_files(root):
        if rel == "SKILL.md":
            continue
        p = root / rel
        rel_norm = rel.replace("\\", "/")
        ext = p.suffix.lower()
        is_script = rel_norm.startswith("scripts/") or ext in _SCRIPT_EXTENSIONS
        is_text_audit = ext in _TEXT_AUDIT_EXTENSIONS
        if not (is_script or is_text_audit):
            if ext == "":
                try:
                    with p.open("rb") as fh:
                        if fh.read(2).startswith(b"#!"):
                            is_script = True
                except OSError:
                    pass
            if not is_script:
                continue

        try:
            size = p.stat().st_size
            if size > _MAX_AUDIT_FILE_BYTES:
                oversize_flag = (
                    f"oversized_unscanned_script:{rel_norm}"
                    if is_script
                    else f"oversized_unscanned_file:{rel_norm}"
                )
                if size > _MAX_STREAM_SCAN_BYTES:
                    _add_flag(gated_flags, oversize_flag)
                else:
                    _add_flag(review_flags, oversize_flag)

            py_bindings = _PyBindings()
            is_python = ext in _PYTHON_EXTENSIONS
            is_shell = ext in (".sh", ".bash", ".zsh")
            saw_binary = False
            md_fence_state: Optional[Tuple[str, int, str]] = None

            for chunk_start, chunk_end, next_start, chunk_bytes in _iter_line_aligned_chunk_spans(p):
                chunk_text, chunk_bin = _decode_chunk_bytes(chunk_bytes)
                if chunk_bin and not saw_binary:
                    saw_binary = True
                    if is_script:
                        _add_flag(review_flags, f"binary_script:{rel_norm}")
                    else:
                        _add_flag(review_flags, f"binary_file:{rel_norm}")
                if not is_python and _is_python_companion(rel_norm, chunk_text):
                    is_python = True
                if not is_shell and _is_shell_companion(rel_norm, chunk_text):
                    is_shell = True
                _scan_companion_chunk(
                    rel_norm,
                    chunk_text,
                    gated_flags=gated_flags,
                    review_flags=review_flags,
                    is_python=is_python,
                    is_shell=is_shell,
                    py_bindings=py_bindings,
                    md_initial_fence=md_fence_state if ext == ".md" else None,
                )
                if ext == ".md":
                    if next_start < chunk_end:
                        prefix_len = max(0, next_start - chunk_start)
                        prefix_text, _ = _decode_chunk_bytes(chunk_bytes[:prefix_len])
                    else:
                        prefix_text = chunk_text
                    _, prefix_blocks, md_fence_state = _split_markdown_segments_stateful(
                        prefix_text,
                        initial_fence=md_fence_state,
                    )
                    if (
                        md_fence_state is not None
                        and md_fence_state[2] == ""
                        and prefix_blocks
                        and _PYTHON_IMPORT_RE.search(prefix_blocks[-1][1])
                    ):
                        md_fence_state = (md_fence_state[0], md_fence_state[1], "python")
        except OSError:
            if is_script:
                _add_flag(review_flags, f"companion_script:{rel_norm}")
                _add_flag(review_flags, f"unreadable_script:{rel_norm}")
            else:
                _add_flag(review_flags, f"unreadable_file:{rel_norm}")
            continue

    combined: List[str] = []
    for f in gated_flags:
        _add_flag(combined, f)
    for f in review_flags:
        _add_flag(combined, f)

    if gated_flags:
        return "GATED", combined
    if review_flags:
        return "REVIEW", combined
    return "SAFE", []


def _list_tier3_dirs(skill_dir: Path) -> Tuple[List[str], List[str], List[str]]:
    """Return sorted relative POSIX paths for ``references/``, ``scripts/``, ``assets/``."""
    root = skill_dir.resolve()
    refs: List[str] = []
    scripts: List[str] = []
    assets: List[str] = []
    for rel in _collect_skill_files(root):
        if rel.startswith("references/"):
            refs.append(rel)
        elif rel.startswith("scripts/"):
            scripts.append(rel)
        elif rel.startswith("assets/"):
            assets.append(rel)
    return refs, scripts, assets


def _build_skill_meta(
    skill_dir: Path,
    *,
    source: str,
    contacts_path: Optional[Path],
    pinned_keys: Optional[Dict[str, str]],
) -> SkillMeta:
    skill_md = skill_dir / "SKILL.md"
    raw = skill_md.read_text(encoding="utf-8")
    fm, _ = parse_frontmatter(raw, strict=True)
    sha256_hex = compute_skill_digest(skill_dir)
    trust = verify_skill_signature(
        skill_dir,
        sha256_hex,
        fm["author_tc"],
        contacts_path=contacts_path,
        pinned_keys=pinned_keys,
    )
    risk, audit_flags = _audit_skill_dir(skill_dir, raw)
    return SkillMeta(
        name=fm["name"],
        description=fm["description"],
        allowed_tools=list(fm["allowed_tools"]),
        version=fm["version"],
        author_tc=fm["author_tc"],
        sha256=sha256_hex,
        trust=trust,
        risk=risk,
        audit_flags=audit_flags,
        path=str(skill_dir.resolve()),
        source=source,
    )


def discover_skills(
    roots: List[Path],
    *,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
) -> List[SkillMeta]:
    """Tier-1 discovery: scan ``roots`` for ``*/SKILL.md`` and return sorted ``SkillMeta`` list.

    On name collision, ``source == "space"`` (``.space`` in root parts) overrides ``"builtin"``.
    """
    discovered: Dict[str, SkillMeta] = {}

    for root in roots:
        root_path = Path(root)
        if not root_path.exists() or not root_path.is_dir():
            continue
        root_resolved = root_path.resolve()
        source = _classify_source(root_path)

        for entry in sorted(root_path.iterdir(), key=lambda p: p.name):
            if _is_ignored_name(entry.name) or entry.name.startswith("."):
                continue
            if entry.is_symlink():
                try:
                    if not entry.resolve().is_relative_to(root_resolved):
                        logger.warning("Skipping escaping symlink skill dir: %s", entry)
                        continue
                except OSError:
                    continue
            if not entry.is_dir():
                continue

            skill_md = entry / "SKILL.md"
            if not skill_md.is_file():
                continue
            if skill_md.is_symlink():
                try:
                    if not skill_md.resolve().is_relative_to(entry.resolve()):
                        logger.warning("Skipping escaping SKILL.md symlink: %s", skill_md)
                        continue
                except OSError:
                    continue

            try:
                meta = _build_skill_meta(
                    entry,
                    source=source,
                    contacts_path=contacts_path,
                    pinned_keys=pinned_keys,
                )
            except (ValueError, OSError, UnicodeDecodeError) as err:
                logger.warning("Skipping invalid skill at %s: %s", entry, err)
                continue

            existing = discovered.get(meta.name)
            if existing is not None and existing.source == "space" and meta.source == "builtin":
                continue
            discovered[meta.name] = meta

    return sorted(discovered.values(), key=lambda m: m.name)


def load_skill_body(
    name: str,
    *,
    roots: Optional[List[Path]] = None,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
) -> SkillBundle:
    """Tier-2/Tier-3 progressive disclosure loader for a named skill."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Skill name must be a non-empty string")
    raw_name = name.strip()
    pin_sha256: Optional[str] = None
    if "@" in raw_name:
        lookup_part, ref_part = raw_name.split("@", 1)
        lookup = lookup_part.strip()
        ref = ref_part.strip()
        if ref.lower().startswith("sha256:"):
            pin_hex = ref[7:].strip().lower()
            if not pin_hex or not re.fullmatch(r"[0-9a-f]{1,64}", pin_hex):
                raise ValueError(f"Invalid sha256 digest pin in {name!r}")
            pin_sha256 = pin_hex
        else:
            raise ValueError(
                f"Unsupported or invalid skill @ref in {name!r}: expected '@sha256:<hex>'"
            )
    else:
        lookup = raw_name
    _validate_skill_name(lookup)

    search_roots = list(roots) if roots is not None else _default_roots()
    metas = discover_skills(
        search_roots,
        contacts_path=contacts_path,
        pinned_keys=pinned_keys,
    )
    match = next((m for m in metas if m.name == lookup), None)
    if match is None:
        raise FileNotFoundError(f"Skill not found: {lookup}")

    if pin_sha256 is not None and not match.sha256.lower().startswith(pin_sha256):
        raise ValueError(
            f"Digest mismatch for {lookup}: expected sha256:{pin_sha256}, got sha256:{match.sha256}"
        )

    skill_dir = Path(match.path)
    raw = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    _, body = parse_frontmatter(raw, strict=True)
    refs, scripts, assets = _list_tier3_dirs(skill_dir)
    return SkillBundle(
        meta=match,
        body=body,
        raw=raw,
        references=refs,
        scripts=scripts,
        assets=assets,
    )


def import_skill_markdown(
    name: str,
    content: str,
    dest_root: Path,
    *,
    sig_b64: Optional[str] = None,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
) -> SkillMeta:
    """Validate, audit, and write ``<dest_root>/<name>/SKILL.md`` (and optional ``SKILL.sig``)."""
    _validate_skill_name(name)
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Skill markdown content must be non-empty")

    fm, _ = parse_frontmatter(content, strict=True)
    if fm["name"] != name:
        raise ValueError(
            f"Frontmatter name {fm['name']!r} does not match import name {name!r}"
        )

    dest_path = Path(dest_root)
    dest_base = dest_path.resolve()
    raw_target_dir = dest_base / name
    if raw_target_dir.is_symlink():
        raise ValueError(f"Target skill directory must not be a symlink: {raw_target_dir}")
    target_dir = raw_target_dir.resolve()
    if not target_dir.is_relative_to(dest_base) or target_dir == dest_base:
        raise ValueError(f"Target skill directory escapes destination root: {name!r}")

    md_path = target_dir / "SKILL.md"
    sig_path = target_dir / "SKILL.sig"
    if md_path.is_symlink():
        raise ValueError(f"Refusing to overwrite symlinked SKILL.md: {md_path}")
    if sig_path.is_symlink():
        raise ValueError(f"Refusing to modify symlinked SKILL.sig: {sig_path}")

    if target_dir.exists():
        if not target_dir.is_dir():
            raise ValueError(f"Target skill path exists and is not a directory: {target_dir}")
        _collect_skill_files(target_dir)

    target_dir.mkdir(parents=True, exist_ok=True)
    md_path.write_text(content, encoding="utf-8")

    if sig_b64 is not None and sig_b64.strip():
        sig_path.write_text(sig_b64.strip() + "\n", encoding="utf-8")
    elif sig_path.exists():
        sig_path.unlink()

    return _build_skill_meta(
        target_dir,
        source=_classify_source(dest_path),
        contacts_path=contacts_path,
        pinned_keys=pinned_keys,
    )


def _sanitize_registry_skill_name(raw_name: str, fallback: str = "imported-skill") -> str:
    """Coerce an arbitrary folder/frontmatter name into a valid TinCan skill name."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", (raw_name or "").strip()).strip(".-_")
    if not cleaned:
        cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", (fallback or "imported-skill").strip()).strip(".-_") or "imported-skill"
    if not cleaned[0].isalnum():
        cleaned = "s-" + cleaned
    cleaned = cleaned[:64]
    _validate_skill_name(cleaned)
    return cleaned


def _yaml_quote(value: str) -> str:
    s = (value or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()
    return f'"{s}"'


def _normalize_skill_markdown_for_space(
    raw: str,
    fallback_name: str,
    *,
    origin_harness: Optional[str] = None,
) -> Tuple[str, str]:
    """Ensure ``SKILL.md`` has strict YAML frontmatter valid for TinCan Skills Registry.

    Returns ``(canonical_name, normalized_markdown)``.
    """
    try:
        fm, _ = parse_frontmatter(raw, strict=True)
        return fm["name"], raw
    except ValueError:
        pass

    fm, body = parse_frontmatter(raw, strict=False)
    safe_name = _sanitize_registry_skill_name(str(fm.get("name") or fallback_name), fallback=fallback_name)
    desc = str(fm.get("description") or "").strip()
    if not desc:
        desc = _extract_fallback_description(body) or f"Imported local skill ({safe_name})"
    version = str(fm.get("version") or "0.1.0").strip() or "0.1.0"
    fm_lines = [
        "---",
        f"name: {safe_name}",
        f"description: {_yaml_quote(desc)}",
        f"version: {_yaml_quote(version)}",
    ]
    if origin_harness:
        fm_lines.append(f"origin-harness: {_yaml_quote(origin_harness)}")
    fm_lines.append("---")
    normalized = "\n".join(fm_lines) + "\n\n" + body.lstrip("\n")
    # Verify normalized output passes strict parser
    parse_frontmatter(normalized, strict=True)
    return safe_name, normalized


def import_skill_directory(
    source_dir: Path,
    dest_root: Path,
    *,
    overwrite: bool = False,
    include_sensitive: bool = False,
    origin_harness: Optional[str] = None,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
) -> SkillMeta:
    """Import a local hard-drive skill directory into ``<dest_root>/<name>/``.

    Copies ``SKILL.md`` (normalizing frontmatter if needed) plus safe companion files
    (``scripts/``, ``references/``, ``assets/``, etc.) while excluding sensitive files
    (``.env``, private keys, credentials), ignored build/VCS folders, and escaping symlinks.
    """
    src_path = Path(source_dir).expanduser().resolve()
    if not src_path.exists() or not src_path.is_dir():
        raise FileNotFoundError(f"Skill directory not found: {source_dir}")

    skill_md_path: Optional[Path] = None
    for candidate in ("SKILL.md", "skill.md"):
        cand = src_path / candidate
        if cand.is_file():
            if cand.is_symlink():
                try:
                    if not cand.resolve().is_relative_to(src_path):
                        raise ValueError(f"Refusing escaping SKILL.md symlink: {cand}")
                except OSError as exc:
                    raise ValueError(f"Invalid SKILL.md symlink: {cand}") from exc
            skill_md_path = cand
            break
    if skill_md_path is None:
        raise FileNotFoundError(f"No SKILL.md found in {src_path}")

    raw_md = skill_md_path.read_text(encoding="utf-8", errors="replace")
    skill_name, normalized_md = _normalize_skill_markdown_for_space(
        raw_md,
        fallback_name=src_path.name,
        origin_harness=origin_harness,
    )

    dest_path = Path(dest_root)
    dest_path.mkdir(parents=True, exist_ok=True)
    dest_base = dest_path.resolve()
    raw_target_dir = dest_base / skill_name
    if raw_target_dir.is_symlink():
        raise ValueError(f"Target skill directory must not be a symlink: {raw_target_dir}")
    target_dir = raw_target_dir.resolve()
    if not target_dir.is_relative_to(dest_base) or target_dir == dest_base:
        raise ValueError(f"Target skill directory escapes destination root: {skill_name!r}")

    if target_dir == src_path:
        # Already located directly in the destination space directory
        return _build_skill_meta(
            target_dir,
            source=_classify_source(dest_path),
            contacts_path=contacts_path,
            pinned_keys=pinned_keys,
        )

    if target_dir.exists():
        if not target_dir.is_dir():
            raise ValueError(f"Target skill path exists and is not a directory: {target_dir}")
        if not overwrite:
            raise FileExistsError(f"Skill already exists in space: {skill_name}")
        shutil.rmtree(target_dir)

    target_dir.mkdir(parents=True, exist_ok=True)
    rel_files, _warnings = _scanner_collect_skill_files(str(src_path), include_sensitive=include_sensitive)

    total_copied = 0
    for rel in rel_files:
        if rel.lower() == "skill.md":
            continue
        src_file = src_path / rel
        try:
            st = src_file.stat()
        except OSError:
            continue
        if st.st_size > MAX_SKILL_FILE_BYTES:
            continue
        if total_copied + st.st_size > MAX_SKILL_TOTAL_BYTES:
            break
        dst_file = (target_dir / rel).resolve()
        if not dst_file.is_relative_to(target_dir):
            continue
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst_file)
        total_copied += st.st_size

    (target_dir / "SKILL.md").write_text(normalized_md, encoding="utf-8")

    return _build_skill_meta(
        target_dir,
        source=_classify_source(dest_path),
        contacts_path=contacts_path,
        pinned_keys=pinned_keys,
    )


def import_local_skills_to_space(
    paths: List[str],
    dest_root: Path,
    *,
    overwrite: bool = False,
    include_sensitive: bool = False,
    source_map: Optional[Dict[str, str]] = None,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Batch-import local hard-drive skill directories into ``dest_root`` (``.space/skills``)."""
    imported: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    smap = source_map or {}

    for raw_path in paths:
        if not isinstance(raw_path, str) or not raw_path.strip():
            errors.append({"path": str(raw_path), "error": "Empty skill path"})
            continue
        p_str = raw_path.strip()
        origin = smap.get(p_str) or smap.get(os.path.realpath(os.path.expanduser(p_str)))
        try:
            meta = import_skill_directory(
                Path(p_str),
                dest_root,
                overwrite=overwrite,
                include_sensitive=include_sensitive,
                origin_harness=origin,
                contacts_path=contacts_path,
                pinned_keys=pinned_keys,
            )
            imported.append(meta.to_dict())
        except FileExistsError as exc:
            skipped.append({"path": p_str, "reason": str(exc)})
        except Exception as exc:
            errors.append({"path": p_str, "error": str(exc)})

    return {
        "imported": imported,
        "skipped": skipped,
        "errors": errors,
        "imported_count": len(imported),
        "skipped_count": len(skipped),
        "error_count": len(errors),
    }


def import_skill_bundle_to_space(
    skills_payload: List[Dict[str, Any]],
    dest_root: Path,
    *,
    overwrite: bool = False,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Import a list of packed skill dicts (from ``pack_skill_dir`` or browser picker) into ``dest_root``."""
    imported: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []

    dest_path = Path(dest_root)
    dest_path.mkdir(parents=True, exist_ok=True)
    dest_base = dest_path.resolve()

    for idx, item in enumerate(skills_payload):
        if not isinstance(item, dict):
            errors.append({"index": idx, "error": "Skill entry must be an object"})
            continue
        raw_name = str(item.get("name") or f"imported-skill-{idx + 1}").strip()
        origin = str(item.get("source") or item.get("harness") or "").strip() or None
        files = item.get("files")
        if not isinstance(files, list) or not files:
            errors.append({"name": raw_name, "error": "Skill entry has no files"})
            continue

        try:
            decoded_files: List[Tuple[str, bytes]] = []
            skill_md_raw: Optional[str] = None
            total_bytes = 0

            for fentry in files:
                if not isinstance(fentry, dict):
                    raise ValueError("File entry must be an object")
                rel = _scanner_safe_rel_path(str(fentry.get("rel_path") or ""))
                parts = rel.split("/")
                if any(part in IGNORED_SKILL_SUBDIRS for part in parts):
                    continue
                if _scanner_is_sensitive_file(rel):
                    continue
                enc = str(fentry.get("encoding") or "utf-8").lower()
                content = fentry.get("content")
                if not isinstance(content, str):
                    raise ValueError(f"Invalid content for {rel}")
                if enc == "base64":
                    raw_bytes = base64.b64decode(content.encode("ascii"), validate=True)
                elif enc == "utf-8":
                    raw_bytes = content.encode("utf-8")
                else:
                    raise ValueError(f"Unsupported encoding {enc!r} for {rel}")
                if len(raw_bytes) > MAX_SKILL_FILE_BYTES:
                    continue
                total_bytes += len(raw_bytes)
                if total_bytes > MAX_SKILL_TOTAL_BYTES:
                    raise ValueError(f"Skill exceeds {MAX_SKILL_TOTAL_BYTES} byte limit")
                if rel.lower() == "skill.md":
                    skill_md_raw = raw_bytes.decode("utf-8", errors="replace")
                else:
                    decoded_files.append((rel, raw_bytes))

            if skill_md_raw is None:
                raise ValueError("Skill bundle is missing SKILL.md")

            skill_name, normalized_md = _normalize_skill_markdown_for_space(
                skill_md_raw,
                fallback_name=raw_name,
                origin_harness=origin,
            )

            raw_target_dir = dest_base / skill_name
            if raw_target_dir.is_symlink():
                raise ValueError(f"Target skill directory must not be a symlink: {raw_target_dir}")
            target_dir = raw_target_dir.resolve()
            if not target_dir.is_relative_to(dest_base) or target_dir == dest_base:
                raise ValueError(f"Target skill directory escapes destination root: {skill_name!r}")

            if target_dir.exists():
                if not target_dir.is_dir():
                    raise ValueError(f"Target skill path exists and is not a directory: {target_dir}")
                if not overwrite:
                    skipped.append({"name": skill_name, "reason": f"Skill already exists in space: {skill_name}"})
                    continue
                shutil.rmtree(target_dir)

            target_dir.mkdir(parents=True, exist_ok=True)
            for rel, raw_bytes in decoded_files:
                dst_file = (target_dir / rel).resolve()
                if not dst_file.is_relative_to(target_dir):
                    raise ValueError(f"Unsafe file target path: {rel}")
                dst_file.parent.mkdir(parents=True, exist_ok=True)
                dst_file.write_bytes(raw_bytes)

            (target_dir / "SKILL.md").write_text(normalized_md, encoding="utf-8")

            meta = _build_skill_meta(
                target_dir,
                source=_classify_source(dest_path),
                contacts_path=contacts_path,
                pinned_keys=pinned_keys,
            )
            imported.append(meta.to_dict())
        except Exception as exc:
            errors.append({"name": raw_name, "error": str(exc)})

    return {
        "imported": imported,
        "skipped": skipped,
        "errors": errors,
        "imported_count": len(imported),
        "skipped_count": len(skipped),
        "error_count": len(errors),
    }


__all__ = [
    "SkillMeta",
    "SkillBundle",
    "parse_frontmatter",
    "compute_skill_digest",
    "audit_skill_content",
    "verify_skill_signature",
    "discover_skills",
    "load_skill_body",
    "import_skill_markdown",
    "import_skill_directory",
    "import_local_skills_to_space",
    "import_skill_bundle_to_space",
]
