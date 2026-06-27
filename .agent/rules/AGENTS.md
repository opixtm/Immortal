# IMMORTAL_BOT — Agent Instructions

## Project Overview
Multi-component crypto trading system with forensic analysis, AI veto gating, and router diagnostics. Runs on OpenWrt (192.168.1.100) with PM2 process management.

## Environment Topology Demarcation

**1. The Assistant (You):** Antigravity AI Agent running natively on the Mac IDE. Your primary directive is to assist the developer.
**2. The Primary Project:** IMMORTAL_BOT, a crypto trading system running on OpenWrt (192.168.1.100).
**3. The Secondary Project:** Hermes, a self-improving AI agent by Nous Research (running locally or remotely as configured).
**CRITICAL:** NEVER confuse your own execution environment (Mac IDE) with the deployment environment of the projects (OpenWrt or remote). The constraints of the projects (e.g., AMLogic hardware limits, strict quant protocols) apply to the *code you write*, NOT to *your cognitive or conversational behavior* when brainstorming with the user.

---

## Core Components & Ports

| Service | Port | Path | Description |
|---------|------|------|-------------|
| `immortal-sniper` | 5002 | `immortal_sniper/immortal_sniper.py` | **Core engine** — Sniper/Omni dashboards, Telegram, background warmers |
| `immortal-logger` | 5003 | `immortal_sniper/immortal_logger.py` | Forensics UI (`/omni-logs`), performance analytics, Gemini audit |
| `gemini-proxy` | 5004 | `immortal_sniper/gemini_proxy.py` | Auto-rolling API key proxy (OAuth + 7 keys) for Gemini |
| `alligator` | 5001 | (separate repo) | Bull-only strategy, Zen mode |
| `router_dashboard` | 5055 | `router_dashboard/app.py` | Huawei ONT SSH bridge, backup/restore |

---

## 🛑 [DATA-FETCHING-SOP] & [ANTI-SSH-HALLUCINATION]
1. **DILARANG KERAS** menggunakan `shell` atau `ssh` untuk membaca source code (seperti `cat omni_engine.py`) saat pengguna meminta "cek btc" atau meminta status pasar.
2. Saat diperintahkan untuk "cek btc" (atau koin lain), lo **WAJIB** mengambil data dari endpoint HTTP lokal yang di-render oleh *engine*, bukan menebak variabel memori.
3. Lo wajib menggunakan `curl` ke endpoint ini:
   - Data spesifik koin: `curl http://192.168.1.100:5002/api/omni?symbol=<SYMBOL>`
   - Agen **WAJIB** memformat symbol ke uppercase dan menambahkan `USDT` jika belum ada (misal: "siren" -> `SIRENUSDT`, "trump" -> `TRUMPUSDT`, "virtual" -> `VIRTUALUSDT`).
   - Khusus memecoin tertentu, tambahkan prefix `1000` (misal: "pepe" -> `1000PEPEUSDT`, "floki" -> `1000FLOKIUSDT`).
   - Data Macro BTC: `curl http://192.168.1.100:5002/api/btc_macro`
4. Instruksi ini absolut dan kebal dari `/new`. Jika lo melanggarnya, operasi lo akan distop paksa.

---

## Quick Start Commands


### Local Development (Mac)
```bash
# Default IDE (OpenCode)
cd /Users/opixtm/Downloads/IMMORTAL_BOT
opencode --port 30408

# Generate Knowledge Graph (Graphify)
cd /Users/opixtm/Downloads/IMMORTAL_BOT
graphify cluster-only . --backend openai

# Core trading engine
cd /Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper
python3 immortal_sniper.py

# Router dashboard (separate terminal)
cd /Users/opixtm/Downloads/IMMORTAL_BOT/router_dashboard
python3 app.py

# Quant Lab (backtesting/harvesting)
cd /Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/quant_lab
python3 app.py
```

### OpenWrt Production (via SSH)
```bash
# Restart core services
ssh root@192.168.1.100 "pm2 restart immortal-sniper immortal-logger gemini-proxy"

# Full deploy (code + templates + static + restart)
cd /Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper
bash deploy/fast_deploy.sh

# DNA baseline sync only (fast)
bash deploy/sync_dna.sh

# Deploy logger only
scp immortal_logger.py root@192.168.1.100:/mnt/mmcblk2p4/immortal-sniper/ && \
  ssh root@192.168.1.100 "pm2 restart immortal-logger"

# Deploy templates (no restart needed)
scp templates/*.html root@192.168.1.100:/mnt/mmcblk2p4/immortal-sniper/templates/
```

---

## Architecture Notes

### Data Flow
```
Binance WS (fstream) → omni_engine.py (in-memory klines, indicators, forensics)
                            ↓
                    immortal_sniper.py (Flask API + cache + Telegram)
                            ↓
                    Browser (omni.html / sniper.html via SSE + WS)
```

### Key Engine Modules (`immortal_sniper/engine/`)
- **omni_engine.py** — Predator Engine v11.6: WS klines, OI intelligence, DNA baseline, regime detection, footprint, CVD, POC
- **narrative.py** — 8-pillar UMR scoring + 3-agent Gemini debate (Sniper/Shield/Executioner)
- **forensics.py** — Orderbook, taker flow, whale, OI, funding, LS ratio, fake move, Wyckoff
- **indicators.py** — Ehlers SRSI, EMA ribbon, MACD, ATR, volume analysis (SSOT for all math)
- **sr_zones.py** — Support/Resistance zones, volume profile, swing detection
- **btc_macro.py** — BTC macro analysis (dominance, correlation)
- **premove_scanner.py** + **premove_daemon.py** — 24/7 pre-move hunter (15m candle close trigger)

### Caching Strategy
- **WS klines**: In-memory dict per symbol/TF, 3000 candle warm-up via REST
- **Sniper payload**: 1s TTL (`CACHE_TTL = 1`), background warmer every 60s
- **SRSI REST**: 1h=60s, 4h=240s, 1d=600s TTL
- **DNA baseline**: Tier 2 fallback from `data/dna_baseline_metrics.json` (1hr TTL)
- **All mutable dicts**: Thread locks (`_cache_lock`, `_klines_locks`, etc.)

### SSOT Protocols (from CHANGELOG v21.3.0)
- **Frontend NEVER calculates scores** — only renders pre-computed backend values
- **Every LLM decision MUST have deterministic fallback** (see `narrative.py:895-914`)
- **Every per-tick buffer MUST have explicit maxlen** (footprint: 5000 buckets)

---

## Configuration

### `immortal_sniper/config.py` — Single source of truth
- API keys: `GEMINI_API_KEYS` (7), `GROQ_KEYS` (6), `OPENROUTER_KEYS` (7)
- Server: `HOST=0.0.0.0`, `PORT=5002`
- Telegram: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`

### `immortal_sniper/ecosystem.config.js` — PM2 config
```js
{
  name: "immortal-sniper",
  script: "./immortal_sniper.py",
  interpreter: "python3",
  autorestart: true
}
```

### Watchlist Management
- Stored in SQLite: `engine/sr_zones.py` → `_CACHE_DB_PATH` → table `sniper_watchlist`
- Max 5 symbols for logger watchlist (`immortal_logger.py:MAX_WATCHLIST = 5`)
- Add/remove via `init_watchlist()`, `add_coin_to_watchlist()`, `remove_coin_from_watchlist()`

---

## Testing & Verification

### Pre-deploy Syntax Check (mandatory in `fast_deploy.sh`)
```bash
# Python
find . -name "*.py" -exec python3 -m py_compile {} +

# JavaScript (static/)
for f in static/*.js; do node -c "$f"; done
```

### Health Endpoints
- `GET /health` — immortal_sniper
- `GET /omni` → redirects to port 5002 — immortal_logger

### No Formal Test Suite
- No pytest, no unit tests in repo
- Verification via live dashboard + Telegram alerts + CHANGELOG audit trail

---

## Important Constraints & Gotchas

### OpenWrt Hardware (Verified — AMLogic HG680P REYRE-STB)
- **Model:** AMLogic HG680P REYRE-STB
- **Arch:** AArch64 Cortex-A53 × 4 cores
- **Kernel:** 5.15.167-ophub
- **RootFS (`/`):** 960MB — OpenWrt system overlay, mostly static. NOT used for app installs.
- **App Partition (`/mnt/mmcblk2p4`):** 4.57 GiB total | 815MB used (17%) | ~3.8 GiB free ✅ — destinasi semua PM2 apps, Python packages, logs, dan immortal-sniper codebase.
- **Memory:** 1.8GB total | ~649MB used | ~1.1GB free ✅
- **Swap:** 512MB total | ~61MB used (11.9%) ✅
- **Binance IP weight:** ~40/min for 4 coins (hard cap 2400/min)
- **PM2 memory limits:** `immortal-sniper` unrestricted, `gemini-proxy` default

### Critical Files NOT to Modify Lightly
- `engine/indicators.py` — SSOT for all indicator math
- `engine/omni_engine.py` — Core engine, 2955 lines, heavy threading
- `engine/narrative.py` — Multi-agent veto logic (deterministic override at L895)
- `config.py` — API keys (rotate via deploy, not manual edit)

### Deployment Safety
- `fast_deploy.sh` pulls backup from server BEFORE overwrite (`_BACKUP/_backup_server_$TIMESTAMP/`)
- Excludes: `deploy/`, `Docs/`, `__pycache__/`, `*.db`, `*.json`, `logs/`, `quant_lab/`
- Always run syntax check first (fails deploy on error)

### Telegram Alert Logic (Edge-Triggered)
- Only fires on state transition: inactive → active
- Cooldown: 300s minimum between alerts (`ALERT_COOLDOWN_SECS`)
- Pre-move daemon: runs at 15m candle close (00,15,30,45), score ≥80 → Gemini veto → Telegram

### DNA Baseline
- Generated by `quant_lab/app.py` harvest → `data/dna_baseline_metrics.json`
- Sync to OpenWrt: `bash deploy/sync_dna.sh` (copies JSON + restarts immortal-sniper)
- Contains: `class_metrics` (MAJOR/MID-CAP/SHITCOIN), `coin_profiles` (per-symbol confidence, regime)

---

## References
- **CHANGELOG_HANDOVER.md** — Full version history, audit findings, protocol rules
- **.agent/rules/OPENWRTSTATE.md** — Server state, PM2 commands, network config, capacity audit
- **HERMES_CORE_ARCHITECTURE.md** — AI agent architecture (Hermes_Project/)
- **router_dashboard/README.md** — Router C2 usage
