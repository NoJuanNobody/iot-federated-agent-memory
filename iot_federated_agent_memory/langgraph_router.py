"""TinCan Mesh OS — Hardware-Aware LangGraph Compute Router (Pillar 6).

Probes local host hardware (Apple Silicon, NVIDIA CUDA, CPU-only, RAM, local
Ollama models) with a fast stdlib-only probe and routes inference through a
4-node StateGraph (`detect_compute` -> `local_inference` | `cloud_inference` ->
automatic cloud failover on local exception -> `record_telemetry`).

Uses ``langgraph.graph.StateGraph`` when ``langgraph`` is installed, and falls
back to an identical 4-node stdlib state machine otherwise.
"""

from __future__ import annotations

import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional, TypedDict

try:
    from langgraph.graph import END as _LANGGRAPH_END
    from langgraph.graph import StateGraph as _LangGraphStateGraph

    _HAS_LANGGRAPH = True
except Exception:  # pragma: no cover - optional dependency
    _LangGraphStateGraph = None
    _LANGGRAPH_END = "__end__"
    _HAS_LANGGRAPH = False


@dataclass
class ComputeProfile:
    """Hardware & inference-backend capability snapshot for the current host."""

    accelerator: str  # "apple_silicon" | "nvidia_cuda" | "cpu_only"
    ram_gb: float
    local_ollama_up: bool
    available_local_models: List[str] = field(default_factory=list)
    cloud_available: bool = True
    preferred_backend: str = "cloud_openrouter"  # "local_ollama" | "local_mlx" | "cloud_openrouter"
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _detect_ram_gb(timeout: float) -> float:
    """Best-effort pure-stdlib host RAM probe in GiB."""
    try:
        if sys.platform == "darwin":
            res = subprocess.run(
                ["sysctl", "-n", "hw.memsize"],
                capture_output=True,
                text=True,
                timeout=max(0.1, timeout),
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip().isdigit():
                return round(int(res.stdout.strip()) / (1024 ** 3), 2)
        elif os.path.exists("/proc/meminfo"):
            with open("/proc/meminfo", "r", encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    if line.startswith("MemTotal:"):
                        parts = line.split()
                        if len(parts) >= 2 and parts[1].isdigit():
                            return round(int(parts[1]) / (1024 ** 2), 2)
    except Exception:
        pass
    return 0.0


def _detect_accelerator(timeout: float) -> str:
    """Detect Apple Silicon, NVIDIA CUDA, or CPU-only host."""
    machine = (platform.machine() or "").lower()
    if sys.platform == "darwin" and machine in ("arm64", "aarch64"):
        return "apple_silicon"

    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            res = subprocess.run(
                [nvidia_smi, "--query-gpu=name", "--format=csv,noheader"],
                capture_output=True,
                text=True,
                timeout=max(0.1, timeout),
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip():
                return "nvidia_cuda"
        except Exception:
            pass
    return "cpu_only"


def _probe_ollama(timeout: float) -> tuple[bool, List[str]]:
    """Fast HTTP probe against local Ollama ``/api/tags``."""
    host = (os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434").strip().rstrip("/")
    if not host.startswith(("http://", "https://")):
        host = f"http://{host}"
    url = f"{host}/api/tags"
    req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=max(0.05, timeout)) as resp:
            if getattr(resp, "status", 200) != 200:
                return False, []
            raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw) if raw else {}
            models_raw = data.get("models") if isinstance(data, dict) else []
            models = [
                str(item.get("name"))
                for item in (models_raw or [])
                if isinstance(item, dict) and item.get("name")
            ]
            return True, models
    except Exception:
        return False, []


def detect_compute_profile(probe_timeout: float = 0.2) -> ComputeProfile:
    """Fast, crash-proof pure-stdlib hardware and inference backend probe."""
    timeout = max(0.05, float(probe_timeout))
    accelerator = _detect_accelerator(timeout)
    ram_gb = _detect_ram_gb(timeout)
    local_ollama_up, local_models = _probe_ollama(timeout)
    mlx_available = (
        accelerator == "apple_silicon"
        and importlib.util.find_spec("mlx_lm") is not None
    )
    cloud_available = True

    if local_ollama_up and (local_models or accelerator != "cpu_only"):
        preferred_backend = "local_ollama"
        reason = (
            f"{accelerator} ({ram_gb:.1f} GB RAM) with reachable local Ollama "
            f"({len(local_models)} local model(s))"
        )
    elif mlx_available and ram_gb >= 16.0:
        preferred_backend = "local_mlx"
        reason = f"Apple Silicon ({ram_gb:.1f} GB RAM) with local mlx_lm runtime available"
    else:
        preferred_backend = "cloud_openrouter"
        if accelerator == "cpu_only":
            reason = f"CPU-only host ({ram_gb:.1f} GB RAM) without local Ollama; routing to cloud OpenRouter"
        else:
            reason = f"{accelerator} ({ram_gb:.1f} GB RAM) without reachable local Ollama; routing to cloud OpenRouter"

    return ComputeProfile(
        accelerator=accelerator,
        ram_gb=ram_gb,
        local_ollama_up=local_ollama_up,
        available_local_models=local_models,
        cloud_available=cloud_available,
        preferred_backend=preferred_backend,
        reason=reason,
    )


class _RouterState(TypedDict, total=False):
    prompt: str
    prefer_local: bool
    dry_run: bool
    model: Optional[str]
    profile: ComputeProfile
    backend: str
    failed_over: bool
    local_error: Optional[str]
    response: str
    trace: List[Dict[str, Any]]
    started_at: float


def _extract_response_text(result: Any) -> str:
    if isinstance(result, dict):
        for key in ("text", "response", "content", "output"):
            if key in result and result[key] is not None:
                return str(result[key])
        return json.dumps(result)
    return str(result)


def _default_local_invoke(prompt: str, model: Optional[str]) -> Dict[str, Any]:
    """Minimal stdlib Ollama generate call used only when no custom callable is injected."""
    host = (os.environ.get("OLLAMA_HOST") or "http://127.0.0.1:11434").strip().rstrip("/")
    if not host.startswith(("http://", "https://")):
        host = f"http://{host}"
    chosen_model = model or "qwen2.5-coder:7b"
    payload = json.dumps({"model": chosen_model, "prompt": prompt, "stream": False}).encode("utf-8")
    req = urllib.request.Request(
        f"{host}/api/generate",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=8.0) as resp:
        body = json.loads(resp.read().decode("utf-8", errors="replace"))
        return {"text": str(body.get("response", "")), "provider": "local_ollama"}


def _default_cloud_invoke(prompt: str, model: Optional[str]) -> Dict[str, Any]:
    """Safe default cloud handler when no OpenRouter callable is injected."""
    chosen_model = model or "openrouter/auto"
    return {
        "text": f"[cloud_openrouter:{chosen_model}] Routed response for: {prompt}",
        "provider": "cloud_openrouter",
    }


class ComputeRouterGraph:
    """Hardware-aware 4-node compute router with automatic local->cloud failover."""

    def __init__(
        self,
        perf_engine: Optional[Any] = None,
        probe_fn: Optional[Callable[[], ComputeProfile]] = None,
        local_invoke_fn: Optional[Callable[[str, Optional[str]], Any]] = None,
        cloud_invoke_fn: Optional[Callable[[str, Optional[str]], Any]] = None,
    ) -> None:
        self.perf_engine = perf_engine
        self.probe_fn = probe_fn or detect_compute_profile
        self.local_invoke_fn = local_invoke_fn or _default_local_invoke
        self.cloud_invoke_fn = cloud_invoke_fn or _default_cloud_invoke
        self.engine_name = "langgraph" if _HAS_LANGGRAPH else "stdlib-stategraph"
        self._compiled_graph = self._build_langgraph() if _HAS_LANGGRAPH else None

    def _node_detect_compute(self, state: _RouterState) -> _RouterState:
        t0 = time.perf_counter()
        profile = self.probe_fn()
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        trace = list(state.get("trace") or [])
        trace.append(
            {
                "node": "detect_compute",
                "latency_ms": dt_ms,
                "status": "ok",
                "preferred_backend": profile.preferred_backend,
            }
        )
        return {
            **state,
            "profile": profile,
            "trace": trace,
        }

    def _should_route_local(self, state: _RouterState) -> str:
        profile = state["profile"]
        prefer_local = bool(state.get("prefer_local", True))
        if (
            prefer_local
            and profile.preferred_backend in ("local_ollama", "local_mlx")
            and (profile.local_ollama_up or profile.preferred_backend == "local_mlx")
        ):
            return "local_inference"
        return "cloud_inference"

    def _node_local_inference(self, state: _RouterState) -> _RouterState:
        t0 = time.perf_counter()
        profile = state["profile"]
        prompt = state["prompt"]
        dry_run = bool(state.get("dry_run", False))
        chosen_model = state.get("model") or (
            profile.available_local_models[0] if profile.available_local_models else "local-default"
        )
        trace = list(state.get("trace") or [])

        try:
            if dry_run:
                text = f"[dry_run:{profile.preferred_backend}:{chosen_model}] {prompt}"
            else:
                res = self.local_invoke_fn(prompt, chosen_model)
                text = _extract_response_text(res)
            dt_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            trace.append(
                {
                    "node": "local_inference",
                    "latency_ms": dt_ms,
                    "status": "ok",
                    "backend": profile.preferred_backend,
                }
            )
            return {
                **state,
                "backend": profile.preferred_backend,
                "failed_over": False,
                "local_error": None,
                "response": text,
                "trace": trace,
            }
        except Exception as exc:
            dt_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            trace.append(
                {
                    "node": "local_inference",
                    "latency_ms": dt_ms,
                    "status": "error",
                    "error": str(exc),
                }
            )
            return {
                **state,
                "failed_over": True,
                "local_error": str(exc),
                "trace": trace,
            }

    def _after_local_inference(self, state: _RouterState) -> str:
        if state.get("failed_over"):
            return "cloud_inference"
        return "record_telemetry"

    def _node_cloud_inference(self, state: _RouterState) -> _RouterState:
        t0 = time.perf_counter()
        prompt = state["prompt"]
        dry_run = bool(state.get("dry_run", False))
        chosen_model = state.get("model") or "openrouter/auto"
        trace = list(state.get("trace") or [])

        if dry_run:
            text = f"[dry_run:cloud_openrouter:{chosen_model}] {prompt}"
        else:
            res = self.cloud_invoke_fn(prompt, chosen_model)
            text = _extract_response_text(res)
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        trace.append(
            {
                "node": "cloud_inference",
                "latency_ms": dt_ms,
                "status": "ok",
                "backend": "cloud_openrouter",
            }
        )
        return {
            **state,
            "backend": "cloud_openrouter",
            "response": text,
            "trace": trace,
        }

    def _node_record_telemetry(self, state: _RouterState) -> _RouterState:
        t0 = time.perf_counter()
        total_ms = round((t0 - float(state.get("started_at", t0))) * 1000.0, 3)
        if self.perf_engine is not None:
            try:
                self.perf_engine.ingest_metric(
                    node_id="langgraph-router",
                    latency_ms=total_ms,
                    meta={
                        "backend": state.get("backend"),
                        "failed_over": bool(state.get("failed_over", False)),
                        "engine": self.engine_name,
                    },
                )
            except Exception:
                pass
        dt_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        trace = list(state.get("trace") or [])
        trace.append(
            {
                "node": "record_telemetry",
                "latency_ms": dt_ms,
                "status": "ok",
            }
        )
        return {
            **state,
            "trace": trace,
        }

    def _build_langgraph(self) -> Any:
        builder = _LangGraphStateGraph(_RouterState)
        builder.add_node("detect_compute", self._node_detect_compute)
        builder.add_node("local_inference", self._node_local_inference)
        builder.add_node("cloud_inference", self._node_cloud_inference)
        builder.add_node("record_telemetry", self._node_record_telemetry)

        builder.set_entry_point("detect_compute")
        builder.add_conditional_edges(
            "detect_compute",
            self._should_route_local,
            {
                "local_inference": "local_inference",
                "cloud_inference": "cloud_inference",
            },
        )
        builder.add_conditional_edges(
            "local_inference",
            self._after_local_inference,
            {
                "cloud_inference": "cloud_inference",
                "record_telemetry": "record_telemetry",
            },
        )
        builder.add_edge("cloud_inference", "record_telemetry")
        builder.add_edge("record_telemetry", _LANGGRAPH_END)
        return builder.compile()

    def _run_stdlib(self, initial_state: _RouterState) -> _RouterState:
        state = self._node_detect_compute(initial_state)
        branch = self._should_route_local(state)
        if branch == "local_inference":
            state = self._node_local_inference(state)
            if self._after_local_inference(state) == "cloud_inference":
                state = self._node_cloud_inference(state)
        else:
            state = self._node_cloud_inference(state)
        state = self._node_record_telemetry(state)
        return state

    def invoke(
        self,
        prompt: str,
        prefer_local: bool = True,
        dry_run: bool = False,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute the 4-node hardware-aware routing graph and emit telemetry."""
        initial_state: _RouterState = {
            "prompt": str(prompt),
            "prefer_local": bool(prefer_local),
            "dry_run": bool(dry_run),
            "model": model,
            "backend": "cloud_openrouter",
            "failed_over": False,
            "local_error": None,
            "response": "",
            "trace": [],
            "started_at": time.perf_counter(),
        }

        if self._compiled_graph is not None:
            final_state = self._compiled_graph.invoke(initial_state)
        else:
            final_state = self._run_stdlib(initial_state)

        profile = final_state["profile"]
        return {
            "ok": True,
            "backend": final_state["backend"],
            "failed_over": bool(final_state.get("failed_over", False)),
            "response": str(final_state.get("response", "")),
            "profile": profile.to_dict(),
            "trace": list(final_state.get("trace") or []),
            "engine": self.engine_name,
        }


__all__ = [
    "ComputeProfile",
    "ComputeRouterGraph",
    "detect_compute_profile",
]
