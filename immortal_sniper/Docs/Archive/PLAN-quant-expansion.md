# Quant Lab Expansion & Unification Plan

## Goal
Institutionalize the Immortal Sniper ecosystem by unifying mathematical indicators across all engines and integrating a Data Lake-powered hierarchical fallback matrix (Tier 1-3) to support a new advanced Quant Lab engine.

## Context & Open Decisions
Before we proceed to Phase 3 (The Engine), the USER must decide which deep analysis path to take based on the initial brainstorm:
*   **[Option A]** Max-Pain Profiler (Asset-specific manipulation limits based on historical squeeze deviations).
*   **[Option B]** Macro Volume Profile (Historical HVN/LVN vacuum mapping for absolute Ghost Pivots).
*   **[Option C]** Cross-Asset Correlation (Capital rotation lag-detection for Pre-Move).

## Tasks

### Phase 1: Architectural Unification (The Prerequisite)
*   [x] **Task 1: Eradicate Inline Math** → Remove `_ema`, `_stoch_rsi`, and `_bb_width` from `premove_scanner.py`.
    *   *Verify:* `grep_search` in `premove_scanner.py` returns 0 hits for these definitions.
*   [x] **Task 2: Centralize Ehlers SRSI** → Move the Ehlers-Smoothed SRSI logic from `omni_engine.py` (or implement it) inside `engine/indicators.py` as the absolute Single Source of Truth.
    *   *Verify:* Calling `stoch_rsi()` from `indicators.py` utilizes the Ehlers SuperSmoother pipeline.
*   [x] **Task 3: Refactor Scanners** → Point `premove_scanner.py` and `immortal_sniper.py` to exclusively use `engine/indicators.py` for all lagging indicators.
    *   *Verify:* Restart PM2; `premove_scanner` runs without throwing `NameError` for missing indicators and outputs unified values.

### Phase 2: Hierarchical Fallback Matrix (Graceful Degradation)
*   [x] **Task 4: Quant Lab Aggregation Job** → Add a background function in `quant_lab/app.py` that aggregates Data Lake metrics (mean/std dev) grouped by `asset_class` and exports to `dna_baseline_metrics.json`.
    *   *Verify:* `dna_baseline_metrics.json` is successfully generated with valid JSON containing MAJOR, MID-CAP, and SHITCOIN keys.
*   [x] **Task 5: Omni Engine Fallback Loader** → Modify `omni_engine.py` to load `dna_baseline_metrics.json` into memory on boot (`O(1)` lookup time).
    *   *Verify:* Engine boots without error; logs confirm loading of the JSON fallback cache.
*   [x] **Task 6: Implement Tier 2 & Tier 3 Logic** → Route engine logic to use JSON baseline (Tier 2) if specific coin data is missing, or Naked ATR (Tier 3) if `asset_class` is UNKNOWN.
    *   *Verify:* Run engine against a brand new fake symbol (e.g., `TESTUSDT`); it gracefully falls back to Tier 3 without crashing.

### Phase 3: Advanced Quant Engine Implementation
*   [x] **Task 7: [COMPLETED: Empirical Confidence Gating]** → Implement a continuous bi-directional empirical backtester in `quant_lab/app.py` to evaluate historical LONG and SHORT setup probabilities.
    *   *Verify:* Target JSON files are generated accurately.
*   [x] **Task 8: Omni/Premove Integration** → Consume the new advanced payload in the respective OpenWrt engine for signal gating.
    *   *Verify:* Dashboard UI (`omni.html` or `market.html`) reflects the new forensic parameters (e.g., Confidence Score or COLD START).

## Done When
- [x] Lagging indicators across Scalper, Long Specialist, and Pre-Move use the exact same mathematical source.
- [x] The engine degrades gracefully for new coins using Tier 2 DNA aggregation.
- [x] The chosen Quant Lab deep analysis engine is active and feeding `omni_engine.py` or `premove_scanner.py`.
