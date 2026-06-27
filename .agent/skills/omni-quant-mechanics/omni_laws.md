# OMNI QUANT MECHANICS: Absolute Mathematical Laws

This reference file contains the deep mathematical and logic constraints for the Omni Sniper Forensic Engine (v16.2+).

## 1. 🧬 DNA PROFILING & VOID ZONE BARRICADE
The Omni Engine treats coins differently based on their historical volatility (Toxic) or extreme current positioning (Parabolic).

*   **ORGANIC COINS:**
    *   Allowed to FIRE when structural tension reaches normal elasticity.
    *   `LONG` extreme tension threshold: **0.2x**
    *   `SHORT` extreme tension threshold: **0.5x**
*   **HFT TOXIC / PARABOLIC COINS (Pisau Jatuh):**
    *   **STREET FIGHTER MODE (v15.5+):** The Void Zone Barricade has been **DISABLED**.
    *   Engine is now ALLOWED to freely fire on volatile/toxic assets based on their standard directional tension limits (>= 0.20x Long, >= 0.50x Short).
    *   Do NOT attempt to artificially restrict `tension_ok` to 0.90x anymore. Let the predator hunt.
    *   Squeeze Target Override: If a Toxic coin has negative funding > 0.50%, standard TP is overridden to a 50% Mean Reversion Gap (`SQUEEZE_REVERSION(50%)`).

## 2. 📉 EMA FIBONACCI ARRAY
The Engine relies on the Fibonacci sequence for its Structural Tension and Stronghold calculations.
*   **MANDATORY ARRAY:** `[8, 21, 34, 55, 89, 144, 233, 344, 610]`
*   *Rule:* Never skip an EMA in the sequence. EMA 34 must always bridge 21 and 55.

## 3. ⚡ CVD VELOCITY & ORDER BOOK FORENSICS
*   **CVD Calculation:** Must be time-normalized to exactly a 60-second window (not variable limits). This ensures velocity (`/min`) is comparable across high-volume (BTC) and low-volume (PEPE) assets.
*   **"Reversing" Signal:** The most critical timing signal (`⚡ REVERSING`) occurs exactly when CVD changes sign (negative to positive or vice versa).
*   **Wall Intel:** A spoofing probability >70% over the last 60 seconds triggers `SUSTAINED_SPOOF`. During this state, snapshot order block readings cannot be trusted.

## 4. 🚷 THE CHOPPY ZONE
*   When the gap between EMA8 and EMA21 is `<= 0.1%`, the market is sideways.
*   *Rule:* Never default to a LONG bias in this zone. Bias MUST be calculated as a tie-break using the mid-ribbon: `price` vs `(EMA8 + EMA21) / 2`.

## 5. 🧪 AIx FIRE GATING (v16.2+)
The Absorption Index (AIx) determines institutional intention:
*   **BOOST MODE:** If AIx shows `ACCUMULATION` and price is stable, engine can trigger LONG even if standard CVD is slightly negative (detecting stealth limit accumulation).
*   **BLOCK MODE:** If AIx shows `DISTRIBUTION`, any standard FIRE LONG signal is forcibly blocked to prevent buying into institutional exit liquidity.

## 6. 🛡️ VOLATILITY-ADAPTIVE SL (v16.2+)
Stop losses must never be static. They adapt using the `ATR(14) / ATR(50)` multiplier on 15m timeframe:
*   If multiplier `> 1.2x` (High Volatility): `⚡ WIDE` SL prevents premature stop-out.
*   If multiplier `< 0.8x` (Low Volatility): `🎯 TIGHT` SL optimizes risk/reward.

## 7. ⚡ COUNTER-TREND BOUNCE ZONE (v16.2+)
Valid only when HTF SRSI (4H) hits extreme levels (<10 for counter-LONG, >90 for counter-SHORT):
*   Entry targets historical Swing structure (last 20 bars).
*   Stop Loss uses strictly 1.5x ATR below swing structure.
*   Requires minimum `1.5x` Risk:Reward ratio; otherwise, the zone is invalidated and hidden.

## 8. 📰 MACRO SENTIMENT IQ (New Intelligence Implant)
The Engine now accounts for narrative-driven volatility by integrating RSS/News sentiment analysis:
*   **Narrative Divergence:** If standard HFT signals are BULLISH but Macro News sentiment is deeply BEARISH (RSS score < -0.3), the engine enters `CAUTION` state—TP is tightened and entry size is halved.
*   **Sentiment Strength:** A Macro Sentiment score > 0.5 (Bullish Hype) allows for `EXTENDED_TP` logic, overriding standard tension targets to capture parabolic runs.

## 9. 🛡️ STRATEGIC VALIDATION LAYER
To minimize false positives in choppy or manipulative markets, standard TA is used as a final gate:
*   **Indicator Convergence:** Every FIRE signal must be validated against a 3-indicator convergence check:
    1.  Price must be on the correct side of the `EMA(21/34)` ribbon.
    2.  `RSI(14)` must not be in extreme overbought (>85) for LONG or oversold (<15) for SHORT.
    3.  `Bollinger Band` proximity: LONG entries are deprioritized if price is tagging the Upper BB without a significant volatility expansion (squeeze break).

## 10. 🔭 EHLERS-SMOOTHED StochRSI ENGINE (v17.10+)
The Engine supports 3 SRSI calculation modes, selectable via UI dropdown:

### 10a. Mode Pipeline

| Mode | Pipeline | Use Case |
|---|---|---|
| `standard` | RSI(14) → Stoch(14) → SMA(K=3) → SMA(D=3) | Baseline, stable |
| `adaptive` | RSI(3-10 dynamic) → Stoch(5-12 dynamic) → SMA(3) → SMA(3) | Micro-scalp timing |
| `ehlers` | **log(close)** → RMA RSI(14) → Stoch(14) → **Ehlers SuperSmoother(K)** → SMA(D=3) | Permission layer, macro bias |

### 10b. Ehlers SuperSmoother Math
*   **IIR 2-pole filter** — NOT a moving average. Recursive: `filt[i] = c1*(src + src[-1]) + c2*filt[-1] + c3*filt[-2]`
*   Coefficients: `a = exp(-sqrt(2)*pi/K)`, `b = 2*a*cos(sqrt(2)*pi/K)`, `c2 = b`, `c3 = -a²`, `c1 = (1 - c2 - c3) / 2`
*   **K parameter** = cutoff period (default=3, range 2-10). Even K=3 provides significant smoothing due to recursive feedback.
*   *Rule:* Do NOT think of K=3 as "SMA(3)". The IIR feedback loop fundamentally changes the smoothing characteristics.

### 10c. Curvature-Based Crossing (Krypt Method)
*   Standard crossing (`K crosses D`) generates many false signals on LTF.
*   Ehlers mode uses **2nd derivative** (curvature) for crossing validation:
    *   `ms1 = change(change(sig, 1), 1)` — short curvature of %K
    *   `ms2 = change(change(sig, 2), 2)` — medium curvature of %K
    *   `mm1 = change(change(ma, 1), 1)` — short curvature of %D
    *   `mm2 = change(change(ma, 2), 2)` — medium curvature of %D
*   Signal only fires when: `K crosses D` **AND** both curvatures agree **AND** %K is in valid zone (<50 for UP, >50 for DOWN).
*   *Rule:* Never simplify curvature logic to standard crossover — the entire value proposition is noise reduction.

### 10d. Cross Signal Latch
*   Problem: ✕ signals disappear within 1 cache TTL cycle when recalculation shows cross no longer active.
*   Solution: Backend latch sustains the signal for a fixed duration after detection.
*   Latch TTL: `1m=30s, 3m=30s, 5m=30s, 15m=45s, 1h=90s, 4h=180s`
*   *Rule:* Latch is applied to ALL modes (standard, adaptive, ehlers), not just Ehlers.

### 10e. Sentinel Directional Bias Integration
*   When `srsi_mode == 'ehlers'`, the Sentinel DIRECTIONAL BIAS panel is overridden by Ehlers 15m curvature:
    *   K>80 + slope<0 → `OVERBOUGHT` + ⛔ BLOCK LONGS
    *   K<20 + slope>0 → `OVERSOLD` + ⛔ BLOCK SHORTS
    *   K>50 + slope<-0.5 → `TOPPING`
    *   K<50 + slope>0.5 → `BOTTOMING`
    *   slope>0 → `RISING`, slope<0 → `FALLING`
*   *Rule:* Ehlers bias acts as PERMISSION LAYER, not entry trigger. Order flow (CVD/Taker) remains primary.

## 11. 🛡️ TRI-FACTOR LIQUIDITY FUSION (RC1+)

The "Supreme Commander" verdict is derived from the convergence of three disparate high-fidelity data streams.

### 11a. The Tri-Factor Convergence Rule
A `SUPREME_FIRE` signal only occurs when at least 2 of the 3 factors agree on direction AND intensity:
1.  **CVD Velocity**: Must exceed `±5.0x` standard deviation of the 24h average.
2.  **Depth Pressure (OBP)**: Top 20 bid/ask levels must show imbalance `> 2.5x`.
3.  **Footprint Delta Intensity**: Aggressive taker volume must show absorption or breakthrough at the current price bin.

### 11b. Footprint Binning & Forensic Delta
*   **Binning Logic**: Symbols are binned by `price_step`. Tick-size clustering is used to detect "Institutional Absorption".
*   **Forensic Imbalance**: A 3:1 ratio at a single price bin indicates a "Tactical Breakthrough".
*   **Absorption Signal**: High volume delta at a bin without price movement = "Passive Limit Defense".
*   *Rule:* Footprint data overrides standard CVD if bin-level absorption is detected.

### 11c. Supreme Override (Verdict Priority)
The engine calculates verdicts in a strict hierarchy:
1.  **Fusion (Supreme)**: Highest priority. Overrides all other logic.
2.  **Forensic (Sentinel)**: Tape-level absorption/imbalance.
3.  **Indicator (Ehlers)**: Permission/Momentum layer.

### 11d. System Stability (Immortal State)
*   **Wake Lock**: UI must maintain `Screen Wake Lock` to prevent background throttling.
*   **Visibility Sync**: Engine re-syncs all footprint cache when browser `visibilityState` returns to `visible`.
*   **Footprint Persistence**: Cached `_rt_footprint` data in RAM is periodically dumped to `omni_logs.db` for audit.

## 12. 🧠 DUAL-ENGINE MACRO HMM (v19.8+)
The HMM Engine (Machine Learning) now operates on two independent time horizons to filter out HFT noise and prevent "falling knife" traps.

### 12a. Micro vs Macro Mechanics
*   **Micro (Tactical 500ms):** Uses `CVD Velocity` and `Taker Volume`. Optimized to detect instantaneous institutional accumulation (absorption) and markup phases.
*   **Macro (Structural 15m):** Uses `15m Price Delta`, `Volume`, `CVD`, `Funding Rate`, and `Whale L/S`. Optimized to detect 2-6 hour structural bias.

### 12b. HMM SUPREME Confluence
*   A "Safe Entry" condition is mathematically defined as:
    *   `SAFE_LONG_ENTRY`: Macro (ACCUM/MARKUP) + Micro (ACCUM/MARKUP)
    *   `SAFE_SHORT_ENTRY`: Macro (DISTRIB/MARKDOWN) + Micro (DISTRIB/MARKDOWN)
*   *Rule:* Divergence between Macro and Micro HMM dictates a "COUNTER-TREND" phase, signaling higher risk (e.g., pulling back within an uptrend).

### 12c. The LTE Safety Gate (Phase 4 Override)
*   **Structural Override:** The Macro HMM is blind to exact Liquidity Sweeps (it operates on continuous vectors). Therefore, the LTE (Liquidity Transfer Engine) has the ultimate VETO.
*   *Rule:* If Macro HMM signals `MACRO_ACCUMULATION` (Bullish) but LTE detects a `Failed PDH Sweep` (Bearish trap), the system MUST block the Macro signal. Price action and liquidity sweeps ALWAYS overrule ML probability.
