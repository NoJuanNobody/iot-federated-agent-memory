"""
TinCan Client & Relay CLI Interface.

Supports:
  whoami                    Inspect local cryptographic identity and address
  send <recipient> <msg>    Encrypt, sign, and post sealed ciphertext to relay
  read [--since <seq>]      Fetch inbox, decrypt using private key, verify signatures
  contacts                  List pinned contacts (TOFU)
  add-contact <alias> <tc>  Pin a trusted contact address
  mcp                       Run standard MCP stdio server
  serve [--port 8080]       Run standalone TinCan Blind Relay server
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import uuid
from typing import List, Optional

from .tincan_mcp import TinCanMCPClient, run_stdio_server
from .tincan_relay import TinCanBlindRelay


def _get_cli_space_manager():
    try:
        from .agent_space import AgentSpaceManager
        return AgentSpaceManager()
    except Exception:
        pass
    proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if proj_root not in sys.path:
        sys.path.insert(0, proj_root)
    try:
        import server
        return server._get_space_manager()
    except Exception as exc:
        raise RuntimeError(f"Could not load AgentSpaceManager: {exc}")


def main(argv: Optional[List[str]] = None) -> int:
    import time
    if argv is None:
        argv = sys.argv[1:]

    parser = argparse.ArgumentParser(
        prog="tincan",
        description="TinCan Agent-to-Agent Encrypted Messaging & Blind Relay CLI",
    )
    parser.add_argument("--dir", default=None, help="Directory for identities & contacts (~/.tin-can)")
    parser.add_argument(
        "--relay",
        default=os.environ.get("TINCAN_RELAY", "https://iot-federated-agent-memory-production.up.railway.app"),
        help="Relay server URL (default: live Railway production relay)",
    )
    parser.add_argument("--as", dest="alias", default="default", help="Identity alias to use (default: 'default')")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    subparsers = parser.add_subparsers(dest="command", help="TinCan commands")

    # whoami
    who_p = subparsers.add_parser("whoami", help="Display current local identity and TinCan address")
    who_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # register
    reg_p = subparsers.add_parser("register", help="Register a username and create an account to receive token credits")
    reg_p.add_argument("--username", "-u", help="Desired username / display name")
    reg_p.add_argument("--email", "-e", help="Account email address for billing receipts")
    reg_p.add_argument("--phone", "-p", default="", help="Contact phone number (optional)")
    reg_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # send
    send_parser = subparsers.add_parser("send", help="Send sealed message to a recipient address or contact alias")
    send_parser.add_argument("recipient", help="Recipient TinCan address (tc:...) or contact alias")
    send_parser.add_argument("message", help="Message text to send")
    send_parser.add_argument("--speak", action="store_true", help="Request vocalization via TTS")
    send_parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # read
    read_parser = subparsers.add_parser("read", help="Fetch and decrypt inbox messages")
    read_parser.add_argument("--since", type=int, default=0, help="Fetch messages after this sequence number")
    read_parser.add_argument("--timeout", type=float, default=0.0, help="Long-poll timeout in seconds")
    read_parser.add_argument("--speak", action="store_true", help="Speak all unread messages aloud via TTS")
    read_parser.add_argument("--no-speak", action="store_true", help="Disable automatic TTS vocalization")
    read_parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # say (local + remote voice TTS)
    say_p = subparsers.add_parser("say", help="Speak text aloud via Kokoro TTS and optionally send spoken message to a peer")
    say_p.add_argument("text", help="Text to vocalize")
    say_p.add_argument("--voice", default=None, help="Optional voice name (e.g. bella, michael)")
    say_p.add_argument("--to", default=None, help="Optional recipient alias or tc: address to also send spoken message")
    say_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # call / video (live WebRTC video, voice & screenshare room)
    for call_cmd in ("call", "video"):
        call_p = subparsers.add_parser(call_cmd, help="Launch live WebRTC Video, Voice & Screenshare call room")
        call_p.add_argument("recipient", nargs="?", default=None, help="Optional contact alias or tc: address to invite")
        call_p.add_argument("--room", default="main", help="WebRTC room name (default: main)")
        call_p.add_argument("--voice-only", action="store_true", help="Start in voice-only microphone mode")
        call_p.add_argument("--screen", action="store_true", help="Start with desktop screenshare enabled")
        call_p.add_argument("--no-browser", action="store_true", help="Do not automatically open local browser")
        call_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # contacts
    contacts_p = subparsers.add_parser("contacts", help="List pinned contacts")
    contacts_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # add-contact
    add_parser = subparsers.add_parser("add-contact", help="Pin a contact's public key (TOFU) with optional Mentor/Mentee role")
    add_parser.add_argument("alias", help="Human-readable alias name")
    add_parser.add_argument("address", help="TinCan address (tc:<52 base32 chars>)")
    add_parser.add_argument("--role", default="peer", choices=["admin", "moderator", "mentor", "mentee", "peer"], help="Relationship role (admin, moderator, mentor, mentee, peer)")
    add_parser.add_argument("--allow-voice", action="store_true", help="Pre-approve live TTS voice coaching from this Mentor")
    add_parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # mentor (Mentor-Mentee coaching, guidance & hand-raise protocol)
    mentor_p = subparsers.add_parser("mentor", help="Manage Mentor-Mentee relationships, guided walkthroughs, and hand-raises")
    mentor_p.add_argument("action", nargs="?", default="status", choices=["status", "set", "guide", "hand"], help="Action (status, set, guide, hand)")
    mentor_p.add_argument("target", nargs="?", default=None, help="Contact alias (for 'set'/'guide') or topic (for 'hand')")
    mentor_p.add_argument("message", nargs="?", default=None, help="Guidance instruction or URL (for 'guide')")
    mentor_p.add_argument("--role", default="mentor", choices=["mentor", "mentee", "peer"], help="Role to assign when using 'set'")
    mentor_p.add_argument("--allow-voice", action="store_true", help="Allow trusted Mentor voice coaching to play without gating")
    mentor_p.add_argument("--gate-voice", action="store_true", help="Require explicit approval gate for Mentor voice coaching")
    mentor_p.add_argument("--speak", action="store_true", help="Attach spoken TTS coaching flag when sending 'guide'")
    mentor_p.add_argument("--mentor", default=None, help="Specific Mentor alias to notify when raising 'hand'")
    mentor_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # mcp
    subparsers.add_parser("mcp", help="Start MCP server over stdio")

    # screensaver / start
    start_p = subparsers.add_parser("start", help="Launch the full terminal screensaver and live mesh dashboard")
    start_p.add_argument("--duration", type=float, default=None, help="Exit after N seconds")

    ss_p = subparsers.add_parser("screensaver", help="Alias for 'start'")
    ss_p.add_argument("--duration", type=float, default=None, help="Exit after N seconds")

    # chat / agent
    def _add_ai_target_args(p: argparse.ArgumentParser) -> None:
        p.add_argument(
            "--model",
            default=None,
            help="Model alias or provider/model ID (e.g. gemini-brain, ollama/qwen2.5:3b, owlchat/<model>, local/<model>)",
        )
        p.add_argument(
            "--local",
            action="store_true",
            help="Route directly to local Ollama / TINCAN_AI_BASE_URL instead of the remote relay",
        )
        p.add_argument(
            "--gateway",
            default="auto",
            choices=["auto", "relay", "ollama", "owlchat", "trussed", "local"],
            help="Inference gateway routing mode (default: auto)",
        )
        p.add_argument(
            "--base-url",
            dest="base_url",
            default=None,
            help="Custom OpenAI-compatible base URL (e.g. http://localhost:11434/v1, https://chat.hpc.fau.edu/openai, http://localhost:8000/v1)",
        )
        p.add_argument(
            "--api-key",
            dest="api_key",
            default=None,
            help="Explicit API key / bearer token for custom/FAU endpoints (prefer env vars over CLI flags)",
        )

    chat_p = subparsers.add_parser("chat", help="Start interactive agentic chat REPL (relay, local Ollama, FAU OwlChat/Trussed, or custom OpenAI-compat)")
    chat_p.add_argument("prompt", nargs="?", default=None, help="Single-shot prompt to send to the agent")
    _add_ai_target_args(chat_p)

    agent_p = subparsers.add_parser("ask", help="Single-shot query to the TinCan Agent")
    agent_p.add_argument("prompt", help="Prompt question for the agent")
    _add_ai_target_args(agent_p)

    # actions / accessibility queue
    act_p = subparsers.add_parser("actions", help="List and review incoming actions queued for approval (Accessibility Gate)")
    act_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    run_act_p = subparsers.add_parser("trigger", help="Approve and trigger an incoming queued action (e.g. 'tincan trigger 1')")
    run_act_p.add_argument("action", help="Sequence number or action ID to execute")
    run_act_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    dismiss_act_p = subparsers.add_parser("dismiss", help="Dismiss a queued action without executing")
    dismiss_act_p.add_argument("action", help="Sequence number or action ID to dismiss")

    # serve
    serve_parser = subparsers.add_parser("serve", help="Run local standalone TinCan Blind Relay")
    serve_parser.add_argument("--port", type=int, default=8080, help="Port to listen on (default: 8080)")
    serve_parser.add_argument("--db", default=":memory:", help="SQLite database path (default: :memory:)")

    # os (AI-246: launch local Mesh OS node & browser app window)
    os_parser = subparsers.add_parser("os", help="Start the local offline-ready TinCan Mesh OS node and open it in a browser app window")
    os_parser.add_argument("--port", type=int, default=0, help="Preferred loopback port on 127.0.0.1 (0 = auto free port)")
    os_parser.add_argument("--data-dir", default=None, help="Local node data directory (default: ~/.tincan/node_data)")
    os_parser.add_argument("--status", action="store_true", help="Show status of the local TinCan OS node")
    os_parser.add_argument("--stop", action="store_true", help="Stop the running local TinCan OS node")
    os_parser.add_argument("--no-open", action="store_true", help="Start the local node without opening a browser window")
    os_parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # open (AI-246: open a specific Mesh OS app window against the local node)
    open_parser = subparsers.add_parser("open", help="Open a specific TinCan Mesh OS app (board, space, terminal, arena, node-studio, ...) in its own window")
    open_parser.add_argument("app", nargs="?", default=None, help="App slug or alias (omit to open full desktop)")
    open_parser.add_argument("--list", action="store_true", help="List all available app window slugs and routes")
    open_parser.add_argument("--url", default=None, help="Override base URL instead of auto-starting the local node")
    open_parser.add_argument("--no-open", action="store_true", help="Resolve URL without launching a browser window")
    open_parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # playlist
    pl_parser = subparsers.add_parser("playlist", help="Manage the Relay Video Channel & Collection Playlist")
    pl_parser.add_argument("action", nargs="?", default="list", choices=["list", "add", "remove"], help="Action (list, add, remove)")
    pl_parser.add_argument("target", nargs="?", default=None, help="TikTok URL, video ID, embed snippet, or item ID")
    pl_parser.add_argument("--title", default=None, help="Optional title for the video")
    pl_parser.add_argument("--category", default="spotlight", help="Category tag (instruction, ad, spotlight)")
    pl_parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # status / ping (check if a peer is on their computer)
    for st_cmd in ("status", "ping"):
        st_parser = subparsers.add_parser(st_cmd, help="Check if a peer is online / on their computer and inspect read receipts")
        st_parser.add_argument("peer", nargs="?", default="harper", help="Contact alias or tc: address (default: harper)")
        st_parser.add_argument("--mesh", action="store_true", help="Display all live website visitors and mesh nodes")
        st_parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # who / peers / mesh / roster (inspect who is on the website and connected to the mesh)
    for who_cmd in ("who", "peers", "mesh", "roster"):
        who_p = subparsers.add_parser(who_cmd, help="List who is currently on the relay website and connected to the mesh")
        who_p.add_argument("--room", default="main", help="Filter by room name (default: main)")
        who_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # admin (admin moderator commands)
    admin_p = subparsers.add_parser("admin", help="Admin moderator tools for TinCan mesh & relay")
    admin_sub = admin_p.add_subparsers(dest="admin_action", help="Admin actions")

    admin_who = admin_sub.add_parser("who", help="Inspect all website visitors and connected mesh peers")
    admin_who.add_argument("--room", default="main", help="Filter by room name (default: main)")
    admin_who.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    admin_kick = admin_sub.add_parser("kick", help="Kick / disconnect a peer or web client from the mesh")
    admin_kick.add_argument("peer", help="Peer ID to disconnect")
    admin_kick.add_argument("--room", default="main", help="Room name (default: main)")
    admin_kick.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    admin_bc = admin_sub.add_parser("broadcast", help="Broadcast a system-wide high-priority moderator announcement")
    admin_bc.add_argument("text", help="Announcement message")
    admin_bc.add_argument("--room", default="main", help="Room name (default: main)")
    admin_bc.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    admin_role = admin_sub.add_parser("role", help="Set role for self or a contact (admin, moderator, mentor, mentee, peer)")
    admin_role.add_argument("target", nargs="?", default="self", help="Contact alias or 'self' (default: self)")
    admin_role.add_argument("role_val", nargs="?", default="admin", help="Role (admin, moderator, mentor, mentee, peer)")
    admin_role.add_argument("--role", default=None, choices=["admin", "moderator", "mentor", "mentee", "peer"], help="Role to assign")
    admin_role.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # credits / cost (live OpenRouter & NanoGPT cost & credit dashboard)
    for cr_cmd in ("credits", "cost"):
        cr_parser = subparsers.add_parser(cr_cmd, help="Display live OpenRouter & NanoGPT account credits, spend, and per-model cost rates")
        cr_parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # models (browse OpenRouter, NanoGPT, local Ollama, FAU OwlChat & custom OpenAI-compat catalogs)
    models_p = subparsers.add_parser("models", help="List available OpenRouter, NanoGPT, local Ollama, OwlChat, and custom OpenAI-compat models")
    models_p.add_argument(
        "--gateway",
        default="all",
        choices=["all", "nanogpt", "openrouter", "ollama", "owlchat", "local"],
        help="Filter by gateway provider",
    )
    models_p.add_argument("--base-url", dest="base_url", default=None, help="Custom base URL when querying --gateway ollama|owlchat|local")
    models_p.add_argument("--api-key", dest="api_key", default=None, help="API key for --gateway owlchat|local")
    models_p.add_argument("--category", default=None, help="Filter by category substring (e.g. Uncensored, Private/TEE, Roleplay)")
    models_p.add_argument("--uncensored", action="store_true", help="Show only uncensored / abliterated / Heretic models")
    models_p.add_argument("--tee", action="store_true", help="Show only hardware-attested Private/TEE models")
    models_p.add_argument("--search", "-s", default=None, help="Filter models by ID or name substring")
    models_p.add_argument("--live", action="store_true", help="Fetch live public NanoGPT catalog (600+ models)")
    models_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # disconnect / leave / close
    for disc_cmd in ("disconnect", "leave", "close"):
        disc_parser = subparsers.add_parser(disc_cmd, help="Disconnect a peer node or close connection to WebRTC mesh room")
        disc_parser.add_argument("peer", nargs="?", help="Peer ID to disconnect (e.g. peer-2i6pm0, or default current identity)")
        disc_parser.add_argument("--room", default="main", help="WebRTC room name (default: main)")
        disc_parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # msg / broadcast (live room chat)
    for msg_cmd in ("msg", "broadcast"):
        msg_parser = subparsers.add_parser(msg_cmd, help="Broadcast a real-time message to all peers in a WebRTC room")
        msg_parser.add_argument("text", help="Message text to broadcast to peers")
        msg_parser.add_argument("--room", default="main", help="WebRTC room name (default: main)")
        msg_parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # upgrade
    upg_p = subparsers.add_parser("upgrade", help="Upgrade TinCan CLI and mesh bundles to the latest production release (Approval-Gated)")
    upg_p.add_argument("--yes", "-y", action="store_true", help="Approve upgrade non-interactively")

    # board (Cyberspace Discussion Board · GraphRAG + BM25)
    board_p = subparsers.add_parser("board", help="Cyberspace Discussion Board (Topics, @username/@agent tags, GraphRAG + BM25 search)")
    board_p.add_argument("board_action", nargs="?", default="list", choices=["list", "new", "reply", "search", "graph"], help="Board action")
    board_p.add_argument("target", nargs="?", default=None, help="Search query, Topic Title (for 'new'), or Topic ID (for 'reply')")
    board_p.add_argument("body", nargs="?", default=None, help="Topic body (for 'new') or reply text (for 'reply')")
    board_p.add_argument("--category", default="cyberspace", help="Topic category (default: cyberspace)")
    board_p.add_argument("--mode", default="hybrid", choices=["hybrid", "graphrag", "bm25"], help="Search retrieval mode (hybrid, graphrag, bm25)")
    board_p.add_argument("--username", "-u", default=None, help="Author @username handle")
    board_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # verify (Identity Verification Agent @verifier-agent)
    verify_p = subparsers.add_parser("verify", help="Identity Verification Agent (@verifier-agent) form dispatch and attestation")
    verify_p.add_argument("verify_action", nargs="?", default="status", choices=["status", "send-form", "submit"], help="Verification action")
    verify_p.add_argument("--peer", default=None, help="Target peer ID")
    verify_p.add_argument("--name", default=None, help="Full Legal Name (for 'submit')")
    verify_p.add_argument("--username", "-u", default=None, help="Cyberspace @username (for 'send-form' or 'submit')")
    verify_p.add_argument("--email", "-e", default=None, help="Contact Email (for 'submit')")
    verify_p.add_argument("--phone", "-p", default=None, help="Phone Number (for 'submit')")
    verify_p.add_argument("--role", default="FAU Graduate School / Academic", help="Affiliation / Role")
    verify_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # rodin (aliases ronin, 3d)
    for r_cmd in ("rodin", "ronin", "3d"):
        r_p = subparsers.add_parser(r_cmd, help="Hyper3D Rodin (Ronin) Generative 3D Mesh Engine & Asset Pipeline")
        r_p.add_argument("prompt_or_subcmd", nargs="?", default="", help="Prompt for 3D generation, or 'status' / 'balance'")
        r_p.add_argument("sub_arg", nargs="?", default=None, help="Subscription key if subcmd is 'status'")
        r_p.add_argument("--tier", default="Regular", choices=["Regular", "Sketch", "Detail", "Smooth"], help="Generation tier")
        r_p.add_argument("--format", default="glb", choices=["glb", "fbx", "obj", "usdz"], help="Output 3D mesh format")
        r_p.add_argument("--out", default=None, help="Local file path to save output mesh")
        r_p.add_argument("--space-path", default=None, help="Path inside .space VFS (e.g. /models3d/out.glb)")
        r_p.add_argument("--topic", default=None, help="Target topic ID if saving to topic space")
        r_p.add_argument("--user", default=None, help="Target peer ID if saving to user space")
        r_p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # space
    space_p = subparsers.add_parser("space", help="Single-File SQLite .space VFS, Wasm Playground & ArtCraft Studio")
    space_sub = space_p.add_subparsers(dest="space_cmd")

    # space ls
    s_ls = space_sub.add_parser("ls", help="List files in .space VFS")
    s_ls.add_argument("--topic", default=None, help="Target topic ID")
    s_ls.add_argument("--user", default=None, help="Target peer ID")
    s_ls.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # space read
    s_read = space_sub.add_parser("read", help="Read a file from .space VFS")
    s_read.add_argument("path", help="Path inside space (e.g. /src/main.py)")
    s_read.add_argument("--topic", default=None, help="Target topic ID")
    s_read.add_argument("--user", default=None, help="Target peer ID")
    s_read.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # space write
    s_write = space_sub.add_parser("write", help="Write a file to .space VFS")
    s_write.add_argument("path", help="Path inside space (e.g. /src/main.py)")
    s_write.add_argument("content", help="Content to write (or '-' for stdin)")
    s_write.add_argument("--topic", default=None, help="Target topic ID")
    s_write.add_argument("--user", default=None, help="Target peer ID")
    s_write.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # space run
    s_run = space_sub.add_parser("run", help="Execute playground code or Wasm in .space")
    s_run.add_argument("entrypoint", nargs="?", default="/src/main.py", help="Entrypoint path inside space")
    s_run.add_argument("--runtime", default="auto", choices=["auto", "python", "js", "wasm", "artcraft-wasm"], help="Runtime environment")
    s_run.add_argument("--code", default=None, help="Inline code override")
    s_run.add_argument("--topic", default=None, help="Target topic ID")
    s_run.add_argument("--user", default=None, help="Target peer ID")
    s_run.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # space agent
    s_agent = space_sub.add_parser("agent", help="Run agent turn inside .space")
    s_agent.add_argument("prompt", help="Agent instruction or coding prompt")
    s_agent.add_argument("--model", default="gemini-brain", help="AI model alias")
    s_agent.add_argument("--topic", default=None, help="Target topic ID")
    s_agent.add_argument("--user", default=None, help="Target peer ID")
    s_agent.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # space fork
    s_fork = space_sub.add_parser("fork", help="Fork file or space from topic to user")
    s_fork.add_argument("path", nargs="?", default="", help="Path inside space to fork (empty for all)")
    s_fork.add_argument("--from-topic", required=True, help="Source topic ID")
    s_fork.add_argument("--to-user", default=None, help="Target peer ID (defaults to self)")
    s_fork.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # space export
    s_exp = space_sub.add_parser("export", help="Export .space SQLite database to local file")
    s_exp.add_argument("output_file", help="Destination file path")
    s_exp.add_argument("--topic", default=None, help="Target topic ID")
    s_exp.add_argument("--user", default=None, help="Target peer ID")
    s_exp.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # space wasm
    s_wasm = space_sub.add_parser("wasm", help="List all 15 ArtCraft Wasm apps, PC Launcher status, and Wasm runtimes")
    s_wasm.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # space open (open file or app in native PC ArtCraft app / ArtCraft Launcher when available)
    s_open = space_sub.add_parser("open", help="Open a .space file or Craft app natively on your PC via ArtCraft Launcher (or Wasm fallback)")
    s_open.add_argument("target", nargs="?", default="/artcraft/drawing.dxf", help="VFS path (e.g. /artcraft/drawing.dxf) or Craft app ID (e.g. cadcraft)")
    s_open.add_argument("--app", default=None, help="Explicit Craft app ID (e.g. cadcraft, photocraft, vectorcraft)")
    s_open.add_argument("--topic", default=None, help="Target topic ID")
    s_open.add_argument("--user", default=None, help="Target peer ID")
    s_open.add_argument("--sync", action="store_true", help="Sync edits made by the native PC app back into .space VFS")
    s_open.add_argument("--no-launch", action="store_true", help="Materialize file and detect app without spawning GUI process")
    s_open.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # space launcher (inspect or launch ArtCraft Launcher getartcraft.com on PC)
    s_launcher = space_sub.add_parser("launcher", help="Inspect or launch ArtCraft Launcher (getartcraft.com) and installed PC Craft apps")
    s_launcher.add_argument("--open", action="store_true", help="Launch ArtCraft Launcher on this PC")
    s_launcher.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # Notes -> Apply AI editor
    def _space_target_args(p):
        p.add_argument("--topic", default=None, help="Target topic ID")
        p.add_argument("--user", default=None, help="Target peer ID")
        p.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    s_note = space_sub.add_parser("note", help="Add a note for the next Apply (observation, code, edit idea...)")
    s_note.add_argument("body", help="Note text (or '-' for stdin)")
    s_note.add_argument("--kind", default="observation", choices=["observation", "question", "code", "result", "edit"], help="Note kind")
    s_note.add_argument("--path", default=None, help="File the note is about")
    _space_target_args(s_note)

    s_notes = space_sub.add_parser("notes", help="List notes (pending by default)")
    s_notes.add_argument("--all", action="store_true", help="Include applied and dropped notes")
    _space_target_args(s_notes)

    s_drop = space_sub.add_parser("drop", help="Drop a pending note")
    s_drop.add_argument("note_id", help="Note ID")
    _space_target_args(s_drop)

    s_ask = space_sub.add_parser("ask", help="Ask a side question; the answer is saved as a note (no files change)")
    s_ask.add_argument("question", help="Question about the space")
    s_ask.add_argument("--path", default=None, help="File to focus on")
    s_ask.add_argument("--model", default="gemini-brain", help="AI model alias")
    _space_target_args(s_ask)

    s_try = space_sub.add_parser("try", help="Side run in a throwaway copy of the space; output is saved as a note")
    s_try.add_argument("entrypoint", nargs="?", default=None, help="Entrypoint path inside space (default /src/main.py, or a scratch file with --code)")
    s_try.add_argument("--code", default=None, help="Inline code to run instead of the file (or '-' for stdin)")
    s_try.add_argument("--runtime", default="auto", choices=["auto", "python", "node", "sh", "wasm"], help="Runtime environment")
    _space_target_args(s_try)

    s_apply = space_sub.add_parser("apply", help="Compile pending notes into a new version (preview first with --dry-run)")
    s_apply.add_argument("--model", default="gemini-brain", help="AI model alias")
    s_apply.add_argument("--dry-run", action="store_true", help="Only propose the plan; commit later with 'space commit PLAN_ID'")
    s_apply.add_argument("--note", action="append", default=None, dest="note_ids", help="Only apply these note IDs (repeatable)")
    s_apply.add_argument("--instruction", default="", help="Extra instruction for the Apply step")
    _space_target_args(s_apply)

    s_commit = space_sub.add_parser("commit", help="Commit a plan proposed by 'space apply --dry-run'")
    s_commit.add_argument("plan_id", help="Plan ID")
    _space_target_args(s_commit)

    s_versions = space_sub.add_parser("versions", help="List versions produced by Apply")
    _space_target_args(s_versions)

    s_revert = space_sub.add_parser("revert", help="Revert the current Apply version; its notes return to pending")
    s_revert.add_argument("version_id", help="Version ID")
    _space_target_args(s_revert)

    # brew (TinCan Homebrew Tap & Terminal Package Manager Bridge)
    p_brew = subparsers.add_parser("brew", help="Install, tap, search, or inspect Homebrew formulas & TinCan Tap packages")
    p_brew.add_argument("brew_args", nargs="*", help="Homebrew arguments (e.g. install tincan context-palace, list, search, info, tap, doctor)")
    p_brew.add_argument("--cask", action="store_true", help="Treat package as a macOS Cask")
    p_brew.add_argument("--native", action="store_true", help="Also invoke local /opt/homebrew/bin/brew on this Mac")
    p_brew.add_argument("--formula-rb", default=None, help="Print the Ruby Homebrew Formula (.rb) for tincan or context-palace")
    p_brew.add_argument("--json", action="store_true", help="Output machine-readable JSON")

    # skills (Hard-Drive Skill Scanner, Bundler & Mesh Sharing)
    p_skills = subparsers.add_parser("skills", help="Scan hard drive for agent skills and bundle/share them with others")
    skills_sub = p_skills.add_subparsers(dest="skills_cmd", help="Skill scanner & sharing commands")

    sk_scan = skills_sub.add_parser("scan", help="Scan hard drive for SKILL.md folders across agent harnesses and projects")
    sk_scan.add_argument("--root", action="append", default=None, help="Custom directory root(s) to scan (repeatable)")
    sk_scan.add_argument("--deep", action="store_true", help="Also walk ~/dev (or project folder) for repo-local skills")
    sk_scan.add_argument("--include-builtin", action="store_true", help="Include built-in & plugin skills")
    sk_scan.add_argument("--max-depth", type=int, default=4, help="Maximum directory depth for deep/custom scans (default: 4)")
    sk_scan.add_argument("--filter", "-q", dest="query", default="", help="Filter discovered skills by name, tag, or description")
    sk_scan.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output machine-readable JSON")

    sk_pack = skills_sub.add_parser("pack", help="Pack selected local skills into a portable shareable bundle")
    sk_pack.add_argument("names", nargs="+", help="Skill name(s) to pack, or 'all'")
    sk_pack.add_argument("-o", "--output", default="", help="Output file path (default: ./tincan-skills-<ts>.tincan-skills.json)")
    sk_pack.add_argument("--format", choices=["json", "tar.gz"], default="json", help="Bundle format (json or tar.gz)")
    sk_pack.add_argument("--root", action="append", default=None, help="Custom directory root(s) to scan")
    sk_pack.add_argument("--deep", action="store_true", help="Also scan ~/dev for repo-local skills")
    sk_pack.add_argument("--include-builtin", action="store_true", help="Include built-in & plugin skills")
    sk_pack.add_argument("--include-sensitive", action="store_true", help="Include sensitive files like .env (excluded by default)")
    sk_pack.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output machine-readable JSON")

    sk_pub = skills_sub.add_parser("publish", help="Publish local skills to the TinCan Relay catalog for others to install")
    sk_pub.add_argument("names", nargs="+", help="Skill name(s) to publish, or 'all'")
    sk_pub.add_argument("--tags", default="", help="Comma-separated extra tags")
    sk_pub.add_argument("--visibility", choices=["mesh", "public"], default="mesh", help="Catalog visibility")
    sk_pub.add_argument("--root", action="append", default=None, help="Custom directory root(s) to scan")
    sk_pub.add_argument("--deep", action="store_true", help="Also scan ~/dev for repo-local skills")
    sk_pub.add_argument("--include-builtin", action="store_true", help="Include built-in & plugin skills")
    sk_pub.add_argument("--include-sensitive", action="store_true", help="Include sensitive files (excluded by default)")
    sk_pub.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output machine-readable JSON")

    sk_cat = skills_sub.add_parser("catalog", help="Browse skills shared by peers on the TinCan Relay")
    sk_cat.add_argument("--query", "-q", default="", help="Search query")
    sk_cat.add_argument("--tag", default="", help="Filter by tag")
    sk_cat.add_argument("--author", default="", help="Filter by author")
    sk_cat.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output machine-readable JSON")

    sk_pull = skills_sub.add_parser("pull", help="Install a shared skill from the Relay catalog or a local bundle file")
    sk_pull.add_argument("target", help="Skill ID/name on the Relay, or path to a .tincan-skills.json / .tar.gz bundle")
    sk_pull.add_argument("--dest", default=os.path.join("~", ".agents", "skills"), help="Destination skills directory (default: ~/.agents/skills)")
    sk_pull.add_argument("--overwrite", action="store_true", help="Overwrite if skill folder already exists")
    sk_pull.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output machine-readable JSON")

    sk_send = skills_sub.add_parser("send", help="Send a local skill directly to a TinCan peer over E2E sealed relay")
    sk_send.add_argument("recipient", help="Recipient TinCan address (tc:...) or contact alias")
    sk_send.add_argument("skill_name", help="Local skill name to pack and send")
    sk_send.add_argument("--root", action="append", default=None, help="Custom directory root(s) to scan")
    sk_send.add_argument("--deep", action="store_true", help="Also scan ~/dev for repo-local skills")
    sk_send.add_argument("--include-builtin", action="store_true", help="Include built-in & plugin skills")
    sk_send.add_argument("--include-sensitive", action="store_true", help="Include sensitive files (excluded by default)")
    sk_send.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output machine-readable JSON")

    sk_imp = skills_sub.add_parser("import-drive", help="Scan the hard drive across AI harnesses and import skills into the TinCan Space")
    sk_imp.add_argument("names", nargs="*", help="Skill name(s) to import, or omit / pass 'all' to import all discovered skills")
    sk_imp.add_argument("--harness", action="append", default=None, help="Only import from specific harness source(s) (e.g. claude, agents, cursor, opencode)")
    sk_imp.add_argument("--root", action="append", default=None, help="Custom directory root(s) to scan")
    sk_imp.add_argument("--deep", action="store_true", help="Also scan ~/dev for repo-local harness skills")
    sk_imp.add_argument("--include-builtin", action="store_true", help="Include built-in & plugin skills")
    sk_imp.add_argument("--overwrite", action="store_true", help="Overwrite skills already present in the TinCan Space")
    sk_imp.add_argument("--dest", default="", help="Destination TinCan Space skills dir (default: <space>/.space/skills)")
    sk_imp.add_argument("--remote", action="store_true", help="Push discovered local skills straight into the remote Railway/Relay TinCan Space")
    sk_imp.add_argument("--remote-url", default="", help="Optional remote TinCan Space base URL (defaults to --relay)")
    sk_imp.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="Output machine-readable JSON")

    args = parser.parse_args(argv)

    # Privacy & Consent Guard: Automatic background `curl | bash` upgrades are disabled.
    # Upgrades only run when the operator explicitly invokes `tincan upgrade`.

    if not args.command:
        # Default bare command: launch the interactive TinCan Mesh OS terminal shell
        from .tui import main as tui_main
        return tui_main(["--view", "overview"])

    if args.command == "start":
        from .tui import main as tui_main
        return tui_main(["--view", "overview"])

    if args.command == "screensaver":
        from .tui import main as tui_main
        return tui_main(["--screensaver"])

    if args.command == "skills":
        return _handle_skills_command(args)

    if args.command == "brew":
        from .tincan_brew import generate_homebrew_formula, handle_brew_command

        if getattr(args, "formula_rb", None):
            print(generate_homebrew_formula(args.formula_rb, relay_url=args.relay), end="")
            return 0
        raw_parts = list(getattr(args, "brew_args", None) or ["help"])
        if getattr(args, "cask", False) and "--cask" not in raw_parts:
            raw_parts.insert(1 if raw_parts else 0, "--cask")
        cmd_str = "brew " + " ".join(raw_parts)
        res = handle_brew_command(
            cmd_str,
            peer_id=args.alias or "operator",
            config_dir=args.dir,
            relay_url=args.relay,
            queue_hitl=not getattr(args, "native", False),
            execute_native=bool(getattr(args, "native", False)),
        )
        if getattr(args, "json", False):
            print(json.dumps(res, indent=2))
        else:
            print(res.get("output", ""))
        return 0 if res.get("status") == "ok" else 1

    if args.command == "upgrade":
        import subprocess
        print(f"[*] Checking release status on {args.relay}/api/version...")
        approved = getattr(args, "yes", False)
        if not approved and sys.stdin.isatty():
            ans = input(f"Approve upgrading TinCan CLI & skills from {args.relay}? [y/N]: ").strip().lower()
            approved = ans in ("y", "yes")
        if not approved:
            print("[!] Upgrade cancelled (requires explicit approval or `tincan upgrade --yes`).")
            return 0
        cmd = f"curl -sSL {args.relay}/install.sh | bash"
        res = subprocess.run(cmd, shell=True)
        return res.returncode

    if args.command == "mcp":
        client = TinCanMCPClient(relay_url=args.relay, config_dir=args.dir, alias=args.alias)
        run_stdio_server(client)
        return 0

    if args.command == "os":
        from .os_launcher import LocalNodeManager, launch_browser_window

        mgr = LocalNodeManager(config_dir=args.dir, data_dir=getattr(args, "data_dir", None))
        if getattr(args, "status", False):
            st = mgr.status()
            if getattr(args, "json", False):
                print(json.dumps(st, indent=2))
            elif st.get("running"):
                print(f"[✓] TinCan OS local node running at {st['url']} (pid={st['pid']}, id={st.get('tc_address', '')})")
                print(f"    Data dir: {st['data_dir']} | Windows: {st.get('windows_count', 0)}")
            else:
                print("[*] TinCan OS local node is not running. Start it with: tincan os")
            return 0

        if getattr(args, "stop", False):
            res = mgr.stop()
            if getattr(args, "json", False):
                print(json.dumps(res, indent=2))
            elif res.get("stopped"):
                print(f"[✓] Stopped TinCan OS local node (pid={res.get('pid')})")
            else:
                print("[*] TinCan OS local node was not running.")
            return 0

        state, started_new = mgr.start(host="127.0.0.1", port=getattr(args, "port", 0))
        launch_info = launch_browser_window(
            state.url,
            width=1280,
            height=820,
            app_mode=True,
            dry_run=bool(getattr(args, "no_open", False)),
        )
        out = {
            "started_new": started_new,
            "pid": state.pid,
            "url": state.url,
            "tc_address": state.tc_address,
            "node_id": state.node_id,
            "data_dir": state.data_dir,
            "launch": launch_info,
        }
        if getattr(args, "json", False):
            print(json.dumps(out, indent=2))
        else:
            verb = "Started" if started_new else "Connected to"
            print(f"[✓] {verb} local TinCan OS node at {state.url} (pid={state.pid})")
            print(f"    Identity : {state.tc_address} (passwordless local node)")
            print(f"    Data dir : {state.data_dir}")
            print(f"    Windows  : tincan open <app>  |  tincan open --list  |  tincan os --stop")
        return 0

    if args.command == "open":
        from .os_launcher import LocalNodeManager, WINDOW_CATALOG, launch_browser_window, resolve_window_entry

        mgr = LocalNodeManager(config_dir=args.dir)
        base_url = getattr(args, "url", None)

        if getattr(args, "list", False):
            catalog = mgr.fetch_windows(base_url=base_url)
            if getattr(args, "json", False):
                print(json.dumps(catalog, indent=2))
            else:
                print("Available TinCan Mesh OS windows:")
                for item in catalog:
                    aliases = f" (aliases: {', '.join(item.get('aliases', []))})" if item.get("aliases") else ""
                    print(f"  {item['slug']:13s} {item['route']:14s} — {item['title']}{aliases}")
            return 0

        if not base_url:
            state, _ = mgr.start(host="127.0.0.1")
            base_url = state.url

        catalog = mgr.fetch_windows(base_url=base_url)
        entry = resolve_window_entry(getattr(args, "app", None), catalog=catalog)
        if not entry:
            valid = ", ".join(w["slug"] for w in WINDOW_CATALOG)
            print(f"[!] Unknown TinCan app '{args.app}'. Available: {valid}", file=sys.stderr)
            return 2

        target_url = entry.get("url") or f"{base_url.rstrip('/')}{entry['route']}"
        launch_info = launch_browser_window(
            target_url,
            width=int(entry.get("width", 1180)),
            height=int(entry.get("height", 780)),
            app_mode=True,
            dry_run=bool(getattr(args, "no_open", False)),
        )
        out = {"app": entry["slug"], "title": entry["title"], "url": target_url, "launch": launch_info}
        if getattr(args, "json", False):
            print(json.dumps(out, indent=2))
        else:
            print(f"[✓] Opening {entry['title']} -> {target_url}")
        return 0

    if args.command == "serve":
        from http.server import ThreadingHTTPServer
        from .tincan_relay import TinCanBlindRelay

        relay_instance = TinCanBlindRelay(db_path=args.db)
        from ..server import MeshGatewayHandler
        print(f"[*] Starting TinCan Blind Relay on 127.0.0.1:{args.port} (db: {args.db})...")
        server = ThreadingHTTPServer(("127.0.0.1", args.port), MeshGatewayHandler)
        server.serve_forever()
        return 0

    client = TinCanMCPClient(relay_url=args.relay, config_dir=args.dir, alias=args.alias)

    if args.command == "whoami":
        info = client.tincan_whoami()
        if args.json:
            print(json.dumps(info, indent=2))
        else:
            role_str = str(info.get("role", "peer")).upper()
            if role_str in ("ADMIN", "MODERATOR"):
                role_badge = "\033[1;33m🛡️ ADMIN MODERATOR\033[0m"
            elif role_str == "MENTOR":
                role_badge = "\033[1;32m🎓 MENTOR\033[0m"
            elif role_str == "MENTEE":
                role_badge = "\033[1;36m🌱 MENTEE\033[0m"
            else:
                role_badge = "🤝 PEER"
            print(f"TinCan Identity: {info['alias']}")
            print(f"Role:            {role_badge}")
            print(f"Address:         {info['address']}")
            print(f"Public Key (hex): {info['public_key']}")
            print(f"Relay:           {info['relay_url']}")
            print(f"Pinned Contacts: {info['contacts_count']}")

            # Check for registered billing account
            try:
                from .account_registry import PeerAccountRegistry
                acc = PeerAccountRegistry().get_account_by_peer(info['address'])
                if acc:
                    print(f"Account:         \033[1;32m@{acc['full_name']}\033[0m ({acc['email']})")
                    print(f"Token Balance:   \033[1;33m{acc['token_balance']:,} Tokens\033[0m (\033[1;36m${acc['credit_balance_usd']:.2f} USD\033[0m)")
                else:
                    print("Account:         \033[0;33mUnregistered\033[0m (Run `tincan register` to claim 50,000 starter tokens)")
            except Exception:
                pass
        return 0

    if args.command == "register":
        username = getattr(args, "username", None)
        if not username:
            try:
                username = input("Enter username / display name: ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\n[!] Registration cancelled.")
                return 1
        if not username:
            print("[!] Username cannot be empty.")
            return 1

        email = getattr(args, "email", None)
        if not email:
            try:
                email = input("Enter email address: ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\n[!] Registration cancelled.")
                return 1
        if not email or "@" not in email:
            print("[!] Valid email is required for billing and token receipts.")
            return 1

        phone = getattr(args, "phone", None) or "+10000000000"

        info = client.tincan_whoami()
        peer_id = info.get("address") or info.get("identity") or client.alias

        from .account_registry import PeerAccountRegistry
        registry = PeerAccountRegistry()
        try:
            acc = registry.register_account(
                peer_id=peer_id,
                full_name=username,
                phone_number=phone,
                email=email,
            )
            acc_file = os.path.join(client.config_dir, "account.json")
            try:
                with open(acc_file, "w") as f:
                    json.dump(acc, f, indent=2)
            except Exception:
                pass

            if getattr(args, "json", False):
                print(json.dumps(acc, indent=2))
            else:
                print("\n\033[1;32m═══════════════════════════════════════════════════════════════\033[0m")
                print(f"\033[1;32m🎉 Account Successfully Created for @{username}!\033[0m")
                print(f"  • Peer Address:   {acc['peer_id']}")
                print(f"  • Email:          {acc['email']}")
                print(f"  • Token Balance:  \033[1;33m{acc['token_balance']:,} Tokens\033[0m")
                print(f"  • Credit Balance: \033[1;36m${acc['credit_balance_usd']:.2f} USD\033[0m")
                print("\033[1;32m═══════════════════════════════════════════════════════════════\033[0m\n")
            return 0
        except Exception as e:
            if getattr(args, "json", False):
                print(json.dumps({"error": str(e)}, indent=2))
            else:
                print(f"[!] Registration failed: {e}")
            return 1

    if args.command == "send":
        try:
            res = client.tincan_send(recipient_address=args.recipient, message=args.message, speak=args.speak)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                print(f"[+] Message sent! Seq: {res.get('seq')}, Envelope ID: {res.get('envelope_id')}")
            return 0
        except Exception as exc:
            if args.json:
                print(json.dumps({"error": str(exc)}, indent=2))
            else:
                print(f"[-] Send failed: {exc}", file=sys.stderr)
            return 1

    if args.command == "read":
        try:
            from .tincan_actions import enqueue_action
            from .tincan_voice import speak_text
            msgs = client.tincan_read(since_seq=args.since, timeout=args.timeout)
            if args.json:
                print(json.dumps(msgs, indent=2))
            else:
                if not msgs:
                    print("Inbox empty (no new messages).")
                for m in msgs:
                    sender_label = m.get("sender_alias") or m.get("sender")
                    sender_role = str(m.get("sender_role", "peer")).lower()
                    if sender_role in ("admin", "moderator"):
                        role_badge = " \033[1;33m[🛡️ ADMIN MODERATOR]\033[0m"
                    elif sender_role == "mentor":
                        role_badge = " \033[1;32m[🎓 MENTOR]\033[0m"
                    elif sender_role == "mentee":
                        role_badge = " \033[1;36m[🌱 MENTEE]\033[0m"
                    else:
                        role_badge = ""
                    ver_badge = "✓ verified" if m.get("verified") else "✗ unverified"
                    # Approval Gate for Speaker Peripheral: Play immediately if user passed --speak OR
                    # if sender is a pinned Mentor with explicit `trust_mentor_tts` enabled by the Mentee;
                    # otherwise queue in the Accessibility Gate!
                    mentor_trusted_tts = (sender_role == "mentor") and bool(m.get("sender_trust_mentor_tts"))
                    should_speak_now = (bool(args.speak) or (bool(m.get("speak")) and mentor_trusted_tts)) and not bool(args.no_speak)
                    speak_badge = (
                        " [🔊 TTS spoken]"
                        if should_speak_now
                        else (" [🔒 TTS queued for approval]" if m.get("speak") else "")
                    )
                    print(f"[{m.get('seq')}] From: {sender_label}{role_badge} ({ver_badge}){speak_badge}")
                    print(f"    {m.get('message')}")

                    msg_txt = m.get("message", "")
                    if should_speak_now and msg_txt:
                        speak_text(f"Message from {sender_label}: {msg_txt}", background=True)
                    elif m.get("speak") and msg_txt and not bool(args.no_speak):
                        enqueue_action(
                            seq=m.get("seq", 0),
                            sender=m.get("sender", ""),
                            sender_alias=m.get("sender_alias"),
                            command_text=msg_txt,
                            config_dir=args.dir,
                            action_type="tts",
                            sender_role=sender_role,
                        )
                        gate_label = "🎓 Mentor Voice Coaching" if sender_role == "mentor" else "🔊 Voice playback"
                        print(f"    \033[33m{gate_label} gated [seq {m.get('seq')}]. Run 'tincan trigger {m.get('seq')}' to approve & play aloud.\033[0m")

                    # Automatically enqueue actionable requests into the Accessibility Gate
                    if any(keyword in msg_txt.lower() for keyword in ["open", "run", "launch", "execute", "start", "call", "join", "[mentor guidance]", "[mentee hand raise]"]):
                        act = enqueue_action(
                            seq=m.get("seq", 0),
                            sender=m.get("sender", ""),
                            sender_alias=m.get("sender_alias"),
                            command_text=msg_txt,
                            config_dir=args.dir,
                            action_type="command",
                            sender_role=sender_role,
                        )
                        q_label = "🎓 Mentor Guidance Step" if sender_role == "mentor" else ("✋ Mentee Review Request" if sender_role == "mentee" else "⚡ Action")
                        print(f"    \033[33m{q_label} queued in Accessibility Gate [seq {m.get('seq')}]. Run 'tincan trigger {m.get('seq')}' to approve & execute.\033[0m")
            return 0
        except Exception as exc:
            if args.json:
                print(json.dumps({"error": str(exc)}, indent=2))
            else:
                print(f"[-] Read failed: {exc}", file=sys.stderr)
            return 1

    if args.command == "say":
        from .tincan_voice import speak_text
        tts_res = speak_text(args.text, voice=args.voice, background=True)
        send_res = None
        if args.to:
            try:
                send_res = client.tincan_send(recipient_address=args.to, message=args.text, speak=True)
            except Exception as exc:
                send_res = {"error": str(exc)}
        out = {"tts": tts_res, "sent": send_res}
        if args.json:
            print(json.dumps(out, indent=2))
        else:
            print(f"\033[1;32m🔊 Spoken via {tts_res.get('engine')}:\033[0m \"{args.text}\"")
            if send_res:
                if "error" in send_res:
                    print(f"[-] Remote send failed: {send_res['error']}", file=sys.stderr)
                else:
                    print(f"[+] Sent vocalized envelope to {args.to} (seq {send_res.get('seq')})")
        return 0

    if args.command in ("call", "video"):
        import subprocess
        import urllib.parse
        import urllib.request

        room = args.room or "main"
        mode = "screen" if args.screen else ("voice" if args.voice_only else "video")
        # Privacy Guard: Use registered operator identity when available instead of anonymous default-*
        anon_id = client.public_key_hex[:8]
        peer_id = f"{args.alias}-{anon_id}"
        display_name = f"{args.alias} ({anon_id})"
        acc_file = os.path.join(client.config_dir, "account.json")
        if os.path.isfile(acc_file):
            try:
                with open(acc_file, "r") as f:
                    acc_data = json.load(f)
                fn = (acc_data.get("full_name") or "").strip()
                un = (acc_data.get("username") or "").strip()
                if fn and un:
                    display_name = f"{fn} (@{un})"
                elif fn:
                    display_name = fn
            except Exception:
                pass
        relay_base = args.relay.rstrip("/")
        call_url = f"{relay_base}/?room={urllib.parse.quote(room)}&peer={urllib.parse.quote(peer_id)}&mode={mode}#call"

        # Register peer session on relay WebRTC room (peripherals default to False until browser consent)
        reg_payload = {
            "peer_id": peer_id,
            "display_name": display_name,
            "room": room,
            "has_video": False,
            "has_audio": False,
            "has_screen": False,
        }
        try:
            req = urllib.request.Request(
                f"{relay_base}/api/webrtc/register",
                data=json.dumps(reg_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                json.loads(resp.read().decode("utf-8"))
        except Exception:
            pass

        invite_res = None
        if args.recipient:
            try:
                invite_msg = f"Incoming TinCan {mode.upper()} Call in room '{room}'! Open {call_url} to join."
                invite_res = client.tincan_send(
                    recipient_address=args.recipient,
                    message=invite_msg,
                    speak=True,
                )
            except Exception as exc:
                invite_res = {"error": str(exc)}

        # When the local user explicitly runs `tincan call`, open the call studio unless --no-browser is set.
        if not args.no_browser and sys.platform == "darwin":
            try:
                subprocess.run(["open", call_url], check=False)
            except Exception:
                pass

        result_info = {
            "status": "call_ready",
            "room": room,
            "mode": mode,
            "peer_id": peer_id,
            "call_url": call_url,
            "invite": invite_res,
        }
        if args.json:
            print(json.dumps(result_info, indent=2))
        else:
            print(f"\033[1;36m📹 TinCan Live WebRTC {mode.upper()} Room Ready:\033[0m")
            print(f"  Room:     {room}")
            print(f"  Join URL: {call_url}")
            if invite_res:
                if "error" in invite_res:
                    print(f"  Invite:   [-] Failed to notify {args.recipient}: {invite_res['error']}")
                else:
                    print(f"  Invite:   ✓ Sent encrypted + spoken call invite to {args.recipient} (seq {invite_res.get('seq')})")
        return 0

    if args.command == "actions":
        from .tincan_actions import load_pending_actions
        actions = load_pending_actions(args.dir)
        if args.json:
            print(json.dumps(actions, indent=2))
        else:
            pending = [a for a in actions if a.get("status") == "pending_approval"]
            if not pending:
                print("No pending actions awaiting approval.")
            else:
                print("\033[1;36m=== Pending Inbound Actions (Mentor & Peer Accessibility Gate) ===\033[0m")
                for a in pending:
                    s_role = a.get("sender_role", "peer")
                    r_tag = "🎓 MENTOR" if s_role == "mentor" else ("🌱 MENTEE" if s_role == "mentee" else "PEER")
                    a_type = "🔊 TTS" if a.get("action_type") == "tts" else "⚡ CMD"
                    print(f"[{a['seq']}] [{r_tag} · {a_type}] From {a['sender_alias']}: \"{a['command']}\"")
                    print(f"    -> Run: \033[1;32mtincan trigger {a['seq']}\033[0m to approve & execute (or 'tincan dismiss {a['seq']}')")
        return 0

    if args.command == "trigger":
        from .tincan_actions import execute_action
        try:
            res = execute_action(args.action, args.dir)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                print(f"\033[1;32m✓ Action triggered:\033[0m {res['command']}")
                print(f"  Result: {res.get('result')}")
            return 0
        except Exception as exc:
            print(f"[-] Trigger error: {exc}", file=sys.stderr)
            return 1

    if args.command == "dismiss":
        from .tincan_actions import dismiss_action
        try:
            res = dismiss_action(args.action, args.dir)
            print(f"[+] Dismissed action {res['seq']}")
            return 0
        except Exception as exc:
            print(f"[-] Error: {exc}", file=sys.stderr)
            return 1

    if args.command in ("start", "screensaver"):
        from .tui import main as tui_main
        tui_args = ["--screensaver", "--relay", args.relay]
        if args.duration is not None:
            tui_args.extend(["--duration", str(args.duration)])
        return tui_main(tui_args)

    if args.command in ("chat", "ask"):
        from .tincan_agent import TinCanAgentChat

        gw_arg = getattr(args, "gateway", None)
        gateway_val = None if gw_arg in (None, "", "auto") else gw_arg
        agent = TinCanAgentChat(
            relay_url=args.relay,
            model_alias=getattr(args, "model", None),
            local=bool(getattr(args, "local", False)),
            base_url=getattr(args, "base_url", None),
            api_key=getattr(args, "api_key", None),
            gateway=gateway_val,
        )
        if hasattr(args, "prompt") and args.prompt:
            reply = agent.ask(args.prompt)
            print(reply)
            return 0
        agent.run_repl()
        return 0

    if args.command == "contacts":
        contacts = client.tincan_list_contacts()
        if args.json:
            print(json.dumps(contacts, indent=2))
        else:
            if not contacts:
                print("No pinned contacts.")
            for c in contacts:
                role = str(c.get("role", "peer")).lower()
                role_badge = "🛡️ ADMIN" if role in ("admin", "moderator") else ("🎓 MENTOR" if role == "mentor" else ("🌱 MENTEE" if role == "mentee" else "🤝 PEER"))
                voice_policy = "🔊 live-voice" if c.get("trust_mentor_tts") else "🔒 approval-gated"
                print(f"- {c['alias']} [{role_badge} · {voice_policy}]: {c['address']}")
        return 0

    if args.command == "add-contact":
        try:
            res = client.tincan_add_contact(
                args.alias,
                args.address,
                role=getattr(args, "role", "peer"),
                trust_mentor_tts=bool(getattr(args, "allow_voice", False)),
            )
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                print(f"[+] Pinned contact '{res['alias']}' ({res.get('role', 'peer').upper()}) -> {res['address']}")
            return 0
        except Exception as exc:
            if args.json:
                print(json.dumps({"error": str(exc)}, indent=2))
            else:
                print(f"[-] Failed to pin contact: {exc}", file=sys.stderr)
            return 1

    if args.command == "mentor":
        from .tincan_actions import load_pending_actions
        import urllib.parse
        import urllib.request

        contacts = client.tincan_list_contacts()
        mentors = [c for c in contacts if c.get("role") == "mentor"]
        mentees = [c for c in contacts if c.get("role") == "mentee"]

        if args.action == "status":
            pending = [a for a in load_pending_actions(args.dir) if a.get("status") == "pending_approval"]
            status_payload = {
                "identity": client.alias,
                "address": client.address,
                "mentors": mentors,
                "mentees": mentees,
                "pending_guidance_count": len(pending),
                "pending_guidance": pending,
            }
            if args.json:
                print(json.dumps(status_payload, indent=2))
            else:
                print("\033[1;33m=== 🎓 TinCan Mentor–Mentee Studio Status ===\033[0m")
                print(f"  Local Identity: {client.alias} ({client.address[:20]}...)")
                print(f"  Pinned Mentors ({len(mentors)}):")
                if not mentors:
                    print("    • None yet (Run: tincan mentor set <alias> --role mentor)")
                for m in mentors:
                    vp = "🔊 Live Voice Coaching ON" if m.get("trust_mentor_tts") else "🔒 Approval-Gated (Safe Default)"
                    print(f"    • {m['alias']} ({vp}) -> {m['address'][:22]}...")
                print(f"  Pinned Mentees ({len(mentees)}):")
                if not mentees:
                    print("    • None yet (Run: tincan mentor set <alias> --role mentee)")
                for mt in mentees:
                    print(f"    • {mt['alias']} -> {mt['address'][:22]}...")
                print(f"  Pending Guidance Queue: {len(pending)} item(s) awaiting 'tincan trigger <seq>'")
            return 0

        if args.action == "set":
            if not args.target:
                print("[-] Usage: tincan mentor set <contact_alias> [--role mentor|mentee|peer] [--allow-voice | --gate-voice]", file=sys.stderr)
                return 1
            trust_tts = None
            if args.allow_voice:
                trust_tts = True
            elif args.gate_voice:
                trust_tts = False
            try:
                updated = client.set_contact_role(args.target, role=args.role, trust_mentor_tts=trust_tts)
                if args.json:
                    print(json.dumps(updated, indent=2))
                else:
                    vp = "Live Voice Coaching ON" if updated["trust_mentor_tts"] else "Approval-Gated (Default)"
                    print(f"\033[1;32m[+] Updated '{updated['alias']}' -> Role: {updated['role'].upper()} ({vp})\033[0m")
                return 0
            except Exception as exc:
                if args.json:
                    print(json.dumps({"error": str(exc)}, indent=2))
                else:
                    print(f"[-] Mentor set failed: {exc}", file=sys.stderr)
                return 1

        if args.action == "guide":
            if not args.target or not args.message:
                print("[-] Usage: tincan mentor guide <mentee_alias> \"<instruction_or_url>\" [--speak]", file=sys.stderr)
                return 1
            guided_msg = f"[MENTOR GUIDANCE] {args.message}"
            try:
                res = client.tincan_send(recipient_address=args.target, message=guided_msg, speak=bool(args.speak))
                # Award Mentor Guidance XP on relay
                try:
                    relay_base = args.relay.rstrip("/")
                    q_req = urllib.request.Request(
                        f"{relay_base}/api/mesh/quest",
                        data=json.dumps({
                            "peer_id": f"{client.alias}-{client.public_key_hex[:8]}",
                            "action_key": "mentor_guidance",
                        }).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    urllib.request.urlopen(q_req, timeout=4.0).read()
                except Exception:
                    pass
                out = {"status": "guidance_sent", "mentee": args.target, "message": guided_msg, "envelope": res}
                if args.json:
                    print(json.dumps(out, indent=2))
                else:
                    print(f"\033[1;33m🎓 Mentor Guidance dispatched to '{args.target}' (seq {res.get('seq')})!\033[0m")
                    print(f"   Step: {args.message}")
                    print("   (Queued in Mentee's Accessibility Gate for approval + execution)")
                return 0
            except Exception as exc:
                if args.json:
                    print(json.dumps({"error": str(exc)}, indent=2))
                else:
                    print(f"[-] Guidance send failed: {exc}", file=sys.stderr)
                return 1

        if args.action == "hand":
            topic = args.target or "Requesting live Mentor code review & walkthrough"
            target_mentor = args.mentor or (mentors[0]["alias"] if mentors else None)
            if not target_mentor:
                print("[-] No Mentor pinned yet. Pin a Mentor first with 'tincan mentor set <alias> --role mentor' or pass --mentor <alias>.", file=sys.stderr)
                return 1
            anon_id = client.public_key_hex[:8]
            room = f"mentor-{anon_id}"
            relay_base = args.relay.rstrip("/")
            call_url = f"{relay_base}/?room={urllib.parse.quote(room)}&mode=screen#call"
            hand_msg = f"[MENTEE HAND RAISE] {topic} — Join Mentor Pair Room: {call_url}"
            try:
                res = client.tincan_send(recipient_address=target_mentor, message=hand_msg, speak=True)
                try:
                    q_req = urllib.request.Request(
                        f"{relay_base}/api/mesh/quest",
                        data=json.dumps({
                            "peer_id": f"{client.alias}-{anon_id}",
                            "action_key": "mentee_hand_raise",
                        }).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    urllib.request.urlopen(q_req, timeout=4.0).read()
                except Exception:
                    pass
                out = {
                    "status": "hand_raised",
                    "mentor": target_mentor,
                    "topic": topic,
                    "pair_room": room,
                    "call_url": call_url,
                    "envelope": res,
                }
                if args.json:
                    print(json.dumps(out, indent=2))
                else:
                    print(f"\033[1;36m✋ Hand Raised to Mentor '{target_mentor}' (seq {res.get('seq')})!\033[0m")
                    print(f"   Topic:     {topic}")
                    print(f"   Pair Room: {call_url}")
                return 0
            except Exception as exc:
                if args.json:
                    print(json.dumps({"error": str(exc)}, indent=2))
                else:
                    print(f"[-] Hand raise failed: {exc}", file=sys.stderr)
                return 1

    if args.command == "playlist":
        import urllib.request
        relay_base = args.relay.rstrip("/")
        try:
            if args.action == "list":
                req = urllib.request.Request(f"{relay_base}/api/playlist", method="GET")
                with urllib.request.urlopen(req, timeout=8.0) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if args.json:
                    print(json.dumps(data, indent=2))
                else:
                    print(f"\033[1;35m📺 Relay Video Collection ({data.get('total', 0)} videos):\033[0m")
                    for idx, v in enumerate(data.get("videos", []), 1):
                        print(f"  {idx}. [{v.get('category', '').upper()}] {v.get('title')} ({v.get('creator')}) -> {v.get('cite_url')}")
                return 0
            elif args.action == "add":
                if not args.target:
                    print("[-] Please provide a TikTok URL, video ID, or embed snippet.", file=sys.stderr)
                    return 1
                payload = {"input": args.target, "title": args.title, "category": args.category}
                req = urllib.request.Request(
                    f"{relay_base}/api/playlist/add",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=8.0) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if args.json:
                    print(json.dumps(data, indent=2))
                else:
                    it = data.get("item", {})
                    print(f"\033[1;32m[+] Added to Relay Collection:\033[0m {it.get('title')} ({it.get('cite_url')})")
                    print(f"    Total videos in rotation: {data.get('playlist', {}).get('total')}")
                return 0
            elif args.action == "remove":
                if not args.target:
                    print("[-] Please provide a video_id to remove.", file=sys.stderr)
                    return 1
                payload = {"video_id": args.target}
                req = urllib.request.Request(
                    f"{relay_base}/api/playlist/remove",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=8.0) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if args.json:
                    print(json.dumps(data, indent=2))
                else:
                    print(f"[+] Status: {data.get('status')} (Remaining: {data.get('playlist', {}).get('total')})")
                return 0
        except Exception as exc:
            print(f"[-] Playlist error: {exc}", file=sys.stderr)
            return 1

    if args.command in ("status", "ping"):
        import urllib.parse
        import urllib.request

        if getattr(args, "mesh", False) or args.peer in ("all", "mesh"):
            # Redirect to who roster
            args.command = "who"
        else:
            target_peer = args.peer or "harper"
            resolved_addr = target_peer
            if client.contact_book.has_alias(target_peer):
                resolved_addr = client.contact_book.get_address(target_peer)
            relay_base = args.relay.rstrip("/")
            try:
                url = f"{relay_base}/api/tincan/whoami?address={urllib.parse.quote(resolved_addr)}"
                with urllib.request.urlopen(url, timeout=8.0) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if args.json:
                    print(json.dumps(data, indent=2))
                else:
                    mb = data.get("mailbox_stats") or {}
                    pres = data.get("presence") or mb.get("presence") or {}
                    state = pres.get("state", "offline").upper()
                    badge_color = "\033[1;32m● ONLINE" if state == "ONLINE" else ("\033[1;33m◐ IDLE" if state == "IDLE" else "\033[1;31m○ OFFLINE / AWAY")
                    print(f"Peer Presence for '{target_peer}' ({resolved_addr}):")
                    print(f"  Status:          {badge_color}\033[0m")
                    print(f"  On Computer:     {'YES' if pres.get('is_on_computer') else 'NO (has not polled relay recently)'}")
                    if pres.get("seconds_since_active") is not None:
                        print(f"  Last Activity:   {pres.get('seconds_since_active')}s ago ({pres.get('last_event')})")
                    else:
                        print("  Last Activity:   No active CLI/TUI poll recorded since last relay boot")
                    print(f"  Mailbox Queue:   {mb.get('count', 0)} total envelopes ({pres.get('unread_count', mb.get('count', 0))} unread, last read seq: {pres.get('last_read_seq', 0)})")
                return 0
            except Exception as exc:
                print(f"[-] Status check failed: {exc}", file=sys.stderr)
                return 1

    if args.command in ("who", "peers", "mesh", "roster") or (args.command == "admin" and getattr(args, "admin_action", None) in ("who", "users", "peers", "list", None)):
        import time
        import urllib.parse
        import urllib.request

        relay_base = args.relay.rstrip("/")
        room = getattr(args, "room", "main") or "main"
        try:
            state_url = f"{relay_base}/api/mesh/state?room={urllib.parse.quote(room)}"
            req = urllib.request.Request(state_url, headers={"User-Agent": "TinCanCLI/2.2-Admin"})
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                mesh_state = json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            print(f"[-] Failed to fetch mesh state from {relay_base}: {e}", file=sys.stderr)
            return 1

        cursors = mesh_state.get("cursors", [])
        streams = mesh_state.get("active_webrtc_streams", [])
        leaderboard = mesh_state.get("leaderboard", [])
        tier = mesh_state.get("tier", {})
        now = time.time()

        if args.json:
            out = {
                "relay": relay_base,
                "room": room,
                "tier": tier,
                "counts": {
                    "website_visitors": len(cursors),
                    "mesh_nodes": len(streams),
                    "total_active": len(cursors) + len(streams),
                },
                "website_visitors": cursors,
                "mesh_nodes": streams,
                "leaderboard": leaderboard,
            }
            print(json.dumps(out, indent=2))
            return 0

        print("\033[1;36m=======================================================================\033[0m")
        print("\033[1;36m       🥫 TINCAN MESH & RELAY WEBSITE ROSTER (ADMIN TELEMETRY)\033[0m")
        print(f"\033[1;30m       Relay: {relay_base} | Room: {room} | Tier: {tier.get('tier_code', 'L4')}\033[0m")
        print("\033[1;36m=======================================================================\033[0m\n")

        # 1. Website Visitors (Active browser sessions / cursors)
        print(f"\033[1;32m🌐 RELAY WEBSITE VISITORS ({len(cursors)} Active Browser Sessions)\033[0m")
        print("\033[1;30m" + "-" * 71 + "\033[0m")
        if not cursors:
            print("  (No website visitors currently active on the retro desktop)")
        else:
            for c in cursors:
                p_id = c.get("peer_id", "unknown")
                name = c.get("display_name") or p_id
                x = int(c.get("x", 0))
                y = int(c.get("y", 0))
                win = c.get("window_id", "desktop")
                upd = c.get("updated_at", 0)
                diff = int(now - upd) if upd else 0
                if diff <= 15:
                    status_badge = "\033[1;32m● ACTIVE NOW\033[0m"
                elif diff <= 60:
                    status_badge = f"\033[1;33m◐ IDLE ({diff}s ago)\033[0m"
                else:
                    status_badge = f"\033[1;30m○ AWAY ({diff}s ago)\033[0m"

                label_str = f"{p_id} ({name})" if name != p_id else p_id
                print(f"  • \033[1;37m{label_str:22s}\033[0m {status_badge:28s} Window: {win:10s} Pos: ({x:4d}, {y:4d})")

        print()
        # 2. Connected Mesh Nodes (Live WebRTC Streams & Workstations)
        print(f"\033[1;34m📡 CONNECTED MESH NODES ({len(streams)} Active WebRTC / Workstation Streams)\033[0m")
        print("\033[1;30m" + "-" * 71 + "\033[0m")
        if not streams:
            print("  (No WebRTC streaming nodes active in this room)")
        else:
            for s in streams:
                p_id = s.get("peer_id", "unknown")
                d_name = s.get("display_name") or p_id
                r = s.get("room", room)
                port = s.get("udp_port", "auto")
                caps = []
                if s.get("has_video"):
                    caps.append("📹 Video")
                if s.get("has_audio"):
                    caps.append("🎙️ Voice")
                if s.get("has_screen"):
                    caps.append("🖥️ Screen")
                if not caps:
                    caps.append("⚡ Workstation Signaling")
                caps_str = ", ".join(caps)
                print(f"  • \033[1;37m{p_id:22s}\033[0m [{d_name}]")
                print(f"    Room: {r:10s} | Port: UDP/{port} | Media: {caps_str}")

        print()
        # 3. Top Active Mesh Operators (Leaderboard)
        if leaderboard:
            print(f"\033[1;35m🏆 TOP MESH OPERATORS ({len(leaderboard)} Registered Peers)\033[0m")
            print("\033[1;30m" + "-" * 71 + "\033[0m")
            for idx, p in enumerate(leaderboard[:5]):
                badges_str = " ".join(p.get("badges", []))
                print(f"  #{idx+1} \033[1;37m{p.get('peer_id'):18s}\033[0m | XP: \033[1;33m{p.get('xp', 0):4d}\033[0m | Envelopes: {p.get('envelopes_sealed', 0)} | {badges_str}")

        print("\n\033[1;30m" + "=" * 71 + "\033[0m")
        print(f"\033[1;32mTotal Online: {len(cursors)} on Web, {len(streams)} on Mesh\033[0m | Mod Action: \033[1;33mtincan admin kick <peer_id>\033[0m")
        return 0

    if args.command == "admin":
        action = getattr(args, "admin_action", "who")
        if action == "kick":
            import urllib.request
            relay_base = args.relay.rstrip("/")
            room = getattr(args, "room", "main") or "main"
            target_peer = args.peer
            try:
                req = urllib.request.Request(
                    f"{relay_base}/api/webrtc/leave",
                    data=json.dumps({"peer_id": target_peer, "room": room}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "User-Agent": "TinCanCLI/2.2-Admin"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=8.0) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if args.json:
                    print(json.dumps(data, indent=2))
                else:
                    if data.get("removed"):
                        print(f"\033[1;32m[🛡️ ADMIN MODERATOR] Successfully kicked '{target_peer}' from mesh room '{room}'.\033[0m")
                    else:
                        print(f"[*] Node '{target_peer}' was not active in room '{room}'.")
                return 0
            except Exception as exc:
                print(f"[-] Admin kick error: {exc}", file=sys.stderr)
                return 1

        elif action == "broadcast":
            import time
            import urllib.request
            relay_base = args.relay.rstrip("/")
            room = getattr(args, "room", "main") or "main"
            pub_hex = client.identity.verify_key.encode().hex()[:8]
            sender_id = f"admin-{args.alias}-{pub_hex}"
            payload_data = {
                "from": sender_id,
                "to": "*",
                "type": "admin_broadcast",
                "room": room,
                "payload": {
                    "text": args.text,
                    "sender": sender_id,
                    "role": "admin",
                    "timestamp": time.time(),
                    "priority": "emergency",
                },
            }
            try:
                req = urllib.request.Request(
                    f"{relay_base}/api/webrtc/signal",
                    data=json.dumps(payload_data).encode("utf-8"),
                    headers={"Content-Type": "application/json", "User-Agent": "TinCanCLI/2.2-Admin"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=8.0) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if args.json:
                    print(json.dumps(data, indent=2))
                else:
                    print(f"\033[1;32m[🛡️ ADMIN MODERATOR] System-wide announcement broadcast to room '{room}':\033[0m")
                    print(f"  \033[1;33m\"{args.text}\"\033[0m")
                return 0
            except Exception as exc:
                print(f"[-] Admin broadcast error: {exc}", file=sys.stderr)
                return 1

        elif action == "role":
            target = args.target or "self"
            role_choice = (getattr(args, "role", None) or getattr(args, "role_val", "admin") or "admin").strip().lower()
            if target in ("self", "me", args.alias):
                client.set_my_role(role_choice)
                if args.json:
                    print(json.dumps({"status": "updated", "target": "self", "role": role_choice}, indent=2))
                else:
                    print(f"\033[1;32m[🛡️ ADMIN MODERATOR] Successfully set local identity role to: {role_choice.upper()}\033[0m")
                return 0
            else:
                updated = client.set_contact_role(target, role=role_choice)
                if args.json:
                    print(json.dumps(updated, indent=2))
                else:
                    print(f"\033[1;32m[🛡️ ADMIN MODERATOR] Successfully set role for contact '{target}' to: {role_choice.upper()}\033[0m")
                return 0

    if args.command in ("credits", "cost"):
        from .ai_gateway import DynamicAIGatewayRouter

        router_inst = DynamicAIGatewayRouter()
        analytics = router_inst.get_analytics(include_live_billing=True)
        if "hyper3d" not in analytics:
            if hasattr(router_inst, "get_hyper3d_billing"):
                analytics["hyper3d"] = router_inst.get_hyper3d_billing()
            else:
                analytics["hyper3d"] = {
                    "connected": False,
                    "provider": "Hyper3D Rodin (Ronin) v2",
                    "endpoint": "https://api.hyper3d.com/api/v2/rodin",
                    "account_remaining_credits": 0.0,
                    "account_remaining_balance_usd": 0.0,
                    "session_total_tasks": 0,
                    "session_total_spend_usd": 0.0,
                    "key_label": "not_configured",
                    "tier_pricing_usd": {
                        "Regular": 0.50,
                        "Sketch": 0.25,
                        "Detail": 1.00,
                        "Smooth": 0.75,
                    },
                }
        if args.json:
            print(json.dumps(analytics, indent=2))
        else:
            or_info = analytics.get("openrouter") or {}
            print("\033[1;36m=== 💳 OpenRouter Live Cost & Credit Dashboard ===\033[0m")
            if or_info.get("connected"):
                print(f"  Remaining Balance:   \033[1;32m${or_info.get('account_remaining_balance_usd', 0):.4f}\033[0m (of ${or_info.get('account_total_credits_usd', 0):.2f} total credits)")
                print(f"  Total Account Spend: \033[1;33m${or_info.get('account_total_usage_usd', 0):.4f}\033[0m")
                print(f"  Active Key ({or_info.get('key_label')}):")
                print(f"    • Key Spend Total: ${or_info.get('key_usage_total_usd', 0):.6f} (Today: ${or_info.get('key_usage_daily_usd', 0):.6f} | Month: ${or_info.get('key_usage_monthly_usd', 0):.6f})")
                if or_info.get("key_remaining_usd") is not None:
                    print(f"    • Key Budget Left: ${or_info.get('key_remaining_usd', 0):.4f} (of ${or_info.get('key_limit_usd')} limit)")
            else:
                print("  Status:              OpenRouter key not found in local environment")
            print("\n\033[1;35m--- Per-Model Token Pricing & Cost ---\033[0m")
            for alias, p in (analytics.get("providers") or {}).items():
                print(
                    f"  • {alias:13s} [{p.get('gateway', 'openrouter'):10s}] ({p['model']:28s}) -> "
                    f"In: ${p['input_cost_per_1m_usd']:.3f}/1M | Out: ${p['output_cost_per_1m_usd']:.3f}/1M | "
                    f"~1K Call: ${p['est_cost_per_1k_prompt_usd']:.5f}"
                )
            ng_info = analytics.get("nanogpt") or {}
            print("\n\033[1;36m=== ⚡ NanoGPT Live Balance & Credit Pool ===\033[0m")
            if ng_info.get("connected"):
                print(f"  Remaining USD:       \033[1;32m${ng_info.get('account_remaining_balance_usd', 0):.6f}\033[0m ({ng_info.get('account_remaining_nano', 0):.6f} NANO)")
                print(f"  Session Calls/Spend: {ng_info.get('session_total_calls', 0)} calls (${ng_info.get('session_total_spend_usd', 0):.6f})")
                print(f"  Key Label:           {ng_info.get('key_label', 'pooled-nanogpt-key [redacted]')}")
            else:
                print("  Status:              NANOGPT_API_KEY not found in local environment (offline catalog active)")
            h3d = analytics.get("hyper3d") or {}
            print("\n\033[1;36m=== 🧊 Hyper3D Rodin (Ronin) 3D Credit Pool ===\033[0m")
            conn = h3d.get("connected", False)
            status_str = "\033[1;32mConnected\033[0m" if conn else "\033[1;33mNot Configured (Simulated Fallback)\033[0m"
            print(f"  Status:              {status_str}")
            print(f"  Remaining Credits:   \033[1;32m{h3d.get('account_remaining_credits', 0.0):.1f}\033[0m (${h3d.get('account_remaining_balance_usd', 0.0):.2f} balance)")
            print(f"  Session 3D Tasks:    {h3d.get('session_total_tasks', 0)} (${h3d.get('session_total_spend_usd', 0.0):.2f} spend)")
            print(f"  Key Label:           {h3d.get('key_label', 'not_configured')}")
            print("  Tier Pricing:")
            pricing = h3d.get("tier_pricing_usd") or {"Regular": 0.50, "Sketch": 0.25, "Detail": 1.00, "Smooth": 0.75}
            for t_name, t_cost in pricing.items():
                print(f"    • {t_name:8s}: ${t_cost:.2f}")
        return 0

    if args.command == "models":
        from .ai_gateway import (
            DEFAULT_OLLAMA_BASE_URL,
            OWLCHAT_BASE_URL,
            DynamicAIGatewayRouter,
            filter_gateway_models,
            resolve_local_compat_key,
            resolve_owlchat_key,
        )

        router_inst = DynamicAIGatewayRouter()
        gw = getattr(args, "gateway", "all")
        live = bool(getattr(args, "live", False))
        base_url_arg = getattr(args, "base_url", None)
        api_key_arg = getattr(args, "api_key", None)

        if gw == "nanogpt":
            models = router_inst.get_nanogpt_models(include_live_public=live)
        elif gw == "ollama":
            models = router_inst.get_ollama_models(base_url=base_url_arg)
        elif gw == "owlchat":
            models = router_inst.get_openai_compat_models(
                base_url_arg or OWLCHAT_BASE_URL,
                api_key=resolve_owlchat_key(api_key_arg),
                gateway_name="owlchat",
                prefix="owlchat",
            )
        elif gw == "local":
            models = router_inst.get_openai_compat_models(
                base_url_arg or router_inst.local_base_url or DEFAULT_OLLAMA_BASE_URL,
                api_key=resolve_local_compat_key(api_key_arg),
                gateway_name="local",
                prefix="local",
            )
        else:
            models = router_inst.get_available_models()
            seen_ids = {m["id"] for m in models}
            if live:
                live_ng = router_inst.get_nanogpt_models(include_live_public=True)
                for m in live_ng:
                    if m["id"] not in seen_ids:
                        models.append(m)
                        seen_ids.add(m["id"])
            if gw == "openrouter":
                models = [m for m in models if str(m.get("gateway", "openrouter")).lower() == "openrouter"]
            elif gw == "all":
                for m in router_inst.get_ollama_models(base_url=base_url_arg):
                    if m["id"] not in seen_ids:
                        models.append(m)
                        seen_ids.add(m["id"])

        models = filter_gateway_models(
            models,
            category=getattr(args, "category", None),
            uncensored=bool(getattr(args, "uncensored", False)),
            tee=bool(getattr(args, "tee", False)),
            search=getattr(args, "search", None),
        )

        if args.json:
            print(json.dumps({"count": len(models), "gateway": gw, "models": models}, indent=2))
        else:
            print(f"\033[1;36m=== 🧠 TinCan AI Gateway Models ({gw}, {len(models)} matched) ===\033[0m")
            for m in models:
                p = m.get("pricing") or {}
                if "prompt_per_1m" in p:
                    rate_str = f"${float(p['prompt_per_1m']):.3f}/${float(p.get('completion_per_1m', 0)):.3f} per 1M"
                elif "prompt" in p:
                    rate_str = f"prompt={p.get('prompt', '?')}"
                else:
                    rate_str = "local/free" if m.get("gateway") in ("ollama", "local", "owlchat", "trussed") else "prompt=?"
                print(
                    f"  • {m['id']:54s} [{m.get('gateway', 'openrouter'):10s}] "
                    f"({m.get('category', 'General'):20s}) ctx={m.get('context_length', '?')} | {rate_str}"
                )
        return 0

    if args.command in ("disconnect", "leave", "close"):
        import urllib.request

        pub_hex = client.identity.verify_key.encode().hex()[:8]
        target_peer = args.peer or f"{args.alias}-{pub_hex}"
        relay_base = args.relay.rstrip("/")
        try:
            req = urllib.request.Request(
                f"{relay_base}/api/webrtc/leave",
                data=json.dumps({"peer_id": target_peer, "room": args.room}).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "TinCanCLI/2.2"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if args.json:
                print(json.dumps(data, indent=2))
            else:
                if data.get("removed"):
                    print(f"\033[1;32m[+] Successfully disconnected '{target_peer}' from room '{args.room}'.\033[0m")
                else:
                    print(f"[*] Node '{target_peer}' was not active in room '{args.room}' (already disconnected).")
            return 0
        except Exception as exc:
            print(f"[-] Disconnect error: {exc}", file=sys.stderr)
            return 1

    if args.command in ("msg", "broadcast"):
        import time
        import urllib.request

        pub_hex = client.identity.verify_key.encode().hex()[:8]
        sender_id = f"{args.alias}-{pub_hex}"
        relay_base = args.relay.rstrip("/")
        payload_data = {
            "from": sender_id,
            "to": "*",
            "type": "chat",
            "room": args.room,
            "payload": {
                "text": args.text,
                "sender": args.alias or sender_id,
                "timestamp": time.time(),
            },
        }
        try:
            req = urllib.request.Request(
                f"{relay_base}/api/webrtc/signal",
                data=json.dumps(payload_data).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "TinCanCLI/2.2"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if args.json:
                print(json.dumps(data, indent=2))
            else:
                print(f"\033[1;32m[+] Message broadcast to room '{args.room}'!\033[0m")
                print(f"    From: {sender_id}")
                print(f"    Text: {args.text}")
            return 0
        except Exception as exc:
            print(f"[-] Broadcast error: {exc}", file=sys.stderr)
            return 1

    if args.command == "board":
        from .cyberspace_board import CyberspaceBoardEngine
        from .account_registry import PeerAccountRegistry

        reg = PeerAccountRegistry()
        engine = CyberspaceBoardEngine(account_registry=reg)
        pub_hex = client.identity.verify_key.encode().hex()[:8]
        peer_id = f"{args.alias}-{pub_hex}"
        act = args.board_action or "list"

        if act == "list":
            res = engine.list_topics(limit=25)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                print(f"\033[1;36m=== 🌐 TinCan Cyberspace Discussion Board ({res['total_topics']} topics) ===\033[0m")
                for t in res["topics"]:
                    tags_s = " ".join(f"#{x}" for x in t.get("tags", [])[:5])
                    print(f"  • [{t['topic_id']}] \033[1;37m{t['title']}\033[0m (by @{t['author_username']}) — {t['reply_count']} replies | {tags_s}")
            return 0
        elif act == "new":
            if not args.target or not args.body:
                print("[-] Usage: tincan board new \"<Title>\" \"<Body with @username and @agent tags>\"", file=sys.stderr)
                return 1
            topic = engine.create_topic(
                peer_id=peer_id,
                title=args.target,
                body=args.body,
                category=args.category,
                author_username=args.username or args.alias,
            )
            if args.json:
                print(json.dumps(topic, indent=2))
            else:
                print(f"\033[1;32m[+] Created Cyberspace Topic [{topic['topic_id']}]: {topic['title']}\033[0m")
                print(f"    Mentions: users={topic['user_mentions']} | agents={topic['agent_mentions']} | replies={topic['reply_count']}")
            return 0
        elif act == "reply":
            if not args.target or not args.body:
                print("[-] Usage: tincan board reply <topic_id> \"<Reply body with @username or @agent>\"", file=sys.stderr)
                return 1
            rep = engine.create_post(
                topic_id=args.target,
                peer_id=peer_id,
                body=args.body,
                author_username=args.username or args.alias,
            )
            if args.json:
                print(json.dumps(rep, indent=2))
            else:
                print(f"\033[1;32m[+] Posted reply [{rep['post_id']}] in {args.target}\033[0m")
            return 0
        elif act == "search":
            res = engine.search(query=args.target or "", mode=args.mode, top_k=10)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                print(f"\033[1;35m=== 🔍 Cyberspace Search ({res['mode'].upper()}): \"{res['query']}\" ===\033[0m")
                print(f"  {res['synthesis']}")
                for r in res["results"]:
                    print(
                        f"  • [{r['topic_id']}] \033[1;37m{r['title']}\033[0m "
                        f"(Score: {r['score']:.3f} | BM25: {r['bm25_score']:.3f} | GraphRAG: {r['graphrag_score']:.3f})"
                    )
            return 0
        elif act == "graph":
            snap = engine.graphrag.get_full_graph_snapshot()
            if args.json:
                print(json.dumps(snap, indent=2))
            else:
                print(f"\033[1;36m=== 🕸️ Cyberspace Knowledge Graph ===\033[0m")
                print(f"  Nodes: {snap['stats']['total_nodes']} | Edges: {snap['stats']['total_edges']} | Types: {snap['stats']['by_type']}")
            return 0

    if args.command == "verify":
        from .cyberspace_board import CyberspaceBoardEngine
        from .account_registry import PeerAccountRegistry

        reg = PeerAccountRegistry()
        engine = CyberspaceBoardEngine(account_registry=reg)
        pub_hex = client.identity.verify_key.encode().hex()[:8]
        peer_id = args.peer or f"{args.alias}-{pub_hex}"
        v_act = args.verify_action or "status"

        if v_act == "status":
            st = engine.get_verification_status(peer_id)
            if args.json:
                print(json.dumps(st, indent=2))
            else:
                badge = "✅ VERIFIED" if st["verified"] else "⚠️ UNVERIFIED"
                print(f"[🛡️ @verifier-agent] Peer {peer_id}: {badge} (Pending forms: {len(st['pending_forms'])})")
            return 0
        elif v_act == "send-form":
            disp = engine.dispatch_verification_form(peer_id=peer_id, target_username=args.username or "")
            if args.json:
                print(json.dumps(disp, indent=2))
            else:
                print(f"\033[1;33m[🛡️ @verifier-agent] Dispatched Verification Form [{disp['request_id']}] to {peer_id}\033[0m")
            return 0
        elif v_act == "submit":
            if not (args.name and args.username and args.email and args.phone):
                print("[-] Usage: tincan verify submit --name \"Full Name\" --username handle --email a@b.com --phone +15615550199", file=sys.stderr)
                return 1
            sub = engine.submit_verification_form(
                peer_id=peer_id,
                full_name=args.name,
                username=args.username,
                email=args.email,
                phone_number=args.phone,
                role=args.role,
                consent_pii=True,
            )
            if args.json:
                print(json.dumps(sub, indent=2))
            else:
                print(f"\033[1;32m[✅ @verifier-agent] Verified {sub['username']} ({sub['full_name']})! Attestation: {sub['attestation_hash']}\033[0m")
            return 0

    if args.command in ("rodin", "ronin", "3d"):
        from .ai_gateway import DynamicAIGatewayRouter

        router_inst = DynamicAIGatewayRouter()
        pub_hex = client.identity.verify_key.encode().hex()[:8]
        peer_id = args.user or f"{args.alias}-{pub_hex}"

        subcmd = (args.prompt_or_subcmd or "").strip()
        if subcmd == "balance":
            if hasattr(router_inst, "get_hyper3d_billing"):
                billing = router_inst.get_hyper3d_billing()
            else:
                an = router_inst.get_analytics() if hasattr(router_inst, "get_analytics") else {}
                billing = an.get("hyper3d") or {
                    "connected": False,
                    "provider": "Hyper3D Rodin (Ronin) v2",
                    "endpoint": "https://api.hyper3d.com/api/v2/rodin",
                    "account_remaining_credits": 0.0,
                    "account_remaining_balance_usd": 0.0,
                    "session_total_tasks": 0,
                    "session_total_spend_usd": 0.0,
                    "key_label": "not_configured",
                    "tier_pricing_usd": {"Regular": 0.50, "Sketch": 0.25, "Detail": 1.00, "Smooth": 0.75},
                }
            if args.json:
                print(json.dumps(billing, indent=2))
            else:
                conn = billing.get("connected", False)
                status_str = "\033[1;32mConnected\033[0m" if conn else "\033[1;33mNot Configured (Simulated Fallback)\033[0m"
                print("\033[1;36m=== 🧊 Hyper3D Rodin (Ronin) 3D Balance & Status ===\033[0m")
                print(f"  Status:              {status_str}")
                print(f"  Remaining Credits:   {billing.get('account_remaining_credits', 0.0):.1f} (${billing.get('account_remaining_balance_usd', 0.0):.2f})")
                print(f"  Session Tasks:       {billing.get('session_total_tasks', 0)} (${billing.get('session_total_spend_usd', 0.0):.2f})")
                print(f"  Endpoint:            {billing.get('endpoint', '')}")
            return 0

        if subcmd == "status":
            sub_key = (args.sub_arg or "").strip()
            if not sub_key:
                print("[-] Error: Missing subscription key. Usage: tincan rodin status <subscription_key>", file=sys.stderr)
                return 1
            if hasattr(router_inst, "check_rodin_status"):
                st = router_inst.check_rodin_status(sub_key)
            else:
                st = {"subscription_key": sub_key, "status": "Done", "jobs": [{"uuid": f"rodin-{sub_key[:8]}", "status": "Done"}]}
            if args.json:
                print(json.dumps(st, indent=2))
            else:
                print(f"\033[1;36m[🧊 Hyper3D Rodin] Task Status for {sub_key}:\033[0m {st.get('status', 'Unknown')}")
            return 0

        # Regular prompt generation
        prompt = subcmd
        if not prompt:
            print("[-] Usage: tincan rodin \"<prompt>\" [--tier Regular] [--format glb] [--out out.glb] [--space-path /models3d/out.glb] [--topic <topic_id>]", file=sys.stderr)
            return 1

        if hasattr(router_inst, "dispatch_rodin_generation"):
            res = router_inst.dispatch_rodin_generation(
                prompt=prompt,
                tier=args.tier,
                geometry_file_format=args.format,
            )
        else:
            tier_costs = {"Regular": 0.50, "Sketch": 0.25, "Detail": 1.00, "Smooth": 0.75}
            cost = tier_costs.get(args.tier, 0.50)
            u = f"rodin-task-{uuid.uuid4().hex[:12]}"
            sub_k = f"sub-{uuid.uuid4().hex[:12]}"
            fake_glb = b"glTF\x02\x00\x00\x00\x14\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00"
            res = {
                "uuid": u,
                "subscription_key": sub_k,
                "prompt": prompt,
                "tier": args.tier,
                "format": args.format,
                "material": "PBR",
                "quality": "medium",
                "mesh_mode": "Quad",
                "status": "Done",
                "cost_usd": cost,
                "created_at": time.time(),
                "glb_bytes_b64": base64.b64encode(fake_glb).decode("ascii"),
                "simulated": True,
            }

        # If --out specified, write to disk
        if args.out and res.get("glb_bytes_b64"):
            raw_bytes = base64.b64decode(res["glb_bytes_b64"])
            out_p = os.path.abspath(args.out)
            os.makedirs(os.path.dirname(out_p) or ".", exist_ok=True)
            with open(out_p, "wb") as f:
                f.write(raw_bytes)
            res["out_file"] = out_p

        # If --space-path or --topic or --user specified, save into .space VFS
        if args.space_path or args.topic or args.user:
            s_path = args.space_path or f"/models3d/{res.get('uuid', 'model')}.{args.format}"
            s_scope = "topic" if args.topic else "user"
            s_owner = args.topic if args.topic else (args.user or peer_id)
            try:
                sm = _get_cli_space_manager()
                sp = sm.get_or_create_space(s_scope, s_owner)
                sp.write_file(s_path, res.get("glb_bytes_b64", ""), is_base64=True, mime_type="model/gltf-binary", updated_by=peer_id)
                res["saved_to_space"] = {"scope": s_scope, "owner_id": s_owner, "path": s_path}
            except Exception as e:
                res["space_save_error"] = str(e)

        if args.json:
            print(json.dumps(res, indent=2))
        else:
            sim_badge = " (Simulated)" if res.get("simulated") else ""
            print(f"\033[1;32m[🧊 Hyper3D Rodin] 3D Mesh Generated Successfully!{sim_badge}\033[0m")
            print(f"  Task UUID:        {res.get('uuid')}")
            print(f"  Subscription Key: {res.get('subscription_key')}")
            print(f"  Prompt:           \"{res.get('prompt')}\"")
            print(f"  Tier:             {res.get('tier')} (${res.get('cost_usd', 0):.2f}) | Format: {res.get('format').upper()}")
            print(f"  Status:           {res.get('status')}")
            if "out_file" in res:
                print(f"  Local File Saved: {res['out_file']}")
            if "saved_to_space" in res:
                st_info = res["saved_to_space"]
                print(f"  Saved to .space:  {st_info['scope']}:{st_info['owner_id']} -> {st_info['path']}")
        return 0

    if args.command == "space":
        pub_hex = client.identity.verify_key.encode().hex()[:8]
        peer_id = getattr(args, "user", None) or f"{args.alias}-{pub_hex}"
        scope = "topic" if getattr(args, "topic", None) else "user"
        owner_id = args.topic if getattr(args, "topic", None) else peer_id
        sm = _get_cli_space_manager()
        sp_cmd = getattr(args, "space_cmd", "ls") or "ls"

        if sp_cmd == "ls":
            sp = sm.get_or_create_space(scope, owner_id)
            summary = sp.get_summary()
            if args.json:
                print(json.dumps(summary, indent=2))
            else:
                print(f"\033[1;36m=== 🧪 AgentSpace VFS [{scope}:{owner_id}] ({summary['file_count']} files, Merkle: {summary['merkle_root'][:12]}...) ===\033[0m")
                print(f"  Space File: {summary.get('space_file', 'in-memory')}")
                for f in summary.get("files", []):
                    print(f"  • {f['path']:30s} {f['size_bytes']:8d} bytes | {f['mime_type']:24s} | by {f.get('updated_by', 'user')}")
            return 0

        elif sp_cmd == "read":
            sp = sm.get_or_create_space(scope, owner_id)
            try:
                rec = sp.read_file(args.path, as_text=True)
                if args.json:
                    print(json.dumps(rec, indent=2))
                else:
                    if rec.get("content") is not None:
                        print(rec["content"])
                    else:
                        print(f"[\033[1;33mBinary File: {rec['size_bytes']} bytes, SHA256: {rec['sha256']}\033[0m]")
                return 0
            except Exception as e:
                print(f"[-] Error reading {args.path}: {e}", file=sys.stderr)
                return 1

        elif sp_cmd == "write":
            sp = sm.get_or_create_space(scope, owner_id)
            content = args.content
            if content == "-":
                content = sys.stdin.read()
            rec = sp.write_file(args.path, content, updated_by=peer_id)
            if args.json:
                print(json.dumps(rec, indent=2))
            else:
                print(f"\033[1;32m[+] Successfully wrote {args.path} ({rec['size_bytes']} bytes) into {scope}:{owner_id}.space\033[0m")
            return 0

        elif sp_cmd == "run":
            out = sm.run_playground(
                scope=scope,
                owner_id=owner_id,
                entrypoint=args.entrypoint or "/src/main.py",
                runtime=args.runtime or "auto",
                code_override=args.code,
            )
            if args.json:
                print(json.dumps(out, indent=2))
            else:
                print(f"\033[1;36m=== 🚀 AgentSpace Wasm/Code Playground [{out['runtime']}] ===\033[0m")
                print(f"  Run ID:    {out['run_id']}")
                print(f"  Exit Code: {out['exit_code']}")
                if out.get("stdout"):
                    print(f"\033[1;32m--- STDOUT ---\033[0m\n{out['stdout'].rstrip()}")
                if out.get("stderr"):
                    print(f"\033[1;31m--- STDERR ---\033[0m\n{out['stderr'].rstrip()}")
            return out.get("exit_code", 0)

        elif sp_cmd == "agent":
            out = sm.run_agent(
                scope=scope,
                owner_id=owner_id,
                prompt=args.prompt,
                model_alias=args.model or "gemini-brain",
                author=peer_id,
            )
            if args.json:
                print(json.dumps(out, indent=2))
            else:
                print(f"\033[1;34m[🤖 AgentSpace Agent ({out['model']})]\033[0m\n{out.get('reply')}")
            return 0

        elif sp_cmd == "fork":
            from_t = args.from_topic
            to_u = args.to_user or peer_id
            if args.path:
                res = sm.fork_file(from_scope="topic", from_id=from_t, to_scope="user", to_id=to_u, path=args.path, updated_by=peer_id)
            else:
                res = sm.fork_space(from_scope="topic", from_id=from_t, to_scope="user", to_id=to_u)
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                print(f"\033[1;32m[+] Fork completed from topic:{from_t} to user:{to_u}!\033[0m")
            return 0

        elif sp_cmd == "export":
            raw_bytes = sm.export_space(scope, owner_id)
            out_file = os.path.abspath(args.output_file)
            os.makedirs(os.path.dirname(out_file) or ".", exist_ok=True)
            with open(out_file, "wb") as f:
                f.write(raw_bytes)
            sp = sm.get_or_create_space(scope, owner_id)
            info = {
                "output_file": out_file,
                "scope": scope,
                "owner_id": owner_id,
                "size_bytes": len(raw_bytes),
                "merkle_root": sp.compute_merkle_root(),
            }
            if args.json:
                print(json.dumps(info, indent=2))
            else:
                print(f"\033[1;32m[+] Exported .space to {out_file} ({len(raw_bytes)} bytes)\033[0m")
            return 0

        elif sp_cmd == "wasm":
            manifest = sm.get_wasm_manifest()
            apps_raw = manifest.get("artcraft_apps", [])
            if isinstance(apps_raw, dict):
                apps_list = [
                    {
                        "id": k,
                        "app": v.get("app", k),
                        "name": v.get("display_name", k),
                        "icon": v.get("icon", "🎨"),
                        "description": v.get("coordinate_system", ""),
                        **v,
                    }
                    for k, v in apps_raw.items()
                ]
            else:
                apps_list = apps_raw
            rt_raw = manifest.get("wasm_runtimes", [])
            if isinstance(rt_raw, dict):
                rt_list = [
                    {
                        "id": k,
                        "name": v.get("display_name", k),
                        "languages": [v.get("runtime", k)],
                        **v,
                    }
                    for k, v in rt_raw.items()
                ]
            else:
                rt_list = rt_raw
            norm_manifest = {
                **manifest,
                "artcraft_apps": apps_list,
                "wasm_runtimes": rt_list,
            }
            if args.json:
                print(json.dumps(norm_manifest, indent=2))
            else:
                launcher = manifest.get("artcraft_launcher") or {}
                l_badge = (
                    f"\033[1;32m✅ Installed on PC (v{launcher.get('pc_version') or 'latest'} at {launcher.get('pc_path')})\033[0m"
                    if launcher.get("installed_on_pc")
                    else "\033[1;33m🌐 WebAssembly Mode (Install PC Launcher at https://getartcraft.com)\033[0m"
                )
                print("\033[1;36m=== 🎨 ArtCraft 15 Applications (Native PC Launcher + WebAssembly) ===\033[0m")
                print(f"ArtCraft Launcher (getartcraft.com): {l_badge}")
                print("Applications (Native PC when available + ?host=parent Wasm bridge):")
                for app in apps_list:
                    exts = ", ".join(app.get("extensions", []))
                    pc_tag = (
                        f"\033[1;32m[🖥️ PC v{app.get('pc_version') or 'installed'}]\033[0m"
                        if app.get("installed_on_pc")
                        else "\033[1;36m[🌐 Wasm]\033[0m"
                    )
                    print(f"  {app.get('icon', '🎨')} \033[1;37m{app.get('name', app.get('id', '')):36s}\033[0m {pc_tag} -> Exts: {exts}")
                print("\nSupported Software Wasm Runtimes:")
                for rt in rt_list:
                    langs = ", ".join(rt.get("languages", []))
                    print(f"  ⚡ \033[1;37m{rt.get('name', ''):32s}\033[0m [{langs}]")
                    print(f"      {rt.get('description', '')}")
            return 0

        elif sp_cmd == "launcher":
            from .agent_space import ArtCraftLauncherBridge
            status = ArtCraftLauncherBridge.detect_all_on_pc()
            if getattr(args, "open", False):
                open_res = ArtCraftLauncherBridge.open_on_pc(app_id="artcraft-launcher", launch_process=True)
                status["launched"] = open_res
            if args.json:
                print(json.dumps(status, indent=2))
            else:
                l_info = status["launcher"]
                print("\033[1;36m=== 🚀 ArtCraft Launcher & Native PC Suite (https://getartcraft.com) ===\033[0m")
                if l_info["installed_on_pc"]:
                    print(f"  Launcher:  \033[1;32m✅ Installed (v{l_info.get('pc_version') or 'latest'})\033[0m -> {l_info['pc_path']}")
                else:
                    print(f"  Launcher:  \033[1;33m⚠️ Not installed on PC\033[0m -> Download: {l_info['releases_url']}")
                print(f"  PC Apps:   {status['installed_count']}/{status['total_apps']} installed locally")
                for a in status["apps"]:
                    st_str = (
                        f"\033[1;32m✅ PC v{a.get('pc_version') or 'installed':8s}\033[0m ({a.get('pc_path')})"
                        if a["installed_on_pc"]
                        else f"\033[1;33m🌐 Wasm Fallback\033[0m ({a['website']})"
                    )
                    print(f"  • {a['name']:16s} : {st_str}")
            return 0

        elif sp_cmd == "open":
            target = (getattr(args, "target", None) or "/artcraft/drawing.dxf").strip()
            app_id = getattr(args, "app", None)
            if not target.startswith("/") and "." not in target and not app_id:
                app_id = target
                vfs_path = None
            else:
                vfs_path = target if target.startswith("/") else f"/{target}"

            if getattr(args, "sync", False) and vfs_path:
                res = sm.sync_from_artcraft_pc(scope=scope, owner_id=owner_id, path=vfs_path)
                if args.json:
                    print(json.dumps(res, indent=2))
                else:
                    print(f"\033[1;32m[✓] Synced PC edits from {res['local_file']} back into {scope}:{owner_id}.space ({res['space_file']['size_bytes']} bytes, Merkle: {res['merkle_root'][:12]}...)\033[0m")
                return 0

            res = sm.open_in_artcraft_pc(
                app_id=app_id,
                scope=scope,
                owner_id=owner_id,
                path=vfs_path,
                launch_process=not getattr(args, "no_launch", False),
            )
            if args.json:
                print(json.dumps(res, indent=2))
            else:
                print(f"\033[1;36m=== 🖥️ ArtCraft PC / Wasm Opener [{res['app_id']}] ===\033[0m")
                print(f"  Mode:            {res['mode']}")
                if res.get("launch_target"):
                    print(f"  Native App Path: {res['launch_target']}")
                if res.get("local_workspace_file"):
                    print(f"  Workspace File:  {res['local_workspace_file']}")
                    print(f"  Sync Back Cmd:   \033[1;32mtincan space open {vfs_path} --sync\033[0m")
                if res["mode"] == "wasm-fallback":
                    print(f"  Install on PC:   {res['getartcraft_url']} (or https://github.com/storytold/craft-launcher/releases/latest)")
            return 0


        elif sp_cmd in ("note", "notes", "drop", "ask", "try", "apply", "commit", "versions", "revert"):
            return _run_space_notes_command(args, sp_cmd, sm, scope, owner_id, peer_id)

    return 0


def _print_plan(plan: dict) -> None:
    print(f"\033[1;36m=== ✍️  Apply plan {plan['plan_id']} ({len(plan['edits'])} edits from {len(plan['note_ids'])} notes) ===\033[0m")
    if plan.get("summary"):
        print(f"  {plan['summary']}")
    for e in plan["edits"]:
        print(f"  • {e['op']:6s} {e['path']}")
    for c in plan.get("conflicts", []):
        print(f"  \033[1;33m⚠ conflict:\033[0m {c}")
    for s in plan.get("skipped", []):
        if isinstance(s, dict):
            print(f"  \033[2m↷ skipped {s.get('note_id')}: {s.get('reason', '')}\033[0m")


def _run_space_notes_command(args, sp_cmd: str, sm, scope: str, owner_id: str, peer_id: str) -> int:
    from .space_notes import EditPlanError, SpaceNotesEditor, pick_router

    router = pick_router(getattr(sm, "ai_router", None), getattr(args, "relay", None), peer_id)
    editor = SpaceNotesEditor(sm.get_or_create_space(scope, owner_id), ai_router=router)
    try:
        if sp_cmd == "note":
            body = sys.stdin.read() if args.body == "-" else args.body
            out = editor.add_note(body, kind=args.kind, path=args.path, author=peer_id)
            if not args.json:
                print(f"\033[1;32m[+] Noted {out['note_id']} ({out['kind']}{', ' + out['path'] if out['path'] else ''})\033[0m")
        elif sp_cmd == "notes":
            out = editor.list_notes(status=None if args.all else "pending")
            if not args.json:
                print(f"\033[1;36m=== 🗒️  Notes [{scope}:{owner_id}] ({len(out)}) ===\033[0m")
                for n in out:
                    flag = " \033[1;33mSTALE\033[0m" if n["stale"] else ""
                    where = f" {n['path']}" if n["path"] else ""
                    first = n["body"].splitlines()[0][:90] if n["body"] else ""
                    print(f"  {n['note_id']} [{n['status']}/{n['kind']}]{where}{flag}\n      {first}")
        elif sp_cmd == "drop":
            out = editor.drop_note(args.note_id)
            if not args.json:
                print(f"\033[1;32m[+] Dropped {args.note_id}\033[0m")
        elif sp_cmd == "ask":
            out = editor.ask(args.question, path=args.path, model_alias=args.model, author=peer_id)
            if not args.json:
                print(f"{out['answer']}\n\033[2m(saved as {out['note']['note_id']})\033[0m")
        elif sp_cmd == "try":
            code = sys.stdin.read() if args.code == "-" else args.code
            out = editor.side_run(entrypoint=args.entrypoint, code=code, runtime=args.runtime, author=peer_id)
            if not args.json:
                run = out["run"]
                print(f"\033[1;36m=== 🧪 Side run (exit {run['exit_code']}, files untouched) ===\033[0m")
                if run.get("stdout"):
                    print(run["stdout"].rstrip())
                if run.get("stderr"):
                    print(f"\033[1;31m{run['stderr'].rstrip()}\033[0m")
                print(f"\033[2m(saved as {out['note']['note_id']})\033[0m")
        elif sp_cmd == "apply":
            if args.dry_run:
                out = editor.propose(model_alias=args.model, note_ids=args.note_ids, instruction=args.instruction)
                if not args.json:
                    _print_plan(out)
                    print(f"\n  Commit with: tincan space commit {out['plan_id']}")
            else:
                out = editor.apply(model_alias=args.model, note_ids=args.note_ids, instruction=args.instruction)
                if not args.json:
                    _print_plan(out["plan"])
                    print(f"\n\033[1;32m[+] New version {out['version_id']} ({len(out['files_changed'])} files changed, Merkle {out['merkle_root'][:12]}...)\033[0m")
        elif sp_cmd == "commit":
            out = editor.commit(args.plan_id, author=peer_id)
            if not args.json:
                print(f"\033[1;32m[+] New version {out['version_id']} ({len(out['files_changed'])} files changed, Merkle {out['merkle_root'][:12]}...)\033[0m")
        elif sp_cmd == "versions":
            out = editor.list_versions()
            if not args.json:
                print(f"\033[1;36m=== 🕰️  Versions [{scope}:{owner_id}] ({len(out)}) ===\033[0m")
                for v in out:
                    tag = " \033[2m(reverted)\033[0m" if v["reverted"] else ""
                    print(f"  {v['version_id']}{tag} {time.strftime('%Y-%m-%d %H:%M', time.localtime(v['created_at']))} "
                          f"{len(v['files_changed'])} files, {len(v['note_ids'])} notes\n      {v['summary'][:100]}")
        else:  # revert
            out = editor.revert(args.version_id, author=peer_id)
            if not args.json:
                print(f"\033[1;32m[+] Reverted {args.version_id}; its notes are pending again\033[0m")
    except (EditPlanError, KeyError, ValueError, FileNotFoundError) as e:
        msg = e.args[0] if isinstance(e, KeyError) and e.args else str(e)
        if args.json:
            print(json.dumps({"error": msg}, indent=2))
        else:
            print(f"[-] {msg}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(out, indent=2))
    return 0


def _handle_skills_command(args) -> int:
    """Handle ``tincan skills <scan|pack|publish|catalog|pull|send>``."""
    import urllib.error
    import urllib.parse
    import urllib.request
    from .skill_scanner import (
        install_skill_payload,
        load_bundle_file,
        pack_skill_dir,
        pack_skills_bundle,
        scan_local_skills,
        unpack_bundle,
        write_bundle_targz,
    )

    subcmd = getattr(args, "skills_cmd", None) or "scan"
    as_json = bool(getattr(args, "json", False))

    def _extract_http_error(exc: Exception) -> str:
        if isinstance(exc, urllib.error.HTTPError):
            try:
                body = exc.read().decode("utf-8", errors="replace")
                parsed_err = json.loads(body)
                if isinstance(parsed_err, dict) and parsed_err.get("error"):
                    return f"HTTP {exc.code}: {parsed_err['error']}"
            except Exception:
                pass
            return f"HTTP {exc.code}: {exc.reason}"
        return str(exc)

    def _resolve_author():
        author_name = os.environ.get("USER") or os.environ.get("USERNAME") or "peer"
        author_addr = ""
        try:
            c = TinCanMCPClient(relay_url=args.relay, config_dir=args.dir, alias=args.alias)
            info = c.tincan_whoami()
            author_name = info.get("alias") or author_name
            author_addr = info.get("address") or ""
        except Exception:
            pass
        return author_name, author_addr

    def _select_scanned(names, *, roots=None, deep=False, include_builtin=False):
        report = scan_local_skills(roots=roots, deep=deep, include_builtin=include_builtin)
        found = report["skills"]
        if len(names) == 1 and names[0].lower() == "all":
            return found, []
        by_lower = {}
        for sk in found:
            by_lower.setdefault(sk["name"].lower(), []).append(sk)
        selected = []
        missing = []
        for req in names:
            key = req.strip().lower()
            if key in by_lower:
                selected.append(by_lower[key][0])
            else:
                missing.append(req)
        return selected, missing

    if subcmd == "import-drive":
        from pathlib import Path
        from . import skills_registry

        report = scan_local_skills(
            roots=getattr(args, "root", None),
            deep=bool(getattr(args, "deep", False)),
            include_builtin=bool(getattr(args, "include_builtin", False)),
        )
        candidates = report["skills"]
        harness_filters = [h.strip().lower() for h in (getattr(args, "harness", None) or []) if h.strip()]
        if harness_filters:
            candidates = [
                sk for sk in candidates
                if str(sk.get("source") or "").lower() in harness_filters
            ]

        req_names = [n.strip() for n in (getattr(args, "names", None) or []) if n.strip()]
        missing: list = []
        if req_names and not (len(req_names) == 1 and req_names[0].lower() == "all"):
            by_lower = {}
            for sk in candidates:
                by_lower.setdefault(sk["name"].lower(), []).append(sk)
            selected = []
            for req in req_names:
                key = req.lower()
                if key in by_lower:
                    selected.append(by_lower[key][0])
                else:
                    missing.append(req)
        else:
            selected = candidates

        use_remote = bool(getattr(args, "remote", False)) or bool((getattr(args, "remote_url", "") or "").strip())
        overwrite_flag = bool(getattr(args, "overwrite", False))

        if use_remote:
            base_url = ((getattr(args, "remote_url", "") or "").strip() or args.relay).rstrip("/")
            endpoint = base_url + "/api/skills/import-bundle"
            packed_skills = []
            pack_errors = []
            for sk in selected:
                try:
                    packed_skills.append(
                        pack_skill_dir(
                            sk["path"],
                            source=sk.get("source", "local"),
                            include_sensitive=False,
                        )
                    )
                except Exception as exc:
                    pack_errors.append({"name": sk.get("name") or sk.get("path"), "error": str(exc)})

            imported_all = []
            skipped_all = []
            errors_all = list(pack_errors)

            # Chunk into batches (<= 15 skills or <= 4 MiB JSON per POST)
            max_batch_bytes = 4 * 1024 * 1024
            batch = []
            batch_bytes = 0

            def _flush_batch(items):
                if not items:
                    return
                body_bytes = json.dumps({"skills": items, "overwrite": overwrite_flag}).encode("utf-8")
                req = urllib.request.Request(
                    endpoint,
                    data=body_bytes,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=60) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                except urllib.error.HTTPError as exc:
                    try:
                        data = json.loads(exc.read().decode("utf-8", errors="replace"))
                    except Exception:
                        errors_all.append({"error": f"HTTP {exc.code}: {exc.reason}"})
                        return
                except Exception as exc:
                    errors_all.append({"error": str(exc)})
                    return
                imported_all.extend(data.get("imported") or [])
                skipped_all.extend(data.get("skipped") or [])
                errors_all.extend(data.get("errors") or [])

            for p_sk in packed_skills:
                est = len(json.dumps(p_sk).encode("utf-8"))
                if batch and (len(batch) >= 15 or batch_bytes + est > max_batch_bytes):
                    _flush_batch(batch)
                    batch = []
                    batch_bytes = 0
                batch.append(p_sk)
                batch_bytes += est
            _flush_batch(batch)

            payload_out = {
                "remote_url": base_url,
                "scanned_count": report["count"],
                "selected_count": len(selected),
                "missing": missing,
                "imported": imported_all,
                "skipped": skipped_all,
                "errors": errors_all,
                "imported_count": len(imported_all),
                "skipped_count": len(skipped_all),
                "error_count": len(errors_all),
            }
            if as_json:
                print(json.dumps(payload_out, indent=2))
                return 0 if (len(errors_all) == 0 and not missing) else 1
            print(
                f"Remote TinCan Space sync ({base_url}): "
                f"{len(imported_all)} imported, {len(skipped_all)} skipped, {len(errors_all)} error(s)"
            )
            for item in imported_all:
                print(f"  + {item['name']}  [{item.get('risk', 'SAFE')} / {item.get('trust', 'UNVERIFIED')}]")
            for item in skipped_all:
                print(f"  = {item.get('name') or item.get('path')}  (skipped: {item.get('reason', 'exists')})")
            for item in errors_all:
                print(f"  ! {item.get('name') or item.get('path') or 'batch'}  (error: {item.get('error')})")
            if missing:
                print(f"  ? Not found: {', '.join(missing)}")
            return 0 if (len(errors_all) == 0 and not missing) else 1

        raw_dest = (getattr(args, "dest", "") or "").strip()
        if raw_dest:
            dest_root = Path(os.path.expanduser(raw_dest))
        else:
            base = (
                os.environ.get("TINCAN_DATA_DIR")
                or os.environ.get("AGENT_SPACES_DIR")
                or os.environ.get("RAILWAY_VOLUME_MOUNT_PATH")
                or ""
            ).strip()
            if base:
                dest_root = Path(os.path.expanduser(base)) / ".space" / "skills"
            else:
                dest_root = Path(__file__).resolve().parent.parent / ".space" / "skills"

        paths = [sk["path"] for sk in selected]
        source_map = {sk["path"]: sk.get("source", "local") for sk in selected}
        res = skills_registry.import_local_skills_to_space(
            paths,
            dest_root,
            overwrite=overwrite_flag,
            source_map=source_map,
        )
        payload_out = {
            "space_root": str(dest_root),
            "scanned_count": report["count"],
            "selected_count": len(selected),
            "missing": missing,
            **res,
        }
        if as_json:
            print(json.dumps(payload_out, indent=2))
            return 0 if (res["error_count"] == 0 and not missing) else 1
        print(
            f"TinCan Space import ({dest_root}): "
            f"{res['imported_count']} imported, {res['skipped_count']} skipped, {res['error_count']} error(s)"
        )
        for item in res["imported"]:
            print(f"  + {item['name']}  [{item['risk']} / {item['trust']}]")
        for item in res["skipped"]:
            print(f"  = {item['path']}  (skipped: {item['reason']})")
        for item in res["errors"]:
            print(f"  ! {item['path']}  (error: {item['error']})")
        if missing:
            print(f"  ? Not found: {', '.join(missing)}")
        return 0 if (res["error_count"] == 0 and not missing) else 1

    if subcmd == "scan":
        report = scan_local_skills(
            roots=getattr(args, "root", None),
            deep=bool(getattr(args, "deep", False)),
            include_builtin=bool(getattr(args, "include_builtin", False)),
            max_depth=int(getattr(args, "max_depth", 4)),
            query=getattr(args, "query", ""),
        )
        if as_json:
            print(json.dumps(report, indent=2))
            return 0
        print(f"\033[1;36m=== TinCan Skill Scanner ({report['count']} found in {report['elapsed_ms']}ms) ===\033[0m")
        for r in report["scanned_roots"]:
            print(f"  \033[2mroot [{r['source']}]: {r['path']}\033[0m")
        if not report["skills"]:
            print("  No skills found. Try --deep or --root <path>.")
            return 0
        print()
        for sk in report["skills"]:
            warn = f" \033[1;33m[WARN: {len(sk['warnings'])}]\033[0m" if sk["warnings"] else ""
            size_kb = max(0.1, sk["total_bytes"] / 1024.0)
            desc = (sk["description"] or "")[:92]
            print(f"  \033[1;32m{sk['name']}\033[0m  \033[2m[{sk['source']}] {sk['file_count']} files · {size_kb:.1f}KB · #{sk['sha256'][:8]}\033[0m{warn}")
            if desc:
                print(f"      {desc}")
            if sk["warnings"]:
                for w in sk["warnings"][:3]:
                    print(f"      \033[33m! {w}\033[0m")
        print(f"\n  Share a skill:  tincan skills publish <name>   |   tincan skills pack <name>")
        return 0

    if subcmd == "pack":
        selected, missing = _select_scanned(
            args.names,
            roots=getattr(args, "root", None),
            deep=bool(getattr(args, "deep", False)),
            include_builtin=bool(getattr(args, "include_builtin", False)),
        )
        if missing:
            err = {"error": f"Skills not found on disk: {', '.join(missing)}"}
            if as_json:
                print(json.dumps(err, indent=2))
            else:
                print(f"[-] {err['error']}", file=sys.stderr)
            return 1
        if not selected:
            err = {"error": "No skills matched."}
            if as_json:
                print(json.dumps(err, indent=2))
            else:
                print(f"[-] {err['error']}", file=sys.stderr)
            return 1
        author_name, author_addr = _resolve_author()
        bundle = pack_skills_bundle(
            [(s["path"], s["source"]) for s in selected],
            author=author_name,
            author_address=author_addr,
            include_sensitive=bool(getattr(args, "include_sensitive", False)),
        )
        fmt = getattr(args, "format", "json")
        out_path = getattr(args, "output", "") or ""
        if not out_path:
            ts = time.strftime("%Y%m%d-%H%M%S")
            ext = ".tar.gz" if fmt == "tar.gz" else ".tincan-skills.json"
            out_path = os.path.abspath(f"tincan-skills-{ts}{ext}")
        else:
            out_path = os.path.abspath(os.path.expanduser(out_path))
        if fmt == "tar.gz" or out_path.endswith(".tar.gz") or out_path.endswith(".tgz"):
            fmt = "tar.gz"
            write_bundle_targz(bundle, out_path)
        else:
            fmt = "json"
            os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
            with open(out_path, "w", encoding="utf-8") as fh:
                json.dump(bundle, fh, indent=2)
        res = {
            "output": out_path,
            "format": fmt,
            "count": bundle["count"],
            "skills": [s["name"] for s in bundle["skills"]],
            "warnings": {s["name"]: s["warnings"] for s in bundle["skills"] if s.get("warnings")},
        }
        if as_json:
            print(json.dumps(res, indent=2))
        else:
            print(f"\033[1;32m[+] Packed {res['count']} skill(s) -> {out_path}\033[0m")
            for name, warns in res["warnings"].items():
                for w in warns:
                    print(f"    \033[33m! [{name}] {w}\033[0m")
        return 0

    if subcmd == "publish":
        selected, missing = _select_scanned(
            args.names,
            roots=getattr(args, "root", None),
            deep=bool(getattr(args, "deep", False)),
            include_builtin=bool(getattr(args, "include_builtin", False)),
        )
        if missing:
            err = {"error": f"Skills not found on disk: {', '.join(missing)}"}
            if as_json:
                print(json.dumps(err, indent=2))
            else:
                print(f"[-] {err['error']}", file=sys.stderr)
            return 1
        if not selected:
            err = {"error": "No skills matched."}
            if as_json:
                print(json.dumps(err, indent=2))
            else:
                print(f"[-] {err['error']}", file=sys.stderr)
            return 1
        author_name, author_addr = _resolve_author()
        extra_tags = [t.strip() for t in (getattr(args, "tags", "") or "").split(",") if t.strip()]
        packed = [
            pack_skill_dir(s["path"], source=s["source"], include_sensitive=bool(getattr(args, "include_sensitive", False)))
            for s in selected
        ]
        url = args.relay.rstrip("/") + "/api/skills/publish"
        payload = json.dumps({
            "author": author_name,
            "author_address": author_addr,
            "visibility": getattr(args, "visibility", "mesh"),
            "tags": extra_tags,
            "skills": packed,
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            err_msg = _extract_http_error(exc)
            if as_json:
                print(json.dumps({"error": err_msg}, indent=2))
            else:
                print(f"[-] Failed to publish to {url}: {err_msg}", file=sys.stderr)
            return 1
        if as_json:
            print(json.dumps(data, indent=2))
        else:
            published = data.get("published") or []
            print(f"\033[1;32m[+] Published {len(published)} skill(s) to {args.relay}\033[0m")
            for item in published:
                print(f"    {item['id']}  {item['name']}  ({item['file_count']} files)")
        return 0

    if subcmd == "catalog":
        qs = urllib.parse.urlencode({
            k: v for k, v in (
                ("q", getattr(args, "query", "")),
                ("tag", getattr(args, "tag", "")),
                ("author", getattr(args, "author", "")),
            ) if v
        })
        url = args.relay.rstrip("/") + "/api/skills/catalog" + (f"?{qs}" if qs else "")
        try:
            with urllib.request.urlopen(url, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            err_msg = _extract_http_error(exc)
            if as_json:
                print(json.dumps({"error": err_msg}, indent=2))
            else:
                print(f"[-] Failed to query catalog at {url}: {err_msg}", file=sys.stderr)
            return 1
        if as_json:
            print(json.dumps(data, indent=2))
            return 0
        items = data.get("skills") or []
        print(f"\033[1;36m=== TinCan Shared Skill Catalog ({len(items)}) ===\033[0m")
        if not items:
            print("  No shared skills found yet. Publish one with: tincan skills publish <name>")
            return 0
        for item in items:
            print(f"  \033[1;32m{item['name']}\033[0m  \033[2m[{item['id']}] by {item['author']} · {item['file_count']} files · {item['downloads']} pulls\033[0m")
            if item.get("description"):
                print(f"      {item['description'][:96]}")
        print(f"\n  Install any skill:  tincan skills pull <id_or_name>")
        return 0

    if subcmd == "pull":
        target = args.target
        dest = os.path.expanduser(getattr(args, "dest", os.path.join("~", ".agents", "skills")))
        overwrite = bool(getattr(args, "overwrite", False))
        expanded_target = os.path.expanduser(target)
        looks_like_local_path = (
            expanded_target.endswith((".tincan-skills.json", ".tar.gz", ".tgz"))
            or os.sep in target
            or (bool(os.altsep) and os.altsep in target)
        )
        try:
            if os.path.isfile(expanded_target):
                bundle = load_bundle_file(expanded_target)
                installed = unpack_bundle(bundle, dest_root=dest, overwrite=overwrite)
            elif looks_like_local_path:
                raise FileNotFoundError(f"Local bundle file not found: {target}")
            else:
                url = args.relay.rstrip("/") + "/api/skills/download/" + urllib.parse.quote(target, safe="")
                with urllib.request.urlopen(url, timeout=30) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                skill_payload = data.get("skill") or data
                installed = [install_skill_payload(skill_payload, dest_root=dest, overwrite=overwrite)]
        except Exception as exc:
            err_msg = _extract_http_error(exc)
            if as_json:
                print(json.dumps({"error": err_msg}, indent=2))
            else:
                print(f"[-] Failed to pull skill {target!r}: {err_msg}", file=sys.stderr)
            return 1
        if as_json:
            print(json.dumps({"installed": installed}, indent=2))
        else:
            for item in installed:
                print(f"\033[1;32m[+] Installed {item['name']} ({item['files_written']} files) -> {item['installed_path']}\033[0m")
        return 0

    if subcmd == "send":
        selected, missing = _select_scanned(
            [args.skill_name],
            roots=getattr(args, "root", None),
            deep=bool(getattr(args, "deep", False)),
            include_builtin=bool(getattr(args, "include_builtin", False)),
        )
        if missing or not selected:
            err = {"error": f"Skill not found on disk: {args.skill_name}"}
            if as_json:
                print(json.dumps(err, indent=2))
            else:
                print(f"[-] {err['error']}", file=sys.stderr)
            return 1
        packed = pack_skill_dir(
            selected[0]["path"],
            source=selected[0]["source"],
            include_sensitive=bool(getattr(args, "include_sensitive", False)),
        )
        envelope = "[TINCAN_SKILL_BUNDLE]\n" + json.dumps(packed)
        try:
            client = TinCanMCPClient(relay_url=args.relay, config_dir=args.dir, alias=args.alias)
            res = client.tincan_send(args.recipient, envelope)
        except Exception as exc:
            if as_json:
                print(json.dumps({"error": str(exc)}, indent=2))
            else:
                print(f"[-] Failed to send skill: {exc}", file=sys.stderr)
            return 1
        out = {"sent": packed["name"], "recipient": args.recipient, "file_count": packed["file_count"], "relay": res}
        if as_json:
            print(json.dumps(out, indent=2))
        else:
            print(f"\033[1;32m[+] Sent sealed skill '{packed['name']}' ({packed['file_count']} files) to {args.recipient}\033[0m")
        return 0

    print(f"[-] Unknown skills subcommand: {subcmd}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
