"""Gate 2 Challenger regression & differential probes for Arena mentions, billing, and concurrency."""

from __future__ import annotations

import concurrent.futures
import json
import shutil
import sqlite3
import subprocess
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from typing import Any, Dict, List

import pytest

from iot_federated_agent_memory.account_registry import ArenaBillingError, PeerAccountRegistry
from iot_federated_agent_memory.arena_mentions import (
    merge_arena_models,
    parse_mentions,
    render_arena_mentions_js,
    resolve_prompt_mentions,
)


CHALLENGER_MODELS: List[Dict[str, Any]] = [
    {"id": "anthropic/claude-3.7-sonnet", "name": "Claude 3.7 Sonnet", "alias": "sonnet-latest"},
    {"id": "anthropic/claude-3.5-sonnet", "name": "Claude 3.5 Sonnet", "aliases": ["sonnet35"]},
    {"id": "deepseek/deepseek-r1", "name": "DeepSeek R1"},
    {"id": "google/gemini-2.5-flash", "name": "Gemini 2.5 Flash"},
    {"id": "openai/gpt-4o", "name": "GPT-4o"},
    {"id": "qwen/qwen-2.5-72b-instruct", "name": "Qwen 2.5 72B"},
    {"id": "x-ai/grok-2-1212", "name": "Grok 2"},
    {"id": "gemini-brain", "model": "google/gemini-2.5-flash", "secondary": "google/gemini-2.5-flash"},
    {"id": "nanogpt/pqhaz/DeepSeek-V4.1-Flash-1017-heretic", "upstream_id": "pqhaz/DeepSeek-V4.1-Flash-1017-heretic"},
]


def _run_node(calls: List[Dict[str, Any]]) -> List[Any]:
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
const M = ctx.window.TinCanMentions;
const out = payload.calls.map((c) => {
  if (c.fn === 'parseMentions') return M.parseMentions(c.args[0]);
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


@pytest.mark.parametrize(
    "text,kwargs",
    [
        ("check `unclosed @deepseek-r1 and @gpt-4o", {}),
        ("```python\n@deepseek-r1 @gpt-4o\nunclosed", {}),
        ("```md\n`@deepseek-r1`\n```\n@gpt-4o explain", {}),
        ("``@deepseek-r1`` and @gpt-4o", {}),
        ("reach (a@b.com) and (@gpt-4o, a@b.com)", {}),
        ("@gpt-4o\n@deepseek-r1\nhello", {}),
        ("@gpt-4o,@deepseek-r1; @claude-3.7-sonnet!", {}),
        ("/atlas @gpt-4o @deepseek-r1 pose /images/a.jpg", {}),
        ("@GPT-4O @gpt-4o @sonnet @Sonnet hi", {}),
        ("@claude-3.7-sonnet @claude-3.5-sonnet @deepseek-r1 @gpt-4o @qwen-2.5-72b @grok-2 go", {}),
        ("@sonnet @gpt-4o go", {"bindings": {"@Sonnet": "anthropic/claude-3.5-sonnet"}}),
        ("@alice @gpt-4o hi", {"known_peer_handles": ["alice"]}),
        ("@toString @constructor @__proto__ @gpt-4o hi", {"known_peer_handles": ["toString"], "bindings": {"constructor": "deepseek/deepseek-r1"}}),
    ],
)
def test_mention_differential_tricky_inputs_parity(text: str, kwargs: Dict[str, Any]):
    merged = merge_arena_models(CHALLENGER_MODELS)
    py_pm = parse_mentions(text)
    py_rpm = resolve_prompt_mentions(text, merged, **kwargs)
    js_pm, js_rpm = _run_node([
        {"fn": "parseMentions", "args": [text]},
        {"fn": "resolvePromptMentions", "args": [text, merged, kwargs]},
    ])
    assert py_pm == js_pm
    assert py_rpm == js_rpm


def test_mention_differential_non_bmp_emoji_semantic_parity():
    text = "🚀 `@deepseek-r1` @gpt-4o"
    merged = merge_arena_models(CHALLENGER_MODELS)
    py_pm = parse_mentions(text)
    py_rpm = resolve_prompt_mentions(text, merged)
    js_pm, js_rpm = _run_node([
        {"fn": "parseMentions", "args": [text]},
        {"fn": "resolvePromptMentions", "args": [text, merged, {}]},
    ])
    assert py_pm["mentions"] == js_pm["mentions"] == ["gpt-4o"]
    assert py_pm["prompt"] == js_pm["prompt"] == "🚀 `@deepseek-r1`"
    assert py_rpm["prompt"] == js_rpm["prompt"] == "🚀 `@deepseek-r1`"
    assert py_rpm["model_ids"] == js_rpm["model_ids"] == ["openai/gpt-4o"]
    assert py_rpm["has_unresolved"] == js_rpm["has_unresolved"] is False


@pytest.fixture()
def challenger_env(tmp_path, monkeypatch):
    import server

    reg = server.PeerAccountRegistry(db_path=str(tmp_path / "challenger.db"))
    monkeypatch.setattr(server, "account_registry", reg)

    def slow_dispatch(alias, messages, temperature=0.7, max_tokens=512):
        time.sleep(0.06)
        return {
            "choices": [{"message": {"content": f"ok {alias}"}}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 350, "total_tokens": 400},
            "cost_usd": 0.002,
        }

    monkeypatch.setattr(server.router, "dispatch_completion", slow_dispatch)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.MeshGatewayHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield {"url": f"http://127.0.0.1:{httpd.server_address[1]}", "reg": reg, "server": server}
    httpd.shutdown()


def _http_req(url: str, body: Any = None, token: str | None = None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"raw": raw.decode("utf-8", "replace")}


def _make_acct(reg: PeerAccountRegistry, peer_id: str, tokens: int):
    reg.register_account(
        peer_id=peer_id,
        full_name="Challenger",
        phone_number="+15615550199",
        email=f"{peer_id}@example.com",
        initial_tokens=tokens,
        initial_credit_usd=10.0,
    )
    return reg.create_session(peer_id)


def test_concurrent_precharge_create_arena_match_never_overdraws(tmp_path):
    reg = PeerAccountRegistry(db_path=str(tmp_path / "pre_race.db"))
    reg.register_account("p-race", "Race", "+15615550100", "race@example.com", initial_tokens=1000, initial_credit_usd=5.0)

    def try_create(_):
        try:
            m = reg.create_arena_match(
                "p-race",
                models=["gemini-brain", "claude-brain"],
                side_token_costs={"A": 200, "B": 200},
                side_usd_costs={"A": 0.01, "B": 0.01},
                precharge=True,
            )
            return ("ok", m["match_id"])
        except ArenaBillingError as e:
            return ("err", e.code)

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        res = list(ex.map(try_create, range(10)))

    oks = [r for r in res if r[0] == "ok"]
    assert len(oks) == 2
    assert reg.get_account_by_peer("p-race")["token_balance"] == 200


def test_concurrent_refund_arena_side_is_idempotent(tmp_path):
    reg = PeerAccountRegistry(db_path=str(tmp_path / "ref_race.db"))
    reg.register_account("p-ref", "Ref", "+15615550101", "ref@example.com", initial_tokens=1000, initial_credit_usd=5.0)
    m = reg.create_arena_match(
        "p-ref",
        models=["gemini-brain", "claude-brain", "openai-brain"],
        side_token_costs={"A": 100, "B": 200, "C": 300},
        side_usd_costs={"A": 0.01, "B": 0.02, "C": 0.03},
        precharge=True,
    )

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(lambda i: reg.refund_arena_side("p-ref", m["match_id"], "B", reason=f"r{i}"), range(8)))

    assert sum(r["refunded_tokens"] for r in results) == 200
    assert reg.get_account_by_peer("p-ref")["token_balance"] == 600
    with sqlite3.connect(reg.db_path) as conn:
        cnt = conn.execute(
            "SELECT COUNT(*) FROM token_ledger WHERE match_id = ? AND kind = 'arena_refund'",
            (m["match_id"],),
        ).fetchone()[0]
    assert cnt == 1


def test_concurrent_arena_match_creation_must_not_overdraw_balance(challenger_env):
    """REGRESSION: 6 concurrent POST /api/mesh/arena/match calls on a 1,200-token account
    (each match requiring 1,042 tokens) must not all succeed and allow 4,800 tokens of usage."""
    url, reg = challenger_env["url"], challenger_env["reg"]
    token = _make_acct(reg, "acct-race-create", tokens=1200)

    def create_match(_):
        return _http_req(
            f"{url}/api/mesh/arena/match",
            {"models": ["gemini-brain", "claude-brain"], "prompt": "hi", "max_tokens": 512},
            token=token,
        )

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        responses = list(ex.map(create_match, range(6)))

    created = [b["match"]["match_id"] for code, b in responses if code == 201]
    assert len(created) <= 1, f"Expected at most 1 match on 1200 tokens (needs 1042 each), got {len(created)}"

    chat_tasks = [(mid, s, m) for mid in created for s, m in (("A", "gemini-brain"), ("B", "claude-brain"))]
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, len(chat_tasks))) as ex:
        list(
            ex.map(
                lambda item: _http_req(
                    f"{url}/api/chat",
                    {
                        "model": item[2],
                        "prompt": "hi",
                        "arena": True,
                        "match_id": item[0],
                        "arena_side": item[1],
                        "max_tokens": 512,
                    },
                    token=token,
                ),
                chat_tasks,
            )
        )

    acct = reg.get_account_by_peer("acct-race-create")
    assert acct["total_tokens_used"] <= 1200, (
        f"Overdrew account: consumed {acct['total_tokens_used']} tokens on 1200 balance"
    )


def test_concurrent_4way_arena_chat_must_not_overdraw_balance(challenger_env):
    """REGRESSION: Concurrent POST /api/chat calls across 4 sides of an open match must not
    all pass authorize_arena_side and overdraw the remaining token balance."""
    url, reg = challenger_env["url"], challenger_env["reg"]
    token = _make_acct(reg, "acct-race-4way", tokens=2500)
    code, body = _http_req(
        f"{url}/api/mesh/arena/match",
        {"models": ["gemini-brain", "claude-brain", "openai-brain", "grok-brain"], "prompt": "hi", "max_tokens": 512},
        token=token,
    )
    assert code == 201
    mid = body["match"]["match_id"]

    # Spend 1,900 tokens elsewhere, leaving only 600 tokens before the 4 sides run concurrently.
    reg.bill_tokens("acct-race-4way", 950, 950, 1900, 0.01, "gemini-brain")
    assert reg.get_account_by_peer("acct-race-4way")["token_balance"] == 600

    sides_models = list(zip("ABCD", ["gemini-brain", "claude-brain", "openai-brain", "grok-brain"]))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        res = list(
            ex.map(
                lambda sm: _http_req(
                    f"{url}/api/chat",
                    {
                        "model": sm[1],
                        "prompt": "hi",
                        "arena": True,
                        "match_id": mid,
                        "arena_side": sm[0],
                        "max_tokens": 512,
                    },
                    token=token,
                ),
                sides_models,
            )
        )

    ok_sides = [r for r in res if r[0] == 200]
    acct = reg.get_account_by_peer("acct-race-4way")
    assert acct["total_tokens_used"] <= 2500, (
        f"Overdrew account: {len(ok_sides)} sides returned 200, total_tokens_used={acct['total_tokens_used']} > 2500"
    )


def test_arena_chat_null_max_tokens_does_not_500(challenger_env):
    """REGRESSION: POST /api/chat with arena=True and max_tokens=null must not crash with HTTP 500."""
    url, reg = challenger_env["url"], challenger_env["reg"]
    token = _make_acct(reg, "acct-null-mt", tokens=5000)
    code, body = _http_req(
        f"{url}/api/mesh/arena/match",
        {"models": ["gemini-brain", "claude-brain"], "prompt": "hi"},
        token=token,
    )
    assert code == 201
    mid = body["match"]["match_id"]

    c_chat, b_chat = _http_req(
        f"{url}/api/chat",
        {
            "model": "gemini-brain",
            "prompt": "hi",
            "arena": True,
            "match_id": mid,
            "arena_side": "A",
            "max_tokens": None,
        },
        token=token,
    )
    assert c_chat == 200, f"Expected 200 (defaulting max_tokens=512), got {c_chat}: {b_chat}"


def test_402_on_authorize_side_does_not_permanently_lock_out_new_matches(challenger_env):
    """REGRESSION: If authorize_arena_side returns 402 on a pending side (e.g. balance dropped after match creation),
    its stale reserved_tokens must NOT permanently lock the account out of smaller new matches it can afford."""
    url, reg = challenger_env["url"], challenger_env["reg"]
    token = _make_acct(reg, "acct-lockout", tokens=1100)

    c1, m1 = _http_req(
        f"{url}/api/mesh/arena/match",
        {"models": ["gemini-brain", "claude-brain"], "prompt": "hi", "max_tokens": 512},
        token=token,
    )
    assert c1 == 201
    mid1 = m1["match"]["match_id"]

    # Side A runs (400 tokens -> balance 700), then 400 tokens spent elsewhere -> balance 300.
    c_a, _ = _http_req(
        f"{url}/api/chat",
        {"model": "gemini-brain", "prompt": "hi", "arena": True, "match_id": mid1, "arena_side": "A", "max_tokens": 512},
        token=token,
    )
    assert c_a == 200
    reg.bill_tokens("acct-lockout", 200, 200, 400, 0.01, "gemini-brain")
    assert reg.get_account_by_peer("acct-lockout")["token_balance"] == 300

    # Side B fails authorization with 402 (needs 521 > 300).
    c_b, b_b = _http_req(
        f"{url}/api/chat",
        {"model": "claude-brain", "prompt": "hi", "arena": True, "match_id": mid1, "arena_side": "B", "max_tokens": 512},
        token=token,
    )
    assert c_b == 402 and b_b["code"] == "insufficient_tokens"

    # Account still has 300 tokens, enough for a smaller max_tokens=100 match (2 * 109 = 218 <= 300).
    c2, m2 = _http_req(
        f"{url}/api/mesh/arena/match",
        {"models": ["gemini-brain", "claude-brain"], "prompt": "hi", "max_tokens": 100},
        token=token,
    )
    assert c2 == 201, f"Account locked out by stale reserved_tokens after 402: {c2} {m2}"


def test_concurrent_same_side_dispatches_provider_once(challenger_env, monkeypatch):
    url, reg, srv = challenger_env["url"], challenger_env["reg"], challenger_env["server"]
    calls = []
    lock = threading.Lock()

    def counted_dispatch(alias, messages, temperature=0.7, max_tokens=512):
        with lock:
            calls.append(alias)
        time.sleep(0.06)
        return {
            "choices": [{"message": {"content": "ok"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
            "cost_usd": 0.001,
        }

    monkeypatch.setattr(srv.router, "dispatch_completion", counted_dispatch)
    token = _make_acct(reg, "acct-sameside", tokens=5000)
    _, m = _http_req(f"{url}/api/mesh/arena/match", {"models": ["gemini-brain", "claude-brain"], "prompt": "hi"}, token=token)
    mid = m["match"]["match_id"]

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        res = list(
            ex.map(
                lambda _: _http_req(
                    f"{url}/api/chat",
                    {"model": "gemini-brain", "prompt": "hi", "arena": True, "match_id": mid, "arena_side": "A"},
                    token=token,
                ),
                range(4),
            )
        )
    assert sorted(c for c, _ in res) == [200, 409, 409, 409]
    assert len(calls) == 1


def test_concurrent_http_vote_awards_xp_once(challenger_env):
    url, reg, srv = challenger_env["url"], challenger_env["reg"], challenger_env["server"]
    token = _make_acct(reg, "acct-http-vote", tokens=5000)
    _, m = _http_req(f"{url}/api/mesh/arena/match", {"models": ["gemini-brain", "claude-brain"], "prompt": "hi"}, token=token)
    mid = m["match"]["match_id"]
    assert _http_req(f"{url}/api/chat", {"model": "gemini-brain", "prompt": "hi", "arena": True, "match_id": mid, "arena_side": "A"}, token=token)[0] == 200
    assert _http_req(f"{url}/api/chat", {"model": "claude-brain", "prompt": "hi", "arena": True, "match_id": mid, "arena_side": "B"}, token=token)[0] == 200

    xp_before = srv.mesh_os.peers.get("acct-http-vote", {}).get("xp", 0)
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        vres = list(
            ex.map(
                lambda i: _http_req(
                    f"{url}/api/mesh/arena/vote",
                    {"match_id": mid, "winner_side": "A" if i % 2 == 0 else "B"},
                    token=token,
                ),
                range(6),
            )
        )
    assert sorted(c for c, _ in vres) == [200, 409, 409, 409, 409, 409]
    xp_after = srv.mesh_os.peers.get("acct-http-vote", {}).get("xp", 0)
    assert xp_after - xp_before == 150

