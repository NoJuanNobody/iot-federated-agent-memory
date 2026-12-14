"""Tests for full multi-provider harness model catalogs (`harness_models.py`)."""

from __future__ import annotations

import json
import os

from iot_federated_agent_memory.agent_space import prepare_harness_sandbox_env
from iot_federated_agent_memory.harness_models import (
    format_openai_models_list,
    resolve_anthropic_upstream,
    resolve_upstream_target,
)


class _StubRouter:
    def get_available_models(self):
        return [
            {"id": "anthropic/claude-sonnet-4", "name": "Claude Sonnet 4", "context_length": 200000, "gateway": "openrouter"},
            {"id": "google/gemini-2.5-pro", "name": "Gemini 2.5 Pro", "context_length": 1048576, "gateway": "openrouter"},
            {"id": "deepseek/deepseek-r1", "name": "DeepSeek R1", "context_length": 128000, "gateway": "openrouter"},
            {"id": "x-ai/grok-4", "name": "Grok 4", "context_length": 256000, "gateway": "openrouter"},
        ]

    def get_nanogpt_models(self, include_live_public=True):
        return [
            {"id": "nanogpt/TEE/deepseek-v4.1-flash", "name": "NanoGPT TEE DeepSeek V4.1", "context_length": 1048576, "gateway": "nanogpt"},
            {"id": "nanogpt/TEE/gemma-4-26b-a4b-uncensored", "name": "NanoGPT TEE Gemma 4", "context_length": 65536, "gateway": "nanogpt"},
            {"id": "chatgpt-4o-latest", "name": "NanoGPT ChatGPT-4o", "context_length": 128000, "gateway": "nanogpt"},
        ]

    def get_ollama_models(self):
        return []


def test_prepare_harness_sandbox_writes_all_provider_models_even_when_scrubbed(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret-test")
    monkeypatch.setenv("NANOGPT_API_KEY", "ng-secret-test")

    tmpdir = str(tmp_path / "space")
    cache_dir = str(tmp_path / "cache")
    os.makedirs(tmpdir, exist_ok=True)
    os.makedirs(cache_dir, exist_ok=True)

    env = prepare_harness_sandbox_env(
        tmpdir,
        cache_dir,
        extra_env={"TINCAN_LOCAL_URL": "http://127.0.0.1:8765"},
        scrub_secrets=True,
        ai_router=_StubRouter(),
    )

    # Secrets must remain scrubbed from PTY env
    assert "OPENROUTER_API_KEY" not in env
    assert "NANOGPT_API_KEY" not in env
    assert env["OPENAI_BASE_URL"] == "http://127.0.0.1:8765/api/harness/v1"
    assert env["OPENAI_API_KEY"] == "tincan-sandbox-proxy"

    # OpenCode config must exist and expose ALL models from BOTH OpenRouter & NanoGPT
    opencode_path = os.path.join(env["HOME"], ".config", "opencode", "opencode.json")
    assert os.path.isfile(opencode_path)
    cfg = json.loads(open(opencode_path, encoding="utf-8").read())
    assert "openrouter" in cfg["provider"]
    assert "nanogpt" in cfg["provider"]
    assert set(cfg["provider"]["openrouter"]["models"].keys()) == {
        "anthropic/claude-sonnet-4",
        "google/gemini-2.5-pro",
        "deepseek/deepseek-r1",
        "x-ai/grok-4",
    }
    assert set(cfg["provider"]["nanogpt"]["models"].keys()) == {
        "TEE/deepseek-v4.1-flash",
        "TEE/gemma-4-26b-a4b-uncensored",
        "chatgpt-4o-latest",
    }
    assert cfg["provider"]["openrouter"]["options"]["baseURL"] == "http://127.0.0.1:8765/api/harness/openrouter/v1"
    assert cfg["provider"]["nanogpt"]["options"]["baseURL"] == "http://127.0.0.1:8765/api/harness/nanogpt/v1"

    # Codex config must wire both providers with wire_api = "responses" (Codex v0.100+)
    codex_toml = open(os.path.join(env["CODEX_HOME"], "config.toml"), encoding="utf-8").read()
    assert "[model_providers.nanogpt]" in codex_toml
    assert "[model_providers.openrouter]" in codex_toml
    assert 'wire_api = "responses"' in codex_toml
    assert 'wire_api = "chat"' not in codex_toml

    # DSX ~/.dsx/.env must point to zero-secret loopback proxy so DSX starts cleanly
    dsx_env = open(os.path.join(env["HOME"], ".dsx", ".env"), encoding="utf-8").read()
    assert "OPENROUTER_API_KEY=tincan-sandbox-proxy" in dsx_env
    assert "OPENROUTER_BASE_URL=http://127.0.0.1:8765/api/harness/v1" in dsx_env

    # Combined catalog JSON must exist for shell/agent discovery
    catalog_path = env["TINCAN_MODELS_CATALOG_FILE"]
    assert os.path.isfile(catalog_path)
    cat = json.loads(open(catalog_path, encoding="utf-8").read())
    assert cat["counts"]["openrouter"] == 4
    assert cat["counts"]["nanogpt"] == 3

    # Claude Code onboarding & trust files must be pre-seeded so setup wizard is skipped
    claude_json_path = os.path.join(env["HOME"], ".claude.json")
    claude_settings_path = os.path.join(env["HOME"], ".claude", "settings.json")
    assert os.path.isfile(claude_json_path)
    assert os.path.isfile(claude_settings_path)
    cj = json.loads(open(claude_json_path, encoding="utf-8").read())
    assert cj["hasCompletedOnboarding"] is True
    assert cj["theme"] == "dark"
    assert cj["projects"][tmpdir]["hasTrustDialogAccepted"] is True
    assert env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"] == "1"
    assert env["DISABLE_AUTOUPDATER"] == "1"
    assert env["ANTHROPIC_BASE_URL"] == "http://127.0.0.1:8765/api/harness/anthropic"
    assert env["ANTHROPIC_AUTH_TOKEN"] == "tincan-sandbox-proxy"

    cs = json.loads(open(claude_settings_path, encoding="utf-8").read())
    assert "availableModels" not in cs  # must not restrict /model <id> or --model
    assert cs["env"]["ANTHROPIC_BASE_URL"] == "http://127.0.0.1:8765/api/harness/anthropic"
    assert cs["env"]["ANTHROPIC_DEFAULT_SONNET_MODEL"] == "nanogpt/TEE/deepseek-v4.1-flash"


def test_openai_models_list_and_upstream_resolution(monkeypatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("NANOGPT_API_KEY", "ng-test")

    all_list = format_openai_models_list(ai_router=_StubRouter())
    assert all_list["object"] == "list"
    ids = {m["id"] for m in all_list["data"]}
    assert "openrouter/x-ai/grok-4" in ids
    assert "nanogpt/TEE/deepseek-v4.1-flash" in ids

    or_only = format_openai_models_list(ai_router=_StubRouter(), provider="openrouter")
    assert {m["id"] for m in or_only["data"]} == {
        "anthropic/claude-sonnet-4",
        "google/gemini-2.5-pro",
        "deepseek/deepseek-r1",
        "x-ai/grok-4",
    }

    u1, k1, m1 = resolve_upstream_target("nanogpt", "nanogpt/TEE/deepseek-v4.1-flash")
    assert u1 == "https://nano-gpt.com/api/v1/chat/completions"
    assert k1 == "ng-test"
    assert m1 == "TEE/deepseek-v4.1-flash"

    u2, k2, m2 = resolve_upstream_target("openrouter", "openrouter/x-ai/grok-4")
    assert u2 == "https://openrouter.ai/api/v1/chat/completions"
    assert k2 == "sk-or-test"
    assert m2 == "x-ai/grok-4"

    au1, ak1, am1 = resolve_anthropic_upstream("nanogpt/TEE/deepseek-v4.1-flash")
    assert au1 == "https://nano-gpt.com/api/v1/messages"
    assert ak1 == "ng-test"
    assert am1 == "TEE/deepseek-v4.1-flash"

    au2, ak2, am2 = resolve_anthropic_upstream("openrouter/google/gemini-2.5-pro")
    assert au2 == "https://openrouter.ai/api/v1/messages"
    assert ak2 == "sk-or-test"
    assert am2 == "google/gemini-2.5-pro"
