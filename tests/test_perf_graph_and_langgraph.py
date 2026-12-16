"""Exhaustive tests for Pillars 5 & 6: Authored Performance Graph & Hardware-Aware LangGraph Compute Router."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import urllib.request

from iot_federated_agent_memory.langgraph_router import (
    ComputeProfile,
    ComputeRouterGraph,
    detect_compute_profile,
)
from iot_federated_agent_memory.mesh_os_ui import MESH_OS_HTML_UI
from iot_federated_agent_memory.perf_graph_engine import (
    PERF_GRAPH_NODES,
    PerfGraphEngine,
)
from iot_federated_agent_memory.perf_graph_ui import render_perf_graph_window_html
from iot_federated_agent_memory.window_chrome import (
    apply_window_chrome,
    expand_titlebars,
    legacy_palette_classes,
)


def test_perf_graph_engine_dag_ingest_percentiles_and_anomaly_flagging():
    engine = PerfGraphEngine(window_seconds=60)
    snap0 = engine.snapshot()
    node_ids = {n["id"] for n in snap0["nodes"]}
    for req in ("zen-shell", "cmdk-grid", "vfs-store", "vfs-localhost-proxy", "in-app-browser", "node-studio", "ai-hub-gateway", "langgraph-router"):
        assert req in node_ids, f"Missing Perf Graph DAG node: {req}"
    assert len(snap0["edges"]) >= 6

    # Ingest healthy samples + one budget-breaching spike
    for ms in (8.0, 10.0, 12.0, 11.0):
        engine.ingest_metric(node_id="cmdk-grid", latency_ms=ms, fps=60.0, heap_mb=36.0)
    engine.ingest_metric(node_id="ai-hub-gateway", latency_ms=340.0, fps=58.0, heap_mb=44.0)
    engine.ingest_vitals(lcp_ms=780.0, cls=0.0, inp_ms=16.0, ttfb_ms=14.0, fps=60.0, heap_mb=38.4, dom_nodes=420)

    snap = engine.snapshot()
    assert snap["vitals"]["fps"] == 60.0
    assert snap["vitals"]["lcp_ms"] == 780.0
    by_id = {n["id"]: n for n in snap["nodes"]}
    assert by_id["cmdk-grid"]["status"] == "healthy"
    assert by_id["ai-hub-gateway"]["status"] == "anomaly"
    assert by_id["ai-hub-gateway"]["p95_ms"] >= 340.0
    assert len(snap["anomalies"]) >= 1

    trace = engine.export_trace()
    assert "generated_at" in trace and "nodes" in trace and "series" in trace


def test_perf_graph_ui_celadon_and_js_syntax():
    html = render_perf_graph_window_html()
    assert 'id="win-perf"' in html
    assert legacy_palette_classes(html) == []
    expanded = expand_titlebars(html)
    assert 'data-tc-titlebar="win-perf"' in expanded
    chromed = apply_window_chrome(f"<!doctype html><html><head></head><body>{html}</body></html>")
    assert legacy_palette_classes(chromed.split("<body>", 1)[1]) == []
    assert 'id="win-perf"' in MESH_OS_HTML_UI

    m = re.search(r'<script\s+id="perfGraphUiScript"[^>]*>(.*?)</script>', html, flags=re.DOTALL)
    assert m, "Missing perfGraphUiScript"
    node = shutil.which("node")
    if node:
        chk = subprocess.run([node, "--check", "-"], input=m.group(1), text=True, capture_output=True, check=False)
        assert chk.returncode == 0, f"perfGraphUiScript JS syntax error:\n{chk.stderr}"


def test_langgraph_router_hardware_matrix_and_local_to_cloud_failover():
    perf = PerfGraphEngine()

    # 1. Apple Silicon + Ollama reachable -> routes local_ollama
    apple_local = ComputeProfile(
        accelerator="apple_silicon",
        ram_gb=32.0,
        local_ollama_up=True,
        available_local_models=["qwen2.5-coder:7b"],
        cloud_available=True,
        preferred_backend="local_ollama",
        reason="Apple Silicon unified memory with reachable local Ollama",
    )
    graph = ComputeRouterGraph(
        perf_engine=perf,
        probe_fn=lambda: apple_local,
        local_invoke_fn=lambda prompt, model: {"text": f"LOCAL({model}): {prompt}", "provider": "local_ollama"},
        cloud_invoke_fn=lambda prompt, model: {"text": f"CLOUD({model}): {prompt}", "provider": "cloud_openrouter"},
    )
    out = graph.invoke(prompt="Hello TinCan", prefer_local=True)
    assert out["backend"] == "local_ollama"
    assert out["failed_over"] is False
    assert "LOCAL(" in out["response"]
    assert "detect_compute" in [step["node"] for step in out["trace"]]

    # 2. Local model throws error -> automatic failover to cloud_openrouter!
    def _boom(prompt, model):
        raise RuntimeError("Ollama connection reset")

    graph_failover = ComputeRouterGraph(
        perf_engine=perf,
        probe_fn=lambda: apple_local,
        local_invoke_fn=_boom,
        cloud_invoke_fn=lambda prompt, model: {"text": f"CLOUD_RECOVERY: {prompt}", "provider": "cloud_openrouter"},
    )
    out2 = graph_failover.invoke(prompt="Build app", prefer_local=True)
    assert out2["backend"] == "cloud_openrouter"
    assert out2["failed_over"] is True
    assert "CLOUD_RECOVERY" in out2["response"]

    # 3. CPU-only cloud container (no GPU, no Ollama) -> routes directly to cloud_openrouter
    cloud_only = ComputeProfile(
        accelerator="cpu_only",
        ram_gb=4.0,
        local_ollama_up=False,
        available_local_models=[],
        cloud_available=True,
        preferred_backend="cloud_openrouter",
        reason="No local GPU or Ollama detected; using cloud OpenRouter",
    )
    graph_cloud = ComputeRouterGraph(
        perf_engine=perf,
        probe_fn=lambda: cloud_only,
        cloud_invoke_fn=lambda prompt, model: {"text": f"CLOUD_DIRECT: {prompt}", "provider": "cloud_openrouter"},
    )
    out3 = graph_cloud.invoke(prompt="Summarize docs", prefer_local=True)
    assert out3["backend"] == "cloud_openrouter"
    assert out3["failed_over"] is False
    assert "CLOUD_DIRECT" in out3["response"]

    # Telemetry was emitted into PerfGraphEngine
    snap = perf.snapshot()
    by_id = {n["id"]: n for n in snap["nodes"]}
    assert by_id["langgraph-router"]["samples"] >= 3


def test_real_detect_compute_profile_fast_and_well_formed():
    prof = detect_compute_profile(probe_timeout=0.15)
    assert prof.accelerator in ("apple_silicon", "nvidia_cuda", "cpu_only")
    assert prof.preferred_backend in ("local_ollama", "local_mlx", "cloud_openrouter")
    assert prof.ram_gb >= 0


def test_http_perf_and_compute_endpoints():
    import test_adversarial_ui_usability as ux_mod

    with ux_mod._live_server() as (host, port):
        base = f"http://{host}:{port}"
        with urllib.request.urlopen(f"{base}/perf", timeout=8) as resp:
            assert resp.status == 200
            assert 'id="win-perf"' in resp.read().decode("utf-8")

        with urllib.request.urlopen(f"{base}/api/perf/snapshot", timeout=8) as resp:
            assert resp.status == 200
            snap = json.loads(resp.read().decode("utf-8"))
            assert len(snap["nodes"]) >= 8

        req = urllib.request.Request(
            f"{base}/api/perf/ingest",
            data=json.dumps({"node_id": "zen-shell", "latency_ms": 5.5, "fps": 60.0}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            assert resp.status == 200
            assert json.loads(resp.read().decode("utf-8"))["ok"] is True

        with urllib.request.urlopen(f"{base}/api/compute/profile", timeout=8) as resp:
            assert resp.status == 200
            prof = json.loads(resp.read().decode("utf-8"))
            assert "accelerator" in prof and "preferred_backend" in prof

        req2 = urllib.request.Request(
            f"{base}/api/compute/route",
            data=json.dumps({"prompt": "ping", "dry_run": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req2, timeout=8) as resp:
            assert resp.status == 200
            routed = json.loads(resp.read().decode("utf-8"))
            assert routed["ok"] is True and "trace" in routed
