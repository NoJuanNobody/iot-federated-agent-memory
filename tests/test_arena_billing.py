"""Brain Arena duels bill the signed-in account (server-side session), never the shared bucket."""

import json
import sqlite3
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from iot_federated_agent_memory.account_registry import ArenaBillingError, PeerAccountRegistry


@pytest.fixture()
def env(tmp_path, monkeypatch):
    import server

    # Use the registry class the live server module was imported with (another test
    # module purges sys.modules, so the top-level import can be a different copy).
    reg = server.PeerAccountRegistry(db_path=str(tmp_path / "accounts.db"))
    monkeypatch.setattr(server, "account_registry", reg)
    calls = []

    def fake_dispatch(alias, messages, temperature=0.7, max_tokens=512):
        calls.append(alias)
        return {
            "choices": [{"message": {"content": f"answer from {alias}"}}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 80, "total_tokens": 100},
            "cost_usd": 0.0015 if alias == "gemini-brain" else 0.0042,
        }

    monkeypatch.setattr(server.router, "dispatch_completion", fake_dispatch)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.MeshGatewayHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield {"url": f"http://127.0.0.1:{httpd.server_address[1]}", "reg": reg, "calls": calls, "server": server}
    httpd.shutdown()


def _req(url, body=None, token=None, cookie=None, method=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if cookie:
        headers["Cookie"] = cookie
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method or ("POST" if data else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read()), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read()), dict(e.headers)


def _account(reg, peer_id, tokens=5000):
    reg.register_account(peer_id=peer_id, full_name="Duel Tester", phone_number="+15615550199",
                         email=f"{peer_id}@example.com", initial_tokens=tokens, initial_credit_usd=1.0)
    return reg.create_session(peer_id)


def _ledger(reg, peer_id):
    with sqlite3.connect(reg.db_path) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(r) for r in conn.execute("SELECT * FROM token_ledger WHERE peer_id = ? ORDER BY id", (peer_id,))]


def test_duel_without_sign_in_is_refused_and_shared_bucket_untouched(env):
    url, reg = env["url"], env["reg"]
    code, body, _ = _req(f"{url}/api/mesh/arena/match", {"model_a": "gemini-brain", "model_b": "claude-brain"})
    assert code == 401 and body["code"] == "sign_in_required"
    # A client-sent peer_id is not an identity: still refused, nothing dispatched, nothing billed.
    code, body, _ = _req(f"{url}/api/chat", {"model": "gemini-brain", "prompt": "hi", "arena": True,
                                             "peer_id": "peer", "match_id": "x", "arena_side": "A"})
    assert code == 401
    assert env["calls"] == []
    assert reg.get_account_by_peer("peer") is None
    assert _ledger(reg, "peer") == []


def test_full_duel_bills_the_signed_in_account(env):
    url, reg = env["url"], env["reg"]
    mult = env["server"].get_credit_markup_multiplier()
    token = _account(reg, "acct-alice")
    code, body, _ = _req(f"{url}/api/mesh/arena/match", {"model_a": "gemini-brain", "model_b": "claude-brain",
                                                         "prompt": "Explain CRDTs"}, token=token)
    assert code == 201
    match_id = body["match"]["match_id"]

    # peer_id in the body is ignored: the session decides who pays.
    code, a, _ = _req(f"{url}/api/chat", {"model": "gemini-brain", "prompt": "Explain CRDTs", "arena": True,
                                          "match_id": match_id, "arena_side": "A", "peer_id": "peer"}, token=token)
    assert code == 200 and a["billing"]["peer_id"] == "acct-alice" and a["billing"]["kind"] == "arena"
    code, b, _ = _req(f"{url}/api/chat", {"model": "claude-brain", "prompt": "Explain CRDTs", "arena": True,
                                          "match_id": match_id, "arena_side": "B"}, token=token)
    assert code == 200
    assert b["billing"]["match_total_tokens"] == 200
    assert b["billing"]["match_total_cost_usd"] == pytest.approx(0.0057 * mult)

    acct = reg.get_account_by_peer("acct-alice")
    assert acct["token_balance"] == 4800
    assert acct["total_billed_usd"] == pytest.approx(0.0057 * mult)
    assert reg.get_account_by_peer("peer") is None  # shared bucket never touched

    rows = _ledger(reg, "acct-alice")
    assert [(r["kind"], r["match_id"], r["arena_side"], r["model"]) for r in rows] == [
        ("arena", match_id, "A", "gemini-brain"), ("arena", match_id, "B", "claude-brain")]
    note = json.loads(rows[0]["note"])
    assert note == {"arena_match": match_id, "side": "A", "model_a": "gemini-brain", "model_b": "claude-brain"}

    match = reg.get_arena_match(match_id)
    assert match["status"] == "complete" and match["account_peer_id"] == "acct-alice"
    assert match["tokens_a"] == 100 and match["cost_a_usd"] == pytest.approx(0.0015 * mult)
    assert match["tokens_b"] == 100 and match["cost_b_usd"] == pytest.approx(0.0042 * mult)

    # Vote uses the match record for the models and stores the cost with the match.
    code, v, _ = _req(f"{url}/api/mesh/arena/vote", {"match_id": match_id, "winner_side": "B",
                                                     "model_a": "spoofed", "model_b": "spoofed"}, token=token)
    assert code == 200 and v["winner_alias"] == "claude-brain" and v["match_id"] == match_id
    assert v["cost_usd"] == pytest.approx(0.0057 * mult) and v["tokens"] == 200
    assert env["server"].mesh_os.arena_matches[-1]["match_id"] == match_id
    assert reg.get_arena_match(match_id)["winner_side"] == "B"
    code, _, _ = _req(f"{url}/api/mesh/arena/vote", {"match_id": match_id, "winner_side": "A"}, token=token)
    assert code == 409


def test_context_duel_bills_the_signed_in_account_never_the_shared_bucket(env, tmp_path, monkeypatch):
    """Per-brain context rides the same per-account match flow: same billing, no peer bucket."""
    from iot_federated_agent_memory.arena_context import ArenaContextRegistry, DriveMirrorSource

    url, reg, server = env["url"], env["reg"], env["server"]
    ctx = ArenaContextRegistry(str(tmp_path / "arena_context"), drive=DriveMirrorSource(module=None))
    monkeypatch.setattr(server.ARENA_CONTEXT_API, "registry", ctx)
    seen = []
    base = server.router.dispatch_completion

    def recording_dispatch(alias, messages, temperature=0.7, max_tokens=512):
        seen.append(messages)
        return base(alias, messages, temperature=temperature, max_tokens=max_tokens)

    monkeypatch.setattr(server.router, "dispatch_completion", recording_dispatch)
    token = _account(reg, "acct-ctx")
    code, _body, _ = _req(f"{url}/api/arena/context/ingest", {"agent_id": "brain-a", "files": [
        {"name": "crdt.md", "content": "Our CRDT notes: we use LWW registers for presence."}]}, token=token)
    assert code == 200

    code, body, _ = _req(f"{url}/api/mesh/arena/match", {"model_a": "gemini-brain", "model_b": "claude-brain",
                                                         "prompt": "Explain our CRDT presence"}, token=token)
    match_id = body["match"]["match_id"]
    results = {}
    for side, model, agent in (("A", "gemini-brain", "brain-a"), ("B", "claude-brain", "brain-b")):
        code, results[side], _ = _req(f"{url}/api/chat", {
            "model": model, "prompt": "Explain our CRDT presence", "arena": True, "match_id": match_id,
            "arena_side": side, "agent_id": agent, "peer_id": "peer"}, token=token)
        assert code == 200, results[side]

    assert seen[0][0]["role"] == "system" and "LWW registers" in seen[0][0]["content"]
    assert len(seen[1]) == 1  # brain-b has no files: no context message
    assert results["A"]["arena_context"]["files"] == ["/uploads/crdt.md"]
    assert results["A"]["billing"]["peer_id"] == "acct-ctx" == results["B"]["billing"]["peer_id"]
    assert reg.get_account_by_peer("acct-ctx")["token_balance"] == 5000 - 200
    assert {r["peer_id"] for r in _ledger(reg, "acct-ctx")} == {"acct-ctx"}
    assert reg.get_account_by_peer("peer") is None
    assert _ledger(reg, "peer") == []


def test_402_when_account_cannot_cover_a_side(env):
    url, reg = env["url"], env["reg"]
    # Zero balance: the match itself is refused.
    broke = _account(reg, "acct-broke", tokens=0)
    code, body, _ = _req(f"{url}/api/mesh/arena/match", {"model_a": "gemini-brain", "model_b": "claude-brain"}, token=broke)
    assert code == 402

    # Enough for side A's worst case but not side B's after A is billed.
    need = reg.estimate_side_tokens("hi", 512)
    tight = _account(reg, "acct-tight", tokens=need + 50)
    _, m, _ = _req(f"{url}/api/mesh/arena/match", {"model_a": "gemini-brain", "model_b": "claude-brain"}, token=tight)
    mid = m["match"]["match_id"]
    code, _, _ = _req(f"{url}/api/chat", {"model": "gemini-brain", "prompt": "hi", "arena": True,
                                          "match_id": mid, "arena_side": "A"}, token=tight)
    assert code == 200
    code, body, _ = _req(f"{url}/api/chat", {"model": "claude-brain", "prompt": "hi", "arena": True,
                                             "match_id": mid, "arena_side": "B"}, token=tight)
    assert code == 402 and body["code"] == "insufficient_tokens" and body["side"] == "B"
    assert body["required_tokens"] == need and body["token_balance"] == need + 50 - 100
    assert env["calls"] == ["gemini-brain"]  # side B was never dispatched
    assert reg.get_arena_match(mid)["tokens_b"] is None


def test_match_ownership_side_and_replay_are_enforced(env):
    url, reg = env["url"], env["reg"]
    alice = _account(reg, "acct-a")
    mallory = _account(reg, "acct-m")
    _, m, _ = _req(f"{url}/api/mesh/arena/match", {"model_a": "gemini-brain", "model_b": "claude-brain"}, token=alice)
    mid = m["match"]["match_id"]
    body = {"model": "gemini-brain", "prompt": "hi", "arena": True, "match_id": mid, "arena_side": "A"}
    assert _req(f"{url}/api/chat", body, token=mallory)[0] == 403
    assert _req(f"{url}/api/chat", {**body, "model": "claude-brain"}, token=alice)[0] == 400
    assert _req(f"{url}/api/chat", {**body, "arena_side": "C"}, token=alice)[0] == 400
    assert _req(f"{url}/api/chat", body, token=alice)[0] == 200
    assert _req(f"{url}/api/chat", body, token=alice)[0] == 409  # a side bills once
    assert _req(f"{url}/api/mesh/arena/vote", {"match_id": mid, "winner_side": "A"}, token=alice)[0] == 409  # B not run
    assert _req(f"{url}/api/mesh/arena/vote", {"match_id": mid, "winner_side": "A"})[0] == 401
    assert reg.get_account_by_peer("acct-m")["token_balance"] == 5000


def test_signup_sets_http_only_session_cookie_and_logout_revokes(env):
    url, reg = env["url"], env["reg"]
    code, body, headers = _req(f"{url}/api/account/register", {
        "peer_id": "peer-newbie", "name": "New Bie", "phone": "+15615550123", "email": "newbie@example.com",
        "username": "newbie"})
    assert code == 201 and body["signed_in"] is True
    set_cookie = headers.get("Set-Cookie", "")
    assert set_cookie.startswith("tincan_session=") and "HttpOnly" in set_cookie and "SameSite=Lax" in set_cookie
    cookie = set_cookie.split(";", 1)[0]
    assert cookie.split("=", 1)[1] not in json.dumps(body)  # token only in the cookie
    code, s, _ = _req(f"{url}/api/account/session", cookie=cookie)
    assert s == {**s, "signed_in": True, "peer_id": "peer-newbie"}
    # Cookie works for the arena too (10 starter tokens is enough to open a match).
    code, _, _ = _req(f"{url}/api/mesh/arena/match", {"model_a": "gemini-brain", "model_b": "claude-brain"}, cookie=cookie)
    assert code == 201
    _req(f"{url}/api/account/logout", {}, cookie=cookie)
    assert _req(f"{url}/api/account/session", cookie=cookie)[1] == {"signed_in": False}
    assert _req(f"{url}/api/mesh/arena/match", {"model_a": "gemini-brain", "model_b": "claude-brain"}, cookie=cookie)[0] == 401
    # Re-registering an existing (non-guest) account does not hand out a session.
    code, body, headers = _req(f"{url}/api/account/register", {
        "peer_id": "peer-newbie", "name": "New Bie", "phone": "+15615550123", "email": "newbie@example.com"})
    assert "Set-Cookie" not in headers


def test_registry_session_expiry_and_unknown_tokens(tmp_path):
    reg = PeerAccountRegistry(db_path=str(tmp_path / "a.db"))
    reg.register_account(peer_id="p1", full_name="Pat One", phone_number="+15615550100", email="p1@example.com")
    tok = reg.create_session("p1", ttl_seconds=1)
    assert reg.resolve_session(tok)["peer_id"] == "p1"
    assert reg.resolve_session("nope") is None and reg.resolve_session("") is None
    import time as _t
    _t.sleep(1.1)
    assert reg.resolve_session(tok) is None
    with pytest.raises(ValueError):
        reg.create_session("ghost")
    with pytest.raises(ArenaBillingError):
        reg.create_arena_match("ghost", "gemini-brain", "claude-brain")


def test_3way_and_4way_match_bills_every_side_and_votes_c_or_d(env):
    url, reg = env["url"], env["reg"]
    mult = env["server"].get_credit_markup_multiplier()
    token = _account(reg, "acct-4way", tokens=10000)

    models4 = ["gemini-brain", "claude-brain", "openai-brain", "grok-brain"]
    code, created, _ = _req(
        f"{url}/api/mesh/arena/match",
        {"models": models4, "prompt": "Compare consensus algorithms", "max_tokens": 256},
        token=token,
    )
    assert code == 201, created
    assert created["models"] == models4
    assert list(created["sides"].keys()) == ["A", "B", "C", "D"]
    assert len(created["cost_breakdown"]) == 4
    assert created["token_balance"] == 10000
    match_id = created["match"]["match_id"]

    # Incomplete before all 4 sides finish
    for side, model in zip(("A", "B", "C"), models4[:3]):
        c, resp, _ = _req(
            f"{url}/api/chat",
            {"model": model, "prompt": "Compare consensus algorithms", "arena": True,
             "match_id": match_id, "arena_side": side, "max_tokens": 256},
            token=token,
        )
        assert c == 200, resp
    assert _req(f"{url}/api/mesh/arena/vote", {"match_id": match_id, "winner_side": "C"}, token=token)[0] == 409

    # 4th side settles -> complete
    c, d_resp, _ = _req(
        f"{url}/api/chat",
        {"model": models4[3], "prompt": "Compare consensus algorithms", "arena": True,
         "match_id": match_id, "arena_side": "D", "max_tokens": 256},
        token=token,
    )
    assert c == 200, d_resp
    expected_total_usd = round((0.0015 + 0.0042 * 3) * mult, 6)
    assert d_resp["billing"]["match_total_tokens"] == 400
    assert d_resp["billing"]["match_total_cost_usd"] == pytest.approx(expected_total_usd)
    assert len(d_resp["billing"]["cost_breakdown"]) == 4

    acct = reg.get_account_by_peer("acct-4way")
    assert acct["token_balance"] == 9600
    rows = _ledger(reg, "acct-4way")
    assert [(r["arena_side"], r["model"]) for r in rows] == [
        ("A", "gemini-brain"), ("B", "claude-brain"), ("C", "openai-brain"), ("D", "grok-brain")
    ]

    # Vote for side D
    vc, vbody, _ = _req(
        f"{url}/api/mesh/arena/vote",
        {"match_id": match_id, "winner_side": "D", "feedback": "Side D nailed Raft"},
        token=token,
    )
    assert vc == 200, vbody
    assert vbody["winner_side"] == "D"
    assert vbody["winner_alias"] == "grok-brain"
    assert vbody["models"] == models4
    assert vbody["tokens"] == 400
    assert vbody["cost_usd"] == pytest.approx(expected_total_usd)

    # 3-way match voting for side C
    models3 = ["gemini-brain", "claude-brain", "openai-brain"]
    c3, m3, _ = _req(f"{url}/api/mesh/arena/match", {"models": models3, "prompt": "3-way test"}, token=token)
    assert c3 == 201 and m3["models"] == models3
    mid3 = m3["match"]["match_id"]
    for side, model in zip(("A", "B", "C"), models3):
        assert _req(f"{url}/api/chat", {"model": model, "prompt": "3-way test", "arena": True,
                                        "match_id": mid3, "arena_side": side}, token=token)[0] == 200
    # Side D is not active in a 3-way match
    assert _req(f"{url}/api/mesh/arena/vote", {"match_id": mid3, "winner_side": "D"}, token=token)[0] == 400
    vc3, v3, _ = _req(f"{url}/api/mesh/arena/vote", {"match_id": mid3, "winner_side": "C"}, token=token)
    assert vc3 == 200 and v3["winner_alias"] == "openai-brain"


def test_insufficient_balance_for_n_sides_charges_nothing(env):
    url, reg = env["url"], env["reg"]
    # Balance covers 2 sides (~1040) but NOT 3 sides (~1560)
    token = _account(reg, "acct-short3", tokens=1200)
    code, body, _ = _req(
        f"{url}/api/mesh/arena/match",
        {"models": ["gemini-brain", "claude-brain", "openai-brain"], "prompt": "hi"},
        token=token,
    )
    assert code == 402
    assert body["code"] == "insufficient_tokens"
    assert body["side_count"] == 3
    assert body["token_balance"] == 1200
    assert reg.get_account_by_peer("acct-short3")["token_balance"] == 1200
    assert _ledger(reg, "acct-short3") == []
    with sqlite3.connect(reg.db_path) as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM arena_matches WHERE account_peer_id = ?", ("acct-short3",)).fetchone()[0]
        assert cnt == 0


def test_match_rejects_invalid_and_duplicate_models(env):
    url, reg = env["url"], env["reg"]
    token = _account(reg, "acct-badmodels", tokens=5000)
    bad_payloads = [
        {"models": []},
        {"models": ["gemini-brain"]},
        {"models": ["gemini-brain", "claude-brain", "openai-brain", "grok-brain", "google/gemini-2.5-pro"]},
        {"models": ["gemini-brain", "gemini-brain"]},
        {"models": ["gemini-brain", ""]},
        {"models": "gemini-brain,claude-brain"},
        {"models": ["gemini-brain", "ronin/regular"]},
        {"model_a": "gemini-brain", "model_b": "gemini-brain"},
    ]
    for payload in bad_payloads:
        code, body, _ = _req(f"{url}/api/mesh/arena/match", payload, token=token)
        assert code == 400, (payload, body)


def test_single_side_provider_failure_refunds_only_that_side(env, monkeypatch):
    url, reg, server = env["url"], env["reg"], env["server"]
    mult = server.get_credit_markup_multiplier()
    token = _account(reg, "acct-fail", tokens=5000)

    def flaky_dispatch(alias, messages, temperature=0.7, max_tokens=512):
        if alias == "claude-brain":
            raise RuntimeError("Upstream 503 overloaded")
        if alias == "openai-brain":
            return {"error": {"message": "Rate limit exceeded"}}
        return {
            "choices": [{"message": {"content": f"ok from {alias}"}}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 80, "total_tokens": 100},
            "cost_usd": 0.002,
        }

    monkeypatch.setattr(server.router, "dispatch_completion", flaky_dispatch)

    # Case 1: 3-way match where side B raises exception -> B fails/refunds, A & C remain billed, match complete
    models3 = ["gemini-brain", "claude-brain", "grok-brain"]
    c, m3, _ = _req(f"{url}/api/mesh/arena/match", {"models": models3, "prompt": "Test fault tolerance"}, token=token)
    assert c == 201
    mid3 = m3["match"]["match_id"]

    ca, ra, _ = _req(f"{url}/api/chat", {"model": "gemini-brain", "prompt": "p", "arena": True,
                                         "match_id": mid3, "arena_side": "A"}, token=token)
    cb, rb, _ = _req(f"{url}/api/chat", {"model": "claude-brain", "prompt": "p", "arena": True,
                                         "match_id": mid3, "arena_side": "B"}, token=token)
    cc, rc, _ = _req(f"{url}/api/chat", {"model": "grok-brain", "prompt": "p", "arena": True,
                                         "match_id": mid3, "arena_side": "C"}, token=token)
    assert ca == 200 and cc == 200
    assert cb == 502 and rb["code"] == "provider_error" and rb["refunded"] is True and rb["side"] == "B"

    match3 = reg.get_arena_match(mid3)
    assert match3["status"] == "complete"
    assert match3["sides"]["A"]["status"] == "billed"
    assert match3["sides"]["B"]["status"] == "failed"
    assert match3["sides"]["C"]["status"] == "billed"
    assert match3["total_tokens"] == 200
    assert match3["total_cost_usd"] == pytest.approx(round(0.004 * mult, 6))
    assert reg.get_account_by_peer("acct-fail")["token_balance"] == 4800

    # Voting for failed side B is rejected with 400; voting for succeeded side C succeeds
    assert _req(f"{url}/api/mesh/arena/vote", {"match_id": mid3, "winner_side": "B"}, token=token)[0] == 400
    vc, vbody, _ = _req(f"{url}/api/mesh/arena/vote", {"match_id": mid3, "winner_side": "C"}, token=token)
    assert vc == 200 and vbody["winner_alias"] == "grok-brain"

    # Case 2: 2-way match where side B returns an error dict without choices -> match status='failed'
    c2, m2, _ = _req(f"{url}/api/mesh/arena/match", {"models": ["gemini-brain", "openai-brain"], "prompt": "p"}, token=token)
    assert c2 == 201
    mid2 = m2["match"]["match_id"]
    assert _req(f"{url}/api/chat", {"model": "gemini-brain", "prompt": "p", "arena": True,
                                    "match_id": mid2, "arena_side": "A"}, token=token)[0] == 200
    c_err, r_err, _ = _req(f"{url}/api/chat", {"model": "openai-brain", "prompt": "p", "arena": True,
                                               "match_id": mid2, "arena_side": "B"}, token=token)
    assert c_err == 502 and r_err["code"] == "provider_error" and r_err["refunded"] is True
    assert "Rate limit exceeded" in r_err["error"]

    match2 = reg.get_arena_match(mid2)
    assert match2["status"] == "failed"
    assert match2["sides"]["A"]["status"] == "billed"
    assert match2["sides"]["B"]["status"] == "failed"
    assert _req(f"{url}/api/mesh/arena/vote", {"match_id": mid2, "winner_side": "A"}, token=token)[0] == 409


def test_precharge_and_partial_refund_ledger_idempotent(tmp_path):
    reg = PeerAccountRegistry(db_path=str(tmp_path / "precharge.db"))
    reg.register_account(
        peer_id="p-pre", full_name="Pre Tester", phone_number="+15615550111",
        email="pre@example.com", initial_tokens=1000, initial_credit_usd=1.0,
    )
    # Insufficient balance for precharged 3-way match raises ArenaBillingError and charges 0
    with pytest.raises(ArenaBillingError) as ei:
        reg.create_arena_match(
            "p-pre",
            models=["gemini-brain", "claude-brain", "openai-brain"],
            side_token_costs={"A": 400, "B": 400, "C": 400},
            precharge=True,
        )
    assert ei.value.status == 402 and ei.value.code == "insufficient_tokens"
    assert reg.get_account_by_peer("p-pre")["token_balance"] == 1000

    # Precharge 3-way match
    match = reg.create_arena_match(
        "p-pre",
        models=["gemini-brain", "claude-brain", "openai-brain"],
        prompt_preview="Precharge test",
        side_token_costs={"A": 100, "B": 150, "C": 200},
        side_usd_costs={"A": 0.01, "B": 0.02, "C": 0.03},
        precharge=True,
    )
    assert match["status"] == "complete"
    assert match["token_balance"] == 550
    assert reg.get_account_by_peer("p-pre")["token_balance"] == 550
    assert reg.get_account_by_peer("p-pre")["credit_balance_usd"] == pytest.approx(0.94)

    # Refund ONLY side B
    ref = reg.refund_arena_side("p-pre", match["match_id"], "B", reason="provider timeout")
    assert ref["refunded"] is True and ref["refunded_tokens"] == 150 and ref["refunded_cost_usd"] == pytest.approx(0.02)
    assert ref["token_balance"] == 700
    acct = reg.get_account_by_peer("p-pre")
    assert acct["token_balance"] == 700
    assert acct["credit_balance_usd"] == pytest.approx(0.96)
    assert acct["total_tokens_used"] == 300
    assert acct["total_billed_usd"] == pytest.approx(0.04)

    updated = reg.get_arena_match(match["match_id"])
    assert updated["status"] == "complete"  # A & C still billed (2 >= 2)
    assert updated["sides"]["B"]["status"] == "refunded"
    assert updated["total_tokens"] == 300
    assert updated["total_cost_usd"] == pytest.approx(0.04)

    # Idempotent repeat refund does NOT double-credit
    ref2 = reg.refund_arena_side("p-pre", match["match_id"], "B", reason="duplicate")
    assert ref2["already_settled"] is True and ref2["refunded_tokens"] == 0
    assert reg.get_account_by_peer("p-pre")["token_balance"] == 700

    # Ledger includes arena_refund entry for side B
    rows = _ledger(reg, "p-pre")
    assert [r["kind"] for r in rows] == ["arena", "arena", "arena", "arena_refund"]
    assert rows[-1]["arena_side"] == "B" and rows[-1]["total_tokens"] == -150

    # Cannot vote for refunded side B, can vote for side C
    with pytest.raises(ArenaBillingError) as vi:
        reg.record_arena_vote("p-pre", match["match_id"], "B")
    assert vi.value.code == "side_failed" and vi.value.status == 400
    voted = reg.record_arena_vote("p-pre", match["match_id"], "C")
    assert voted["winner_side"] == "C" and voted["winner_alias"] == "openai-brain"


def test_concurrent_vote_only_allows_one_winner(env):
    import concurrent.futures

    url, reg = env["url"], env["reg"]
    token = _account(reg, "acct-vote-race", tokens=5000)
    code, created, _ = _req(
        f"{url}/api/mesh/arena/match",
        {"models": ["gemini-brain", "claude-brain"], "prompt": "Race vote"},
        token=token,
    )
    assert code == 201
    mid = created["match"]["match_id"]
    for side, model in (("A", "gemini-brain"), ("B", "claude-brain")):
        assert _req(f"{url}/api/chat", {"model": model, "prompt": "Race vote", "arena": True,
                                        "match_id": mid, "arena_side": side}, token=token)[0] == 200

    def cast_vote(side):
        return _req(f"{url}/api/mesh/arena/vote", {"match_id": mid, "winner_side": side}, token=token)

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(cast_vote, ["A", "B", "A", "B", "A", "B", "A", "B"]))

    codes = [c for c, _, _ in results]
    assert codes.count(200) == 1
    assert codes.count(409) == 7
    assert all(b["code"] == "already_voted" for c, b, _ in results if c == 409)


def test_long_prompt_estimated_untruncated_and_invalid_max_tokens_400(env):
    url, reg = env["url"], env["reg"]
    # Long prompt (1200 chars -> ~308 prompt tokens + 512 = 820/side -> 1640 total).
    # Balance of 1200 covers 80-char truncated prompt (~1080 total) but NOT the full 1200-char prompt!
    token = _account(reg, "acct-longp", tokens=1200)
    long_prompt = "x" * 1200
    code, body, _ = _req(
        f"{url}/api/mesh/arena/match",
        {"models": ["gemini-brain", "claude-brain"], "prompt": long_prompt, "max_tokens": 512},
        token=token,
    )
    assert code == 402 and body["code"] == "insufficient_tokens"

    # Invalid non-int max_tokens on /api/chat returns 400 (not 500)
    tok2 = _account(reg, "acct-badmt", tokens=5000)
    c2, m2, _ = _req(f"{url}/api/mesh/arena/match", {"models": ["gemini-brain", "claude-brain"], "prompt": "hi"}, token=tok2)
    assert c2 == 201
    c_chat, b_chat, _ = _req(
        f"{url}/api/chat",
        {"model": "gemini-brain", "prompt": "hi", "arena": True,
         "match_id": m2["match"]["match_id"], "arena_side": "A", "max_tokens": "not-an-int"},
        token=tok2,
    )
    assert c_chat == 400 and b_chat["code"] == "invalid_max_tokens"


def test_stale_pending_match_hold_expires_after_300s(tmp_path):
    reg = PeerAccountRegistry(db_path=str(tmp_path / "stale.db"))
    reg.register_account("p-stale", "Stale", "+15615550177", "stale@example.com", initial_tokens=1200, initial_credit_usd=2.0)
    m1 = reg.create_arena_match("p-stale", models=["gemini-brain", "claude-brain"], prompt_preview="hi", max_tokens=512)
    # Active (<300s) hold blocks a second 1042-token match
    with pytest.raises(ArenaBillingError) as ei:
        reg.create_arena_match("p-stale", models=["gemini-brain", "claude-brain"], prompt_preview="hi", max_tokens=512)
    assert ei.value.code == "insufficient_tokens"

    # Backdate m1 created_at > 300s ago (abandoned match, no side in_flight)
    import time as _t
    with sqlite3.connect(reg.db_path) as conn:
        conn.execute("UPDATE arena_matches SET created_at = ? WHERE match_id = ?", (_t.time() - 301.0, m1["match_id"]))
        conn.commit()

    m2 = reg.create_arena_match("p-stale", models=["gemini-brain", "claude-brain"], prompt_preview="hi", max_tokens=512)
    assert m2["match_id"] != m1["match_id"]
    expired = reg.get_arena_match(m1["match_id"])
    assert expired["status"] == "failed"
    assert all(s["status"] == "failed" and s["reserved_tokens"] == 0 for s in expired["sides"].values())
