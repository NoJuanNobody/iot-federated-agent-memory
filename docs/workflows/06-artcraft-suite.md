# ArtCraft Creative Suite (15 WASM Apps)

> Target Window: `win-artcraft`

TinCan Mesh OS ships with first-class integration for all **15 ArtCraft WASM creative applications**, launching edge-to-edge inside **`#win-artcraft`** at `/wasm/<app>/index.html?host=parent` and wired directly to your `.space` VFS.

## 1. All 15 ArtCraft WASM Applications

Every app is searchable from **`⌘K`** and directly addressable via its own route:

| App | Route | Creative Domain |
| :--- | :--- | :--- |
| **ArtCraft** | `/artcraft` | 2D/3D multi-layer studio & Gaussian splat staging |
| **CadCraft** | `/cadcraft` | 3D CAD drafting, DXF/DWG & NURBS modeling |
| **DeckCraft** | `/deckcraft` | Presentation & slide deck studio |
| **DesignCraft** | `/designcraft` | Page layout, print & editorial design |
| **EffectCraft** | `/effectcraft` | Motion graphics, compositing & visual effects |
| **FigCraft** | `/figcraft` | UI/UX interface design & interactive prototyping |
| **FilmCraft** | `/filmcraft` | Nonlinear video editing & timeline studio |
| **GridCraft** | `/gridcraft` | Spreadsheets, formulas & data tables |
| **LightCraft** | `/lightcraft` | RAW photo cataloging & color grading |
| **PdfCraft** | `/pdfcraft` | PDF viewer, annotation, forms & redaction |
| **PhotoCraft** | `/photocraft` | Raster photo editing, layers & retouching |
| **ScriptCraft** | `/scriptcraft` | Screenplay & Fountain script editor |
| **SoundCraft** | `/soundcraft` | Digital audio workstation, stems & mixing |
| **VectorCraft** | `/vectorcraft` | Vector illustration, paths & SVG design |
| **WordCraft** | `/wordcraft` | Rich document & word processor |

## 2. Launching Apps & Opening `.space` VFS Files

1. Open any ArtCraft app via **`⌘K`** (using its ArtCraft logo tile) or navigate to `/<app>` (e.g. `/figcraft`, `/soundcraft`).
2. Use the **`.space VFS…` dropdown** (`#artcraftVfsSelect`) in the `#win-artcraft` titlebar to stream any file from your active `user`, `topic`, or `project` `.space` container directly into the WASM app via `postMessage(<app>:open)`.
3. Click **Reload** to reset the WASM runtime or **Open ↗** to pop the app into a dedicated full-screen browser tab.

## 3. Exchanging Files Across Apps

Because all 15 apps share the same `.space` VFS container:

- Draft a screenplay in **ScriptCraft**, export assets from **VectorCraft** or **PhotoCraft**, lay out pages in **DesignCraft**, compose motion titles in **EffectCraft**, mix stems in **SoundCraft**, and assemble the final cut in **FilmCraft** — all referencing the same versioned `.space` paths without manual downloads or uploads.
