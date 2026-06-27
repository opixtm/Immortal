# PLAN: Dynamic Stronghold Scalper (v21.5)

## 1. Context & Objectives
- **Current Flaw:** The Omni Engine relies on 15-minute EMA 8 vs 21 crossovers to determine LONG/SHORT modes, which introduces massive latency. The Tactical Targets are derived from 15m historical extensions, leading to dangerously wide Stop Losses (-4%+) that are suicidal for 20x leverage scalping.
- **Objective:** Rebuild the engine's core into a "Dynamic Stronghold" architecture. Remove all hardcoded EMA numbers. The engine will dynamically scan for the most respected EMA (from 8 to 610) on micro timeframes (1m, 3m, 5m) to act as a Dynamic S/R. SRSI and CVD (Order Flow) will validate entries.
- **Memory Check:** Fetching 1500 bars for 1m, 3m, and 5m is mandatory to calculate EMA 610 accurately on micro-charts. This consumes < 2MB of RAM, making it perfectly safe for OpenWrt deployment.

## 2. Phase 1: Micro-Timeframe Warming Up (Data Layer)
**Goal:** Ensure the engine has enough historical data on micro-charts to calculate macro EMAs without OOM issues.
- [ ] Modify `klines_mgr` to forcefully hydrate 1500 bars for `1m`, `3m`, and `5m` upon engine initialization.
- [ ] Ensure WebSocket stream correctly updates these 1500-bar arrays in real-time without memory leaks (FIFO queue).

## 3. Phase 2: Stronghold Scanner Refactor (Algorithm Layer)
**Goal:** Upgrade `compute_stronghold` to dynamically evaluate all Fibonacci EMAs on micro-charts.
- [ ] Inject Fibonacci Array: `[8, 13, 21, 34, 55, 89, 144, 233, 344, 610]`.
- [ ] Configure the scanner to run on `1m` and `3m` timeframes instead of just `15m` and `1H`.
- [ ] Output the absolute price of the best-performing EMA (highest bounce rate) as the `Dynamic Stronghold`.

## 4. Phase 3: Tactical Mode & Entry Validation (Logic Layer)
**Goal:** Override the `mode` detection in `omni_engine.py` using a new strict Hierarchy of Confluence.
- [ ] **Top Priority - Liquidity Sweep (Pure Price Action):** Integrate `lte_data` (Liquidity Transfer Engine). If a macro level is swept and rejected (e.g., `REJECT HIGH` at PDH), immediately lock `mode = SHORT` (Reversal). If `REJECT LOW` at PDL, lock `mode = LONG`. This overrides all EMAs as it's the purest institutional trap signal.
- [ ] **Second Priority - Proximity Trigger:** If no sweep is active, measure distance from `current_price` to `Dynamic Stronghold`. If within execution range (< 0.5%)...
- [ ] **SRSI Validator:** Check SRSI 5m/15m. If < 20 (Oversold), prepare LONG. If > 80 (Overbought), prepare SHORT.
- [ ] **Order Flow Veto (CVD):** If CVD velocity is highly aggressive against the entry thesis (e.g., massive red volume approaching support), INVALIDATE the entry to avoid knife-catching.

## 5. Phase 4: Risk Management Calibration (UI/Execution Layer)
**Goal:** Shrink the targets and stop losses to fit 20x leverage constraints dynamically.
- [ ] **Dynamic Stop Loss Ceiling (Fractal Downshifting):** Instead of a hard % cap, engine compares ATR_5m to ATR_1m. If volatility is extreme (toxic shitcoin), engine downshifts to compute SL using `Entry - (ATR_1m * 1.5)`. This tightens the risk dynamically based on micro-market structure without arbitrary cutoffs.
- [ ] **Take Profit:** Set base target to `Entry + (ATR_5m * 2.0)`, scaling dynamically to 3.0 if CVD momentum validates aggressive push.

## 6. Verification Checklist
- [ ] Memory Profiling: Verify Python RAM usage remains stable under 50MB.
- [ ] Log Audit: Ensure `mode` does not arbitrarily flip without SRSI validation.
- [ ] UI Sync: Dashboard Tactical panel must display the exact Stronghold EMA being targeted.
