"""TinCan Mesh OS — Authored Performance Graph Telemetry Engine (Pillar 5).

Provides a thread-safe rolling 60-second time-series store and architectural
System Performance DAG across core TinCan subsystems, with P50/P95 percentile
computation, budget-based anomaly detection, global Web Vitals tracking, and
JSON trace export.
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional, Tuple

PERF_GRAPH_NODES: List[Dict[str, Any]] = [
    {
        "id": "zen-shell",
        "label": "Zen Shell",
        "layer": "ui",
        "budget_ms": 16.7,
    },
    {
        "id": "cmdk-grid",
        "label": "Cmd+K Grid",
        "layer": "ui",
        "budget_ms": 30.0,
    },
    {
        "id": "vfs-store",
        "label": "VFS Store",
        "layer": "storage",
        "budget_ms": 25.0,
    },
    {
        "id": "vfs-localhost-proxy",
        "label": "VFS / Localhost Proxy",
        "layer": "runtime",
        "budget_ms": 45.0,
    },
    {
        "id": "in-app-browser",
        "label": "In-App Browser",
        "layer": "runtime",
        "budget_ms": 60.0,
    },
    {
        "id": "node-studio",
        "label": "Node Studio",
        "layer": "studio",
        "budget_ms": 40.0,
    },
    {
        "id": "ai-hub-gateway",
        "label": "AI Hub Gateway",
        "layer": "ai",
        "budget_ms": 200.0,
    },
    {
        "id": "langgraph-router",
        "label": "LangGraph Router",
        "layer": "ai",
        "budget_ms": 250.0,
    },
]

PERF_GRAPH_EDGES: List[Dict[str, str]] = [
    {"source": "zen-shell", "target": "cmdk-grid", "label": "command-dispatch"},
    {"source": "zen-shell", "target": "in-app-browser", "label": "viewport-mount"},
    {"source": "zen-shell", "target": "node-studio", "label": "canvas-mount"},
    {"source": "cmdk-grid", "target": "vfs-store", "label": "space-query"},
    {"source": "vfs-store", "target": "vfs-localhost-proxy", "label": "static-serve"},
    {"source": "vfs-localhost-proxy", "target": "in-app-browser", "label": "same-origin-frame"},
    {"source": "node-studio", "target": "ai-hub-gateway", "label": "agent-invoke"},
    {"source": "ai-hub-gateway", "target": "langgraph-router", "label": "compute-route"},
    {"source": "langgraph-router", "target": "vfs-store", "label": "trace-persist"},
]


def _percentile(sorted_vals: List[float], pct: float) -> float:
    """Nearest-rank percentile over an already-sorted non-empty list."""
    if not sorted_vals:
        return 0.0
    n = len(sorted_vals)
    idx = min(n - 1, max(0, math.ceil((pct / 100.0) * n) - 1))
    return round(float(sorted_vals[idx]), 3)


class PerfGraphEngine:
    """Thread-safe rolling telemetry store for the TinCan Performance Graph DAG."""

    def __init__(self, window_seconds: float = 60.0, max_series_points: int = 600) -> None:
        self.window_seconds = max(1.0, float(window_seconds))
        self.max_series_points = max(60, int(max_series_points))
        self._lock = threading.RLock()
        self._node_specs: Dict[str, Dict[str, Any]] = {
            node["id"]: dict(node) for node in PERF_GRAPH_NODES
        }
        self._node_order: List[str] = [node["id"] for node in PERF_GRAPH_NODES]
        self._samples: Dict[str, Deque[Tuple[float, float, Dict[str, Any]]]] = {
            node_id: deque() for node_id in self._node_order
        }
        self._series: Deque[Dict[str, Any]] = deque(maxlen=self.max_series_points)
        self._vitals: Dict[str, Any] = {
            "fps": None,
            "lcp_ms": None,
            "cls": None,
            "inp_ms": None,
            "ttfb_ms": None,
            "heap_mb": None,
            "dom_nodes": None,
            "relay_rtt_ms": None,
        }

    def _prune_locked(self, now: float) -> None:
        cutoff = now - self.window_seconds
        for dq in self._samples.values():
            while dq and dq[0][0] < cutoff:
                dq.popleft()
        while self._series and self._series[0]["ts"] < cutoff:
            self._series.popleft()

    def _ensure_node_locked(self, node_id: str) -> None:
        if node_id not in self._node_specs:
            self._node_specs[node_id] = {
                "id": node_id,
                "label": node_id.replace("-", " ").title(),
                "layer": "custom",
                "budget_ms": 100.0,
            }
            self._node_order.append(node_id)
            self._samples[node_id] = deque()

    def ingest_metric(
        self,
        node_id: str,
        latency_ms: float,
        fps: Optional[float] = None,
        heap_mb: Optional[float] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Record a single latency sample for ``node_id`` inside the rolling window."""
        now = time.time()
        clean_id = str(node_id).strip() or "zen-shell"
        lat = max(0.0, float(latency_ms))
        payload_meta = dict(meta) if isinstance(meta, dict) else {}

        with self._lock:
            self._ensure_node_locked(clean_id)
            self._samples[clean_id].append((now, lat, payload_meta))
            if fps is not None:
                self._vitals["fps"] = round(float(fps), 2)
            if heap_mb is not None:
                self._vitals["heap_mb"] = round(float(heap_mb), 2)
            point: Dict[str, Any] = {
                "ts": round(now, 3),
                "node_id": clean_id,
                "latency_ms": round(lat, 3),
            }
            if fps is not None:
                point["fps"] = round(float(fps), 2)
            if heap_mb is not None:
                point["heap_mb"] = round(float(heap_mb), 2)
            self._series.append(point)
            self._prune_locked(now)

        return {
            "ok": True,
            "node_id": clean_id,
            "latency_ms": round(lat, 3),
            "ts": round(now, 3),
        }

    def ingest_vitals(
        self,
        lcp_ms: Optional[float] = None,
        cls: Optional[float] = None,
        inp_ms: Optional[float] = None,
        ttfb_ms: Optional[float] = None,
        fps: Optional[float] = None,
        heap_mb: Optional[float] = None,
        dom_nodes: Optional[int] = None,
        relay_rtt_ms: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Update global Web Vitals metrics."""
        with self._lock:
            if lcp_ms is not None:
                self._vitals["lcp_ms"] = round(float(lcp_ms), 2)
            if cls is not None:
                self._vitals["cls"] = round(float(cls), 4)
            if inp_ms is not None:
                self._vitals["inp_ms"] = round(float(inp_ms), 2)
            if ttfb_ms is not None:
                self._vitals["ttfb_ms"] = round(float(ttfb_ms), 2)
            if fps is not None:
                self._vitals["fps"] = round(float(fps), 2)
            if heap_mb is not None:
                self._vitals["heap_mb"] = round(float(heap_mb), 2)
            if dom_nodes is not None:
                self._vitals["dom_nodes"] = int(dom_nodes)
            if relay_rtt_ms is not None:
                self._vitals["relay_rtt_ms"] = round(float(relay_rtt_ms), 2)
            return dict(self._vitals)

    def snapshot(self) -> Dict[str, Any]:
        """Return a consistent point-in-time snapshot of the Performance Graph."""
        now = time.time()
        generated_at = datetime.now(timezone.utc).isoformat()

        with self._lock:
            self._prune_locked(now)
            nodes_out: List[Dict[str, Any]] = []
            anomalies: List[Dict[str, Any]] = []
            node_lookup: Dict[str, Dict[str, Any]] = {}

            for node_id in self._node_order:
                spec = self._node_specs[node_id]
                budget_ms = float(spec["budget_ms"])
                dq = self._samples[node_id]
                raw_vals = [entry[1] for entry in dq]
                count = len(raw_vals)
                if count:
                    sorted_vals = sorted(raw_vals)
                    p50_ms = _percentile(sorted_vals, 50.0)
                    p95_ms = _percentile(sorted_vals, 95.0)
                    last_ms = round(float(raw_vals[-1]), 3)
                    sparkline = [round(float(v), 2) for v in raw_vals[-24:]]
                    is_anomaly = (p95_ms > budget_ms) or (last_ms > budget_ms)
                else:
                    p50_ms = 0.0
                    p95_ms = 0.0
                    last_ms = 0.0
                    sparkline = []
                    is_anomaly = False

                status = "anomaly" if is_anomaly else "healthy"
                node_summary = {
                    "id": node_id,
                    "label": spec["label"],
                    "layer": spec["layer"],
                    "budget_ms": budget_ms,
                    "samples": count,
                    "p50_ms": p50_ms,
                    "p95_ms": p95_ms,
                    "last_ms": last_ms,
                    "status": status,
                    "sparkline": sparkline,
                }
                nodes_out.append(node_summary)
                node_lookup[node_id] = node_summary

                if is_anomaly:
                    anomalies.append(
                        {
                            "node_id": node_id,
                            "label": spec["label"],
                            "layer": spec["layer"],
                            "budget_ms": budget_ms,
                            "p95_ms": p95_ms,
                            "last_ms": last_ms,
                            "over_budget_ms": round(max(p95_ms, last_ms) - budget_ms, 3),
                        }
                    )

            edges_out: List[Dict[str, Any]] = []
            for edge in PERF_GRAPH_EDGES:
                src = node_lookup.get(edge["source"])
                dst = node_lookup.get(edge["target"])
                edge_latency = dst["last_ms"] if (dst and dst["samples"] > 0) else 0.0
                edge_status = (
                    "anomaly"
                    if (
                        (src and src["status"] == "anomaly")
                        or (dst and dst["status"] == "anomaly")
                    )
                    else "healthy"
                )
                edges_out.append(
                    {
                        "source": edge["source"],
                        "target": edge["target"],
                        "label": edge["label"],
                        "latency_ms": edge_latency,
                        "status": edge_status,
                    }
                )

            series_out = list(self._series)[-240:]
            vitals_out = dict(self._vitals)

        return {
            "generated_at": generated_at,
            "window_seconds": self.window_seconds,
            "vitals": vitals_out,
            "nodes": nodes_out,
            "edges": edges_out,
            "anomalies": anomalies,
            "series": series_out,
        }

    def export_trace(self) -> Dict[str, Any]:
        """Export a full JSON-serializable performance trace bundle."""
        snap = self.snapshot()
        return {
            "schema": "tincan.perf.trace.v1",
            "generated_at": snap["generated_at"],
            "window_seconds": snap["window_seconds"],
            "vitals": snap["vitals"],
            "nodes": snap["nodes"],
            "edges": snap["edges"],
            "series": snap["series"],
            "anomalies": snap["anomalies"],
        }


__all__ = [
    "PERF_GRAPH_NODES",
    "PERF_GRAPH_EDGES",
    "PerfGraphEngine",
]
