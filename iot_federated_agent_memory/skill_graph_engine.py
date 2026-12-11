"""TinCan Skill Graph Loop (SGL) Engine (`tincan.sgl/v1`).

Implements:
- `tincan.sgl/v1` schema validation & Declarative Edge IR normalization (`F6`)
- Content-addressed SHA-256 Merkle planner & blast-radius gating (`F7`)
- Bounded cyclic `verify -> repair -> skill` runner, termination guards,
  and HITL pause/resume checkpoints via `tincan_actions` (`F8`)
- Live AI gateway executor bridge via `DynamicAIGatewayRouter` &
  `ai_gateway_telemetry` (`F9`)
"""

from __future__ import annotations

import copy
import hashlib
import inspect
import json
import os
import re
import time
import urllib.error
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import tincan_actions
from .ai_gateway import DynamicAIGatewayRouter
from .ai_gateway_telemetry import _CREDITS_PER_USD, estimate_preflight

SCHEMA_VERSION = "tincan.sgl/v1"
RUN_CHECKPOINT_SCHEMA = "tincan.sgl.run/v1"

NODE_KINDS = ("authored", "skill", "verify", "repair", "hitl_gate", "fan_in")
_NODE_KIND_SET = frozenset(NODE_KINDS)
_CACHEABLE_KINDS = frozenset({"skill", "verify", "fan_in"})
_COMPUTATIONAL_KINDS = frozenset({"skill", "verify", "repair", "fan_in"})
_FORWARD_COMPUTATIONAL_KINDS = frozenset({"skill", "verify", "fan_in"})

EDGE_KINDS = ("data", "cache", "repair", "hitl", "portal")
_EDGE_KIND_SET = frozenset(EDGE_KINDS)
ROUTING_MODES = ("smoothstep", "bezier", "portal")
_ROUTING_MODE_SET = frozenset(ROUTING_MODES)

_NON_SIGNATURE_NODE_KEYS = frozenset({"position", "ui", "meta", "x", "y"})


DEFAULT_SGL_GRAPH: Dict[str, Any] = {
    "schema": SCHEMA_VERSION,
    "graph_id": "loop:talk-feature-ship",
    "name": "Talk Feature Ship Loop",
    "blast_threshold": 3,
    "max_budget_tincan": 25.0,
    "nodes": [
        {
            "id": "spec",
            "kind": "authored",
            "label": "Feature Spec",
            "source": ".space/docs/feature_spec.md",
            "content": "TinCan Talk feature specification and Aeonik design brief.",
            "position": {"x": 48, "y": 120},
        },
        {
            "id": "design",
            "kind": "skill",
            "label": "Aeonik Mockup",
            "skill_ref": "skills/figcraft-aeonik@sha256:9f2c",
            "trust_policy": "tofu_or_verified",
            "model": "gemini-brain",
            "inputs": ["spec"],
            "outputs": [".space/artifacts/mockup.png"],
            "position": {"x": 336, "y": 120},
        },
        {
            "id": "lint_design",
            "kind": "verify",
            "label": "Lint Design",
            "inputs": ["design"],
            "predicates": [
                "no_text_overlap",
                "aeonik_tokens_only",
                "zero_tofu_glyphs",
            ],
            "on_fail": {"target": "repair_design", "max_iters": 3},
            "position": {"x": 624, "y": 120},
        },
        {
            "id": "repair_design",
            "kind": "repair",
            "label": "Repair Design",
            "skill_ref": "skills/figcraft-repair@sha256:3a1e",
            "trust_policy": "tofu_or_verified",
            "model": "gemini-brain",
            "inputs": ["design", "lint_design"],
            "loops_to": "design",
            "position": {"x": 624, "y": 312},
        },
        {
            "id": "human_signoff",
            "kind": "hitl_gate",
            "label": "Human Signoff",
            "inputs": ["lint_design"],
            "channel": "#architecture",
            "prompt": "Approve Aeonik mockup before code generation?",
            "position": {"x": 912, "y": 120},
        },
        {
            "id": "implement",
            "kind": "skill",
            "label": "Implement Feature",
            "skill_ref": "skills/tincan-coder@sha256:7d4b",
            "trust_policy": "tofu_or_verified",
            "model": "claude-brain",
            "inputs": ["spec", "human_signoff"],
            "position": {"x": 1200, "y": 120},
        },
    ],
    "edges": [
        {
            "id": "e_spec_design",
            "from": {"node": "spec", "port": "out"},
            "to": {"node": "design", "port": "in"},
            "kind": "data",
            "routing": {
                "mode": "smoothstep",
                "radius": 12,
                "corridor": "main",
                "lane": 0,
                "waypoints": [],
            },
            "program": {
                "condition": None,
                "transform": None,
                "on_traverse": None,
            },
            "label": None,
        },
        {
            "id": "e_design_lint",
            "from": {"node": "design", "port": "out"},
            "to": {"node": "lint_design", "port": "in"},
            "kind": "data",
            "routing": {
                "mode": "smoothstep",
                "radius": 12,
                "corridor": "main",
                "lane": 0,
                "waypoints": [],
            },
            "program": {
                "condition": None,
                "transform": None,
                "on_traverse": None,
            },
            "label": None,
        },
        {
            "id": "e_lint_repair",
            "from": {"node": "lint_design", "port": "on_fail"},
            "to": {"node": "repair_design", "port": "in"},
            "kind": "repair",
            "routing": {
                "mode": "smoothstep",
                "radius": 12,
                "corridor": "bottom",
                "lane": 0,
                "waypoints": [],
            },
            "program": {
                "condition": "verify.status == 'FAIL' && iter < 3",
                "transform": "pick(diagnostics, ['rule', 'node_id', 'fix_hint'])",
                "on_traverse": "increment_iter",
            },
            "label": "on_fail · {{iter}}/{{max_iters}}",
        },
        {
            "id": "e_repair_design",
            "from": {"node": "repair_design", "port": "patch"},
            "to": {"node": "design", "port": "patch"},
            "kind": "repair",
            "routing": {
                "mode": "smoothstep",
                "radius": 12,
                "corridor": "bottom",
                "lane": 1,
                "waypoints": [],
            },
            "program": {
                "condition": None,
                "transform": "patch",
                "on_traverse": "requeue_skill",
            },
            "label": "repair -> skill",
        },
        {
            "id": "e_lint_hitl",
            "from": {"node": "lint_design", "port": "pass"},
            "to": {"node": "human_signoff", "port": "in"},
            "kind": "hitl",
            "routing": {
                "mode": "smoothstep",
                "radius": 12,
                "corridor": "main",
                "lane": 0,
                "waypoints": [],
            },
            "program": {
                "condition": "verify.status == 'PASS'",
                "transform": None,
                "on_traverse": None,
            },
            "label": "PASS -> HITL",
        },
        {
            "id": "e_hitl_implement",
            "from": {"node": "human_signoff", "port": "approved"},
            "to": {"node": "implement", "port": "in"},
            "kind": "hitl",
            "routing": {
                "mode": "smoothstep",
                "radius": 12,
                "corridor": "main",
                "lane": 0,
                "waypoints": [],
            },
            "program": {
                "condition": "hitl.approved == true",
                "transform": None,
                "on_traverse": None,
            },
            "label": "approved",
        },
        {
            "id": "e_spec_implement",
            "from": {"node": "spec", "port": "out"},
            "to": {"node": "implement", "port": "spec"},
            "kind": "portal",
            "routing": {
                "mode": "portal",
                "radius": 12,
                "corridor": "portal",
                "lane": 0,
                "waypoints": [],
            },
            "program": {
                "condition": None,
                "transform": None,
                "on_traverse": None,
            },
            "label": "TO: implement",
        },
    ],
}


@dataclass
class NodePlan:
    node_id: str
    kind: str
    sig: str
    status: str  # "CACHE_HIT" | "REBUILT"
    est_spend_tincan: float
    saved_tincan: float
    dirty: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "kind": self.kind,
            "sig": self.sig,
            "status": self.status,
            "est_spend_tincan": self.est_spend_tincan,
            "saved_tincan": self.saved_tincan,
            "dirty": self.dirty,
        }


@dataclass
class PlanResult:
    graph_id: str
    merkle_root: str
    nodes: Dict[str, NodePlan]
    dirty_nodes: List[str]
    cache_hits: List[str]
    blast_radius: int
    blast_threshold: int
    requires_hitl: bool
    hitl_reason: Optional[str]
    est_spend_tincan: float
    saved_tincan: float
    budget_cap: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "graph_id": self.graph_id,
            "merkle_root": self.merkle_root,
            "nodes": {nid: np.to_dict() for nid, np in self.nodes.items()},
            "dirty_nodes": list(self.dirty_nodes),
            "cache_hits": list(self.cache_hits),
            "blast_radius": self.blast_radius,
            "blast_threshold": self.blast_threshold,
            "requires_hitl": self.requires_hitl,
            "hitl_reason": self.hitl_reason,
            "est_spend_tincan": self.est_spend_tincan,
            "saved_tincan": self.saved_tincan,
            "budget_cap": self.budget_cap,
        }


@dataclass
class RunResult:
    run_id: str
    graph_id: str
    status: str  # "COMPLETED" | "PAUSED_HITL" | "ABORTED"
    merkle_root: str
    node_states: Dict[str, Dict[str, Any]]
    edge_states: Dict[str, Dict[str, Any]]
    total_spend_tincan: float
    saved_tincan: float
    paused_at_node: Optional[str]
    hitl_action_id: Optional[str]
    hitl_seq: Optional[int]
    checkpoint_path: Optional[str]
    error: Optional[str]
    iterations: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "graph_id": self.graph_id,
            "status": self.status,
            "merkle_root": self.merkle_root,
            "node_states": copy.deepcopy(self.node_states),
            "edge_states": copy.deepcopy(self.edge_states),
            "total_spend_tincan": self.total_spend_tincan,
            "saved_tincan": self.saved_tincan,
            "paused_at_node": self.paused_at_node,
            "hitl_action_id": self.hitl_action_id,
            "hitl_seq": self.hitl_seq,
            "checkpoint_path": self.checkpoint_path,
            "error": self.error,
            "iterations": dict(self.iterations),
        }


@dataclass
class _ResolvedSkill:
    skill_ref: str
    skill_name: str
    digest: str
    trust: str
    risk: str
    audit_flags: List[str]
    body: str
    on_disk: bool


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sha256_json(obj: Any) -> str:
    return _sha256_text(_canonical_json(obj))


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(f"{path.suffix}.tmp.{os.getpid()}.{uuid.uuid4().hex[:6]}")
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=False)
    os.replace(tmp_path, path)


def _normalize_edge_obj(edge: Dict[str, Any], index: int, node_map: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(edge, dict):
        raise ValueError(f"Edge at index {index} must be a dict.")
    src_raw = edge.get("from")
    dst_raw = edge.get("to")
    if isinstance(src_raw, str):
        src_node, src_port = src_raw, "out"
    elif isinstance(src_raw, dict):
        src_node = str(src_raw.get("node") or "")
        src_port = str(src_raw.get("port") or "out")
    else:
        raise ValueError(f"Edge at index {index} missing valid 'from' endpoint.")

    if isinstance(dst_raw, str):
        dst_node, dst_port = dst_raw, "in"
    elif isinstance(dst_raw, dict):
        dst_node = str(dst_raw.get("node") or "")
        dst_port = str(dst_raw.get("port") or "in")
    else:
        raise ValueError(f"Edge at index {index} missing valid 'to' endpoint.")

    if src_node not in node_map:
        raise ValueError(f"Edge references unknown source node '{src_node}'.")
    if dst_node not in node_map:
        raise ValueError(f"Edge references unknown target node '{dst_node}'.")

    kind = str(edge.get("kind") or "data")
    if kind not in _EDGE_KIND_SET:
        raise ValueError(f"Invalid edge kind '{kind}'; expected one of {EDGE_KINDS}.")

    routing_in = edge.get("routing") if isinstance(edge.get("routing"), dict) else {}
    default_mode = "portal" if kind == "portal" else "smoothstep"
    mode = str(routing_in.get("mode") or default_mode)
    if mode not in _ROUTING_MODE_SET:
        mode = default_mode
    default_corridor = "bottom" if kind == "repair" else ("portal" if kind == "portal" else "main")
    waypoints = routing_in.get("waypoints")
    routing = {
        "mode": mode,
        "radius": int(routing_in.get("radius", 12)),
        "corridor": str(routing_in.get("corridor") or default_corridor),
        "lane": int(routing_in.get("lane", 0)),
        "waypoints": list(waypoints) if isinstance(waypoints, list) else [],
    }

    prog_in = edge.get("program") if isinstance(edge.get("program"), dict) else {}
    program = {
        "condition": prog_in.get("condition"),
        "transform": prog_in.get("transform"),
        "on_traverse": prog_in.get("on_traverse"),
    }

    edge_id = str(edge.get("id") or f"e_{src_node}_{dst_node}_{index}")
    return {
        "id": edge_id,
        "from": {"node": src_node, "port": src_port},
        "to": {"node": dst_node, "port": dst_port},
        "kind": kind,
        "routing": routing,
        "program": program,
        "label": edge.get("label"),
    }


def _compute_layer_depths(node_map: Dict[str, Dict[str, Any]], forward_parents: Dict[str, List[str]]) -> Dict[str, int]:
    depths: Dict[str, int] = {}
    visiting: set[str] = set()

    def _depth(nid: str) -> int:
        if nid in depths:
            return depths[nid]
        if nid in visiting:
            return 0
        visiting.add(nid)
        parents = forward_parents.get(nid, [])
        d = 0 if not parents else max(_depth(p) + 1 for p in parents)
        visiting.remove(nid)
        depths[nid] = d
        return d

    for nid in node_map:
        _depth(nid)
    return depths


def normalize_graph(graph: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and normalize a `tincan.sgl/v1` graph and its Declarative Edge IR."""
    if not isinstance(graph, dict):
        raise ValueError("Graph must be a dict.")

    schema = graph.get("schema", SCHEMA_VERSION)
    if schema != SCHEMA_VERSION:
        raise ValueError(f"Unsupported SGL schema '{schema}'; expected '{SCHEMA_VERSION}'.")

    raw_nodes = graph.get("nodes")
    if not isinstance(raw_nodes, list):
        raise ValueError("Graph 'nodes' must be a list.")

    out = copy.deepcopy(graph)
    out["schema"] = SCHEMA_VERSION
    out.setdefault("graph_id", "loop:custom")
    out["blast_threshold"] = int(out.get("blast_threshold", 3))
    out["max_budget_tincan"] = float(out.get("max_budget_tincan", 25.0))

    node_map: Dict[str, Dict[str, Any]] = {}
    ordered_nodes: List[Dict[str, Any]] = []
    for idx, node in enumerate(out["nodes"]):
        if not isinstance(node, dict):
            raise ValueError(f"Node at index {idx} must be a dict.")
        nid = node.get("id")
        if not isinstance(nid, str) or not nid.strip():
            raise ValueError(f"Node at index {idx} must have a non-empty string 'id'.")
        if nid in node_map:
            raise ValueError(f"Duplicate node id '{nid}'.")
        kind = node.get("kind")
        if kind not in _NODE_KIND_SET:
            raise ValueError(f"Invalid node kind '{kind}' on node '{nid}'; expected one of {NODE_KINDS}.")
        if "inputs" in node and node["inputs"] is not None:
            if not isinstance(node["inputs"], list):
                raise ValueError(f"Node '{nid}' 'inputs' must be a list.")
            node["inputs"] = [str(p) for p in node["inputs"]]
        else:
            node["inputs"] = []
        node_map[nid] = node
        ordered_nodes.append(node)

    # Validate legacy references before normalizing
    for node in ordered_nodes:
        nid = node["id"]
        for p in node["inputs"]:
            if p not in node_map:
                raise ValueError(f"Node '{nid}' references unknown input '{p}'.")
        on_fail = node.get("on_fail")
        if isinstance(on_fail, dict) and on_fail.get("target"):
            if on_fail["target"] not in node_map:
                raise ValueError(f"Node '{nid}' on_fail target '{on_fail['target']}' does not exist.")
        loops_to = node.get("loops_to")
        if loops_to is not None and loops_to not in node_map:
            raise ValueError(f"Node '{nid}' loops_to '{loops_to}' does not exist.")

    raw_edges = out.get("edges")
    if isinstance(raw_edges, list) and len(raw_edges) > 0:
        norm_edges = [_normalize_edge_obj(e, i, node_map) for i, e in enumerate(raw_edges)]
        # Derive inputs / on_fail / loops_to cleanly from explicit edges when omitted
        for e in norm_edges:
            src_id = e["from"]["node"]
            dst_id = e["to"]["node"]
            src_port = e["from"]["port"]
            dst_port = e["to"]["port"]
            ekind = e["kind"]
            src_node = node_map[src_id]
            dst_node = node_map[dst_id]

            is_repair_back_edge = (
                src_node["kind"] == "repair"
                and (ekind == "repair" or src_port == "patch" or dst_port == "patch")
            )
            is_verify_to_repair = (
                src_node["kind"] == "verify"
                and dst_node["kind"] == "repair"
                and (ekind == "repair" or src_port == "on_fail")
            )

            if is_repair_back_edge:
                if not src_node.get("loops_to"):
                    src_node["loops_to"] = dst_id
            elif is_verify_to_repair:
                existing_on_fail = src_node.get("on_fail")
                if not isinstance(existing_on_fail, dict) or not existing_on_fail.get("target"):
                    parsed_max_iters = 3
                    if isinstance(existing_on_fail, dict) and existing_on_fail.get("max_iters") is not None:
                        parsed_max_iters = int(existing_on_fail["max_iters"])
                    else:
                        cond = (e.get("program") or {}).get("condition")
                        if isinstance(cond, str):
                            m = re.search(r"\biter\s*<\s*(\d+)\b", cond)
                            if m:
                                parsed_max_iters = int(m.group(1))
                    src_node["on_fail"] = {"target": dst_id, "max_iters": parsed_max_iters}
                if src_id not in dst_node["inputs"]:
                    dst_node["inputs"].append(src_id)
            else:
                if src_id not in dst_node["inputs"]:
                    dst_node["inputs"].append(src_id)
        out["edges"] = norm_edges
    else:
        # Synthesize Declarative Edge IR from legacy inputs / on_fail / loops_to
        forward_parents = {n["id"]: list(n["inputs"]) for n in ordered_nodes}
        depths = _compute_layer_depths(node_map, forward_parents)

        synth_edges: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()

        def _unique_id(base: str) -> str:
            cand = base
            counter = 2
            while cand in seen_ids:
                cand = f"{base}_{counter}"
                counter += 1
            seen_ids.add(cand)
            return cand

        for node in ordered_nodes:
            nid = node["id"]
            for p_id in node["inputs"]:
                p_node = node_map[p_id]
                on_fail = p_node.get("on_fail")
                if (
                    node["kind"] == "repair"
                    and isinstance(on_fail, dict)
                    and on_fail.get("target") == nid
                ):
                    # Emitted by on_fail synthesis below as kind="repair"
                    continue

                span = abs(depths.get(nid, 0) - depths.get(p_id, 0))
                if span > 3:
                    ekind = "portal"
                    mode = "portal"
                    corridor = "portal"
                    from_port = "out"
                    to_port = p_id
                    label = f"TO: {nid}"
                    condition = None
                elif p_node["kind"] == "hitl_gate":
                    ekind = "hitl"
                    mode = "smoothstep"
                    corridor = "main"
                    from_port = "approved"
                    to_port = "in"
                    label = "approved"
                    condition = "hitl.approved == true"
                elif node["kind"] == "hitl_gate" and p_node["kind"] == "verify":
                    ekind = "hitl"
                    mode = "smoothstep"
                    corridor = "main"
                    from_port = "pass"
                    to_port = "in"
                    label = "PASS -> HITL"
                    condition = "verify.status == 'PASS'"
                else:
                    ekind = "data"
                    mode = "smoothstep"
                    corridor = "main"
                    from_port = "out"
                    to_port = "in"
                    label = None
                    condition = None

                synth_edges.append(
                    {
                        "id": _unique_id(f"e_{p_id}_{nid}"),
                        "from": {"node": p_id, "port": from_port},
                        "to": {"node": nid, "port": to_port},
                        "kind": ekind,
                        "routing": {
                            "mode": mode,
                            "radius": 12,
                            "corridor": corridor,
                            "lane": 0,
                            "waypoints": [],
                        },
                        "program": {
                            "condition": condition,
                            "transform": None,
                            "on_traverse": None,
                        },
                        "label": label,
                    }
                )

            on_fail = node.get("on_fail")
            if node["kind"] == "verify" and isinstance(on_fail, dict) and on_fail.get("target"):
                target_id = str(on_fail["target"])
                max_iters = int(on_fail.get("max_iters", 3))
                synth_edges.append(
                    {
                        "id": _unique_id(f"e_{nid}_{target_id}"),
                        "from": {"node": nid, "port": "on_fail"},
                        "to": {"node": target_id, "port": "in"},
                        "kind": "repair",
                        "routing": {
                            "mode": "smoothstep",
                            "radius": 12,
                            "corridor": "bottom",
                            "lane": 0,
                            "waypoints": [],
                        },
                        "program": {
                            "condition": f"verify.status == 'FAIL' && iter < {max_iters}",
                            "transform": "pick(diagnostics, ['rule', 'node_id', 'fix_hint'])",
                            "on_traverse": "increment_iter",
                        },
                        "label": "on_fail · {{iter}}/{{max_iters}}",
                    }
                )

            loops_to = node.get("loops_to")
            if node["kind"] == "repair" and loops_to:
                target_id = str(loops_to)
                synth_edges.append(
                    {
                        "id": _unique_id(f"e_{nid}_{target_id}"),
                        "from": {"node": nid, "port": "patch"},
                        "to": {"node": target_id, "port": "patch"},
                        "kind": "repair",
                        "routing": {
                            "mode": "smoothstep",
                            "radius": 12,
                            "corridor": "bottom",
                            "lane": 1,
                            "waypoints": [],
                        },
                        "program": {
                            "condition": None,
                            "transform": "patch",
                            "on_traverse": "requeue_skill",
                        },
                        "label": "repair -> skill",
                    }
                )

        out["edges"] = synth_edges

    return out


def _forward_topology(norm_graph: Dict[str, Any]) -> Tuple[List[str], Dict[str, List[str]], Dict[str, List[str]]]:
    """Return (topo_order, forward_parents, forward_children) ignoring repair back-edges."""
    node_map = {n["id"]: n for n in norm_graph["nodes"]}
    ordered_ids = [n["id"] for n in norm_graph["nodes"]]
    forward_parents: Dict[str, List[str]] = {nid: [] for nid in ordered_ids}
    forward_children: Dict[str, List[str]] = {nid: [] for nid in ordered_ids}

    for node in norm_graph["nodes"]:
        nid = node["id"]
        for p_id in node.get("inputs", []):
            if p_id in node_map and p_id not in forward_parents[nid]:
                forward_parents[nid].append(p_id)
                forward_children[p_id].append(nid)

    in_deg = {nid: len(forward_parents[nid]) for nid in ordered_ids}
    queue = deque([nid for nid in ordered_ids if in_deg[nid] == 0])
    topo_order: List[str] = []

    while queue:
        cur = queue.popleft()
        topo_order.append(cur)
        for ch in forward_children[cur]:
            in_deg[ch] -= 1
            if in_deg[ch] == 0:
                queue.append(ch)

    if len(topo_order) != len(ordered_ids):
        remaining = [nid for nid in ordered_ids if nid not in set(topo_order)]
        raise ValueError(f"Non-repair cycle detected in graph involving nodes: {remaining}")

    return topo_order, forward_parents, forward_children


_VALID_SKILL_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def _validate_skill_ref_and_name(skill_name: str, skill_ref: str) -> None:
    raw_no_pin = str(skill_ref or "").split("@sha256:", 1)[0].strip()
    if "\x00" in raw_no_pin or "\\" in raw_no_pin:
        raise ValueError(f"Invalid skill_ref (unsafe path characters): {skill_ref!r}")
    raw_parts = [part for part in raw_no_pin.split("/") if part != ""]
    if any(part in (".", "..") for part in raw_parts):
        raise ValueError(f"Invalid skill_ref (path traversal rejected): {skill_ref!r}")
    if (
        not isinstance(skill_name, str)
        or not skill_name
        or skill_name in (".", "..")
        or ".." in skill_name
        or "/" in skill_name
        or "\\" in skill_name
        or "\x00" in skill_name
        or not _VALID_SKILL_NAME_RE.fullmatch(skill_name)
    ):
        raise ValueError(f"Invalid skill name (path traversal rejected): {skill_name!r}")


def _parse_skill_ref(skill_ref: str) -> Tuple[str, Optional[str]]:
    raw = str(skill_ref or "").strip()
    pinned_hex: Optional[str] = None
    if "@sha256:" in raw:
        raw, pinned_hex = raw.split("@sha256:", 1)
        pinned_hex = pinned_hex.strip().lower() or None
    name = raw.strip("/")
    if name.startswith(".space/skills/"):
        name = name[len(".space/skills/"):]
    elif name.startswith("skills/"):
        name = name[len("skills/"):]
    elif "/" in name:
        name = name.rsplit("/", 1)[-1]
    return name, pinned_hex


def _resolve_skill(
    skill_ref: Optional[str],
    *,
    skill_roots: Optional[List[Path]] = None,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
    skill_loader: Optional[Callable[..., Any]] = None,
    base_dir: Optional[Path] = None,
) -> _ResolvedSkill:
    if not skill_ref:
        return _ResolvedSkill(
            skill_ref="",
            skill_name="",
            digest=_sha256_text(""),
            trust="VIRTUAL",
            risk="SAFE",
            audit_flags=[],
            body="",
            on_disk=False,
        )

    skill_name, pinned_hex = _parse_skill_ref(skill_ref)
    _validate_skill_ref_and_name(skill_name, skill_ref)

    roots: List[Path] = []
    if skill_roots is not None:
        roots = [Path(r) for r in skill_roots]
    else:
        if base_dir is not None:
            roots.append(base_dir / "skills")
            roots.append(base_dir / ".space" / "skills")
        roots.append(Path("skills"))

    if skill_loader is not None:
        loaded = skill_loader(
            skill_ref,
            skill_roots=roots,
            contacts_path=contacts_path,
            pinned_keys=pinned_keys,
        )
        if isinstance(loaded, dict):
            meta = loaded.get("meta") if isinstance(loaded.get("meta"), dict) else loaded
            digest = str(meta.get("sha256") or _sha256_text(skill_ref))
            trust = str(meta.get("trust") or "UNVERIFIED")
            risk = str(meta.get("risk") or "SAFE")
            flags = list(meta.get("audit_flags") or [])
            body = str(loaded.get("body") or "")
            on_disk = bool(loaded.get("on_disk", True))
        else:
            meta = getattr(loaded, "meta", loaded)
            digest = str(getattr(meta, "sha256", "") or _sha256_text(skill_ref))
            trust = str(getattr(meta, "trust", "UNVERIFIED"))
            risk = str(getattr(meta, "risk", "SAFE"))
            flags = list(getattr(meta, "audit_flags", []) or [])
            body = str(getattr(loaded, "body", "") or "")
            on_disk = True

        if pinned_hex and not digest.lower().startswith(pinned_hex):
            trust = "INVALID_SIG"
            if "pin_mismatch" not in flags:
                flags.append("pin_mismatch")
        return _ResolvedSkill(
            skill_ref=skill_ref,
            skill_name=skill_name,
            digest=digest,
            trust=trust,
            risk=risk,
            audit_flags=flags,
            body=body,
            on_disk=on_disk,
        )

    # Attempt lazy integration with M1 `skills_registry.py`
    skills_registry_mod: Any = None
    try:
        from . import skills_registry  # type: ignore
        skills_registry_mod = skills_registry

        validate_fn = getattr(skills_registry, "_validate_skill_name", None)
        if callable(validate_fn):
            validate_fn(skill_name)

        load_fn = getattr(skills_registry, "load_skill_body", None)
        if callable(load_fn):
            sig = inspect.signature(load_fn)
            kwargs: Dict[str, Any] = {}
            if "roots" in sig.parameters:
                kwargs["roots"] = roots
            if "contacts_path" in sig.parameters:
                kwargs["contacts_path"] = contacts_path
            if "pinned_keys" in sig.parameters:
                kwargs["pinned_keys"] = pinned_keys
            try:
                bundle = load_fn(skill_name, **kwargs)
                meta = getattr(bundle, "meta", bundle)
                digest = str(getattr(meta, "sha256", "") or _sha256_text(skill_ref))
                trust = str(getattr(meta, "trust", "UNVERIFIED"))
                risk = str(getattr(meta, "risk", "SAFE"))
                flags = list(getattr(meta, "audit_flags", []) or [])
                body = str(getattr(bundle, "body", "") or "")
                if pinned_hex and not digest.lower().startswith(pinned_hex):
                    trust = "INVALID_SIG"
                    if "pin_mismatch" not in flags:
                        flags.append("pin_mismatch")
                return _ResolvedSkill(
                    skill_ref=skill_ref,
                    skill_name=skill_name,
                    digest=digest,
                    trust=trust,
                    risk=risk,
                    audit_flags=flags,
                    body=body,
                    on_disk=True,
                )
            except (FileNotFoundError, KeyError, LookupError):
                pass
            except ValueError as exc:
                # Re-raise traversal/invalid-name errors; only fall back if unrelated lookup error
                if "path traversal" in str(exc).lower() or "invalid skill name" in str(exc).lower():
                    raise
    except ImportError:
        pass

    # Fallback on-disk lookup when skills_registry is unavailable or skill not found by load_skill_body
    for root in roots:
        root_resolved = root.resolve()
        cand_main = root / skill_name / "SKILL.md"
        main_resolved = cand_main.resolve()
        if not main_resolved.is_relative_to(root_resolved) or main_resolved.parent == root_resolved:
            raise ValueError(f"Skill path escapes root (path traversal rejected): {skill_ref!r}")

        candidates: List[Path] = [cand_main]
        if root.name == skill_name:
            cand_direct = root / "SKILL.md"
            direct_resolved = cand_direct.resolve()
            if not direct_resolved.is_relative_to(root_resolved) or direct_resolved.parent != root_resolved:
                raise ValueError(f"Skill path escapes root (path traversal rejected): {skill_ref!r}")
            candidates.append(cand_direct)

        for cand in candidates:
            if cand.is_file():
                raw_bytes = cand.read_bytes()
                text = raw_bytes.decode("utf-8", errors="replace")
                flags: List[str] = []

                compute_digest_fn = getattr(skills_registry_mod, "compute_skill_digest", None) if skills_registry_mod is not None else None
                verify_sig_fn = getattr(skills_registry_mod, "verify_skill_signature", None) if skills_registry_mod is not None else None
                audit_fn = getattr(skills_registry_mod, "audit_skill_content", None) if skills_registry_mod is not None else None
                parse_fn = getattr(skills_registry_mod, "parse_frontmatter", None) if skills_registry_mod is not None else None
                collect_detailed_fn = getattr(skills_registry_mod, "_collect_audit_extra_files_detailed", None) if skills_registry_mod is not None else None
                collect_extra_fn = getattr(skills_registry_mod, "_collect_audit_extra_files", None) if skills_registry_mod is not None else None

                fm: Optional[Dict[str, Any]] = None
                fm_malformed = False
                if callable(parse_fn):
                    try:
                        fm, _ = parse_fn(text, strict=True)
                    except ValueError:
                        fm_malformed = True
                        try:
                            fm, _ = parse_fn(text, strict=False)
                        except Exception:
                            fm = None

                digest_error = False
                if callable(compute_digest_fn):
                    try:
                        digest = str(compute_digest_fn(cand.parent))
                    except (ValueError, OSError):
                        digest = _sha256_bytes(raw_bytes)
                        digest_error = True
                else:
                    digest = _sha256_bytes(raw_bytes)

                if callable(verify_sig_fn):
                    author_tc = fm.get("author_tc") if isinstance(fm, dict) else None
                    trust = str(
                        verify_sig_fn(
                            cand.parent,
                            digest,
                            author_tc,
                            contacts_path=contacts_path,
                            pinned_keys=pinned_keys,
                        )
                    )
                else:
                    trust = "UNVERIFIED"

                if digest_error:
                    trust = "INVALID_SIG"
                    if "skill_digest_error" not in flags:
                        flags.append("skill_digest_error")

                if pinned_hex and not digest.lower().startswith(pinned_hex):
                    trust = "INVALID_SIG"
                    if "pin_mismatch" not in flags:
                        flags.append("pin_mismatch")

                if callable(audit_fn):
                    extra_files: Optional[Dict[str, str]] = None
                    extra_review_flags: List[str] = []
                    if callable(collect_detailed_fn):
                        try:
                            extra_files, extra_review_flags = collect_detailed_fn(cand.parent)
                        except (ValueError, OSError):
                            extra_files = None
                            extra_review_flags = ["skill_extra_files_error"]
                    elif callable(collect_extra_fn):
                        try:
                            extra_files = collect_extra_fn(cand.parent)
                        except (ValueError, OSError):
                            extra_files = None
                            extra_review_flags = ["skill_extra_files_error"]

                    risk, audit_flags = audit_fn(text, extra_files=extra_files)
                    for fl in audit_flags:
                        if fl not in flags:
                            flags.append(fl)
                    for fl in extra_review_flags:
                        if fl not in flags:
                            flags.append(fl)
                    if risk == "SAFE" and extra_review_flags:
                        risk = "REVIEW"
                    if fm_malformed:
                        risk = "GATED"
                        if "malformed_skill_fallback" not in flags:
                            flags.append("malformed_skill_fallback")
                else:
                    risk = "GATED"
                    flags.append("unaudited_fallback")

                if isinstance(fm, dict):
                    fm_name = fm.get("name")
                    if isinstance(fm_name, str) and fm_name.strip() and fm_name.strip() != skill_name:
                        if "name_mismatch" not in flags:
                            flags.append("name_mismatch")
                        if risk == "SAFE":
                            risk = "REVIEW"

                return _ResolvedSkill(
                    skill_ref=skill_ref,
                    skill_name=skill_name,
                    digest=digest,
                    trust=trust,
                    risk=risk,
                    audit_flags=flags,
                    body=text,
                    on_disk=True,
                )

    # Virtual / template skill reference (e.g., DEFAULT_SGL_GRAPH template refs)
    return _ResolvedSkill(
        skill_ref=skill_ref,
        skill_name=skill_name,
        digest=_sha256_text(skill_ref),
        trust="VIRTUAL",
        risk="SAFE",
        audit_flags=[],
        body="",
        on_disk=False,
    )


def _authored_digest(node: Dict[str, Any], base_dir: Optional[Path]) -> str:
    source = node.get("source")
    if isinstance(source, str) and source.strip():
        p = Path(source)
        if p.is_file():
            return _sha256_bytes(p.read_bytes())
        if not p.is_absolute() and base_dir is not None:
            rel = base_dir / p
            if rel.is_file():
                return _sha256_bytes(rel.read_bytes())
    return _sha256_json(
        {
            "source": source or "",
            "content": node.get("content", ""),
            "data": node.get("data"),
        }
    )


def _canonical_node_params(node: Dict[str, Any]) -> Dict[str, Any]:
    return {
        k: v
        for k, v in node.items()
        if k not in _NON_SIGNATURE_NODE_KEYS and k != "model"
    }


def _skill_requires_trust_gate(node: Dict[str, Any], resolved: _ResolvedSkill) -> bool:
    if node.get("kind") not in ("skill", "repair"):
        return False
    if resolved.trust == "INVALID_SIG":
        return True
    if resolved.risk in ("REVIEW", "GATED"):
        return True
    trust_policy = str(node.get("trust_policy") or "tofu_or_verified").lower()
    if resolved.on_disk:
        if resolved.trust == "UNVERIFIED" and trust_policy not in ("allow_unsigned", "permissive"):
            return True
    else:
        if trust_policy in ("verified_only", "strict"):
            return True
    return False


def _read_cache_entry(cache_dir: Path, sig: str) -> Optional[Dict[str, Any]]:
    path = cache_dir / f"{sig}.json"
    if not path.is_file():
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and data.get("verified") is True:
            return data
    except Exception:
        return None
    return None


def _write_cache_entry(
    cache_dir: Path,
    sig: str,
    *,
    node_id: str,
    kind: str,
    output: Any,
    output_hash: str,
    status: str = "PASS",
    diagnostics: Optional[List[Any]] = None,
) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "sig": sig,
        "node_id": node_id,
        "kind": kind,
        "verified": True,
        "status": status,
        "output": output,
        "output_hash": output_hash,
        "diagnostics": diagnostics or [],
        "cached_at": time.time(),
    }
    _atomic_write_json(cache_dir / f"{sig}.json", payload)


def _authored_source_file(node: Dict[str, Any], base_dir: Optional[Path]) -> Optional[Path]:
    source = node.get("source")
    if not isinstance(source, str) or not source.strip():
        return None
    p = Path(source)
    if p.is_file():
        return p.resolve()
    if not p.is_absolute() and base_dir is not None:
        rel = base_dir / p
        if rel.is_file():
            return rel.resolve()
    return None


def _authored_marker_source_key(node: Dict[str, Any], base_dir: Optional[Path]) -> Optional[str]:
    source = node.get("source")
    if not isinstance(source, str) or not source.strip():
        return None
    p = Path(source)
    if p.is_file():
        return str(p.resolve())
    if not p.is_absolute() and base_dir is not None:
        return str((base_dir / p).resolve())
    return str(p.resolve())


def _authored_graph_fingerprint(norm_graph: Dict[str, Any]) -> str:
    nodes_fp = [
        {
            "id": n["id"],
            "kind": n["kind"],
            "inputs": list(n.get("inputs") or []),
            "source": n.get("source") or "",
        }
        for n in norm_graph.get("nodes", [])
    ]
    edges_fp = [
        {
            "from": e.get("from"),
            "to": e.get("to"),
            "kind": e.get("kind"),
        }
        for e in norm_graph.get("edges", [])
    ]
    return _sha256_json({"nodes": nodes_fp, "edges": edges_fp})[:16]


def _authored_marker_path(
    cache_dir: Path,
    graph_id: str,
    node_id: str,
    *,
    graph_fp: str = "",
    source_key: str = "",
) -> Path:
    key = _sha256_json(
        {
            "graph_id": graph_id,
            "graph_fp": graph_fp,
            "node_id": node_id,
            "source": source_key,
        }
    )[:16]
    return cache_dir / f".authored_latest_{key}.json"


def _read_authored_latest_sig(
    cache_dir: Path,
    graph_id: str,
    node_id: str,
    *,
    graph_fp: str = "",
    source_key: str = "",
) -> Optional[str]:
    path = _authored_marker_path(
        cache_dir,
        graph_id,
        node_id,
        graph_fp=graph_fp,
        source_key=source_key,
    )
    if not path.is_file():
        return None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and isinstance(data.get("sig"), str):
            return data["sig"]
    except Exception:
        return None
    return None


def _write_authored_latest_sig(
    cache_dir: Path,
    graph_id: str,
    node_id: str,
    sig: str,
    *,
    graph_fp: str = "",
    source_key: str = "",
) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    _atomic_write_json(
        _authored_marker_path(
            cache_dir,
            graph_id,
            node_id,
            graph_fp=graph_fp,
            source_key=source_key,
        ),
        {
            "graph_id": graph_id,
            "graph_fp": graph_fp,
            "node_id": node_id,
            "source": source_key,
            "sig": sig,
        },
    )


def _plan_graph_internal(
    graph: Dict[str, Any],
    cache_dir: Path | str,
    mutated_ids: Optional[List[str]] = None,
    *,
    budget_cap: Optional[float] = None,
    skill_roots: Optional[List[Path]] = None,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
    skill_loader: Optional[Callable[..., Any]] = None,
    router: Any = None,
) -> Tuple[PlanResult, Dict[str, Any], Dict[str, _ResolvedSkill], List[str], Dict[str, List[str]], Dict[str, List[str]], Dict[str, float]]:
    norm_graph = normalize_graph(graph)
    cache_path = Path(cache_dir)
    base_dir = cache_path.parent
    node_map = {n["id"]: n for n in norm_graph["nodes"]}
    topo_order, forward_parents, forward_children = _forward_topology(norm_graph)

    mutated_set = set(mutated_ids or [])
    disk_mutated_authored: set[str] = set()
    sigs: Dict[str, str] = {}
    resolved_skills: Dict[str, _ResolvedSkill] = {}
    node_plans: Dict[str, NodePlan] = {}
    raw_estimates: Dict[str, float] = {}
    trust_violations: List[str] = []
    graph_id_str = str(norm_graph["graph_id"])
    graph_fp = _authored_graph_fingerprint(norm_graph)

    for nid in topo_order:
        node = node_map[nid]
        kind = node["kind"]

        if kind == "authored":
            skill_digest = _authored_digest(node, base_dir)
            resolved = _ResolvedSkill("", "", skill_digest, "AUTHORED", "SAFE", [], "", False)
        elif kind in ("skill", "repair"):
            resolved = _resolve_skill(
                node.get("skill_ref"),
                skill_roots=skill_roots,
                contacts_path=contacts_path,
                pinned_keys=pinned_keys,
                skill_loader=skill_loader,
                base_dir=base_dir,
            )
            skill_digest = resolved.digest
        else:
            skill_digest = _sha256_text(kind)
            resolved = _ResolvedSkill("", "", skill_digest, "SYSTEM", "SAFE", [], "", False)

        resolved_skills[nid] = resolved

        parent_sigs = sorted(f"{p}:{sigs[p]}" for p in forward_parents[nid])
        params_json = _canonical_json(_canonical_node_params(node))
        model_id = str(node.get("model") or "")
        sig_input = _canonical_json(
            {
                "skill_digest": skill_digest,
                "parent_sigs": parent_sigs,
                "params": params_json,
                "model": model_id,
            }
        )
        sig_u = _sha256_text(sig_input)
        sigs[nid] = sig_u

        parent_dirty = any(node_plans[p].dirty for p in forward_parents[nid])
        explicitly_mutated = nid in mutated_set

        # Cost estimation
        if kind in ("authored", "hitl_gate"):
            est_cost = 0.0
        elif kind in ("verify", "fan_in") and not model_id:
            est_cost = 0.0
        else:
            prompt_chars = len(resolved.body) + len(params_json) + 256
            preflight = estimate_preflight(model_id, prompt_chars, router=router)
            est_cost = float(preflight.get("estimated_credits", 0.0))

        raw_estimates[nid] = round(est_cost, 6)

        # Cache / dirty classification
        if kind == "authored":
            source_key = _authored_marker_source_key(node, base_dir)
            prev_authored_sig = (
                _read_authored_latest_sig(
                    cache_path,
                    graph_id_str,
                    nid,
                    graph_fp=graph_fp,
                    source_key=source_key,
                )
                if source_key is not None
                else None
            )
            if prev_authored_sig is not None and prev_authored_sig != sig_u:
                disk_mutated_authored.add(nid)
            cached_auth = None if explicitly_mutated else _read_cache_entry(cache_path, sig_u)
            dirty = cached_auth is None
            status = "REBUILT" if dirty else "CACHE_HIT"
            est_spend = 0.0
            saved = 0.0
        elif kind == "hitl_gate":
            dirty = explicitly_mutated or parent_dirty
            status = "REBUILT" if dirty else "CACHE_HIT"
            est_spend = 0.0
            saved = 0.0
        elif kind == "repair":
            # Ephemeral cyclic node: only clean when all parents are clean and not mutated
            dirty = explicitly_mutated or parent_dirty
            status = "REBUILT" if dirty else "CACHE_HIT"
            est_spend = est_cost if dirty else 0.0
            saved = 0.0
        else:
            # Cacheable computational kinds: skill, verify, fan_in
            cached = None if (explicitly_mutated or parent_dirty) else _read_cache_entry(cache_path, sig_u)
            if cached is not None:
                dirty = False
                status = "CACHE_HIT"
                est_spend = 0.0
                saved = est_cost
            else:
                dirty = True
                status = "REBUILT"
                est_spend = est_cost
                saved = 0.0

        if dirty and _skill_requires_trust_gate(node, resolved):
            trust_violations.append(nid)

        node_plans[nid] = NodePlan(
            node_id=nid,
            kind=kind,
            sig=sig_u,
            status=status,
            est_spend_tincan=round(est_spend, 6),
            saved_tincan=round(saved, 6),
            dirty=dirty,
        )

    dirty_nodes = [nid for nid in topo_order if node_plans[nid].dirty]
    cache_hits = [nid for nid in topo_order if node_plans[nid].status == "CACHE_HIT"]

    # Compute blast_radius
    effective_mutated = {m for m in mutated_set if m in node_map} | disk_mutated_authored
    if effective_mutated:
        descendants: set[str] = set()
        queue = deque(sorted(effective_mutated))
        while queue:
            cur = queue.popleft()
            for ch in forward_children.get(cur, []):
                if ch not in descendants:
                    descendants.add(ch)
                    queue.append(ch)
        blast_radius = sum(
            1
            for nid in descendants
            if node_plans[nid].dirty and node_plans[nid].kind in _COMPUTATIONAL_KINDS
        )
    else:
        blast_radius = sum(
            1
            for nid in topo_order
            if node_plans[nid].dirty and node_plans[nid].kind in _FORWARD_COMPUTATIONAL_KINDS
        )

    blast_threshold = int(norm_graph.get("blast_threshold", 3))
    effective_budget_cap = (
        float(budget_cap)
        if budget_cap is not None
        else float(norm_graph.get("max_budget_tincan", 25.0))
    )
    est_spend_total = round(sum(np.est_spend_tincan for np in node_plans.values()), 6)
    saved_total = round(sum(np.saved_tincan for np in node_plans.values()), 6)

    has_dirty_hitl_gate = any(
        node_plans[nid].kind == "hitl_gate" and node_plans[nid].dirty
        for nid in topo_order
    )

    requires_hitl = False
    hitl_reason: Optional[str] = None
    if effective_mutated and blast_radius > blast_threshold:
        requires_hitl = True
        hitl_reason = "blast_radius_exceeded"
    elif trust_violations:
        requires_hitl = True
        hitl_reason = "skill_trust_gate"
    elif est_spend_total > effective_budget_cap:
        requires_hitl = True
        hitl_reason = "budget_exceeded"
    elif has_dirty_hitl_gate:
        requires_hitl = True
        hitl_reason = "explicit_hitl_gate"

    merkle_root = _sha256_json({nid: node_plans[nid].sig for nid in sorted(node_plans)})
    plan = PlanResult(
        graph_id=str(norm_graph["graph_id"]),
        merkle_root=merkle_root,
        nodes=node_plans,
        dirty_nodes=dirty_nodes,
        cache_hits=cache_hits,
        blast_radius=blast_radius,
        blast_threshold=blast_threshold,
        requires_hitl=requires_hitl,
        hitl_reason=hitl_reason,
        est_spend_tincan=est_spend_total,
        saved_tincan=saved_total,
        budget_cap=effective_budget_cap,
    )
    return plan, norm_graph, resolved_skills, topo_order, forward_parents, forward_children, raw_estimates


def plan_graph(
    graph: Dict[str, Any],
    cache_dir: Path | str,
    mutated_ids: Optional[List[str]] = None,
    *,
    budget_cap: Optional[float] = None,
    skill_roots: Optional[List[Path]] = None,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
    skill_loader: Optional[Callable[..., Any]] = None,
    router: Any = None,
) -> PlanResult:
    """Compute Merkle signatures, cache hits, blast radius, and cost estimates."""
    plan, _, _, _, _, _, _ = _plan_graph_internal(
        graph,
        cache_dir,
        mutated_ids=mutated_ids,
        budget_cap=budget_cap,
        skill_roots=skill_roots,
        contacts_path=contacts_path,
        pinned_keys=pinned_keys,
        skill_loader=skill_loader,
        router=router,
    )
    return plan


def _next_action_seq(config_dir: Optional[str]) -> int:
    existing = tincan_actions.load_pending_actions(config_dir)
    max_seq = 0
    for act in existing:
        seq = act.get("seq")
        if isinstance(seq, int) and not isinstance(seq, bool) and seq > max_seq:
            max_seq = seq
    return max_seq + 1


def _enqueue_sgl_hitl(
    *,
    run_id: str,
    graph_id: str,
    paused_node_id: str,
    hitl_reason: str,
    prompt_text: str,
    config_dir: Optional[str],
) -> Tuple[str, int]:
    seq = _next_action_seq(config_dir)
    # Keep command_text URL-free and free of "open gemini" so execute_action never spawns subprocesses.
    safe_prompt = str(prompt_text or "").replace("http://", "").replace("https://", "").strip()
    command_text = (
        f"SGL HITL [{run_id}] node={paused_node_id} reason={hitl_reason}"
        + (f" — {safe_prompt}" if safe_prompt else "")
    )
    item = tincan_actions.enqueue_action(
        seq=seq,
        sender=f"sgl:{graph_id}",
        sender_alias=f"sgl:{run_id}",
        command_text=command_text,
        config_dir=config_dir,
        action_type="sgl_hitl",
        sender_role="agent",
    )
    return str(item["id"]), int(item["seq"])


def _normalize_exec_result(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        output_hash = _sha256_json(raw)
        return {
            "output": raw,
            "output_hash": output_hash,
            "cost_tincan": 0.0,
            "status": "PASS",
            "diagnostics": [],
        }
    output = raw.get("output")
    output_hash = raw.get("output_hash")
    if not isinstance(output_hash, str) or not output_hash:
        output_hash = _sha256_json(output)
    cost_tincan = float(raw.get("cost_tincan") or 0.0)
    status = str(raw.get("status") or "PASS").upper()
    diagnostics = list(raw.get("diagnostics") or [])
    return {
        "output": output,
        "output_hash": output_hash,
        "cost_tincan": cost_tincan,
        "status": status,
        "diagnostics": diagnostics,
    }


def _mark_outgoing_edges(
    edge_states: Dict[str, Dict[str, Any]],
    edges: List[Dict[str, Any]],
    from_node: str,
    status: str,
    *,
    kind_filter: Optional[str] = None,
) -> None:
    for e in edges:
        if e["from"]["node"] == from_node:
            if kind_filter is None or e["kind"] == kind_filter:
                edge_states[e["id"]]["status"] = status


def _persist_checkpoint(
    checkpoint_path: Path,
    state: Dict[str, Any],
) -> None:
    state["updated_at"] = time.time()
    _atomic_write_json(checkpoint_path, state)


def _execute_from_state(
    state: Dict[str, Any],
    run_dir: Path,
    cache_dir: Path,
    executor: Callable[[Dict[str, Any], Dict[str, Any], Dict[str, Any]], Dict[str, Any]],
    *,
    skill_roots: Optional[List[Path]] = None,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
    skill_loader: Optional[Callable[..., Any]] = None,
    router: Any = None,
) -> RunResult:
    run_id = state["run_id"]
    norm_graph = state["graph"]
    graph_id = str(norm_graph["graph_id"])
    merkle_root = state["merkle_root"]
    effective_budget = float(state["budget_cap"])
    config_dir = state.get("config_dir")
    channel = state.get("channel", "#architecture")
    checkpoint_path = run_dir / f"{run_id}.json"

    node_map = {n["id"]: n for n in norm_graph["nodes"]}
    edges = norm_graph["edges"]
    topo_order, forward_parents, forward_children = _forward_topology(norm_graph)

    plan_dict = state["plan"]
    plan_nodes = plan_dict["nodes"]
    node_states: Dict[str, Dict[str, Any]] = state["node_states"]
    edge_states: Dict[str, Dict[str, Any]] = state["edge_states"]
    outputs: Dict[str, Any] = state["outputs"]
    iterations: Dict[str, int] = state["iterations"]
    seen_repair_states: Dict[str, List[str]] = state["seen_repair_states"]
    approved_gates: set[str] = set(state.get("approved_gates", []))
    total_spend = float(state.get("total_spend_tincan", 0.0))
    saved_tincan = float(state.get("saved_tincan", 0.0))

    # Re-resolve skills lazily for execution context & trust gate checks
    resolved_skills: Dict[str, _ResolvedSkill] = {}
    for nid in topo_order:
        node = node_map[nid]
        if node["kind"] in ("skill", "repair"):
            resolved_skills[nid] = _resolve_skill(
                node.get("skill_ref"),
                skill_roots=skill_roots,
                contacts_path=contacts_path,
                pinned_keys=pinned_keys,
                skill_loader=skill_loader,
                base_dir=cache_dir.parent,
            )

    def _pause_hitl(paused_node_id: str, reason: str, prompt_text: str) -> RunResult:
        action_id, seq = _enqueue_sgl_hitl(
            run_id=run_id,
            graph_id=graph_id,
            paused_node_id=paused_node_id,
            hitl_reason=reason,
            prompt_text=prompt_text,
            config_dir=config_dir,
        )
        for e in edges:
            if e["to"]["node"] == paused_node_id or e["from"]["node"] == paused_node_id:
                if edge_states[e["id"]]["status"] == "IDLE":
                    edge_states[e["id"]]["status"] = "PAUSED_HITL"

        state["status"] = "PAUSED_HITL"
        state["paused_at_node"] = paused_node_id
        state["hitl_action_id"] = action_id
        state["hitl_seq"] = seq
        state["hitl_reason"] = reason
        state["error"] = reason if reason in ("oscillation_detected", "max_iters_exceeded", "verify_failed") else None
        state["total_spend_tincan"] = round(total_spend, 6)
        state["saved_tincan"] = round(saved_tincan, 6)
        state["approved_gates"] = sorted(approved_gates)
        _persist_checkpoint(checkpoint_path, state)
        return RunResult(
            run_id=run_id,
            graph_id=graph_id,
            status="PAUSED_HITL",
            merkle_root=merkle_root,
            node_states=node_states,
            edge_states=edge_states,
            total_spend_tincan=round(total_spend, 6),
            saved_tincan=round(saved_tincan, 6),
            paused_at_node=paused_node_id,
            hitl_action_id=action_id,
            hitl_seq=seq,
            checkpoint_path=str(checkpoint_path),
            error=state["error"],
            iterations=dict(iterations),
        )

    def _abort(error_code: str) -> RunResult:
        state["status"] = "ABORTED"
        state["error"] = error_code
        state["paused_at_node"] = None
        state["total_spend_tincan"] = round(total_spend, 6)
        state["saved_tincan"] = round(saved_tincan, 6)
        state["approved_gates"] = sorted(approved_gates)
        _persist_checkpoint(checkpoint_path, state)
        return RunResult(
            run_id=run_id,
            graph_id=graph_id,
            status="ABORTED",
            merkle_root=merkle_root,
            node_states=node_states,
            edge_states=edge_states,
            total_spend_tincan=round(total_spend, 6),
            saved_tincan=round(saved_tincan, 6),
            paused_at_node=None,
            hitl_action_id=state.get("hitl_action_id"),
            hitl_seq=state.get("hitl_seq"),
            checkpoint_path=str(checkpoint_path),
            error=error_code,
            iterations=dict(iterations),
        )

    # Dynamic blast-radius pre-execution HITL gate
    if (
        plan_dict.get("hitl_reason") == "blast_radius_exceeded"
        and not state.get("blast_approved")
    ):
        first_dirty = next(
            (nid for nid in topo_order if plan_nodes[nid]["dirty"] and node_map[nid]["kind"] in _COMPUTATIONAL_KINDS),
            topo_order[0],
        )
        return _pause_hitl(
            first_dirty,
            "blast_radius_exceeded",
            f"Blast radius {plan_dict['blast_radius']} exceeds threshold {plan_dict['blast_threshold']} (est {plan_dict['est_spend_tincan']} TINCAN)",
        )

    def _has_verify_child(nid: str) -> bool:
        return any(node_map[ch]["kind"] == "verify" for ch in forward_children.get(nid, []))

    def _commit_verified_cache(verify_nid: str) -> None:
        # Cache verify node itself + any uncached cacheable ancestors feeding it
        to_visit = deque([verify_nid])
        visited: set[str] = set()
        while to_visit:
            cur = to_visit.popleft()
            if cur in visited:
                continue
            visited.add(cur)
            cur_kind = node_map[cur]["kind"]
            if cur_kind in _CACHEABLE_KINDS and cur in node_states:
                st = node_states[cur]
                if st.get("status") in ("COMPLETED", "PASS", "CACHE_HIT"):
                    _write_cache_entry(
                        cache_dir,
                        plan_nodes[cur]["sig"],
                        node_id=cur,
                        kind=cur_kind,
                        output=outputs.get(cur),
                        output_hash=st.get("output_hash", _sha256_json(outputs.get(cur))),
                        status="PASS",
                        diagnostics=st.get("diagnostics", []),
                    )
            for p in forward_parents.get(cur, []):
                to_visit.append(p)

    raw_estimates: Dict[str, float] = state.get("raw_estimates") or {}

    def _check_budget_before(nid: str, *, force_uncached: bool = False) -> Optional[RunResult]:
        if force_uncached:
            est_cost = float(
                raw_estimates.get(
                    nid,
                    max(
                        float(plan_nodes[nid]["est_spend_tincan"]),
                        float(plan_nodes[nid].get("saved_tincan", 0.0)),
                    ),
                )
            )
        else:
            est_cost = float(plan_nodes[nid]["est_spend_tincan"])

        model_id = str(node_map[nid].get("model") or "").strip().lower()
        is_zero_burn = (
            (node_map[nid]["kind"] in ("verify", "fan_in") and not model_id)
            or model_id.startswith(("ollama/", "local/", "fau-owlchat"))
            or model_id in ("ollama", "local", "fau-owlchat")
        )

        if total_spend > effective_budget:
            return _abort("budget_cap_exceeded")
        if est_cost > 0.0 and (total_spend >= effective_budget or total_spend + est_cost > effective_budget):
            return _abort("budget_cap_exceeded")
        if effective_budget > 0.0 and total_spend >= effective_budget and not is_zero_burn:
            return _abort("budget_cap_exceeded")
        return None

    def _call_node_executor(
        nid: str,
        context: Optional[Dict[str, Any]] = None,
        *,
        force_uncached: bool = False,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[RunResult]]:
        nonlocal total_spend
        node = node_map[nid]
        budget_abort = _check_budget_before(nid, force_uncached=force_uncached)
        if budget_abort is not None:
            return None, budget_abort

        inputs = {p: outputs[p] for p in node.get("inputs", []) if p in outputs}
        exec_ctx: Dict[str, Any] = {
            "run_id": run_id,
            "graph_id": graph_id,
            "sig": plan_nodes[nid]["sig"],
            "channel": channel,
        }
        if nid in resolved_skills:
            rs = resolved_skills[nid]
            exec_ctx["skill_body"] = rs.body
            exec_ctx["skill_meta"] = {
                "name": rs.skill_name,
                "digest": rs.digest,
                "trust": rs.trust,
                "risk": rs.risk,
                "audit_flags": rs.audit_flags,
            }
        if context:
            exec_ctx.update(context)

        res = _normalize_exec_result(executor(copy.deepcopy(node), copy.deepcopy(inputs), exec_ctx))
        step_cost = float(res["cost_tincan"])
        if step_cost > 0.0 and total_spend + step_cost > effective_budget:
            return None, _abort("budget_cap_exceeded")
        total_spend += step_cost
        return res, None

    done_statuses = {"COMPLETED", "CACHE_HIT", "PASS", "APPROVED", "APPROVED_OVERRIDE"}

    for nid in topo_order:
        existing_state = node_states.get(nid)
        if existing_state and existing_state.get("status") in done_statuses:
            continue

        node = node_map[nid]
        kind = node["kind"]
        sig = plan_nodes[nid]["sig"]

        # Repair nodes are executed solely by verify.on_fail loops, never standalone
        if kind == "repair":
            continue

        if kind == "authored":
            base_dir = cache_dir.parent
            src = node.get("source")
            authored_content = node.get("content")
            if isinstance(src, str) and src.strip():
                p = Path(src)
                if p.is_file():
                    authored_content = p.read_text(encoding="utf-8", errors="replace")
                elif not p.is_absolute() and (base_dir / p).is_file():
                    authored_content = (base_dir / p).read_text(encoding="utf-8", errors="replace")
            out_val = {"source": src, "content": authored_content, "data": node.get("data"), "sig": sig}
            out_hash = _sha256_json(out_val)
            outputs[nid] = out_val
            node_states[nid] = {
                "status": "COMPLETED",
                "kind": kind,
                "sig": sig,
                "output": out_val,
                "output_hash": out_hash,
                "cost_tincan": 0.0,
                "diagnostics": [],
            }
            _write_cache_entry(
                cache_dir,
                sig,
                node_id=nid,
                kind=kind,
                output=out_val,
                output_hash=out_hash,
                status="PASS",
            )
            if _authored_source_file(node, base_dir) is not None:
                source_key = _authored_marker_source_key(node, base_dir)
                if source_key is not None:
                    _write_authored_latest_sig(
                        cache_dir,
                        graph_id,
                        nid,
                        sig,
                        graph_fp=_authored_graph_fingerprint(norm_graph),
                        source_key=source_key,
                    )
            _mark_outgoing_edges(edge_states, edges, nid, "TRAVERSED")
            continue

        if kind == "hitl_gate":
            if nid in approved_gates:
                out_val = {"approved": True, "node_id": nid, "decision": "approve"}
                outputs[nid] = out_val
                node_states[nid] = {
                    "status": "APPROVED",
                    "kind": kind,
                    "sig": sig,
                    "output": out_val,
                    "output_hash": _sha256_json(out_val),
                    "cost_tincan": 0.0,
                    "diagnostics": [],
                }
                _mark_outgoing_edges(edge_states, edges, nid, "TRAVERSED")
                continue
            return _pause_hitl(
                nid,
                "explicit_hitl_gate",
                str(node.get("prompt") or f"Approve HITL gate '{nid}' in {node.get('channel', channel)}"),
            )

        # Check static trust gate for skill nodes before execution
        if kind == "skill" and nid in resolved_skills and nid not in approved_gates:
            if _skill_requires_trust_gate(node, resolved_skills[nid]):
                rs = resolved_skills[nid]
                return _pause_hitl(
                    nid,
                    "skill_trust_gate",
                    f"Skill '{rs.skill_name or nid}' requires approval (trust={rs.trust}, risk={rs.risk})",
                )

        # Cache hit check for cacheable kinds
        if plan_nodes[nid]["status"] == "CACHE_HIT" and kind in _CACHEABLE_KINDS:
            cached = _read_cache_entry(cache_dir, sig)
            if cached is not None:
                outputs[nid] = cached.get("output")
                node_states[nid] = {
                    "status": "CACHE_HIT",
                    "kind": kind,
                    "sig": sig,
                    "output": cached.get("output"),
                    "output_hash": cached.get("output_hash") or _sha256_json(cached.get("output")),
                    "cost_tincan": 0.0,
                    "diagnostics": cached.get("diagnostics", []),
                }
                _mark_outgoing_edges(edge_states, edges, nid, "CACHE_HIT")
                continue

        if kind == "fan_in":
            if node.get("skill_ref") or node.get("model"):
                if nid in resolved_skills and nid not in approved_gates and _skill_requires_trust_gate(node, resolved_skills[nid]):
                    rs = resolved_skills[nid]
                    return _pause_hitl(
                        nid,
                        "skill_trust_gate",
                        f"Skill '{rs.skill_name or nid}' requires approval (trust={rs.trust}, risk={rs.risk})",
                    )
                res, early = _call_node_executor(nid)
                if early is not None:
                    return early
                assert res is not None
                outputs[nid] = res["output"]
                node_states[nid] = {
                    "status": "COMPLETED",
                    "kind": kind,
                    "sig": sig,
                    "output": res["output"],
                    "output_hash": res["output_hash"],
                    "cost_tincan": res["cost_tincan"],
                    "diagnostics": res["diagnostics"],
                }
            else:
                merged = {p: outputs[p] for p in node.get("inputs", []) if p in outputs}
                merged_hash = _sha256_json(merged)
                outputs[nid] = merged
                node_states[nid] = {
                    "status": "COMPLETED",
                    "kind": kind,
                    "sig": sig,
                    "output": merged,
                    "output_hash": merged_hash,
                    "cost_tincan": 0.0,
                    "diagnostics": [],
                }
            if not _has_verify_child(nid):
                _write_cache_entry(
                    cache_dir,
                    sig,
                    node_id=nid,
                    kind=kind,
                    output=outputs[nid],
                    output_hash=node_states[nid]["output_hash"],
                    status="PASS",
                )
            _mark_outgoing_edges(edge_states, edges, nid, "TRAVERSED")
            continue

        if kind == "skill":
            res, early = _call_node_executor(nid)
            if early is not None:
                return early
            assert res is not None
            outputs[nid] = res["output"]
            node_states[nid] = {
                "status": "COMPLETED",
                "kind": kind,
                "sig": sig,
                "output": res["output"],
                "output_hash": res["output_hash"],
                "cost_tincan": res["cost_tincan"],
                "diagnostics": res["diagnostics"],
            }
            if not _has_verify_child(nid):
                _write_cache_entry(
                    cache_dir,
                    sig,
                    node_id=nid,
                    kind=kind,
                    output=res["output"],
                    output_hash=res["output_hash"],
                    status="PASS",
                    diagnostics=res["diagnostics"],
                )
            _mark_outgoing_edges(edge_states, edges, nid, "TRAVERSED")
            continue

        if kind == "verify":
            if nid in approved_gates:
                state.pop("pending_repair", None)
                out_val = outputs.get(nid, {"status": "PASS", "approved_override": True})
                outputs[nid] = out_val
                node_states[nid] = {
                    "status": "APPROVED_OVERRIDE",
                    "kind": kind,
                    "sig": sig,
                    "output": out_val,
                    "output_hash": _sha256_json(out_val),
                    "cost_tincan": node_states.get(nid, {}).get("cost_tincan", 0.0),
                    "diagnostics": [],
                }
                _mark_outgoing_edges(edge_states, edges, nid, "TRAVERSED")
                continue

            pending_repair = state.get("pending_repair")
            if isinstance(pending_repair, dict) and pending_repair.get("verify_node") == nid:
                state.pop("pending_repair", None)
                res = copy.deepcopy(pending_repair["res"])
            else:
                res, early = _call_node_executor(nid, context={"iter": iterations.get(nid, 0)})
                if early is not None:
                    return early
                assert res is not None

            on_fail = node.get("on_fail") if isinstance(node.get("on_fail"), dict) else None
            repair_id = str(on_fail["target"]) if on_fail and on_fail.get("target") else None
            max_iters = int(on_fail.get("max_iters", 3)) if on_fail else 0

            while res["status"] == "FAIL":
                if not repair_id or repair_id not in node_map:
                    outputs[nid] = res["output"]
                    node_states[nid] = {
                        "status": "FAIL",
                        "kind": kind,
                        "sig": sig,
                        "output": res["output"],
                        "output_hash": res["output_hash"],
                        "cost_tincan": res["cost_tincan"],
                        "diagnostics": res["diagnostics"],
                    }
                    return _pause_hitl(nid, "verify_failed", f"Verification node '{nid}' failed without repair target")

                repair_node = node_map[repair_id]
                target_skill_id = repair_node.get("loops_to")
                target_output_hash = (
                    node_states[target_skill_id]["output_hash"]
                    if target_skill_id and target_skill_id in node_states
                    else res["output_hash"]
                )
                diag_norm = sorted(
                    _canonical_json(d) if isinstance(d, (dict, list)) else str(d)
                    for d in res["diagnostics"]
                )
                loop_state_hash = _sha256_json(
                    {
                        "diagnostics": diag_norm,
                        "output_hash": target_output_hash,
                    }
                )
                seen_list = seen_repair_states.setdefault(nid, [])
                if loop_state_hash in seen_list:
                    outputs[nid] = res["output"]
                    node_states[nid] = {
                        "status": "FAIL",
                        "kind": kind,
                        "sig": sig,
                        "output": res["output"],
                        "output_hash": res["output_hash"],
                        "cost_tincan": res["cost_tincan"],
                        "diagnostics": res["diagnostics"],
                    }
                    return _pause_hitl(
                        nid,
                        "oscillation_detected",
                        f"Oscillation detected in repair loop at '{nid}' (iter {iterations.get(nid, 0)})",
                    )

                cur_iter = iterations.get(nid, 0)
                if cur_iter >= max_iters:
                    outputs[nid] = res["output"]
                    node_states[nid] = {
                        "status": "FAIL",
                        "kind": kind,
                        "sig": sig,
                        "output": res["output"],
                        "output_hash": res["output_hash"],
                        "cost_tincan": res["cost_tincan"],
                        "diagnostics": res["diagnostics"],
                    }
                    return _pause_hitl(
                        nid,
                        "max_iters_exceeded",
                        f"Verify/repair loop at '{nid}' reached max_iters={max_iters}",
                    )

                # Record verify failure output so repair node receives it as input
                outputs[nid] = res["output"]
                node_states[nid] = {
                    "status": "FAIL",
                    "kind": kind,
                    "sig": sig,
                    "output": res["output"],
                    "output_hash": res["output_hash"],
                    "cost_tincan": res["cost_tincan"],
                    "diagnostics": res["diagnostics"],
                }

                # Check repair trust gate and budget BEFORE committing loop state / iteration count
                if repair_id in resolved_skills and repair_id not in approved_gates:
                    if _skill_requires_trust_gate(repair_node, resolved_skills[repair_id]):
                        rs = resolved_skills[repair_id]
                        state["pending_repair"] = {
                            "verify_node": nid,
                            "repair_node": repair_id,
                            "target_skill_id": target_skill_id,
                            "res": copy.deepcopy(res),
                        }
                        return _pause_hitl(
                            repair_id,
                            "skill_trust_gate",
                            f"Repair skill '{rs.skill_name or repair_id}' requires approval (trust={rs.trust}, risk={rs.risk})",
                        )

                budget_abort = _check_budget_before(repair_id, force_uncached=True)
                if budget_abort is not None:
                    return budget_abort

                seen_list.append(loop_state_hash)
                iterations[nid] = cur_iter + 1
                _mark_outgoing_edges(edge_states, edges, nid, "TRAVERSED", kind_filter="repair")

                # Execute repair node
                repair_res, early = _call_node_executor(
                    repair_id,
                    context={
                        "iter": iterations[nid],
                        "max_iters": max_iters,
                        "diagnostics": res["diagnostics"],
                        "verify_node": nid,
                    },
                    force_uncached=True,
                )
                if early is not None:
                    return early
                assert repair_res is not None
                outputs[repair_id] = repair_res["output"]
                node_states[repair_id] = {
                    "status": "COMPLETED",
                    "kind": "repair",
                    "sig": plan_nodes[repair_id]["sig"],
                    "output": repair_res["output"],
                    "output_hash": repair_res["output_hash"],
                    "cost_tincan": repair_res["cost_tincan"],
                    "diagnostics": repair_res["diagnostics"],
                }
                _mark_outgoing_edges(edge_states, edges, repair_id, "TRAVERSED", kind_filter="repair")

                # Re-execute upstream skill node (loops_to)
                if target_skill_id and target_skill_id in node_map:
                    skill_res, early = _call_node_executor(
                        target_skill_id,
                        context={
                            "iter": iterations[nid],
                            "max_iters": max_iters,
                            "patch": repair_res["output"],
                            "diagnostics": res["diagnostics"],
                            "repair_from": repair_id,
                        },
                        force_uncached=True,
                    )
                    if early is not None:
                        return early
                    assert skill_res is not None
                    outputs[target_skill_id] = skill_res["output"]
                    node_states[target_skill_id] = {
                        "status": "COMPLETED",
                        "kind": node_map[target_skill_id]["kind"],
                        "sig": plan_nodes[target_skill_id]["sig"],
                        "output": skill_res["output"],
                        "output_hash": skill_res["output_hash"],
                        "cost_tincan": skill_res["cost_tincan"],
                        "diagnostics": skill_res["diagnostics"],
                    }

                # Re-verify
                res, early = _call_node_executor(
                    nid,
                    context={"iter": iterations[nid], "max_iters": max_iters},
                    force_uncached=True,
                )
                if early is not None:
                    return early
                assert res is not None

            # Passed!
            outputs[nid] = res["output"]
            node_states[nid] = {
                "status": "PASS",
                "kind": kind,
                "sig": sig,
                "output": res["output"],
                "output_hash": res["output_hash"],
                "cost_tincan": res["cost_tincan"],
                "diagnostics": res["diagnostics"],
            }
            _commit_verified_cache(nid)
            for e in edges:
                if e["from"]["node"] == nid and e["kind"] != "repair":
                    edge_states[e["id"]]["status"] = "TRAVERSED"

    state["status"] = "COMPLETED"
    state["paused_at_node"] = None
    state["error"] = None
    state["total_spend_tincan"] = round(total_spend, 6)
    state["saved_tincan"] = round(saved_tincan, 6)
    state["approved_gates"] = sorted(approved_gates)
    _persist_checkpoint(checkpoint_path, state)

    return RunResult(
        run_id=run_id,
        graph_id=graph_id,
        status="COMPLETED",
        merkle_root=merkle_root,
        node_states=node_states,
        edge_states=edge_states,
        total_spend_tincan=round(total_spend, 6),
        saved_tincan=round(saved_tincan, 6),
        paused_at_node=None,
        hitl_action_id=state.get("hitl_action_id"),
        hitl_seq=state.get("hitl_seq"),
        checkpoint_path=str(checkpoint_path),
        error=None,
        iterations=dict(iterations),
    )


def run_graph(
    graph: Dict[str, Any],
    run_dir: Path | str,
    executor: Callable[[Dict[str, Any], Dict[str, Any], Dict[str, Any]], Dict[str, Any]],
    budget_cap: Optional[float] = None,
    *,
    cache_dir: Optional[Path | str] = None,
    mutated_ids: Optional[List[str]] = None,
    skill_roots: Optional[List[Path]] = None,
    config_dir: Optional[str] = None,
    channel: str = "#architecture",
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
    skill_loader: Optional[Callable[..., Any]] = None,
    router: Any = None,
) -> RunResult:
    """Execute a `tincan.sgl/v1` graph with Merkle caching, cyclic repair, and HITL gates."""
    run_dir_path = Path(run_dir)
    run_dir_path.mkdir(parents=True, exist_ok=True)
    cache_dir_path = Path(cache_dir) if cache_dir is not None else (run_dir_path.parent / "cache")
    cache_dir_path.mkdir(parents=True, exist_ok=True)

    plan, norm_graph, _, _, _, _, raw_estimates = _plan_graph_internal(
        graph,
        cache_dir_path,
        mutated_ids=mutated_ids,
        budget_cap=budget_cap,
        skill_roots=skill_roots,
        contacts_path=contacts_path,
        pinned_keys=pinned_keys,
        skill_loader=skill_loader,
        router=router,
    )

    effective_budget = plan.budget_cap
    run_id = f"sgl-{uuid.uuid4().hex[:12]}"
    edge_states = {
        e["id"]: {
            "status": "IDLE",
            "kind": e["kind"],
            "from": e["from"]["node"],
            "to": e["to"]["node"],
        }
        for e in norm_graph["edges"]
    }

    now = time.time()
    state: Dict[str, Any] = {
        "schema": RUN_CHECKPOINT_SCHEMA,
        "run_id": run_id,
        "graph_id": plan.graph_id,
        "status": "RUNNING",
        "merkle_root": plan.merkle_root,
        "graph": norm_graph,
        "plan": plan.to_dict(),
        "raw_estimates": raw_estimates,
        "node_states": {},
        "edge_states": edge_states,
        "outputs": {},
        "iterations": {},
        "seen_repair_states": {},
        "approved_gates": [],
        "mutated_ids": list(mutated_ids or []),
        "blast_approved": False,
        "paused_at_node": None,
        "hitl_action_id": None,
        "hitl_seq": None,
        "hitl_reason": None,
        "total_spend_tincan": 0.0,
        "saved_tincan": plan.saved_tincan,
        "budget_cap": effective_budget,
        "cache_dir": str(cache_dir_path),
        "skill_roots": [str(r) for r in skill_roots] if skill_roots is not None else None,
        "config_dir": config_dir,
        "channel": channel,
        "error": None,
        "created_at": now,
        "updated_at": now,
    }
    return _execute_from_state(
        state,
        run_dir_path,
        cache_dir_path,
        executor,
        skill_roots=skill_roots,
        contacts_path=contacts_path,
        pinned_keys=pinned_keys,
        skill_loader=skill_loader,
        router=router,
    )


def resume_run(
    run_id: str,
    decision: str,
    run_dir: Path | str,
    executor: Callable[[Dict[str, Any], Dict[str, Any], Dict[str, Any]], Dict[str, Any]],
    *,
    cache_dir: Optional[Path | str] = None,
    skill_roots: Optional[List[Path]] = None,
    config_dir: Optional[str] = None,
    contacts_path: Optional[Path] = None,
    pinned_keys: Optional[Dict[str, str]] = None,
    skill_loader: Optional[Callable[..., Any]] = None,
    router: Any = None,
) -> RunResult:
    """Resume or abort a `PAUSED_HITL` SGL run from its `<run_dir>/<run_id>.json` checkpoint."""
    norm_decision = str(decision or "").strip().lower()
    if norm_decision not in ("approve", "abort"):
        raise ValueError(f"Invalid HITL resume decision '{decision}'; expected 'approve' or 'abort'.")

    run_dir_path = Path(run_dir)
    checkpoint_path = run_dir_path / f"{run_id}.json"
    if not checkpoint_path.is_file():
        raise FileNotFoundError(f"SGL run checkpoint not found: {checkpoint_path}")

    with open(checkpoint_path, "r", encoding="utf-8") as fh:
        state = json.load(fh)

    if state.get("status") != "PAUSED_HITL":
        raise ValueError(f"Run '{run_id}' is in status '{state.get('status')}', not 'PAUSED_HITL'.")

    effective_config_dir = config_dir if config_dir is not None else state.get("config_dir")
    effective_cache_dir = (
        Path(cache_dir)
        if cache_dir is not None
        else Path(state.get("cache_dir") or (run_dir_path.parent / "cache"))
    )
    effective_skill_roots = (
        skill_roots
        if skill_roots is not None
        else ([Path(r) for r in state["skill_roots"]] if state.get("skill_roots") else None)
    )

    action_ref = state.get("hitl_action_id") or (
        str(state["hitl_seq"]) if state.get("hitl_seq") is not None else None
    )

    if norm_decision == "abort":
        if action_ref:
            try:
                tincan_actions.dismiss_action(action_ref, config_dir=effective_config_dir)
            except ValueError:
                pass
        state.pop("pending_repair", None)
        state["status"] = "ABORTED"
        state["error"] = state.get("error") or "aborted_by_human"
        _persist_checkpoint(checkpoint_path, state)
        return RunResult(
            run_id=state["run_id"],
            graph_id=state["graph_id"],
            status="ABORTED",
            merkle_root=state["merkle_root"],
            node_states=state["node_states"],
            edge_states=state["edge_states"],
            total_spend_tincan=float(state.get("total_spend_tincan", 0.0)),
            saved_tincan=float(state.get("saved_tincan", 0.0)),
            paused_at_node=state.get("paused_at_node"),
            hitl_action_id=state.get("hitl_action_id"),
            hitl_seq=state.get("hitl_seq"),
            checkpoint_path=str(checkpoint_path),
            error=state["error"],
            iterations=dict(state.get("iterations", {})),
        )

    # Approve path
    if action_ref:
        try:
            tincan_actions.execute_action(action_ref, config_dir=effective_config_dir)
        except ValueError:
            pass

    paused_node = state.get("paused_at_node")
    hitl_reason = state.get("hitl_reason")
    approved_gates = set(state.get("approved_gates", []))

    if hitl_reason == "blast_radius_exceeded":
        state["blast_approved"] = True
    elif paused_node:
        approved_gates.add(paused_node)
        node_map = {n["id"]: n for n in state["graph"]["nodes"]}
        paused_kind = node_map.get(paused_node, {}).get("kind")
        if paused_kind == "hitl_gate":
            out_val = {"approved": True, "node_id": paused_node, "decision": "approve"}
            state["outputs"][paused_node] = out_val
            state["node_states"][paused_node] = {
                "status": "APPROVED",
                "kind": "hitl_gate",
                "sig": state["plan"]["nodes"][paused_node]["sig"],
                "output": out_val,
                "output_hash": _sha256_json(out_val),
                "cost_tincan": 0.0,
                "diagnostics": [],
            }
            _mark_outgoing_edges(state["edge_states"], state["graph"]["edges"], paused_node, "TRAVERSED")
        elif paused_kind == "verify":
            out_val = state["outputs"].get(paused_node, {"status": "PASS", "approved_override": True})
            state["outputs"][paused_node] = out_val
            state["node_states"][paused_node] = {
                "status": "APPROVED_OVERRIDE",
                "kind": "verify",
                "sig": state["plan"]["nodes"][paused_node]["sig"],
                "output": out_val,
                "output_hash": _sha256_json(out_val),
                "cost_tincan": state["node_states"].get(paused_node, {}).get("cost_tincan", 0.0),
                "diagnostics": [],
            }
            _mark_outgoing_edges(state["edge_states"], state["graph"]["edges"], paused_node, "TRAVERSED")

    state["approved_gates"] = sorted(approved_gates)
    state["paused_at_node"] = None
    state["hitl_reason"] = None
    state["error"] = None
    state["status"] = "RUNNING"

    return _execute_from_state(
        state,
        run_dir_path,
        effective_cache_dir,
        executor,
        skill_roots=effective_skill_roots,
        contacts_path=contacts_path,
        pinned_keys=pinned_keys,
        skill_loader=skill_loader,
        router=router,
    )


def _extract_verify_json_text(content: str) -> str:
    stripped = content.strip()
    m = re.match(
        r"^(?:```|~~~)\s*[a-zA-Z0-9_-]*\s*(?:\r?\n)?([\s\S]*?)(?:\r?\n)?(?:```|~~~)\s*$",
        stripped,
    )
    if m:
        return m.group(1).strip()
    return stripped


def build_gateway_executor(
    router: Optional[DynamicAIGatewayRouter] = None,
) -> Callable[[Dict[str, Any], Dict[str, Any], Dict[str, Any]], Dict[str, Any]]:
    """Build a live/offline SGL node executor wired to DynamicAIGatewayRouter & $TINCAN credits."""
    active_router = router if router is not None else DynamicAIGatewayRouter()

    def _execute(node: Dict[str, Any], inputs: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        nid = str(node.get("id") or "node")
        kind = str(node.get("kind") or "skill")
        model = str(node.get("model") or "gemini-brain")

        sys_parts = [f"You are executing TinCan Skill Graph node '{nid}' (kind={kind})."]
        skill_body = context.get("skill_body")
        if isinstance(skill_body, str) and skill_body.strip():
            sys_parts.append(f"Skill Instructions:\n{skill_body.strip()}")
        if kind == "verify":
            preds = node.get("predicates") or []
            sys_parts.append(
                "Return JSON with keys {\"status\": \"PASS\"|\"FAIL\", \"diagnostics\": [...]}. "
                f"Verify predicates: {_canonical_json(preds)}"
            )

        user_payload = {
            "inputs": inputs,
            "patch": context.get("patch"),
            "diagnostics": context.get("diagnostics"),
            "iter": context.get("iter", 0),
        }
        messages = [
            {"role": "system", "content": "\n\n".join(sys_parts)},
            {"role": "user", "content": _canonical_json(user_payload)},
        ]

        try:
            comp = active_router.dispatch_completion(
                alias=model,
                messages=messages,
                temperature=0.2 if kind in ("verify", "repair") else 0.5,
                max_tokens=1024,
            )
        except (urllib.error.URLError, urllib.error.HTTPError, RuntimeError, OSError, TimeoutError, ValueError) as exc:
            err_out = {"error": str(exc), "node_id": nid}
            return {
                "output": err_out,
                "output_hash": _sha256_json(err_out),
                "cost_tincan": 0.0,
                "status": "FAIL",
                "diagnostics": [{"rule": "gateway_dispatch", "message": str(exc)}],
            }

        choices = comp.get("choices") or []
        content = ""
        if choices and isinstance(choices[0], dict):
            msg = choices[0].get("message") or {}
            content = str(msg.get("content") or "")

        output_hash = _sha256_text(content)
        comp_id = str(comp.get("id") or "")
        is_sim = comp_id.startswith("sim-")

        if is_sim:
            cost_tincan = 0.0
        else:
            usage = comp.get("usage") or {}
            raw_cost_usd = comp.get("cost_usd")
            if raw_cost_usd is None:
                raw_cost_usd = usage.get("cost")
            cost_usd = float(raw_cost_usd or 0.0)
            cost_tincan = round(cost_usd * _CREDITS_PER_USD, 6)

        status = "PASS"
        diagnostics: List[Any] = []
        if kind == "verify" and not is_sim:
            candidate = _extract_verify_json_text(content)
            parsed: Any = None
            parse_err: Optional[str] = None
            try:
                parsed = json.loads(candidate)
            except Exception as exc:
                parse_err = f"Invalid JSON in verify response: {exc}"

            if parse_err is None:
                if not isinstance(parsed, dict):
                    parse_err = f"Expected JSON object in verify response, got {type(parsed).__name__}"
                else:
                    parsed_status = str(parsed.get("status", "")).strip().upper()
                    if parsed_status not in ("PASS", "FAIL"):
                        parse_err = f"Missing or invalid verify status '{parsed.get('status')}'"
                    else:
                        status = parsed_status
                        raw_diag = parsed.get("diagnostics")
                        if isinstance(raw_diag, list):
                            diagnostics = raw_diag

            if parse_err is not None:
                status = "FAIL"
                diagnostics = [{"rule": "verify_parse_error", "message": parse_err}]

        return {
            "output": content,
            "output_hash": output_hash,
            "cost_tincan": cost_tincan,
            "status": status,
            "diagnostics": diagnostics,
        }

    return _execute


__all__ = [
    "DEFAULT_SGL_GRAPH",
    "EDGE_KINDS",
    "NODE_KINDS",
    "NodePlan",
    "PlanResult",
    "ROUTING_MODES",
    "RUN_CHECKPOINT_SCHEMA",
    "RunResult",
    "SCHEMA_VERSION",
    "build_gateway_executor",
    "normalize_graph",
    "plan_graph",
    "resume_run",
    "run_graph",
]
