# Node Studio & Space Notes Workflow

> Target Window: `win-nodes`

**Node Studio (`#win-nodes`)** is TinCan Mesh OS's infinite-canvas creative and agentic pipeline studio, paired with **Space Notes (`space_notes.py`)** for structured, versioned note-taking and batch code/document edits inside `.space` VFS.

## 1. Infinite Canvas & Viewport Navigation

Open **Node Studio** via `⌘K → Node Studio` or `/nodes`:

- **Pan & Zoom:** Drag the canvas background or use trackpad pinch/scroll to navigate multi-branch creative graphs without hitting viewport walls.
- **Typed Modality Nodes:** Drop text, image, audio, 3D/GLB, code, and router nodes onto the canvas and wire outputs to downstream inputs.
- **Live Execution Status:** Each node tracks execution state, latency, model attribution, and cost preview inline.

## 2. Prompt Island & Slash Router

At the bottom of the Node Studio stage sits the **Prompt Island**:

1. Type a natural-language instruction or press **`/`** to open the **Slash Router popover** and target a specific modality or model provider.
2. Attach `.space` files, reference images, or upstream node outputs directly from the Prompt Island bar.
3. Submit to spawn a linked node chain or iterate on the currently selected node without leaving the canvas.

## 3. Lumina Library & Multi-Node Chaining

- **Lumina Library:** Open the Lumina asset & template drawer to drag curated node templates, prompt blueprints, and generated media assets straight onto the canvas.
- **Multi-Node Chaining:** Connect a prompt node → image/3D generator → post-processing or code-synthesis node. Downstream nodes automatically inherit upstream artifacts and re-run cleanly when you tweak an earlier parameter.
- **Floating Terminal:** Toggle the integrated floating terminal inside Node Studio when you want to run shell scripts or inspect `.space` outputs alongside your visual graph.

## 4. Space Notes (`space_notes.py`) — Notes → Apply Workflow

Rather than forcing a model to rewrite an entire workspace in a single fragile shot, **Space Notes** splits editing into two deterministic phases inside your `.space` SQLite container:

1. **Accumulate Notes (`observation`, `question`, `code`, `result`, `edit`):**
   - Jot observations, ask side questions answered by the model, attach code snippets, or run throwaway side experiments.
   - Each note records the file SHA / Merkle root it was written against so stale notes are automatically flagged before apply.
2. **Propose & Commit (`propose` → `commit`):**
   - Compile all `pending` notes into one structured JSON edit plan, preview the exact file diffs, and commit as a new `.space` version.
   - Every committed version preserves prior file contents for instant rollback and links back to the exact notes it consumed.
