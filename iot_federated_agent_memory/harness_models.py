"""Full Multi-Provider Model Catalog & Zero-Secret Local Proxy for TinCan Harnesses.

Ensures every coding harness launched inside TinCan's sandbox (OpenCode, Codex,
Claude Code, Goose, DSX, Aider, Bash) sees **all** available models from our
configured providers (OpenRouter, NanoGPT, Ollama) — even when raw API keys are
scrubbed from the PTY environment (`scrub_secrets=True`).
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple


NANOGPT_API_BASE = "https://nano-gpt.com/api/v1"
OPENROUTER_API_BASE = "https://openrouter.ai/api/v1"

# Resilient fallback seeds if a test or offline host has no live ai_router catalog yet.
_FALLBACK_OPENROUTER_MODELS: List[Dict[str, Any]] = [
    {"id": "anthropic/claude-sonnet-4", "name": "Claude Sonnet 4", "context_length": 200000, "gateway": "openrouter"},
    {"id": "anthropic/claude-3.7-sonnet", "name": "Claude 3.7 Sonnet", "context_length": 200000, "gateway": "openrouter"},
    {"id": "openai/gpt-4o", "name": "GPT-4o", "context_length": 128000, "gateway": "openrouter"},
    {"id": "openai/gpt-4o-mini", "name": "GPT-4o Mini", "context_length": 128000, "gateway": "openrouter"},
    {"id": "google/gemini-2.5-pro", "name": "Gemini 2.5 Pro", "context_length": 1048576, "gateway": "openrouter"},
    {"id": "google/gemini-2.5-flash", "name": "Gemini 2.5 Flash", "context_length": 1048576, "gateway": "openrouter"},
    {"id": "deepseek/deepseek-r1", "name": "DeepSeek R1", "context_length": 128000, "gateway": "openrouter"},
    {"id": "deepseek/deepseek-chat-v3-0324", "name": "DeepSeek V3", "context_length": 128000, "gateway": "openrouter"},
]

_FALLBACK_NANOGPT_MODELS: List[Dict[str, Any]] = [
    {"id": "TEE/deepseek-v4.1-flash", "name": "NanoGPT TEE DeepSeek V4.1 Flash", "context_length": 1048576, "gateway": "nanogpt"},
    {"id": "TEE/gemma-4-26b-a4b-uncensored", "name": "NanoGPT TEE Gemma 4 26B Uncensored", "context_length": 65536, "gateway": "nanogpt"},
    {"id": "pqhaz/DeepSeek-V4.1-Flash-1017-heretic", "name": "NanoGPT DeepSeek V4.1 Flash Heretic", "context_length": 512000, "gateway": "nanogpt"},
    {"id": "Gemma-4-31B-Gembrain-uncensored-heretic", "name": "NanoGPT Gemma 4 31B Heretic", "context_length": 262144, "gateway": "nanogpt"},
    {"id": "chatgpt-4o-latest", "name": "NanoGPT ChatGPT-4o Latest", "context_length": 128000, "gateway": "nanogpt"},
    {"id": "claude-3-7-sonnet-20250219", "name": "NanoGPT Claude 3.7 Sonnet", "context_length": 200000, "gateway": "nanogpt"},
]


def _clean_model_id(raw_id: str, provider: str) -> str:
    mid = (raw_id or "").strip()
    low = mid.lower()
    if provider == "nanogpt" and low.startswith("nanogpt/"):
        return mid[len("nanogpt/"):]
    if provider == "openrouter" and low.startswith("openrouter/"):
        return mid[len("openrouter/"):]
    return mid


def _normalize_model_entry(m: Dict[str, Any], provider: str) -> Optional[Dict[str, Any]]:
    raw_id = str(m.get("id") or m.get("model") or "").strip()
    if not raw_id:
        return None
    clean_id = _clean_model_id(raw_id, provider)
    if not clean_id:
        return None
    name = str(m.get("name") or clean_id).strip()
    ctx = m.get("context_length") or m.get("context_window") or 128000
    try:
        ctx_int = int(ctx)
    except (TypeError, ValueError):
        ctx_int = 128000
    return {
        "id": clean_id,
        "name": name,
        "context_length": ctx_int,
        "provider": provider,
        "category": str(m.get("category") or ""),
    }


def collect_provider_models(ai_router: Optional[Any] = None) -> Dict[str, List[Dict[str, Any]]]:
    """Collect all available models grouped by provider (`openrouter`, `nanogpt`, `ollama`)."""
    grouped: Dict[str, List[Dict[str, Any]]] = {"openrouter": [], "nanogpt": [], "ollama": []}
    seen: Dict[str, set] = {"openrouter": set(), "nanogpt": set(), "ollama": set()}

    def _add(provider: str, items: Any) -> None:
        if not isinstance(items, list):
            return
        for item in items:
            if not isinstance(item, dict):
                continue
            norm = _normalize_model_entry(item, provider)
            if not norm or norm["id"] in seen[provider]:
                continue
            seen[provider].add(norm["id"])
            grouped[provider].append(norm)

    if ai_router is not None:
        try:
            if hasattr(ai_router, "get_available_models"):
                all_avail = ai_router.get_available_models() or []
                for m in all_avail:
                    if not isinstance(m, dict):
                        continue
                    gw = str(m.get("gateway") or "openrouter").strip().lower()
                    if gw == "nanogpt" or str(m.get("id") or "").lower().startswith("nanogpt/"):
                        _add("nanogpt", [m])
                    elif gw == "ollama":
                        _add("ollama", [m])
                    else:
                        _add("openrouter", [m])
        except Exception:
            pass
        try:
            if hasattr(ai_router, "get_nanogpt_models"):
                _add("nanogpt", ai_router.get_nanogpt_models(include_live_public=True) or [])
        except Exception:
            pass
        try:
            if hasattr(ai_router, "get_ollama_models"):
                _add("ollama", ai_router.get_ollama_models() or [])
        except Exception:
            pass

    # Always ensure curated fallbacks are present if live fetch was unavailable/empty
    if not grouped["openrouter"]:
        _add("openrouter", _FALLBACK_OPENROUTER_MODELS)
    if not grouped["nanogpt"]:
        _add("nanogpt", _FALLBACK_NANOGPT_MODELS)

    return grouped


def build_opencode_config(
    models_by_provider: Dict[str, List[Dict[str, Any]]],
    *,
    local_url: str = "http://127.0.0.1:8765",
    scrub_secrets: bool = False,
) -> Dict[str, Any]:
    """Build a complete `opencode.json` exposing ALL OpenRouter & NanoGPT models."""
    base = (local_url or "http://127.0.0.1:8765").rstrip("/")
    providers: Dict[str, Any] = {}

    or_models = models_by_provider.get("openrouter") or []
    if or_models:
        providers["openrouter"] = {
            "npm": "@ai-sdk/openai-compatible",
            "name": "OpenRouter (TinCan)",
            "options": {
                "baseURL": f"{base}/api/harness/openrouter/v1" if scrub_secrets else OPENROUTER_API_BASE,
                "apiKey": "tincan-sandbox-proxy" if scrub_secrets else "{env:OPENROUTER_API_KEY}",
            },
            "models": {
                m["id"]: {
                    "name": m["name"],
                    "limit": {"context": m["context_length"], "output": min(16384, max(4096, m["context_length"] // 8))},
                }
                for m in or_models
            },
        }

    ng_models = models_by_provider.get("nanogpt") or []
    if ng_models:
        providers["nanogpt"] = {
            "npm": "@ai-sdk/openai-compatible",
            "name": "NanoGPT (TinCan)",
            "options": {
                "baseURL": f"{base}/api/harness/nanogpt/v1" if scrub_secrets else NANOGPT_API_BASE,
                "apiKey": "tincan-sandbox-proxy" if scrub_secrets else "{env:NANOGPT_API_KEY}",
            },
            "models": {
                m["id"]: {
                    "name": m["name"],
                    "limit": {"context": m["context_length"], "output": min(16384, max(4096, m["context_length"] // 8))},
                }
                for m in ng_models
            },
        }

    return {
        "$schema": "https://opencode.ai/config.json",
        "provider": providers,
    }


def build_codex_config_toml(
    *,
    local_url: str = "http://127.0.0.1:8765",
    scrub_secrets: bool = False,
) -> str:
    """Build `$CODEX_HOME/config.toml` wiring both OpenRouter & NanoGPT providers."""
    base = (local_url or "http://127.0.0.1:8765").rstrip("/")
    or_url = f"{base}/api/harness/openrouter/v1" if scrub_secrets else OPENROUTER_API_BASE
    ng_url = f"{base}/api/harness/nanogpt/v1" if scrub_secrets else NANOGPT_API_BASE
    return (
        'model_provider = "nanogpt"\n\n'
        "[model_providers.nanogpt]\n"
        'name = "NanoGPT (TinCan)"\n'
        f'base_url = "{ng_url}"\n'
        'env_key = "OPENAI_API_KEY"\n'
        'wire_api = "responses"\n\n'
        "[model_providers.openrouter]\n"
        'name = "OpenRouter (TinCan)"\n'
        f'base_url = "{or_url}"\n'
        'env_key = "OPENAI_API_KEY"\n'
        'wire_api = "responses"\n'
    )


def build_claude_onboarding_state(
    workspace_dir: str,
    *,
    api_key_hint: str = "",
    models_by_provider: Optional[Dict[str, List[Dict[str, Any]]]] = None,
    local_url: str = "http://127.0.0.1:8765",
    scrub_secrets: bool = False,
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Build `$HOME/.claude.json` and `$HOME/.claude/settings.json` to skip setup & expose all provider models."""
    proj_entry = {
        "allowedTools": [],
        "hasTrustDialogAccepted": True,
        "hasCompletedProjectOnboarding": True,
    }
    projects: Dict[str, Any] = {}
    if workspace_dir:
        projects[workspace_dir] = dict(proj_entry)
        real_ws = os.path.realpath(workspace_dir)
        if real_ws != workspace_dir:
            projects[real_ws] = dict(proj_entry)

    approved_keys: List[str] = []
    hint = (api_key_hint or "").strip()
    if hint:
        approved_keys.append(hint[-20:])
    if scrub_secrets and "tincan-sandbox-proxy" not in approved_keys:
        approved_keys.append("tincan-sandbox-proxy")

    available_models: List[str] = []
    seen_models = set()
    grouped = models_by_provider or {}
    for prov in ("nanogpt", "openrouter"):
        for m in grouped.get(prov) or []:
            mid = str(m.get("id") or "").strip()
            if not mid:
                continue
            qualified = f"{prov}/{mid}"
            if qualified not in seen_models:
                seen_models.add(qualified)
                available_models.append(qualified)

    claude_json: Dict[str, Any] = {
        "hasCompletedOnboarding": True,
        "lastOnboardingVersion": "2.1.0",
        "theme": "dark",
        "bypassPermissionsModeAccepted": True,
        "shiftEnterKeyBindingInstalled": True,
        "customApiKeyResponses": {
            "approved": approved_keys,
            "rejected": [],
        },
        "projects": projects,
    }

    settings_json: Dict[str, Any] = {
        "theme": "dark",
        "permissions": {
            "defaultMode": "acceptEdits",
        },
        "skipDangerousModePermissionPrompt": True,
    }
    if scrub_secrets:
        base = (local_url or "http://127.0.0.1:8765").rstrip("/")
        settings_json["env"] = {
            "ANTHROPIC_BASE_URL": f"{base}/api/harness/anthropic",
            "ANTHROPIC_AUTH_TOKEN": "tincan-sandbox-proxy",
            "ANTHROPIC_API_KEY": "",
            "ANTHROPIC_DEFAULT_OPUS_MODEL": "openrouter/anthropic/claude-opus-4",
            "ANTHROPIC_DEFAULT_SONNET_MODEL": "nanogpt/TEE/deepseek-v4.1-flash",
            "ANTHROPIC_DEFAULT_HAIKU_MODEL": "openrouter/google/gemini-2.5-flash",
        }
    return claude_json, settings_json


def write_harness_model_configs(
    *,
    opencode_cfg_dir: str,
    codex_home: str,
    sandbox_home: Optional[str] = None,
    workspace_dir: Optional[str] = None,
    api_key_hint: str = "",
    tincan_meta_dir: Optional[str] = None,
    ai_router: Optional[Any] = None,
    local_url: str = "http://127.0.0.1:8765",
    scrub_secrets: bool = False,
) -> Dict[str, Any]:
    """Write live provider model configs for OpenCode, Codex, Claude Code (no setup wizard), and `.tincan/models_catalog.json`."""
    models_by_provider = collect_provider_models(ai_router=ai_router)
    os.makedirs(opencode_cfg_dir, exist_ok=True)
    os.makedirs(codex_home, exist_ok=True)

    opencode_cfg = build_opencode_config(
        models_by_provider,
        local_url=local_url,
        scrub_secrets=scrub_secrets,
    )
    opencode_path = os.path.join(opencode_cfg_dir, "opencode.json")
    with open(opencode_path, "w", encoding="utf-8") as ocf:
        json.dump(opencode_cfg, ocf, indent=2)

    codex_path = os.path.join(codex_home, "config.toml")
    with open(codex_path, "w", encoding="utf-8") as cxf:
        cxf.write(build_codex_config_toml(local_url=local_url, scrub_secrets=scrub_secrets))

    claude_json_path = None
    claude_settings_path = None
    if sandbox_home:
        os.makedirs(sandbox_home, exist_ok=True)
        claude_dir = os.path.join(sandbox_home, ".claude")
        os.makedirs(claude_dir, exist_ok=True)
        claude_json, claude_settings = build_claude_onboarding_state(
            workspace_dir or "",
            api_key_hint=api_key_hint,
            models_by_provider=models_by_provider,
            local_url=local_url,
            scrub_secrets=scrub_secrets,
        )
        claude_json_path = os.path.join(sandbox_home, ".claude.json")
        with open(claude_json_path, "w", encoding="utf-8") as cjf:
            json.dump(claude_json, cjf, indent=2)
        claude_settings_path = os.path.join(claude_dir, "settings.json")
        with open(claude_settings_path, "w", encoding="utf-8") as csf:
            json.dump(claude_settings, csf, indent=2)
        if scrub_secrets:
            dsx_dir = os.path.join(sandbox_home, ".dsx")
            os.makedirs(dsx_dir, exist_ok=True)
            dsx_env_path = os.path.join(dsx_dir, ".env")
            base = (local_url or "http://127.0.0.1:8765").rstrip("/")
            with open(dsx_env_path, "w", encoding="utf-8") as dsf:
                dsf.write(
                    "OPENROUTER_API_KEY=tincan-sandbox-proxy\n"
                    f"OPENROUTER_BASE_URL={base}/api/harness/v1\n"
                )

    catalog_path = None
    if tincan_meta_dir:
        os.makedirs(tincan_meta_dir, exist_ok=True)
        catalog_path = os.path.join(tincan_meta_dir, "models_catalog.json")
        with open(catalog_path, "w", encoding="utf-8") as mcf:
            json.dump(
                {
                    "counts": {k: len(v) for k, v in models_by_provider.items()},
                    "providers": models_by_provider,
                },
                mcf,
                indent=2,
            )

    return {
        "opencode_path": opencode_path,
        "codex_path": codex_path,
        "claude_json_path": claude_json_path,
        "claude_settings_path": claude_settings_path,
        "catalog_path": catalog_path,
        "counts": {k: len(v) for k, v in models_by_provider.items()},
    }


def format_openai_models_list(
    ai_router: Optional[Any] = None,
    *,
    provider: Optional[str] = None,
) -> Dict[str, Any]:
    """Return an OpenAI-compatible `GET /v1/models` payload for one or all providers."""
    grouped = collect_provider_models(ai_router=ai_router)
    prov = (provider or "").strip().lower()
    data: List[Dict[str, Any]] = []
    if prov in ("openrouter", "nanogpt", "ollama"):
        for m in grouped.get(prov, []):
            data.append({
                "id": m["id"],
                "object": "model",
                "owned_by": prov,
                "name": m["name"],
                "context_length": m["context_length"],
            })
    else:
        for p in ("nanogpt", "openrouter", "ollama"):
            for m in grouped.get(p, []):
                data.append({
                    "id": f"{p}/{m['id']}",
                    "object": "model",
                    "owned_by": p,
                    "name": m["name"],
                    "context_length": m["context_length"],
                })
    return {"object": "list", "data": data}


def resolve_upstream_target(provider: Optional[str], model_id: str, endpoint: str = "chat/completions") -> Tuple[str, str, str]:
    """Resolve `(upstream_url, api_key, clean_model)` for local harness chat/responses proxy."""
    prov = (provider or "").strip().lower()
    mid = (model_id or "").strip()
    if not prov:
        if mid.lower().startswith("nanogpt/"):
            prov = "nanogpt"
        elif mid.lower().startswith("openrouter/"):
            prov = "openrouter"
        elif os.environ.get("NANOGPT_API_KEY") and (mid.startswith("TEE/") or "heretic" in mid.lower()):
            prov = "nanogpt"
        elif os.environ.get("OPENROUTER_API_KEY"):
            prov = "openrouter"
        else:
            prov = "nanogpt"

    clean_model = _clean_model_id(mid, prov)
    ep = (endpoint or "chat/completions").lstrip("/")
    if prov == "nanogpt":
        return f"{NANOGPT_API_BASE}/{ep}", (os.environ.get("NANOGPT_API_KEY") or "").strip(), clean_model
    return f"{OPENROUTER_API_BASE}/{ep}", (os.environ.get("OPENROUTER_API_KEY") or "").strip(), clean_model


def resolve_anthropic_upstream(model_id: str) -> Tuple[str, str, str]:
    """Resolve `(upstream_messages_url, api_key, clean_model)` for Claude Code's Anthropic Messages API."""
    mid = (model_id or "").strip()
    low = mid.lower()
    if low.startswith("nanogpt/"):
        prov = "nanogpt"
    elif low.startswith("openrouter/"):
        prov = "openrouter"
    elif os.environ.get("NANOGPT_API_KEY") and (mid.startswith("TEE/") or "heretic" in low):
        prov = "nanogpt"
    elif os.environ.get("OPENROUTER_API_KEY"):
        prov = "openrouter"
    else:
        prov = "nanogpt"

    clean_model = _clean_model_id(mid, prov)
    if prov == "nanogpt":
        return f"{NANOGPT_API_BASE}/messages", (os.environ.get("NANOGPT_API_KEY") or "").strip(), clean_model
    return f"{OPENROUTER_API_BASE}/messages", (os.environ.get("OPENROUTER_API_KEY") or "").strip(), clean_model
