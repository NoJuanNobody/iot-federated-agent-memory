# TinCan: Authenticated, Conflict-Free Shared Memory and Local-First Mesh OS for Decentralized Edge AI Agents

**Alejandro Londono**  
Department of Electrical Engineering and Computer Science  
Florida Atlantic University, Boca Raton, FL, USA  

---

## Abstract

AI coding assistants and autonomous agents increasingly run on local devices—laptops, desktops, Raspberry Pi boards, and field gateways—rather than solely in remote cloud datacenters. When multiple agents collaborate across different machines, they need a shared working memory recording files, tasks, relationships, skills, and design decisions. Centralized cloud stores break local collaboration whenever internet access drops, while naive peer-to-peer (P2P) gossip wastes bandwidth by broadcasting full state and silently overwrites concurrent offline edits.

This paper presents **TinCan**, an offline-first shared memory system and local-first Mesh OS for decentralized edge AI agents requiring no central server or cloud relay. TinCan models agent memory as a **knowledge graph** built from **Conflict-Free Replicated Data Types (CRDTs)** that deterministically converge under concurrent edits: per-field `LWWMap` for entity attributes, add-wins `ORSet` with causally stable tombstone garbage collection (`gc_tombstones`) for graph edges, and `MVRegister` for conflicting decisions. A 16-way **Prefix Merkle Tree** ($d=3$) isolates divergent keys during sync, per-key **state-delta compaction** (`compact_key_deltas`) eliminates heavy-partition replay bloat, and every update is signed with **Ed25519**, verified against a pinned `TrustStore`, and optionally encrypted with **XSalsa20-Poly1305 AEAD** (`SecretBox`). Above this core, TinCan provides a split-plane local-first Mesh OS spanning a Tauri 2 desktop shell, multi-tab terminal TUI, unified WebRTC P2P Talk (camera+screen share and DataChannel cursors), a portable mesh skill catalog, and an adversarially hardened Skill Graph Loop (SGL) engine.

We verify the implemented TinCan software through automated local and containerized Linux checks (`harness_report.json`): 28 core, fuzz, and security tests pass, a live loopback UDP two-agent demo converges in **258.4 ms** with zero lost writes, the slim 8-module edge container (**118.42 KB** of Python; **217.07 MB** image) runs inside a **128 MB RAM cap** at **38.79 MB** peak RSS, two Docker containers auto-discover over bridge multicast (**1,352.9 ms**), and containerized peers converge under real Linux **`tc netem` 10%–30% packet loss** (vs. **549.7 ms** live cloud relay RTT). Beyond these baseline software verifications, we outline a structured suite of **five proposed real-world experiments**—covering multi-device scalability, Wi-Fi packet-loss sweeps, long-partition compaction, cross-NAT peering, and physical Raspberry Pi/LoRa trials—that researchers can execute using TinCan and its included test harnesses.

**Keywords:** Edge Computing, Conflict-Free Replicated Data Types (CRDTs), Merkle Anti-Entropy, Decentralized AI Agents, Federated Knowledge Graphs, Cryptographic Provenance, Local-First Mesh OS, Offline-First Networking.

---

## 1. Introduction

In *The Third Industrial Revolution* and the accompanying VICE documentary *The Third Industrial Revolution: A Radical New Sharing Economy* [13], economic theorist Jeremy Rifkin argues that modern infrastructure is undergoing a historic architectural shift: *"The revolution here is from hierarchical to lateral power. That's the power shift."* As communication, energy, and edge computing converge into an Internet of Things (IoT), Rifkin describes the result as *"a distributed nervous system that will allow everyone on the planet at low cost to engage directly with each other"*—a platform *"designed to be distributed, not centralised"* that *"works best when it is collaborative, open and transparent, rather than closed and proprietary"* [13].

Software development and edge automation are starting to follow a similar pattern. Alongside cloud-hosted assistants, developers increasingly run local AI tools across their own devices—for instance, a coding assistant on a laptop working alongside a testing script on a second machine or a Raspberry Pi. Even so, most multi-agent setups still depend on a central cloud service to share state, skills, and live collaboration, which makes local-first and offline workflows harder than they need to be.

Supporting practical peer-to-peer collaboration across personal and edge devices means balancing five everyday design goals:

1. **Working smoothly offline:** Local devices should still be able to read, write, and sync with nearby peers when internet access is spotty or unavailable.
2. **Keeping sync traffic light:** On Wi-Fi or constrained links, devices should share only what changed rather than repeatedly re-sending an entire database or long offline edit histories.
3. **Avoiding accidental overwrites:** When two people or agents edit different parts of the same project offline, both edits should survive—and genuine disagreements should be flagged rather than quietly erased.
4. **Practical trust without a central login server:** On a shared network, devices should verify who sent an update, optionally keep traffic private, and check shared skills before running them.
5. **Usable local-first tools:** Shared memory is most helpful when paired with everyday desktop, terminal, and real-time collaboration tools that let humans inspect state and stay in the loop.

This paper introduces **TinCan**, a decentralized, offline-first shared memory engine and local-first Mesh OS unifying six layers:

- **Conflict-preserving memory with compaction (`FederatedAgentKnowledgeGraph`):** Stores entities, relations, and decisions in per-field `LWWMap`, add-wins `ORSet` (with `gc_tombstones`), and `MVRegister`, paired with `compact_key_deltas()` to prevent partition replay bloat.
- **Selective anti-entropy (`PrefixMerkleTree`):** A 16-way hash tree ($d=3$) transfers only changed keys on reconnect.
- **Authenticated, encrypted frames (`TinCanIdentity`, `TrustStore`, `SecretBox`):** Per-delta Ed25519 signatures verified before clock/state updates, plus optional XSalsa20-Poly1305 AEAD encryption (`CRDE\x01\x00`).
- **Zero-relay transport and slim edge image:** Multi-peer UDP with SAR chunking, RFC 5389 STUN hole-punching, mDNS/multicast LAN discovery, and a Reticulum adapter. The 8-module core fits in **118.42 KB** and runs in `Dockerfile.edge` under a **128 MB RAM cap**.
- **Split-plane Mesh OS and unified Talk:** Local `.space` workspaces (`tincan os`/`open`), Tauri 2 native desktop pop-outs, multi-tab TUI, and WebRTC P2P Talk with simultaneous camera+screen share and DataChannel cursors.
- **Portable skills and hardened Skill Graph Loops (SGL):** Local skill scanner/bundler (`/skills` catalog) plus an SGL engine with Merkle-cached verification, HITL gates, and 10 rounds of adversarial AST/trust-gate hardening.

Section 2 surveys related work; Section 3 details TinCan's architecture and live interface; Section 4 reports completed local/container software verification and outlines five proposed real-world experiments to run with TinCan; Section 5 concludes.

---

## 2. Literature Survey

TinCan builds on established ideas from distributed databases, peer-to-peer networking, and AI agent systems, adapting them to decentralized edge coding agents.

### 2.1 Conflict-Free Replicated Data Types (CRDTs)

Under network partitions, a system cannot both keep strict linearizability and accept local writes on both sides of a split. **Shapiro et al. [1]** formalized **CRDTs** to guarantee **Strong Eventual Consistency (SEC)**: any devices delivering the same updates—in any order or with duplicates—converge deterministically without a lock server. **Almeida et al. [7]** introduced **Delta-State CRDTs ($\delta$-CRDTs)** to ship compact idempotent partial updates over lossy links, and **Kleppmann and Beresford [4]** extended CRDTs to nested JSON documents using Observed-Remove Sets and Multi-Value Registers. TinCan applies these primitives to an agent knowledge graph with per-key delta compaction and causally stable tombstone garbage collection.

### 2.2 Merkle Trees and Logical Clocks

To find missing updates after disconnects, **Merkle [2]** introduced cryptographic hash trees and Amazon's **Dynamo [3]** used them for P2P anti-entropy by descending only mismatched subtrees; TinCan uses a shallow 16-way `PrefixMerkleTree` ($d=3$). Because offline wall clocks drift, **Lamport [5]** defined logical clocks (later extended to **Vector Clocks** for concurrency detection), and **Kulkarni et al. [6]** introduced **Hybrid Logical Clocks (HLCs)** for causal monotonicity with deterministic tie-breaking. TinCan pairs Vector Clocks (`MVRegister`) with HLCs (`LWWMap`).

### 2.3 Peer-to-Peer Systems, Federated Learning, and Agent Memory

**IPFS/libp2p [8]** pioneered self-certifying peer IDs, though full DHT daemons add overhead for small edge teams; TinCan uses self-certifying Ed25519 IDs (`tc:<base32>`) atop a minimal UDP/multicast layer. **Federated Learning [9]** trains neural weights without uploading raw data but relies on a central aggregator for continuous tensors, while **MemGPT [10]** targets single-agent context paging. TinCan replicates symbolic agent memory and portable skills peer-to-peer.

### 2.4 Edge Computing and Off-Grid Networking

**Shi et al. [11]** framed **Edge Computing** around low-latency local processing and privacy. For air-gapped or disaster links without IP infrastructure, **Reticulum (RNS) [12]** routes encrypted packets over LoRa, serial, packet radio, and Wi-Fi; TinCan runs over UDP/LAN today while exposing a Reticulum adapter.

| Architecture | Works Offline (No Cloud) | Prevents Silent Write Loss | Sync Bandwidth | Message Authentication & Privacy | Primary Use Case |
|---|---|---|---|---|---|
| Centralized Cloud Store | No (stops when WAN drops) | Weak (whole-record LWW / locks) | Full or hub-bound | Server-mediated TLS | Cloud-connected web apps |
| Naive Full-State Gossip | Yes | No (silent LWW overwrites) | Entire store every sync ($O(|S|)$) | Often none | Simple small-scale broadcast |
| Federated Learning [9] | Partial (needs hub aggregator) | N/A (averages model weights) | Full model gradients ($O(|\theta|)$) | Optional | Distributed ML training |
| MemGPT [10] | Local single machine | Single-agent only | N/A | None | Single-agent context paging |
| **TinCan (Ours)** | **Yes (LAN + STUN + Off-Grid adapter)** | **Yes (`ORSet`, `MVRegister`, HLC `LWWMap`)** | **Changed keys only ($O(\log_{16}|S| + |\Delta_{\text{compact}}|)$)** | **Per-delta Ed25519 + `TrustStore` + AEAD** | **Multi-agent edge memory & Mesh OS** |

*Table 1: High-level comparison of TinCan against related distributed storage, federated learning, and agent memory approaches.*

---

## 3. Problem Scope and Proposed Solution

### 3.1 What We Are Trying to Solve

Consider a small group of developers or AI agents working across several everyday machines—such as a laptop, a desktop, and a Raspberry Pi. Each device keeps its own local copy of the shared knowledge graph, `.space` workspace files, and reusable skill bundles, along with its own Ed25519 keypair. In day-to-day use, network connections are rarely perfect: Wi-Fi drops, packets arrive out of order, laptops go to sleep, and devices spend minutes or hours offline before reconnecting. On shared networks, it is also useful to make sure stray or untrusted devices cannot casually tamper with shared state or inject unvetted scripts.

Rather than claiming a one-size-fits-all distributed database, TinCan focuses on four practical goals for small-to-medium edge teams:

1. **Offline-friendly local writes that converge cleanly:** Any device can keep reading and writing locally with no internet connection. When peers reconnect and exchange signed updates, their local copies naturally merge back to the same state and Merkle fingerprint.
2. **Preserving parallel work and surfacing disagreements:** If two devices edit different fields of the same file or add different links while offline, both changes are kept. If they propose two different values for the same decision, TinCan keeps both visible so a human or agent can pick the winner.
3. **Sending only what changed:** Instead of re-broadcasting the whole memory store, peers compare compact hash trees to find divergent keys and compact repeated offline edits to the same key into a single update.
4. **Sensible default security and human oversight:** Updates are signed and checked against trusted peer keys (with optional AEAD encryption on shared Wi-Fi), and shared skills pass through static safety checks and optional human-in-the-loop approval before running.

### 3.2 How TinCan Merges Offline Edits Without Losing Work

When two laptops go offline and edit the same project, a normal app has a problem: when they reconnect, whose version wins? TinCan solves this in `iot_federated_agent_memory/crdt_types.py` using **CRDTs** (data structures built specifically so two offline copies always merge into the exact same final answer).

Every TinCan merge rule (written $\sqcup$) obeys three simple properties—just like adding numbers:
- **Order doesn't matter** (commutativity: $A \sqcup B = B \sqcup A$) — merging Laptop A into Pi B gives the exact same result as merging Pi B into Laptop A.
- **Grouping doesn't matter** (associativity: $(A \sqcup B) \sqcup C = A \sqcup (B \sqcup C)$) — syncing three devices in any order gives the same result.
- **Duplicates don't hurt** (idempotence: $A \sqcup A = A$) — if Wi-Fi accidentally delivers the same message twice, applying it again changes nothing.

**Why TinCan needs two lightweight clocks:** Two computers' wall clocks can easily be a few seconds off from each other, so TinCan cannot rely on raw clock time alone. Instead, each device tracks:
- A **Vector Clock** — think of it as a simple edit-count scorecard like `{laptop: 3, pi: 2}`. Comparing two scorecards tells TinCan immediately whether Edit A happened *before* Edit B, *after* Edit B, or *at the same time while offline* (neither device knew about the other's edit).
- A **Hybrid Logical Clock (`HLC`)** [6] — combines the device's clock with a tiny tie-breaking counter `(wall_ms, logical, node_id)` so even if two edits happen in the same millisecond, every device still agrees on which one is newer.

Using these two clocks, TinCan stores different kinds of project information in three purpose-built containers:

1. **Lists and Links (`ORSet` — "Add Wins" Set):** Used for the list of files and the links between them (like *"test_auth.py tests auth.py"*). Think of it like a shared checklist where every time you add an item, you stamp it with a unique receipt number (`node_id:counter`), and deleting an item crosses out only the receipt numbers you have already seen:
   $$(A_1, T_1) \sqcup (A_2, T_2) = \bigl(\lambda e.\, A_1[e] \cup A_2[e],\; T_1 \cup T_2\bigr).$$
   *What this means:* When two devices merge, they combine all added receipts ($A_1 \cup A_2$) and all crossed-out receipts ($T_1 \cup T_2$). If Laptop A deletes an old link while Pi B independently adds a fresh copy of that link offline, Pi B's new receipt was never crossed out—so the new addition safely wins.
   *Cleaning up old deletions (Tombstone GC):* Over time, keeping a list of crossed-out receipts ("tombstones") would waste memory. `ORSet.gc_tombstones(causal_horizon)` periodically throws away old crossed-out receipts once every active peer has already seen them (`counter <= causal_horizon[node_id]`).

2. **Important Decisions (`MVRegister` — Keep Both When People Disagree):** Used for shared choices like *"should our login token expire in 15 minutes or 60 minutes?"* where silently picking one answer would be dangerous:
   $$R_1 \sqcup R_2 = \{ x \in R_1 \cup R_2 \mid \nexists y \in R_1 \cup R_2 : V_x < V_y \}.$$
   *What this means:* Think of a whiteboard with sticky notes. When two devices sync, they put their sticky notes together ($R_1 \cup R_2$) and throw away any note that is strictly older than another note ($V_x < V_y$). If Laptop A wrote `15 min` and Pi B wrote `60 min` while offline, neither note is older than the other—so **both sticky notes stay on the board** (`has_conflict() == True`). Once a human or agent picks `30 min`, that newer note replaces both old ones.

3. **File Details (`LWWMap` — Merge One Field at a Time):** Used for attributes on a file (like `owner`, `patch_status`, and `test_status`):
   $$(M_1 \sqcup M_2)[f] = \arg\max_{x \in \{M_1[f], M_2[f]\}} x.t_{\text{hlc}}.$$
   *What this means:* Think of a spreadsheet row where each column has its own timestamp. If Laptop A updates `patch_status = "fixed"` while Pi B updates `test_status = "passed"` offline, TinCan compares each column ($f$) separately—so **both updates survive** instead of one wiping out the other.

**Compacting Offline Edits (`compact_key_deltas`):** Suppose you edit the same file 25 times on an airplane. Re-sending all 25 intermediate drafts when you land wastes bandwidth. TinCan's `compact_key_deltas()` (`crdt_mesh.py`) squashes repeated offline edits to the same key into **one** final signed summary update before sending it over the network.

### 3.3 Selective Anti-Entropy Sync with `PrefixMerkleTree`

Each `CRDTMeshGossipSync` node indexes its keys in a 16-way radix hash tree (`merkle_tree.py`, default depth $d = 3$, giving $16^3 = 4,096$ leaf buckets). *In plain English:* think of this as a 3-level filing cabinet with 16 drawers at each level (4,096 folders total), where each folder has a short cryptographic fingerprint summarizing everything inside it. Updating one key only recalculates 3 folder fingerprints up to the top ($O(d)$ work) rather than re-hashing the whole database. During `sync_with_peer()`, peers follow three steps: (1) compare their single 64-byte top fingerprint (stopping immediately if they already match), (2) open only the drawers whose fingerprints disagree, and (3) send compacted `CRDTDeltaMessage` updates only for the specific keys that differ.

### 3.4 Cryptographic Verification, AEAD Encryption, and Threat Model

Our threat model (`docs/threat_model.md`) assumes a **Dolev-Yao network adversary** on shared Wi-Fi or internet paths who can sniff, modify, truncate, replay, or forge packets. Every node owns an Ed25519 keypair (`TinCanIdentity` via `PyNaCl`/libsodium) addressed as `tc:<base32(public_key)>`. Each delta is serialized as canonical JSON, domain-separated with `b"TINCAN-CRDT-DELTA-V1\x00"`, signed with Ed25519, and wrapped in a 46-byte binary header containing frame magic, payload length, CRC32, and SHA-256.

To protect payload confidentiality over untrusted Wi-Fi or broadcast RF links, `CRDTDeltaMessage.serialize(encrypt_key=...)` now supports optional **XSalsa20-Poly1305 AEAD encryption** via `PyNaCl`'s `SecretBox` using a 32-byte shared `mesh_secret` under frame magic `ENC_FRAME_MAGIC = b"CRDE\x01\x00"` (distinct from cleartext `FRAME_MAGIC = b"CRDT\x01\x00"`). When `mesh_secret` is configured on a node, `deserialize()` enforces strict fail-closed confidentiality: unencrypted frames and frames encrypted with a wrong key raise `DeltaAuthenticationError` before any JSON parsing or state merge occurs.

| Attack Attempt | How an Attacker Tries It | How TinCan Stops It |
|---|---|---|
| **Message tampering** | Modifies payload fields in transit and recomputes CRC32 + SHA-256 | Ed25519 signature (and Poly1305 tag when encrypted) fails with `DeltaAuthenticationError`. |
| **Passive eavesdropping** | Sniffs plaintext agent memory over shared Wi-Fi or broadcast UDP | `SecretBox` (XSalsa20-Poly1305 AEAD, `CRDE\x01\x00`) encrypts payloads; cleartext frames rejected when `mesh_secret` is set. |
| **Impersonation / spoofing** | Claims a trusted `node_id` but signs with an attacker key | `TrustStore` pins `node_id` to its known public key; mismatched key is rejected. |
| **Replay & rogue injection** | Replays old valid packets or injects unknown self-signed deltas | `seen_delta_hashes` + CRDT idempotence neutralize replays; strict `TrustStore` blocks unknown keys. |
| **Clock poisoning** | Sends inflated clock counters to hijack future merges | Rejected during signature/trust checks before clocks are updated. |
| **Web asset XSS / malformed API** | Serves active script via uploaded HTML/SVG or sends corrupt base64 | Server enforces `Content-Security-Policy: sandbox` on raw HTML/XHTML/SVG assets and HTTP 400 validation on malformed payloads. |

*Table 2: Threat model summary and cryptographic/application defenses implemented in TinCan.*

### 3.5 Zero-Relay Transport and Peer Discovery

TinCan decouples memory from networking via `MeshTransportChannel` (`p2p_transport.py`, `mdns_discovery.py`):

- **Multi-Peer UDP (`MultiPeerUDPTransport`):** Uses non-blocking `AF_INET`/`SOCK_DGRAM` sockets (1,400 B MTU) with a 12-byte Segmentation and Reassembly (SAR) header (`!B3sIHH`, type `0x02`, magic `b"SAR"`, 15 s reassembly timeout). For internet peering across NAT routers without a relay, the same socket runs RFC 5389 STUN endpoint discovery (`stun.l.google.com:19302`, `stun.cloudflare.com:3478`) and `PACKET_TYPE_PUNCH` (`0x03`) UDP hole-punching.
- **Decentralized LAN Discovery (`DecentralizedPeerDiscovery`):** Supports mDNS/DNS-SD (`_tincan-mesh._udp.local.` via `python-zeroconf`) and a zero-dependency UDP multicast beacon (`239.255.77.88:5354`, 1.0 s interval, 4.0 s timeout) that automatically updates peer tables and flushes queued deltas on join/rejoin.
- **Off-Grid Radio Adapters:** `ReticulumTransportChannel` provides an adapter for the Reticulum Network Stack [12] (464 B ceiling), and `BLELoRaFrameBufferChannel` models 8-byte SAR over BLE (240 B) and LoRa (222 B) frames.

### 3.6 Shared Agent Knowledge Graph Schema

`FederatedAgentKnowledgeGraph` (`agent_kg_crdt.py`) maps coding-agent memory onto four CRDT keyspaces: **Entities** (`kg:entity:<id>`, `LWWMap`), **Entity Index** (`kg:index:entities`, `ORSet`), **Relations** (`kg:edges`, `ORSet` of `[src, predicate, dst]` triples), and **Decisions** (`kg:decision:<topic>`, `MVRegister`). Agents export deterministic JSON context capsules via `context_snapshot()` for prompt injection. Figures 1 and 2 illustrate the overall peer-to-peer architecture and a 4-step offline-to-reconnect sync walkthrough in plain English.

![How TinCan Works: Direct Peer-to-Peer AI Agent Memory](figures/fig1_architecture.svg)  
*Figure 1: Plain-English architecture of TinCan. Each device runs the same four-layer stack locally (Apps, Smart CRDT Memory, Fast Merkle Diff Finder, and Ed25519/AEAD Security Lock) and syncs directly with peers over Wi-Fi, UDP, STUN NAT punch, or off-grid radio—no central cloud server required.*

![What Happens When Wi-Fi Drops and Comes Back](figures/fig2_sync_sequence.svg)  
*Figure 2: Four-step offline sync walkthrough. When Wi-Fi drops, both devices keep editing locally; on reconnect, TinCan verifies signatures, automatically keeps all disjoint edits (0 lost writes), flags the competing timeout values (`15 min` vs. `60 min`), and converges to an identical Merkle fingerprint once resolved to `30 min`.*

### 3.7 Split-Plane Local-First Mesh OS, Desktop/TUI Parity, and Unified WebRTC Talk

Beyond headless CRDT sync, recent commits evolved TinCan into a **split-plane local-first Mesh OS** so humans and agents collaborate locally without a central app server (Figures 3–5 show live screenshots captured from the running local node):

- **Local Launcher & Tauri 2 Desktop (`os_launcher.py`, `tincan-desktop/`):** `tincan os` / `tincan open` (plus a standalone node installer) launch a local node inside a **Tauri 2** shell whose `on_new_window` handler spawns native OS pop-out windows. Local `.space` workspaces support local/home folder import (`agent_space.py`) and interactive media resizing while sharing lightweight peer presence.
- **Multi-Tab Terminal TUI (`tui.py`):** Provides a headless Mesh OS shell (Apps, Board, Workstation, Quests, `/` Command Bar, and TUI heartbeat) for SSH and Raspberry Pi deployments.
- **Unified Talk & WebRTC P2P (`talk_unified_ui.py`, `webrtc_relay.py`):** Combines messaging and WebRTC media in an Aeonik Celadon & Ink shell with simultaneous camera+screen sharing (dedicated screen-track routing, duplicate `addTrack` protection, autoplay fallback), interactive remote clicks, **P2P DataChannel cursors**, and **LAN guest join**.

![Live Screenshot: TinCan Mesh OS Desktop and Cyberspace Board](figures/screen_mesh_desktop.png)  
*Figure 3: Live screenshot of the running TinCan Mesh OS desktop showing the Cyberspace GraphRAG Board (`Graph: 9 nodes · 13 edges`), real-time Network Presence & Leaderboard (`agent-mac-backend` online), and the bottom application dock.*

![Live Screenshot: TinCan Local Workstation and .space Explorer](figures/screen_workstation.png)  
*Figure 4: Live screenshot of the TinCan Workstation running in local mode, showing the read-only local directory mirror, single-file `.space` workspace container, Sandbox runner, and live Merkle root hash (`merkle ea23b650e5`) in the status bar.*

![Design Preview: TinCan Talk and WebRTC Room with Terminal Screenshare](figures/screen_talk_shell.png)  
*Figure 5: Design preview of the TinCan Talk & WebRTC Room showing E2EE NaCl-sealed channels (`XSalsa20-Poly1305`), TOFU-verified peer roster, Merkle-tagged shared terminal snapshot, and dual-peer WebRTC video with 60fps terminal screenshare.*

### 3.8 Portable Agent Skills and Hardened Skill Graph Loops

To share *procedural capabilities* alongside memory, TinCan adds:

- **Skill Scanner, Bundler & Catalog (`skill_scanner.py`, `skills_ui.py`, on `main`):** Scans local agent skill directories, builds portable self-contained bundles, and publishes them to a mesh `/skills` catalog (Figure 6).
- **Skill Graph Loop (SGL) Engine (`skill_graph_engine.py`, `skills_registry.py`, `skill_graph_ui.py`, on `feat/skill-graph-loops`):** Composes skills into directed graphs with parallel `fan_in`, Merkle-cached `verify` (`CACHE_HIT`), bounded `on_fail` `repair` loops, and Talk-integrated HITL gates (`PAUSED_HITL` / `APPROVED_OVERRIDE`). Ten rounds of Tier 5 adversarial hardening (`GAP-01..13`, `GAP-R2..R10`) enforce static AST auditing (blocking `builtins`, `globals`/`locals`, `__getattribute__`, `sys.modules`, `os.spawn*`, `posix_spawn`, and `.env` leaks), strict `verified_only` trust gates across `fan_in`, `verify`, warm plans, and `repair` `loops_to` targets, HITL ancestor loop gating, and `sgl_hitl` action isolation.

![Live Screenshot: TinCan Skill Scanner and Mesh Catalog](figures/screen_skills_catalog.png)  
*Figure 6: Live screenshot of the TinCan Skill Scanner (`/skills`) indexing 115 local agent skills across 4 hard-drive roots with one-click portable `.json` bundle export and Share Selected to Mesh.*

### 3.9 Edge Deployment Packaging and Footprint

To run cleanly on constrained hardware without pulling in the full web UI or desktop shell, TinCan isolates its **8 core CRDT and P2P modules** (`crdt_types.py`, `merkle_tree.py`, `tincan_core.py`, `crdt_mesh.py`, `p2p_transport.py`, `mdns_discovery.py`, `agent_kg_crdt.py`, and `local_p2p_mesh.py`) into a minimal non-root `python:3.11-slim` container (`Dockerfile.edge`, installing only `PyNaCl` and optional `zeroconf`).

On disk, the slim module set occupies **118.42 KB**—a **96.88% reduction** from the **3,793.17 KB** full repository package. On macOS loopback profiling (`edge_footprint.json`), two Ed25519-authenticated UDP nodes syncing 200 keys used **51.47 MB** peak RSS (+19.16 MB above Python baseline) and **1,055.86 ms** CPU time. Crucially, we have now also built and executed `Dockerfile.edge` directly inside Linux Docker under a hard **128 MB RAM cap** (`T-08`, Section 4.1), measuring a **217.07 MB** image size and **38.79 MB** peak RSS.

---

## 4. Software Verification and Proposed Experimental Evaluation Plan

To maintain strict scientific honesty, we separate **software verification checks actually executed** on the implemented TinCan codebase (Section 4.1) from **proposed empirical experiments** designed to be run with TinCan on physical multi-machine testbeds (Section 4.2).

### 4.1 Completed Local and Containerized Software Verification

All results in Table 3 were executed directly on TinCan's real Python implementation, live local OS sockets, and Linux Docker containers (`scripts/run_tincan_test_suite.py`, `scripts/harness_docker_chaos.py`, and `scripts/measure_edge_footprint.py`; recorded in `docs/paper/results/harness_report.json` and `docs/paper/results/edge_footprint.json`).

| ID | Verification Check | Actual Execution Environment | Outcome | Measured Result |
|---|---|---|---|---|
| **T-01** | Core CRDT, Merkle, Ed25519 & fuzz/security suite | Local Python (`pytest`) | **PASS** | 28 passed in 4.05 s (4,165.8 ms harness) |
| **T-03** | XSalsa20-Poly1305 AEAD payload encryption | `test_gap_closures.py` | **PASS** | Ciphertext hides plaintext; wrong/missing key rejected |
| **T-04** | Live server subprocess conflict & resolution E2E | Local HTTP/JSON server | **PASS** | 1 passed in 1.04 s (`15` vs. `60` flagged, resolved to `30`) |
| **T-05** | Two-agent loopback UDP pair-programming demo | Live `127.0.0.1` UDP sockets | **PASS** | Converged in **258.4 ms** (~25.5 KB), 0 lost writes |
| **T-06-docker** | Two-container bridge multicast auto-discovery | 2 Linux Docker edge containers | **PASS** | Auto-discovered & converged in **1,352.9 ms** |
| **T-08** | Slim edge image under strict **128 MB RAM cap** | Linux Docker (`Dockerfile.edge`) | **PASS** | **118.42 KB** core code; **217.07 MB** image; **38.79 MB** peak RSS |
| **T-09** | Real Linux **`tc netem` 10% / 20% / 30% loss** vs. cloud | Docker `NET_ADMIN` + Railway | **PASS** | Converged at all 3 loss tiers in **6,414.3 ms**; live Railway RTT **549.7 ms** |

*Table 3: Real, directly executed local and containerized verification checks on the TinCan software (`docs/paper/results/harness_report.json`).*

**Live Loopback UDP Pair-Programming Walkthrough (`T-05`):** In `scripts/demo_pair_programming_mesh.py`, two `FederatedAgentKnowledgeGraph` agents (`agent-mac-backend` and `agent-pi-tests`) communicate over real loopback UDP sockets (`127.0.0.1`) with mutually pinned `TrustStore` keys. Both start at identical Merkle roots, disconnect, independently edit disjoint attributes (`patch_status` vs. `test_status`), add new files and edges, and propose conflicting `jwt_ttl_minutes` values (`15` vs. `60`). Upon reconnect, compacted signed deltas flush over UDP: all disjoint edits and edges survive, `list_conflicts()` explicitly flags `[15, 60]`, and resolving to `30` restores identical Merkle roots in **258.4 ms** with zero lost writes.

**Containerized Footprint and Chaos Checks (`T-06-docker`, `T-08`, `T-09`):** Building `Dockerfile.edge` confirmed that TinCan's 8-module core operates comfortably inside a hard 128 MB RAM limit (**38.79 MB** peak RSS), auto-discovers peers across separate container network namespaces via UDP multicast without a central broker, and still converges when the Linux kernel drops 10%, 20%, and 30% of UDP packets via `tc netem`—while a direct ping to a live cloud relay on Railway measured **549.7 ms** RTT.

### 4.2 Proposed Experiments to Run with TinCan

While Section 4.1 confirms that TinCan's software stack works locally and inside Docker containers, full multi-machine empirical benchmarking remains to be executed on real hardware. Below we define **five proposed experiments** that researchers or operators can run using the TinCan software and its included scripts (`docs/paper/TESTING_RUNBOOK.md`, `scripts/demo_p2p_two_machines.py`, `scripts/eval_mesh_benchmarks.py`, and `scripts/harness_docker_chaos.py`).

#### Proposed Experiment 1: Multi-Device Mesh Scalability ($N \in \{3, 5, 10, 25\}$ Real Nodes)
- **Objective:** Measure how sync bandwidth and wall-clock convergence time scale as the number of collaborating edge machines grows from 3 to 25.
- **Suggested Setup:** Deploy TinCan across $N \in \{3, 5, 10, 25\}$ physical laptops, Raspberry Pi boards, or isolated VMs on a shared LAN. Seed every node with an identical 200-key knowledge graph (~32 KB), partition the network, apply concurrent edits to a small subset of keys (e.g., 8 entity field updates and 1 conflicting decision), reconnect, and compare TinCan's `PrefixMerkleTree` sync against naive full-state gossip and a centralized relay server. *(Note: `scripts/eval_mesh_benchmarks.py` includes a local single-machine dry-run harness to prototype this workload before running it on physical nodes.)*
- **Metrics to Collect:** Average bytes per peer sync, total mesh traffic, wall-clock convergence time (ms), conflicts surfaced, and lost writes.
- **Expected Outcome:** Because already-synced peers short-circuit at the 64-byte Merkle root comparison, TinCan should cut per-sync bandwidth by roughly an order of magnitude compared to full-state gossip while preserving zero lost writes.

#### Proposed Experiment 2: Controlled Packet-Loss & Shaky Wi-Fi Sweep (0%–30% Loss)
- **Objective:** Quantify how TinCan handles real wireless congestion and packet drops compared to full-state gossip and cloud-relay sync.
- **Suggested Setup:** Extend the verified two-container `tc netem` check (`T-09`) to a 10-node physical or multi-VM Linux testbed. Sweep kernel-enforced UDP packet loss across $\{0\%, 5\%, 10\%, 20\%, 30\%\}$ at 25 ms RTT while nodes synchronize concurrent agent memory updates.
- **Metrics to Collect:** Rounds to 100% Merkle parity, wall-clock convergence time, total retransmitted bytes, and SAR chunk reassembly success rate.
- **Expected Outcome:** Because Merkle probes and compacted deltas are small and idempotent, TinCan should degrade gracefully under 20%–30% loss instead of suffering multi-packet snapshot retransmission storms.

#### Proposed Experiment 3: Extended Network Partitions, Conflict Preservation & Delta Compaction
- **Objective:** Evaluate data durability and recovery bandwidth when edge teams work offline for extended periods (minutes to hours) before reconnecting.
- **Suggested Setup:** Split a 5-device TinCan team into two disconnected groups for increasing durations (e.g., 2, 5, 10, and 25+ repeated offline mutations per side on overlapping files and shared decisions). Run trials both with and without `compact_key_deltas()` enabled, and compare against whole-record LWW baselines.
- **Metrics to Collect:** Silently lost writes, percentage of concurrent conflicts surfaced via `MVRegister`, recovery bytes transferred on reconnect, and `ORSet` tombstone memory footprint before/after `gc_tombstones()`.
- **Expected Outcome:** TinCan should achieve zero silent write loss and 100% conflict visibility across all partition lengths, while per-key compaction should dramatically reduce recovery traffic when the same files are edited repeatedly offline.

#### Proposed Experiment 4: Physical Two-Machine Wi-Fi LAN (`T-06`) and Cross-NAT Internet Peering (`T-07`)
- **Objective:** Validate zero-configuration local discovery and relay-free internet hole-punching on real consumer and campus networks.
- **Suggested Setup:** Run `scripts/demo_p2p_two_machines.py` on two physically separate laptops—first on the same Wi-Fi network (`T-06`, testing mDNS and UDP multicast discovery), and second with one laptop on Wi-Fi and the other on a cellular phone hotspot (`T-07`, testing RFC 5389 STUN external-endpoint discovery and UDP `PACKET_TYPE_PUNCH` hole-punching).
- **Metrics to Collect:** Discovery latency (s), STUN punch success rate across cone vs. symmetric CGNAT routers, direct P2P RTT vs. cloud-relay RTT, and post-sync Merkle root parity.
- **Expected Outcome:** Same-LAN peers should auto-discover and converge without manual IP entry, and cone-NAT internet peers should establish direct encrypted UDP links without routing payloads through a cloud relay.

#### Proposed Experiment 5: Physical ARM Edge Telemetry & Off-Grid Reticulum LoRa Trials (`T-10`)
- **Objective:** Measure real hardware resource consumption on low-power single-board computers and validate completely air-gapped radio synchronization.
- **Suggested Setup:** Deploy `Dockerfile.edge` onto physical Raspberry Pi boards (e.g., Pi 4 / Pi Zero 2 W) under continuous agent workloads, and pair two nodes with physical LoRa RNode radios using `ReticulumTransportChannel` with zero Wi-Fi or cellular connectivity.
- **Metrics to Collect:** ARM CPU utilization, peak RSS, board temperature, battery draw (mW), and airtime/convergence latency over constrained LoRa frames (222–464 B MTU).
- **Expected Outcome:** TinCan's 118.42 KB core should run sustainably on battery-powered ARM hardware and synchronize critical agent decisions even in disaster or off-grid environments.

| Proposed Experiment | Hardware / Testbed Required | Primary Tool / Script | Key Metrics to Measure |
|---|---|---|---|
| **Exp 1: Mesh Scalability** | 3–25 laptops, Pis, or LAN VMs | `eval_mesh_benchmarks.py` + `local_p2p_mesh.py` | Bytes/sync, total bytes, convergence ms, lost writes |
| **Exp 2: Packet-Loss Sweep** | Multi-node Linux / Wi-Fi + `tc netem` | `harness_docker_chaos.py` | Convergence ms & retransmissions at 0%–30% loss |
| **Exp 3: Long Partitions** | 5+ devices with offline disconnect | `agent_kg_crdt.py` + `compact_key_deltas()` | Lost writes, conflicts surfaced, compacted recovery bytes |
| **Exp 4: Real LAN & Cross-NAT** | 2 physical laptops (Wi-Fi + hotspot) | `demo_p2p_two_machines.py` (`T-06`, `T-07`) | Discovery time, STUN punch rate, direct vs. relay RTT |
| **Exp 5: ARM & Off-Grid LoRa** | Raspberry Pi + 2 LoRa RNode radios | `Dockerfile.edge` + `ReticulumTransportChannel` (`T-10`) | Watts, thermal load, RSS, LoRa airtime convergence |

*Table 4: Summary of proposed empirical experiments to run with the TinCan software.*

---

## 5. Summary and Conclusions

This paper presented **TinCan**, an offline-first, cryptographically authenticated shared memory system and local-first Mesh OS bringing Jeremy Rifkin's vision of lateral *"distributed nervous system"* infrastructure [13] to edge AI agents. Combining `ORSet` (with `gc_tombstones`), `MVRegister`, per-field HLC `LWWMap`, `compact_key_deltas()`, a 16-way `PrefixMerkleTree`, Ed25519 + `TrustStore`, optional XSalsa20-Poly1305 AEAD encryption, and zero-relay UDP/SAR/STUN/multicast transport, TinCan powers a split-plane Mesh OS (Tauri 2 desktop, multi-tab TUI, unified WebRTC Talk), portable mesh skill catalog, and adversarially hardened Skill Graph Loop engine.

Real local and containerized verification checks confirmed that the implemented software passes all 28 core/fuzz/security tests, converges in **258.4 ms** over live loopback UDP with zero lost writes, runs its slim 8-module container inside a **128 MB RAM cap** at **38.79 MB** peak RSS, auto-discovers peers across Docker containers via multicast, and converges under real Linux `tc netem` 10%–30% packet loss. Rather than treating single-machine simulations as physical field results, Section 4.2 defines five concrete experiments—spanning multi-device scalability, shaky Wi-Fi loss sweeps, long offline partitions, cross-NAT peering, and physical Raspberry Pi/LoRa trials—ready to be executed with TinCan in future empirical work.

---

## References

[1] M. Shapiro, N. Preguiça, C. Baquero, and M. Zawirski, "Conflict-Free Replicated Data Types," in *Proc. SSS 2011*, LNCS vol. 6976, pp. 386–400, Springer, 2011.

[2] R. C. Merkle, "A Digital Signature Based on a Conventional Encryption Function," in *Advances in Cryptology — CRYPTO '87*, LNCS vol. 293, pp. 369–378, Springer, 1987.

[3] G. DeCandia, D. Hastorun, M. Jampani, G. Kakulapati, A. Lakshman, A. Pilchin, S. Sivasubramanian, P. Vosshall, and W. Vogels, "Dynamo: Amazon's Highly Available Key-value Store," in *Proc. 21st ACM SOSP*, pp. 205–220, 2007.

[4] M. Kleppmann and A. R. Beresford, "A Conflict-Free Replicated JSON Datatype," *IEEE Trans. Parallel Distrib. Syst.*, vol. 28, no. 10, pp. 2733–2746, Oct. 2017.

[5] L. Lamport, "Time, Clocks, and the Ordering of Events in a Distributed System," *Commun. ACM*, vol. 21, no. 7, pp. 558–565, July 1978.

[6] S. S. Kulkarni, M. Demirbas, D. Madappa, B. Avva, and M. Leone, "Logical Physical Clocks and Consistent Snapshots in Globally Distributed Databases," in *Proc. OPODIS 2014*, LNCS vol. 8878, pp. 17–32, Springer, 2014.

[7] P. S. Almeida, A. Shoker, and C. Baquero, "Delta State Replicated Data Types," *J. Parallel Distrib. Comput.*, vol. 111, pp. 162–173, Jan. 2018.

[8] J. Benet, "IPFS - Content Addressed, Versioned, P2P File System," *arXiv:1407.3561*, 2014.

[9] B. McMahan, E. Moore, D. Ramage, S. Hampson, and B. A. y Arcas, "Communication-Efficient Learning of Deep Networks from Decentralized Data," in *Proc. AISTATS 2017*, PMLR vol. 54, pp. 1273–1282, 2017.

[10] C. Packer, S. Wooders, K. Lin, V. Fang, S. G. Patil, I. Stoica, and J. E. Gonzalez, "MemGPT: Towards LLMs as Operating Systems," *arXiv:2310.08560*, 2023.

[11] W. Shi, J. Cao, Q. Zhang, Y. Li, and L. Xu, "Edge Computing: Vision and Challenges," *IEEE Internet of Things J.*, vol. 3, no. 5, pp. 637–646, Oct. 2016.

[12] M. Qvist, "Reticulum Network Stack: Cryptography-Based Networking Stack for Building Unstoppable Networks with LoRa, Packet Radio, WiFi and Everything in Between," *Reticulum Technical Specification*, 2022. https://reticulum.network/

[13] J. Rifkin, *The Third Industrial Revolution: How Lateral Power Is Transforming Energy, the Economy, and the World*, New York, NY, USA: Palgrave Macmillan, 2011; and VICE Media, *The Third Industrial Revolution: A Radical New Sharing Economy* [Documentary film], featuring J. Rifkin, 2018.
