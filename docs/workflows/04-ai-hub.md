# AI Hub, LangGraph Routing & Arena Duels

> Target Window: `win-ai-home`

**AI Hub (`#win-ai-home`)** is the central command deck for all AI workflows in TinCan Mesh OS — unifying the **`tincan ask`** command bar, **hardware-aware LangGraph routing**, **ad-earned Token Vault credits**, and **AI Brain Arena** duels.

## 1. Unified `tincan ask` Command Bar

At the top of `#win-ai-home` (and via CLI `tincan ask "<prompt>"`):

- Enter any coding, research, or creative prompt in the hero input.
- Select one of the four **Gateway Router Chips** directly beneath the bar:
  - **`ollama/qwen2.5:3b · $0 FREE`** — Local-first Apple Silicon / GPU inference with zero cloud credit burn.
  - **`FAU OWLCHAT · BYOK HPC`** — Direct university HPC BYOK routing.
  - **`NANOGPT TEE · $0.002/1K`** — Attested Trusted Execution Environment enclave inference.
  - **`CLAUDE SONNET · SERVER POOL`** — Metered OpenRouter server pool for frontier reasoning.

## 2. Hardware-Aware LangGraph Compute Router

TinCan's **ComputeRouterGraph** (`langgraph_router.py`) automatically probes your host hardware (`detect_compute_profile`) and routes each prompt through a verifiable state graph (`detect_compute → route_backend → invoke → failover`):

1. **Apple Silicon / Local GPU + Ollama Reachable:** Routes to `local_ollama` first (`$0` cost, full privacy).
2. **Automatic Local → Cloud Failover:** If local Ollama times out, drops a connection, or lacks the requested model, the graph seamlessly fails over to `cloud_openrouter` and flags `failed_over: true` in the execution trace.
3. **CPU-Only Cloud Containers:** Skips local probing overhead and dispatches directly to the cloud gateway.
4. Every invocation emits latency telemetry into the **Performance Graph (`#win-perf`)** so you can compare local vs. cloud p95 latencies in real time.

## 3. Ad-Earned Credits & Token Vault

Open **Token Vault (`#win-tokens`)** from the AI Hub launch cards to manage your compute budget:

- Earn free cloud inference credits by viewing ethical, opt-in sponsor cards in the mesh (`sponsor_ads.py`).
- Inspect your real-time balance, per-model cost rates (`tincan credits`, `tincan cost`), and spend ledger without needing a credit card or external account.

## 4. AI Brain Arena Duels

Launch **AI Brain Arena (`#win-arena`)** from AI Hub to pit multiple models head-to-head on the same prompt:

- Stream side-by-side responses from local Ollama models and cloud frontier models simultaneously.
- Use `@mentions` (`arena_mentions.py`) to summon specific models into a shared thread, vote on winners, and export winning outputs directly into `.space` notes or code files.
