"""Tests verifying all 15 ArtCraft WASM apps live in Search Tools & plain #win-artcraft (not locked in Workstation)."""

from __future__ import annotations

from iot_federated_agent_memory.artcraft_window_ui import ARTCRAFT_APPS, ARTCRAFT_ROUTES
from iot_federated_agent_memory.desktop_state import WINDOW_IDS
from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI
from server import SINGLE_WINDOW_ROUTES


def test_artcraft_removed_from_workstation_and_mounted_standalone() -> None:
    assert 'id="finderTabBtn-artcraft"' not in MESH_OS_HTML_UI
    assert 'id="finderTab-artcraft"' not in MESH_OS_HTML_UI
    assert 'id="win-artcraft"' in MESH_OS_HTML_UI
    assert 'id="artcraftWasmFrame"' in MESH_OS_HTML_UI
    assert "window.launchArtCraftWasmApp" in MESH_OS_HTML_UI
    assert "win-artcraft" in WINDOW_IDS


def test_all_15_artcraft_apps_searchable_and_routable() -> None:
    assert len(ARTCRAFT_APPS) == 15
    for app_id, display_name, _desc, _gate in ARTCRAFT_APPS:
        assert f"artcraftApp: '{app_id}'" in MESH_OS_HTML_UI
        assert f"name: '{display_name}'" in MESH_OS_HTML_UI
        assert f"cmd: '/{app_id}'" in MESH_OS_HTML_UI
        assert f"/{app_id}" in SINGLE_WINDOW_ROUTES
    for route in ARTCRAFT_ROUTES:
        assert route in SINGLE_WINDOW_ROUTES
