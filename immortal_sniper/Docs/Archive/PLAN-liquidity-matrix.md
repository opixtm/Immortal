# Liquidity Matrix: Ghost Pivots & Forward Heatmap

## Goal
Replace the legacy Daily/Weekly sweep logic with a high-frequency, shitcoin-optimized Liquidity Matrix combining WebSocket-native "Ghost Pivots" (past micro-sweeps) and "Forward Heatmap" (current thickest orderbook walls).

## Tasks
### Phase 1: Data Extraction (The Matrix)
- [ ] Task 1: **Backend Memory Structures** -> In `omni_engine.py`, initialize `ghost_highs` and `ghost_lows` lists (max 5 items) to store local price peaks/valleys and their CVD state. -> Verify: Print statements show lists updating when price reverses > 1%.
- [ ] Task 2: **Ghost Pivot Detection Logic** -> In `omni_engine.py`, add logic to detect a 1% pullback from a local maximum to lock in a `Ghost High`, and vice versa for `Ghost Low`. -> Verify: `ghost_highs` array updates correctly during live price action.
- [ ] Task 3: **Forward Heatmap Extraction** -> In `omni_engine.py`, process the `depth` / `wall_intel` data to find the absolute thickest Ask Wall and Bid Wall within 5% of the current price. -> Verify: Engine logs show `Forward Ask Wall: $X.XX (Volume)`.

### Phase 2: Core Engine Integration (The Impact)
- [ ] Task 4: **Engine Observer (Counter-Trend) Synergy** -> Update `_calc_counter_zone` in `omni_engine.py`. If the historical `swing_low` is within 0.5% of the thickest Bid Wall or a fresh Ghost Low, flag it as `REINFORCED`. -> Verify: Observer payload shows `reinforced: true`.
- [ ] Task 5: **Tactical Targets (Trend) Capping** -> Update `_calc_tactical_zone`. If the ATR-based `target_price` overshoots a Ghost Pivot or Heatmap Wall, **truncate the target** down to the physical wall (Zero Hopium TP). -> Verify: Tactical Target ROE shrinks if blocked by a wall.
- [ ] Task 6: **Mean Reversion Gating** -> If the distance to the EMA Mean (e.g., EMA 34) is blocked by an opposing wall, flag the Mean Reversion state as `BLOCKED`. -> Verify: `is_blocked` boolean in logic state.

### Phase 3: Presentation
- [ ] Task 7: **WebSocket Payload Integration** -> Inject the Ghost Pivots, Heatmap, and interaction flags into the `state` dictionary sent to the frontend. -> Verify: Chrome DevTools shows `liquidity_matrix` object in WS messages.
- [ ] Task 8: **UI/UX Rendering** -> In `omni-render.js`, replace the legacy `PDL/PWL` panel with `LIQUIDITY MATRIX` and add visual warning icons (e.g., 🧱) to Tactical/Observer targets if they are reinforced/blocked. -> Verify: UI correctly displays the new dynamic levels.

## Done When
- [ ] Omni Engine tracks local micro-pivots dynamically without REST API calls.
- [ ] Tactical Targets automatically scale down their TP if a physical wall blocks the mathematical EMA target.
- [ ] Engine Observer validates its entry zone against the Forward Heatmap.
- [ ] CPU usage on OpenWrt remains stable during high volatility.
