# OMNI SNIPER - PREMOVE ENGINE PLAN (v21.1.8)
**Goal:** Implement Aggressive Manipulation/Volatility Tracking for Shitcoins

## 1. Architectural Decisions (Approved)
- **[P0] Density Bonus (Option A):** Inject Whale Footprint scoring. If `asset_class` is SHITCOIN or MID-CAP, `density > 300`, and `bb_w < 8` (tight squeeze), inject `score += 25` and flag `🐋 MM ACCUMULATION`.
- **[P0] Toxic Squeeze (Option A):** Detect manipulation traps. If `funding < -0.0075`, `asset_class` is SHITCOIN/MID-CAP, and EMA is BULLISH, override directional bias to `☢️ TOXIC SQUEEZE` with 90% confidence.
- **[P1] Telegram Gate (Option B):** Maintain current `min_vol=50_000_000` hard-gate for Telegram alerts without density restrictions, allowing all high-volume setups to pass through.

## 2. Infrastructure Answers
- **Timeframe:** The absolute golden standard for a 24/7 background scanner is **1H (1-Hour)**. It filters out the erratic noise of the 15m chart but catches the accumulation phase long before the 4H chart even registers it.
- **Rate Limit & CPU Safety:** Yes, scanning both MAJOR and SHITCOINs 24/7 is 100% safe. The `_execute_mtf_scan` implements a `time.sleep(0.05)` per coin, meaning a scan of 150 coins takes ~7.5 seconds and only consumes ~150 API weights (Binance limit is 2400/minute). The CPU (even on OpenWrt) will easily handle this sequential scanning without spiking.

## 3. Implementation Steps (Phase 2)
1. **Edit `premove_scanner.py`**:
   - Refine `score` calculation loop to inject the +25 Density bonus for SHITCOIN/MID-CAPs.
   - Refactor the directional bias calculation (`ema_dir`) to detect `funding < -0.0075` and apply the `☢️ TOXIC SQUEEZE` label.
2. **Review Telegram Worker (Optional)**:
   - Ensure `immortal_sniper.py`'s `_premove_alert_worker` correctly passes the updated labels.
3. **Update `CHANGELOG_HANDOVER.md`**:
   - Document v21.1.8.
