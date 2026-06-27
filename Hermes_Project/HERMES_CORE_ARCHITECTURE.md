# Hermes Core Architecture

*Official Architecture Document based on Hermes Agent Internals*

## System Overview

Hermes operates as a multi-entry-point agent orchestration engine. It consists of the following primary sub-systems:

```
┌─────────────────────────────────────────────────────────────────────┐
│                            Entry Points                             │
│                                                                     │
│  CLI (cli.py)   Gateway (gateway/run.py)       ACP (acp_adapter/)   │
│  Batch Runner            API Server              OpenCode (30408)   │
└──────────┬──────────────┬───────────────────────┬───────────────────┘
           │              │                       │
           ▼              ▼                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       AIAgent (run_agent.py)                        │
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐               │
│  │   Prompt     │  │   Provider   │  │    Tool      │               │
│  │   Builder    │  │  Resolution  │  │   Dispatch   │               │
│  │   (prompt_   │  │   (runtime_  │  │    (model_   │               │
│  │  builder.py) │  │  provider.py)│  │   tools.py)  │               │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘               │
│         │                 │                 │                       │
│  ┌──────┴───────┐  ┌──────┴───────┐  ┌──────┴───────┐               │
│  │  Compression │  │  3 API Modes │  │ Tool Registry│               │
│  │  & Caching   │  │  chat_compl. │  │ (registry.py)│               │
│  │              │  │  codex_resp. │  │  70+ tools   │               │
│  │              │  │  anthropic   │  │ 28 toolsets  │               │
│  └──────────────┘  └──────────────┘  └──────────────┘               │
└─────────┴─────────────────┴─────────────────┴───────────────────────┘
          │                                   │
          ▼                                   ▼
┌───────────────────┐               ┌──────────────────────┐
│  Session Storage  │               │    Tool Backends     │
│  (SQLite + FTS5)  │               │ Terminal (6 backends)│
│  hermes_state.py  │               │ Browser (5 backends) │
│ gateway/session.py│               │ Web (4 backends)     │
└───────────────────┘               │ MCP (dynamic)        │
                                    │ File, Vision, etc.   │
                                    └──────────────────────┘
```

## Major Subsystems

### 1. AIAgent (Agent Loop)
The core orchestration engine. It handles:
- Provider selection & prompt construction
- Tool execution, retries, fallbacks
- Integrates with Context Compressors and caching mechanisms.

### 2. Prompt System
- `prompt_builder.py` assembles the prompt from stable (system prompt), context (files/skills), and volatile (memory/profile) blocks.
- `context_compressor.py` lossy-summarizes context.
- `prompt_caching.py` integrates Anthropic/OAI caching.

### 3. Messaging Gateway
Hermes runs natively as a gateway bot capable of connecting to 27+ messaging platforms (Telegram, Discord, Slack, etc.).
- **Flow**: `Platform event → Adapter.on_message() → MessageEvent → GatewayRunner._handle_message() → create AIAgent → run_conversation()`.

### 4. Tool System & MCP Integrations
- Central tool registry handles 70+ built-in tools.
- **MCP Servers**: Native support to connect to Model Context Protocol tool servers (e.g., `Trader Dev MCP Server`). Instead of writing custom tools in Hermes, MCP allows Hermes to connect dynamically to external toolsets.

### 5. Cron Jobs
First-class support for agent tasks via `cron/`.
- Jobs are executed via a fresh AIAgent that spins up, injects skills, and delivers responses to the target platform automatically.

### 6. Provider Resolution
Supports fallback providers and configures base URLs, keys, and api_modes for 18+ integrations dynamically. Native support for `copilot`, `openrouter`, etc.

---

## Hybrid AgentOS Transformation (June 2026 Architecture)
Berdasarkan evolusi sistem terbaru, Hermes melakukan reposisi struktural untuk menyelaraskan batasan perangkat keras OpenWrt dengan kapabilitas kognitif Mac.

### Faktual Perubahan Arsitektur:
1. **Pemusatan Identitas Utama:** Hermes mengadopsi persona utama sebagai *Muhaddith* dan *Quant Analyst* yang akademis, dingin, dan matematis sesuai konstitusi `HERMES.md`. Namun, ia di Mac tetap beroperasi sebagai "Chief of Staff" komunikatif yang dapat memanggil sub-agen bila diperlukan.
1.5. **Klarifikasi MCP (Hardware vs Cognitive):** Pembatalan arsitektur MCP hanya berlaku untuk **lingkungan OpenWrt (Immortal Sniper)** karena batasan RAM pada AMLogic HG680P. Hermes yang berjalan di **Mac Host** TETAP berstatus sebagai *Multi-Entry Point Orchestrator* yang diizinkan memanggil MCP Server eksternal secara *native*.
2. **Eksekusi Hibrida (Topology Realignment):** 
   - Hermes beroperasi penuh secara lokal pada Mac untuk menghindari *bottleneck* memori pada *router*.
   - Memiliki kesadaran topologi (*Topology Awareness*) mutlak ke OpenWrt (`192.168.1.100`).
3. **Data Fetching SOP (Zero-Hallucination):** 
   - Penggunaan akses *shell* atau SSH untuk inspeksi pasar *dihapus secara permanen* untuk mencegah latensi dan halusinasi.
   - Semua *query* pasar diwajibkan melalui rute *universal* Omni Engine API: `curl http://192.168.1.100:5002/api/omni?symbol=<SYMBOL>`.
4. **Native Control Plane:** UI kontrol agen telah bermigrasi mengadopsi **OpenCode** (berjalan di port `30408`) menggantikan Paperclip UI/Cursor sebagai antarmuka *native* utama untuk iterasi dan *debugging* *codebase*.
4.5. **Graphify Knowledge Graph:** Agen dilengkapi dengan `/graphify` untuk membangkitkan dan menavigasi `graph.html` (arsitektur *force-directed graph*) menggunakan `graphify query` sebagai kapabilitas diagnostik *search-first*.
5. **Mechanical Lock:** Setiap pemanggilan *tool* modifikasi diwajibkan mencetak log verifikasi `[CLEARANCE_CHECK] User Explicit Go-Ahead` sebagai jaring pengaman *fail-closed*.
6. **Diagnostic & Skill Enforcement Protocols:** Injeksi kapabilitas *Root Cause Analysis* dan *Self-Awareness* mutlak di tingkat persona (`SOUL.md`). Hermes diwajibkan melakukan *Data-First Diagnosis* (membaca *raw log* sebelum menyimpulkan *error*) dan mematuhi *Skill Execution Protocol* (membaca `SKILL.md` via `skill_view` sebelum mengeksekusi *helper script* apapun) untuk mengeliminasi sepenuhnya halusinasi nama *script* atau instalasi.
7. **LLM Gateway Resilience (Multi-Tier Proxy):** Layanan `gemini_proxy.py` berevolusi menjadi antrean eksekusi hibrida (*Hybrid Execution Queue*). **9Router** (via port `20128`) diposisikan sebagai proksi *Primary*, didukung oleh *fallback* GCP OAuth dan *Round-Robin* 8-Key Gemini gratis. Desain ini mengamankan stabilitas *uptime* agen tanpa kehilangan kemampuan injeksi *Anti-Refusal Prompt*.
