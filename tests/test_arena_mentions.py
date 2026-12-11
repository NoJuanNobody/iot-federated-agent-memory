"""Table-driven Python + Node VM parity tests for iot_federated_agent_memory/arena_mentions.py."""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any, Dict, List

import pytest

from iot_federated_agent_memory.ai_gateway import DynamicAIGatewayRouter
from iot_federated_agent_memory.arena_mentions import (
    MAX_ARENA_MODELS,
    MENTION_RE,
    merge_arena_models,
    parse_mentions,
    render_arena_mentions_js,
    resolve_mention,
    resolve_prompt_mentions,
    short_model_name,
)
from iot_federated_agent_memory.workstation_ui import FALLBACK_MODELS


# ---------------------------------------------------------------------------
# Shared test fixtures & Node VM parity runner
# ---------------------------------------------------------------------------

BASE_OPENROUTER: List[Dict[str, Any]] = [
    {
        "id": "anthropic/claude-3.7-sonnet",
        "name": "Anthropic Claude 3.7 Sonnet",
        "provider": "Anthropic",
        "gateway": "openrouter",
        "category": "Advanced Reasoning",
    },
    {
        "id": "anthropic/claude-3.5-sonnet",
        "name": "Anthropic Claude 3.5 Sonnet",
        "provider": "Anthropic",
        "gateway": "openrouter",
        "category": "Coding & Design",
    },
    {
        "id": "google/gemini-2.5-flash",
        "name": "Google Gemini 2.5 Flash",
        "provider": "Google",
        "gateway": "openrouter",
        "category": "Fast Reasoning",
    },
    {
        "id": "deepseek/deepseek-r1",
        "name": "DeepSeek R1",
        "provider": "DeepSeek",
        "gateway": "openrouter",
        "category": "Deep Reasoning",
    },
    {
        "id": "openai/gpt-4o",
        "name": "OpenAI GPT-4o",
        "provider": "OpenAI",
        "gateway": "openrouter",
        "category": "General Purpose",
    },
    {
        "id": "meta-llama/llama-3.3-70b-instruct:free",
        "name": "Llama 3.3 70B Instruct (:free)",
        "provider": "Meta",
        "gateway": "openrouter",
        "category": "Free",
    },
]

BASE_HERETIC: List[Dict[str, Any]] = [
    {
        "id": "nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic",
        "upstream_id": "pqhaz/DeepSeek-V4.1-Flash-1017-heretic",
        "name": "NanoGPT DeepSeek V4.1 Flash Heretic",
        "provider": "NanoGPT",
        "gateway": "nanogpt",
        "category": "Uncensored",
    },
    {
        "id": "nanogpt/Gemma-4-31B-Gembrain-uncensored-heretic",
        "upstream_id": "Gemma-4-31B-Gembrain-uncensored-heretic",
        "name": "NanoGPT Gemma 4 31B Gembrain Heretic",
        "provider": "NanoGPT",
        "gateway": "nanogpt",
        "category": "Uncensored",
    },
]

BASE_TEE: List[Dict[str, Any]] = [
    {
        "id": "nanogpt/TEE/deepseek-v4.1-flash",
        "upstream_id": "TEE/deepseek-v4.1-flash",
        "name": "NanoGPT Private/TEE DeepSeek V4.1 Flash",
        "provider": "NanoGPT",
        "gateway": "nanogpt",
        "category": "Private/TEE",
    },
]

SINGLE_SONNET_MODELS: List[Dict[str, Any]] = [
    {"id": "anthropic/claude-3.7-sonnet", "name": "Claude 3.7 Sonnet"},
    {"id": "deepseek/deepseek-r1", "name": "DeepSeek R1"},
    {"id": "google/gemini-2.5-flash", "name": "Gemini 2.5 Flash"},
    {"id": "openai/gpt-4o", "name": "GPT-4o"},
    {"id": "qwen/qwen-2.5-72b-instruct", "name": "Qwen 2.5 72B"},
    {"id": "x-ai/grok-2-1212", "name": "Grok 2"},
]


def _run_node_batch(calls: List[Dict[str, Any]]) -> List[Any]:
    """Execute a batch of TinCanMentions calls inside a Node VM context and return parsed JSON."""
    node_bin = shutil.which("node")
    assert node_bin, "node binary required for JS parity tests"
    js_src = render_arena_mentions_js()
    runner = r"""
const vm = require('vm');
const fs = require('fs');
const payload = JSON.parse(fs.readFileSync(0, 'utf8'));
const ctx = { window: {}, console };
ctx.globalThis = ctx;
vm.createContext(ctx);
vm.runInContext(payload.js, ctx);
// Second run verifies idempotency
vm.runInContext(payload.js, ctx);
const M = ctx.window.TinCanMentions;
const out = payload.calls.map((c) => {
  if (c.fn === 'meta') {
    return {
      MAX_ARENA_MODELS: M.MAX_ARENA_MODELS,
      keys: Object.keys(M).sort(),
    };
  }
  if (c.fn === 'shortModelName') return M.shortModelName(c.args[0]);
  if (c.fn === 'mergeArenaModels') return M.mergeArenaModels.apply(null, c.args);
  if (c.fn === 'parseMentions') return M.parseMentions(c.args[0]);
  if (c.fn === 'resolveMention') return M.resolveMention(c.args[0], c.args[1]);
  if (c.fn === 'resolvePromptMentions') return M.resolvePromptMentions(c.args[0], c.args[1], c.args[2]);
  throw new Error('Unknown fn: ' + c.fn);
});
process.stdout.write(JSON.stringify(out));
"""
    proc = subprocess.run(
        [node_bin, "-e", runner],
        input=json.dumps({"js": js_src, "calls": calls}),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


# ---------------------------------------------------------------------------
# Syntax, Exports & Idempotency
# ---------------------------------------------------------------------------

def test_js_syntax_and_exports_idempotent():
    node_bin = shutil.which("node")
    assert node_bin, "node binary required"
    js_src = render_arena_mentions_js()
    assert "</script>" not in js_src.lower()
    chk = subprocess.run([node_bin, "--check", "-"], input=js_src, capture_output=True, text=True)
    assert chk.returncode == 0, f"node --check failed: {chk.stderr}"

    [meta] = _run_node_batch([{"fn": "meta", "args": []}])
    assert MAX_ARENA_MODELS == 4
    assert meta["MAX_ARENA_MODELS"] == 4
    assert meta["keys"] == [
        "MAX_ARENA_MODELS",
        "mergeArenaModels",
        "parseMentions",
        "resolveMention",
        "resolvePromptMentions",
        "shortModelName",
    ]
    assert MENTION_RE.pattern


# ---------------------------------------------------------------------------
# short_model_name parity
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "inp,expected",
    [
        ("anthropic/claude-3.7-sonnet", "claude-3.7-sonnet"),
        ("@anthropic/claude-3.7-sonnet", "claude-3.7-sonnet"),
        ("nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic", "DeepSeek-V4.1-Flash-1017-heretic"),
        ("gemini-brain", "gemini-brain"),
        ("meta-llama/llama-3.3-70b-instruct:free", "llama-3.3-70b-instruct:free"),
        ("foo/bar/", "bar"),
        ({"id": "openai/gpt-4o", "name": "GPT-4o"}, "gpt-4o"),
        ({"id": "gemini-brain", "model": "google/gemini-2.5-flash"}, "gemini-brain"),
        ({"model": "deepseek/deepseek-r1"}, "deepseek-r1"),
        ({"upstream_id": "TEE/deepseek-v4.1-flash"}, "deepseek-v4.1-flash"),
        ("", ""),
        (None, ""),
    ],
)
def test_short_model_name_parity(inp: Any, expected: str):
    py_val = short_model_name(inp)
    [js_val] = _run_node_batch([{"fn": "shortModelName", "args": [inp]}])
    assert py_val == expected
    assert js_val == py_val


# ---------------------------------------------------------------------------
# merge_arena_models parity (dedupe, aliases, non-chat filtering)
# ---------------------------------------------------------------------------

def test_merge_arena_models_excludes_non_chat_and_dedupes_self_collision():
    non_chat = [
        {"id": "ronin/hyper3d-rodin-v2", "name": "Ronin v2"},
        {"id": "rodin/regular", "name": "Rodin Regular"},
        {"id": "hyper3d/rodin-v2.5", "name": "Hyper3D"},
        {"id": "worldlabs/images2PosedRGBD", "name": "Atlas"},
        {"id": "custom/alias", "model": "worldlabs/atlasGenerate"},
        {"id": "custom/up", "upstream_id": "hyper3d/rigging"},
    ]
    configured_first = [
        {
            "id": "gemini-brain",
            "name": "Google Gemini Flash",
            "model": "google/gemini-2.5-flash",
            "secondary": "google/gemini-2.5-flash",
            "kind": "configured",
        },
        {
            "id": "claude-brain",
            "name": "Claude Sonnet",
            "secondary": "anthropic/claude-3.7-sonnet",
            "kind": "configured",
        },
    ]

    # Order 1: configured first, then openrouter + heretic + tee + non_chat
    py_merged_1 = merge_arena_models(configured_first, BASE_OPENROUTER, BASE_HERETIC, BASE_TEE, non_chat)
    # Order 2: openrouter first, then configured
    py_merged_2 = merge_arena_models(BASE_OPENROUTER, configured_first, BASE_HERETIC, BASE_TEE, non_chat)

    js_merged_1, js_merged_2 = _run_node_batch([
        {"fn": "mergeArenaModels", "args": [configured_first, BASE_OPENROUTER, BASE_HERETIC, BASE_TEE, non_chat]},
        {"fn": "mergeArenaModels", "args": [BASE_OPENROUTER, configured_first, BASE_HERETIC, BASE_TEE, non_chat]},
    ])

    assert py_merged_1 == js_merged_1
    assert py_merged_2 == js_merged_2

    ids_1 = [m["id"] for m in py_merged_1]
    ids_2 = [m["id"] for m in py_merged_2]

    # Non-chat 3D/spatial models excluded
    for forbidden_prefix in ("ronin/", "rodin/", "hyper3d/", "worldlabs/"):
        assert not any(mid.startswith(forbidden_prefix) for mid in ids_1)
        assert not any(str(m.get("model", "")).startswith(forbidden_prefix) for m in py_merged_1)
    assert "custom/alias" not in ids_1
    assert "custom/up" not in ids_1

    # Self-collision dedupe: gemini-brain + google/gemini-2.5-flash collapse to 1 entry
    assert "gemini-brain" in ids_1 and "google/gemini-2.5-flash" not in ids_1
    assert "google/gemini-2.5-flash" in ids_2 and "gemini-brain" not in ids_2
    assert "claude-brain" in ids_1 and "anthropic/claude-3.7-sonnet" not in ids_1
    assert "anthropic/claude-3.7-sonnet" in ids_2 and "claude-brain" not in ids_2
    assert len(py_merged_1) == len(py_merged_2)

    # Resolving either form yields resolved (not ambiguous) in both merge orders
    for merged in (py_merged_1, py_merged_2):
        for q in ("gemini-brain", "google/gemini-2.5-flash", "gemini-2.5-flash"):
            py_res = resolve_mention(q, merged)
            [js_res] = _run_node_batch([{"fn": "resolveMention", "args": [q, merged]}])
            assert py_res["status"] == "resolved"
            assert js_res == py_res

    # Alias merging onto existing entry
    list_a = [{"id": "openai/gpt-4o", "alias": "4o"}]
    list_b = [{"id": "openai/gpt-4o", "aliases": ["gpt4o", "4o"], "secondary": "gpt-4o-latest"}]
    py_alias = merge_arena_models(list_a, list_b)
    [js_alias] = _run_node_batch([{"fn": "mergeArenaModels", "args": [list_a, list_b]}])
    assert py_alias == js_alias
    assert len(py_alias) == 1
    assert py_alias[0]["aliases"] == ["4o", "gpt4o", "gpt-4o-latest"]


# ---------------------------------------------------------------------------
# parse_mentions parity (table-driven)
# ---------------------------------------------------------------------------

PARSE_CASES = [
    pytest.param(
        "@sonnet @deepseek hi",
        ["sonnet", "deepseek"],
        "hi",
        [{"raw": "sonnet", "start": 0, "end": 7}, {"raw": "deepseek", "start": 8, "end": 17}],
        id="basic_two_mentions",
    ),
    pytest.param(
        "contact a@b.com or alice.smith+tag@example.co.uk then @sonnet",
        ["sonnet"],
        "contact a@b.com or alice.smith+tag@example.co.uk then",
        None,
        id="ignore_emails",
    ),
    pytest.param(
        "Check `@deepseek` and `@claude` with @sonnet",
        ["sonnet"],
        "Check `@deepseek` and `@claude` with",
        None,
        id="ignore_inline_code",
    ),
    pytest.param(
        "```python\n@deepseek @claude\n    x   =   1\n```\n@sonnet explain",
        ["sonnet"],
        "```python\n@deepseek @claude\n    x   =   1\n```\nexplain",
        None,
        id="ignore_fenced_code_and_preserve_indent",
    ),
    pytest.param(
        "ask @sonnet.",
        ["sonnet"],
        "ask.",
        [{"raw": "sonnet", "start": 4, "end": 11}],
        id="trailing_period",
    ),
    pytest.param(
        "ask @sonnet... why @deepseek?!",
        ["sonnet", "deepseek"],
        "ask... why?!",
        [{"raw": "sonnet", "start": 4, "end": 11}, {"raw": "deepseek", "start": 19, "end": 28}],
        id="trailing_multi_punctuation",
    ),
    pytest.param(
        "(@sonnet), [@deepseek]; \"@gpt-4o\" '@grok-2'",
        ["sonnet", "deepseek", "gpt-4o", "grok-2"],
        "(), []; \"\" ''",
        None,
        id="delimiters_and_quotes",
    ),
    pytest.param(
        "try @meta-llama/llama-3.3-70b-instruct:free.",
        ["meta-llama/llama-3.3-70b-instruct:free"],
        "try.",
        None,
        id="slash_and_colon_free_suffix",
    ),
    pytest.param(
        "ignore @. and @... but keep @sonnet",
        ["sonnet"],
        "ignore @. and @... but keep",
        None,
        id="punctuation_only_mention_ignored",
    ),
    pytest.param(
        "@Sonnet compare @sonnet and @SONNET please",
        ["Sonnet"],
        "compare and please",
        [
            {"raw": "Sonnet", "start": 0, "end": 7},
            {"raw": "sonnet", "start": 16, "end": 23},
            {"raw": "SONNET", "start": 28, "end": 35},
        ],
        id="case_insensitive_dedupe_all_tokens_stripped",
    ),
    pytest.param(
        "",
        [],
        "",
        [],
        id="empty_string",
    ),
]


@pytest.mark.parametrize("text,expected_mentions,expected_prompt,expected_tokens", PARSE_CASES)
def test_parse_mentions_parity(
    text: str,
    expected_mentions: List[str],
    expected_prompt: str,
    expected_tokens: Any,
):
    py_res = parse_mentions(text)
    [js_res] = _run_node_batch([{"fn": "parseMentions", "args": [text]}])
    assert py_res == js_res
    assert py_res["mentions"] == expected_mentions
    assert py_res["prompt"] == expected_prompt
    if expected_tokens is not None:
        assert py_res["tokens"] == expected_tokens
    # Ensure token start/end slice matches '@' + raw in original text
    for tok in py_res["tokens"]:
        assert text[tok["start"] : tok["end"]] == "@" + tok["raw"]


# ---------------------------------------------------------------------------
# resolve_mention 4-tier precedence parity
# ---------------------------------------------------------------------------

TIER_MODELS: List[Dict[str, Any]] = [
    {
        "id": "anthropic/claude-3.7-sonnet",
        "name": "Claude 3.7 Sonnet",
        "alias": "sonnet-latest",
    },
    {
        "id": "anthropic/claude-3.5-sonnet",
        "name": "Claude 3.5 Sonnet",
        "aliases": ["sonnet35", "claude"],
    },
    {
        "id": "deepseek/deepseek-r1",
        "name": "DeepSeek R1",
    },
    {
        "id": "nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic",
        "upstream_id": "pqhaz/DeepSeek-V4.1-Flash-1017-heretic",
        "model": "nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic",
        "name": "DeepSeek V4.1 Flash Heretic",
    },
    {
        "id": "gemini-brain",
        "model": "google/gemini-2.5-flash",
        "secondary": "google/gemini-2.5-flash",
        "name": "Gemini Brain",
    },
]


@pytest.mark.parametrize(
    "raw,expected_status,expected_model_id,expected_cand_ids",
    [
        # Tier 1: Exact ID / model / upstream_id
        ("anthropic/claude-3.7-sonnet", "resolved", "anthropic/claude-3.7-sonnet", ["anthropic/claude-3.7-sonnet"]),
        ("pqhaz/DeepSeek-V4.1-Flash-1017-heretic", "resolved", "nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic", ["nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic"]),
        ("google/gemini-2.5-flash", "resolved", "gemini-brain", ["gemini-brain"]),
        # Tier 2: Exact alias beats Tier 3 prefix ("claude" matches alias on 3.5 before prefix on 3.7 & 3.5)
        ("claude", "resolved", "anthropic/claude-3.5-sonnet", ["anthropic/claude-3.5-sonnet"]),
        ("sonnet-latest", "resolved", "anthropic/claude-3.7-sonnet", ["anthropic/claude-3.7-sonnet"]),
        # Tier 3: Unique last-segment prefix vs ambiguous prefix
        ("claude-3.7", "resolved", "anthropic/claude-3.7-sonnet", ["anthropic/claude-3.7-sonnet"]),
        ("deepseek", "ambiguous", None, ["deepseek/deepseek-r1", "nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic"]),
        ("deepseek-r", "resolved", "deepseek/deepseek-r1", ["deepseek/deepseek-r1"]),
        # Tier 4: Substring match
        ("3.7-sonnet", "resolved", "anthropic/claude-3.7-sonnet", ["anthropic/claude-3.7-sonnet"]),
        ("heretic", "resolved", "nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic", ["nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic"]),
        ("anthropic/claude-3.7", "resolved", "anthropic/claude-3.7-sonnet", ["anthropic/claude-3.7-sonnet"]),
        # Unknown
        ("foo", "unknown", None, []),
        ("", "unknown", None, []),
    ],
)
def test_resolve_mention_4_tier_parity(
    raw: str,
    expected_status: str,
    expected_model_id: Any,
    expected_cand_ids: List[str],
):
    py_res = resolve_mention(raw, TIER_MODELS)
    [js_res] = _run_node_batch([{"fn": "resolveMention", "args": [raw, TIER_MODELS]}])
    assert py_res == js_res
    assert py_res["status"] == expected_status
    assert py_res["model_id"] == expected_model_id
    assert [c["id"] for c in py_res["candidates"]] == expected_cand_ids


def test_resolve_mention_ambiguous_without_alias():
    models = [
        {"id": "anthropic/claude-3.7-sonnet"},
        {"id": "anthropic/claude-3.5-sonnet"},
    ]
    py_res = resolve_mention("claude", models)
    [js_res] = _run_node_batch([{"fn": "resolveMention", "args": ["claude", models]}])
    assert py_res == js_res
    assert py_res["status"] == "ambiguous"
    assert [c["id"] for c in py_res["candidates"]] == [
        "anthropic/claude-3.7-sonnet",
        "anthropic/claude-3.5-sonnet",
    ]


# ---------------------------------------------------------------------------
# resolve_prompt_mentions parity (table-driven)
# ---------------------------------------------------------------------------

PROMPT_RESOLVE_CASES = [
    pytest.param(
        "@sonnet @deepseek hi",
        SINGLE_SONNET_MODELS,
        {},
        {
            "prompt": "hi",
            "model_ids": ["anthropic/claude-3.7-sonnet", "deepseek/deepseek-r1"],
            "overflow_ids": [],
            "ambiguous_raws": [],
            "unknown_raws": [],
            "peer_mentions": [],
            "has_unresolved": False,
        },
        id="two_models_resolved",
    ),
    pytest.param(
        "compare @claude and @deepseek",
        BASE_OPENROUTER,
        {},
        {
            "prompt": "compare @claude and",
            "model_ids": ["deepseek/deepseek-r1"],
            "overflow_ids": [],
            "ambiguous_raws": ["claude"],
            "unknown_raws": [],
            "peer_mentions": [],
            "has_unresolved": True,
        },
        id="ambiguous_claude_blocks",
    ),
    pytest.param(
        "@foo @sonnet hi",
        SINGLE_SONNET_MODELS,
        {},
        {
            "prompt": "@foo hi",
            "model_ids": ["anthropic/claude-3.7-sonnet"],
            "overflow_ids": [],
            "ambiguous_raws": [],
            "unknown_raws": ["foo"],
            "peer_mentions": [],
            "has_unresolved": True,
        },
        id="unknown_foo_blocks",
    ),
    pytest.param(
        "email me at a@b.com and run `@deepseek` with @sonnet.",
        SINGLE_SONNET_MODELS,
        {},
        {
            "prompt": "email me at a@b.com and run `@deepseek` with.",
            "model_ids": ["anthropic/claude-3.7-sonnet"],
            "overflow_ids": [],
            "ambiguous_raws": [],
            "unknown_raws": [],
            "peer_mentions": [],
            "has_unresolved": False,
        },
        id="email_code_trailing_punct",
    ),
    pytest.param(
        "@claude @deepseek hi",
        BASE_OPENROUTER,
        {"bindings": {"claude": "anthropic/claude-3.5-sonnet"}},
        {
            "prompt": "hi",
            "model_ids": ["anthropic/claude-3.5-sonnet", "deepseek/deepseek-r1"],
            "overflow_ids": [],
            "ambiguous_raws": [],
            "unknown_raws": [],
            "peer_mentions": [],
            "has_unresolved": False,
        },
        id="bound_chip_disambiguates",
    ),
    pytest.param(
        "@alice @skills ask @sonnet",
        SINGLE_SONNET_MODELS,
        {"known_peer_handles": ["@Alice", "skills", "sgl"]},
        {
            "prompt": "@alice @skills ask",
            "model_ids": ["anthropic/claude-3.7-sonnet"],
            "overflow_ids": [],
            "ambiguous_raws": [],
            "unknown_raws": [],
            "peer_mentions": ["alice", "skills"],
            "has_unresolved": False,
        },
        id="known_peer_handles_preserved",
    ),
    pytest.param(
        "@sonnet @Sonnet @anthropic/claude-3.7-sonnet @deepseek hi",
        SINGLE_SONNET_MODELS,
        {},
        {
            "prompt": "hi",
            "model_ids": ["anthropic/claude-3.7-sonnet", "deepseek/deepseek-r1"],
            "overflow_ids": [],
            "ambiguous_raws": [],
            "unknown_raws": [],
            "peer_mentions": [],
            "has_unresolved": False,
        },
        id="duplicate_mentions_and_aliases_deduped",
    ),
    pytest.param(
        "@claude-3.7-sonnet @deepseek-r1 @gemini-2.5-flash @gpt-4o @claude-3.7-sonnet @qwen-2.5-72b @grok-2 compare",
        SINGLE_SONNET_MODELS,
        {},
        {
            "prompt": "compare",
            "model_ids": [
                "anthropic/claude-3.7-sonnet",
                "deepseek/deepseek-r1",
                "google/gemini-2.5-flash",
                "openai/gpt-4o",
            ],
            "overflow_ids": [
                "qwen/qwen-2.5-72b-instruct",
                "x-ai/grok-2-1212",
            ],
            "ambiguous_raws": [],
            "unknown_raws": [],
            "peer_mentions": [],
            "has_unresolved": False,
        },
        id="five_plus_mentions_capped_at_4_with_overflow",
    ),
]


@pytest.mark.parametrize("text,models,kwargs,expected", PROMPT_RESOLVE_CASES)
def test_resolve_prompt_mentions_parity(
    text: str,
    models: List[Dict[str, Any]],
    kwargs: Dict[str, Any],
    expected: Dict[str, Any],
):
    py_res = resolve_prompt_mentions(text, models, **kwargs)
    [js_res] = _run_node_batch([{"fn": "resolvePromptMentions", "args": [text, models, kwargs]}])
    assert py_res == js_res

    assert py_res["prompt"] == expected["prompt"]
    assert py_res["model_ids"] == expected["model_ids"]
    assert [m["id"] for m in py_res["overflow"]] == expected["overflow_ids"]
    assert [a["raw"] for a in py_res["ambiguous"]] == expected["ambiguous_raws"]
    assert [u["raw"] for u in py_res["unknown"]] == expected["unknown_raws"]
    assert py_res["peer_mentions"] == expected["peer_mentions"]
    assert py_res["has_unresolved"] is expected["has_unresolved"]


def test_stale_binding_falls_back_to_resolve_mention():
    py_res = resolve_prompt_mentions(
        "@deepseek hi",
        SINGLE_SONNET_MODELS,
        bindings={"deepseek": "nonexistent/model-id"},
    )
    [js_res] = _run_node_batch([
        {
            "fn": "resolvePromptMentions",
            "args": [
                "@deepseek hi",
                SINGLE_SONNET_MODELS,
                {"bindings": {"deepseek": "nonexistent/model-id"}},
            ],
        }
    ])
    assert py_res == js_res
    assert py_res["model_ids"] == ["deepseek/deepseek-r1"]
    assert py_res["prompt"] == "hi"


def test_live_router_and_fallback_catalog_merge_parity():
    router = DynamicAIGatewayRouter()
    arena_catalog = router.get_arena_models()
    merged = merge_arena_models(
        arena_catalog,
        FALLBACK_MODELS["openrouter"],
        FALLBACK_MODELS["heretic"],
        FALLBACK_MODELS["tee"],
        FALLBACK_MODELS["atlas"],
    )
    [js_merged] = _run_node_batch([
        {
            "fn": "mergeArenaModels",
            "args": [
                arena_catalog,
                FALLBACK_MODELS["openrouter"],
                FALLBACK_MODELS["heretic"],
                FALLBACK_MODELS["tee"],
                FALLBACK_MODELS["atlas"],
            ],
        }
    ])
    assert merged == js_merged
    assert not any(m["id"].startswith(("worldlabs/", "ronin/", "rodin/", "hyper3d/")) for m in merged)

    # Configured aliases (gemini-brain, claude-brain) and their underlying model IDs both resolve cleanly
    py_res = resolve_prompt_mentions("@gemini-brain @claude-brain compare latency", merged)
    [js_res] = _run_node_batch([
        {"fn": "resolvePromptMentions", "args": ["@gemini-brain @claude-brain compare latency", merged, {}]}
    ])
    assert py_res == js_res
    assert py_res["model_ids"] == ["gemini-brain", "claude-brain"]
    assert py_res["prompt"] == "compare latency"
    assert py_res["has_unresolved"] is False
