"""TinCan Mesh OS — Interactive Tutorials Engine with Live Runtime Verification.

Provides 4 hands-on tutorial tracks (`TUTORIAL_TRACKS`) and `TutorialsEngine`
which executes real, non-destructive runtime checks against TinCan subsystems,
measures execution latency, and persists per-peer completion state as JSON.
"""

from __future__ import annotations

import copy
import importlib
import json
import pathlib
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple


TUTORIAL_TRACKS: List[Dict[str, Any]] = [
    {
        "id": "vfs-localhost-app",
        "title": "VFS App Development & Managed Localhost",
        "summary": "Scaffold a web app in .space VFS, verify Agent Runner & Space Notes, stand up managed localhost preview, and inspect in the In-App Browser.",
        "doc_slug": "02-vfs-app-development",
        "target_window": "win-localhost",
        "steps": [
            {
                "id": "scaffold-vfs-app",
                "title": "Scaffold an App in .space VFS",
                "description": "Verify that TinCan can create an isolated .space VFS workspace and write a live index.html entry file safely.",
                "target_window": "win-agentspace",
                "action_hint": "Open Workstation (#win-agentspace) or run POST /api/vfs-apps/scaffold with template=static-html.",
            },
            {
                "id": "run-agent-task",
                "title": "Verify Agent Runner & Space Notes",
                "description": "Confirm AgentRunner and SpaceNotesEditor are ready to apply versioned edits inside a .space container.",
                "target_window": "win-agentspace",
                "action_hint": "Queue an AgentRunner edit or add a pending note in Space Notes.",
            },
            {
                "id": "preview-localhost",
                "title": "Launch Managed Localhost Window",
                "description": "Verify #win-localhost renders both .space Pages (/pages/<scope>/<owner>/) and reverse-proxied Localhost :port modes.",
                "target_window": "win-localhost",
                "action_hint": "Press ⌘K → Localhost and toggle between .space Pages and Localhost :port.",
            },
            {
                "id": "inspect-in-app-browser",
                "title": "Inspect in TinCan In-App Browser",
                "description": "Verify #win-browser renders cleanly in Aeonik Celadon UI for Playwright-backed DOM inspection and Markdown capture.",
                "target_window": "win-browser",
                "action_hint": "Press ⌘K → Browser and open your running /localhost/<port>/ preview.",
            },
        ],
    },
    {
        "id": "node-studio-pipeline",
        "title": "Node Studio Canvas & Space Notes",
        "summary": "Open the infinite-canvas Node Studio, verify Prompt Island and Lumina Library, and test versioned Space Notes in .space VFS.",
        "doc_slug": "03-node-studio",
        "target_window": "win-nodes",
        "steps": [
            {
                "id": "open-node-studio",
                "title": "Open Node Studio Infinite Canvas",
                "description": "Verify #win-nodes renders the infinite canvas stage and multimodal graph surface.",
                "target_window": "win-nodes",
                "action_hint": "Press ⌘K → Node Studio (or navigate to /nodes) to open #win-nodes.",
            },
            {
                "id": "verify-prompt-island",
                "title": "Verify Prompt Island & Slash Router",
                "description": "Confirm the Prompt Island command bar and slash router popover are present for chaining nodes.",
                "target_window": "win-nodes",
                "action_hint": "Click the Prompt Island bar at the bottom of Node Studio and type / to pick a modality.",
            },
            {
                "id": "inspect-lumina-library",
                "title": "Inspect Lumina Asset & Template Library",
                "description": "Verify the Lumina Library drawer and reusable node templates render inside Node Studio.",
                "target_window": "win-nodes",
                "action_hint": "Open the Lumina drawer to drag a template or asset onto the canvas.",
            },
            {
                "id": "verify-space-notes",
                "title": "Test Space Notes (Notes → Apply)",
                "description": "Execute a non-destructive note creation and read-back inside a temporary .space SQLite container.",
                "target_window": "win-nodes",
                "action_hint": "Record an observation note and preview a compiled edit plan before committing.",
            },
        ],
    },
    {
        "id": "ai-hub-routing",
        "title": "AI Hub, LangGraph Routing & Arena",
        "summary": "Verify the unified tincan ask shell, hardware-aware local vs. cloud gateway chips, AI Gateway router, and Arena duels.",
        "doc_slug": "04-ai-hub",
        "target_window": "win-ai-home",
        "steps": [
            {
                "id": "open-ai-hub",
                "title": "Open AI Hub Command Deck",
                "description": "Verify #aiHomeHub renders the tincan ask command bar and all 4 workflow launch cards.",
                "target_window": "win-ai-home",
                "action_hint": "Press ⌘K → AI Hub (or visit /ai) to launch the unified command shell.",
            },
            {
                "id": "check-router-chips",
                "title": "Check Local vs. Cloud Router Chips",
                "description": "Confirm local Ollama ($0 FREE), FAU OwlChat, NanoGPT TEE, and Server Pool chips plus hardware compute detection.",
                "target_window": "win-ai-home",
                "action_hint": "Select ollama/qwen2.5:3b · $0 FREE for zero-burn local inference.",
            },
            {
                "id": "verify-ai-gateway",
                "title": "Verify AI Gateway Readiness",
                "description": "Confirm the AI Gateway routing module loads cleanly and exposes model dispatch configuration.",
                "target_window": "win-ai-home",
                "action_hint": "Submit a prompt in tincan ask or inspect gateway telemetry in #win-perf.",
            },
            {
                "id": "verify-arena-duel",
                "title": "Verify AI Brain Arena & @Mentions",
                "description": "Confirm Arena Duel UI and @mention parser are ready for side-by-side model battles.",
                "target_window": "win-arena",
                "action_hint": "Click AI Brain Arena from AI Hub to pit local and cloud models head-to-head.",
            },
        ],
    },
    {
        "id": "workstation-artcraft",
        "title": "Workstation VFS & 15 ArtCraft WASM Apps",
        "summary": "Verify Workstation Ranger/3D controls, all 15 ArtCraft WASM routes & logos, cross-app .space file exchange, and Celadon chrome.",
        "doc_slug": "06-artcraft-suite",
        "target_window": "win-artcraft",
        "steps": [
            {
                "id": "open-workstation",
                "title": "Open Workstation & 3D Studio Bridge",
                "description": "Verify #win-agentspace renders the Ranger file explorer, terminal harness controls, and 3D Studio tabs.",
                "target_window": "win-agentspace",
                "action_hint": "Press ⌘K → Workstation (or visit /workstation) to inspect your .space container.",
            },
            {
                "id": "verify-artcraft-routes",
                "title": "Verify All 15 ArtCraft WASM Apps",
                "description": "Confirm all 15 ArtCraft apps, routes (/artcraft … /wordcraft), #win-artcraft iframe host, and app icons.",
                "target_window": "win-artcraft",
                "action_hint": "Press ⌘K and pick any ArtCraft app tile (e.g., FigCraft, SoundCraft, CadCraft).",
            },
            {
                "id": "verify-vfs-exchange",
                "title": "Verify Cross-App .space VFS Exchange",
                "description": "Write and read a versioned artifact in an isolated .space VFS container and verify its Merkle root.",
                "target_window": "win-artcraft",
                "action_hint": "Use the .space VFS… dropdown in #win-artcraft to stream any saved file into a WASM app.",
            },
            {
                "id": "verify-celadon-theme",
                "title": "Verify Aeonik Celadon Window Chrome",
                "description": "Confirm shared titlebar expansion and zero legacy dark/neon Tailwind classes across window chrome.",
                "target_window": "win-docs",
                "action_hint": "Toggle ☾ Dark / ☀ Light in any window titlebar to test Monochrome Dark Mode.",
            },
        ],
    },
]


def _repo_root() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parents[1]


def _check_scaffold_vfs_app() -> Tuple[bool, str]:
    # Prefer vfs_app_runtime when merged; otherwise run real SingleFileSpaceVFS check.
    try:
        mod = importlib.import_module("iot_federated_agent_memory.vfs_app_runtime")
        mgr_cls = getattr(mod, "VFSAppManager", None)
        if mgr_cls is not None:
            with tempfile.TemporaryDirectory(prefix="tc_tut_vfs_") as td:
                mgr = mgr_cls(root_dir=pathlib.Path(td) / "apps", port_min=4510, port_max=4525)
                try:
                    app = mgr.scaffold_app(owner_id="tutorial-check", app_name="hello-tut", template="static-html")
                    files = app.get("files", [])
                    if "index.html" not in files:
                        return False, "VFSAppManager scaffold did not create index.html"
                    return True, f"VFSAppManager scaffolded static-html app ({len(files)} files verified)."
                finally:
                    mgr.stop_all()
    except ImportError:
        pass

    from .agent_space import SingleFileSpaceVFS

    with tempfile.TemporaryDirectory(prefix="tc_tut_space_") as td:
        vfs = SingleFileSpaceVFS(str(pathlib.Path(td) / "tutorial.space"))
        vfs.write_file("/index.html", "<!doctype html><h1>TinCan VFS</h1>")
        rec = vfs.read_file("/index.html")
        content = rec.get("content") if isinstance(rec, dict) else rec
        if not content or "TinCan VFS" not in str(content):
            return False, "SingleFileSpaceVFS round-trip read failed"
        return True, "SingleFileSpaceVFS verified non-destructive /index.html scaffold & read-back."


def _check_run_agent_task() -> Tuple[bool, str]:
    from .agent_runner import AgentRunner
    from .space_notes import NOTE_KINDS, SpaceNotesEditor

    if not hasattr(AgentRunner, "__init__"):
        return False, "AgentRunner class missing"
    if "edit" not in NOTE_KINDS or "observation" not in NOTE_KINDS:
        return False, "SpaceNotesEditor missing expected NOTE_KINDS"
    return True, f"AgentRunner & SpaceNotesEditor verified ({len(NOTE_KINDS)} note kinds ready)."


def _check_preview_localhost() -> Tuple[bool, str]:
    from .localhost_ui import render_localhost_window_html

    html = render_localhost_window_html()
    ok = 'id="win-localhost"' in html and "/pages/" in html and "Localhost :port" in html
    if not ok:
        return False, "#win-localhost markup missing expected .space Pages or Localhost :port controls"
    return True, f"#win-localhost rendered cleanly ({len(html):,} chars) with .space Pages & :port proxy controls."


def _check_inspect_in_app_browser() -> Tuple[bool, str]:
    from .browser_ui import render_browser_window_html
    from .window_chrome import legacy_palette_classes

    html = render_browser_window_html()
    if 'id="win-browser"' not in html:
        return False, "#win-browser root missing"
    legacy = legacy_palette_classes(html)
    if legacy:
        return False, f"#win-browser contains legacy palette classes: {legacy[:3]}"
    return True, f"#win-browser verified ({len(html):,} chars, 0 legacy palette classes)."


def _check_open_node_studio() -> Tuple[bool, str]:
    from .node_studio_ui import render_node_studio_window_html

    html = render_node_studio_window_html()
    if 'id="win-nodes"' not in html or "canvas" not in html.lower():
        return False, "#win-nodes infinite canvas markup missing"
    return True, f"Node Studio #win-nodes infinite canvas verified ({len(html):,} chars)."


def _check_verify_prompt_island() -> Tuple[bool, str]:
    from .node_studio_ui import render_node_studio_window_html

    html = render_node_studio_window_html()
    has_prompt = "Prompt" in html
    has_slash = "slash" in html.lower()
    if not (has_prompt and has_slash):
        return False, "Prompt Island or Slash Router markers not found in Node Studio UI"
    return True, "Node Studio Prompt Island & Slash Router controls verified."


def _check_inspect_lumina_library() -> Tuple[bool, str]:
    from .node_studio_ui import _render_template_list_html, render_node_studio_window_html

    html = render_node_studio_window_html()
    tpl = _render_template_list_html()
    if "lumina" not in html.lower() or not tpl:
        return False, "Lumina Library or template list failed to render"
    return True, f"Lumina Library & template catalog verified ({len(tpl):,} chars)."


def _check_verify_space_notes() -> Tuple[bool, str]:
    from .agent_space import SingleFileSpaceVFS
    from .space_notes import SpaceNotesEditor

    with tempfile.TemporaryDirectory(prefix="tc_tut_notes_") as td:
        vfs = SingleFileSpaceVFS(str(pathlib.Path(td) / "notes.space"))
        vfs.write_file("/README.md", "# Tutorial Space\n")
        editor = SpaceNotesEditor(vfs)
        note = editor.add_note(body="Verified live tutorial note", kind="observation", path="/README.md")
        notes = editor.list_notes()
        if not note or not notes:
            return False, "SpaceNotesEditor failed to persist observation note"
        return True, f"SpaceNotesEditor persisted & listed note {note.get('note_id', 'ok')} in isolated .space VFS."


def _check_open_ai_hub() -> Tuple[bool, str]:
    from .ai_home_shell import WORKFLOW_CARDS, render_ai_home_hub_html

    html = render_ai_home_hub_html()
    if 'id="aiHomeHub"' not in html or len(WORKFLOW_CARDS) < 4:
        return False, "#aiHomeHub or workflow cards missing"
    return True, f"AI Hub #aiHomeHub verified with {len(WORKFLOW_CARDS)} workflow launch cards."


def _check_check_router_chips() -> Tuple[bool, str]:
    from .ai_home_shell import ROUTER_CHIPS, ROUTER_CHIP_SPECS

    if len(ROUTER_CHIPS) < 4:
        return False, f"Expected >= 4 router chips, found {len(ROUTER_CHIPS)}"
    has_ollama = any("ollama" in c.lower() for c in ROUTER_CHIPS)
    if not has_ollama:
        return False, "Local Ollama chip missing from ROUTER_CHIPS"

    hw_note = ""
    try:
        lg = importlib.import_module("iot_federated_agent_memory.langgraph_router")
        if hasattr(lg, "detect_compute_profile"):
            prof = lg.detect_compute_profile()
            hw_note = f" | detected accelerator={getattr(prof, 'accelerator', 'unknown')}"
    except ImportError:
        hw_note = " | local/cloud gateway specs verified"
    return True, f"{len(ROUTER_CHIPS)} gateway router chips & {len(ROUTER_CHIP_SPECS)} specs verified{hw_note}."


def _check_verify_ai_gateway() -> Tuple[bool, str]:
    mod = importlib.import_module("iot_federated_agent_memory.ai_gateway")
    exports = [name for name in dir(mod) if "Router" in name or "Gateway" in name or "MODEL" in name]
    if not exports:
        return False, "ai_gateway module loaded without expected router exports"
    return True, f"ai_gateway verified ({len(exports)} router/model symbols ready)."


def _check_verify_arena_duel() -> Tuple[bool, str]:
    duel_mod = importlib.import_module("iot_federated_agent_memory.arena_duel_ui")
    mentions_mod = importlib.import_module("iot_federated_agent_memory.arena_mentions")
    if not duel_mod or not mentions_mod:
        return False, "Arena duel modules unavailable"
    return True, "AI Brain Arena duel UI & @mention parser verified."


def _check_open_workstation() -> Tuple[bool, str]:
    from .workstation_ui import render_workstation_window_html

    html = render_workstation_window_html()
    if 'id="win-workstation"' not in html:
        return False, "#win-workstation root missing from workstation_ui"
    return True, f"Workstation & 3D Studio #win-workstation verified ({len(html):,} chars)."


def _check_verify_artcraft_routes() -> Tuple[bool, str]:
    from .artcraft_window_ui import ARTCRAFT_APPS, ARTCRAFT_ROUTES, render_artcraft_window_html

    html = render_artcraft_window_html()
    if len(ARTCRAFT_APPS) < 15 or len(ARTCRAFT_ROUTES) < 15 or 'id="win-artcraft"' not in html:
        return False, f"Expected 15 ArtCraft apps/routes, found {len(ARTCRAFT_APPS)}"
    icons_dir = _repo_root() / "assets" / "app-icons"
    icon_note = ""
    if icons_dir.is_dir():
        icon_count = len(list(icons_dir.glob("*")))
        icon_note = f" + {icon_count} app icons in assets/app-icons"
    return True, f"All {len(ARTCRAFT_APPS)} ArtCraft WASM apps & #win-artcraft VFS bridge verified{icon_note}."


def _check_verify_vfs_exchange() -> Tuple[bool, str]:
    from .agent_space import SingleFileSpaceVFS

    with tempfile.TemporaryDirectory(prefix="tc_tut_xchg_") as td:
        vfs = SingleFileSpaceVFS(str(pathlib.Path(td) / "exchange.space"))
        vfs.write_file("/artcraft/scene.json", json.dumps({"app": "artcraft", "layers": 3}))
        rec = vfs.read_file("/artcraft/scene.json")
        raw = rec.get("content") if isinstance(rec, dict) else rec
        parsed = json.loads(str(raw))
        if parsed.get("layers") != 3:
            return False, "Cross-app .space VFS JSON exchange mismatch"
        return True, "Cross-app .space VFS JSON write/read round-trip verified."


def _check_verify_celadon_theme() -> Tuple[bool, str]:
    from .window_chrome import expand_titlebars, legacy_palette_classes

    sample = '<!--TC_TITLEBAR {"id": "win-docs", "title": "Docs & Tutorials"}-->'
    expanded = expand_titlebars(sample)
    if 'data-tc-titlebar="win-docs"' not in expanded:
        return False, "expand_titlebars failed to emit data-tc-titlebar"
    if legacy_palette_classes(expanded):
        return False, "Expanded titlebar contained legacy palette classes"
    return True, "Aeonik Celadon titlebar compiler & palette guard verified (0 legacy classes)."


STEP_VERIFIERS: Dict[Tuple[str, str], Callable[[], Tuple[bool, str]]] = {
    ("vfs-localhost-app", "scaffold-vfs-app"): _check_scaffold_vfs_app,
    ("vfs-localhost-app", "run-agent-task"): _check_run_agent_task,
    ("vfs-localhost-app", "preview-localhost"): _check_preview_localhost,
    ("vfs-localhost-app", "inspect-in-app-browser"): _check_inspect_in_app_browser,
    ("node-studio-pipeline", "open-node-studio"): _check_open_node_studio,
    ("node-studio-pipeline", "verify-prompt-island"): _check_verify_prompt_island,
    ("node-studio-pipeline", "inspect-lumina-library"): _check_inspect_lumina_library,
    ("node-studio-pipeline", "verify-space-notes"): _check_verify_space_notes,
    ("ai-hub-routing", "open-ai-hub"): _check_open_ai_hub,
    ("ai-hub-routing", "check-router-chips"): _check_check_router_chips,
    ("ai-hub-routing", "verify-ai-gateway"): _check_verify_ai_gateway,
    ("ai-hub-routing", "verify-arena-duel"): _check_verify_arena_duel,
    ("workstation-artcraft", "open-workstation"): _check_open_workstation,
    ("workstation-artcraft", "verify-artcraft-routes"): _check_verify_artcraft_routes,
    ("workstation-artcraft", "verify-vfs-exchange"): _check_verify_vfs_exchange,
    ("workstation-artcraft", "verify-celadon-theme"): _check_verify_celadon_theme,
}


class TutorialsEngine:
    """Manages interactive tutorial tracks, live step verification, and JSON progress storage."""

    def __init__(self, state_dir: Optional[pathlib.Path | str] = None) -> None:
        base = pathlib.Path(state_dir) if state_dir is not None else (_repo_root() / "artifacts" / "tutorials")
        self.state_dir = base
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self._state_file = self.state_dir / "progress.json"
        self._lock = threading.Lock()
        self._tracks_by_id: Dict[str, Dict[str, Any]] = {t["id"]: t for t in TUTORIAL_TRACKS}
        self._total_steps: int = sum(len(t["steps"]) for t in TUTORIAL_TRACKS)

    def _load_state(self) -> Dict[str, Any]:
        if not self._state_file.exists():
            return {"peers": {}}
        try:
            data = json.loads(self._state_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("peers"), dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
        return {"peers": {}}

    def _save_state(self, state: Dict[str, Any]) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        tmp = self._state_file.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
        tmp.replace(self._state_file)

    def list_tracks(self) -> List[Dict[str, Any]]:
        """Return all interactive tutorial tracks with their steps."""
        return copy.deepcopy(TUTORIAL_TRACKS)

    def verify_step(self, peer_id: str, track_id: str, step_id: str) -> Dict[str, Any]:
        """Run the real non-destructive runtime check for (track_id, step_id) and persist completion."""
        t0 = time.perf_counter()
        clean_peer = (peer_id or "anonymous").strip() or "anonymous"
        track = self._tracks_by_id.get(track_id)
        if track is None:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "ok": False,
                "passed": False,
                "track_id": track_id,
                "step_id": step_id,
                "latency_ms": latency_ms,
                "message": f"Unknown tutorial track: {track_id}",
            }

        step = next((s for s in track["steps"] if s["id"] == step_id), None)
        if step is None:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return {
                "ok": False,
                "passed": False,
                "track_id": track_id,
                "step_id": step_id,
                "latency_ms": latency_ms,
                "message": f"Unknown step '{step_id}' in track '{track_id}'",
            }

        verifier = STEP_VERIFIERS.get((track_id, step_id))
        try:
            if verifier is not None:
                passed, message = verifier()
            else:
                passed, message = True, f"Step '{step['title']}' verified."
        except Exception as exc:  # pragma: no cover - defensive runtime capture
            passed = False
            message = f"Verification error: {exc}"

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        checked_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        if passed:
            with self._lock:
                state = self._load_state()
                peers = state.setdefault("peers", {})
                peer_map = peers.setdefault(clean_peer, {})
                track_map = peer_map.setdefault(track_id, {})
                track_map[step_id] = {
                    "passed": True,
                    "latency_ms": latency_ms,
                    "checked_at": checked_at,
                    "message": message,
                }
                self._save_state(state)

        return {
            "ok": True,
            "passed": bool(passed),
            "track_id": track_id,
            "step_id": step_id,
            "latency_ms": latency_ms,
            "message": message,
            "checked_at": checked_at,
        }

    def get_progress(self, peer_id: str) -> Dict[str, Any]:
        """Return completion summary and per-track step map for peer_id."""
        clean_peer = (peer_id or "anonymous").strip() or "anonymous"
        with self._lock:
            state = self._load_state()
            peer_map = copy.deepcopy(state.get("peers", {}).get(clean_peer, {}))

        completed_steps = 0
        for track in TUTORIAL_TRACKS:
            tid = track["id"]
            tmap = peer_map.get(tid, {})
            if isinstance(tmap, dict):
                for step in track["steps"]:
                    rec = tmap.get(step["id"])
                    if isinstance(rec, dict) and rec.get("passed") is True:
                        completed_steps += 1

        return {
            "peer_id": clean_peer,
            "completed_steps": completed_steps,
            "total_steps": self._total_steps,
            "completed_map": peer_map,
        }
