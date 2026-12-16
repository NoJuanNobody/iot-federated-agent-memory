# VFS App Development & Managed Localhost

> Target Window: `win-localhost`

Build, edit, run, and preview full web applications directly inside TinCan's **Single-File `.space` VFS**, backed by the **Agent Runner**, a **managed `localhost:<port>` runtime**, and the **TinCan In-App Browser**.

## 1. Scaffolding an App in `.space` VFS

TinCan's VFS App Runtime (`vfs_app_runtime.py`) supports clean project templates including `static-html` and `python-http`:

1. Open **Workstation (`#win-agentspace`)** or invoke the VFS App API (`POST /api/vfs-apps/scaffold`).
2. Choose a template (`static-html` for zero-build HTML/CSS/JS or `python-http` for dynamic Python backends) and a safe app slug (path traversal is blocked by `VFSAppError`).
3. All files are persisted inside your `.space` workspace with Merkle-rooted versioning so edits are atomic and reversible.

## 2. Editing with the Agent Runner

Use **`AgentRunner`** (`agent_runner.py`) to delegate code edits, refactors, and test runs inside your VFS workspace:

- Queue scoped tasks against your active `user`, `topic`, or `project` `.space` container.
- Review proposed diffs or apply **Space Notes** (`space_notes.py`) batches as a single versioned commit.
- Every commit records the prior file contents so you can revert cleanly if a build breaks.

## 3. Standing Up a Managed `localhost:<port>` Server

When your app is ready to run:

1. Start the app via the VFS App Manager (`start_app`) or `POST /api/vfs-apps/start`.
2. TinCan allocates an isolated ephemeral port on `127.0.0.1:<port>`, launches the server subprocess, and enforces per-owner concurrency limits.
3. Inspect live stdout/stderr streams via `get_logs` and restart or stop the process cleanly at any time.
4. Access the running server through TinCan's same-origin reverse proxy at:
   - **`/localhost/<port>/`** for live dev servers (Vite `:5173`, Next `:3000`, Python HTTP `:8080`, or managed VFS ports).
   - **`/pages/<scope>/<owner_id>/`** for GitHub-Pages-style static hosting straight out of `.space` VFS.

## 4. Previewing in TinCan Localhost & In-App Browser

- **Localhost Window (`#win-localhost`):** Switch between **`.space Pages (gh-pages)`** and **`Localhost :port`**, toggle **Auto-reload on build** (watches Merkle root changes), or click **Live Tab ↗** to open in a full browser tab.
- **TinCan In-App Browser (`#win-browser`):** Open any `localhost:<port>` or external URL inside the Playwright-backed interactive browser to click semantic `@eN` DOM elements, extract clean Reader Markdown, or save screenshots directly back into `.space`.
