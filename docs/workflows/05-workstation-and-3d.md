# Workstation, Ranger VFS & 3D Studio Bridge

> Target Window: `win-agentspace`

**Workstation (`#win-agentspace`)** is TinCan Mesh OS's full-stack developer and 3D creative command center — combining **User / Topic / Sandbox `.space` VFS containers**, the **Ranger file explorer**, **Terminal agent harnesses**, and the **3D Studio bridge**.

## 1. User, Topic & Sandbox `.space` VFS Scopes

Every workspace in TinCan is stored inside a portable, Merkle-verified single-file `.space` SQLite container (`agent_space.py`):

- **`user` scope:** Your personal persistent home container synced across sessions and deploys.
- **`topic` scope:** Shared team or project vaults where peers collaborate on notes, code, and media assets with CRDT conflict resolution.
- **`sandbox` / `project` scope:** Isolated scratchpads for running untrusted code, throwaway Space Notes experiments, or staging VFS web apps before publishing.

## 2. Ranger File Explorer & Inline Inspector

Inside **Workstation (`#win-agentspace`)**, the **Ranger explorer** gives you fast keyboard-driven navigation over your `.space` tree:

- Preview Markdown, JSON, Python/JS source, PNG/JPEG renders, and interactive `.glb` 3D models inline (`file_inspector.py`).
- Drag-and-drop local files from macOS/Linux/Windows directly into `.space`, or mirror folders via `drive_mirror.py`.
- Right-click or trigger one-click actions to open any file in **ArtCraft WASM**, **Localhost `.space Pages`**, or **Space Notes**.

## 3. Terminal Harnesses & PTY Sessions

Workstation embeds live PTY terminal sessions (`pty_sessions.py`) with model-picker integration (`harness_models.py`):

- Run coding agent harnesses (Claude Code, Gemini CLI, Codex, or local Ollama tool loops) scoped directly to your `.space` working directory.
- Inspect real-time stdout/stderr, switch models mid-session, and capture command outputs directly into Space Notes.

## 4. 3D Studio Bridge (Rodin 3D, World Labs Atlas & GLB Rigger)

Workstation connects directly to TinCan's 3D generation and rigging pipeline:

1. **Rodin 3D & World Labs Atlas:** Generate textured `.glb` meshes or Gaussian splat scenes (`.spz`) from text or reference images right from the Workstation gateway tabs.
2. **GLB Rigger (`glb_rigger.py`):** Auto-rig and inspect generated character meshes and drop interactive Three.js preview pages into `/models3d/` inside `.space`.
3. **Live Preview:** Open `/pages/<scope>/<owner>/models3d/<scene>.html` in `#win-localhost` or stage the asset inside **ArtCraft** / **CadCraft**.
