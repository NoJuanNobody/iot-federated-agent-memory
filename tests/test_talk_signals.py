import copy
import threading
from iot_federated_agent_memory.webrtc_relay import MAX_CHAT_HISTORY, WebRTCSignalingRelay


def _send_chat(
    relay: WebRTCSignalingRelay,
    sender_id: str = "alice",
    receiver_id: str = "*",
    room: str = "main",
    **payload,
):
    return relay.exchange_signal(
        sender_id=sender_id,
        receiver_id=receiver_id,
        signal_type="chat",
        sdp_or_candidate=payload,
        room=room,
    )


def _send_reaction(
    relay: WebRTCSignalingRelay,
    sender_id: str = "alice",
    room: str = "main",
    **payload,
):
    return relay.exchange_signal(
        sender_id=sender_id,
        receiver_id="*",
        signal_type="reaction",
        sdp_or_candidate=payload,
        room=room,
    )


def test_chat_history_preserves_metadata_reply_to_and_thread_id():
    relay = WebRTCSignalingRelay()
    reply_ref = {"msg_id": "m-0", "sender": "bob", "snippet": "original question"}
    sig = _send_chat(
        relay,
        sender_id="alice-peer",
        receiver_id="bob-peer",
        room="studio",
        channel="architecture",
        sender="Alice",
        recipient="Bob",
        text="See the updated diagram",
        msg_id="m-1",
        reply_to=reply_ref,
        thread_id="thread-42",
        timestamp=1700000000.5,
        custom_tag="design-review",
    )
    # Mutating caller dict after exchange must not corrupt stored reply_to
    reply_ref["snippet"] = "mutated"

    history = relay.get_chat_history(room="studio", channel="architecture")
    assert history["room"] == "studio"
    assert history["channel"] == "architecture"
    assert history["reactions"] == {}
    assert len(history["messages"]) == 1

    msg = history["messages"][0]
    assert msg["seq"] == sig["seq"]
    assert msg["room"] == "studio"
    assert msg["channel"] == "architecture"
    assert msg["from"] == "alice-peer"
    assert msg["to"] == "bob-peer"
    assert msg["sender"] == "Alice"
    assert msg["recipient"] == "Bob"
    assert msg["text"] == "See the updated diagram"
    assert msg["msg_id"] == "m-1"
    assert msg["reply_to"] == {"msg_id": "m-0", "sender": "bob", "snippet": "original question"}
    assert msg["thread_id"] == "thread-42"
    assert msg["timestamp"] == 1700000000.5
    assert msg["custom_tag"] == "design-review"

    # Server timestamp fallback when omitted; explicit 0 preserved
    _send_chat(relay, room="studio", channel="architecture", text="server ts", msg_id="m-2")
    _send_chat(relay, room="studio", channel="architecture", text="zero ts", msg_id="m-3", timestamp=0)
    msgs = relay.get_chat_history(room="studio", channel="architecture")["messages"]
    assert len(msgs) == 3
    assert isinstance(msgs[1]["timestamp"], float) and msgs[1]["timestamp"] > 0
    assert msgs[2]["timestamp"] == 0


def test_msg_id_deduplication_and_scoping():
    relay = WebRTCSignalingRelay()

    # Duplicate msg_id (including surrounding whitespace) deduplicated within (room, channel)
    _send_chat(relay, room="main", channel="general", msg_id="dup-1", text="first")
    _send_chat(relay, room="main", channel="general", msg_id="  dup-1  ", text="retry")

    # Absent, None, empty, and whitespace msg_id values are NOT deduplicated
    _send_chat(relay, room="main", channel="general", text="no-id-1")
    _send_chat(relay, room="main", channel="general", text="no-id-2")
    _send_chat(relay, room="main", channel="general", msg_id=None, text="none-1")
    _send_chat(relay, room="main", channel="general", msg_id=None, text="none-2")
    _send_chat(relay, room="main", channel="general", msg_id="", text="empty-1")
    _send_chat(relay, room="main", channel="general", msg_id="   ", text="ws-1")

    general_msgs = relay.get_chat_history(room="main", channel="general")["messages"]
    assert [m["text"] for m in general_msgs] == [
        "first",
        "no-id-1",
        "no-id-2",
        "none-1",
        "none-2",
        "empty-1",
        "ws-1",
    ]
    assert general_msgs[0]["msg_id"] == "dup-1"
    assert all(m["msg_id"] is None for m in general_msgs[1:])

    # Same msg_id in a different channel or different room is NOT deduplicated
    _send_chat(relay, room="main", channel="random", msg_id="dup-1", text="other-channel")
    _send_chat(relay, room="other-room", channel="general", msg_id="dup-1", text="other-room")

    assert [m["text"] for m in relay.get_chat_history(room="main", channel="random")["messages"]] == ["other-channel"]
    assert [m["text"] for m in relay.get_chat_history(room="other-room", channel="general")["messages"]] == [
        "other-room"
    ]


def test_reaction_add_remove_toggle_and_cleanup():
    relay = WebRTCSignalingRelay()
    _send_chat(relay, room="main", channel="general", msg_id="m-10", text="hello")

    # Add & idempotency
    _send_reaction(relay, sender_id="alice-id", msg_id="m-10", emoji="🔥", action="add", sender="alice")
    _send_reaction(relay, sender_id="alice-id", msg_id="m-10", emoji="🔥", action="ADD", sender="alice")
    _send_reaction(relay, sender_id="bob-id", msg_id="m-10", emoji="🔥", sender="bob")  # default action="add"
    # Fallback to sender_id when payload.sender omitted
    _send_reaction(relay, sender_id="carol-id", msg_id="m-10", emoji="👍")

    reactions = relay.get_chat_history()["reactions"]
    assert reactions == {"m-10": {"🔥": 2, "👍": 1}}

    # Remove non-existent msg_id / emoji / non-reacting sender is safe no-op
    _send_reaction(relay, sender_id="dave", msg_id="missing", emoji="🔥", action="remove")
    _send_reaction(relay, sender_id="dave", msg_id="m-10", emoji="🚀", action="remove")
    _send_reaction(relay, sender_id="dave", msg_id="m-10", emoji="🔥", action="remove")
    assert relay.get_chat_history()["reactions"] == {"m-10": {"🔥": 2, "👍": 1}}

    # Remove existing sender decrements, removing last sender cleans up emoji & msg_id
    _send_reaction(relay, sender_id="alice-id", msg_id="m-10", emoji="🔥", action="remove", sender="alice")
    assert relay.get_chat_history()["reactions"] == {"m-10": {"🔥": 1, "👍": 1}}

    _send_reaction(relay, sender_id="bob-id", msg_id="m-10", emoji="🔥", action="Remove", sender="bob")
    assert relay.get_chat_history()["reactions"] == {"m-10": {"👍": 1}}

    _send_reaction(relay, sender_id="carol-id", msg_id="m-10", emoji="👍", action="remove")
    assert relay.get_chat_history()["reactions"] == {}

    # Toggle on / off / on across multiple senders
    _send_reaction(relay, sender_id="alice", msg_id="m-10", emoji="🎉", action="toggle")
    _send_reaction(relay, sender_id="bob", msg_id="m-10", emoji="🎉", action="ToGgLe")
    assert relay.get_chat_history()["reactions"] == {"m-10": {"🎉": 2}}

    _send_reaction(relay, sender_id="alice", msg_id="m-10", emoji="🎉", action="toggle")
    assert relay.get_chat_history()["reactions"] == {"m-10": {"🎉": 1}}

    _send_reaction(relay, sender_id="bob", msg_id="m-10", emoji="🎉", action="toggle")
    assert relay.get_chat_history()["reactions"] == {}

    _send_reaction(relay, sender_id="alice", msg_id="m-10", emoji="🎉", action="toggle")
    assert relay.get_chat_history()["reactions"] == {"m-10": {"🎉": 1}}

    # Room/channel isolation for reactions
    _send_reaction(relay, sender_id="alice", room="main", channel="dev", msg_id="m-10", emoji="✅", action="add")
    _send_reaction(relay, sender_id="alice", room="lab", channel="general", msg_id="m-10", emoji="🧪", action="add")
    assert relay.get_chat_history(room="main", channel="general")["reactions"] == {"m-10": {"🎉": 1}}
    assert relay.get_chat_history(room="main", channel="dev")["reactions"] == {"m-10": {"✅": 1}}
    assert relay.get_chat_history(room="lab", channel="general")["reactions"] == {"m-10": {"🧪": 1}}


def test_ring_buffer_200_cap_eviction_and_dedup_after_eviction():
    assert MAX_CHAT_HISTORY == 200
    assert WebRTCSignalingRelay.MAX_CHAT_HISTORY == 200

    relay = WebRTCSignalingRelay()
    # Attach a reaction to the earliest message m-0 and a newer message m-200
    _send_chat(relay, msg_id="m-0", text="msg-0")
    _send_reaction(relay, sender_id="alice", msg_id="m-0", emoji="❤️", action="add")

    for i in range(1, 250):
        _send_chat(relay, msg_id=f"m-{i}", text=f"msg-{i}")
        if i == 200:
            _send_reaction(relay, sender_id="bob", msg_id="m-200", emoji="👍", action="add")

    hist = relay.get_chat_history(limit=500)
    msgs = hist["messages"]
    assert len(msgs) == 200
    assert msgs[0]["msg_id"] == "m-50"
    assert msgs[-1]["msg_id"] == "m-249"
    # Evicted m-0's reaction must be cleaned up; active m-200's reaction must remain
    assert "m-0" not in hist["reactions"]
    assert hist["reactions"] == {"m-200": {"👍": 1}}

    # Resending an active msg_id (m-200) is deduplicated
    _send_chat(relay, msg_id="m-200", text="duplicate-200")
    msgs_after_dup = relay.get_chat_history(limit=500)["messages"]
    assert len(msgs_after_dup) == 200
    assert msgs_after_dup[-1]["msg_id"] == "m-249"

    # Resending an evicted msg_id (m-0) is allowed because evicted IDs are discarded
    _send_chat(relay, msg_id="m-0", text="re-sent-0")
    msgs_after_evict = relay.get_chat_history(limit=500)["messages"]
    assert len(msgs_after_evict) == 200
    assert msgs_after_evict[0]["msg_id"] == "m-51"
    assert msgs_after_evict[-1]["msg_id"] == "m-0"
    assert msgs_after_evict[-1]["text"] == "re-sent-0"


def test_room_channel_isolation_and_defaults():
    relay = WebRTCSignalingRelay()

    # Omitted, empty, and whitespace room/channel normalize to ("main", "general")
    _send_chat(relay, room="main", text="default-both")
    _send_chat(relay, room="", channel="", text="empty-both")
    _send_chat(relay, room="   ", channel="   ", text="ws-both")
    _send_chat(relay, room=None, channel=None, text="none-both")

    _send_chat(relay, room="main", channel="ops", text="ops-msg")
    _send_chat(relay, room="lab", channel="general", text="lab-msg")

    main_gen = relay.get_chat_history()
    assert main_gen["room"] == "main"
    assert main_gen["channel"] == "general"
    assert [m["text"] for m in main_gen["messages"]] == [
        "default-both",
        "empty-both",
        "ws-both",
        "none-both",
    ]
    assert all(m["room"] == "main" and m["channel"] == "general" for m in main_gen["messages"])

    assert [m["text"] for m in relay.get_chat_history(room="main", channel="ops")["messages"]] == ["ops-msg"]
    assert [m["text"] for m in relay.get_chat_history(room="lab", channel="general")["messages"]] == ["lab-msg"]
    assert relay.get_chat_history(room="unknown", channel="empty") == {
        "room": "unknown",
        "channel": "empty",
        "messages": [],
        "reactions": {},
    }


def test_get_chat_history_limit_slicing():
    relay = WebRTCSignalingRelay()
    for i in range(120):
        _send_chat(relay, msg_id=f"id-{i}", text=f"m-{i}")

    assert [m["text"] for m in relay.get_chat_history(limit=10)["messages"]] == [f"m-{i}" for i in range(110, 120)]
    assert [m["text"] for m in relay.get_chat_history(limit=100)["messages"]] == [f"m-{i}" for i in range(20, 120)]
    assert len(relay.get_chat_history(limit=500)["messages"]) == 120
    assert relay.get_chat_history(limit=0)["messages"] == []
    assert relay.get_chat_history(limit=-5)["messages"] == []
    assert len(relay.get_chat_history(limit=None)["messages"]) == 100
    assert len(relay.get_chat_history(limit="invalid")["messages"]) == 100
    assert len(relay.get_chat_history(limit=False)["messages"]) == 100


def test_ephemeral_typing_ink_stroke_and_webrtc_passthrough():
    relay = WebRTCSignalingRelay()
    relay.register_peer("alice", "Alice", room="main")
    relay.register_peer("bob", "Bob", room="main")

    typing_sig = relay.exchange_signal(
        sender_id="alice",
        receiver_id="*",
        signal_type="typing",
        sdp_or_candidate={"channel": "general", "recipient": "*", "sender": "alice", "is_typing": True},
        room="main",
    )
    ink_sig = relay.exchange_signal(
        sender_id="alice",
        receiver_id="*",
        signal_type="ink_stroke",
        sdp_or_candidate={"points": [[0.1, 0.2], [0.4, 0.8]], "color": "#16a34a", "sender": "alice", "ttl_ms": 3500},
        room="main",
    )
    offer_sig = relay.exchange_signal(
        sender_id="alice",
        receiver_id="bob",
        signal_type="offer",
        sdp_or_candidate={"sdp": "v=0..."},
        room="main",
    )
    chat_sig = _send_chat(relay, sender_id="alice", msg_id="c-1", text="persisted chat")

    polled = relay.poll_signals(receiver_id="bob", room="main", since_seq=0)
    polled_types = [s["type"] for s in polled["signals"]]
    assert polled_types == ["typing", "ink_stroke", "offer", "chat"]
    assert [s["seq"] for s in polled["signals"]] == [
        typing_sig["seq"],
        ink_sig["seq"],
        offer_sig["seq"],
        chat_sig["seq"],
    ]
    assert [s["type"] for s in relay.signaling_messages] == ["typing", "ink_stroke", "offer", "chat"]

    hist = relay.get_chat_history(room="main", channel="general")
    assert len(hist["messages"]) == 1
    assert hist["messages"][0]["msg_id"] == "c-1"
    assert hist["messages"][0]["text"] == "persisted chat"


def test_non_dict_payload_resilience_and_snapshot_immutability():
    relay = WebRTCSignalingRelay()

    # String, None, and non-dict payloads must not raise
    relay.exchange_signal("alice", "*", "chat", "plain string message", room="main")
    relay.exchange_signal("alice", "*", "chat", None, room="main")
    relay.exchange_signal("alice", "*", "chat", 12345, room="main")
    relay.exchange_signal("alice", "*", "reaction", "not-a-dict", room="main")
    relay.exchange_signal("alice", "*", "reaction", {"msg_id": "", "emoji": "👍"}, room="main")
    relay.exchange_signal("alice", "*", "reaction", {"msg_id": "m-1", "emoji": "   "}, room="main")

    _send_chat(
        relay,
        msg_id="m-nested",
        text="original",
        reply_to={"msg_id": "m-0", "meta": {"nested": [1, 2]}},
    )
    _send_reaction(relay, sender_id="alice", msg_id="m-nested", emoji="👍", action="add")

    snapshot = relay.get_chat_history()
    assert [m["text"] for m in snapshot["messages"]] == [
        "plain string message",
        "",
        "12345",
        "original",
    ]
    assert snapshot["reactions"] == {"m-nested": {"👍": 1}}

    # Mutate returned snapshot aggressively
    snapshot_copy = copy.deepcopy(snapshot)
    snapshot["messages"][3]["text"] = "tampered"
    snapshot["messages"][3]["reply_to"]["meta"]["nested"].append(999)
    snapshot["messages"].clear()
    snapshot["reactions"]["m-nested"]["👍"] = 999
    snapshot["reactions"]["fake"] = {"🔥": 10}

    fresh = relay.get_chat_history()
    assert fresh == snapshot_copy


def test_concurrent_chat_reactions_and_history_thread_safety():
    relay = WebRTCSignalingRelay()
    errors = []

    def worker(tid: int):
        try:
            for i in range(40):
                mid = f"t-{tid}-{i}"
                _send_chat(relay, sender_id=f"peer-{tid}", msg_id=mid, text=f"hello {mid}")
                # Retry same msg_id immediately
                _send_chat(relay, sender_id=f"peer-{tid}", msg_id=mid, text=f"retry {mid}")
                _send_reaction(relay, sender_id=f"peer-{tid}", msg_id=mid, emoji="👍", action="add")
                relay.exchange_signal(
                    sender_id=f"peer-{tid}",
                    receiver_id="*",
                    signal_type="typing",
                    sdp_or_candidate={"is_typing": True},
                )
                if i % 10 == 0:
                    relay.get_chat_history(limit=50)
        except Exception as exc:  # pragma: no cover - failure path
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(t,)) for t in range(5)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()

    assert errors == []
    # 5 threads * 40 unique messages = 200 total unique messages (exact buffer cap)
    hist = relay.get_chat_history(limit=300)
    assert len(hist["messages"]) == 200
    assert len({m["msg_id"] for m in hist["messages"]}) == 200
    assert len(hist["reactions"]) == 200
    assert all(counts == {"👍": 1} for counts in hist["reactions"].values())
