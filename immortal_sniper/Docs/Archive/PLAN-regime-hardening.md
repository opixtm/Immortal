# PLAN: Regime & Risk Hardening (Omni Assistant)

## 🎯 Context & Objective
- **Goal:** Institutionalize the Omni Engine's visual telemetry by integrating historical Roan Markov Regime data from the Quant Lab Data Lake, and refining the Engine Observer for manual trader execution.
- **Constraint:** Omni is a manual trading assistant, not an auto-bot. All data must serve to eliminate trader cognitive bias (Hopium).
- **Architecture:** Mac (Quant Lab) does heavy lifting (Parquet -> Markov Math -> JSON). OpenWrt (Omni Engine) reads JSON in `O(1)` time and renders it to the frontend. Zero computational drag on OpenWrt.

## 🛠️ Task Breakdown

### Phase 1: Quant Lab (Mac) - Asynchronous Regime Profiling
- [x] **Task 1: Integrate Roan Markov Math:** Modify `quant_lab/app.py` to apply the 3-State Roan Markov logic to the historical `15m.parquet` data during its periodic scan.
- [x] **Task 2: Inject into DNA Baseline:** Append the calculated regime dominance (e.g., historical probability of success in BULL vs BEAR regimes) into `dna_baseline_metrics.json` alongside the existing confidence scores.
- [x] **Task 3: Verify Sync:** Ensure `sync_dna.sh` successfully pushes the updated JSON schema to the OpenWrt node.

### Phase 2: Omni Engine (OpenWrt) - Payload Enrichment
- [x] **Task 4: Parse JSON Extractor:** Update `omni_engine.py` to read the new `regime` fields from `dna_baseline_metrics.json` without breaking the Tier 2/3 fallback matrix.
- [x] **Task 5: API Payload Update:** Inject the regime data into the API response sent to `omni.html`.

### Phase 3: Frontend UI Hardening (The Visual Edge)
- [x] **Task 6: Section Card Upgrade:** Update `omni.html` and `static/omni-render.js`. specifically targeting the **🌊 VOLUME REGIME & LIQUIDITY** (or INSTITUTIONAL REGIME) card to display the dominant regime profile derived from the JSON.
- [x] **Task 7: Engine Observer Upgrade (Option B):** Translate the `Confidence Score` (from Phase 3 previously) into an explicit, institutional **Risk Recommendation** inside the *Engine Observer* section (e.g., "⚠️ REDUCE SIZE" if confidence is 55%, "🔥 FULL SIZE" if 85%). This operationalizes Option B without changing the core bot structure.

## 🏁 Verification Criteria (Done When)
- [x] `dna_baseline_metrics.json` contains `roan_regime` metrics for each asset.
- [x] The OpenWrt CPU usage remains unaffected because it only reads a static JSON.
- [x] The Omni Dashboard visually distinguishes between a high-confidence setup and a low-confidence setup with explicit risk sizing text.
- [x] The `VOLUME REGIME` card displays empirical data, not just live calculations.
