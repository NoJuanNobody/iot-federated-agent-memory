"""WebRTC UDP Peer Video, Voice & Screensharing Signaling Relay Service."""

from __future__ import annotations

import copy
import threading
import time
from collections import deque
from dataclasses import dataclass, asdict
from typing import Any, Deque, Dict, List, Optional, Set, Tuple

MAX_CHAT_HISTORY: int = 200


@dataclass
class PeerSession:
    peer_id: str
    display_name: str
    udp_address: str = "redacted"
    udp_port: int = 50000
    connected_at: float = 0.0
    last_seen: float = 0.0
    active_stream: bool = True
    room: str = "main"
    has_video: bool = False
    has_audio: bool = False
    has_screen: bool = False

    def to_dict(self, now: Optional[float] = None, stale_after: float = 60.0) -> Dict[str, Any]:
        ts = time.time() if now is None else now
        seen = self.last_seen or self.connected_at or 0.0
        has_live_media = bool(self.has_video or self.has_audio or self.has_screen)
        is_online = bool(self.active_stream and (seen <= 0.0 or (ts - seen) <= stale_after))
        data = asdict(self)
        data["last_seen"] = seen
        data["is_online"] = is_online
        data["has_live_media"] = has_live_media
        return data


class WebRTCSignalingRelay:
    """Manages WebRTC SDP offers/answers, ICE candidates, rooms, and low-latency UDP streams."""

    MAX_CHAT_HISTORY: int = MAX_CHAT_HISTORY

    def __init__(self, stale_after: float = 60.0, max_chat_history: int = MAX_CHAT_HISTORY):
        self._lock = threading.Lock()
        self.peers: Dict[str, PeerSession] = {}
        self.signaling_messages: List[Dict[str, Any]] = []
        self._next_seq: int = 1
        self.stale_after: float = float(stale_after)
        self.max_chat_history: int = max(1, int(max_chat_history))
        self._chat_history: Dict[Tuple[str, str], Deque[Dict[str, Any]]] = {}
        self._chat_msg_ids: Dict[Tuple[str, str], Set[str]] = {}
        self._chat_reactions: Dict[Tuple[str, str], Dict[str, Dict[str, Set[str]]]] = {}

    @staticmethod
    def _normalize_room(room: Optional[str]) -> str:
        if room is None:
            return "main"
        cleaned = str(room).strip()
        return cleaned or "main"

    @staticmethod
    def _normalize_channel(channel: Optional[str]) -> str:
        if channel is None:
            return "general"
        cleaned = str(channel).strip()
        return cleaned or "general"

    @staticmethod
    def _normalize_msg_id(raw_msg_id: Any) -> Optional[str]:
        if raw_msg_id is None:
            return None
        cleaned = str(raw_msg_id).strip()
        return cleaned or None

    def _serialize_peers(self, now: float, room: Optional[str] = None) -> List[Dict[str, Any]]:
        result: List[Dict[str, Any]] = []
        target_room = self._normalize_room(room) if room is not None else None
        for p in self.peers.values():
            if not p.active_stream:
                continue
            if target_room is not None and p.room != target_room:
                continue
            serialized = p.to_dict(now=now, stale_after=self.stale_after)
            if serialized["is_online"]:
                result.append(serialized)
        return result

    def register_peer(
        self,
        peer_id: str,
        display_name: str,
        udp_address: str = "redacted",
        udp_port: int = 50000,
        room: str = "main",
        has_video: bool = False,
        has_audio: bool = False,
        has_screen: bool = False,
    ) -> PeerSession:
        with self._lock:
            now = time.time()
            # Privacy Guard: Never store or expose raw client IP addresses in PeerSession
            session = PeerSession(
                peer_id=peer_id,
                display_name=display_name,
                udp_address="redacted",
                udp_port=int(udp_port),
                connected_at=now,
                last_seen=now,
                active_stream=True,
                room=self._normalize_room(room),
                has_video=bool(has_video),
                has_audio=bool(has_audio),
                has_screen=bool(has_screen),
            )
            self.peers[peer_id] = session
            return session

    def leave_peer(self, peer_id: str) -> bool:
        with self._lock:
            if peer_id in self.peers:
                self.peers[peer_id].active_stream = False
                return True
            return False

    def touch_peer(self, peer_id: str) -> None:
        with self._lock:
            if peer_id in self.peers and self.peers[peer_id].active_stream:
                self.peers[peer_id].last_seen = time.time()

    def _record_chat_message(
        self,
        seq: int,
        now: float,
        sender_id: str,
        receiver_id: str,
        room_key: str,
        sdp_or_candidate: Any,
    ) -> None:
        if isinstance(sdp_or_candidate, dict):
            payload_dict = sdp_or_candidate
            raw_text = payload_dict.get("text")
            if raw_text is None:
                raw_text = payload_dict.get("message", "")
            text = "" if raw_text is None else str(raw_text)
        elif isinstance(sdp_or_candidate, str):
            payload_dict = {}
            text = sdp_or_candidate
        else:
            payload_dict = {}
            text = "" if sdp_or_candidate is None else str(sdp_or_candidate)

        channel_key = self._normalize_channel(payload_dict.get("channel"))
        key = (room_key, channel_key)
        norm_msg_id = self._normalize_msg_id(payload_dict.get("msg_id"))

        buf = self._chat_history.setdefault(key, deque())
        seen_ids = self._chat_msg_ids.setdefault(key, set())
        if norm_msg_id is not None and norm_msg_id in seen_ids:
            return

        raw_sender = payload_dict.get("sender")
        sender = (str(raw_sender).strip() if raw_sender is not None else "") or sender_id
        raw_recipient = payload_dict.get("recipient")
        recipient = (str(raw_recipient).strip() if raw_recipient is not None else "") or receiver_id
        raw_ts = payload_dict.get("timestamp")
        entry_timestamp = raw_ts if raw_ts is not None and raw_ts != "" else now

        entry = copy.deepcopy(payload_dict)
        entry.update(
            {
                "seq": seq,
                "room": room_key,
                "channel": channel_key,
                "from": sender_id,
                "to": receiver_id,
                "type": "chat",
                "sender": sender,
                "recipient": recipient,
                "text": text,
                "msg_id": norm_msg_id,
                "reply_to": copy.deepcopy(payload_dict.get("reply_to")),
                "thread_id": payload_dict.get("thread_id"),
                "timestamp": entry_timestamp,
            }
        )

        while len(buf) >= self.max_chat_history:
            evicted = buf.popleft()
            evicted_id = evicted.get("msg_id")
            if evicted_id:
                seen_ids.discard(evicted_id)
                ch_reacts = self._chat_reactions.get(key)
                if ch_reacts is not None:
                    ch_reacts.pop(evicted_id, None)
                    if not ch_reacts:
                        self._chat_reactions.pop(key, None)

        buf.append(entry)
        if norm_msg_id is not None:
            seen_ids.add(norm_msg_id)

    def _record_reaction(
        self,
        sender_id: str,
        room_key: str,
        sdp_or_candidate: Any,
    ) -> None:
        if not isinstance(sdp_or_candidate, dict):
            return
        payload_dict = sdp_or_candidate
        target_msg_id = self._normalize_msg_id(payload_dict.get("msg_id"))
        raw_emoji = payload_dict.get("emoji")
        emoji = str(raw_emoji).strip() if raw_emoji is not None else ""
        raw_reactor = payload_dict.get("sender")
        reactor = (str(raw_reactor).strip() if raw_reactor is not None else "") or (
            str(sender_id).strip() if sender_id is not None else ""
        )
        if not target_msg_id or not emoji or not reactor:
            return

        channel_key = self._normalize_channel(payload_dict.get("channel"))
        key = (room_key, channel_key)
        raw_action = payload_dict.get("action")
        action = (str(raw_action).strip().lower() if raw_action is not None else "") or "add"

        if action == "add":
            ch_reacts = self._chat_reactions.setdefault(key, {})
            msg_reacts = ch_reacts.setdefault(target_msg_id, {})
            senders = msg_reacts.setdefault(emoji, set())
            senders.add(reactor)
        elif action == "remove":
            ch_reacts = self._chat_reactions.get(key)
            if ch_reacts is not None:
                msg_reacts = ch_reacts.get(target_msg_id)
                if msg_reacts is not None:
                    senders = msg_reacts.get(emoji)
                    if senders is not None:
                        senders.discard(reactor)
                        if not senders:
                            msg_reacts.pop(emoji, None)
                        if not msg_reacts:
                            ch_reacts.pop(target_msg_id, None)
                        if not ch_reacts:
                            self._chat_reactions.pop(key, None)
        elif action == "toggle":
            ch_reacts = self._chat_reactions.setdefault(key, {})
            msg_reacts = ch_reacts.setdefault(target_msg_id, {})
            senders = msg_reacts.setdefault(emoji, set())
            if reactor in senders:
                senders.remove(reactor)
            else:
                senders.add(reactor)
            if not senders:
                msg_reacts.pop(emoji, None)
            if not msg_reacts:
                ch_reacts.pop(target_msg_id, None)
            if not ch_reacts:
                self._chat_reactions.pop(key, None)

    def exchange_signal(
        self,
        sender_id: str,
        receiver_id: str,
        signal_type: str,
        sdp_or_candidate: Dict[str, Any],
        room: str = "main",
    ) -> Dict[str, Any]:
        with self._lock:
            now = time.time()
            room_key = self._normalize_room(room)
            if sender_id in self.peers and self.peers[sender_id].active_stream:
                self.peers[sender_id].last_seen = now
            seq = self._next_seq
            self._next_seq += 1
            msg = {
                "seq": seq,
                "from": sender_id,
                "to": receiver_id,
                "room": room_key,
                "type": signal_type,  # "offer", "answer", "candidate", "hangup", "ping", "pong", "chat", "reaction", "typing", "ink_stroke"
                "payload": sdp_or_candidate,
                "timestamp": now,
            }
            self.signaling_messages.append(msg)
            # Keep bounded buffer of recent 1000 signaling messages
            if len(self.signaling_messages) > 1000:
                self.signaling_messages = self.signaling_messages[-1000:]

            if signal_type == "chat":
                self._record_chat_message(
                    seq=seq,
                    now=now,
                    sender_id=sender_id,
                    receiver_id=receiver_id,
                    room_key=room_key,
                    sdp_or_candidate=sdp_or_candidate,
                )
            elif signal_type == "reaction":
                self._record_reaction(
                    sender_id=sender_id,
                    room_key=room_key,
                    sdp_or_candidate=sdp_or_candidate,
                )

            return msg

    def get_chat_history(
        self,
        room: str = "main",
        channel: str = "general",
        limit: int = 100,
    ) -> Dict[str, Any]:
        room_key = self._normalize_room(room)
        channel_key = self._normalize_channel(channel)
        if limit is None or isinstance(limit, bool):
            limit_val = 100
        else:
            try:
                limit_val = int(limit)
            except (TypeError, ValueError):
                limit_val = 100

        with self._lock:
            key = (room_key, channel_key)
            buf = self._chat_history.get(key)
            if not buf or limit_val <= 0:
                messages: List[Dict[str, Any]] = []
            else:
                items = list(buf)[-limit_val:]
                messages = [copy.deepcopy(m) for m in items]

            raw_reactions = self._chat_reactions.get(key) or {}
            reactions: Dict[str, Dict[str, int]] = {}
            for mid, emoji_map in raw_reactions.items():
                counts = {em: len(senders) for em, senders in emoji_map.items() if senders}
                if counts:
                    reactions[mid] = counts

            return {
                "room": room_key,
                "channel": channel_key,
                "messages": messages,
                "reactions": copy.deepcopy(reactions),
            }

    def poll_signals(
        self,
        receiver_id: str,
        room: str = "main",
        since_seq: int = 0,
    ) -> Dict[str, Any]:
        """Return queued SDP offers/answers and ICE candidates for receiver_id or broadcast in room."""
        with self._lock:
            now = time.time()
            room_key = self._normalize_room(room)
            if receiver_id in self.peers and self.peers[receiver_id].active_stream:
                self.peers[receiver_id].last_seen = now
            matched = [
                m
                for m in self.signaling_messages
                if m["seq"] > since_seq
                and m.get("from") != receiver_id
                and m.get("room", "main") == room_key
                and (m.get("to") in (receiver_id, "*", "room", None, ""))
            ]
            latest_seq = self._next_seq - 1
            room_peers = self._serialize_peers(now=now, room=room_key)
            return {
                "room": room_key,
                "receiver_id": receiver_id,
                "latest_seq": latest_seq,
                "signals": matched,
                "peers": room_peers,
            }

    def get_room_peers(self, room: str = "main") -> List[Dict[str, Any]]:
        with self._lock:
            return self._serialize_peers(now=time.time(), room=self._normalize_room(room))

    def get_active_streams(self) -> List[Dict[str, Any]]:
        with self._lock:
            return self._serialize_peers(now=time.time(), room=None)
