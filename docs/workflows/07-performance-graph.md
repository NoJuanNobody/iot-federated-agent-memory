# Performance Graph & CDP Audits

> Target Window: `win-perf`

**Performance Graph (`#win-perf`)** provides an authored, real-time telemetry DAG of TinCan Mesh OS — combining **Core Web Vitals**, **LangGraph router latency**, **budget anomaly detection**, and **Google Chrome DevTools Protocol (CDP) audits**.

## 1. Reading the Authored Performance Graph DAG

Open **Performance Graph** via `⌘K → Performance Graph` or `/perf`:

The DAG (`perf_graph_engine.py`) models the end-to-end latency path across TinCan's core subsystems:

- `zen-shell` → `cmdk-grid` (shell boot & launcher responsiveness)
- `vfs-store` → `vfs-localhost-proxy` → `in-app-browser` (app build, proxy, and preview pipeline)
- `node-studio` (infinite canvas & multimodal execution)
- `ai-hub-gateway` → `langgraph-router` (local Ollama vs. cloud OpenRouter dispatch and failover)

Each node displays live **p50 / p95 latency (ms)**, **FPS**, **JS heap usage (MB)**, and status (`healthy` vs. `anomaly` when a sample breaches its latency budget).

## 2. Core Web Vitals & Frame Telemetry

The top telemetry strip tracks live browser health metrics ingested via `ingest_vitals`:

- **LCP (Largest Contentful Paint)** — target `< 2500 ms` (TinCan Celadon shell targets `< 900 ms`).
- **CLS (Cumulative Layout Shift)** — target `0.00` (locked window geometry & font metrics).
- **INP (Interaction to Next Paint)** — target `< 50 ms` for snappy `⌘K` and canvas interactions.
- **TTFB, FPS, Heap MB & DOM Node Count** — catches memory leaks or runaway DOM growth across long multiplayer sessions.

## 3. LangGraph Router Latency & Failover Inspection

Every `ComputeRouterGraph.invoke()` call records its node-by-node execution trace into the Performance Graph:

- Compare **`local_ollama`** inference latency on Apple Silicon / local GPU against **`cloud_openrouter`** round-trip latency.
- Spot automatic failover spikes (`failed_over: true`) immediately in the anomaly drawer.
- Export a timestamped JSON trace (`export_trace()`) for offline regression comparisons.

## 4. Running Google CDP Performance Audits

You can run automated Chrome DevTools Protocol (CDP) audits against any live TinCan deployment or local server to verify Core Web Vitals and zero console/JS errors:

```bash
# Start TinCan locally and run a headless CDP / Playwright performance pass
pytest -v tests/test_perf_graph_and_langgraph.py

# Or export a live trace snapshot from the running server
curl -s http://127.0.0.1:8000/api/perf/snapshot | jq '.vitals, .anomalies'
```

Use the anomaly badges in `#win-perf` to pinpoint the exact subsystem node before optimizing CSS, WASM payloads, or model routing rules.
