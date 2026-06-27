---
name: omni-quant-mechanics
description: Core logic rules for Omni Sniper engine. Defines DNA profiling, EMA array mechanics, AIx gating, adaptive SL behavior, and Ehlers-Smoothed SRSI pipeline (v17.10+).
---

# 🔭 OMNI QUANT MECHANICS (The Absolute Laws)

> **MANDATORY READING:** This skill encodes the absolute mathematical rules of the Omni Sniper Forensic Engine. Do not deviate from these rules without explicit user approval.

## 1. ⚙️ Deep Mathematical Logic
The exact technical parameters (e.g., DNA Profiling, EMA Arrays, Choppy Zones, Volatility-Adaptive SL, Counter-Trend logic, and **Ehlers-Smoothed SRSI**) are stored separately to prevent context overload.
**You MUST read the absolute laws here before modifying Omni Engine formulas:**
[Read Omni Laws Reference](file:///Users/opixtm/Downloads/IMMORTAL_BOT/.agent/skills/omni-quant-mechanics/omni_laws.md)

## 2. 🤖 DEEP AI SQUINT (Gemini Prompting)
When modifying `narrative.py`, `omni_engine.py`, or the AI analysis prompt:
*   Always inject the `dna_profile` (`ORGANIC` vs `TOXIC/PARABOLIC`), AIx Phase, and Adaptive SL mode.
*   The AI must know if it's viewing an organic bounce or a "falling knife" condition to adjust its tone.
*   For Engine Audit features, ensure the AI distinguishes between poor engine health and normal valid signal holds.

## 3. 💎 Quant Excellence (Immortal Standards)
When implementing or modifying engine logic, you MUST satisfy these criteria:
*   **Precision**: All calculations (CVD, RSI, EMA, Ehlers) must match the formulas in `omni_laws.md`.
*   **Performance**: Logic must be optimized for HFT environments (minimize latency).
*   **Validation**: Every new feature must be checked against potential "False Signal" scenarios.
*   **Narrative Integrity**: Visualizations in `omni.html` must reflect the *actual* mathematical state, not just smoothed proxies.

## 4. 🔭 Ehlers SRSI Quick Reference (v17.10+)
*   **3 modes**: `standard`, `adaptive`, `ehlers` — user selects via dropdown.
*   **Ehlers pipeline**: `log(close)` → RMA RSI → Stoch → Ehlers SuperSmoother(K) → SMA(D)
*   **IIR filter**: K parameter is cutoff period (default=3), NOT window length. K=3 ≠ SMA(3).
*   **Curvature crossing**: 2nd derivative validation reduces false crossovers by 40-60%.
*   **Cross latch**: Backend sustains signal for 30-180s depending on TF.
*   **Sentinel override**: Ehlers 15m curvature drives directional bias when EHL mode active.
*   **Full math**: See Section 10 in `omni_laws.md`.

## 🛡️ v20 Institutional Hardening
*   **Spring Detector**: `detect_demand_compression()` targets EMA bandwidth < 8% + ATR ratio < 0.7. Breaks from these zones are "Spring" breakouts.
*   **DNA-Aware Gate**: 15M signals require Daily SRSI <= 30 for NORMAL coins.
*   **Toxic Bypass**: Assets with `is_toxic = True` automatically bypass the Daily SRSI gate to maintain high-frequency scalping.
*   **UnboundLocal Guard**: Ensure `_dna_is_toxic` is computed at the top of the signal loop to avoid scope errors.

---
> **Reference:** If you need deeper historical context on *why* these rules exist, refer to `Docs/Legacy/pippin_master_plan_era_final.md` and `Docs/THE_OMNI_SNIPER_MANUAL.md`.

