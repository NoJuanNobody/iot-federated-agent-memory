"""Desktop window layout survives a fresh database open, the same way a redeploy does."""

from iot_federated_agent_memory.account_registry import PeerAccountRegistry
from iot_federated_agent_memory.desktop_state import normalize_desktop_state


def test_desktop_state_roundtrip_across_registry_reopen(tmp_path):
    db = tmp_path / "accounts.db"
    registry = PeerAccountRegistry(str(db))
    saved = registry.save_desktop_state(
        "peer-abc",
        "wide",
        {
            "layout": "free",
            "savedAt": 1700000000000,
            "windows": {
                "win-comms": {"open": True, "left": "48px", "top": "64px", "width": "900px", "height": "640px", "z": 50},
                "win-tv": {"open": False, "minimized": True},
                "win-not-real": {"open": True},
            },
            "instances": [
                {"base": "win-copilot", "opts": {"thread": "alpha"}, "left": "120px", "top": "80px"},
            ],
        },
    )
    assert "win-not-real" not in saved["windows"]
    assert saved["windows"]["win-comms"]["open"] is True
    assert saved["windows"]["win-tv"]["open"] is False
    assert saved["instances"][0]["base"] == "win-copilot"

    reopened = PeerAccountRegistry(str(db))
    loaded = reopened.get_desktop_state("peer-abc", "wide")
    assert loaded["windows"]["win-comms"]["left"] == "48px"
    assert loaded["windows"]["win-tv"]["minimized"] is True
    assert reopened.get_desktop_state("peer-abc", "narrow") is None


def test_normalize_drops_unsafe_geometry():
    state = normalize_desktop_state({
        "layout": "nope",
        "windows": {"win-board": {"open": True, "left": "javascript:alert(1)", "width": "12px"}},
    })
    assert state["layout"] == "free"
    assert state["windows"]["win-board"]["left"] == ""
    assert state["windows"]["win-board"]["width"] == "12px"


def test_mesh_ui_persists_desktop_across_reload():
    from pathlib import Path
    src = Path("iot_federated_agent_memory/mesh_os_ui.py").read_text(encoding="utf-8")
    assert "tincan_desktop_state_v1" in src
    assert "scheduleDesktopSave" in src
    assert "/api/desktop-state" in src
    assert "pagehide" in src
