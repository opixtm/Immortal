# 🛡️ OPENWRT SERVER STATE — Master Terminal

**Host:** `192.168.1.100` (STB OpenWRT)
**Last Global Sync:** 2026-06-23 21:35 WIB
**Version:** 21.10.1

**Primary Monitoring:** Immortal Sniper Forensics (Sniper + Omni + Omni Performance)

---

## 🚀 1. SERVICE STATUS (PM2)

| ID | Name | Status | Port | Purpose |
|----|------|--------|------|---------|
| 1 | `alligator` | 🟢 ONLINE | 5001 | Web & Telegram Only (Zen Mode) |
| 2 | `immortal-sniper` | 🟢 ONLINE | 5002 | **CORE** Trading Engine — `omni.html`, `sniper.html`, Telegram, Warmer |
| 3 | `immortal-logger` | 🟢 ONLINE | 5003 | **FORENSICS** Read-only — `/omni-logs`, `/omni-performance`, Gemini Audit |
| 4 | `gemini-proxy` | 🟢 ONLINE | 5004 | **GATEWAY** Auto-Rolling API Key Proxy (0.0.0.0 bind) |

> **Architecture v21.3.2:** AI Agent (PicoClaw) uninstalled and purged from system to free up resources.
> **Cleanup:** Legacy services (`eagle-scanner`, `focus-service`, `focus-signals`, `long-scaler`, `price-service`, `dashboard-server`) permanently deleted.

---

## 📊 2. CAPACITY AUDIT (Omni Watchlist Expansion: 3 → 4 Coins)
*Audit Date: 2026-05-04 08:40 WIB*
* **Binance Rate Limit:** Penambahan koin ke-4 hanya meningkatkan beban dari ~30 menjadi **~40 IP Weight / Menit**. (Batas Hard Cap Binance: 2400/menit). Penggunaan kapasitas hanya **1.6% (100% AMAN)**.
* **OpenWrt RAM Health:** Kapasitas riil terkonfirmasi **2GB** (menggugurkan limitasi lama 256MB). Lingkungan kini mendukung native data-science stack (`pandas-3.0.3`, `numpy-2.4.6`) untuk pemrosesan DataFrame di *backend*. 1 koneksi WebSocket multiplexed baru dengan 6 streams (`1m`, `3m`, `5m`, `15m`, `aggTrade`, `depth10`). Estimasi konsumsi RAM tambahan sangat kecil: **+2MB hingga +4MB**.
* **Database State:** 
    *   `omni_logs.db`: Menulis data via SQLite WAL Mode.
    *   `frvp_history.db`: **(NEW v19.5)** Menyimpan distribusi volume granular (10s sync). Optimized for zero-latency FRVP reconstruction.
* **Verdict:** Penambahan koin ke-4 (bahkan ke-5) ke dalam watchlist sangat aman bagi sistem dan limit API.

---

## 🔒 3. NETWORK & SECURITY (Anti-Hijack)

| Service | State | Role |
|---------|-------|------|
| **AdGuard Home** | 🟢 STABLE | DNS Port: `53` | Web UI: `5000`. DoH via Cloudflare. `local_ptr` enabled via 5353. |
| **Firewall (UCI)** | ⚔️ ARMED | **Force-DNS** | Redirects all Port 53 traffic to AGH (Port 53). |
| **Local Resolver** | 🛡️ SECURE | `/etc/resolv.conf` | Forced `nameserver 127.0.0.1`. Tailscale `--accept-dns=false`. |
| **Tailscale** | 🟢 ONLINE | `100.110.189.25` | DNS Hardened. Funnel active for Public HTTPS access. |
| **NTP Sync** | 🕒 CRITICAL | Sync Interval: `1h` | Set to `time.windows.com` for Binance API compliance. |

> **Wi-Fi Audit (May 01):** Huawei (5GHz Ch 161, 40MHz) | TP-Link (2.4GHz Ch 6, 20MHz). Band Steering OFF.
> **Maintenance:** zRAM (compressed memory) and Swap file verified and operational.

---

## 📂 4. ECOSYSTEM DIRECTORY (Local vs Remote)

### 🏹 [Immortal Sniper](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/)
* **Local Mac:** `/Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/`
* **Remote OpenWrt:** `/mnt/mmcblk2p4/immortal-sniper/`
* **Role:** High-Precision Forensic Analyzer & Pre-Move Hunter Engine.
* **State:** [CHANGELOG_HANDOVER.md](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/Docs/CHANGELOG_HANDOVER.md) | [HMM_SCALPER.md](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/Docs/HMM_SCALPER.md)
* **Core Dashboard:** `http://192.168.1.100:5002/omni` ← Main trading UI
* **Forensic Logs:** `http://192.168.1.100:5003/omni-logs`
* **Performance:** `http://192.168.1.100:5003/omni-performance`
* **Gemini Proxy:** `http://192.168.1.100:5004/v1beta` (Auto-Rolling Endpoint)
* **Tailnet Core:** `http://100.110.189.25:5002/omni`
* **Tailnet Forensics:** `http://100.110.189.25:5003/omni-performance`
* **Public Funnel:** `https://cuankong.tailb50867.ts.net:8443/omni`



### 🛡️ [AdGuard Home](http://192.168.1.100:5000)
* **Local UI:** `http://192.168.1.100:5000`
* **AdGuard (Public):** `https://cuankong.tailb50867.ts.net:10000`
* **Role:** Network-wide DNS Guard, DoH Provider & Ad-Blocker.
* **LuCI (Public):** `https://cuankong.tailb50867.ts.net` (Port 81)

### 🐊 [Alligator Bot](file:///Users/opixtm/Downloads/ALLIGATOR/)
* **Local Mac:** `/Users/opixtm/Downloads/ALLIGATOR/` (tidak berubah)
* **Remote OpenWrt:** `/mnt/mmcblk2p4/alligator/`
* **Role:** Bull-Only Strategy (Lips/Teeth/Jaw).
* **State:** [handover_alligator.md](file:///Users/opixtm/Downloads/ALLIGATOR/handover_alligator.md)
* **Dashboard:** `http://192.168.1.100:5001/dashboard`

---

## 🛠️ 5. MAINTENANCE COMMANDS

* **Restart Core:** `ssh root@192.168.1.100 "pm2 restart immortal-sniper"`
* **Restart Logger:** `ssh root@192.168.1.100 "pm2 restart immortal-logger"`
* **Network Flush:** `ssh root@192.168.1.100 '/etc/init.d/dnsmasq restart && /etc/init.d/adguardhome restart'`
* **Deploy Logger:** `scp immortal_logger.py root@192.168.1.100:/mnt/mmcblk2p4/immortal-sniper/ && ssh root@192.168.1.100 "pm2 restart immortal-logger"`
* **Deploy Template:** `scp templates/<file>.html root@192.168.1.100:/mnt/mmcblk2p4/immortal-sniper/templates/` (no restart)
* **Full Restore:** See `CHANGELOG_HANDOVER.md § 4.7` for crash recovery command.
* **Sync DNA Baseline:** `bash deploy/sync_dna.sh` (Pushes `dna_baseline_metrics.json` and restarts core)

---

## 📝 6. RECENT CHANGES

**Latest: v21.10.1 (2026-06-23) — Option B: Clean Code & Telecom Stabilization**
- 🧹 **API Burner Purged:** Removed legacy `_build_indicator_matrix` function from Telegram alerts.
- 🛑 **Telegram Spam Blocked:** Fixed global state reset bug in "BTC MACRO SHIFT" to enforce exact 1-hour cooldowns.
- 📉 **ATR Percent Scaling:** Premove scanner now computes ATR via percentage universally for varying altcoin decimals.
- 🗄️ **Forensic SQL Wiped:** Executed direct SQL truncate on `omni_signals` to purge legacy noise.

**Previous: v21.8.0 (2026-06-23) — UI Decluttering & Dual-Directional Exit Radar**
- 🔴 **Veto Purification:** Eradicated simulated data arrays in `premove_daemon.py`. AI evaluations now inject 100% genuine funding, density, and srsi variables.
- 🔴 **Smart Filtration:** Deprecated the hardcoded blacklist. Implemented dynamic `exchangeInfo` screening to strictly enforce `underlyingType == 'COIN'`, purging TradFi anomalies like `VUSDT`.
- 🟡 **Latency Block:** Added 3s block to daemon triggers to guarantee candle finalization.
- 🟢 **Executive UI:** Merged raw forensic metrics into human-readable scalp instructions in Omni's Executive Summary card.

**Previous: v21.7.0 (2026-06-21) — Cross-Coin Macro Radar & SSOT Enforcement**
- 🟢 **Pure Shitcoin Radar:** Excluded major/midcap coins from `cross_coin_analyzer.py` to get a pure heatmap of shitcoin algorithmic manipulation.
- 🟢 **Macro SSOT Enforced:** Purged local JS math calculations from `omni-render.js`. Frontend now renders pure data from `omni_engine.py` (which injects the new `cross_coin_macro` payload from Quant Lab).

**Previous: v21.3.3 (2026-06-17) — Native Pandas & Numpy Integration on OpenWrt**
- 🟢 **Environment Upgrade:** Berhasil menginstal `pandas-3.0.3` dan `numpy-2.4.6` di OpenWrt (`/usr/lib/python3.11/site-packages`) via `pip`. Informasi RAM 2GB membuka *clearance* memori, mengatasi limitasi operasi data kuantitatif secara *native*. Engine kini siap untuk pemrosesan berbasis *DataFrame*.

**Previous: v21.3.2 (2026-06-09) — Purge Autonomous Agent (PicoClaw)**
- 🔴 **Agent Uninstalled:** PicoClaw AI agent permanently deleted from OpenWrt (`/mnt/mmcblk2p4/picoclaw`) and PM2 to eliminate CPU/RAM overhead and erratic behavior. System refocused 100% on the core quantitative engine.

**Previous: v21.3.1 (2026-06-08) — Proxy HTTP Header Sanitization Fix**
- 🔴 **Header Bleed Patch:** Teridentifikasi bahwa `gemini_proxy.py` menggunakan case-sensitive `request.headers` saat membuang header kunci lama (`X-Goog-Api-Key` vs `x-goog-api-key`). Akibatnya, API key asli (yang kadaluarsa) dari PicoClaw tetap bocor (bleed) ke server Google dan diprioritaskan di atas kunci proxy yang baru.
- 🟡 **Fast Deploy Update:** Menambahkan `gemini-proxy` ke dalam target PM2 restart di `fast_deploy.sh` agar setiap pembaruan proxy (Python) langsung mengambil efek tanpa restart manual.
- 🟢 **Result:** Error 429 Quota Exceeded terselesaikan dan PicoClaw 100% menggunakan 105 RPM proxy gabungan tanpa penolakan.

**Previous: v21.3.0 (2026-06-07) — Autonomous AI Agent Integration & API Exhaustion Fix**
- 🔴 **PicoClaw Deployed:** Installed `picoclaw` statically linked ARM64 binary on OpenWrt, hardened with 60MB PM2 memory limit.
- 🔴 **Auto-Rolling Proxy (Root Cause Fix):** Teridentifikasi bahwa `gemini-proxy` secara paksa (hijack) mem-bypass API Key user dan menggunakan 3 key lama yang sudah kehabisan kuota (429 Error/False Info). Solusi: Menginjeksi 7 akun Gemini API Key baru secara hardcoded ke `gemini_proxy.py` dan menyelaraskannya dengan `immortal_sniper/config.py` untuk mengamankan 105 RPM rate limit gabungan.
- 🟡 **Telegram Auth Fix:** Realigned bot token (`@ZifazAster_bot`) directly into PicoClaw `.security.yml` bypassing UI input issues.
- 🟢 **Full Pipeline Operational:** Tested and verified Gemini 3.5 Flash end-to-end communication via Local Proxy to Telegram without quota or queue bottlenecks.

**Previous: v21.2.0 (2026-06-01) — Empirical Confidence Gating & Quant Lab Expansion**
- 🔴 **Indicator Unification:** Centralized Ehlers SRSI and EMA math in `indicators.py`.
- 🔴 **Bi-Directional Backtesting:** Quant Lab auto-generates LONG/SHORT confidence scores from `15m` parquet files.
- 🔴 **Confidence Gating:** Omni engine vetoes signals if empirical confidence `< 50%`.
- 🟡 **Cold Start UI:** Omni clearly displays "COLD START" when DNA profile is missing.
- 🟢 **Ultra-Light Sync:** Added `deploy/sync_dna.sh` for fast baseline updates.

**Previous: v21.1.10 (2026-05-28 ~17:45 WIB) — Pre-Move Tier Aggregation & Dynamic Volume Gating**
- 🔴 **Blindspot Fix:** Telegram alerts now correctly aggregate signals from ALL asset tiers (`normal`, `mid`, `shit`), not just shitcoins.
- 🔴 **Dynamic Vol Gating:** Implemented tiered thresholds: Normal ($500M+), Mid ($150M+), Shit ($50M+).
- 🟡 **Capacity Lift:** Increased Telegram `top_gems` limit from 3 to 5 per 5-minute cycle to accommodate the wider radar.
- 🟢 **Fast Deploy Pending:** Awaiting user execution of `fast_deploy.sh`.

**Previous: v21.1.9 (2026-05-28 ~17:30 WIB) — Hybrid Data Lake & Forensic Initialization**
- 🔴 **SSOT Data Bridge**: Connected OpenWrt router directly to Mac Quant Lab (`192.168.1.161:5050`) for fetching `1d, 4h, 1h, 1w` macro history. Completely bypasses Binance REST limits on coin init.
- 🔴 **1W Macro & Force Update**: Implemented `1w` timeframe harvesting in Quant Lab. Added Force Update toggle to overwrite existing Parquet files.
- 🟡 **Data Completeness Indicators**: Added 🟩/🟥 dot indicators on Watchlist tabs and `DATA: COMPLETE / INCOMPLETE` badges next to the active symbol in UI.
- 🟢 **Fast Deploy Successful**: Verified and synchronized to OpenWrt.

**Previous: v21.1.5 (2026-05-25 ~18:40 WIB) — Telegram Alert Volume Constraint**
- 🔴 **Pre-Move Worker Fix:** Added `min_vol=50_000_000` hard-constraint to `_premove_alert_worker` in `immortal_sniper.py`.
- 🟡 **Impact:** Telegram bot will now strictly only send Pre-Move alerts for coins with 24h volume > $50M, while allowing the dashboard UI to still view "ALL" coins if requested.
- 🟢 **Fast Deploy Pending:** Awaiting user verification and deployment.

**Previous: v21.1.3 (2026-05-24 ~20:25 WIB) — Forensic UI Hardening & Pipeline Repair**
- 🔴 **FRVP Pipeline Repair:** Wired `calculate_value_area` through the `/api/omni/frvp` endpoint to expose `va` object to frontend, fixing the empty VAH/POC/VAL dashes.
- 🔴 **POC Matrix Rescaling:** Unified price and POC arrays under a single dynamic Y-axis bounds check in `_drawPocCanvas`, preventing the POC line from flatlining incorrectly.
- 🟡 **Forensic Tape Refactor:** Converted visual tape array to Triple-Lane (FLOW, DNA, ABS) logic and reduced canvas height from 140px to 90px to optimize frontend rendering footprint.
- 🟢 **Fast Deploy Successful:** Verified and synchronized.

**Previous: v20.5.1 (2026-05-21 ~11:10 WIB) — Failed Breakout Trap Engine & Thread Safety**
- 🔴 **Thread-Safety Concurrency Patch:** Added `list()` snapshot to `_rt_footprint` iteration to prevent `RuntimeError: dictionary changed size during iteration`.
- 🔴 **Failed Breakout Detector:** Swapped out buggy M/W pattern logic with a 48-candle 15m range failed breakout detector (`detect_failed_breakout` in `forensics.py`) which tracks BULL/BEAR TRAPs.
- 🟡 **Inline Trap UI:** Added `#trap-badge` inline span next to Directional Bias and updated `omni-render.js` to render trap details and prices.
- 🟢 **Fast Deploy Successful:** Verified and synchronized.

**Previous: v20.5.0 (2026-05-21 ~08:20 WIB) — Orderflow Audit & UI Compaction**
- 🔴 **V24H Volume Fix:** Kline storage extended from 6→7 elements to include `quoteVolume`. V24H display now uses rolling `ticker/24hr` API instead of partial daily candle — matches Binance exactly.
- 🔴 **Divergence Fix:** `price_chg` corrected from trade-value ratio to actual price snapshots via `_cluster_prev_price` buffer.
- 🟡 **Tug-of-War Merged:** Standalone bar removed. Flow% folded into Directional Bias label as compact suffix (`72%▲`).
- 🟡 **Macro Sentiment Compacted:** 3 separate cards (Whale/Retail/Spring) → 1 dense card with inline rows (~1/3 vertical space).
- 🧹 **Dead Code:** Purged `logForensicEvent` references causing `ReferenceError` console noise.
- 🟢 **Forensic Tape:** All 5 lanes synchronized on `_volHash` tick-cycle.
- 🟢 **Fast Deploy Successful:** Verified and synchronized.

**Previous: v20.4.4 (2026-05-17 ~10:05 WIB) — USDT Depth Scaling & depth20 Stream**
- ⚡ **USDT Cumulative Volume:** Shifted the canvas calculation to `qty * price` (USDT) to normalize the scale values across different assets (e.g. thousands/millions instead of single digit BTC counts).
- 🏎️ **Depth20 Websocket Streams:** Upgraded both backend and client-side subscriptions to `depth20` streams to feed double the granular levels and render beautiful step stairs rather than flat blocks.
- 💾 **Dual Stat Metrics:** Plotted both the absolute USDT buying/selling power and the raw coin amount simultaneously at the bottom of the card.
- 🟢 **Fast Deploy Successful:** Verified and synchronized.

**Previous: v20.4.3 (2026-05-17 ~09:55 WIB) — Binance Depth Chart Parity**
- ⚡ **Binance-Style Gridlines:** Added 25%, 50%, and 75% vertical grids alongside 4-level horizontal divider lines inside the canvas rendering.
- 🏎️ **Dynamic Y-Axis Volumes:** Computes cumulative volumes at each horizontal level and formats as beautiful labels (e.g. `120.00K`, `1.25M`) drawn aligned on the right.
- 💾 **Scale Transparency:** Styled transparent grey labels that naturally overlay the step gradient areas beautifully without blocking chart readability.
- 🟢 **Fast Deploy Successful:** Verified and synchronized.

**Previous: v20.4.2 (2026-05-17 ~08:20 WIB) — Real-Time BTC Correlation Header**
- ⚡ **Pearson Correlation Badge:** Added an amber glassmorphic `#btc-corr-badge` inside the sticky header displaying rolling 30-day BTC correlation.
- 🏎️ **Parallel Async Klines:** Queries daily klines for active symbol and BTCUSDT concurrently on Binance Futures REST API.
- 💾 **Parity Optimization:** Bypasses network fetch and forces immediate 1.00 when the active symbol is BTCUSDT.
- 🟢 **Fast Deploy Successful:** Verified and synchronized.

**Previous: v20.4.1 (2026-05-17 ~07:50 WIB) — Interactive Accordions & UI Compactness**
- ⚡ **Interactive Accordions Deployed:** Embedded amber (POC), cyan (Forensic Tape), and rose-red (Active Risks) accordion managers with CSS transitions.
- 💾 **State Persistence:** Preserves all accordion toggle states across page reloads using individual `localStorage` keys.
- 🔧 **Ribbon Leak Patch:** Moved rolling tape canvas inside `#tape-group-container` to eliminate bleeding of incomplete canvas frames when collapsed.
- 🟢 **Fast Deploy Successful:** Successfully verified, compiled, and synchronized state document schemas to the OpenWrt core runtime environment.

**Previous: v19.9.9 (2026-05-14 ~09:10 WIB) — WS Standardization & Forensic Sanitization**
- ⚡ **WS Standardized:** Removed legacy `/market/` and `/public/` prefixes from Binance URLs. Standardized to official `/stream` and `/ws/`.
- 🛡️ **Quiet Engine:** Sanitized high-frequency `print` statements in `omni_engine.py` and `immortal_sniper.py`. PM2 logs now forensic-grade clean.
- 🔗 **Network Leak Fix:** Identified and patched client-side DNS/Gateway leak on Mac IP `.161`.
- ✅ **PM2 verified:** All services ONLINE. SSE heartbeat restored to 15s.

**Previous: v19.9.8 (2026-05-14 ~08:05 WIB) — Wyckoff Phase Detection**
- 🧠 **Wyckoff Integration:** Phase A-E detection (SC, AR, ST, SOS) injected into SSE stream.
- 📊 **UI Render:** New Wyckoff badge with confidence indicators added to Macro Sentiment card.

**Previous: v19.9.7 (2026-05-13 ~21:10 WIB) — Architecture Refactor P1+P2**
- 📄 **omni.html 4422 → 1319 lines:** All JS extracted to `/static/omni.js`. Pure HTML/CSS only.
- 🛡️ **IIFE Encapsulation:** `omni.js` wrapped in `(function(){'use strict';...})();` — 43 globals removed from `window` scope.
- 🔗 **12 Public APIs exposed:** Functions called from inline HTML handlers explicitly re-exported to `window`.
- ✅ **PM2 verified:** Zero errors post-deploy. `/api/system` + FRVP + SSE all 200.
- 🛡️ **Rollback ready:** `deploy/rollback_arch_d.sh` → `_backup_server_20260513_2059`.

**Previous: v19.9.6 (2026-05-13 ~19:45 WIB) — Omni Stability + Pippin Audit Sprint**
- 🔴 **Symbol Input Fixed:** `sym-input` → `asset-input` (8x). Engine no longer crashes on symbol select.
- 🔄 **Selling Climax wired end-to-end:** `forensics.py` → SSE payload → `omni.js` signals panel.
- 📊 **SRSI 15M Gate + Demand Compression** added to `indicators.py`.

**Previous: v19.9.5 (2026-05-13 ~16:15 WIB) — Macro HMM 6D Stabilization**
- 🧠 **6D Vector Migration:** Macro HMM upgraded from 5D → 6D (+ Conditional Volatility EWMA).
- 🔧 **Signature Fix:** `MacroHMM._assign_labels` aligned with background retraining thread.
- ⚡ **Zero-Latency Warming:** On-demand warming via `macro_warmer.py` verified instant WARMING→WARM.

**Previous: v19.8.1 (2026-05-13 ~11:10 WIB) — Forensic Dashboard Audit & Surgical Cleanup**
- 🧹 **144 Lines Removed:** Dead CSS/HTML/JS amputated from `omni.html`.
- 🎯 **SUPREME DRY:** Extracted `_computeSupremeConfluence()` shared function.
- 🎛️ **HMM Toggles Default ON:** Both engines persist state across reloads.

**Previous: v19.8.0 (2026-05-12 ~11:00 WIB) — Dual-Engine Macro HMM**
- 🧠 **HMM Intelligence Card:** Dual-engine display (Micro Tactical 500ms + Macro Structural 15m) with SUPREME confluence.
- 🚀 **MacroHMM Server:** `/hmm/push_macro` and `/hmm/state_macro` endpoints on Mac microservice (Port 5010).
- 📡 **15m Cron Pipeline:** `omni_engine.py` pushes 5D observation vectors every 900s to Mac.

- 🧠 **Amnesia Prevention:** Removed `soft-reset` trigger on symbol change. HMM warmup buffer persists across coin switches.
- 🛡️ **Router Circuit Breaker:** 150-thread cap + 5s backoff in `hmm_client.py`.
- 📉 **ZeroDivision Guard:** Fixed engine crash on new coins with zero historical variance.

**Previous: v19.7.0 (2026-05-12 ~00:50 WIB) — Tactical HMM Scalper**
- 🤖 **Microservice Split:** HMM engine on Mac (Port 5010), decoupled from OpenWrt.
- ⚡ **6-State Regime Detection:** Live NEUTRAL/ACCUM/MARKUP/DISTRIB/MARKDOWN/EXHAUSTION.

**Previous: v17.9.4 (2026-05-07 ~12:56 WIB) — Dynamic CVD Tiering & UX Exorcism**
- ⚡ **Dynamic CVD Tiering:** Automatically calculates base CVD from 24h volume.
- 🎨 **UI Hardening:** Removed banned purple colors, replaced with teal/cyan.

**Previous: v17.9.3 (2026-05-06 ~23:02 WIB) — Psychology Forensic Clarity & SRSI Velocity**
- 🧠 **Directional Bias:** New UI element in Psychology Forensic answering "price going UP or DOWN?" with clear ↑/↓ labels derived from verdict + flow_dominance.
- ⚡ **SRSI Velocity:** `stoch_rsi_signal()` now computes slope, velocity (RISING/FALLING/FLAT), and falling_knife detection via backward-compatible optional `k_prev` param.
- 🔧 **Dynamic CVD Threshold:** Verdict thresholds scaled by `_cvd_base` tier — altcoins no longer stuck on BALANCED FLOW.
- 🏷️ **Badge Limiter:** Divergence pills capped at max 3 to reduce cognitive noise.
- ❌ **Incident Recovered:** Previous session broke `stoch_rsi()` return type → full restore from `_backup_server_20260506_2238`.

**Previous: v17.8.15 (2026-05-04 ~11:05 WIB) — Dynamic Sniper Watchlist**
- 🛡️ **Dynamic SQLite Watchlist:** Replaced hardcoded array with dynamic persistence via `sniper_cache.db` (Table: `sniper_watchlist`).
- ⚡ **All-Time History API:** Added background pagination engine to safely download massive history (1h, 4h, 1D) for new coins without rate-limiting PM2 core processes.
- 🎨 **Sniper Dashboard:** UI supports dynamic adding/removing coins on the fly. Non-destructive design (`active=0`) protects downloaded data.

**Previous: v17.8.14 (2026-05-04 ~08:40 WIB) — Omni Watchlist Capacity Audit**

**Previous: v17.8.13 (2026-05-03 ~20:35 WIB) — Market Dashboard Surgical Cleanup**
- 🧹 **UI Pruning:** Decommissioned Pump, Dip, and Toxic hunters from `market.html` to exclusively focus on the Pre-Move Hunter, significantly reducing browser rendering overhead.
- 🗑️ **Backend Purge:** Safely deleted `toxic_scanner.py` from both local and remote nodes. Purged unused routes from `immortal_sniper.py` and updated `fast_deploy.sh`.
- 🎨 **CSS Restoration:** Fixed a critical CSS nesting bug that prevented Pre-Move Hunter's timeframe buttons from rendering correctly.

**Previous: v17.8.11 (2026-05-03 ~10:45 WIB) — Omni Forensic Stabilization & Structural Fixes**
- 🏥 **Backend Alignment:** Added missing `flow_divergence`, `counter_signal`, `atr_5m`, `srsi_3m`, and `srsi_5m` telemetry into the SQLite `omni_signals` DB schema.
- 🛡️ **Micro-Overheat Diagnostic:** Upgraded `omni_logs.html` and `omni_performance.html` AI logic to correctly identify "Micro Overheat Block" instead of blindly blaming Tension.
- 🏷️ **Tactical Signals:** `SQUEEZE_TARGET` correctly styled in the forensic table.

**Previous: v17.8.9 (2026-05-02 ~19:15 WIB) — Institutional Macro Sentiment Integration**
- 🐋 **Whale Tracker:** Integrated `topLongShortAccountRatio` (Top Traders) forensics.
- 🏎️ **High-Freq Macro:** Upgraded macro resolution from 1h to **5m granularity**.
- 📡 **Institutional Radar:** New UI panel in `omni.html` displaying Whale vs Retail L/S position flow.
- 🔗 **Data Bridge:** Enabled full exposure of macro forensics to the SSE stream.

**Previous: v17.8.8 (2026-05-02 ~18:50 WIB) — Extreme Resource Optimization**

**Latest: v17.8.8 (2026-05-02 ~18:50 WIB) — Extreme Resource Optimization**
- 🧛 **CPU Vampire Killed:** Terminated a hidden `netstat` loop (PID 18132) that was scanning network tables every 0.1s. CPU load dropped from 30% sys to <5% idle.
- 🚫 **Bing Stalking Stopped:** Permanently disabled `hgled` service. Stopped the 172,000+ daily DNS requests to Bing.com used for LED indicators.
- 🧹 **AdGuard Detox:** Cleared 124MB `querylog.json` and reduced retention from 90 days to 24 hours. Optimized AdGuard memory footprint.

**Previous: v17.8.7 (2026-05-02 ~14:15 WIB) — Surgical Stabilization & High-Speed SSE**
- ⚡ **Non-Blocking Engine:** Refactored `_ws_ensure` to be asynchronous. Engine no longer waits for kline history, eliminating the 11s lag during symbol swaps.
- 🚫 **Ghost Symbol Blacklist:** Implemented `_invalid_symbols` tracking to instantly drop invalid symbols (like `BUSDT`), preventing repetitive blocking REST calls and CPU spikes.
- 💓 **SSE Heartbeat:** Added 15s server-side heartbeat and anti-buffering headers (`X-Accel-Buffering: no`). Fixed persistent "Reconnecting" issues on OpenWrt/Tailscale.
- 🏎️ **Latency Buffering:** Increased `bookTicker` TTL to 10s to absorb intermittent network latency without triggering UI freezes.

**Previous: v17.8.1 (2026-05-02 ~06:15 WIB) — Full Transparency & Mac Thermal Fix**
- 🛡️ **DNS Promotion:** AdGuard Home promoted to Port 53. `dnsmasq` moved to 5353. Full per-client visibility achieved.
- 🔗 **Tailscale Hardened:** Executed `tailscale up --accept-dns=false`. Prevented Tailscale from hijacking `/etc/resolv.conf`.
- 🔍 **Bing Solved:** Identified `internet-indicator` (LED script) as the source of Bing localhost queries. System healthy.
- ❄️ **Mac Thermal:** implemented `.gitignore` for `BACKUP/` folder. Reduced Antigravity CPU from 238% to <15%.

**Previous: v17.6.1 (2026-05-01 ~07:45 WIB) — DNS Hijacking Mitigation**
- 🛡️ **Router DNS Fix:** Forced OpenWrt's local `/etc/resolv.conf` to use `127.0.0.1`. Bypassed Biznet's transparent proxy hijack on Port 53 which was blocking the Python engine from reaching AWS Cloudfront (`fapi.binance.com`).
- ⏱️ **REST Timeout Reverted:** Restored `_fetch` timeout from `2.5s` back to `8s` after confirming DNS lookup was the root cause of API stall, preventing UI blank-outs.

**Previous: v17.5.2 (2026-04-30 ~23:10 WIB) — SSE Stabilization & WebSocket API Fix**
- ⚡ **SSE Stream Deployed:** `/api/omni/stream` endpoint added to replace REST polling for forensics.
- 🛠️ **WS URL Patch:** Updated Binance WebSocket URL to use routed endpoint `market/ws/` per new Binance API specs — fixed "Connected but Silent" bug.
- 💓 **WS Heartbeat Fallback:** UI now detects silent WebSocket drops (<2s activity) and automatically falls back to SSE stream to prevent `—` price freeze.
- 🔄 **P&L Sync:** Injected real-time WS price into SSE data payloads for sub-1ms P&L and Distance-to-Target calculations.

**Previous: v17.4.1 (2026-04-30 ~10:42 WIB) — Backend Split & Rate Limit Hardening**
- ⚡ **Backend Split:** `immortal_logger.py` (port 5003) isolated forensic reads from core trading engine (port 5002). No more SQLite lock contention or Flask thread starvation on `omni.html`.
- 🔒 **Watchlist Hard Cap:** `api/logs/watchlist` POST now rejects additions beyond 5 coins with explicit 400 error — prevents inadvertent Binance rate limiting.
- 🛡️ **`loadSymbols()` Fix:** Replaced direct `https://fapi.binance.com/fapi/v1/exchangeInfo` browser call with hardcoded USDT perps list — zero Binance REST on page load.
- 🐢 **`bookTicker` ttl=3:** REST polling reduced by 66%. Re-applied after restore wiped it.
- 🗄️ **SQLite WAL Mode:** Logger now opens DB with `PRAGMA journal_mode=WAL` for concurrent read safety.
- 🔄 **PM2 State Saved:** 3 processes persisted (`alligator`, `immortal-sniper`, `immortal-logger`).

**Previous: v17.4.0 (2026-04-30 ~07:47 WIB) — Flow Divergence Engine + Incident Recovery**
- ❌ Engine crash from unverified WS price migration. Recovered via `_backup_20260430_0839`.
- ✅ Fixed `below_count` uninit bug in `narrative.py`.
- ✅ Fixed SQLite `dict` binding error in `immortal_sniper.py` (srsi parameter 9).

**Previous: v17.3.2 (2026-04-30 ~00:40 WIB) — DNS Chain Fix & Tailscale Funnel**
- 🛡️ AGH DNS-Chain Restoration: `dnsmasq` upstream → `127.0.0.1#5354` with `strictorder`.
- 🌐 Tailscale Funnel Remapping: LuCI @ root (443), AGH @ 10000, Sniper @ 8443.
- 🔒 ISP Hijack Immunity: Force-DNS firewall re-verified.

---

## 🗺️ Immortal Ecosystem Filesystem Map
> Base Mount: `/mnt/mmcblk2p4/`

| Path | Role | Key Files |
|------|------|-----------|
| `/immortal-sniper/` | **Engine Root** | `*.py`, `sniper_cache.db` (Prices) |
| `/data/logs/` | **Forensics** | `omni_logs.db` (SQL), `frvp_history.db` (FRVP), `*.jsonl` (TG Logs) |
| `/data/preanalysis/` | **SRSI Data** | Klines used for SRSI/AIx calc |
| `/data/` | **System State** | `arming_state.json`, `watched_coins.json` |

---
*(End of State Document)*

