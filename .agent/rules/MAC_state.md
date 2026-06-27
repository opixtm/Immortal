# 💻 MAC SERVER STATE — Quant Lab & Heavy Operations Node

**Host:** `Taufiks-iMac` (Local Mac)
**Role:** Heavy Data Processing, Analytics, Backtesting, Cross-Coin Daemon
**Last Updated:** 2026-06-23 21:35 WIB

---

## 🚀 1. SERVICE STATUS (PM2)

| ID | Name | Status | PID | Purpose |
|----|------|--------|-----|---------|
| 5 | `opencode` | 🟢 ONLINE | 92304 | OpenCode CLI Control Plane (Default IDE) |
| 3 | `quant-lab` | 🟢 ONLINE | 82478 | Data harvesting & Baseline JSON Generation (`app.py`) |
| 4 | `cross-coin-daemon` | 🟢 ONLINE | 85504 | 24/7 cross-coin metrics background scanner (`cross_coin_daemon.py`) |
| 1 | `gemini-proxy` | 🟢 ONLINE | 804 | Auto-Rolling Gemini Proxy for Mac apps |
| 0 | `paperclip-ui` | 🟢 ONLINE | 800 | Paperclip UI Control Plane (Port 3100) via ACP |

> **Architecture Note:** Mac is used strictly to handle memory/CPU-intensive tasks like deep data mining (`quant_lab`) which output `.json` baselines that are then pushed via `sync_dna.sh` to the OpenWrt router for lightweight execution.

---

## 📊 2. PROCESS RESOURCE CONSUMPTION
*As of June 21, 2026:*
- `cross-coin-daemon`: Consuming ~4.2GB memory (Heavy Pandas operations for multiple coin streams).
- `quant-lab`: Consuming ~800MB memory.

---

## 📂 3. ECOSYSTEM DIRECTORY (Mac Local)

### 🧪 Quant Lab (`quant_lab/`)
- **App Core:** `quant_lab/app.py` (Main dashboard and execution).
- **Daemon:** `quant_lab/cross_coin_daemon.py` (Background worker generating `cross_coin_forensics.json`).
- **Data Output:** `immortal_sniper/data/dna_baseline_metrics.json`, `immortal_sniper/data/cross_coin_forensics.json`.
- **Graphify:** `graphify-out/` (Knowledge Graph for codebase analytics).

---

## 🛠️ 4. MAINTENANCE COMMANDS

- **Restart Quant Lab:** `pm2 restart quant-lab`
- **Restart Daemon:** `pm2 restart cross-coin-daemon`
- **Check Logs:** `pm2 logs cross-coin-daemon`

---

## 🧠 5. AGENTIC ARCHITECTURE (Global vs Local Topology)
*Documented on 2026-06-23 — System-Wide AI Governance*

Mac node acts as the supreme orchestrator for AI operations. The architecture strictly separates **Global Infrastructure** (System-Wide) from **Local Jurisdiction** (Project-Specific).

### 🌍 Global Infrastructure (Dotfiles in `~/`)
- `/Users/opixtm/.gemini/config/skills/` — **Global Skill Registry:** The massive library (300+ skills) available to any agent running on this Mac.
- `/Users/opixtm/.gemini/antigravity-ide/skills/` — **IDE Cache:** Internal skills utilized by the Antigravity IDE.
- `/Users/opixtm/.agents/` — **Global Agent Roster:** Legacy/Global directory for agent definitions. (Not used by Immortal Bot).
- `/Users/opixtm/.hermes/` — **Hermes Core OS:** The operational brain of the Agentic OS (PicoClaw/Hermes backend). Stores global memory vectors, logs, and state.
- `http://127.0.0.1:3100/` (Paperclip UI) — **Primary Native Control Plane:** Menggantikan `hermes-workspace` lama. Digunakan sebagai UI visual utama dan pelacak instruksi (ZIF) via Agent Control Protocol (ACP) untuk orkestrasi di Mac.

### 🛡️ Local Jurisdiction (IMMORTAL_BOT Project)
To prevent cross-contamination, the IMMORTAL_BOT project overrides global settings with its own strict jurisdiction:
- `.agent/rules/GEMINI.md` — The Supreme Constitution tailored strictly for Quant Trading & absolute logic. Overrides any global `.gemini/GEMINI.md`.
- `.agent/agents/` — Localized, hyper-specialized agents (e.g., `devops-openwrt.md`, `risk-manager.md`).
  - **Bridging Node (`python-pro.md`)**: Operates in **Dual-Scope Mode**. Menjembatani *Global Infrastructure* (integrasi Hermes/LLM) dengan *Local Jurisdiction* (optimasi memori *low-level* IMMORTAL_BOT).
- `.agent/skills/` — Project-specific skills that take precedence over the global library.
- `.agent/rules/OPENWRTSTATE.md` & `Docs/CHANGELOG_HANDOVER.md` — Dokumen wajib (*mandatory cross-reference*) bagi agen untuk memastikan kode yang ditulis sesuai dengan batasan RAM/CPU OpenWrt dan riwayat *deployment* terakhir.
