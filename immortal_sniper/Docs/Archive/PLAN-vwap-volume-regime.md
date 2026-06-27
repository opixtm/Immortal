# PLAN: VWAP & Volume Profile Regime (HMM Replacement)

## Goal
Replace the lagging 1D Markov HMM with an instant, Volume/Price-Action "Liquidity Regime" driven by our existing FRVP (Fixed Range Volume Profile) and VWAP logic, and redesign the UI to seamlessly merge this into a sleek Institutional Orderflow panel.

## Tasks
- [ ] Task 1: **Purge Markov HMM from Backend** 
  - Remove all `_get_roan_regime_tf()`, `roan_regimes` payload, and HMM stickiness logic from `engine/omni_engine.py` and API endpoints.
  - *Verify:* `/api/omni/stream` endpoint returns data without throwing errors regarding missing HMM variables.
- [ ] Task 2: **Architect Volume Profile Regime Logic** 
  - Since FRVP is already calculated in the engine, define the "Scalper's Regime" mathematically: 
    - `Price > VAH` = BULL (Markup)
    - `Price < VAL` = BEAR (Markdown)
    - `VAL <= Price <= VAH` = NEUTRAL (Accumulation/Distribution).
  - Inject this Volume Regime state into the telemetry payload.
  - *Verify:* Payload contains `volume_regime` and Value Area distance metrics instead of `roan_regimes`.
- [ ] Task 3: **Refactor MTF Bias Confluence**
  - Update `_calc_mtf_bias` to use the new Volume Regime (+1 for Bull, -1 for Bear, 0 for Neutral) instead of the old Markov state.
  - *Verify:* MTF Confluence badge calculates correctly without Markov dependency.
- [ ] Task 4: **Clean Up Legacy HMM UI Elements**
  - Remove the "HMM Enabled" toggle, 3-state probability bars, and Markov TF selector from `templates/omni.html` and `static/omni.js`.
  - *Verify:* No JS console errors or orphaned HMM DOM elements.
- [ ] Task 5: **Design Sleek Liquidity/Volume UI Panel**
  - Repurpose the old Markov UI space to render a unified "LIQUIDITY & VALUE AREA" dashboard.
  - Visually integrate the existing LTE (Liquidity Transfer Engine) sweeps, POC (Point of Control) distance, and the new Volume Regime state into a single, clean glassmorphic card.
  - *Verify:* UI looks premium, no layout breaks, and real-time FRVP/Liquidity metrics render smoothly.

## Done When
- [ ] All Markov HMM computations are completely eradicated, freeing up CPU.
- [ ] The dashboard clearly displays the current market phase based on real-time Volume Profile (VAH/VAL) and Liquidity levels.
- [ ] MTF Bias matrix accurately reflects the new Volume-based regime logic.
