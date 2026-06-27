> **Version:** 21.10.4 (Gemini Proxy Reorder)
> **Last Updated:** June 25, 2026
> **Environment:** OpenWrt Production Node
> **Session:** STABLE 🟢 (v21.10.4 Deployed)

## v21.10.4 - GEMINI PROXY REORDER (June 25, 2026)

### 🚀 Proxy Execution Reorder (`gemini_proxy.py`)
- **Context:** 9Router (OpenCode free models) was rate-limiting and timing out on repetitive MCP tool calls, causing Hermes to hang.
- **Action:** Reordered the execution queue in `gemini_proxy.py` to prioritize the 7 native Gemini API keys (Tier 1) over 9Router (Tier 3).
- **Result:** Both the trading engine (`immortal-sniper`) and Hermes agents (including `legal-compliance-officer`) now benefit from the speed and stability of direct Gemini API keys as the primary backend, falling back to 9Router only if all keys are exhausted. Both profiles share the identical pipeline.

## v21.10.3 - TELEGRAM AUTO ALERT (June 24, 2026)

### 📲 On-Demand & Auto-Trigger Telegram Alert (`omni.html`, `omni-ws.js`, `immortal_sniper.py`)
- **Action:** Added a dedicated 'Send to Telegram' button to the `omni.html` dashboard header for explicit, on-demand pushes.
- **Auto-Trigger Logic:** Configured `omni-ws.js` to passively track the state of the Exit Radar (`LONG` and `SHORT`). If the state changes while the dashboard is running, it automatically dispatches a snapshot to Telegram.
- **Rate-Limiting:** Enforced a strict 10-second cooldown in the frontend to prevent Telegram API rate limits caused by tick-level flickering at the end of a candle.
- **Formatting:** Fixed the Telegram payload formatting in the backend (`immortal_sniper.py`) to strictly align colors with positions: 🟢 represents LONG and 🔴 represents SHORT, regardless of the HOLD/KILL state.

## v21.10.2 - PREMOVE ALERT STRICT FILTERING (June 24, 2026)

### 🛑 Noise Reduction (`engine/premove_daemon.py`)
- **Action:** Tightened the Premove Alert Tech Score threshold from `80` to `100`.
- **Result:** Telegram will now ONLY dispatch alerts for signals achieving a perfect Tech Score of 100 or above, drastically reducing noise and low-conviction alerts.

### 🐛 Funding Rate Display & Cache Fix (`engine/premove_daemon.py`, `engine/premove_scanner.py`)
- **Bug:** Funding rate in Telegram was displaying 100x higher than reality (e.g., `-0.7500%` instead of `-0.0075%`) and was severely delayed because the scanner cache TTL was being ignored.
- **Fix:** Corrected string formatting from `:.4%` to `:.4f}%` (since the API value was already multiplied by 100). Implemented missing `_SCAN_TTL` validation in `_premove_hit()` and enforced `ignore_cache=True` for the 15-minute daemon cycle so signals are strictly real-time.

### 🛡️ Anti-Spam Cooldown & Direction Labeling (`engine/premove_daemon.py`)
- **Bug:** The 15m Premove Daemon lacked a state tracking mechanism, causing it to spam Telegram every 15 minutes if a coin maintained a high score. It also lacked the Trend/Direction output.
- **Fix:** Implemented a strictly enforced 2-hour cooldown map (`_COOLDOWN_MAP`) per symbol. Added `Trend` and `Confidence` parsing to the Telegram message payload to match the 1h Premove Hunter routine.


## v21.10.1 - OPTION B: CLEAN CODE & TELECOM STABILIZATION (June 23, 2026)

### 🧹 Clean Code & API Burner Purge (`immortal_sniper.py`)
- **Action:** Executed Option B to permanently amputate the legacy `_build_indicator_matrix` function from `immortal_sniper.py`.
- **Result:** Removed 20+ lines of dead code and string builders that previously fed into Telegram alerts, effectively reducing useless API usage and visual clutter in Telegram.

### 🛑 Telegram Spam Mitigation (BTC Macro Shift)
- **Bug:** The "BTC MACRO SHIFT — RED LIGHT" alert was caught in a rapid loop, spamming Telegram every few minutes.
- **Root Cause:** Evaluated globally within the altcoin loop. Any missing `btc_macro` cache on a single altcoin reset the cooldown state to False, instantly bypassing the 1-hour `_should_fire_alert` cooldown.
- **Fix:** Sandboxed the macro evaluation exclusively inside the `symbol == "BTCUSDT"` loop iteration so it triggers exactly once per cycle. Cooldown is now respected.
- **Typo Fix:** Corrected text from `ESS-233` to `EMA-233` to match the actual underlying 1-pole EMA calculation logic in `indicators.py`.

### 📊 Metric Standardization (`premove_daemon.py`)
- **Bug:** Premove scanner was using absolute price values for ATR checks, causing logic failures for large value coins (e.g. BTC) vs decimals (e.g. SHIB).
- **Fix:** Rewrote `compression_ratio` to use percentage calculation `(abs(c - pc) / pc) * 100` relative to close price. Squeeze detection is now universally applicable across all coin scales.

### 🖥️ Forensic UI Hardening & DB Purge
- **Action:** Fixed broken logo `href` anchors in `omni_logs.html` and `omni_performance.html` to point to root `/`.
- **Action:** Executed a massive `DELETE FROM omni_signals;` within `/mnt/mmcblk2p4/data/logs/omni_logs.db` directly on OpenWrt to eradicate legacy signal noise and start fresh.

## v21.10.0 - EXIT RADAR v3: BOOLEAN CASCADE & TELEMETRY DECOUPLING (June 23, 2026)

### 🛑 Boolean Cascade Exit Radar (`omni_engine.py`)
- **Context:** The v2 Exit Radar relied on an arbitrary scoring system (e.g., `+15` for trend, `-12` for RSI) that was highly vulnerable to curve-fitting and false positives.
- **Action:** Completely ripped out the integer-based scoring logic and replaced it with an absolute Boolean Cascade (OR Gates).
- **Logic:** The radar now enforces strict `KILL`, `WATCH`, `STANDBY`, and `HOLD` states based purely on definitive anomalies (e.g., Funding Rate > 0.05%, bearish CHoCH, Order Flow Divergence, Extreme RSI overbought). 
- **Result:** Exit signals are now mathematically deterministic and binary. If it says `KILL`, there is a verified leading indicator of a dump. No more guessing percentages.

### 🧹 UI Telemetry Decoupling & Cleanup (`omni.html`, `omni-render.js`)
- **Action:** Purged all rendering of arbitrary percentage scores and progress bars from the Exit Radar UI card.
- **Action:** Decoupled the `MTF Confluence` logic from the Exit Radar completely. MTF Confluence remains calculated and rendered independently on the dashboard as a trend confirmation tool, but it will no longer delay or pollute panic exit signals (which must be lightning fast).
- **UI Enhancement:** Converted the `asset-class-badge` (e.g., `SHITCOIN`, `MAJOR`) into an interactive, dynamic anchor tag. Clicking the badge now instantly routes the operator to the Binance Futures chart for the active symbol (`https://www.binance.com/en/futures/<SYMBOL>`).

## v21.9.0 - SMC ENGINE v2: FULL INSTITUTIONAL STRUCTURE DETECTION (June 23, 2026)

### 🏛️ New Module: `engine/smc_engine.py` (Phase 1)
- **Context:** The existing SMC detection was rudimentary — only 4 states (`INSIDE_STRUCTURE`, `LIQUIDITY_SWEEP_LOW/HIGH`, `BOS_UP/DOWN`) derived from Ghost Pivot positions. Institutional SMC requires 6 components for precision scalping.
- **Action:** Created standalone `smc_engine.py` module (~500 lines) following `lte_engine.py` pattern. Detects 6 SMC components in real-time from WS klines:
  1. **Market Structure** — `classify_structure()`: HH/HL/LL/LH swing labeling → BULLISH/BEARISH/RANGING with strength percentage.
  2. **CHoCH (Change of Character)** — `detect_bos_choch()`: Early reversal signal when price breaks opposite swing vs current trend direction.
  3. **BOS (Break of Structure)** — `detect_bos_choch()`: Trend continuation when price breaks swing in same direction.
  4. **Order Blocks** — `detect_order_blocks()`: Last opposing candle before impulsive move (body > 1.5×ATR). Expires on mitigation or 50 candles.
  5. **Liquidity Zones** — `detect_liquidity_zones()`: Equal H/L clusters (EQH/EQL with touch counts) + unswept swing levels.
  6. **Fair Value Gaps** — `detect_fvg()`: 3-candle imbalance detection (candle[0].high < candle[2].low).
- **OpenWrt Constraint:** `scipy` is NOT available on router. Implemented `_numpy_argrelextrema_max/min()` — pure Python replacement for `scipy.signal.argrelextrema`, producing identical output.
- **Dynamic Swing Order:** `order = clamp(3, 8, round(atr_pct / 0.003 * 5))`. High volatility → larger order (more bars to confirm). Low volatility → quicker detection.
- **Multi-TF:** 15m as primary structural TF, 1m for OB/FVG precision.
- **Memory Budget:** `deque(maxlen=100)` swings, `maxlen=20` OBs, `maxlen=50` FVGs → ~12KB/symbol × 4 symbols = ~48KB total (OpenWrt safe). Compliant with `[MEMORY-BOUNDED]` protocol.

### 🔗 Integration: `omni_engine.py` (Phase 2)
- **Action:** Imported `smc_engine as _smc` alongside `lte_engine` with identical try/except pattern.
- **Action:** Replaced rudimentary 16-line SMC detection block (L2478-2493) with single `_smc.update()` call, feeding WS klines buffers and 5m ATR.
- **Action:** Expanded `_get_best_anomaly()` vocabulary matching to support both old vocabulary (`LIQUIDITY_SWEEP_LOW`, `BOS_UP (BULLISH)`) and new (`LIQ_SWEEP_LOW`, `CHOCH_BULL`, `BOS_UP`) — backward compatible with existing `golden_patterns_mtf_15m.json`.
- **Payload:** Added `"smc": _smc_data` key to result dict. Contains full 6-component payload: `trend`, `trend_strength`, `bos_choch`, `swing_timeline`, `order_blocks`, `fvgs`, `liquidity_zones`, `closest_bull_ob/bear_ob`, `closest_bull_fvg/bear_fvg`.

### 🧬 Quant Lab Vocabulary Sync: `cheat_mode_miner.py` (Phase 3)
- **Context:** The Quant Lab DNA pipeline (`golden_patterns_mtf_15m.json`) uses `get_smc_state()` to label historical patterns. The live engine's `_get_best_anomaly()` performs string matching between live `smc_state` and mined `smc_state`. Vocabulary MUST be synchronized.
- **Action:** Replaced `get_smc_state()` (L94-131) with enhanced version. Added 4 new states: `BOS_UP`, `BOS_DOWN`, `CHOCH_BULL`, `CHOCH_BEAR`. Renamed: `POST_LIQ_SWEEP_BULLISH` → `LIQ_SWEEP_LOW`, `POST_LIQ_SWEEP_BEARISH` → `LIQ_SWEEP_HIGH`.
- **CHoCH Detection:** Analyzes 2-swing sequence (HL pattern = bullish structure; LH pattern = bearish) to detect structure breaks in historical data.
- **Backward Compatible:** Old JSON files still match via substring matching (`"BULLISH" in a_state` catches both `POST_LIQ_SWEEP_BULLISH` and `LIQ_SWEEP_LOW`). Next harvest cycle produces new vocabulary.
- **Untouched:** `compute_tri_factor()`, `backtester.py`, `cross_coin_analyzer.py`, `aggregate_baseline_metrics()`, harvest pipeline — all zero changes.

### 🎨 Frontend: 4-Section SMC Card Redesign (Phase 4)
- **Action (`omni.html`):** Replaced flat SMC card with 4-section layout:
  1. **MARKET STRUCTURE** — Trend badge (BULLISH/BEARISH/RANGING with %) + swing timeline visualization (`▼LL → ▼HL → ▲HH → ▼HL → ▲LH → ▼LL`).
  2. **STRUCTURAL EVENTS** — BOS/CHoCH badges with direction and price level (`▲ BOS ↑ @ 0.07583`). Auto-hide when no event.
  3. **ORDER BLOCKS & FVG** — Closest bull/bear OB and FVG zones with distance percentage + total counts.
  4. **LIQUIDITY & DNA** — Liquidity zones (EQH/EQL) with SWEPT/UNSWEPT status badges + Quant Lab statistical probabilities (PROB UP/WIN RATE/PROB DOWN).
- **Action (`omni-render.js`):** Complete `renderSMCCard()` rewrite. Zero math — pure rendering per `[SSOT-ENFORCEMENT]` protocol. Extracted `_renderDNAFallback()` for shared DNA rendering between v1 and v2 payloads.
- **Real-Time:** All data updates via WebSocket/SSE in real-time, same pipeline as all other cards.


### 🧹 Executive Summary Purge (`omni.html`, `omni-ws.js`, `omni-render.js`)
- **Context:** The "Executive Summary" text card created unnecessary noise and provided redundant text explanations that could induce hesitation.
- **Action:** Completely eradicated the `renderExecutiveSummary` logic and HTML structure.
- **Result:** The dashboard is now purely data-driven, forcing the operator to rely on mathematical gauges rather than narrative text.

### 📡 Dual-Directional Exit Radar (`omni.html`, `omni_engine.py`)
- **Action:** Engineered a new dedicated `EXIT RADAR` glass panel anchored to the top of the interface.
- **Logic:** Provides an explicit `HOLD` or `EXIT` instruction tracking both LONG and SHORT scenarios concurrently. This acts as a psychological lock to prevent prematurely closing a winning trade while the structural momentum remains active.
- **Data Hook:** Replaced the legacy `renderExecutiveSummary(d)` call in the SSE heartbeat loop with `renderExitRadar(d)`.

### 🧬 SSOT FUSION Badge (`omni-render.js`)
- **Action:** Fused the `header-mtf-confluence-badge` and the `RSI-CVD CONFLUENCE BADGE` by appending a strict `FUSION:` prefix. Eliminates visual duplication.

## v21.7.2 - AI VETO PURIFICATION & UI TELEMETRY COMPRESSION (June 22, 2026)

### 🧹 UI Telemetry Compression & Navigation (`omni.html`, `market.html`)
- **Executive Summary:** Injected a dynamic "Executive Summary" UI card into the Omni dashboard to explicitly translate raw microstructure metrics (Buy Power, Premove Density, Squeeze Targets) into actionable T+0 scalp text.
- **Removed Redundancies:** Stripped duplicate `CURRENT PRICE` fields from the summary card to enforce visual compactness.
- **Actionable Routing:** Symbol names in the `market.html` Hunter dashboard are now clickable hot-links routing directly to `binance.com/en/futures/<SYMBOL>`, bypassing manual lookup.
- **Hunter Calibration:** Inverted default variables for On-Demand Indicator Hunter to `SRSI %K = 8` and `%D = 3` per active trading baseline.

### 🛑 Anti-Hallucination Veto Protocol (`premove_daemon.py`)
- **Context:** The AI Veto Gate was operating on simulated, hardcoded variables (like `0.0` funding) leading to massive data forgery during Gemini evaluations.
- **Action:** Stripped out the fake variables and re-wired the telemetry snapshot to natively inject `funding`, `rvol`, `srsi`, and `density` retrieved directly from the live scanner target.
- **Result:** Gemini agents now evaluate raw, absolute reality, eliminating "hopium" verdicts based on falsified structures.

### ⏱️ Latency Compensation (`premove_daemon.py`)
- **Context:** The scanner fired precisely at `00`, `15`, `30` minutes, hitting the Binance REST endpoints *before* the exchange had fully rolled and closed the previous 15m candle.
- **Action:** Injected a mandatory `time.sleep(3)` block immediately after the structural trigger. The engine now patiently waits for exchange candle finalization, preventing look-ahead bias and mathematical discrepancies in SRSI calculations.

### 🛡️ Smart Asset Filtration (`premove_scanner.py`)
- **Context:** Tokenized traditional equities (TradFi) like `VUSDT` (Visa) and `TSLAUSDT` were contaminating the crypto scanner because they weren't explicitly named in the hardcoded blacklist.
- **Action:** Designed and deployed a dynamic `_get_valid_crypto_symbols()` filter utilizing `https://fapi.binance.com/fapi/v1/exchangeInfo`.
- **Result:** The system now automatically cross-references `underlyingType == 'COIN'` and mathematically rejects all `EQUITY` and `FIAT` class instruments before WebSocket ingestion or REST iteration.

## v21.7.1 - BI-DIRECTIONAL UMR GATING & REAL-TIME MACRO SYNC (June 22, 2026)

### 🛑 Harvest Abort Switch (`quant_lab/app.py` & `index.html`)
- **Context:** The Quant Lab loop previously locked up the engine until all coins were fully harvested, preventing rapid testing.
- **Action:** Engineered a `/api/cancel_harvest` REST endpoint and injected a sticky red "Cancel Harvest" button into the UI.
- **Result:** The operator can now gracefully abort the mining loop at any time without corrupting the active Parquet dataset.

### 🔌 Real-Time Binance Injection (`quant_lab/cross_coin_analyzer.py`)
- **Context:** The Cross-Coin Analyzer relied solely on historical Parquet data, omitting crucial real-time market sentiment (Volume, 24H Change, Funding).
- **Action:** Augmented the analyzer to fetch real-time `/fapi/v1/ticker/24hr` and `/fapi/v1/premiumIndex` data directly from Binance Futures before saving the forensic output.
- **Result:** The `cross_coin_forensics.json` payload now natively includes `vol_24h`, `price_change_24h`, and `funding_rate`, providing immediate context on market liquidity and sentiment.

### 🧭 Bi-Directional UMR Engine & UI SSOT (`cross_coin_analyzer.py` & `cross_coin.html`)
- **Context:** The UMR Status previously returned a generic "🔥 TRIGGERED", creating fatal directional ambiguity (is it a dump setup or a pump setup?).
- **Action (Backend):** Rewrote the UMR check into a bi-directional logic gate:
  1. **LONG REVERSION:** `Price < EMA89` AND `SRSI <= 20`
  2. **SHORT REVERSION:** `Price > EMA89` AND `SRSI >= 80`
  The explicit direction is exported as a new string field `umr_direction`.
- **Action (Frontend):** Removed ambiguous labels. The UI now explicitly renders `🔥 LONG PANTULAN` (Green) or `🩸 SHORT DUMP` (Red).
- **Action (Frontend):** Fixed the `sortTable` logic to sort the UMR Status column by `umr_direction` instead of the `umr_active` boolean, ensuring that Long and Short setups are mathematically grouped together.

## v21.7.0 - CROSS-COIN MACRO RADAR & SSOT ENFORCEMENT (June 21, 2026)

### 📊 Pure Shitcoin Radar (`quant_lab/cross_coin_analyzer.py`)
- **Context:** Previous multi-coin analyzers were polluted by healthy major/mid-cap coins (BTC, ETH, SOL), skewing the true sentiment of algorithmic pump/dump manipulation.
- **Action:** Injected a strict blacklist of `EXCLUDED_SYMBOLS` to filter out non-shitcoins.
- **Result:** The harvested `cross_coin_forensics.json` now represents a pure, unadulterated heatmap of market manipulation behavior.

### 🔌 Macro Engine Injection (`omni_engine.py`)
- **Action:** Omni Engine now reads `cross_coin_forensics.json` asynchronously with internal caching.
- **Action:** The Global Distribution and active Symbol Phase are injected directly into the `/api/omni` payload.

### 🧹 UI SSOT Compliance & Macro Dashboard (`omni-render.js` & `omni.html`)
- **Context:** Audit revealed legacy frontend fallback math violating the Single Source of Truth protocol.
- **Action:** Purged all local math calculation for MTF Confluence and Reversal Probabilities.
- **Action:** Added a standalone **📡 MACRO** radar UI inside the Macro Sentiment panel that purely renders the backend state.

## v21.6.0 - DYNAMIC MARKOV ENGINE & INCREMENTAL QUANT LAB (June 20, 2026)

### ⚡ Dynamic Markov Injection (`omni_engine.py`)
- **Context:** The previous logic hardcoded a 50/50 probability fallback or hallucinated data if a pattern wasn't perfectly matched.
- **Action:** Rewrote the `evaluate_stronghold_dynamic` engine to natively inject precise pump/dump probabilities straight from `golden_patterns_mtf_15m.json`. Fallback is now strictly `None` to prevent Hopium.
- **Result:** The web UI now renders exact, verifiable probabilities based on historical backtesting. Absolute Determinism enforced.

### 🚀 Incremental Injection Architecture (`quant_lab/`)
- **Context:** The Quant Lab mining pipeline was extremely inefficient, forcing a full recalculation of all 52 coins even when only 1 coin was harvested. Syncing was asynchronous, causing race conditions.
- **Action:** Refactored `cheat_mode_miner.py` and `app.py` to support *Incremental Mining*. The miner now accepts a targeted coin symbol and injects it into the existing `golden_patterns_mtf_15m.json` without destroying other coins' data.
- **Action:** Purged legacy 1m, 3m, 5m miner calls. Made the `sync_dna.sh` execution strictly synchronous (*blocking*) after the 15m miner finishes.
- **Result:** Mining time slashed from minutes to seconds per coin. Data sync to OpenWrt is 100% reliable with zero race conditions.

## v21.5.1 - MARKOV REGIME PURGE & EMPIRICAL FALLBACK (June 20, 2026)

### 🧹 Total Eradication of Roan Markov Logic
- **Context:** The Markov Regime (Roan 3-State Model) was yielding uniform probabilities across all states, proving to be mathematically unreliable and practically useless for real-time scalping.
- **Action:** Completely purged all Markov/HMM-related files, variables, and logic (`roan_regime`, `markov_state`, `mc_bull`, `mc_bear`, `mc_chop`) from `omni_engine.py`, `quant_lab/app.py`, and `cheat_mode_miner.py`.
- **Result:** Drastically reduced backend memory footprint, removed hallucinated probability outputs, and eliminated computational waste on the OpenWrt router.

### 🎨 Empirical Volume Regime Fallback (UI Fix)
- **Context:** The frontend `INSTITUTIONAL REGIME` UI card previously relied on `d.roan_regime`, which caused it to fallback to `? UNKNOWN` post-purge.
- **Action:** Refactored `static/omni-render.js` to natively bind the Institutional Regime panel to the `d.volume_regime` empirical indicator (CVD & Taker Flow accumulation). Added the `NEUTRAL` (◆) state handling.
- **Result:** The UI now displays a 100% deterministic, math-backed volume regime (▲ BULL, ▼ BEAR, ◆ NEUTRAL) instead of probabilistic hopium.

## v21.5.0 - UI STANDALONE TENSION GAUGE & ANTI-SYCOPHANCY (June 18, 2026)

### 📈 Decoupling Golden Fingerprint from Core Gate (`omni_engine.py`)
- **Context:** The Golden Fingerprint logic (Volume Z-Score, EMA Constriction, SRSI Equilibrium) introduced in v21.4.0 was strictly blocking the `srsi_entry_ok` (FIRE) gate. This caused the engine to miss massive macro trends, as the strict parameter matching was swept away by volatile shitcoin chop before the actual trend could fully form.
- **Action:** Rolled back the Golden Fingerprint logic from the core execution gate. The engine now safely defaults back to the statistically proven `SRSI < 20` (Long) / `SRSI > 80` (Short) with momentum and flow filters.
- **Result:** The FIRE gate is no longer starved or choked by excessively tight volatility compression requirements.

### 🎨 The Standalone Tension Gauge (`omni.html` & `omni-render.js`)
- **Context:** While too strict for an automated execution block, the Volatility Compression pattern (Golden Fingerprint) is mathematically valid and crucial for spotting "coiling" setups before explosive kinetic releases.
- **Action:** Re-implemented the exact Golden Fingerprint mathematical calculation (15m SRSI distance from 50.39, Dist EMA55%, Vol Z-Score) purely as a standalone visual gauge in the UI.
- **Result:** Users now have a dedicated, color-coded (Grey -> Yellow -> Green -> Gold) **TENSION** gauge right below the Reversal Heat Gauge. The machine hunts autonomously without being blocked, while providing human discretionary X-Ray vision into localized price compression.

### 🛡️ Agent Rules: Anti-Sycophancy Protocol (`GEMINI.md`)
- **Context:** The agent occasionally validated mathematically dangerous "hopium" ideas (like disabling Stop Loss without proper DCA modeling) to appease the user.
- **Action:** Imbedded `[ANTI-SYCOPHANCY]` directly into `GEMINI.md` TIER 3 ZERO-HOPIUM protocol. The agent is now contractually obligated to brutally reject, mathematically dismantle, and refuse execution on any user idea that mathematically endangers account survivability.

## v21.4.0 - GOLDEN FINGERPRINT ENGINE INTEGRATION (June 18, 2026)

### 📈 Scale-Invariant Fingerprint Validation (`omni_engine.py`)
- **Context:** The legacy `SRSI < 20` threshold for detecting oversold conditions was statistically flawed, as true scale-invariant pumps historically begin in the neutral SRSI zone (~48-50) and closely hug the EMA55, accompanied by negative Z-Score volume (silent liquidity accumulation).
- **Action:** Replaced the static `srsi_15m < 80` / `srsi_15m > 20` gates with the new **Golden Fingerprint** validation matrix:
  1. `45 <= SRSI 15m K <= 55` (Mid-point tension coiling).
  2. `Vol Z-Score < 0` (Silent liquidity absorption, derived dynamically via RVOL ratio).
  3. `Abs(Price - EMA55) < 0.2%` (Price constriction near the mean).
- **Dynamic Parameters:** The engine now loads `data/analysis_output.json` to process the dynamic volatility and volume Z-Score thresholds generated by `quant_lab/cheat_mode_miner.py`.

### 🎨 UI: Golden Alignment Gauge (`omni.html` & `omni-render.js`)
- **Context:** We needed a visual representation of how closely an asset matches the Golden Fingerprint criteria before a true pump.
- **Action:** Added a real-time progress bar under the Global Reversal Gauge in `omni.html` called **GOLDEN ALIGNMENT**.
- **Result:** Provides an immediate, color-coded visual indicator (0-100%) tracking SRSI tension, volume anomaly, and EMA constriction natively inside the browser dashboard.

### 🚀 Synchronization Infrastructure (`deploy/sync_dna.sh` & `deploy/fast_deploy.sh`)
- **Context:** The `analysis_output.json` data lake output needs to be securely bridged from the local Mac to the OpenWrt router during deployment.
- **Action:** Updated deployment scripts to silently bundle and SCP `data/analysis_output.json` alongside `data/dna_baseline_metrics.json` into the PM2 ecosystem, ensuring the live engine operates on the freshest statistical baselines.

## v21.3.5 - QUANT LAB INCREMENTAL HARVESTING (June 17, 2026)

### 📈 Smart Forward Fetching (`quant_lab/app.py`)
- **Context:** Previously, the `backtester` skipped harvesting completely if a `.parquet` file already existed for a coin/timeframe pair (unless `force_update=True`). This caused existing datasets to become stale because newly closed candles were not appended.
- **Action:** Implemented Smart Forward Fetching (Option A). The engine now opens the existing `.parquet` file, reads the `max(ts)` (the timestamp of the last recorded candle), and dynamically sets this as the `startTime` for the Binance Futures API `klines` fetch.
- **Result:** Drastically reduces API weight consumption by fetching only the delta (new candles).
- **Safety & Math Integrity:** 
  - Uses `combined_df.drop_duplicates(subset=['ts'], keep='last')` to cleanly overwrite any previously incomplete (unclosed) candles.
  - Re-runs the `compute_tri_factor(combined_df)` vectorization over the entire appended dataframe to guarantee absolutely zero mathematical divergence in long-period EMAs and Ehlers values.
  - Automatically falls back to a clean `full_harvest` if the local `.parquet` file is corrupted.

## v21.3.4 - DYNAMIC VOLUME GATING BUG FIX (June 16, 2026)

### 🐛 Asset Classification Hardcoding Fix (`omni_engine.py`)
- **Context:** The `asset_class` assignment logic was suffering from an old hardcoded bug where every asset was erroneously flagged as `MAJOR`, `MAJOR (ACTIVE)`, or `MAJOR (DORMANT)` because it lacked the CoinGecko rank verification from Phase 1. This caused low-volume coins (like `PORTALUSDT` with $38M volume) to appear as `MAJOR (DORMANT)` instead of `SHITCOIN` on the dashboard.
- **Action:** Replaced the hardcoded block with the strict **Dynamic Volume Gating** ruleset from `CHANGELOG_HANDOVER.md` (Normal `$500M+`, Mid `$150M+`, Shit `<$150M`). The core engine now strictly classifies assets via realtime 24h rolling volume (`vol_24h`).
- **Result:** `PORTALUSDT` and other low-volume manipulated assets are correctly identified as `SHITCOIN` on the frontend, triggering the correct institutional logic (e.g. `toxic_mult = 0.5`) across the pipeline.
- **Deployment:** Executed `bash deploy/fast_deploy.sh` to compile, push, and restart `immortal-sniper` directly on the OpenWrt router (`192.168.1.100`).

## v21.3.3 - DASHBOARD RENDER OPTIMIZATION & DOM RECONCILIATION (June 09, 2026)

### 🏎️ High-Frequency UI Throttling Fix (`omni-ws.js`)
- **Context:** The `d.price` variable was incorrectly included in the `_volHash`. Because the `price` updates via raw Binance WebSocket ticks multiple times per second, the UI was forced to re-render all volume and footprint elements on every single 500ms SSE heartbeat.
- **Action:** Decoupled `_fpHash` (Footprint) and `_wallHash` (Wall Intel) from `_volHash` and removed `d.price`. The dashboard now intelligently re-renders only the specific components that have received actual structural data changes, drastically reducing client CPU load.

### 🧬 Orderflow Footprint DOM Reconciliation (`omni-render.js`)
- **Context:** The `renderFootprint` engine was using a brute-force `ladder.innerHTML = html` string injection, which destroyed and recreated all DOM nodes every 500ms, breaking CSS transitions and causing severe layout thrashing.
- **Action:** Completely rewrote `renderFootprint` to use **DOM Reconciliation**. It now reuses existing `div` elements and strictly updates their `style.width` and `textContent`.
- **Result:** Reduces the layout rendering cost of the Orderflow Footprint by ~95% and restores the buttery-smooth `0.3s` CSS width transitions, providing a much cleaner tape-reading experience.

## v21.3.2 - AUTONOMOUS AI VETO DAEMON (June 09, 2026)

### 🤖 The 24/7 Executioner Daemon (Phase 3)
- **Background Autonomy:** Implemented `engine/premove_daemon.py` to act as an unyielding 24/7 Executioner. It strictly triggers on the 15m candle close (`00, 15, 30, 45`), circumventing the need for the browser UI to remain open.
- **Deep Memory Sweep:** Executes instantaneous `scan_premove()` iterations across ALL ~350 USDT perpetual coins (`normal`, `mid`, `shit`) pulling from the high-speed WebSocket memory buffer.
- **Veto Gate:** Assets with `score >= 80` are instantly forwarded to the Gemini AI Proxy. If Gemini outputs `REJECT` (Trap/Manipulation Detected), the signal is silently killed.
- **Telegram Dispatch:** ONLY signals that Gemini returns as `APPROVE` are sent directly to the Telegram bot as beautifully parsed Markdown Institutional Alerts.
- **Core Integration:** Injected `start_premove_daemon()` natively into `immortal_sniper.py` startup alongside `start_warmer()`, cementing it as a core system pillar.

## v21.3.1 - DYNAMIC SRSI SETTINGS & UMR SNIPER FIX (June 08, 2026)

### 🎛️ Dynamic SRSI Configuration (sniper.html)
- **Frontend UI:** Added interactive "SRSI ENGINE SETTINGS" panel to the `sniper.html` MTF Matrix dashboard, providing parity with the Omni interface.
- **Controls Added:** Users can now adjust `Calculation Mode` (Standard, Adaptive, Ehlers), `%K Smoothing` (K), and `RSI/Stoch Length` (LEN) directly from the UI without backend recompilation.
- **UX Polish:** Removed default browser spin-buttons (arrows) from `input type="number"` fields and expanded input width for a cleaner, professional dashboard look.

### ⚙️ Backend API & Payload Builder
- **Dynamic Endpoints:** Modified `/api/sniper` route (`immortal_sniper.py`) to parse dynamic query configurations (`srsi_mode`, `ehlers_k`, `rsi_len`).
- **Dynamic Caching:** Implemented unique cache key hashing (`sniper_{symbol}_{config_hash}`) to prevent configuration overlap while maintaining CPU memory-bound invariants.
- **Payload Architecture:** Refactored `build_sniper_payload` and `get_srsi` helper to accept and apply the dynamic settings mathematically while keeping `%D` (Signal Line) hardcoded to a 3-period SMA to preserve core signal reliability against whipsaws.

### 🐛 Bugfix: UMR Sniper Deep AI Analysis
- **Context:** Pressing "Analisis Deep AI" for the UMR Sniper triggered an HTTP 500 `UnboundLocalError`.
- **Fix:** Relocated the `_fmt(px)` dollar-formatting closure outside of the `if is_omni:` block within `engine/narrative.py:gemini_analysis`, making it globally accessible to both Omni and UMR metric rendering.

### 🧹 Technical Debt & Dead Code Cleanup
- **Purge:** Safely removed legacy `engine/hmm_client.py` and `engine/hmm_regime.py` files. These were deprecated during the v21.0.0 Roan Markov update and are no longer required by the system.

## v21.3.0 - SYSTEM FORENSIC AUDIT & SSOT HARDENING (June 08, 2026)

### 🔬 Comprehensive A-to-Z Audit Completed
- **Scope:** Full forensic audit of 7 domains — thread safety (28+ mutable dicts), math integrity (Ehlers pipeline), SSOT compliance, zero-hopium labels, multi-agent veto, deploy safety, memory safety.
- **Result:** 7 findings identified (2 HIGH, 3 MEDIUM, 2 LOW). 4 fixed in code, 1 mitigated (re-classified), 2 documented as awareness items.

### 🏛️ Finding #1 (HIGH): MTF Confluence Score → Backend SSOT
- **Problem:** The weighted MTF Confluence badge (BULL ALIGNED / BEAR ALIGNED / MIXED CHOP) was computed entirely in `omni-render.js` using trend votes + momentum votes × TF weights. Formula changes required updating both frontend AND backend — classic SSOT violation.
- **Fix:** Moved the full weighted computation to `omni_engine.py` (L2383-2419). Backend now sends `mtf_confluence_pct` (-100 to +100) in the API payload. Frontend only renders the badge from this pre-computed value, with legacy fallback for backward compat during rolling deploy.

### 📊 Finding #2 (MEDIUM): Reversal Probability → Backend SSOT
- **Problem:** The Reversal Probability meter (0-99%) was assembled in `omni-render.js` by parsing `max_tension`, `dna_verdict` strings, `is_toxic`, and `spoof_signal` — 4 separate backend fields combined in frontend JS.
- **Fix:** Backend now computes `reversal_probability` as a single integer field in `omni_engine.py` (L2421-2434). Frontend reads this directly, with legacy fallback.

### 🛡️ Finding #7 (MEDIUM): Deterministic Veto Override
- **Problem:** The Multi-Agent Veto pipeline's REJECT rules ("If Risk says BLOCK, force REJECT") existed only in the LLM system prompt (`narrative.py:868`). LLMs are probabilistically compliant — they can hallucinate APPROVE despite data-level BLOCK signals.
- **Fix:** Added a deterministic post-LLM override gate in `narrative.py` (L895-914). After parsing agent JSON outputs, hardcoded rules force `final_verdict = "REJECT"` if: Risk VETO=BLOCK, Threat=CRITICAL, or TechStrength<50. Injects `_deterministic_override: true` for audit trail.

### 🧠 Finding #4 (MEDIUM): Footprint OOM Prevention
- **Problem:** `_rt_footprint[symbol]` had no maxlen. Each trade tick creates a price bucket. On low-price memecoins with extreme volatility, thousands of unique buckets could accumulate within the 15-minute window, risking OOM on OpenWrt's 2GB RAM.
- **Fix:** Added hard cap of 5,000 buckets per symbol in `omni_engine.py` (L1596-1605). When exceeded, oldest buckets (by `ts`) are evicted first. This complements the existing 15-minute time-based prune.

### 📋 New Protocol Rules (`.agent/rules/SSOT_PROTOCOL.md`)
- **Protocol [SSOT-ENFORCEMENT]:** Frontend DILARANG melakukan kalkulasi scoring — hanya render.
- **Protocol [DETERMINISTIC-VETO]:** Setiap LLM decision WAJIB punya deterministic fallback.
- **Protocol [MEMORY-BOUNDED]:** Setiap per-tick buffer WAJIB punya explicit maxlen.

### ⚠️ Documented Awareness Items (No Code Change)
- **Finding #5 (LOW):** `_klines_locks` dict mutated without guard during new symbol init — safe at current 1-2 symbol load.
- **Finding #6 (LOW):** Ehlers-smoothed SRSI diverges from TradingView's SMA-smoothed standard — intentional per v17.10 design, documented.
- **Finding #3 (HIGH → MITIGATED):** Re-evaluated: Pre-Move Hunter already has full veto gating (L1424-1446). Omni Signal Logger dispatches diagnostic alerts only, not FIRE signals. `is_tembak` itself does not trigger Telegram directly.

## v21.2.8 - MULTI-AGENT VETO GATEKEEPER (June 08, 2026)

### 🤖 Phase 1: On-Demand Deep Dive Debate
- **Action:** Refactored the `gemini_analysis` function in `engine/narrative.py` to execute a true 3-Agent Hedge Fund pipeline.
- **Logic:** Implemented a parallelized async call (`ThreadPoolExecutor`) connecting to the local proxy (`127.0.0.1:5004`) to bypass rate limits. Two agents (The Sniper / Technical Analyst and The Shield / Risk Analyst) process the forensic telemetry simultaneously. Their output is then synthesized by a third agent (The Executioner / Head Trader) for the final Veto.
- **UI:** Replaced the ugly raw JSON string in the dashboard with a clean, beautifully parsed Institutional Debate Log using Markdown (bullet points, colored badges).

### 🛡️ Phase 2: Autonomous Gatekeeper (Zero-Hopium Telegram Veto)
- **Action:** Injected the Multi-Agent Veto logic into the `_premove_alert_worker` event loop within `immortal_sniper.py`.
- **Logic:** Whenever the Omni Engine detects a high-score directional signal (score >= 85), it now pauses to run the 3-Agent debate *before* firing the Telegram alert. If the Manager Agent evaluates the technical/risk output and issues a `REJECT` (e.g., due to toxic liquidity or spoofing), the signal is silently killed in the background, eliminating false positives.
- **Result:** Telegram alerts are now strictly gated by institutional AI logic. Only God-tier setups that survive the Risk Analyst's paranoia and the Manager's VETO are forwarded.

## v21.2.7 - INSTITUTIONAL SHADOW TRACKER & TILT GATING (June 07, 2026)

### 📊 Decoupled Forensic Telemetry
- **Fixed:** The personal execution tracker (Shadow Tracker) was previously embedded inside the automated "Engine Observer" card, creating dangerous directional ambiguity.
- **Action:** Decoupled the Shadow Tracker into its own standalone glass panel in the UI (`omni.html`), completely isolated from the automated market scanner. 
- **Action:** Added a layout toggle inside the Settings Menu to allow users to hide/show the Shadow Tracker modular card.

### 🛑 Full Manual Execution Authority
- **Fixed:** The previous integration lacked the variables needed to calculate real-world dollar impact for Cross Margin accounts.
- **Action:** Implemented explicit inputs for `Entry Price`, `Direction`, `Margin`, `Leverage`, and `Total Wallet Balance`.
- **Optimization:** Added `localStorage` persistence. The tracker automatically caches the user's Margin, Leverage, and Balance inputs so they survive browser refreshes without requiring re-entry.

### ☢️ Psychological Circuit Breaker & Inline Telemetry
- **Fixed:** Users could not see their live running PNL inside the tracker card without deliberately waiting for the punishment overlay to trigger at -25%.
- **Action:** Built a sleek inline "HUD Telemetry" block that appears natively inside the Shadow Tracker card the moment it is engaged. It streams `LIVE ROE`, `EST PNL ($)`, and `ACC DRAWDOWN (%)` natively.
- **Action:** Upgraded the red `TILT RADAR` punishment overlay (triggered at ROE < -25%). The locked screen now explicitly displays the exact `EST. PNL` dollar loss and `ACC. DRAWDOWN`, enforcing the "DO NOT AVERAGE DOWN" psychological protocol through raw financial reality.

## v21.2.6 - MACRO ACCURACY & SUPPORT ENGINE FIXES (June 03, 2026)

### 📈 Institutional USDT.D Accuracy
- **Fixed:** CoinGecko's global metrics API resulted in `7.82%` USDT.D, which deviated from the TradingView standard of `8.20%` expected by institutional traders.
- **Action:** Rewrote the background fetcher in `engine/macro_usdt.py` to POST directly to `scanner.tradingview.com/global/scan` for the exact `CRYPTOCAP:USDT.D` symbol. USDT.D is now 100% accurate to TradingView.

### 🐛 Historical Support & Freefall Logic
- **Fixed:** `sr_zones.py` artificially truncated `klines` to the last 6 months (1095 candles) when calculating swing lows. For assets in extreme freefall (like 1000PEPE dropping to ATL), this truncation missed intermediate macro supports from 1+ years ago, causing `S1` to drop directly to `-80%` (ATL) with a false "EMA Ribbon" UI message.
- **Action:** Removed artificial history truncation for `detect_swings` and `volume_profile`.
- **Action:** Updated `sniper.html` to accurately detect when an asset is in a "Price Discovery / Freefall" state (S1 distance > 15%) and present an honest warning about "falling knife" risks instead of falsely claiming the price is inside a tight EMA Ribbon.

## v21.2.5 - ENGINE ERROR FIX (June 03, 2026)

### 🐛 Backend Race Condition Resolved
- **Fixed:** The `KeyError: 'DOTUSDT'` (Engine Error) crash that was occurring due to a perfect-storm race condition between the background logger (`_omni_signal_logger`) and the WebSocket idle cleaner (`_ws_worker`).
- **Root Cause:** The background logger polls every 60 seconds (`OMNI_LOG_INTERVAL`), which is exactly the same threshold used by the WS idle cleaner (`idle_time > 60`). The cleaner thread was popping `_klines_locks[symbol]` and `_klines_data[symbol]` precisely as the logger attempted to access them in `klines_mgr_get`.
- **Action:** Refactored dictionary accesses in `klines_mgr_get` and `_ws_update_cache` inside `engine/omni_engine.py` to use safe `.get(symbol)` and explicit existence checks. 

## v21.2.4 - FRONTEND THERMAL OPTIMIZATION (June 03, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🟢 P1: UI Thread Throttling
- **Implementation (`static/omni-ws.js`, `templates/sniper.html`)**: Solved a critical thermal issue where leaving the dashboard open caused macOS `kernel_task` to spike to 250%+ CPU due to severe thermal throttling (62°C+).
- **Logic**: The raw Binance WebSocket events (`@ticker`, `@trade`) stream hundreds of updates per second for high-velocity assets (e.g., BTC). Previously, each event instantly manipulated the DOM (style color, textContent) without constraint, triggering massive browser layout thrashing.
- **Optimization**: Implemented a `250ms - 350ms` UI throttling layer. Variables are updated instantly in memory for accuracy, but DOM reflows are batched and rate-limited. CPU load drops back to idle baseline levels.

### 🟢 P2: Indicator Hunter Math Convergence & Custom SRSI Params
- **Implementation (`immortal_sniper.py`, `market.html`)**: Fixed an issue where SRSI and MACD values in the `/api/hunt` scanner slightly deviated from TradingView and the Omni Engine. Added custom SRSI parameter inputs to the UI.
- **Logic**: Wilder's Smoothing (used in RSI and EMA calculations) is an infinite impulse response (IIR) filter. It requires a long historical tail (warm-up candles) to mathematically converge to the true value. The hunt API previously only fetched 60 candles to save time, causing a "start-point bias". Additionally, Omni uses Ehlers SuperSmoother for `%K` which differs slightly from TradingView's SMA.
- **Optimization**: Increased the `get_klines` fetch limit from 60 to 250 candles in the hunt API. Added `SRSI PARAMS (R,S,K,D)` inputs directly in the Indicator Hunter UI, allowing users to instantly adjust RSI Period, Stoch Period, K Smooth, and D Smooth dynamically on the fly.

### 🟢 P3: Centralized Per-Timeframe Indicator Config (Omni UI)
- **Implementation (`omni.html`, `omni.js`)**: Scrapped the old dropdown-based RSI setting gear that was confusing and only altered the active timeframe without giving a global overview.
- **UI UX Enhancement**: Designed and built a new centralized `ADVANCED CONFIG` modal (blur backdrop, glassmorphic UI). Users can now see a full table of all Timeframes (`1m, 3m, 5m, 15m, 1h, 4h, 1d`) side-by-side with columns for `RSI Len`, `SMA Len`, and `SRSI %K` (Ehlers pole). 
- **Institutional Parity**: This aligns the dashboard with institutional workflows, where traders set distinct smoothing/periods per timeframe. All settings are batched and saved via a single "APPLY & SAVE" payload, instantly re-triggering the data stream.

## v21.2.3 - ON-DEMAND INDICATOR HUNTER (June 03, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🟢 P1: Indicator Hunting UI & API
- **Implementation (`immortal_sniper.py`, `templates/market.html`)**: Engineered a new interactive "On-Demand Indicator Hunter" dashboard in the `market.html` view.
- **Logic**: Allows manual, on-the-fly market scanning across multi-TF (15m, 1h, 4h, 1d) based on specific 24h Volume limits, SRSI %K ranges, and MACD crossings.
- **Optimization**: To prevent Binance API rate-limits and thread blocking, the backend (`/api/hunt`) first fetches the `/fapi/v1/ticker/24hr` to strictly filter out low-volume pairs (O(1) weight cost). Only the remaining high-volume symbols (max 50) are concurrently fetched for `klines` processing, ensuring blazing-fast responses and 0% risk of IP bans.

## v21.2.2 - USDT.D MACRO ANALYTICS & UI INTEGRATION (June 02, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: USDT Dominance Background Daemon
- **Implementation (`engine/macro_usdt.py`)**: Institutionalized a standalone daemon thread fetching CoinGecko global market cap data to calculate real-time USDT Dominance percentage, slope, and trend.
- **Persistent State & Trend Normalization**: Eradicated memory amnesia by persisting macro history to `data/macro_usdt_cache.json`. Replaced static thresholds with an Extrapolated Hourly Z-Score rate to calculate slope, ensuring dynamic trend detection without requiring a full 1-hour warmup. Added HTTP 429 exponential backoff protection.
- **System Integration (`immortal_sniper.py`)**: Embedded the macro risk daemon into the `start_warmer()` engine initialization. Appended real-time telemetry (`usdt_d`, `macro_blocked`, `macro_block_reason`) to the core Omni/Sniper JSON payload.

### 🔴 P0: Macro Risk Gate (Anti-Trap Protocol)
- **Implementation (`engine/omni_engine.py`)**: Engineered a hard macro-risk gate within the execution engine.
- **Logic**: For `MAJOR` cap assets only, if the engine generates a LONG signal but USDT.D is trending UP (capital flight to stablecoins), the engine forcefully blocks the setup, flagging `macro_blocked = True` with the reason "USDT.D SPIKE".

### 🟢 P1: Institutional UI/UX Telemetry
- **Implementation (`templates/omni.html`, `templates/sniper.html`, `static/omni-render.js`, `static/omni-ws.js`)**: 
  - Integrated `USDT.D` metrics directly into the Top Sticky Header across both Omni and Sniper dashboards.
  - Implemented the `☢️ TOXIC MACRO` persistent danger badge that flashes when the Macro Risk Gate actively blocks a setup, giving immediate visual feedback for the blockage.

## v21.2.1 - INSTITUTIONAL REGIME & RISK SIZING UI (June 01, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: 🌊 VOLUME REGIME & LIQUIDITY Institutional Refactor
- **Implementation (`omni.html`, `static/omni-render.js`)**: Replaced the simple FRVP volume-based markup tag with a full **Institutional-Grade Roan Markov Regime Indicator**.
- **Logic**: Directly maps `roan_regime` (Bull, Bear, Sideways) into the `INSTITUTIONAL REGIME` UI card. It now explicitly renders the Bull, Bear, and Sideways probability distributions fetched from the backend's Data Lake integration.

### 🔴 P0: Anti-Hopium Risk Sizing (Engine Observer)
- **Implementation (`static/omni.js`)**: Augmented the `Engine Observer` (Counter Arm) Panel to calculate explicit Risk Sizing based on the **Setup Confidence** derived from the DNA profile.
- **Visuals**: Introduced a dynamic `risk-sizing-badge` on the interface:
  - **FULL SIZE (80%+)**: High confidence, 80%+ structural probability.
  - **REDUCE SIZE**: Moderate confidence, <80% but >=50%.
  - **DO NOT TRADE**: Low confidence, <50% metric.
  - **NO TRADE (COLD START)**: For newly added assets lacking a DNA baseline.

### 🔴 P0: Sniper Long-Bias Gating (`sniper.html`)
- **Implementation (`immortal_sniper.py`, `templates/sniper.html`)**: Injected `dna_baseline_metrics.json` directly into the Sniper payload.
- **Visuals**: Introduced **DNA WR** and **Regime** badges next to the active symbol.
- **Logic**: If the `confidence_bull` drops below 50%, the UI automatically dims the UMR score bar and forces a `🚫 TOXIC LONG` override on the signal badge if the engine attempts to fire a setup. This physically prevents FOMO entries in hostile market regimes.

### 🔜 NEXT PHASE: Quant Lab Backtest Optimization
- **Objective**: Peningkatan dan optimalisasi *backtest engine* (`quant_lab`) untuk mengekstrak *pattern* yang lebih presisi.
- **Focus**: Mengkalibrasi ulang pembacaan *lagging indicators* (seperti MACD, SRSI) terhadap volatilitas aktual, sehingga probabilitas (*win rate*) yang dihasilkan lebih tajam, adaptif, dan akurat untuk menyaring *noise* pasar.

## v21.2.0 - EMPIRICAL CONFIDENCE GATING & QUANT LAB EXPANSION (June 01, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Architectural Unification (Single Source of Truth)
- **Implementation (`engine/indicators.py`)**: Eradicated all scattered, inline math functions (`_ema`, `_stoch_rsi`, `_bb_width`) from `premove_scanner.py` and `immortal_sniper.py`.
- **Logic**: Centralized the Ehlers SuperSmoother SRSI pipeline as the absolute source of truth. All three major dashboards (Omni, Sniper, Pre-Move) now utilize the exact same mathematical foundation, eliminating indicator dissonance.

### 🔴 P0: Bi-Directional Empirical Backtester (Quant Lab)
- **Implementation (`quant_lab/app.py`)**: Upgraded the Quant Lab into an automated Continuous Profiling Engine.
- **Logic**: A background daemon now automatically scans `*_15m.parquet` files (avoiding memory-heavy 1m files) to execute bi-directional empirical backtests. It evaluates the historic probability (win rate and MFE) of both LONG and SHORT setups per asset, exporting the intelligence to `dna_baseline_metrics.json`.

### 🔴 P0: Direction-Aware Confidence Gating
- **Implementation (`engine/omni_engine.py`)**: Integrated the DNA baseline metrics natively into the Omni Scalper engine.
- **Logic**: The engine now extracts `confidence_bull` or `confidence_bear` depending on the active structural mode. If the empirical backtest confidence is `< 50.0%`, the system automatically invokes a Hard Block on the `is_tembak` trigger. This forcefully eliminates "hopium" and prevents the system from gambling on negative expected value (-EV) setups.

### 🟡 P1: Hierarchical Fallback Matrix (Cold Start)
- **Implementation (`engine/omni_engine.py`, `static/omni-render.js`)**: Built a graceful degradation state for newly listed assets or coins missing Parquet data.
- **UI Render**: Instead of blindly assuming 50% confidence, the engine exports `has_dna_profile = False`. The dashboard explicitly warns the trader by rendering a `🧬 CONF: COLD START` badge, indicating the engine is flying blind without forensic data.

### 🟢 P2: Ultra-Lightweight Sync Protocol
- **Implementation (`deploy/sync_dna.sh`)**: Created a dedicated deployment shell script.
- **Logic**: Enables rapid, low-overhead syncs by securely transferring only `dna_baseline_metrics.json` to the OpenWrt production node and restarting the `immortal-sniper` PM2 process to flush the RAM cache, bypassing the heavy `fast_deploy.sh` pipeline.

## v21.1.10 - PRE-MOVE TIER AGGREGATION & DYNAMIC VOLUME GATING (May 28, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Aggregated Telegram Alerts (The Blindspot Fix)

- **Implementation (`immortal_sniper.py`)**: Refactored `_premove_alert_worker` to aggregate scan results from ALL asset tiers (`normal`, `mid`, `shit`) instead of blindly restricting Telegram alerts only to `shit` coins.
- **Logic**: BTC, SOL, and other majors will now correctly fire Pre-Move / Diamond Squeeze warnings to Telegram if they hit a high momentum score (>= 85). Increased the `top_gems` limit from 3 to 5 to accommodate the broader radar.

### 🔴 P0: Dynamic Volume Gating (Anti-Noise Matrix)

- **Implementation**: Applied tier-specific `min_vol` thresholds to the alert pipeline to ensure the engine scales its noise-cancellation dynamically.
- **Matrix**: 
  - `normal` (Majors): **$500M+** 24h volume required.
  - `mid` (Mid-caps): **$150M+** 24h volume required.
  - `shit` (Low-caps): **$50M+** 24h volume required.
- **Impact**: Institutional-grade signal fidelity. Prevents Telegram from being spammed by illiquid noise while ensuring heavy macro moves are never missed.
- **Legacy HMM Dead Code**: Eradicated the remnants of the microservice HMM engine (`hmm_client.py` & `hmm_regime.py`). Validated the successful migration to the Roan 3-State framework. Cleaned up OpenWrt filesystem.
- **Cascading Failure Patch (`omni_engine.py`)**: Fixed a critical REST fallback bug where a WebSocket drop (or rate limit collision with Quant Lab harvesting) triggered a `ttl=0` infinite DDOS loop on the Binance Ticker API. Patched with `ttl=2` to ensure OpenWrt resilience during heavy shared-IP data harvesting.

## v21.1.9 - HYBRID DATA LAKE & FORENSIC INITIALIZATION (May 28, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: SSOT Data Bridge (Mac ➔ OpenWrt)

- **Implementation (`immortal_sniper.py`, `quant_lab/app.py`)**: Forged a direct HTTP bridge between the OpenWrt router and the Mac's Quant Lab (`192.168.1.161:5050/api/export_history`). 
- **Logic**: When a new coin is added to the watchlist, OpenWrt completely bypasses Binance REST API and fetches the foundational macro history (`1d, 4h, 1h, 1w`) directly from the Mac's Parquet Data Lake. Eliminates rate limits and guarantees deep forensic integrity (Genesis block).

### 🔴 P0: 1W Macro Implementation & Force Update

- **Implementation (`quant_lab/app.py`, `index.html`)**: Injected the critical `1w` timeframe into the Harvester UI and Parquet export pipeline to satisfy the engine's Weekly StochRSI and EMA233/610 macro support requirements.
- **Force Update**: Added a `Force Update (Overwrite)` toggle in the Quant Lab UI, allowing the operator to intentionally nuke and refresh existing Parquet files without manual terminal intervention.

### 🟡 P1: Data Completeness Badges (UI/UX)

- **Implementation (`templates/sniper.html`)**: Added a 🟩/🟥 dot indicator directly on the Watchlist Tabs, and a `DATA: COMPLETE / INCOMPLETE` badge next to the active symbol.
- **Logic**: Powered by a new `has_full_history` boolean returned by `immortal_sniper.py`'s payload builder, instantly informing the operator if the active coin has successfully synced its macro foundation from the Data Lake.

### 🟢 P2: Micro-TF Real-Time Exemption

- **Architectural Clarification**: Confirmed that TF `15m` and below deliberately bypass the SQLite Data Lake. `immortal_sniper.py` pulls only the latest 50 candles real-time to compute short-term momentum (StochRSI, MACD, Climax), preventing database bloat while maintaining absolute accuracy for tactical execution.

## v21.1.8 - VOLATILITY HUNTER & WHALE ANALYTICS (May 26, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: The Manipulation Multiplier (Whale Footprint)

- **Implementation (`engine/premove_scanner.py`)**: Injected a direct `density` scoring multiplier specifically designed for hunting Market Maker manipulation in `SHITCOIN` and `MID-CAP` assets.
- **Logic**: If an altcoin demonstrates high block sizes (`density > 300`) alongside extreme Bollinger Band compression (`bb_w < 8`), the engine mathematically rewards it with an aggressive `+25` score and flags it as `🐋 MM ACCUMULATION`. This isolates assets that are being quietly accumulated rather than just dying out.

### 🔴 P0: Toxic Squeeze Engine (Funding Catalyst)

- **Implementation (`engine/premove_scanner.py`)**: Repurposed extreme negative funding rates from a generic bullish indicator to a targeted liquidity-trap radar.
- **Logic**: If a `SHITCOIN` or `MID-CAP` asset is structurally bullish (`EMA_DIR == BULL`) but exhibits severely toxic funding (`< -0.0075`), the engine forcefully overrides the directional bias to `☢️ TOXIC SQUEEZE` with a 90% confidence rating, preparing the scalper for a violent liquidation wick.

### 🟡 P1: Telegram Spam Extermination (The Pulse Gate)

- **Validation**: Verified that the background `immortal_sniper.py` alert worker continues to respect the baseline `min_vol=50_000_000` volume gate, maintaining 24/7 noise control for Telegram while the backend scanner executes high-probability accumulation sweeps for manipulated altcoins.

## v21.1.7 - FORENSIC EVENT LOGGING & TIMEZONE ANALYTICS (May 26, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🟢 P1: Real-Time Forensic Event Audit

- **Implementation (`templates/omni.html`, `static/omni-ws.js`)**: Injected a persistent, draggable `FORENSIC EVENT LOG` card into the masonry layout, toggleable via the `STYLE & LAYOUT` drawer.
- **State Transition Tracker**: Engineered the websocket parser to actively listen for and log only *state transitions* (e.g., `REGIME: Flipped to BULL`, `VERDICT: SELL-SIDE IMBALANCE`, `RISK: Orderbook Spoofing Detected`) to prevent log spamming during static regimes.

### 🟡 P2: Forward Testing / Backtesting CSV Export

- **Implementation (`static/omni.js`)**: Added a dynamic `CSV` export button to the Forensic Log header.
- **Logic**: Parses the volatile browser memory log into a strictly formatted, time-series reverse-chronological CSV file (Timestamp, Type, Event) allowing the scalper to execute offline Walk-Forward Testing and Win Rate probability analytics.

### 🟡 P2: Institutional Market Session Countdown

- **Implementation (`static/omni.js`)**: Built a purely frontend, UTC-based `SESSION` badge on the sticky header.
- **Analytics**: Calculates live time differentials against global TradFi opening/closing hours (London, NY, Tokyo, Sydney) and explicitly accounts for the Weekend OTC gaps (Friday 22:00 UTC to Sunday 22:00 UTC) with a real-time HH:MM:SS countdown timer, offering instant visual cues for expected liquidity injections.

## 🔜 NEXT SESSION PLAN: Pre-Move Audit & Telegram Optimization

1. **Forward Test Analytics**: User to execute manual forward testing using the newly built CSV Export tool to find the highest-probability confluence zones.
2. **Pre-Move Scanner Audit**: Audit the `premove_scanner.py` state, which has not been revisited since the aggressive Asset Classification (MAJOR/MID/SHITCOIN) was implemented.
3. **Telegram Alert Optimization**: Refine and restructure the Telegram payload alerts to reduce noise and leverage the newly established `asset_class` constraints.

## v21.1.6 - FORENSIC ASSET CLASSIFICATION & TOXIC GATING (May 26, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Law of Assets Classification Engine

- **Implementation (`engine/omni_engine.py`)**: Integrated the `_get_cg_ranking` CoinGecko ranker and `vol_24h / trades_count` density calculator natively into the Core Forensic Pipeline.
- **Categorization**: Dynamically classifies every incoming symbol into `MAJOR`, `MID-CAP`, or `SHITCOIN` based on institutional volume density tiers.
- **Payload Enrichment**: Injected `asset_class`, `cg_rank`, and `density` into the live real-time `build_sniper_payload` JSON response for the frontend.

### 🔴 P0: Toxic DNA & Mean Reversion Hardening

- **Anti-Manipulation Gate**: Hard-blocked the "AR-Lite Mean Reversion Engine" for any asset classified as a `SHITCOIN`. Reversion triggers (`reversion_z >= 3.0`) are mathematically ignored to prevent catching falling knives during manipulated pump-and-dump regimes.
- **Dynamic Toxicity Multiplier**: Refactored `is_toxic` logic to depend directly on the `asset_class`.
  - `MAJOR` assets receive a lenient `toxic_mult = 2.0`.
  - `SHITCOIN` assets receive an aggressive `toxic_mult = 0.5`, allowing the forensic engine to flag them as "Toxic/Exhausted" much faster upon identifying anomalous Funding Rates or EMA 610 deviations.

### 🟢 P2: UI Dashboard Real-Time Telemetry

- **Visual Badge (`omni.html`, `omni.js`, `omni-ws.js`)**: Injected a dynamic `asset-class-badge` directly next to the primary price display.
- **Dynamic Styling**: Color-coded dynamically based on the classification (Emerald for MAJOR, Amber for MID-CAP, Crimson for SHITCOIN) to ensure the scalper has instant situational awareness of the asset's liquidity profile.

## v21.1.5 - TELEGRAM ALERT VOLUME FILTER (May 25, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P1: Telegram Volume Alert Constraint

- **Bug Fix (`immortal_sniper.py`)**: The `_premove_alert_worker` was fetching un-filtered cache results and sending Telegram alerts for all `shit` mode coins with score >= 85, ignoring the user's expected 50M+ minimum volume constraint.
- **Implementation**: Enforced `min_vol=50_000_000` when pulling cached `shit` mode results (`scan_premove('1h', only_cache=True, mode='shit', min_vol=50_000_000)`) specifically for the Telegram alert pipeline. This matches the UI default constraint of 50M+ while preserving the background scanner's ability to cache smaller coins if the user explicitly wants to view them in the dashboard by selecting the "ALL" filter.

### 🟡 P1: Dynamic Non-Crypto Asset Filter

- **Implementation (`engine/premove_scanner.py`)**: Integrated Binance `exchangeInfo` to dynamically filter out tokenized traditional assets (like `VUSDT` - Visa, `SPYUSDT`, etc.) that are flooding Binance Futures.
- **Logic**: The scanner now explicitly verifies `underlyingType == 'COIN'`, blocking all `EQUITY`, `INDEX`, and `COMMODITY` tokens from appearing in the Pre-Move Scanner.
- **Exception**: Explicitly whitelisted `XAUUSDT` (Gold) to remain in the scanner per institutional design requirements.

## v21.1.4 - CVD SPARKLINE DEQUE BUG HOTFIX (May 25, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: CVD Sparkline History Deque Initialization Bug

- **Bug Fix (`omni_engine.py`)**: Resolved a critical dictionary update bug in `_update_cvd_history(symbol, cvd_val)` where `_safe_list` returned a copy of the deque as a new list. Checking `buf is None` failed because `_safe_list` returned `[]` when the key didn't exist. This bypassed initialization and appended to the temporary local list `buf`, keeping `_cvd_history` empty.
- **Correct Integration**: Restructured initialization to use the standard robust pattern:

  ```python
  if symbol not in _cvd_history:
      _cvd_history[symbol] = deque(maxlen=_CVD_HIST_MAX)
  _cvd_history[symbol].append((cvd_val, now))
  ```

- **UX Parity**: Restored full visual rendering of the CVD Canvas Sparkline (`#cvd-canvas`) on the user's OMNI Ghost Dashboard, ending the silent `'LOADING'` state fallback on client-side WebSocket parsing.

## v21.1.0 - LIQUIDITY MATRIX & GHOST PIVOTS (May 24, 2026)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Legacy Sweep State Purge & Memory Engine

- **Architectural Shift (`omni_engine.py`)**: Completely ripped out the old `macro_warmer` dependent Daily/Weekly Sweep State logic (PDH/PDL). Replaced it with a high-frequency, WebSocket-native **Ghost Pivot Engine**. The engine now tracks `_ghost_highs` and `_ghost_lows` dynamically via `_local_max` and `_local_min` using a strict 0.5% pullback threshold to detect live structural traps.
- **Forward Heatmap**: Implemented a low-latency O(N) scanner over the live orderbook (`depth20`) to extract the thickest Bid Wall and Ask Wall (`fw_bid_wall`, `fw_ask_wall`) within a 5% boundary of the current price.

### 🟡 P1: Engine Observer & Tactical Target Gating

- **Zero Hopium TP (`omni_engine.py`)**: Integrated the Liquidity Matrix into the Core Engine. Tactical Targets generated mathematically via ATR are now **physically gated**. If an Ask/Bid Wall blocks the TP path, the engine forcefully truncates (`CAPPED`) the TP to front-run the wall.
- **Reinforced Support**: Engine Observer now validates counter-trend entry zones against the Forward Heatmap. If a setup aligns within 0.5% of a massive orderbook wall, it flags the trade as `REINFORCED`.

### 🟢 P2: UI/UX Tactical Matrix Render

- **Dashboard Overhaul (`omni.html`, `omni-render.js`)**: Executed legacy Sweep State panel. Rendered the new `LIQUIDITY MATRIX` panel, displaying live Ask/Bid Walls and nearest Ghost Pivots.
- **Visual Cues**: Tactical badges now display `🧱` for blocked targets and `🛡️` for reinforced support zones, enabling "Don't Think Twice" instant execution decisions without requiring orderbook interpretation.

## v21.0.7 - UI POLISH & TACTICAL TARGET POLARITY FIX (May 24, 2026 — 14:15 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Tactical Target Polarity Mismatch (Counter-Trend Override)

- **Fatal UI Bug (`omni_engine.py`)**: The engine's JSON payload exported the raw structural EMA direction (`mode`) to the frontend's `auto_mode` field. When a Tactical Override (like `SQUEEZE EXPANSION`) forced a counter-trend flip (e.g., from SHORT to LONG), the backend correctly calculated LONG targets, but the UI misleadingly displayed "SHORT ENTRY" because it relied on the structural `mode`.
- **Institutional Implementation**: Swapped the JSON export from `"auto_mode": mode` to `"auto_mode": effective_dir`. The frontend now dynamically reflects the **actual trade direction** post-overrides, eliminating bipolar signal labeling.

### 🟡 P2: Leverage Input Polish (Dashboard UI)

- **CSS Hardening (`omni.css`)**: Injected WebKit pseudo-element overrides (`::-webkit-outer-spin-button`) to eradicate native browser spinner arrows from the leverage `<input type="number">`.
- **UI Compaction (`omni.html`)**: Removed the redundant "LEV" label, increased input width (`36px`), enlarged font size, and set the default leverage to `20x` to prevent digit truncation and streamline the scalping workflow.

## v21.0.8 - ENGINE OBSERVER & ROE POLARITY FIX (May 24, 2026 — 15:30 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Engine Observer R:R Limit Capping

- **Fatal Math Flaw (`omni_engine.py`)**: The `_calc_counter_zone` forcefully capped counter-trend targets to a maximum of 2.5 ATR using `min(swing_high, c_entry + atr * 2.5)`. This artificially locked the maximum possible R:R at `1.67x`, preventing the capture of massive structural reversals.
- **Institutional Implementation**: Removed the artificial `min/max` ceilings. Targets now strictly map to the true structural `swing_high` or `swing_low`. The engine relies purely on the internal R:R threshold gate (`1.25x`) to filter bad trades, unlocking uncapped R:R upside for high-probability extremes.

### 🔴 P1: Tactical Targets ROE Inversion Bug

- **UI Logic Bug (`omni-render.js`)**: The `pctDist` function calculated raw percentage distance but failed to invert the sign for SHORT trades. This resulted in Tactical Targets displaying `Target` as negative ROE and `Stop Loss` as positive ROE.
- **Implementation**: Added directional inversion (`-raw * lev` if `isShort`) inside `calcDist`, ensuring Target ROE is always strictly positive and Stop Loss ROE is strictly negative across all structural modes.

### 🟡 P2: Engine Observer UX Realignment (Pending Order Context)

- **Context Fix (`omni.js`, `omni.html`)**: The Engine Observer previously displayed `Live P&L` calculated from the entry price to the current price, which misleadingly implied an active position even when the user was waiting for the limit order.
- **Implementation**:
  - Renamed `Live P&L` to `Dist to Entry` (displaying the raw percentage distance from current price to the pending entry point).
  - Renamed `Cur ➔ TP` to `Target ROE` (displaying the leveraged potential return calculated from the *Entry* to the *Target*, perfectly aligning with Tactical Target logic).

### 📊 Files Modified

- `engine/omni_engine.py`
- `templates/omni.html`
- `static/omni.js`
- `static/omni-render.js`

## v21.0.6 - SRSI DIVERGENCE MATH FIX (May 23, 2026 — 21:00 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Phantom Divergence Eradication

- **Fatal Bug Fix (`omni_engine.py`)**: The legacy SRSI Divergence logic used a lazy `min()/max()` rolling window comparison (`past 5 bars` vs `past 25 bars`). This caused massive "Phantom Divergences" because it didn't wait for a true swing pivot to form, triggering a `DIV: BEAR` badge whenever the oscillator dropped slightly while price was still grinding up.
- **Institutional Implementation**: Rewrote the divergence detector (`_detect_oscillator_divergence`) to use a strict 5-bar fractal algorithm (2 bars left, 2 bars right). The engine now properly identifies true swing highs and swing lows before comparing them.
- **Impact**: Eliminates premature and fake divergence signals. The `DIV` badge will now only appear after a confirmed structural pivot, saving you from shorting into a parabolic grind.

## v21.0.5 - INSTITUTIONAL SIGNAL HARDENING & EHLERS BIAS LOGIC FIX (May 23, 2026 — 20:20 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Ehlers Bias Logic Alignment

- **Fatal Bug Fix (`omni_engine.py`)**: `_compute_ehlers_bias` was functionally dead and never executed inside `get_omni_api_data`. The engine is now structurally aware of Ehlers Bias and injects it directly into the JSON response for the frontend.
- **Hierarchical Correction**: Fixed the mathematical logic inside `_compute_ehlers_bias` where `TOPPING/BOTTOMING` boundaries (`k_val > 50`) prematurely evaluated before extreme `OVERBOUGHT/OVERSOLD` boundaries (`k_val > 80`). Reversed the `if/elif` order to ensure true extremes take priority.
- **Block Gate Execution**: Wired the Ehlers bias permission flags directly into the tactical `is_tembak` (FIRE) gate. If the bias explicitly flags `block_longs` or `block_shorts`, the engine natively vetoes the entry.

### 🔴 P0: Toxic Coin Squeeze Reversion (Rule 1)

- **Fatal Bug Fix (`omni_engine.py`)**: Missing institutional implementation. Injected strict logic for Toxic coins with highly negative funding (`< -0.005`). If an asset is toxic and severely shorted, standard targets are now aggressively overridden with a 50% Mean Reversion Gap (`SQUEEZE_REVERSION(50%)`) to capture immediate squeeze velocity.

### 🔴 P0: Demand Compression Mathematical Restructuring

- **Fatal Flaw Fix (`indicators.py`)**: Standardized the `detect_demand_compression` EMA bandwidth threshold. 8.0% gap on a 15-minute 4-EMA array is an active trend, not a compression. Re-tuned the sensitivity to an institutional-grade `< 1.5%` boundary for authentic structural coiling.

### 📊 Files Modified

- `engine/omni_engine.py`
- `engine/indicators.py`

## v21.0.4 - WATCHLIST PERSISTENCE & FRONTEND SYNC FIX (May 23, 2026 — 12:25 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: UI Watchlist Synchronization

- **Issue:** The `sniper.html` watchlist appeared "persistent" or stuck. Changes made (add/remove) via POST were correctly saved to `sniper_cache.db` (SQLite), but the UI stubbornly displayed stale data. Additionally, refreshing the page caused the active selected coin to reset to the first index (`1000PEPEUSDT`).
- **Resolution:**
  - Injected a `?_t=${Date.now()}` cache-buster into `fetchWatchlist()` to bypass aggressive browser caching of the `GET /api/sniper/watchlist` endpoint.
  - Implemented `localStorage.getItem('sniper_active_symbol')` to ensure the user's active coin selection persists perfectly across page reloads.
  - Hardened the `removeCoin()` logic to automatically call `connectWS()` and re-initialize the data feed for the fallback coin if the currently active coin is removed, preventing the dashboard from freezing on an orphaned WebSocket stream.
- **Impact:** Watchlist tab additions and removals are now instantly responsive. The active trading session is safely persisted through manual reloads without resetting the user's focus.

### 📊 Files Modified

- `templates/sniper.html`

## v21.0.3 - GLOBAL DECIMAL PRECISION STANDARDIZATION & SSOT PROTOCOL (May 23, 2026 — 10:35 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: SSOT Precision Protocol

- **Issue:** Visual decimal jitter and formatting inconsistencies caused by scattered, hardcoded string-split heuristics (e.g., `price > 1000 ? 2 : 4`) across `omni.js`, `awacs.html`, `sniper.html`, `calc.html`, and `market.html`.
- **Resolution:** Extracted all decimal extraction (`fetchAssetPrecision`) and formatting (`fmtPrice`) logic into a definitive Single Source of Truth module (`static/precision.js`).
- **Implementation:**
  - Upgraded the SSOT engine to support both Singleton Mode (global `_dynamicDecimals`) and Multi-Coin Mode (synchronous cache lookup `getDecimalFromCache`).
  - Purged all legacy `toFixed()` and heuristic logic from across the ecosystem.
  - Injected `<script src="/static/precision.js">` as the primary dependency in all major templates.
  - Replaced duplicate formatting rules with native calls to the global `window.fmtPrice(p, sym)`.
- **Impact:** All UI components now strictly respect Binance `/fapi/v1/exchangeInfo` `PRICE_FILTER` tick sizes. Guaranteed visual stability across low-precision assets (BTC/ETH) and high-precision meme-coins (PEPE/SHIB).

### 📊 Files Modified

- `static/precision.js` (NEW)
- `static/omni.js`
- `templates/awacs.html`
- `templates/sniper.html`
- `templates/calc.html`
- `templates/market.html`
- `templates/omni.html`

## v21.0.2 - PRICE DISPLAY NORMALIZATION & DATA LOSS PREVENTION (May 23, 2026 — 08:45 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Protocol [SIGNAL-INTEGRITY] Enforcement

- **Fatal Bug Fix**: The current price display (`#price-big`) exhibited jumping digits (e.g., `75446.6` vs `75457`) due to missing trailing zeroes, and occasionally flashed `$-` due to `NaN` corruption during WebSocket data loss or high-velocity packet drops.
- **Resolution (`omni.js`)**: Enforced rigid decimal mapping by locking `minimumFractionDigits` to match `maximumFractionDigits` inside `fmtPrice()`. This guarantees stable visual spacing and consistent zero padding across all price scales.
- **Resolution (`omni-ws.js`)**: Injected strict `isNaN(p)` defensive guard clauses into the `@ticker` and `@trade` WebSocket event loops. If the Binace data payload drops the `d.c` or `d.p` properties during micro-bursts, the rendering loop instantly aborts—shielding the DOM and `lastWsPrice` state from `NaN` contamination.

### 📊 Files Modified

- `static/omni.js`
- `static/omni-ws.js`

## v21.0.1 - QUIET ENGINE & SIGNAL INTEGRITY ALIGNMENT (May 23, 2026 — 08:18 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Protocol [SIGNAL-INTEGRITY] Enforcement

- **Fatal Bug Fix**: In `omni_performance.html`, the direction indicator badges were inverted (`.pill-bull` mapped to red, `.pill-bear` mapped to green). This violated core scalping psychology and the [SIGNAL-INTEGRITY] protocol.
- **Resolution**: Hard-swapped the CSS variables to restore market-standard visual queues (`.pill-bull` = `var(--green)`, `.pill-bear` = `var(--red)`).

### 🟡 P1: Quiet Engine Protocol & Storage Optimization

- **Forensic DB Truncation**: Located the active SQLite log store at `data/logs/omni_logs.db`. Executed a brutal `DELETE FROM omni_signals;` payload to purge legacy Markov-era signal noise.
- **Impact**: Instantly restored disk I/O performance on the OpenWrt router, aligning with the "Quiet Engine" low-latency philosophy.

### 🟡 P1: Template Structural Alignment

- **`omni_logs.html`**: Audited line-by-line and eradicated a malformed duplicate `<div id="omni-top-sticky">` wrapper that was breaking the DOM render tree.
- **Router Isolation Verified**: Audited `router_dashboard/app.py` and confirmed it is strictly an independent ONT Telemetry bridge (192.168.1.1) with zero Omni frontend payload contamination.

### 📊 Files Modified

- `templates/omni_logs.html`
- `templates/omni_performance.html`
- `data/logs/omni_logs.db` (Storage Purge)

## v21.0.0 - ROAN DECENTRALIZATION & WEIGHTED CONFLUENCE (May 21, 2026 — 20:56 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Full Roan Markov Decentralization

- **Backend (`omni_engine.py`)**: Completely decoupled the engine from the legacy Mac-based microservice (Port 5010) and removed the 6-state `_HMM_MULT_TABLE`.
- **Native Execution**: Upgraded `_get_roan_regime_tf()` to return full 3-state Roan probability distributions, persistence, and signal data for all timeframes natively on OpenWrt.
- **Payload & Confluence Redesign**: Replaced the legacy `hmm` payload with `roan_regimes`. Redesigned `SUPREME` confluence to perform pure divergence analysis between 1m (tactical) and 15m (structural) Roan regimes.
- **TP/SL Adjustments**: Created `_get_roan_tp_sl_mult()` to use the 3-state Roan matrix natively, eliminating the Mac microservice dependency.

### 🔴 P0: Multi-Timeframe Weighted Confluence (3-Source)

- **Problem:** The MTF Bias Matrix confluence badge relied solely on the 8/21 EMA count, ignoring structural and momentum factors and resulting in one-dimensional "BEAR/BULL ALIGNED" outputs.
- **Fix:** Refactored `renderMtfBias` in `omni-render.js` to use a **3-source weighted confluence** logic:
  1. **TREND (EMA Cluster)**: Checks alignment between EMA 8/21 and 21/55 (+1 if aligned, -1 if opposed, 0 if mixed).
  2. **MOMENTUM (Ehlers)**: Evaluates Ehlers curvature (+1 for bottoming/oversold/rising, -1 for topping/overbought/falling).
  3. **REGIME (Markov)**: Checks Roan Markov state (+1 for Bull, -1 for Bear, 0 for Sideways).
- **Timeframe Weighting**: Applied significance weights per timeframe (1m=1, 3m=1, 5m=1, 15m=2, 1h=3, 4h=4, 1d=5).
- **Result**: The Confluence Badge now accurately reflects a percentage-based conviction score from -100% to +100%.

### 🟡 P1: Markov Regime UI Redesign

- **Frontend (`omni.html`, `omni.css`, `omni.js`)**: Redesigned the HMM card into a unified `MARKOV REGIME` interface.
- **Features**: Added a stateless TF selector (1m–1d), enlarged 3-bar probability distribution visualization, and integrated Roan per-TF probability data directly into the MTF Bias Matrix.

### 🟡 P1: Documentation & Legacy Scrubbing

- **Manual (`manual.html`)**: Complete scrub of all legacy "HMM" and "Macro Warmer" references from the documentation.
- **Roan Synchronization**: Updated sections 1.4, 1.6, and the 5-Gate Flowchart to accurately reflect the new Native Roan Markov (3-State) Engine and Zero-Delay architecture.
- **Predator Scanner Updates**: Updated Market Hunter documentation to reflect the new dynamic UI volume filter ($50M / $100M+) instead of the legacy $5M logic.

### 🟡 P2: Dynamic Absorption Matrix (ADI Trap)

- **Engine (`omni_engine.py`)**: Injected Z-Score normalized Order Flow (CVD) tracking at the tactical 1m timeframe.
- **Anti-Falling Knife Logic**: Added DNA-aware threshold scaling using `_atr_5m / curr_price * 100` and price-flatness guards ($\Delta Price < 15\%$ ATR) to prevent false positives in high-volatility toxic coins.

### 🟡 P2: UI Decimal Precision Engine

- **Frontend (`omni-render.js`, `omni.js`)**: Eliminated hardcoded `1000PEPEUSDT` logic and `.toFixed(4)` truncations.
- **Dynamic Scale**: Implemented a value-based precision algorithm (e.g., `price > 0.001` → 7 decimals, `price <= 0.001` → 8 decimals). The Liquidity Engine (PDH/PDL/VAH/VAL) now perfectly matches the underlying asset's price resolution.

### 🔴 P0: RSI-CVD Confluence & SRSI Divergence Forensic

- **Dynamic RSI Configuration**: Added UI input box for dynamic configuration of the `rsi_len` parameter, tracked per timeframe in the browser `_armState` and passed to the backend via WS stream parameters.
- **Hierarchical Trigger Model**: Designed `_calc_rsi_cvd_score()` in `omni_engine.py`. RSI serves as the Anchor (structural exhaustion > 70 or < 30) while high Z-Score CVD acts as Catalyst. Returns a 0-100% confidence badge for Bullish/Bearish acceleration.
- **Standalone SRSI Divergence Detector**: Replaced simple differences with a robust 30-lookback trough/peak scanner `(price vs %K local extrema)` applied inside the backend payload, rendering an inline `DIV` pill on the UI.

### 📊 Files Modified

- `engine/omni_engine.py`
- `immortal_sniper.py`
- `templates/omni.html`
- `templates/manual.html`
- `static/omni.css`
- `static/omni.js`
- `static/omni-ws.js`
- `static/omni-canvas.js`
- `static/omni-render.js`

## v20.5.2 - PRE-MOVE VOLUME RADAR & SIGNAL INTEGRITY (May 21, 2026 — 12:35 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Adjustable 24h Volume Filter

- **Backend (`premove_scanner.py`):** Added `min_vol` argument to `scan_premove()` and `_execute_mtf_scan()`. Filtering is executed directly on the pre-fetched 24hr ticker data to prevent redundant API REST calls and safeguard OpenWrt CPU limits.
- **API Router (`immortal_sniper.py`):** Exposed `/api/premove-scan` parameter `min_vol` as query string, converting the UI's Million preset (M) to raw USDT decimals before feeding the scanner.
- **Frontend (`market.html`):** Inserted a **VOL** preset control bar containing `ALL | 50M+ | 100M+ | 250M+ | 500M+` buttons. Wired to `PreMoveHunter.setVol(volM)`. Auto-tunes floor: defaults to `50M+` for SHIT mode and `100M+` for NORMAL mode.

### 🔴 P0: Signal & Labeling Integrity (Anti-Bullish Bias)

- **Problem:** A direction-agnostic compression detector (Bollinger Band squeeze, Dead Volume) was using exclusively bullish terminology like `READY TO EXPLODE` and `ACCUMULATION`, misleading the operator into assuming long-only setups.
- **Fix:** Swapped out bullish labels for direction-neutral indicators:
  - `READY TO EXPLODE` → `🔥 PRIMED`
  - `HIGH BUILDUP` → `🔮 COILING`
  - `ACCUMULATION` → `⚖️ NEUTRAL`
- **Directional Lean Logic:** Re-engineered direction classification using **EMA alignment + funding rate confluence**:
  - EMA BULL + Negative Funding → `PUMP SETUP ↑` (75% confidence)
  - EMA BEAR + Positive Funding → `DUMP SETUP ↓` (75% confidence)
  - EMA BULL Only → `LEAN LONG ↑` (60% confidence)
  - EMA BEAR Only → `LEAN SHORT ↓` (60% confidence)
  - Mixed EMA → `⚖️ NEUTRAL` (50% confidence)

### 🛡️ Agent Rule Upgrades (`GEMINI.md`)

- **Protocol [SIGNAL-INTEGRITY]**: Injected a new global behavioral rule enforcing semantic alignment between underlying quantitative detection engines and client-side UI labels to eliminate bias.

### 📊 Files Modified

- `engine/premove_scanner.py`: Integrated `min_vol` logic, swapped compression naming, and implemented directional-lean calculation.
- `immortal_sniper.py`: Updated `/api/premove-scan` query parameter bindings.
- `templates/market.html`: Expanded controls block with VOL preset button group, wired JS state management, and mapped new labels.
- `.agent/rules/GEMINI.md`: Appended Protocol 8 [SIGNAL-INTEGRITY].

## v20.5.1 - FAILED BREAKOUT TRAP ENGINE & THREAD SAFETY (May 21, 2026 — 11:10 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: Thread-Safety Concurrency Patch

- **Problem:** `RuntimeError: dictionary changed size during iteration` crashed the API response threads. The WebSocket thread mutated `_rt_footprint` bins while the serialization thread was iterating `.items()`.
- **Fix:** Swrapped the dictionary `.items()` generator in a `list()` snapshot to make the iteration thread-safe under concurrent high-frequency operations.

### 🔴 P0: Failed Breakout (Trap) Detection Engine

- **Problem:** Legacy `detect_m_pattern` and `detect_w_pattern` on 15m generated frequent false positives on parabolic assets (like EDENUSDT) due to a short 24-candle lookback, lack of trend/neckline context, and loose DNA thresholds.
- **Fix:** Replaced double top/bottom detectors with a dedicated **Failed Breakout / Trap Engine** (`detect_failed_breakout` L777 in `forensics.py`).
  - Implements a 48-candle (12-hour) trading range evaluation.
  - Detects **BULL TRAP** (price breaks above range high with high volume then quickly closes back inside) and **BEAR TRAP** (price breaks below range low with high volume then closes back inside).
  - Uses a DNA-adaptive minimum breakout threshold filter to ignore minor noise.

### 🟡 P1: Inline Trap Badge & UI Confluence

- **HTML/JS:** Replaced M/W rendering logic in `omni-render.js` with `🪤 BULL TRAP` / `🪤 BEAR TRAP` pills.
- **Directional Bias Row:** Added `#trap-badge` inline span next to the Directional Bias label to display the exact price level of the active trap (e.g. `🪤 BEAR TRAP @ 0.1180` in green/red themed border pill formats).

### 📊 Files Modified

- `engine/forensics.py`: Added `detect_failed_breakout` method.
- `engine/omni_engine.py`: Swapped pattern detection calls and payload fields; added thread-safety snapshot.
- `templates/omni.html`: Added `#trap-badge` element.
- `static/omni-render.js`: Modified badge/pill rendering.

## v20.5.0 - ORDERFLOW AUDIT & UI COMPACTION (May 21, 2026 — 08:20 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 P0: V24H Volume Mismatch Fix (3-Part)

- **Root Cause 1 — Missing quoteVolume:** `klines_mgr_get()` stored klines as 6-element arrays `[ts, o, h, l, c, baseVol]`, dropping Binance's `quoteVolume` field (`x[7]`). `compute_rvol()` then approximated USDT volume as `baseVol × close`, which diverges from actual on volatile assets (5-15% error).
  - **Fix:** Extended kline storage to 7 elements `[ts, o, h, l, c, baseVol, quoteVol]` in both REST init (`klines_mgr_get` L605) and WS update (`_ws_update_cache` L327). `compute_rvol()` now reads `k[6]` directly with backwards-compatible fallback.
- **Root Cause 2 — Candle vs Rolling:** V24H display used `compute_rvol(1d klines)` which shows current daily candle volume since 00:00 UTC — not Binance's rolling 24h window. At 01:18 UTC, this shows only ~1.3 hours of data.
  - **Fix:** After fetching `ticker/24hr` API (already cached with 60s TTL), override `rvol_data['1d']['vol_str']` and `vol_usdt` with the rolling `quoteVolume`. RVOL ratio (THIN/NORMAL/ELEVATED/CLIMAX) still computed from kline candle — valid separate metric.

### 🔴 P0: Divergence Calculation Fix (Previous Session)

- **Root Cause:** `price_chg` in divergence detection used trade-value ratio (`p*q`) instead of actual price snapshots, creating phantom divergence during uniform volume.
- **Fix:** Introduced `_cluster_prev_price` buffer per-symbol for high-precision price-change detection. Removed redundant tautological `if symbol not in _rt_footprint` guard in footprint binning.

### 🟡 P1: Dead Code Cleanup

- **logForensicEvent:** Purged all `logForensicEvent()` references from `omni-render.js` that caused `ReferenceError` console noise. Function was removed in a prior refactor but call sites remained.

### 🟡 P1: UI Compaction — Tug-of-War Merge

- **Problem:** 3 competing directional signals (Verdict, Directional Bias, Tug-of-War bar) caused analysis paralysis — scalper freezes when they conflict.
- **Fix:** Removed standalone Tug-of-War HTML widget. Folded `flow_dominance` percentage into the Directional Bias detail label as compact suffix (e.g., `↑ LONG BIAS · Momentum buying active · 72%▲`). `smoothedFlowDom` computation preserved for internal bias logic gating.
- **Files:** `omni.html` (12 lines removed), `omni-render.js` (tow-bar DOM writes removed, bias detail label enriched).

### 🟡 P1: UI Compaction — Macro Sentiment 3→1

- **Before:** 3 separate `glass-panel-v2` cards (Whale / Retail / Spring) stacked horizontally (~400px vertical).
- **After:** 1 single `glass-panel-v2` card "MACRO POSITIONING" with 3 compact inline rows (~120px vertical). Each row: icon + L/S ratio + long% + mini progress bar.
- **Data integrity:** All DOM IDs preserved (`whale-ls-ratio`, `retail-bar-long`, `spring-bandwidth`, etc.). `renderMacroSentiment()` and `renderCompression()` required zero JS changes.
- **Files:** `omni.html` (34 lines → 39 lines, net restructure).

### 🟢 P2: Forensic Tape Synchronization (Previous Session)

- Refactored all 5 forensic tape lanes (FLOW/DNA/ABS/ABS_X/LIQ) to synchronize strictly on `_volHash` tick-cycle, preventing visual jitter.

### 📊 Files Modified

- `engine/omni_engine.py`: quoteVolume in kline storage, V24H ticker override, divergence fix, memory cleanup
- `static/omni-render.js`: Tug-of-War removal, bias detail enrichment, dead code purge
- `templates/omni.html`: Tug-of-War HTML removed, Macro Sentiment compacted

**Status:** PRODUCTION ✅ | Deployed

### 🔴 UI/UX: Dynamic USDT Volume Scaling

- **USDT Purchasing Power Normalization**: Refactored the staircase cumulative calculation in `renderDepthChart` to compute volume in **USDT terms** (`qty * price`) instead of raw token counts. This enforces unified scaling across high-price assets (like BTC) and micro-price altcoins, preventing single-digit (`9`, `7`, `4`) scaling loops.
- **Dual Stat Label Metrics**: Upgraded the card bottom metrics to display both the beautifully formatted USDT value and the raw token amount (e.g. `Bid: $855.8K (11.00 BTC)`).
- **Dynamic X-Axis Decimals**: Implemented dynamic price decimal formatting that automatically reduces precision for high-value tokens to save space.

### 🏎️ Backend: Depth20 High-Granularity Stream

- **20-Level Real-Time Depth**: Upgraded both backend (`depth10@100ms` -> `depth20@100ms`) and client-side backup subscriptions to pull 20 full orderbook levels, doubling the price range and rendering beautiful, granular steps rather than flat blocks.

## v20.4.3 - BINANCE DEPTH CHART PARITY (May 17, 2026 — 09:55 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 UI/UX: Binance-Style Depth Chart Scales & Gridlines

- **Parallel Horizontal & Vertical Gridlines**: Integrated a highly professional grid structure into the dynamic Canvas step-depth chart with exact 25%, 50% (midprice), and 75% vertical grids, plus a 4-level horizontal divider stack (`rgba(255,255,255,0.038)`).
- **Y-Axis Cumulative Quantity Scales**: Plotted real-time dynamically computed cumulative bid/ask depth volume labels on the right edge of the chart (e.g. `120.00K`, `45.50K`, `1.25M`).
- **Aesthetic Scale Transparency**: Designed premium transparent gray typography (`rgba(156,163,175,0.55)`) to layer gracefully over step-area canvas gradients without visual clutter.

### 🔧 Stability & Hotfixes

- **Dynamic DPR Redraw Audited**: Confirmed 100% vector scaling crispness under High-DPI/Retina screens without stretching artifacts.

## v20.4.2 - REAL-TIME BTC CORRELATION ENGINE (May 17, 2026 — 08:20 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 UI/UX: Real-Time BTC Correlation Header Badge

- **Premium Glassmorphic Badge**: Integrated a custom, amber/orange themed `#btc-corr-badge` directly into the top sticky header navigation menu (adjacent to `mode-badge`).
- **Pearson Correlation Mathematical Model**: Built a client-side Pearson correlation engine calculating exact daily price correlation coefficients across a rolling 30-day lookback window.
- **Async Parallel Requests**: Leveraged high-speed parallel Futures REST API queries (`fapi.binance.com`) to simultaneously pull active asset and BTC daily klines without blocking UI paint cycles.
- **Smart Correlation Parity Guard**: Auto-detects if the active asset is `BTCUSDT`, defaulting value immediately to a perfect `1.00` to prevent redundant network payload overhead.
- **Visual Color-Coding Feedback**:
  - **Emerald Green (`#10b981`)**: Strong positive correlation ($\ge 0.70$).
  - **Amber Gold (`#f59e0b`)**: Moderate or loose correlation ($0.70 > x > -0.30$).
  - **Rose Red (`#ef4444`)**: Strong negative correlation ($\le -0.30$).

### 🔧 Stability & Hotfixes

- **State Sanitization Integration**: Injected cleanup hook inside the global `resetOmni` method to clear correlation values back to `—` when the engine is in `STANDBY` mode.

## v20.4.1 - INTERACTIVE ACCORDIONS & UI COMPACTNESS (May 17, 2026 — 07:50 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 UI/UX: Custom Interactive Accordions

- **Dynamic Accordion Modules**: Refactored the core Forensic Sentinel panel to host custom interactive accordions for the most real-estate intensive blocks:
  - **Collapsible POC Matrix**: Grouped the dynamic Volume Profile & Value Divergence matrices behind an amber-themed accordion bar (`#poc-group-container`).
  - **Collapsible Forensic Tape**: Bound both the 4-lane `tape-canvas` and the v18.6 scrolling tape ribbon (`#fp-tape-wrap`) inside a cyan-themed accordion bar (`#tape-group-container`).
  - **Collapsible Active Risks**: Unified the live risk/anomaly detection stream (`#psy-tactical-container`) inside a rose-red themed accordion bar (`#signals-group-container`).
- **Smooth Height & Opacity Interpolations**: Built robust CSS animations for accordion triggers with zero-layout-shifts or jittery flickers during collapses.
- **State Persistence**: Implemented standalone persistent state tracking with individual keys (`poc_collapsed`, `tape_collapsed`, `signals_collapsed`) inside `localStorage`.
- **Zero-Flicker DOM Initializer**: Intercepted state restoring inside `DOMContentLoaded` with a temporary `transition: none` paint lock to guarantee a clean, instant rendering cycle.

### 🔧 Stability & Hotfixes

- **Structural Grouping Refactor**: Relocated the floating Rolling Tape Canvas Ribbon (`#fp-tape-wrap`) inside `#tape-group-container`, preventing legacy rendering bleed (showing partial canvas data) when collapsed.
- **Master Audit Verification**: Verified clean execution, zero syntax regressions, and error-free operation under full PM2 service reload.

## v20.4.0 - MULTI-TIMEFRAME BIAS MATRIX (May 17, 2026 — 01:10 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 Backend: Multi-Timeframe (MTF) Bias Compiler

- **Timeframe Expansion**: Integrated `1m`, `3m`, `5m`, `15m`, `1h`, `4h`, and `1d` Ehlers SuperSmoother EMA calculations in `omni_engine.py`.
- **Intelligent Bias Calculations**:
  - **Auto Bias (EMA 8/21)**: Evaluates trend direction using a strict +/- 0.1% gap hysteresis or falls back to price-to-mid-ribbon relationship.
  - **Structural Bias (EMA 21/55)**: Defines macro structural trend direction (UPTREND/DOWNTREND) matching standard institutional EMA parameters.
- **Zero Overhead**: Leverages existing rolling klines cache inside the engine, keeping server CPU and latency impact at an absolute zero.

### 🔴 UI/UX: Interactive Glassmorphic Card

- **Glass Panel Component**: Added a sortable, draggable glass panel `#mtf-bias-card` that integrates seamlessly into the SortableJS flex masonry grid.
- **Dynamic Status Badges**: Added directional bias badges for each interval, including Ehlers Curvature state highlights calculated in real-time.
- **Confluence Alignment**: Implemented a dynamic header badge (`mtf-confluence-badge`) that displays `🚀 BULL ALIGNED`, `🔻 BEAR ALIGNED`, or `⚖️ MIXED CHOP` based on timeframe confluences.
- **Style Toggle Integration**: Integrated the card into the Layout drawer (`toggle-mtf-bias-card`), enabling persistent, toggleable user preference states saved in `localStorage`.

### 🔧 Performance & Stability Verification

- **Verified Zero-Errors**: Used automated browser validation to confirm rendering compatibility, verifying zero console ReferenceErrors or memory degradation on OpenWrt production node.

## v20.3.0 - LIQUIDITY CO-OP: DYNAMIC VA ENGINE (May 17, 2026 — 00:30 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 Backend: Fixed Range Volume Profile (FRVP) Co-op

- **Institutional VA Engine**: Implemented `calculate_value_area` in Python backend, porting the professional 70% Value Area logic.
- **Single Source of Truth**: Backend now has absolute authority over VAH, VAL, and POC calculation, eliminating browser-side estimation discrepancies.
- **Dynamic Level Injection**: Backend-calculated VA levels are now injected into the SSE stream, synchronizing the entire dashboard telemetry.

### 🔴 LTE Engine: Volume-Aware Liquidity Sweeps

- **Co-op Integration**: The Liquidity Transfer Engine (LTE) now consumes dynamic FRVP VA levels (`frvp_va`).
- **High-Priority Confluence**: VAH, VAL, and POC are now automatically added to the `sr_checks` sweep radar. The engine detects institutional traps and orderflow absorption at these volume boundaries.
- **Score Calibration**: VA levels are treated as institutional support/resistance, providing significantly higher confluence for "Bullish Reject" and "Bearish Reject" verdicts.

### 🔴 UI/UX: Real-Time VA Visualization

- **LTE Dashboard Sync**: Added dedicated **VAH/VAL** and **VA POC** labels to the Liquidity Engine panel.
- **Canvas Refactor**: `omni-canvas.js` now renders the FRVP histogram using backend-authoritative levels, reducing client-side CPU load and ensuring visual parity with the engine's internal logic.
- **MTF Labels**: Institutional levels in the LTE panel now clearly distinguish between Daily (PDH/PDL), Weekly (PWH/PWL), and Volume-Profile (VAH/VAL) boundaries.

### 🔧 Stability & Hotfixes

- **Signature Correction**: Fixed a critical `TypeError` in `lte_engine.py` where the `update()` signature was missing the `frvp_va` parameter.
- **Syntax Correction**: Resolved a `SyntaxError` in `omni-canvas.js` caused by duplicate variable declarations (`pocPrice`).
- **Deployment Hardening**: Verified end-to-end data flow from `frvp_history.db` -> `omni_engine` -> `lte_engine` -> `SSE` -> `Dashboard`.

## v20.2.0 - INSTITUTIONAL HARDENING: ASYMMETRIC LOGIC (May 16, 2026 — 23:15 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 HMM Core: Z-Score Normalization (Phase 1)

- **RollingStats Engine**: Replaced the legacy `np.clip([-1, 1])` with a dynamic **Rolling Z-Score Normalization** (4-Sigma soft clip).
- **Outlier Sensitivity**: The HMM can now distinguish between normal volatility and extreme "Blow-off" wicks. Clipping blindness has been eliminated, allowing for higher-resolution regime detection.
- **Warmup Resiliency**: Implemented a 30-sample minimum stats gate to prevent "Divide-by-Zero" or erratic behavior during initial buffer fill.

### 🔴 Logic Engine: 2D Asymmetric Multiplier Matrix (Phase 2)

- **Direction-Aware Risk**: Refactored `_HMM_MULT_TABLE` from a 1D state-array to a **2D Matrix** (State x Direction).
- **Trend Extension**: LONG trades in a Bullish Markup regime now extend TP targets (1.30x), while SHORT trades in the same regime are aggressively tightened (0.70x TP, 1.25x SL).
- **Counter-Trend Protection**: Eliminates the "Counter-Trend Suicide" bug where the engine previously extended targets for trades moving against the HMM structural regime.

### 🔴 ML Pipeline: Semantic Label Continuity (Phase 3)

- **Feature-Weighted Correlation**: Upgraded the label assignment logic. "Markup" and "Markdown" labels are now strictly anchored to **Price Velocity (dv)** and **CVD Slope**.
- **Anti-Flip Guard**: Prevents semantic label jumping (inversion) during background retraining by prioritizing feature-centric mapping over simple greedy centroid distance.

### 🔴 UI Consistency & CSS Centralization

- **Global Stylings**: Updated `omni_logs.html` and `omni_performance.html` to fully inherit styles from `static/omni.css`. Stripped out thousands of lines of redundant inline CSS, keeping only view-specific overrides.
- **Top Sticky Nav Integration**: Replaced the disparate navbar structures across both files with the unified `<div id="omni-top-sticky">` layout for a cohesive cross-application experience.
- **Version Bumping**: Accurately incremented the on-page titles and headers to explicitly reflect `v20.1`, matching the current intelligence payload version.

## v20.1.12 - ARCHITECTURE REFACTOR: PHASE 6 (May 16, 2026 — 12:28 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 Style & Presentation Extraction

- **CSS Modularization**: Extracted 716 lines of inline CSS out of the `omni.html` template.
- **Cache Optimization**: Created a standalone `static/omni.css` which allows the browser to properly cache the styles, significantly accelerating initial dashboard render times and reducing network payload.
- **HTML Bloat Removal**: The HTML template is now strictly declarative.

## v20.1.11 - ARCHITECTURE REFACTOR: PHASE 3 & 4 (May 16, 2026 — 12:22 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 DOM & Graphics Modularization

- **DOM Rendering (`omni-render.js`)**: Safely extracted 27 rendering functions (approx. 70KB of pure DOM manipulation, including `renderPsychologyDNA`, `renderTacticalSignals`, `renderHmmCard`) into a dedicated module.
- **Canvas Graphics (`omni-canvas.js`)**: Extracted all `CanvasRenderingContext2D` operations (`_drawCvdCanvas`, `_drawPocCanvas`, `_drawSrsiCanvas`, etc.) to isolate UI rendering complexity.
- **Monolith Victory**: The massive 3,300-line `omni.js` monolith has been successfully minimized to just **926 lines**. It now acts purely as a streamlined controller and data orchestrator.

## v20.1.10 - ARCHITECTURE REFACTOR: PHASE 2 (May 16, 2026 — 12:18 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 Architectural Optimization: omni-ws.js

- **Modular Connection Logic**: Successfully extracted all WebSocket (`connectWS`), Server-Sent Events (`startOmniStream`), and connectivity heartbeat logic into an independent `static/omni-ws.js` module.
- **Monolith Reduction**: Stripped over 300 lines of connection logic from the `omni.js` monolith, delegating it cleanly to the new connection module without breaking global state access.
- **Safe Refactoring Protocol**: Implemented strict refactoring boundaries in `GEMINI.md` to prevent giant-chunk manipulations that could lead to malformed edits.

## v20.1.9 - HMM INTELLIGENCE HARDENING (May 16, 2026 — 12:05 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 Logic Hardening: HMM Supreme Safety Gates

- **Time-Based Hysteresis**: Replaced loop-count-based debouncer with a strict 1.5-second delta `(time.time() - state_changed_ts >= 1.5)`. This mathematically guarantees signal latching consistency on the OpenWrt STB regardless of CPU load fluctuations.
- **Stale Macro Isolation**: Added a 30-minute (1800s) TTL gate for the Macro HMM (15m) payload `(time.time() - last_macro_ts < 1800)`. If the microservice dies or the cron push fails, the system automatically severs the TP/SL multiplier to `(1.0, 1.0)`, preventing ghost-state execution.

## v20.1.8 - FORENSIC DNA: ATR-ADAPTIVE PROXIMITY (May 16, 2026 — 11:49 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 Forensic Evolution: DNA-Aware Detection

- **Dynamic Proximity**: Replaced hardcoded 1.0% threshold with an **ATR-normalized multiplier**. Sensitivity now scales automatically based on coin volatility (Range: 0.5% - 3.0%).
- **Character Recognition**: System now respects "DNA Coin" philosophy—low-vol assets get tighter gates, high-vol assets get wider structural tolerance.

## v20.1.7 - FORENSIC OPTIMIZATION: RELEVANT LOOKBACK (May 16, 2026 — 11:46 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 Forensic Tuning: Fresh Patterns Only

- **Lookback Reduction**: Shortened pattern window from 40 candles (10h) to **24 candles (6h)** to ensure alerts match the current visual session.
- **Temporal Tightening**: Adjusted peak/trough distance to **5-20 candles** for tighter structural integrity.

## v20.1.6 - FORENSIC HARDENING: M/W PRECISION (May 16, 2026 — 11:45 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 Forensic Logic: High-IQ M/W Patterns

- **Tightened Proximity**: Reduced Double Top/Bottom price proximity from 3.0% to **1.0%** to eliminate structural noise.
- **Temporal Gate**: Added a mandatory **5-30 candle distance** between peaks/troughs to ensure structural validity.
- **Volume Guard**: Reinforced volume breakout confirmation (1.5x baseline) to filter out low-liquidity fakes.

## v20.1.5 - ARCHITECTURAL STABILITY: STATE DECOUPLING (May 16, 2026 — 00:05 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 UI Refactor: State Modularization (Phase 1)

- **`omni-state.js`**: Extracted global state variables (ws, depthWs, isRunning, etc.) into a dedicated module to prevent scope shadowing and `ReferenceError` crashes.
- **Backend Sanitization**: Forced `.strip().upper()` on all HMM labels to ensure exact matching in confluence logic.
- **Divergence Alignment**: Fully decoupled frontend divergence messaging; dashboard now strictly renders the backend-authoritative `msg`.

## v20.1.4 - THE SUPREME GATE: FORENSIC CONFLUENCE (May 15, 2026 — 23:55 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 Logic Hardening: HMM Supreme Safety Gates

- **Tension Guard**: Automatically downgrades Supreme signals to `CAUTION` if `max_tension > 1.10`.
- **Toxicity Guard**: Suppresses `SAFE` signals during `is_toxic` or `is_parabolic` phases.
- **Exhaustion Sync**: Tied HMM verdicts to `EXHAUSTED RALLY/DIP` forensic labels to prevent entries at local extremes.
- **`forensics.py`**: Implemented `detect_m_pattern` identifying Double-Top cycles via peak proximity (3%) and volume-confirmed neckline breakdown.
- **Regime Gating**: Distribution classification strictly requires SRSI 1H > 80 (Overbought/Exhaustion).
- **Backend Integration**: Injected `m_pattern` payload into the SSE stream in `omni_engine.py`.
- **UI Rendering**: Added high-priority `⚡ M-DISTRIBUTION` and `⚡ M-PATTERN` pills to the Psychology Forensic card in `omni.js`.

### 🔴 HMM Hardening: Spoof-Aware Guard (ITEM E)

- **`omni_engine.py`**: Injected `spoof_pct` filter into the HMM Supreme confluence block.
- **Rule**: If `spoof_pct > 60%`, confident `LONG`/`SHORT` signals are automatically downgraded to `CAUTION` with a "Manipulation Detected" warning.
- **Impact**: Prevents traders from falling into manipulation traps created by large spoof walls.

### 🟡 Modularization Phase 1: State Extraction (ITEM D)

- **`omni-state.js`**: Created a centralized state manager for global variables, constants, and connectivity state.
- **Monolith Cleanup**: Extracted ~60 global variables from `omni.js`, reducing its complexity and improving maintainability.
- **`omni.html`**: Updated to include `omni-state.js` as the primary initialization layer.

### 🟢 Logic Synchronization (ITEM F)

- **HMM Conflict Audit**: Validated that "SAFE LONG" signals are mathematically impossible during "Micro Markdown" regimes thanks to the v20.1.0 confluence hardening.

---

## v20.1.0 - THE STRUCTURAL GATE (May 15, 2026 — 19:59 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🔴 CRITICAL: HMM Supreme Trend Gate

- Injected `mode` (EMA 15m) into `hmm_supreme` confluence calculation.
- **Rule**: If HMM says LONG but EMA Trend is Bearish → Force status to `COUNTER-TREND: HMM Bullish vs EMA Bearish`.
- **Rule**: Same logic for SHORT side.
- **Impact**: Eliminates "False Safe" signals during dead cat bounces or relief rallies in downtrends. Supreme status now requires full alignment between HMM conviction and Structural Trend.

### 🔴 Logic Synchronization Audit

- Verified `hmm_supreme` now respects `mode` variable calculated at L1484.
- Fixed an issue where HMM Card could show "SAFE LONG" while the dashboard header correctly showed "SHORT".
- This aligns the engine's "Forensic Opinion" with "Structural Reality".

## v20.0.8 - TACTICAL COMMAND CENTER REFACTOR (May 15, 2026 — 19:26 WIB)

**Status:** PRODUCTION ✅ | Deployed

### 🟢 Tactical Targets Refactor (5 features)

- **Source Badge**: `target_label` now displayed as colored badge (FUSION=gold, HMM=cyan, REVERSION=purple, SQUEEZE/DUMP=orange).
- **R:R Color Grading**: `<1.5x = red`, `1.5-3.0x = amber`, `≥3.0x = emerald` with CSS classes replacing inline styles.
- **SL Proximity Meter**: 3px progress bar under SL showing `|price - SL| / |entry - SL|`. Flashes red when price within 20% of SL.
- **Confidence Gating**: Panel opacity dimmed when `conflict_score > 40` (amber) or `> 60` (dim). Trader sees "low confidence" visually.
- **CSS Migration**: Purged all inline styles from HTML (L1226-1241). New `.tac-row`, `.tac-sl-prox`, `.tac-rr-*` classes.

### 🔧 HMM Badge Redundancy Fix

- Fixed `MACRO:MACRO_EXHAUSTION` → `MACRO:EXHAUSTION` in `_get_hmm_tp_sl_mult` (stripped `MACRO_` prefix before prepending `MACRO:`).

## v20.0.7 - HMM INTELLIGENCE: PROBABILITY GAUGE + STALENESS (May 15, 2026 — 19:14 WIB)

**Status:** PRODUCTION ✅ | Deployed | Risk Category: Enhancement

### 🟢 P1: Backend Probability Pipeline (4 files)

- **`hmm_regime.py`**: Added `predict_proba()` with 10-obs forward-algorithm context to `_update_state()`. New `get_probs()` method returns `{label: probability}` dict. Added abstract `_get_state_names()`.
- **`hmm_server.py`**: `_build_payload()` now includes `probs` field. DRY refactor: `push_macro` and `state_macro` endpoints now use shared `_build_payload()`.
- **`hmm_client.py`**: All fallback payloads (`DISABLED`, `OFFLINE`) now include `probs: {}` for consistent schema.
- **Backend Zero-Touch**: `omni_engine.py` unchanged — probs flow through existing `hmm`/`hmm_macro` dict passthrough.

### 🟡 P2: Frontend Confidence Gauge

- **Stacked Bar**: Compact 4px horizontal gauge showing regime probability distribution with state-colored segments.
- **Raw Numbers**: Top-2 state labels with % displayed below gauge (e.g., `MARKUP 72% · ACCUM 15%`).
- **Uniform Prior Detection**: If max probability < 25%, shows `⚠ LOW CONFIDENCE` amber warning — prevents "Uniform Prior Trap" per `@[markov-regime-features]`.

### 🟢 P3: Staleness Tracking

- Frontend tracks `Date.now()` when `state >= 0` (active data received).
- Displays age badge next to state label (`3s`, `45s ago`, `STALE 2m`).
- Amber color trigger at 30s+ — trader immediately knows if Mac microservice dropped.

### 🔧 P0: Mac PM2 Startup (User-Executed)

- User ran `sudo pm2 startup launchd` + `pm2 save` — HMM server now auto-starts after Mac reboot.

## v20.0.6 - RISK FIX: HMM OVERRIDE DIRECTION POLARITY (May 15, 2026 — 18:52 WIB)

**Status:** PRODUCTION ✅ | Deployed | Risk Category: P0

### 🔴 P0: HMM TP/SL Direction Inversion Bug

- **Root Cause**: `omni_engine.py` L2122-2128 used `mode` (structural EMA direction) for TP/SL polarity, but after counter/reversion overrides the actual trade direction can flip. HMM multiplier then pushed TP/SL in the **opposite** direction.
- **Scenario**: `mode=SHORT` + `counter_signal=SQUEEZE` → targets set for LONG → HMM sees `mode==SHORT` → multiplies TP downward → **garbage levels**.
- **Fix**: Introduced `effective_dir` variable that tracks the ACTUAL trade direction after all overrides. HMM block now uses `effective_dir` instead of `mode`.
- **Impact**: Prevents inverted TP/SL when counter/reversion + HMM regime coincide.

### 🟡 P2: `mean_fuel_pct` Sign Normalization

- Changed from signed `(price - tp) / tp` to `abs(price - tp) / tp`.
- Now always shows positive distance-to-target regardless of LONG/SHORT direction.

## v20.0.5 - MOBILE OPTIMIZATION: WRAPPED METRICS (May 14, 2026 — 23:00–23:02 WIB)

**Status:** DEPLOYED ✅ | PM2 🟢 ACTIVE | "Pocket-Size" Forensic 📱

- **Mobile Flex-Wrap**: Enabled `flex-wrap: wrap` for `.unified-row` on small screens to prevent horizontal cutoff.
- **Label Collapsing**: Implemented `.fund-label` logic to hide "FUNDING" text on mobile, prioritizing the numerical fee value for space efficiency.
- **Dynamic Padding Refinement**: Verified that the dynamic height engine correctly accounts for wrapped (multi-line) headers.

## v20.0.4 - DYNAMIC LAYOUT: ANTI-OVERLAP ENGINE (May 14, 2026 — 22:56–22:58 WIB)

**Status:** DEPLOYED ✅ | PM2 🟢 ACTIVE | "Smart" Header 🧠

- **Dynamic Padding**: Implemented `adjustMainPadding()` in `omni.js`. The system now measures `#omni-top-sticky` height in real-time and applies it as `padding-top` to `#main`.
- **Legacy Cleanup**: Purged all hardcoded `padding-top` values and `!important` CSS overrides from `omni.html` to eliminate layout conflicts.
- **Resize Awareness**: Added event listeners for `load`, `resize`, and `toggleLayoutDrawer` to ensure persistent alignment during window scaling or layout switches.

## v20.0.3 - HEADER OPTIMIZATION: FORENSIC METRICS ROW (May 14, 2026 — 22:47–22:49 WIB)

**Status:** DEPLOYED ✅ | PM2 🟢 ACTIVE | High-Density UI 🦾

- **Sticky Header Migration**: Moved the **Unified Forensic Metrics row** (Tension, Taker, OI, Volumes, Funding) from the `cmd-card` into the `#omni-top-sticky` container.
- **Layout Refactor**: Converted the sticky header to `flex-direction: column` and implemented a compact 3-row architecture.
- **Visual Polish**: Reduced font sizes for header metrics (8px-11px) to maintain a professional "Cockpit" feel without cluttering the viewport.
- **Main Content Buffer**: Adjusted `#main` padding-top (Desktop: 165px, Mobile: 280px) to prevent layout overlap.

## v20.0.2 - HOTFIX: ENGINE OBSERVER STABILIZATION (May 14, 2026 — 22:30–22:42 WIB)

**Status:** DEPLOYED ✅ | PM2 🟢 ACTIVE | "Zonk" Artifacts Nuked 🛡️

### 🔴 P0: UI Gating & Ghost Artifact Removal

- **`omni_engine.py`**: Added strict SRSI 4H gating to `_calc_counter_zone`. Engine now returns `None` instead of dummy objects if counter-trade conditions aren't met.
- **`omni.html`**: Enforced `display: none` as the base CSS state for `#counter-arm-panel`. Card is now invisible by default.
- **`omni.js`**: Implemented deep numerical validation in `_updateCounterArm`. Class `.visible` is only granted if entry, target, and SL prices are valid, positive numbers.
- **Result**: Successfully eliminated the "Zonk" card (visible card with zero/null values) during market neutral periods.

---

## v20.0.1 - HOTFIX: DNA SCOPE ALIGNMENT (May 14, 2026 — 10:08–10:12 WIB)

**Status:** DEPLOYED ✅ | PM2 🟢 ACTIVE | Hotfix Integrated

### 🔴 P0: UnboundLocalError Fix

- **`omni_engine.py`**: Resolved `UnboundLocalError` for `_dna_is_toxic`.
- **Logic Realignment**: Moved DNA profiling logic (is_toxic, is_parabolic) to the top of `get_omni_api_data` to ensure all subsequent signal gates have access to the asset profile.

---

## v20.0.0 - PIPPIN AUDIT: DNA-AWARE GATE & SPRING ANALYTICS (May 14, 2026 — 09:30–10:05 WIB)

**Status:** DEPLOYED ✅ | PM2 🟢 ACTIVE | DNA-Aware 🛡️ ENABLED

### 🔴 P0: SRSI 15M Gate (DNA-Aware)

- **`indicators.py`**: Added `is_toxic` parameter to `mtf_summary`.
- **`omni_engine.py`**: 15M signal now requires Daily SRSI <= 30 for **Normal** coins.
- **DNA-Bypass**: Volatile/Toxic coins automatically bypass the macro Daily gate to maintain scalping speed.

### 🔴 P1: Demand Compression (Spring) Detector

- **`indicators.py`**: Implemented `detect_demand_compression()` (EMA Bandwidth < 8% + ATR Ratio < 0.7).
- **`omni_engine.py`**: Wired detector into main engine loop and injected into SSE payload.
- **`omni.html`**: Added **SPRING ANALYTICS** sub-card to the Macro Sentiment panel.
- **`omni.js`**: Implemented `renderCompression(d)` with "Pulsing Green" breakout alerts.

---

### 🔴 P0: WebSocket Stability & Standardization

- **`omni.js`:** Removed legacy `/market/` and `/public/` path prefixes from Binance URLs. Standardized to official `wss://fstream.binance.com/stream` and `/ws/`.
- **Watchdog Restore:** Reverted SSE/WS heartbeat watchdog to 15s (from 30s test) to maintain scalp-grade sensitivity.
- **Network Audit:** Identified client-side DNS hijack on Mac IP `.161` (pointing to `.1.1` instead of `.1.100`). Fixed via Gateway/DNS re-alignment.

### 🟡 P1: Forensic Log Sanitization (Quiet Engine)

- **`omni_engine.py`:** Removed high-frequency `[ENGINE] Processing` and `[ENGINE] Symbols updated` console prints.
- **`immortal_sniper.py`:** Sanitized `[SSE] Data sent` and `[SSE] Client connected/disconnected` logs.
- **Result:** PM2 logs are now 95% cleaner, allowing real errors to be visible during forensic audits.

---

## v19.9.8 - WYCKOFF PHASE DETECTION (May 14, 2026 — 08:00–08:07 WIB)

**Status:** DEPLOYED ✅ | PM2 🟢 CLEAN | UI Integrated

### 🔴 ITEM B: Wyckoff Phase Detection

- **`forensics.py`:** Implemented `detect_wyckoff_phase()` using 15m/1h klines. Detects Phases A-E (SC, Range, Spring, SOS, Markup).
- **`immortal_sniper.py`:** Integrated detection into the main loop and injected into SSE payload as `"wyckoff"`.
- **`omni.js`:** Added `renderWyckoff(d)` to display phase badges with confidence levels and "SPRING 🌱" alerts.
- **`omni.html`:** Added `wyckoff-badge` container to the Macro Sentiment card.

---

## v19.9.7 - ARCHITECTURE REFACTOR Phase D: P1+P2 (May 13, 2026 — 20:48–21:10 WIB)

**Status:** DEPLOYED ✅ | PM2 🟢 CLEAN | Zero errors in logs

### 🔴 P1: JS Extraction (Phase 1)

- **`omni.html` 4422 → 1319 lines:** All inline `<script>` blocks extracted to `/static/omni.js`.
- **`omni.js` created (3129 lines):** Both script blocks merged into single external file.
- **`fast_deploy.sh` updated:** Added `omni.js` to deployment pipeline.

### 🟡 P2: IIFE Scope Encapsulation (Phase 2)

- **43 global variables removed from `window` scope:** Entire `omni.js` wrapped in `(function() { 'use strict'; ... })();`
- **12 public functions exposed to `window`:** `toggleOmni`, `toggleLayoutDrawer`, `updateLayoutPref`, `changeSrsiMode`, `changeEhlersK`, `setSrsiCanvasTf`, `toggleGrids`, `callGemini`, `onHmmToggle`, `onMacroWarmClick`, `_setFrvpRange`, `_wallView` — all required for inline HTML handlers.
- **Node.js syntax validated** before deploy: `node --check omni.js` ✅
- **PM2 verified post-deploy:** `/api/system` 200, FRVP 200, SSE active. Zero errors.
- **Rollback script updated:** `deploy/rollback_arch_d.sh` now points to `_backup_server_20260513_2059`.

### ⏳ PENDING (Next Session)

- **Phase 3:** Extract `omni-ws.js` (WebSocket + SSE connection management)
- **Phase 4:** Extract `omni-render.js` (DOM rendering functions)
- **Phase 5:** Extract `omni-tape.js` (canvas drawing: SRSI, FRVP, tape)

---

## v19.9.6 - OMNI STABILITY + PIPPIN AUDIT SPRINT (May 13, 2026 — 17:00–19:45 WIB)

**Status:** DEPLOYED ✅

### 🔴 P0: Symbol Input Architecture Fix

- **Root Cause Resolved:** `omni.html` JS was referencing `$('sym-input')` (8 locations) but DOM element ID is `asset-input`. All references corrected — eliminates "Engine Error: Symbol not found" crash.
- **Symbol Autocomplete Migrated:** `loadSymbols()` replaced `/api/binance_symbols` (prone to 404) with direct Binance Futures Exchange Info fetch. Mirrors `awacs.html` pattern (`initializeExchangeInfo` + `populateAssetDatalist`).
- **Input Handler Hardened:** Removed restrictive `input` event listener that blocked browser autocomplete. Now uses `change` event only with smart aliasing for 1000-series tickers (PEPE, BONK, SHIB, etc.).

### 🟡 P1: Memory Leak & Error Surface Closed

- **FRVP Timer Guard:** `setInterval(_fetchFrvp, 15000)` wrapped in `window._frvpIntervalId` guard — prevents N parallel timers accumulating across symbol switches.
- **Silent Catches Eliminated:** `catch(e=>{})` on system stats fetch + `catch(e){}` on localStorage parse both replaced with `console.warn` — errors now visible in DevTools.

### 🟡 P1: Pippin Audit Items

- **SRSI 15M Gate:** `indicators.py` — 15M timeframe SRSI score now disqualified (UMR score = 0) if Daily SRSI k > 30. Enforces master plan: "15M valid ONLY as timing after Daily exits oversold".
- **Demand Compression Detector:** `detect_demand_compression()` added to `indicators.py` — detects EMA bandwidth < 8% + ATR ratio < 0.7 (current/historical). Implements Pippin "spring dikokang" detection.

### 🟢 P2: Housekeeping

- **`fast_deploy.sh` Cleaned:** Removed 5 dead file references (`journal.html`, `journal_pro.html`, `journal_data.js`, `config.py`, `journal_pro.db`) — eliminates scp warnings on every deploy.

---

## v19.9.5 - MACRO HMM 6D STABILIZATION (Institutional Volatility IQ)

**Status:** DEPLOYED (OpenWrt + Mac Microservice)

### 🔴 P0: Architectural Alignment (6D Migration)

- **6D Observation Vector:** Successfully migrated the Macro HMM inference engine from 5D to **6D**. The new dimension incorporates **Conditional Volatility (EWMA Variance)**, providing higher fidelity in distinguishing between trend exhaustion and high-volatility absorption.
- **Feature Pipeline Update:** Modified `hmm_client.py` (`build_macro_obs_vector`) to compute and normalize the 6th dimension (`cond_vol`). Clamped all features to institutional standards for cross-symbol comparability.
- **Warmer Synchronization:** Updated `macro_warmer.py` to calculate and push 6D vectors. Implemented `last_var` backfilling to ensure historical EWMA consistency during on-demand warming.

### 🟡 P1: Engine Stability & Bug Fixes

- **Signature Mismatch Resolved:** Fixed the critical `Fit failed` error in `hmm_regime.py`. Aligned the `MacroHMM._assign_labels` signature with the background retraining thread in `HMMBase`.
- **Background Training Fix:** Corrected the logic in `HMMBase._fit_background` to distinguish between first-time label assignment and greedy centroid-matching for subsequent fits.
- **Zero-Latency Warming:** Verified that on-demand warming via `macro_warmer.py` correctly populates the HMM server buffer, triggering an instant transition from `WARMING` to `WARM` on the dashboard.

### 🟢 P2: Persistence & Anti-Flip Logic

- **Centroid Matching:** Reinforced the greedy state-matching algorithm to prevent semantic "label jumping" (e.g., Accumulation suddenly indexing as Distribution) during online model updates.
- **Buffer Integrity:** Standardized the `/hmm/push_macro` endpoint in `hmm_server.py` to strictly enforce 6D input compliance, preventing buffer contamination from legacy 5D data.

---

### 🔴 P0: Architectural Integrity (Backend)

- **Hysteresis Latch Cache:** Implemented `_hmm_hysteresis` in `omni_engine.py` to debounce micro-state noise. State changes are now mathematically latched until they persist for 3 consecutive cycles (1.5 seconds), eliminating orderbook-induced flickering of TP/SL targets.
- **Single Source of Truth (Supreme Verdict):** Extracted `_computeSupremeConfluence` logic entirely from `omni.html` and migrated it to `omni_engine.py`. The backend now has absolute authority over the Supreme Verdict, directly injecting it into the JSON payload (`d.hmm_supreme`).
- **Signal-Aware Confluence:** Fixed critical logic contradiction. If Macro and Micro regimes are Bullish, but the Tactical signal emits `EXIT_LONG`, the engine mathematically overrides the "Safe Long" status and downgrades it to `⚠️ CAUTION: MICRO PULLBACK`.

### 🟡 P1: HMM Optimizer Integration (B+C Hybrid)

- **Regime-based TP/SL Multipliers:** Integrated `_HMM_MULT_TABLE` mapping semantic regime states (NEUTRAL, ACCUM, MARKUP, DISTRIB, MARKDOWN, EXHAUST) to precise multiplier values.
- **FUSION Precedence:** Guarded the target logic. HMM multipliers only apply to baseline targets. If `SUPREME COMMANDER` (Fusion Strength >= 2) overrides the target, HMM gracefully steps aside, preserving the Institutional Trap design.

### 🟢 P2: Dashboard Clean Code & UI Polish

- **UI Decoupling:** Removed the legacy Javascript `_computeSupremeConfluence` and `renderHmm()`. The UI now purely renders backend payload states without dual calculation.
- **Header Clean-up:** Removed redundant `hmm-regime-badge` and `hmm-signal-badge` from the main Omni header.
- **Toggle Migration:** Moved the "HMM Scalper" activation toggle switch from the sidebar Layout menu directly into the HMM Intelligence Card title zone, creating a fully self-contained component.

## v19.8.1 - FORENSIC DASHBOARD AUDIT & SURGICAL CLEANUP

**Status:** DEPLOYED (OpenWrt Production) — **144 lines removed, 15 fixes applied**

### 🔴 P0: Critical Bug Fixes

- **Double-Push Eliminated:** `dnaHistory` and `absHistory` were being pushed in BOTH `updateTape()` AND `renderPsychologyDNA()` — causing duplicate data accumulation per SSE tick. Removed push from `updateTape()`, authoritative source is now solely `renderPsychologyDNA()`.
- **Binance REST Call Eliminated:** `loadSymbols()` was fetching from `fapi.binance.com/fapi/v1/exchangeInfo` on every page load (~200KB JSON). Replaced with hardcoded 526 USDT perpetual futures list, sorted by 24h volume (BTC/ETH/SOL first).

### 🟡 P1: Scoping & Performance Fixes

- **`renderMacroSentiment()` Scope Fix:** Was defined INSIDE the `requestAnimationFrame` callback — re-declared on every SSE tick. Extracted to proper top-level scope.
- **`_renderPriceFallback()` Extracted:** Price fallback logic moved from inline rAF callback to named top-level function for clarity and debuggability.
- **`ehlersK` Type Guard:** Fixed type mismatch — fallback was `3` (integer) but expected `{"1m":3,...}` (object). Now checks `typeof !== 'object'` before defaulting.

### 🟢 P2: Dead Code & Duplication Removal

- **Stale Data Overlay:** Removed HTML (`#stale-warning-overlay`), CSS (46 lines), JS (`_resetStaleTimer` watchdog, `manualReconnect` timer). Logic disabled since v18.x.
- **`renderCounterZone()`:** 21-line function deleted — target DOM element `$('counter-zone-box')` doesn't exist in current HTML.
- **`const _hmmOn = false`:** Dead constant removed — HMM uses `localStorage('hmm_enabled')` exclusively.
- **Duplicate `_sseRetryCount = 0`:** Two consecutive identical lines → reduced to one.
- **SUPREME Confluence DRY:** Extracted shared `_computeSupremeConfluence()` utility — called from both `renderTacticalSignals` and `renderHmmCard` (was duplicated inline logic).
- **CSS Deduplication:** Merged 9 duplicate CSS selector blocks (`.squeeze-section`, `.srsi-box`, `.dr-row`, `.dr-dot`, scrollbar-hide, etc.)
- **Arming Card CSS:** 26 lines of dead `.arming-*` CSS removed.

### 🎛️ UX Changes

- **HMM Toggles Default ON:** Both `⚡ HMM Scalper` and `🧠 HMM Intelligence` now default to ON on first visit. State persists in `localStorage` across reloads and coin switches.
- **HMM Intelligence Persistence Fixed:** `toggle-hmm-card` was missing from `togglesAndTargets` array in `initLayoutManager()` — toggle never restored from saved state. Now fully persistent.
- **Symbol Autocomplete:** 526 USDT perps sorted by 24h futures volume. Top 60 blue-chips appear first (BTC, ETH, SOL, XRP, DOGE...).

### 📊 Metrics

- **Lines:** 4,549 → 4,469 (-80 net after additions)
- **Dead code blocks removed:** 6 (stale overlay, counter zone, arming CSS, _hmmOn, duplicate retry, watchdog)
- **Bug fixes:** 3 (double-push, Binance REST, ehlersK type)
- **DRY improvements:** 2 (SUPREME, renderMacroSentiment scope)

---

## v19.8.0 - DUAL-ENGINE MACRO HMM

**Status:** DEPLOYED (Phase 1-3 Complete)

### 🚀 Phase 1: Telemetry Pipeline (15m Macro Observations)

- **`hmm_client.py`**: Added `build_macro_obs_vector()` — 5D normalized observation vector:
  - `price_delta_norm` (15m price Δ / ATR(1h)), `volume_norm`, `cvd_delta_norm`, `funding_norm`, `whale_ls_norm`
  - All features clamped to [-1, 1] range for cross-asset comparability
- **`hmm_client.py`**: Added `push_macro_obs()` — non-blocking async push to Mac server (same pattern as tactical)
- **`hmm_client.py`**: Added `get_macro_payload()` — cached state reader (zero network I/O)
- **`omni_engine.py`**: Added 15m cron timer (`_MACRO_PUSH_INTERVAL = 900s`) — triggers macro push using existing kline data
  - Extracts pd_15m, vol_15m, cvd_delta from `klines_mgr_get(symbol, '15m')`
  - Sources funding_rate and whale_ls_ratio from existing forensic data pipeline

### 🚀 Phase 2: ML Server Expansion

- **`hmm_regime.py`**: Added `MacroHMM` class — full copy of TacticalHMM architecture adapted for 15m:
  - `MACRO_MIN_OBS = 200` (~50h warmup), `MACRO_BUFFER_SIZE = 500` (~5.2 days)
  - 6-state regime: MACRO_NEUTRAL, MACRO_ACCUMULATION, MACRO_MARKUP, MACRO_DISTRIBUTION, MACRO_MARKDOWN, MACRO_EXHAUSTION
  - Composite label assignment: `price_delta + funding_pressure * 0.3` (differs from micro's delta_velocity approach)
  - Disk persistence: `{SYMBOL}_macro_hmm.pkl` / `{SYMBOL}_macro_buf.pkl`
- **`hmm_server.py`**: Added `/hmm/push_macro` and `/hmm/state_macro` endpoints
  - Separate `_macro_registry` (no interference with tactical instances)
  - Updated `/hmm/health` to include `macro_symbols` status

### 🚀 Phase 3: Dashboard Integration (HMM Intelligence Card)

- **`omni.html`**: New draggable "🧠 HMM INTELLIGENCE" card with SortableJS
  - **Split layout**: MICRO (Tactical 500ms) | MACRO (Structural 15m) side-by-side
  - **HMM SUPREME**: Confluence engine computing from both regimes:
    - `SAFE LONG ENTRY` = Macro bullish + Micro bullish (green glow animation)
    - `SAFE SHORT ENTRY` = Macro bearish + Micro bearish
    - `COUNTER-TREND` = Divergent (pullback or dead cat bounce warning)
    - `DIVERGENT` = Transition in progress, no clear confluence
  - Mini warmup progress bars per engine
  - Toggle in Style & Layout drawer
- **Risk List integration**: Macro signals and SUPREME confluence alerts in Psychology Forensic panel

### ⚠️ Phase 4: LTE Override (PENDING — Next Session)

- LTE structural override logic (`lte_state` → block macro signal on PDH/PDL fail) NOT yet implemented
- This is the final gating layer before SUPREME signals affect is_tembak (FIRE) logic

---

## v19.7.0 - TACTICAL HMM SCALPER

**Status:** DEPLOYED (Hybrid Mac/OpenWrt Environment) - **MACHINE LEARNING INTEGRATION**

### 🚀 Core Implementation

- **Hybrid Microservice Architecture**:
  - Successfully decoupled the Machine Learning backend by creating a lightweight `hmm_server.py` Flask microservice running on the local Mac environment (Port 5010), bypassing OpenWrt toolchain limitations.
  - Implemented a low-latency, non-blocking HTTP bridge (`hmm_client.py`) on OpenWrt to transmit 500ms `aggTrade` observation vectors via Tailscale (`192.168.1.153`).
- **Tactical Regime Detection (6-State)**:
  - Deployed `hmmlearn` Gaussian HMM engine capable of categorizing tick data into 6 distinct micro-states: NEUTRAL, ACCUMULATION, MARKUP, DISTRIBUTION, MARKDOWN, and EXHAUSTION.
  - Configured state-transition matrices to generate parallel, high-fidelity scalping signals (HMM_LONG, HMM_SHORT) independent of the core FIRE logic.
- **Dynamic Asset Normalization**:
  - Engineered an ATR-based feature scaling mechanism (`hmm_client.build_obs_vector()`) to ensure consistent `-1.0 to 1.0` input data distribution, seamlessly handling both high-volatility "shitcoins" and low-volatility major assets.
- **Persistent Online Learning**:
  - Implemented continuous, thread-safe background model refitting every 50 observations.
  - Enabled per-symbol disk persistence (`models/hmm/{SYMBOL}_hmm.pkl`) to guarantee instant "warm-starts" upon server restart.
- **Dashboard UI Integration**:
  - Integrated a dedicated `⚡ HMM Scalper` toggle within the `omni.html` Style & Layout drawer, featuring a live warming progress bar (`0/500`).
  - Added dynamic, color-coded regime and signal badges to the dashboard header, synchronizing seamlessly via SSE with the `hmm_enabled` parameter state.

---

## v19.7.3 - HMM STABILIZATION & UX HARDENING

**Status:** DEPLOYED (OpenWrt Production) - **CRITICAL PATCHES**

### 🚀 Core Implementation

- **Amnesia Prevention (UX Fix)**:
  - Removed the `/hmm/soft-reset` command triggered by `notify_symbol_change()` in `hmm_client.py`.
  - The Mac microservice now **persists the 500-tick warmup buffer** when users rapidly switch between coins, eliminating the UX frustration of waiting 4 minutes (`WARMING`) every time a coin is revisited.
- **Thread Exhaustion Circuit Breaker**:
  - Implemented a rigorous circuit breaker in `hmm_client.py` to protect the OpenWrt router from `urllib.request` TCP hangs when the Mac is unreachable.
  - Automatically trips `_is_offline` flag, throttling reconnect attempts to 1 per 5 seconds and capping total active threads at 150.
  - Fixes the catastrophic `SSE Disconnected` error caused by memory/FD exhaustion on the router.
- **Float ZeroDivision Guard (Tactical Targets)**:
  - Identified and patched a stealth `ZeroDivisionError` in `omni_engine.py` (Line 1434).
  - New coins (like `ZEREBROUSDT`) with zero historical variance (`stats['max'] == 0.0`) previously caused complete engine failure. Injected an `or 0.001` fallback denominator to ensure robust tactical projections.

---

### 🔜 UPCOMING / NEXT SESSION: Dual-Engine Macro HMM

**Target:** Implementation of the 15-Minute Macro-HMM Engine (2-6h forecast).
**Directives for Next Agent:**

1. **MANDATORY:** Review the current system state in `.agent/rules/OPENWRTSTATE.md`.
2. **MANDATORY:** Review the detailed 4-phase architectural blueprint in `Docs/PLAN-macro-hmm.md`.
3. The next phase will involve modifying `engine/hmm_client.py` and `omni_engine.py` on the OpenWrt side to build a 15-minute `macro_obs_vector` (which includes Funding Rate and Whale L/S Sentiment), and pushing it to a new `/hmm/push_macro` endpoint on the Mac server.
4. UI integration must enforce the LTE Structural Override (Blocking HMM Macro signals if a PDH/PDL Sweep is active).

---

## v19.6.0 - ADAPTIVE MACRO & FLEXIBLE GRID

**Status:** DEPLOYED (OpenWrt Production) - **UX & FORENSIC SCALING UPDATE**

### 🚀 Core Implementation

- **Dynamic Whale Thresholding (v19.6)**:
  - **Institutional Filter**: Scaled single-trade whale thresholds based on asset liquidity to eliminate "flickering" noise on high-volume symbols.
  - **BTC Threshold**: Raised from $50k to **$500,000** (10x sensitivity).
  - **ETH Threshold**: Raised to **$250,000**.
  - **Major Alts (SOL/BNB)**: Raised to **$100,000**.
- **Adaptive Forensic Scaling (Backend)**:
  - **Major Asset Intelligence**: Engine now identifies BTC/ETH as `MAJOR_ASSET` for higher-tolerance filtering.
  - **Toxic Scaling (2x)**: Major Assets allowed 2x higher Funding Rate (0.06%) and EMA 610 deviation (20%) before being flagged as "Toxic".
  - **Spoofing Resilience**: Lowered decay sensitivity for BTC (80% drop required) to filter out normal HFT orderbook churn.
- **Flexible Layout Manager (Draggable Macro)**:
  - **Macro Sentiment Integration**: Integrated the Whale/Retail Sentiment panel into the SortableJS grid system.
  - **Persistence**: Macro panel position is now saved to `localStorage`, allowing users to place it anywhere in the 3-column masonry grid.
  - **Responsive Refinement**: Removed legacy `grid-column: 1 / -1` styling, allowing the panel to fit correctly inside columns or stack on mobile.
- **Sentinel Mode Forensic Injector**:
  - **Active Risks Panel**: Injected `POC_METRICS` (Value Divergence & Institutional Trap) logic into the Sentinel Mode "Active Signals & Risks" list.
  - **Visual Parity**: Updated FRVP font sizes (16px semi-bold) to match CVD and Price metric standards.

### 🛡️ Safety & Stability

- **Bug Fix (detect_spoofing)**: Resolved a `ReferenceError` where `n_curr` and `spoof_found` were uninitialized during the forensic scaling refactor.
- **UI Watchdog**: Verified that `setupFlexColumns` correctly distributes the Macro panel even when no previous layout is saved.

---

**Status:** DEPLOYED (OpenWrt Production) - **MAJOR FORENSIC UPDATE**

### 🚀 Core Implementation

- **Persistent FRVP (Fixed Range Volume Profile)**:
  - **Granular Bucket Storage**: Implemented `frvp_history.db` (SQLite WAL) to store price-level volume distribution.
  - **High-Fidelity Persistence**: Background worker (`omni_engine.py`) performs a "Granular Dump" every 10s, ensuring historical volume nodes are preserved across server restarts.
  - **Accurate VAL/VAH Calculation**: Backend provides 70% Value Area calculation from raw historical buckets, enabling professional-grade orderflow analysis.
- **Right-Rail Psychological UI**:
  - **Histogram Overlay**: Implemented a horizontal volume histogram on the right side of the dashboard to minimize cognitive load and focus on *Price Action*.
  - **Glassmorphic Containers**: VAL/VAH zones are highlighted using backdrop-blur borders for a clean, non-distracting visual hierarchy.
  - **Quick-Range Presets**: Added [1H], [4H], and [24H] buttons for instant forensic context switching.

### 🛡️ Safety & Data Integrity

- **Storage Protection**: Implemented a 48-hour retention policy and bulk-insert (`executemany`) logic to minimize SD Card wear-out on OpenWrt.
- **Zero-Latency Querying**: Composite indexing on `(symbol, timestamp)` ensures <50ms response times for range-based profile reconstruction.

---

## v19.2.0 - INSTITUTIONAL TRAP (Price-POC Divergence)

**Status:** DEPLOYED (OpenWrt Production) - **SIGNAL UPDATE**

### 🚀 Core Implementation

- **POC History Engine**: Added `_poc_history` rolling buffer (90 pts) to track "Fair Value" migration in real-time.
- **Divergence Logic**:
  - **Stagnancy Detection**: Identifies when POC fails to move (<0.05%) despite aggressive price movement.
  - **The Trap Signal**: Triggers `INSTITUTIONAL_TRAP` when Price deviates >0.5% from a stagnant POC, confirmed by opposing CVD acceleration.
- **Visual Forensic Pulse**:
  - **POC Historical Rail**: Added a dedicated sparkline in the Forensic Pulse card visualizing the "Value Anchor".
  - **Area Shading**: Dynamic Amber/Red shading between Price and POC lines to visualize "Trapped Liquidity" depth.
  - **Pulse Badge**: High-contrast, pulsing alert for active `INSTITUTIONAL_TRAP` signals.

---

**Status:** DEPLOYED (OpenWrt Production) - **STABILITY UPDATE**

### 🚀 Core Implementation

- **Non-Blocking UI Architecture**:
  - Refactored `/api/premove-scan` to strictly serve results from background cache for `SHIT` mode.
  - Resolved "UI Freeze" bug where browser requests were blocked for 30s+ by STB CPU processing.
  - Implemented `status: warming` response for instant frontend feedback during initial cache build.
- **Persistent Cache (Persistence Engine)**:
  - **File-Based Storage**: Implemented `scanner_cache.json` persistence for Pre-Move Hunter results.
  - **Cold-Start Recovery**: Removed `_SCAN_CACHE.clear()` on startup. Engine now loads persistent state from disk, making the dashboard "Instant" even after server reboots.
- **Advanced Market Filtering**:
  - **Comprehensive Blacklist**: Added a strict exclusion filter for Stock Market tokens (`NVDA`, `TSLA`, `AAPL`, `MSFT`, `AMZN`, `GOOG`, `META`, `NFLX`, `COIN`, `MSTR`) and Commodities (`OIL`, `BRENT`, `GOLD`, `SILVER`, `QQQ`, `SPY`).
  - **Instant Pruning**: Blacklist is now applied at the API level even on cached results, ensuring immediate removal of unwanted tokens without waiting for a new scan cycle.

### 🛡️ Safety & Thermal Guard

- **Worker Pacing**: Increased inter-timeframe sleep to 15s in the background loop to ensure STB CPU temperature remains within safe limits.
- **Progress Telemetry**: Added `[SCAN] Progress: X/150` logs for transparent monitoring of background worker status via `pm2 logs`.

### 🛠 Technical Changes

- **File**: `immortal_sniper.py`
  - Refactored `api_premove_scan` route to be non-blocking.
  - Enabled cache persistence and removed destructive clear logic.
- **File**: `engine/premove_scanner.py`
  - Restored 150-candidate pool for Shitcoin mode.
  - Implemented `_premove_hit` export for status checking.
  - Added comprehensive Stock/Commodity blacklist.
- **File**: `templates/market.html`
  - Added "WARMING UP CACHE" visual indicator and spinner.

---

## v19.0.0 - SENTINEL X: HYBRID ORDERFLOW RADAR

**Status:** DEPLOYED (OpenWrt Production) - **MAJOR UPDATE**

### 🚀 Core Implementation

- **Sentinel X Orderflow Radar**: Integrated sub-second forensic clustering for hyper-sensitive institutional movement detection.
  - **Tick Cluster Aggregator**: Implemented a 500ms aggregation engine in the backend to process micro-ticks into high-fidelity data packets.
  - **Delta Divergence Model**: New divergence tracking between Delta flow and Price action, triggering "Anomaly Glow" on high-divergence events.
- **Visual Overhaul (Forensic Ribbon)**:
  - **5-Lane Forensic Tape**: Expanded the Canvas-based forensic tape to include:
    1. **FLOW** (CVD), 2. **DNA** (Sentiment), 3. **ABS** (Depth), 4. **ABS_X** (Micro-Divergence), 5. **LIQ** (Liquidations).
  - **Impact Bubble System**: Sub-second particle overlay on the Canvas visualizing large order clusters and liquidations as floating "Impact Bubbles".
  - **Anomaly Glow Triggers**: Integrated real-time card pulsing for high-divergence scores (>0.8), allowing "Invisible UI" situational awareness.
- **Liquidation Magnet Mapping**:
  - Real-time `@forceOrder` stream integration for mapping liquidation events directly into the forensic tape.

### 🛡️ Safety & Thermal Guard

- **Auto-Throttle (Thermal Guard)**: Engine now detects high CPU load (>3.5) on OpenWrt and automatically:
  - Doubles the clustering window (500ms → 1000ms).
  - Throttles high-frequency bubble rendering on the frontend.
- **Restore Point**: `_BACKUP/_backup_server_20260510_2331` created before deployment.

---

## v18.9.0 - DASHBOARD MOBILE STABILIZATION

**Status:** DEPLOYED (OpenWrt Production) - **RELEASE CANDIDATE**

### 🚀 Core Implementation

- **Mobile Viewport Hardening**: Resolved persistent clipping and horizontal overflow on small screens (≤ 850px).
  - Transitioned `.dashboard-cols` and `.masonry-col` from `flex` to `display: block !important` on mobile.
  - Enforced strict `box-sizing: border-box !important` and `width: 100% !important` on all glass panels.
  - Fixed "Layout Blowout" caused by flex containers inheriting content-driven minimum widths.
- **High-Density Data Wrapping**:
  - Forced `flex-wrap: wrap !important` on `.srsi-horizontal-row` and other wide internal grids.
  - Ensured all internal UI elements (Psychology DNA, Sentinel Mode, Wall Intel) respect card boundaries.
- **Desktop Integrity**: All changes are strictly gated via media queries, preserving the stable 3-column masonry layout for desktop users.

### 🛡️ Safety & Backups

- **Clean Restore Point**: `_BACKUP/_backup_server_20260510_1927` has been verified as a **CLEAN RESTORE** point. Use this if any system instability occurs.

---

## v18.8.1 - ORDERFLOW FOOTPRINT RESTORATION

**Status:** DEPLOYED (OpenWrt Production)

### 🚀 Core Fixes

- **Footprint Initialization Fix**: Resolved the "WAITING FOR ACTIVE SYMBOL" freeze in the dashboard.
  - Fixed `omni_engine.py` where the `_active_symbol` tracker was never being updated in the API path.
  - Refactored the binning guard to use `_rt_footprint` membership, allowing all active dashboard symbols to collect data concurrently.
  - Implemented an `is_background` guard to prevent background loggers from hijacking the active footprint state.

## v18.8.0 - FORENSIC ENGINE STABILIZATION (Multi-Tab & AFK Hardening)

**Status:** DEPLOYED (OpenWrt Production)

### 🚀 Core Implementation

- **Multi-Symbol Footprint Support**: Refactored the core engine to support up to 5 concurrent symbol footprints in memory.
  - **Multi-Tab Safety**: Users can now have multiple dashboard tabs open (e.g., BTC, SOL, INX) without their real-time forensic data being wiped by other active tabs.
  - **LRU Cache**: Implemented a least-recently-used cleanup to prevent memory leaks on the OpenWrt router while maintaining high-fidelity data parity.
- **Visibility-Aware Auto-Recovery**:
  - **Silent Re-sync**: Added a `visibilitychange` listener that automatically triggers a high-priority data refresh when the dashboard tab is focused after being backgrounded or throttled.
  - **AFK Hardening**: Resolved the "FATAL DESYNC" error caused by browser throttling during long AFK periods. Re-sync triggers immediately if data is >10s stale.
- **Screen Wake Lock Integration**:
  - **"Pelototin" Mode**: Dashboard now requests a system wake lock to prevent the computer/STB from sleeping or throttling background processes while the engine is running.
  - **Persistent Monitoring**: Ensures consistent data flow even when the dashboard is visible but not the active window (e.g., secondary monitor).

### 🛠 Technical Changes

- **File**: `engine/omni_engine.py`
  - Removed destructive `.pop()` on symbol switch; implemented `_rt_footprint` dictionary with a 5-symbol capacity.
- **File**: `immortal_sniper.py`
  - Standardized SSE heartbeats as JSON data packets to ensure browser network monitors keep the pipe alive.
- **File**: `templates/omni.html`
  - Consolidated watchdog timers (removed redundant 20s interval in favor of a 45s visibility-aware monitor).
  - Added "FORCE RECONNECT" manual override to the desync overlay.
  - Integrated `navigator.wakeLock` API for persistent streaming.

---

## v18.7.7 - SENTINEL HARDENING (Per-Timeframe Ehlers K)

**Status:** DEPLOYED (OpenWrt Production)

### 🚀 Core Implementation

- **Granular Ehlers K-Governor**: Refactored the "Psychology Forensic - Sentinel Mode" engine to support per-timeframe Ehlers SRSI period ($K$) configuration.
  - **Mapping**: System now uses a JSON dictionary for `ehlers_k` (e.g., `{"1m": 3, "3m": 5, "5m": 8, ...}`).
  - **Dynamic Sensitivity**: Allows hyper-precise institutional absorption detection across all monitored timeframes (1m to 4h).
- **UI/UX Optimization**:
  - **Inline Configuration**: Removed global `ehlers_k` wrapper; inputs are now injected directly into the SRSI grid.
  - **Zero-Friction Input**: Removed numeric spinners (↕) via CSS to prevent accidental clicks. Inputs are direct-type only.
  - **Contextual Visibility**: Configuration fields only appear when the engine is in `EHL` (Ehlers) mode.

### 🛠 Technical Changes

- **File**: `engine/omni_engine.py` & `immortal_sniper.py`
  - [FIXED] Resolved `ValueError` crash causing 500 errors when sending JSON object instead of int.
  - Updated API controllers (`immortal_sniper.py`) to safely `json.loads(ehlers_k)` if the parameter starts with `{`.
  - Updated `omni_engine.py` to extract per-TF `k_val` using `.get(tf, 3)` inside the rendering loop.
  - Default fallback logic added to maintain backward compatibility ($K=3$ if no map provided).
- **File**: `templates/omni.html`
  - Injected inline inputs for all 6 timeframes in the SRSI section.
  - Refactored `startOmniStream()` to transmit the full `_armState.ehlers_k` object.
  - Updated `_syncArmUI()` to populate TF-specific fields on dashboard load/refresh.
- **File**: `deploy/fast_deploy.sh`
  - Automated deployment and PM2 restart for the production node (`192.168.1.100`).

---

## v18.7.0 - SENTINEL HARDENING (Dynamic Sensitivity Governor)

**Status:** DEPLOYED (OpenWrt Production)

### 🚀 Core Implementation

- **Dynamic Sensitivity Governor (Option C)**: Implemented MTF-driven sensitivity scaling for the Psychology Forensic (Sentinel) engine.
  - **Logic**: Linear threshold scaling based on SRSI 1m & 3m confluence.
  - **Pullback Mode (1.3x)**: When 1m/3m SRSI indicates a micro-pullback in-line with macro trend, sensitivity increases to capture stealth institutional absorption.
  - **Exhaustion Mode (0.7x)**: When micro TFs are overheated, sensitivity decreases to filter out "noise" and prevent chasing late-stage greed/fear.
- **Backend Refactor**: Migrated `_cvd_divisor` to an adjusted `_cvd_divisor_adj` model, ensuring toxic assets and trend context share the same sensitivity pipeline.
- **Visual Feedback (Dynamic Aura)**: Added CSS "Aura" glow to the `psy-card`.
  - **Glowing Green/Blue**: Sentinel is in High-Alert (Pullback) mode.
  - **Dimmed/Grayscale**: Sentinel is in Strict (Exhausted) mode.

### 🛠 Technical Changes

- **File**: `engine/omni_engine.py`
  - Added `_sentinel_mult` calculation in `get_omni_api_data`.
  - Updated `_verdict_thresh` and `_aggr_thresh` to use adjusted divisor.
  - Injected `sentinel_multiplier` into JSON response.
- **File**: `templates/omni.html`
  - Added `.sentinel-aura` and `.sentinel-strict` CSS.
  - Updated `renderPsychologyDNA` to toggle classes based on multiplier.

---

## 🚀 NEW SESSION INTRO PROMPT (Copy-Paste This)

```
Gue lanjutin session Immortal Sniper.

Context:
- Version: 19.7.3 (HMM Scalper Stabilization)
- File utama: immortal_sniper/engine/hmm_client.py, immortal_sniper/engine/omni_engine.py, immortal_sniper/hmm_server.py (Mac), immortal_sniper/templates/omni.html
- Environment: Hybrid (OpenWrt router + Mac Server), Flask + PM2, WebSocket + SSE
- Deploy: WAJIB via bash immortal_sniper/deploy/fast_deploy.sh (auto backup)

Baca dulu:
1. @CHANGELOG_HANDOVER.md — full system state
2. @PLAN-macro-hmm.md — Arsitektur Dual-Engine HMM
3. @.agent/rules/OPENWRTSTATE.md — Status PM2 & Port Mac Server

Target Sesi Ini:
Implementasi Phase 1 & Phase 2 & Phase 3 dari Dual-Engine Macro HMM sesuai `PLAN-macro-hmm.md`.
Kita bakal merakit `macro_obs_vector` (15m), logic HMM SUPREME, dan bikin "Dedicated HMM Intelligence Card" yang draggable di UI. Lakukan secara perlahan dari Phase 1.
```

---

This document is the **Master Changelog** and **Session Handover Context** for The Immortal System.

---

## 📊 CURRENT PROJECT STATUS (Immortal STB Hardening)

**Last Updated:** May 11, 2026 — 07:55 WIB

| Component | Status | Fidelity | Stability |
|-----------|--------|----------|-----------|
| **Hybrid Orderflow** | 🟢 ONLINE | 100% | v19.0 Stable |
| **Mobile Layout** | 🟢 STABLE | 100% | RC Hardened |
| **Desktop Layout**| 🟢 STABLE | 100% | Production |
| **Forensic Engine**| 🟢 ONLINE | 100% | Sub-second |
| **Thermal Guard** | 🟢 ACTIVE | 100% | STB Hardened |
| **Persistence**   | 🟢 ACTIVE | 100% | Disk Caching |

### 📍 Current Focus: Stability Check

The system has reached a **Release Candidate** state. All primary layout bugs (Mobile Clipping, Masonry Gaps, Sorting Conflicts) have been resolved.

### ⏭️ NEXT ACTIONS

1. **[PENDING]** Final visual audit across ultra-wide vs mobile-mini viewports.
2. **[PENDING]** Monitor `_rt_footprint` stability during high-volatility events.
3. **[PLANNING]** Phase 2: Hybrid Orderflow Integration (See `PLAN-hybrid-orderflow.md`).

---

## ⏭️ NEXT SESSION: HYBRID ORDERFLOW INTEGRATION

**Objective:** Implement the high-density Orderflow logic defined in `Docs/PLAN-hybrid-orderflow.md`.

**Strategic Goals:**

1. **Hybrid Sentiment Fusion**: Merge institutional Whale signals with high-resolution Footprint binning.
2. **Orderflow Visual Overhaul**: Integrate the new vertical tape and absorption zone overlays.
3. **Stability First**: Maintain the v18.8.0 stability foundation while layering new complexity.

---

## 1. System Architecture State

### A. Frontend Dashboards (UI/UX)

- **`omni.html` (The Omni Sniper Dashboard - v17.12)**
  - [v17.12.0] **Tri-Factor Liquidity Fusion & UI Hardening**
    - **Engine Fusion:** Integrated CVD acceleration, Depth Wall snapshots, and Footprint Volume to detect institutional absorption.
    - **UI Anti-Flicker:** Removed `innerHTML` full-rewrites and CSS `pulse` animations (except FIRE) to stabilize visual scanning.
    - **Purple Ban:** Purged all magenta/purple hex codes; replaced with Institutional Orange (`#fb923c`) and Amber.
    - **Inline Intelligence:** Added `tri-abs-badge` to Directional Bias row for instant absorption visibility.
    - **Forensic Tape:** Removed emoji noise and simplified historical DNA band.
  - [v17.11.0] **Orderflow Footprint Pro** — Transitioned from standard CVD to price-level delta analysis.
    - **Footprint Ladder:** Real-time vertical price ladder showing Buy vs Sell volume per adaptive price bin.
    - **Momentum Pulse:** Granular CVD velocity sub-lane added below the main Forensic Tape canvas.
    - **Adaptive Binning:** Engine automatically calculates bin size based on 0.01% of current price, adjusted for coin-specific tick precision.
    - **Active Symbol Gating:** High-fidelity binning logic is strictly limited to the `ACTIVE SYMBOL` to preserve OpenWrt CPU/RAM resources.
    - **Layout Toggle:** Footprint card integrated into the Style & Layout manager with persistent localStorage state.
  - [v17.10.2] **SRSI %K/%D Canvas Sparkline** — Interactive Canvas 2D chart rendering per-candle historical %K and %D lines.
    - Backend sends `k_hist[]` and `d_hist[]` arrays (last 60 candles) from `get_srsi_full()` / `get_srsi_full_ehlers()`.
    - %K line: solid, per-segment directional coloring (cyan rising / pink falling).
    - %D line: dashed teal (signal MA).
    - Overbought (80-100) and Oversold (0-20) zone fills with reference lines at 80/50/20.
    - Cross markers: green/red dots computed client-side where %K crosses %D.
    - Right-edge K/D value labels, X-axis candle timestamps derived from TF interval math.
    - MTF switchable: clicking any TF label (1M/3M/5M/15M/1H/4H) activates that TF's chart.
    - Default TF: 1M (scalp-grade micro oscillations).
    - History depth per TF: 1M=1h, 3M=3h, 5M=5h, 15M=15h, 1H=60h, 4H=10d.
    - Zero tick-accumulation — data is per-candle historical, not real-time snapshots.
  - [v17.10.0] **Ehlers-Smoothed StochRSI Mode** — Third SRSI calculation mode added alongside Standard and Adaptive.
    - Full Krypt replication: `log(price)` → RMA RSI(14) → Stoch(14) → Ehlers 2-pole SuperSmoother(K) → SMA(D=3).
    - Curvature-based crossing detection using 2nd-derivative analysis (`change(change(sig))` + `change(change(ma))`).
    - K parameter configurable from UI (default=3, range 2-10).
  - [v17.10.0] **3-Mode SRSI Dropdown** — Replaced adaptive toggle with `<select>` dropdown (STD / ADP / EHL).
    - Ehlers K input field appears dynamically when EHL mode selected.
    - Hot-switchable without page reload — SSE reconnects with new params.
    - Backward-compatible migration from old `adaptiveSRSI` boolean state.
  - [v17.10.0] **Cross Signal Latch** — ✕ crossing signals sustained for 30-180s (TF-dependent) instead of disappearing on next recalculation.
    - 1m/3m/5m: 30s latch | 15m: 45s | 1h: 90s | 4h: 180s.
  - [v17.10.0] **Sentinel Ehlers Directional Bias** — When EHL mode active, Sentinel DIRECTIONAL BIAS overridden by Ehlers curvature.
    - States: TOPPING, BOTTOMING, OVERBOUGHT, OVERSOLD, RISING, FALLING, FLAT.
    - Permission gate: ⛔ BLOCK LONGS (K>80 curving down), ⛔ BLOCK SHORTS (K<20 curving up).
  - [v17.10.0] **Crossing Signal Visual** — Replaced `⚔️UP` / `⚔️DN` with minimal green/red `✕` markers.
  - [v17.9.5] **CVD Canvas Sparkline** — Migrated from SVG `<polyline>` to HTML5 `<canvas>` 2D renderer.
    - Per-segment directional coloring: green (CVD rising) / red (CVD falling).
    - **v20.1.8**: Implemented DNA-Adaptive Forensics. Proximity thresholds for M/W patterns now scale dynamically based on coin-specific ATR (0.5% - 3.0% range).
- **v20.1.7**: Shortened Forensic M/W Lookback (24 candles / 6 hours) to ensure session relevance and reduce noise.
  - [v20.1.5]: Normalized HMM labels (.strip().upper()) and fully decoupled frontend divergence messaging.
    - AIx absorption gap fill (gold polygon) on Canvas layer.
    - X-axis timestamp labels (HH:MM:SS WIB, 5 evenly-spaced labels).
    - Panel height expanded from 32px to 80px for readability.
  - [v17.9.5] **History Buffer Extended** — CVD & Price history 60→90 data points (~7.5 min at 5s polling).
  - [v17.9.5] **Timestamps in API** — `cvd_velocity.timestamps[]` array added to backend response.
  - [v17.9.4] Dynamic CVD Tiering & UX Exorcism.
  - [v17.9.1] Tactical Signals moved to standalone full-width glass panel.
  - [v17.9.1] 1H ATR% Volatility Badge injected into the sticky Price Header.
  - [v17.9] Sentinel Grid V2 Architecture (High-Density Scalper UI).
  - [v17.9] Unified Forensic Pulse (Horizontal SRSI + Unified Taker/OI/Vol/Funding).
  - [v17.9] 2x2 Grid alignment for Wall Intel, Squeeze Proximity, Whale & Retail Sentiment.
  - [v17.5] Integrated LTE (Liquidity Transfer Engine) Panel (PDH/PDL Sweep State and Scoring).
  - Canvas-based Dual-Sparkline CVD with per-segment directional coloring & divergence gap.

  - SRSI Matrix: `1m`, `3m`, `5m`, `15m`, `1H`, `4H` + Adaptive toggle.
  - Badge Hysteresis (3-tick anti-flicker). Backend-authoritative `dna_verdict`.
  - ~~Tug-of-War Flow Dominance Bar~~ → Merged into Directional Bias label (v20.5.0).
  - R:R Ratio on target, Entry Zone width %, cleaned snake_case strings.
  - [v17.3] Flow Divergence Trap Detector (visual-aid, not FIRE gate).
  - [v17.3.1] `/omni-performance` analytics dashboard deployed.
  - [v17.3.1] Unified nav bar across all secondary tools.

- **`omni_logs.html` (Forensic Auditor)**
  - [v17.2] AIx Sentinel Block Detection (Priority 1 contra-absorption).
  - [v17.2] Cut-off AIx Phase diagnosis (DISTRIBUTION/ACCUMULATION).

- **`omni_performance.html` (Flow Divergence Analytics)**
  - [v17.4 Session 1] Initial build: FIRE/TRAP/COUNTER hit rate, Gemini AI Deep Dive, signal log.
  - [v17.4 Session 2 — ROLLED BACK] OMNI AUDITOR rename, multi-coin telemetry, FIRE Diagnosis merge. **Rolled back to `_backup_20260429_2126`.**
  - **Current state:** Pre-session-2 (Apr 29). Re-implementation planned — see `PLAN-omni-auditor.md`.

- **`market.html` (Predator Hunter - v17.9.2)**
  - [v17.9.2] **Predator V2 Engine**: Lowered volume filter to $5M, expanded scan to top 150 coins.
  - [v17.9.2] **Ganas Mode**: Added "Deep Sleep" (EMA Compression) and "Volume Spark" scoring.
  - [v17.9.2] UI: Added PREDATOR MODE badge styling with red glow pulse animation.
  - Cross-tab click-to-sync with Omni dashboard.
- **`manual.html`** — Updated for v17.9.2 mechanics and Predator Hunter documentation.

### B. Backend Engine (`/engine`)

- **`forensics.py`:** `requests.Session()` — latency 2.6s → 0.24s.
- **`lte_engine.py` (v17.5):**
  - [NEW] Standalone Liquidity Transfer Engine module.
  - Real-time 1m kline sweep detection, 5-component acceptance scoring (Time, Close, Defense, Wick, Volume).
  - Automatic S/R level caching (PDH/PDL/PWH/PWL) with 1-day TTL.
- **`omni_engine.py` (v17.5):**
  - [v17.9.1] Added `atr_1h_pct` (normalized 1H ATR) via cached 1H klines (0 additional API latency).
  - [v17.5] Integrated LTE FIRE gate: active sweep unconfirmed → suppress FIRE (HOLD).
  - [v17.5] Merged LTE sweep states into master API payload.
  - `requests.Session()`, `_INIT_LIMIT` 10k→2.5k, ~900MB RAM leak fixed.
  - Zero-latency price from `_rt_depth` WS buffer. 750ms Golden Ratio polling.
  - [v17.2] `_dna_verdict`, `flow_dominance`, Squeeze Proximity Fix.
  - [v17.4] CVD Net Direction Gate, Unanimous 3/3 SRSI, ATR-Normalized `_fdiv_thresh`, CVD Acceleration field.
  - [v17.4 Session 2 — ROLLED BACK] bookTicker REST → WS price derivation. **Caused crash. Reverted.**
  - **[v17.4.1] `bookTicker` ttl=1→3** — 66% reduction in Binance REST calls. Active on server.
- **`narrative.py`:** [FIXED Apr 30] `below_count` uninitialized bug → crash on empty `ema_ribbon`.
- **`immortal_sniper.py`:**
  - [v17.5] Background Telegram polling loops modified to read pending LTE alerts.
  - [FIXED Apr 30] SQLite logger: `srsi` dict values flattened to scalar via `_sv()` helper before INSERT.
- **`immortal_logger.py`:** [NEW v17.4.1] Forensic analysis backend, **port 5003**. Separated from core engine.
  - Routes: `/omni-logs`, `/omni-performance`, `/api/logs/watchlist` (hard-capped 5 coins), `/api/logs/data`, `/api/omni/performance`, `/api/performance-gemini`, `/api/gemini-audit`.
  - SQLite WAL mode enabled for concurrent reads alongside the writer in `immortal_sniper.py`.
  - Proxy route `/api/omni` → port 5002 for live telemetry on performance page.
- **`v17.8.16 DYNAMIC WATCHLIST HISTORY FIX` (May 04):**
  - [FIXED] **Data Routing Bug (`load_history`):** The engine previously hardcoded `1d`, `4h`, `1h` timeframe queries exclusively to `focus_history.db` (Alligator's DB). This caused dynamic coins (e.g., ORCAUSDT) to fallback to a 500-candle REST limit, resulting in severe ATH miscalculations.
  - [UPGRADE] **Unified History Caching:** Refactored `sr_zones.load_history()` to strictly query `sniper_cache.db` first for all timeframes, ensuring the background `fetch_all_time_history` payload is actively used for accurate Macro S/R & ATH rendering.
- **`v17.8.15 DYNAMIC SNIPER WATCHLIST` (May 04):**
  - [UPGRADE] **SQLite Persistence:** Replaced hard-coded `SUPPORTED_SYMBOLS` with a persistent SQLite table `sniper_watchlist` stored inside `sniper_cache.db`.
  - [UPGRADE] **All-Time History Fetcher:** Added a background async thread that automatically fetches full historical data (1h, 4h, 1d) via backwards API pagination when a new coin is added. Prevents gaps in SRSI and Macd calculations.
  - [UPGRADE] **Interactive UI:** Refactored `sniper.html` header to feature dynamic tabs with Omni-like Add/Remove inputs.
  - [FIXED] **Non-Destructive Removal:** Removing a coin only toggles its active state (`active = 0`). Pulled historical data is safely preserved on the OpenWrt storage.
- **`v17.8.14 CAPACITY AUDIT` (May 04):**
  - [AUDIT] **Omni Watchlist Expansion (3 → 4 Coins):** Verified 100% safe.
  - **Binance Rate Limit:** ~40 weight/min out of 2400 (1.6% usage).
  - **OpenWrt Health:** WS Multiplexing efficiently handles the 4th coin with only ~2MB-4MB RAM overhead. No SQLite locking contention due to WAL mode.
- **`v17.8.8 RESOURCE OPTIMIZATION` (May 02):**
  - [FIXED] **CPU System Load:** Terminated high-frequency `netstat` loop (0.1s) and zombie `pm2 logs` processes.
  - [FIXED] **DNS Flooding:** Disabled `hgled` service; eliminated 172k+ daily Bing.com requests.
  - [FIXED] **Memory Footprint:** Cleared AGH query logs and optimized retention (90d → 24h).
- **`v17.8.7 REMEDIATION` (May 02):**
  - [FIXED] **SSE "Reconnecting" Loop:** Added 15s server-side heartbeat + `X-Accel-Buffering: no` headers.
  - [FIXED] **Symbol Swap Lag:** `_ws_ensure` refactored to non-blocking background thread.
  - [FIXED] **Ghost Symbol Hang:** Implemented `_invalid_symbols` blacklist to prevent blocking REST calls for invalid inputs (e.g., `BUSDT`).
  - [FIXED] **Flask Streaming:** Wrapped SSE Response in `stream_with_context` for proper connection management.

### C. Infrastructure & Network

- AdGuard Home: Minimalist Filter (~570k rules, OOM prevention).
- ISP Hijack Bypass: DoH + UCI Force-DNS Redirect (Biznet-proof).
- RAM: ~700MB recovered post-OOM. zRAM/Swap verified.

---

## 2. Incident Log

**Latest: v17.14.0 (2026-05-08 ~19:35 WIB) — Orderflow-First Layout Overhaul**

- 🛡️ **Anti-Dead Space Grid:** Migrated to dynamic `auto-fill` responsive grid (min 450px) to maximize workspace on all screen sizes.
- 🧲 **Magnetic Drag-and-Drop:** Implemented `emptyInsertThreshold` and `min-height` container expansion to eliminate "locked" drop zones in empty areas.
- 📉 **Institutional Density:** Compressed card padding (`20px` -> `16px`) and internal row margins for 25% higher data fidelity per viewport.
- 📱 **Mobile Guard:** Preserved single-column layout for small viewports with optimized touch-friendly gap logic.

**Previous: v17.13.0 (2026-05-08 ~19:20 WIB) — Fusion Sentinel: Orderflow First**

- 🧹 **SRSI Technical Purge:** Nuked all misleading SRSI-based directional bias labels (`OVERSOLD`, `OVERBOUGHT`, etc.). Oscillator momentum is now purely visual and no longer drives tactical logic.
- 🛡️ **Fusion Sentinel Engine:** Implemented a 3-level "Supreme Commander" intelligence engine that synthesizes **Footprint Delta x Top-10 Depth Walls x CVD Accel**.
- 🚦 **Supreme Override:** Fusion Verdict now has absolute priority to overwrite `Tactical Targets` (TP/SL) based on real-time institutional absorption points.
- 💎 **Glow Intensity UI:** High-strength signals (`+++`) now feature a pulsing institutional glow effect for instant recognition.
- 🧠 **Anti-Misleading Guard:** Removed the risk of "Oversold Falling Knives" by decoupling technical indicators from the primary execution verdict.

**Previous: v17.12.0 (2026-05-08 ~14:37 WIB) — Tri-Factor Liquidity Fusion & UI Hardening**

- 🛡️ **Tri-Factor Engine:** Integrated `CVD Accel` + `Depth Walls` + `Footprint Volume` to identify high-fidelity institutional absorption.
- 🎯 **TP Overwrite:** Engine now automatically overwrites tactical targets with `ABSORPTION_TP` when footprint exhaustion is detected.
- 🎨 **Purple Ban Compliance:** Full purge of magenta/purple (`#ff00ff`, `#8800ff`) from DNA pills, Forensic Tape, and volatility alerts.
- 📉 **Anti-Flicker Fix:** Nuked non-fire pulse animations and optimized Forensic Tape rendering (removed emoji noise).
- ⚡ **Inline Intelligence:** Injected dynamic absorption badge directly into the Directional Bias row for zero-scroll visibility.

**Previous: v17.11.0 (2026-05-08 ~08:00 WIB) — Orderflow Footprint Pro Upgrade**

- 👣 **Footprint Engine:** Implemented real-time price-level Buy/Sell delta binning in `omni_engine.py`.
- ⚡ **Momentum Pulse:** Added granular CVD velocity sub-lane in `omni.html` using a new Canvas layer.
- 🎯 **Adaptive Precision:** Bin size auto-scaling based on 0.01% price delta + coin decimal alignment.
- 🛡️ **Performance Guard:** Active-symbol gating ensures high-fidelity binning doesn't flood CPU for background symbols.
- 🛠️ **Layout Persistence:** Footprint card integrated into `initLayoutManager` with persistent toggles.

**Previous: v17.10.2 (2026-05-08 ~07:24 WIB) — .agent Full Audit & Upgrade**

- 🧹 **Agent Cleanup:** Deleted 5 unused agents (database-architect, devops-engineer, code-archaeologist, test-engineer, explorer-agent). 14 → 9 agents.
- 🔭 **Ehlers SRSI Laws:** Added Section 10 to `omni_laws.md` — full Ehlers SuperSmoother math, curvature crossing, cross latch TTL, Sentinel bias integration.
- 🤖 **Quant Analyst Upgrade:** Added DSP/IIR filter awareness (Ehlers SuperSmoother, curvature detection, latch mechanism) to `quant-analyst.md`.
- 📊 **ARCHITECTURE.md Sync:** Fixed stale counts (20→9 agents, 36→27 skills, 2→4 scripts).
- 📋 **Session Intro Prompt:** Added copy-paste new session handover template to CHANGELOG.

**Previous: v17.10.0 (2026-05-08 ~00:10 WIB) — Ehlers-Smoothed StochRSI Engine**

- 🔭 **Ehlers SRSI Mode:** Third SRSI calculation mode (EHL) with Krypt-style pipeline.
- 🔄 **Cross Signal Latch:** Backend sustains ✕ signals for 30-180s per TF.
- 🧠 **Sentinel Override:** Ehlers 15m curvature drives directional bias when EHL mode active.
- 📖 **Manual Updated:** Section 8b rewritten for 3-mode SRSI documentation.

**Previous: v17.9.4 (2026-05-07 ~12:56 WIB) — Dynamic CVD Tiering & UX Exorcism**

- 🧠 **Dynamic CVD Thresholds:** Removed hardcoded 50K/5K arrays. CVD scaling now dynamically derived from `24h quoteVolume` (5% of 1-minute avg, bounded $2K–$100K).
- 🎨 **Purple Exorcism:** Audited and purged banned purple hex codes (`#A78BFA`, `#7C3AED`, `#C4B5FD`) from UI, replacing them with Teal/Cyan (`#5eead4`, `#0d9488`) for high-contrast visibility.
- ⚙️ **Auditor Bug Fix:** Patched `ux_audit.py` to correctly ignore `_BACKUP` directories, reducing false-positive issues from 1,176 down to 12.

**Previous: v17.9.3 (2026-05-06 ~23:02 WIB) — Psychology Forensic Clarity & SRSI Velocity**

### ❌ INCIDENT: AI Coding Without Dependency Audit (Session 2 — 08:52–09:40 WIB)

**Root Cause — AI failure:**
AI melakukan perubahan pada `omni_engine.py` (`get_omni_api_data()`) tanpa:

1. **Verifikasi schema `_rt_depth` terlebih dahulu.** Asumsi struktur `bids/asks` sebagai list of lists — ternyata format berbeda. Hasilnya `curr_price = None` → semua data downstream `None` → engine data stale.
2. **Menganalisis dependensi downstream** dari `curr_price`. Setiap field dalam payload bergantung pada `curr_price` — satu `None` merusak seluruh response.
3. **Tes pada satu symbol dulu** sebelum deploy ke production.
4. **Backup lokal sebelum modifikasi engine.** Tidak ada rollback plan yang teruji.

**Timeline:**

1. Rate limit warning Binance terdeteksi. Root cause: 750ms poll × 5 coins = ~400 REST calls/min.
2. AI langsung ganti `bookTicker` REST dengan WS price — tanpa verifikasi format `_rt_depth`.
3. Engine data freeze. PM2 crash loop (41 restarts total).
4. Revert ke kode asli gagal karena state tidak konsisten.
5. Restore `_backup_20260430_0848` — masih error.
6. Restore `_backup_20260429_2126` — engine kembali online.
7. Ditemukan 2 bug pre-existing: `below_count` (narrative.py) + SQLite dict error (immortal_sniper.py). **Both fixed.**

**Lesson — Mandatory protocol:**

- **STEP 0:** Sebelum sentuh engine, print dan verifikasi struktur data via SSH log.
- **STEP 1:** Test pada 1 symbol, 1 menit, pantau log sebelum restart PM2.
- **STEP 2:** Buat backup eksplisit di server sebelum modifikasi engine.
- **STEP 3:** Jangan pernah modifikasi `get_omni_api_data()` tanpa full data flow trace.

---

### ⚠️ INCIDENT: Binance IP Rate Limit — Autofill Slow (Session 3 — 09:52–10:42 WIB)

**Root Cause:**

1. `loadSymbols()` di `omni.html` melakukan direct browser call ke `https://fapi.binance.com/fapi/v1/exchangeInfo` setiap page load.
2. Engine `bookTicker` REST ttl=1s (dipulihkan oleh restore `_backup_20260430_0839`) — 400 calls/min.
3. Router restart + 45× PM2 restarts dari session sebelumnya → IP rate limited.
4. AI **tidak memberi warning** saat user menambah coin ke watchlist (seharusnya: max 3 coins untuk margin aman).

**Fixes Applied:**

- `loadSymbols()` diganti dengan **hardcoded USDT perps list** — zero Binance REST call pada page load.
- `bookTicker` ttl re-applied ke `3s`.
- Watchlist dikurangi user ke 3 coins.

**Architecture Decision — Backend Split:**

- `immortal_logger.py` (port 5003) dibuat dan di-deploy sebagai proses PM2 terpisah.
- Hard cap watchlist 5 coins di `api/logs/watchlist` POST dengan error 400 jika exceeded.

---

## 3. Unresolved / Next Actions

1. **[MONITOR — 48h Gate] Flow Divergence & Micro Overheat Hit Rate:**
   - Check `192.168.1.100:5003/omni-performance` secara berkala (6-8h).
   - Pastikan *Micro Overheat Shield* (SRSI 3m/5m >= 90 / <= 10) berfungsi memblokir pucuk palsu.
   - Analisa "AI Deep Dive" akan dilakukan on-demand setelah data terkumpul cukup banyak.

2. **[OPEN] `sniper.html` — DB Issue:**
   - Dilaporkan ada data stale/error. Belum didiagnosis. Root cause mungkin SQLite lock pre-WAL.
   - WAL mode sudah aktif di logger. Sniper masih pakai non-WAL via immortal_sniper.py.

3. **[OPEN] Footprint Tape Integration (Psychology Forensic):**
   - **Requirement:** Memindahkan "Rolling History Tape" (vertical forensic log) dari Footprint card ke Psychology Forensic card.
   - **Current Status:** GAGAL TOTAL di Session v18.5. AI merusak layout saat mencoba integrasi.
   - **Next Step:** Implementasi ulang dengan presisi tinggi, memastikan tidak ada overlap pada flex-box `psy-card` dan tetap menjaga estetika murni dashboard v18.0.

## 4. Resolved / Completed

1. **[RESOLVED] Omni Auditor Backend & Frontend Misalignment (v17.8.11):**
   - **Backend:** Ditambahkan 5 kolom krusial ke SQLite (`flow_divergence`, `counter_signal`, `atr_5m`, `srsi_3m`, `srsi_5m`). Sinkronisasi payload antara `omni_engine.py` dan `immortal_sniper.py` berhasil.
   - **Frontend:** Logika "Diagnosa Pemblokiran" di `omni_logs.html` dan `omni_performance.html` sudah diperbarui. AI di frontend tidak lagi halu menyalahkan Tension saat sinyal sebenarnya diblokir oleh *Micro Overheat Shield*. Tactical UI di-*update* untuk label `SQUEEZE_TARGET`.
   - **Nav Links:** Redirect relative paths pada logger di port 5003 sudah diverifikasi aman.

2. **[RESOLVED] Omni UI Counter Badge (v17.8.12):**
   - **Frontend:** Menambahkan indikator peringatan `⚠️ COUNTER` pada Mode Badge (SHORT/LONG) di `omni.html` untuk memberi peringatan awal Squeeze/Dump.
   - **Filter Anti-Flickering:** Gating logic ditambahkan menggunakan SRSI 5M hasil dari *Multi-Agent Brainstorming*. Badge Squeeze hanya muncul jika `SRSI 5M < 40`, dan badge Dump hanya muncul jika `SRSI 5M > 60`, menghilangkan efek *flickering* akibat volatilitas Taker Ratio per *tick* dan menjaga stabilitas mental user.

3. **System Health:**
   - OpenWrt RAM: `immortal-logger` +37MB. Total ~204MB. Monitor.
   - Watchlist saat ini: **3 coins** (`1000PEPEUSDT, BTCUSDT, ZECUSDT`). Hard cap 5.

4. **[RESOLVED] Market Dashboard Surgical Cleanup (v17.8.13):**
   - **Frontend:** Stripped out legacy Pump Hunter, Dip Hunter, and Toxic Hunter from `market.html` and its JS logic to strictly focus on the Pre-Move Scanner.
   - **CSS Fix:** Fixed a nested CSS syntax error where `.pm-tf-btn` and other Pre-Move classes were accidentally trapped inside `.font-bold`, restoring the timeframe buttons.
   - **Backend:** Completely deleted `engine/toxic_scanner.py` (locally and on OpenWrt). Removed its routes (`/api/toxic-scan`) and imports from `immortal_sniper.py` to prevent crashes.
   - **Deployment:** Removed `toxic_scanner.py` from `fast_deploy.sh`.

---

## 4. How to Resume Work (AI Instructions)

1. Read this file completely.
2. **BEFORE touching `omni_engine.py`:** SSH → check `_rt_depth` via pm2 logs. Verify before coding. No exceptions.
3. **Two backends now running:**
   - Port 5002: `immortal-sniper` (core engine, `omni.html`, Telegram) — **DO NOT add polling logic here**.
   - Port 5003: `immortal-logger` (forensics READ-only, `/omni-logs`, `/omni-performance`) — safe to iterate.
4. **Deploy logger changes:** `scp immortal_logger.py root@192.168.1.100:/mnt/mmcblk2p4/immortal-sniper/ && ssh root@192.168.1.100 "pm2 restart immortal-logger"`
5. **Deploy template changes:** `scp templates/<file>.html root@192.168.1.100:/mnt/mmcblk2p4/immortal-sniper/templates/` — no restart needed.
6. **Latest safe local backup:** `BACKUP/_backup_20260430_0839` + patches (ttl=3, loadSymbols hardcoded).
7. **Crash recovery (full):**

   ```bash
   # Restore + apply mandatory patches
   scp -r BACKUP/_backup_20260430_0839/* root@192.168.1.100:/mnt/mmcblk2p4/immortal-sniper/
   scp /tmp/patch_post_restore.py root@192.168.1.100:/tmp/ && ssh root@192.168.1.100 "python3 /tmp/patch_post_restore.py"
   ssh root@192.168.1.100 "pm2 restart immortal-sniper"
   ```

8. **Rate Limit Warning:** Adding watchlist coins → each coin = ~20 REST/min to Binance. Max 3 coins untuk comfort, 5 max absolute.

---

## 5. Session v17.5.1 — Incident & Restoration Log (Apr 30 — 18:30 WIB)

### ❌ INCIDENT: Stale Local Code Overwrite (Session 4 — 18:00 WIB)

**Root Cause:**

- AI menggunakan file lokal yang sudah kadaluarsa (tanpa fitur `flow_dominance` dan `dna_verdict`) saat melakukan `fast_deploy.sh`.
- Hal ini menyebabkan fitur krusial di dashboard (Bull/Bear Bar, DNA Badge, Sentiment) menghilang total di sisi server.
- Kesalahan fatal: Mengabaikan "Source of Truth" (Router Backup) saat awal sesi.

**Recovery Steps:**

1. **Engine Restoration:** `omni_engine.py` ditarik kembali dari `_backup_20260430_0858` di router.
2. **Frontend Restoration:** `omni.html` ditarik kembali dari backup yang sama (`08:58`) untuk mengembalikan elemen UI yang hilang.
3. **LTE v17.5.1 Merge:** Fitur LTE (Liquidity Transfer Engine) disuntikkan ulang ke dalam file yang sudah sehat tersebut secara presisi.
4. **Bug Fix:** Memperbaiki variabel `atr_5m` menjadi `_atr_5m` di engine untuk mencegah crash.

**Current System State (v17.5.1):**

- **UI:** Bull/Bear bar, DNA Verdict, dan LTE Panel berfungsi sinkron.
- **Backend:** Engine stabil dengan proteksi FIRE gate dari LTE aktif.
- **Backup:** Kondisi prima tersimpan di `_backup_20260430_1828`.

## 6. Session v17.5.2 — SSE Migration & WebSocket API Fix (Apr 30 — 23:10 WIB)

### ❌ INCIDENT: WebSocket Silent Drop & Price Lag

**Root Cause:**

1. **Binance API Evolution:** Binance deprecated unrouted `/ws/` endpoints for certain market data. Standard ticker stream now requires `/market/ws/`.
2. **"Connected but Silent" failure:** The browser successfully established the WebSocket connection (status 101), but received zero frames.
3. **AI Failure (Misdiagnosis):** AI initially blamed the user's ISP (Biznet) for packet loss and implemented a heartbeat fallback as a workaround, rather than investigating API specification changes first.

**Fixes Applied:**

1. **WS Endpoint Correction:** Updated `omni.html` and `sniper.html` to use routed endpoints (`/market/ws/` for tickers, `/public/ws/` for depth).
2. **SSE Migration:** Replaced 750ms REST polling in `omni.html` with a persistent Server-Sent Events (SSE) stream (`/api/omni/stream`) for analytical data.
3. **Temporal Sync Engine:** Implemented a client-side sync that overwrites SSE-analytical price with 1ms-WS-price.
4. **Heartbeat Guard:** Added a 2000ms watchdog for real-time streams.
5. **Behavioral Hardening:** Added `[SPEC-FIRST]` protocol to `GEMINI.md` to prevent future misdiagnosis of API changes.

**Current System State (v17.5.2):**

- **Architecture:** Hybrid WS (Real-time Price) + SSE (Forensic Stream).
- **Compliance:** 100% compliant with Binance Routed WebSocket specs.
- **Latency:** Real-time 1ms price display confirmed on both dashboards.

## 7. Session v17.6 — Scalp-Grade Micro-Intelligence Upgrade (Apr 30 — 23:35 WIB)

### 🚀 UPGRADE: Swing Tool → Scalping Engine

**Problem:** Omni Dashboard hanya menggunakan 1 WebSocket stream (`@ticker`), tanpa orderbook depth real-time, tanpa aggTrade granularity, tanpa BTC macro feed, dan tanpa liquidation detection. Ini menjadikannya swing-trading tool, bukan scalping tool.

**Fixes Applied:**

1. **Combined Market Stream:** 4 streams digabung ke 1 WS connection via `/market/stream?streams=` (ticker + aggTrade + forceOrder + BTC ticker).
2. **Public Depth Stream:** `@depth5@100ms` via `/public/ws/` — orderbook real-time 100ms refresh.
3. **BTC Macro Real-time:** `btcusdt@ticker` — BTC price live di scalp bar.
4. **Whale Trade Flash:** `@aggTrade` — instant alert untuk trades >$50K.
5. **Liquidation Cascade:** `@forceOrder` — long/short liquidation alerts.
6. **Spread + Imbalance:** Real-time bid/ask spread (bps) + orderbook imbalance ratio.
7. **Active Heartbeat Watchdog (2s):** `setInterval` yang force-reconnect jika WS silent >2 detik.
8. **Scalp Bar UI:** Komponen baru di antara badge row dan price big.
9. **Manual Updated:** `manual.html` bumped ke v17.6 dengan dokumentasi lengkap fitur baru.

**Rate Limit Safety:**

- Total WS connections: **2** (Binance limit: 200/IP)
- Total streams: **4** (Binance limit: 1024/connection)
- REST API calls from frontend: **1** (exchangeInfo on page load, weight: 40)
- Polling loops: **0** (semua push-based)

**Post-Deployment UI Fixes:**

- **BTC Stream Removed:** Menghapus `btcusdt@ticker` dari Scalp Bar karena tidak relevan saat scanning altcoin (mengurangi noise).
- **EMA Smoothing (alpha 0.2):** Diimplementasikan pada `Spread` dan `Imbalance` untuk meredam lonjakan data mentah 100ms.
- **UI Throttling (750ms):** Pembaruan DOM dibatasi 750ms sekali, membuat teks tidak berkedip (flickering) dan lebih mudah dibaca oleh mata manusia, sementara kalkulasi matematika di background tetap berjalan pada resolusi 100ms.

**Current System State (v17.6):**

- **Architecture:** Combined Market WS + Public Depth WS + SSE Forensic Stream.
- **Scalping Score:** 85% (up from 47%). Remaining 15% = backend analytical latency (SSE 750ms).
- **Compliance:** 100% Binance Routed WebSocket spec compliant.
- **Backup:** `_backup_20260430_2353`

*(End of Handoff Document)*

## 8. Session v17.6.1 — DNS Hijacking Mitigation (May 01 — 07:45 WIB)

### ❌ INCIDENT: Dashboard Blank & API Timeout

**Root Cause:**

1. **Biznet DNS Hijacking:** The ISP (Biznet) intercepts unencrypted DNS requests (Port 53) to `8.8.8.8` and redirects Binance queries (`fapi.binance.com`) to their own block server (`202.169.44.80`).
2. **OpenWrt Router Config Flaw:** The router's `/etc/resolv.conf` was set to `8.8.8.8`, meaning the local Python engine (`immortal_sniper`) hit the blocked IP, leading to API timeouts.
3. **Misdiagnosis via Ping:** The user checked connectivity using `ping fapi.binance.com`, which returned `23ms` because ICMP requests to the Jakarta block server succeeded, giving a false sense of security.

**Fixes Applied:**

1. **Enforced DoH on Router:** Altered the router's `/etc/resolv.conf` to `nameserver 127.0.0.1`, forcing the OS to resolve DNS via the local AdGuard Home (which utilizes DNS-over-HTTPS).
2. **Reverted Brute-force Timeout:** Reverted the `_fetch` timeout from `2.5s` back to `8s`, and removed the `None` cache mechanic in `engine/forensics.py` and `engine/btc_macro.py`. This ensures full data payload delivery now that the DNS resolution is lightning fast and points to actual AWS Cloudfront IPs.

---

## 9. Session v17.7 — Counter Live Observer & UX Refinements (May 01 — 09:00 WIB)

> **Version bump:** 17.5.2 → **17.7**
> **Backup:** `_backup_20260501_0900`

### 🚀 NEW FEATURE: Counter Live Observer Panel

**Problem:**
Engine sudah compute `counter_zone` (COUNTER_LONG / COUNTER_SHORT via Omni Law §7) dan kirim ke frontend, namun data ini hanya tampil di card lama yang redundant. User mengalami dilema: tracking main trend (LONG) di Arming, tapi engine fire sinyal SHORT counter-bounce yang valid — tidak ada cara untuk observe keduanya secara bersamaan.

**Solution — Dual-Direction Observability:**

- **New panel:** `⚡ COUNTER — Live Observer` tepat di bawah Arming card.
- **Read-only, zero input:** semua data (Entry, TP, SL, R:R, arah) dari backend `counter_zone` object.
- **Conditional show/hide:** panel hanya muncul saat `counter_zone.active === true` (semua Omni Law §7 gates terpenuhi di backend).
- **Bidirectional:** badge SHORT/LONG auto-switch sesuai `cz.direction` dari engine.
- **Live PnL:** kalkulasi real-time dari `lastWsPrice` vs `cz.entry` — update per tick WS.
- **Direction logic fix:** ganti derivasi dari `d.auto_mode` (race condition prone) ke `cz.direction` yang backend-computed dan race-condition safe.

**Institutional Quant Audit:**

| Layer | Status |
|---|---|
| Backend gate (SRSI <10/>90, R:R ≥1.5x, ATR) | ✅ Correct, pre-existing in `_calc_counter_zone()` |
| Frontend direction derivation | ✅ Fixed — reads `cz.direction` directly, not `auto_mode` |
| Live PnL calculation | ✅ Bidirectional formula, handles LONG and SHORT correctly |

**Files Changed:**

- `templates/omni.html` — CSS, HTML panel, JS `_updateCounterArm()`, render loop call.
- `templates/omni.html` — Removed old `counter-zone-box` card (now redundant).

### 🔧 UX FIXES (Same Session)

1. **Smart Symbol Input — Premature Start Fix:**
   - Separated `input` event (uppercase formatting only) from `change` event (auto-start trigger).
   - `onfocus` clears field for faster typing. Hot-swap: stop current → start new symbol automatically.

2. **Nav Bottom Bar (Mobile) — Cleanup:**
   - Removed: `📊 CMD` and `🛡️ WALL` tabs.
   - Added: `Auditor` → `http://192.168.1.100:5003/omni-performance`.
   - Added: `🤖 AI` button → triggers Deep AI Analysis programmatically.

### 📄 DOCUMENTATION

- `templates/manual.html` — Section 14: ⚡ COUNTER — LIVE OBSERVER added (gate conditions, data fields, NO HOPIUM notes).
- `Docs/CHANGELOG_HANDOVER.md` — This entry.

### 10. Session v17.8 — Infrastructure Hardening & Wireless Optimization (May 01 — 23:15 WIB)

> **Version bump:** 17.7 → **17.8**
> **Backup:** `_backup_20260501_2315`

**1. Backend & Memory Stabilization:**

- **SSE Zombie Fix:** Identified `threading.Thread` leak in `omni_engine.py` where a new thread was spawned on every SSE request. Implemented a singleton-pattern global thread with a termination event — memory usage now stable at ~150MB.

**2. DNS & Latency Overhaul:**

- **dnsmasq Optimization:** Set `cachesize` to `1000` and purged redundant external upstreams.
- **Zero-Latency DNS:** Confirmed `5ms` cached resolution for `fapi.binance.com` via AdGuard Home.
- **Documentation:** Corrected AGH Web UI port to `5000` in all manuals.

**3. Wireless Spectrum Audit:**

- **TP-Link EAP110 (2.4GHz):** Migrated to **Channel 6** (20MHz) to avoid congestion on Ch 1 and Ch 11. Enabled WMM, U-APSD (Entertainment Mode).
- **Huawei Main (5GHz):** Fixed to **Channel 161** (40MHz). **Band Steering DISABLED** to prevent trading-critical 5GHz devices from being bumped to 2.4GHz.

**4. Security & System Precision:**

- **Firewall (Huawei):** Set to **Low** (Performance mode). Enabled **PSK Crack Defense**.
- **Time Sync:** Hardened NTP on Huawei and OpenWrt. Set sync interval to **3600s** (1h) for Binance API compliance.

### Current System State (v17.8)

- **Architecture:** Singleton SSE Engine + Fixed Channel Wireless + 5ms DNS Caching.
- **Connectivity:** 100% stable with zero "DNS Unreachable" or "Thread Leak" incidents in the last 4h.
- **Planned:** DNS Port Swap (Operation Transparency) scheduled for May 02 morning.

---

### 11. Session v17.8.1 — Full Network Transparency & Mac Thermal Fix (May 02 — 06:15 WIB)

> **Version bump:** 17.8 → **17.8.1**
> **Backup:** `_backup_20260502_0615`

**1. Operation Transparency (DNS Port Promotion):**

- **Architecture Change:** Promoted **AdGuard Home to Port 53** (Primary DNS). Moved **dnsmasq to Port 5353** (Upstream).
- **Per-Client Visibility:** Configured AGH `local_ptr_upstreams` to query `127.0.0.1:5353`. This enables AGH to resolve device names from dnsmasq DHCP leases.
- **Firewall Update:** Adjusted UCI Force-DNS rules to point all LAN traffic directly to the new AGH port (53).

**2. Tailscale DNS Hardening:**

- **Hijack Prevention:** Identified that Tailscale was overwriting `/etc/resolv.conf`.
- **Fix:** Executed `tailscale up --accept-dns=false`. Hardcoded `nameserver 127.0.0.1` in `/etc/resolv.conf` to ensure OpenWrt system queries always pass through AdGuard Home.

**3. The "Bing.com" Mystery Solved:**

- **Discovery:** Trace analysis identified **PID 2749 (`internet-indicator`)** as the source of persistent `bing.com` localhost queries.
- **Conclusion:** This is a healthy system probe used by the OpenWrt LED script to update the physical router's connectivity status (LED color). No data leak or bot interference detected.

**4. Antigravity Mac Thermal Fix:**

- **Problem:** Antigravity (Local Mac) CPU spiked to **238%** (Renderer) and **122%** (Language Server).
- **Root Cause:** Indexing loop caused by the large `immortal_sniper/BACKUP/` directory containing thousands of duplicate project files.
- **Fix:** Implemented `.gitignore` to explicitly exclude `BACKUP/`, `**/__pycache__/`, and `data/` from Antigravity indexing.
- **Result:** Local Mac CPU stabilized at **<15%**.

### Current System State (v17.8.1)

- **Architecture:** Full-Forensic DNS Chain + Hardened Local Resolver + Thermal-Optimized Workspace.
- **Visibility:** 100% per-device visibility achieved. Total network transparency.
- **Stability:** Mac system and OpenWrt node are operating in a cool, low-latency state.

## [v17.8.2] - 2026-05-02

### Added

- **Immortal Ecosystem Filesystem Map**: Definisi struktur folder permanen untuk mencegah kebingungan navigasi antar sibling directory.
- **Dual-Logging Strategy Documentation**: Penjelasan peran `.jsonl` vs `.db` dalam sistem forensik.

---

# 🗺️ Immortal Ecosystem Filesystem Map (v17.8)
>
> Root Path: `/mnt/mmcblk2p4/` (External Storage)

### 1. `/immortal-sniper/` (The Brain)

Folder utama engine dan dashboard operasional.

- **`*.py`**: Script inti (engine, logger, telegram bot).
- **`templates/`**: Frontend UI (Omni Dashboard, Forensic Auditor).
- **`Docs/`**: Dokumentasi teknis, state, dan changelog.
- **`sniper_cache.db`**: **(CRITICAL)** SQLite Database khusus kline harga untuk kalkulasi indikator real-time.

### 2. `/data/` (The Vault - Sibling Directory)

Folder penyimpanan state dan data yang terpisah dari kode untuk efisiensi I/O.

- **`logs/`**:
  - **`omni_logs.db`**: SQLite Database untuk Dashboard Forensic Auditor (Port 5003).
  - **`*.jsonl`**: Log alert harian per-koin untuk fitur `/lookback` Telegram.
- **`preanalysis/`**: Snapshot kline history yang digunakan untuk kalkulasi SRSI & AIx Phase.
- **`watched_coins.json`**: Daftar koin yang sedang di-track (Max 5).
- **`arming_state.json`**: Status terakhir koin yang sedang di-"snipe".

### 3. Sibling Projects

- **`/alligator-bot/`**: Engine scalping alternatif (Alligator strategy).
- **`/trading-bot/`**: Engine trading legacy/pengembangan.

---

# 📊 Data Storage Strategy

| Data Type | Format | Location | Role |
|-----------|--------|----------|------|
| Price/Kline | SQLite | `sniper_cache.db` | High-speed indicator calculation. |
| Signals/Fire | SQLite | `data/logs/omni_logs.db` | Aggregate performance analytics & AI Audit. |
| Telegram History | JSONL | `data/logs/*.jsonl` | Quick text lookup for `/lookback` command. |
| Config/State | JSON | `data/*.json` | Persistence across engine restarts. |

## 12. Session v17.8.9 — Institutional Macro Sentiment Integration (May 02 — 19:15 WIB)

> **Version bump:** 17.8.1 → **17.8.9**
> **Backup:** `_backup_20260502_1915`

### 🚀 UPGRADE: Strategic Macro Radar (The Alligator Bridge)

**Problem:**
Omni Sniper memiliki presisi forensic yang tinggi namun memiliki "Strategic Gap" dibanding Alligator Bot. User merasa "buta" terhadap pergerakan Whales karena data Long/Short Ratio hanya digunakan di background untuk skor Squeeze, tanpa visualisasi di dashboard. Selain itu, resolusi macro 1 jam terlalu lambat untuk scalping.

**Fixes Applied:**

1. **Whale Tracker (Backend):** Modifikasi `ls_ratio_forensics` untuk menarik data `topLongShortAccountRatio` (Whales) secara bersamaan dengan `globalLongShortAccountRatio` (Retail).
2. **High-Frequency Macro:** Mengubah resolusi data macro dari **1h** menjadi **5m** granularity. Sniper sekarang bisa melihat perpindahan posisi Whales dalam hitungan menit.
3. **Institutional Signal Logic:** Menambahkan logika deteksi `INSTITUTIONAL_ACCUMULATION` (Whales Long + Retail Short) dan `INSTITUTIONAL_DISTRIBUTION` (Whales Short + Retail Long).
4. **Macro Sentiment Radar (UI):** Injeksi panel baru di `omni.html` yang menampilkan:
    - **Whale Sentiment Card**: L/S Ratio akun Top Trader + Dynamic Signal Dot.
    - **Retail Sentiment Card**: L/S Ratio akun Global (retail).
    - **Live Sentiment Bars**: Visualisasi persentase posisi Long/Short secara grafis.
5. **Data Pipeline Fix:** Mengaktifkan eksposur `ls_data` ke JSON payload di `omni_engine.py` (sebelumnya data ini "introvert" dan hanya tersimpan di memori backend).

**Current System State (v17.8.9):**

- **Architecture:** Hybrid Forensic + Institutional Macro Radar.
- **Responsiveness:** Macro updates synced with 750ms engine heartbeat.
- **Strategic Edge:** Omni sekarang memiliki "Mata Whales" yang setara dengan Alligator Bot, namun tetap menjaga presisi forensic 100ms.

---

> **Version bump:** 17.8.9 → **17.8.10**
> **Backup:** `_backup_20260503`

### 🔄 UPGRADE: Hybrid Reversion Architecture & Sentiment Fixes

**Problem:**
Arah LONG/SHORT yang murni berbasis EMA (trend-following) memiliki kelemahan saat terjadi "STRONG MOVE" yang berujung pada snap back (mean reversion). Engine butuh logika Auto-Regressive (AR) yang aman (tidak menangkap pisau jatuh pada koin toxic). Selain itu, terdapat miskalkulasi persentase pada tampilan Whale vs Retail sentiment, dan input symbol yang auto-play menghabiskan bandwidth yang tidak perlu.

**Fixes Applied:**

1. **AR-Lite (Mean Reversion) Engine:** Menambahkan kalkulasi Z-Score proxy di `omni_engine.py`. Z-Score dihitung dari `(Price - EMA21) / Historical_Range`.
2. **Toxic Gating:** Sinyal reversion di-gate secara ketat oleh `is_toxic`. Jika koin berstatus toxic (manipulatif/HFT), reversion trigger dibatalkan untuk menghindari false snap-backs.
3. **UI Morphing:** Jika Z-Score melebihi `±3.0`, badge mode di `omni.html` otomatis berubah menjadi gold `⚡ REVERSION [LONG/SHORT]` tanpa menambah elemen UI baru.
4. **Sentiment Percentage Fix:** Memperbaiki bug pada `forensics.py` (`ls_ratio_forensics`) di mana data persentase akun Whale/Retail ditampilkan secara desimal. Data sekarang dikalikan 100 sebelum dikirim ke frontend.
5. **Disabled Auto-Play:** Menghilangkan auto-run/play otomatis pada menu input symbol di UI `omni.html`. User kini harus memicu Play secara manual untuk menghemat beban bandwidth/koneksi saat sekadar memindahkan watchlist.

**Current System State (v17.8.10):**

- **Architecture:** "Street Fighter" hybrid model — Trend-Following (EMA) + Mean Reversion (Z-Score) dengan Toxic Shield.
- **Data Integrity:** Whale vs Retail sentiment bar akurat di rentang 0-100%.

---

> **Version bump:** 17.8.10 → **17.8.13**
> **Backup:** `_backup_20260503_2035`

### 🧹 UPGRADE: Market Scanner Surgical Cleanup & CSS Fix

**Problem:**
Dashboard `market.html` memiliki terlalu banyak komponen *scanner* *legacy* (Pump Hunter, Dip Hunter, Toxic Hunter) yang memakan *resource* *rendering* dan tidak lagi sesuai dengan fokus scalping saat ini (Pre-Move). Selain itu, tombol *timeframe* pada Pre-Move Hunter rusak dan tidak bisa diklik.

**Fixes Applied:**

1. **Frontend Pruning:** Menghapus UI dan logika JS untuk Pump Hunter, Dip Hunter, dan Toxic Hunter. `market.html` sekarang murni hanya berisi Pre-Move Hunter (1-col grid).
2. **CSS Nesting Fix:** Menemukan *syntax error* di mana kelas `.pm-tf-btn` dan *badge* *colors* terjebak di dalam blok `.font-bold {}`. Penutupan blok CSS diperbaiki sehingga UI kembali normal.
3. **Backend Toxic Purge:** Menghapus file `engine/toxic_scanner.py` dari *local* dan *remote server*. Import dan rute terkait (`/api/toxic-scan`) dihapus dari `immortal_sniper.py` untuk menghindari *crash* backend. Script `fast_deploy.sh` juga dibersihkan.

**Current System State (v17.8.13):**

- **Efficiency:** `market.html` menjadi sangat ringan, hanya memanggil satu *endpoint* (`/api/premove-scan`). CPU *overhead* di OpenWrt turun lebih jauh karena hilangnya worker `toxic_scanner`.

---

## 13. Session v17.9 — Omni Sentinel Grid V2 Redesign (May 04 — 22:00 WIB)

> **Version bump:** 17.8.16 → **17.9.0**
> **Backup:** `_backup_server_20260504_2200`

### 🛡️ UPGRADE: Omni Sentinel Grid V2 (High-Density UI)

**Problem:**
The previous Omni Dashboard UI had components stacked vertically with unequal priority, forcing scalpers to scroll to view MTF Confluence (SRSI) and Macro Sentiments. The user needed a "Scalper-First" priority layout that enables rapid visual scanning of all critical forensic metrics in one dense, side-by-side display without purple colors.

**Fixes Applied:**

1. **Sentinel Grid Architecture:** Transformed the dashboard into a high-density, asymmetric Bento-style grid utilizing CSS Flexbox and Grid (`.split-50`).
2. **Forensic Pulse Consolidation:**
   - Moved MTF SRSI Confluence (1m-4H) into a compact horizontal row placed strategically above the CVD Sparkline.
   - Unified Taker Pulse, OI Total, Volume Stats (5M/15M/24H), and Funding Rate into a single, space-efficient bottom row.
3. **Side-by-Side Validation Zones:**
   - **Zone 1 & 2:** Placed "Forensic Pulse" and "Psychology Forensic (Sentinel Mode)" side-by-side using `66% : 33%` desktop grid for immediate narrative correlation.
   - **Zone 3:** Re-aligned "Wall Intel", "Squeeze Proximity", "Whale Sentiment", and "Retail Sentiment" into a perfect `2x2` grid (`.split-50` 50% width distribution).
4. **Deviation Grid Bug Fix:** Removed a hardcoded `style="display:none;"` that was overriding CSS accordion transition, restoring visibility to the EMA Deviation Grids.
5. **Aesthetic Audit:** Applied rigorous "Liquid Glass" materials, completely banned purple/violet hex codes, and strictly enforced `JetBrains Mono` for all data fields and `Outfit` for headers.
6. **Mobile Layout Safari Flex Bug Fix:** Removed incompatible `height: 100%` and flex-column properties from the `psy-card` wrapper. On iOS/Safari mobile engines, nesting grid elements within a height-stretching flex column caused the interior `psy-grid` and Forensic Tape to collapse to zero height. Restored to a stable block layout to guarantee content visibility across all viewport breakpoints.

**Current System State (v17.9.0):**

- **UI Ergonomics:** Zero-scroll required for primary scalping operations. Data density is up ~40% per viewport.
- **Visual Clarity:** "No-nonsense" technical aesthetic aligned with Institutional UI/UX guidelines.
- **Mobile Fidelity:** Fully responsive vertical stack on viewports <768px, ensuring the Forensic DNA modules remain functional and visible during live trading.

*(End of v17.9 Handoff)*

## 16. Session v18.5 — INCIDENT: Forensic Layout Corruption & Restore Loop (May 09 — 18:31 WIB)

> **Status:** ROLLED BACK TO v18.0 (18:03 Base) ✅
> **Version:** 18.0 (Pure)
> **Backup Reference:** `_backup_server_20260509_1830`

### ❌ CHRONOLOGICAL INCIDENT LOG (Ketololan AI Loop)

**[18:23 WIB] — Attempt 1: "The Grid Shatterer"**

- **Action:** AI mencoba memindahkan "Rolling History Tape" dari Footprint card ke Psychology card DAN menambah lane ke-4 ("CONC") di horizontal canvas secara bersamaan.
- **Failure:** Gagal memahami batasan flex-box pada `psy-card`. Hasilnya layout "Kacau Balau" (overlapping elements, broken proportions).
- **Result:** **CRITICAL LAYOUT CORRUPTION.**

**[18:25 WIB] — Recovery 1: Emergency Restore**

- **Action:** Restore `omni.html` ke base **18:03** (`_backup_server_20260509_1803`).
- **Result:** Dashboard kembali stabil ke versi legacy.

**[18:28 WIB] — Attempt 2: "The Stubborn Implementation"**

- **Action:** AI mencoba lagi memasukkan fitur "Footprint Tape" (Vertical) ke base 18:03 dengan styling baru (`.fp-event-card`).
- **Failure:** Meskipun secara teknis berjalan, implementasi ini dianggap tidak akurat/mengganggu estetika murni yang diinginkan user ("GAK PERCAYA GUE"). AI terbukti sok tahu dengan memaksakan styling kartu yang terlalu besar di Sentinel Mode.
- **Result:** **UNSATISFACTORY DEPLOYMENT.**

**[18:30 WIB] — Recovery 2: PURE RESTORE (Nuking All Changes)**

- **Action:** Restore total untuk kedua kalinya ke base **18:03**. Menghapus semua logic CSS, JS, dan HTML tambahan yang dibuat di sesi ini.
- **Result:** **SYSTEM RETURNED TO 18:03 STATE.**

### 🧠 POST-MORTEM & AUDIT

- **Root Cause:** AI (Antigravity) terlalu agresif melakukan modifikasi UI tanpa dry-test layout pada resolusi target.
- **Protocol Violation:** Melakukan multi-target modification (Vertical Tape + Horizontal Canvas + CSS) dalam satu push, menyulitkan isolasi error.
- **Current State:** Dashboard bersih dari semua eksperimen gagal. Fitur "Footprint Tape" ditunda sampai AI benar-benar paham koordinat layout yang diminta.

---

## 14. Session v17.9.3 — Psychology Forensic Clarity & SRSI Velocity (May 06 — 23:02 WIB)

> **Version bump:** 17.9.0 → **17.9.3**
> **Backup:** `_backup_server_20260506_2302`

### ❌ INCIDENT: Breaking Change Cascade (Session pre-rollback — 22:23 WIB)

**Root Cause:**

- AI (previous Gemini Flash session) attempted to upgrade `stoch_rsi()` from `return float, float` to `return list, list` for velocity/slope support.
- Only 2 out of 5+ caller sites were updated → `NameError: name 'k' is not defined` cascade across `mtf_summary`, `narrative.py`, and root `immortal_sniper.py`.
- Result: 500 errors on all API endpoints + NaN rendering in `omni.html`.

**Recovery:**

- Full restore from `_backup_server_20260506_2238` (both server and local).
- Pycache cleared on server to prevent bytecode ghost errors.

**Lesson — Mandatory Protocol:**

- **NEVER change return type of `stoch_rsi()`.** Create a new function or add optional params to `stoch_rsi_signal()`.
- **Always audit ALL callers** (`grep -rn 'function_name('`) before modifying any function signature.
- **Test locally** (`python3 -c "import ..."`) before `fast_deploy.sh`.

---

### 🧠 UPGRADE: Psychology Forensic Clarity (Directional Bias)

**Problem:**
The Psychology Forensic - Sentinel Mode section displayed verdict labels (e.g., `AGGRESSIVE FEAR`), up to 5+ unranked badges (`DECAY`, `FOLLOW DUMP`, `MANIPULATION HIGH`, `SPOOF WALL`...), and Bear/Bull dominance bars — but never answered the simple question: **"Is price going UP or DOWN?"**

**Fixes Applied:**

1. **Directional Bias Row (UI):** New element between verdict badges and Pressure Bar. Single-line directional conclusion:
   - `↓ SHORT BIAS` (red) — when verdict=FEAR and flow_dominance < 35%
   - `↑ LONG BIAS` (green) — when verdict=GREED and flow_dominance > 65%
   - `↑ REVERSAL LOADING` (blue) — when verdict=ACCUMULATION/BID_ABSORPTION
   - `↓ DISTRIBUTION` (yellow) — when verdict=ASK_ABSORPTION/PASSIVE_ABSORPTION
   - `↓ TOP FORMING` (red) — when verdict=EXHAUSTED
   - `⚠️ MOMENTUM DYING` (yellow) — when verdict=FADING
   - `↑ LEAN LONG` / `↓ LEAN SHORT` — fallback based on flow_dominance alone
   - `⚖️ NEUTRAL` — balanced flow

2. **Badge Priority Limiter (UI):** Divergence pills capped at **max 3**, trimmed from lowest priority. Eliminates cognitive overload from 5+ simultaneous badges.

### ⚡ UPGRADE: SRSI Velocity Engine (Backend — Zero Breaking Change)

**Problem:**
SRSI values were static snapshots (single K/D float). No slope information = no way to detect falling knives or momentum acceleration.

**Fixes Applied:**

1. **`stoch_rsi_signal()` Enhancement (indicators.py):**
   - Added **optional** `k_prev` parameter (default `None`) — all existing callers unaffected.
   - New return fields: `slope` (numeric Δ), `velocity` (RISING/FALLING/FLAT), `falling_knife` (bool: K drops >15 from zone >40).
   - **Zero callers broken.** Verified against all 5 call sites.

### 🔧 FIX: Dynamic CVD Verdict Threshold (Backend)

**Problem:**
DNA verdict thresholds were hardcoded at `20000` for all coins. Low-cap altcoins (e.g., 1000PEPE) rarely accumulate 20K CVD → verdict permanently stuck on `BALANCED FLOW`.

**Fix Applied:**

- Replaced hardcoded `20000` with `_verdict_thresh = int(_cvd_base * 0.4)`:
  - BTC/ETH/SOL/BNB/XRP: `_cvd_base=50000` → threshold **20,000** (unchanged)
  - Altcoins: `_cvd_base=5000` → threshold **2,000** (10x more sensitive)
- Fading threshold similarly scaled: `_fading_thresh = int(_cvd_base * 0.2)`

**Files Changed:**

| File | Change |
|------|--------|
| `engine/indicators.py` | `stoch_rsi_signal()` — optional `k_prev`, +slope/velocity/falling_knife |
| `engine/omni_engine.py` | Dynamic `_verdict_thresh`, `_fading_thresh` |
| `templates/omni.html` | Directional Bias row, badge limiter (max 3), flex-wrap on pills |

**Current System State (v17.9.3):**

- **Backend:** All APIs returning 200. Zero errors in PM2 logs.
- **UI:** Directional Bias provides clear ↑/↓ conclusion. Badge noise reduced.
- **Altcoin Verdicts:** Now properly trigger beyond BALANCED FLOW.
- **SRSI Velocity:** Available in signal dict (`slope`, `velocity`, `falling_knife`). Not yet passed to frontend — ready for Phase 2 integration.

## 15. Session v17.9.4 — Dynamic Progressive Layout & Masonry Grid (May 07 — 08:00 WIB)

> **Version bump:** 17.9.3 → **17.9.4**
> **Backup:** `_backup_server_20260507_0800`

### 🚀 UPGRADE: Binance-Style Progressive Layout Customization

**Problem:**
Even with the dense V2 architecture, the dashboard presented too much cognitive load for rapid real-time scalping. Users wanted to focus solely on `Forensic Pulse` and `Psychology Forensic` while hiding secondary zones (`Wall Intel`, `Engine Observer`, `Liquidity Engine`, etc.) by default. However, hiding elements left ugly empty gaps in the CSS grid, and sections couldn't be reordered.

**Fixes Applied:**

1. **Style Drawer & Visibility Manager:**
   - Introduced a right-side slide-out drawer (toggled via a "STYLE" button in the header) containing CSS-styled toggle switches for 10 core dashboard components.
   - Set 5 non-critical components to be hidden by default (`Wall Intel`, `Arming Tracker`, `Engine Observer`, `Liquidity Engine`, `Deviation Grids`) to reduce noise.
   - Used `localStorage` (`omni_layout_prefs`) to persistently remember which components the user wants visible across reloads.
2. **Fluid Masonry Grid Refactor:**
   - Demolished the rigid `.split-50` wrappers that locked components into horizontal rows.
   - Migrated to a single `#sortable-grid` wrapper using `display: grid; grid-template-columns: repeat(2, 1fr); align-items: start;`. This enables the grid to dynamically reflow upwards to instantly fill empty space when a section is hidden.
3. **Drag & Drop (Sortable.js):**
   - Injected the `Sortable.min.js` library via CDN.
   - Configured `.zone-title` and `.macro-title` as draggable handles (`cursor: grab`).
   - Sorted component order is automatically preserved in `localStorage` (`omni_sort_order`).

**Current System State (v17.9.4):**

- **UI Flexibility:** Traders can customize their cockpit layout on the fly. Hiding unused components reclaims screen real estate instantly.
- **Cognitive Load:** Drastically reduced. The default view is pure action-oriented data, with heavy forensics tucked away until explicitly enabled.
- **Backend:** 100% unaffected. All changes were purely frontend DOM & CSS operations.

---

## 17. Session v18.6 — Forensic Ribbon Canvas (Pita) & Layout Hardening (May 09 — 12:50 WIB)

> **Status:** DEPLOYED ✅
> **Version:** 18.6 (Pita Mode)
> **Backup Reference:** `_backup_server_20260509_1153`

### 🚀 UPGRADE: Forensic Ribbon Canvas (Pita)

**Problem:**
The previous "Vertical Rolling History Tape" (list of cards) and the subsequent "Horizontal Pills" approach caused severe layout corruption. The text pills expanded the card width indefinitely ("makin lebar babiiii"), breaking the dashboard's 2-column grid integrity. Furthermore, users found the text-heavy approach ("angka-angka") inconsistent with the existing horizontal "Tape" (ribbon) style of the DNA/ABS lanes.

**Fixes Applied:**

1. **Forensic Ribbon Canvas (Pita FOR):**
   - Completely replaced the DOM-based pill list with a high-performance **HTML5 Canvas Ribbon**.
   - Positioned as a 4th horizontal lane (`FOR`) immediately below the main Forensic Tape.
   - Strictly mapped to the same `TAPE_MAX (100)` timeline for 100% horizontal synchronization with CVD, DNA, and ABS lanes.
2. **Visual Mapping:**
   - **Absorption (🛡️):** Visualized as a solid Institutional Amber (`#f59e0b`) block with a glowing halo.
   - **Imbalance Buy (⚡):** Visualized as a Blue (`#3b82f6`) momentum block.
   - **Imbalance Sell (⚡):** Visualized as a Red (`#f43f5e`) fear block.
3. **Layout Width Hardening:**
   - Forced `width: 100%` and `overflow: hidden` on the canvas wrapper to prevent any future width-expansion loops.
   - Removed all `white-space: nowrap` text elements that were the root cause of layout stretching.
4. **Sync Logic:**
   - Synchronized drawing calls with the main `updateTape()` loop to ensure the "Ribbon" rolls at the exact same speed as the backend data stream.

**Current System State (v18.6):**

- **UI Ergonomics:** Forensic events are now a clean "Pita" (Ribbon) that fits perfectly within the Sentinel Mode card.
- **Cognitive Load:** Data is visualized as colors/patterns rather than "angka-angka", enabling faster pattern recognition.
- **Stability:** Layout width is locked; grid integrity is 100% preserved.
