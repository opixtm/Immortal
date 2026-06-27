# PLAN: RSI + CVD Integration & SRSI Divergence

## 1. Context & Objectives
**Goal:** Enhance the Omni Sniper dashboard by mathematically conflating RSI (Price Velocity) with CVD (Institutional Order Flow), while adding UI-configurable RSI periods per timeframe, and a standalone SRSI Divergence Detector.

**Design Decisions (Based on User Socratic Answers):**
- **[P0] Confluence Logic:** CVD + RSI acts as a **Score (Confluence/Weight)**, not a blocking gate.
- **[P1] RSI Period Tuning:** **Manual via UI**. Each timeframe (1m, 3m, 5m, etc.) will have an adjustable RSI period (similar to the SRSI %k button).
- **[P2] Visuals:** Text/Badge based confluence indicator **separated** from the chart (no overlaying of CVD lines on the RSI canvas).
- **[Bonus] SRSI Divergence:** A standalone divergence detector for Stochastic RSI (Price vs SRSI %K) without mixing in CVD data.

---

## 2. The Timescale Dilemma (CVD vs RSI)
**User Concern:** *"How is CVD calculated with a long period of time? CVD is lightning fast."*

**The Mathematical Solution (Hierarchical Resolution):**
RSI is *Candle-based* (slow, historical). CVD is *Tick-based* (fast, immediate). To combine them without corrupting the math, we use a **Hierarchical Trigger Model**:
1. **RSI serves as the Setup (The Anchor):** We look for RSI structural exhaustion (e.g., RSI < 30 and flattening out).
2. **CVD serves as the Trigger (The Catalyst):** We monitor the short-term CVD velocity (the 90-tick / 7.5m ringbuffer). 
3. **The Confluence:** If RSI is structurally oversold, but the ultra-fast CVD suddenly shows a massive $+3\sigma$ positive anomaly (Absorption), the confluence score spikes. We do NOT need to stretch CVD to match 14 candles of a 15-minute chart; we only care about *current flow vs historical exhaustion*.

---

## 3. Phase 1: Backend Architecture (`omni_engine.py`)

### A. Dynamic RSI Periods
- Create an internal state dictionary to hold custom RSI periods per timeframe: `RSI_PERIODS = {'1m': 14, '3m': 14, '5m': 14...}`.
- Refactor the `_compute_rsi()` and SRSI calculations to accept the dynamic period instead of hardcoded `14`.
- Create a new WebSocket/API handler so the frontend can send updates when the user changes the RSI period.

### B. RSI-CVD Confluence Scorer
- Build `_calc_rsi_cvd_score(rsi_val, cvd_zscore)`.
- If RSI is extremely low (< 30) AND CVD Z-Score is extremely high (> +2.0), output a "Bullish Divergence Confluence" score.
- Attach this score to the final `get_omni_api_data` payload.

### C. SRSI Pure Divergence Detector
- Analyze the last 3-5 structural pivot lows/highs in Price vs SRSI %K.
- **Bullish Div:** Price makes Lower Low (LL), SRSI makes Higher Low (HL).
- **Bearish Div:** Price makes Higher High (HH), SRSI makes Lower High (LH).
- Output the status (e.g., `SRSI_DIV = 'BULLISH' | 'NONE' | 'BEARISH'`) in the payload.

---

## 4. Phase 2: Frontend Architecture (`omni.html`, `omni.js`, `omni-render.js`)

### A. RSI Settings UI
- Beside the existing `1M 3M 5M` selector on the RSI card, add an input box or a clickable badge: `[ 14 ⚙️ ]`.
- When clicked, allow the user to input a new period (e.g., 9 or 21). 
- Send the updated period via WebSocket/AJAX to the backend, triggering an immediate recalculation.

### B. RSI-CVD Confluence Badge (Option B)
- Add a sleek badge directly above the RSI canvas (similar to the Regime Confluence scale).
- Example UI Text: `⚡ RSI-CVD CONFLUENCE: BULLISH ACCELERATION` (Turns green/red based on the confluence score).

### C. SRSI Divergence UI
- In the SRSI panel, add a small flashing pill badge when a divergence is active.
- `[ DIV: BULL ]` (Green) or `[ DIV: BEAR ]` (Red).

---

## 5. Execution Steps (For `@[/create]`)
1. **Step 1:** Modify `omni_engine.py` to support dynamic RSI periods via API/WebSocket.
2. **Step 2:** Build the SRSI Pivot Divergence logic in Python.
3. **Step 3:** Build the RSI + CVD Hierarchical Scoring logic in Python.
4. **Step 4:** Update `omni.html` & `omni.css` to add the new settings button and badges.
5. **Step 5:** Update `omni.js` & `omni-render.js` to handle user input and render the new badges.
