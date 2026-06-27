# ASSET CLASS DNA PROFILES & MICROSTRUCTURE

> **DOCUMENT STATUS:** INSTITUTIONAL REFERENCE
> **CLASSIFICATION:** QUANTITATIVE BEHAVIORAL ANALYSIS
> **TARGET:** OMNI FORENSIC ENGINE GATING LOGIC

The Omni Engine categorizes assets into two distinct behavioral regimes: **SHITCOINS** (Illiquid, MM-driven) and **MAJORS** (Highly liquid, Institutional-driven). Their market mechanics are diametrically opposed, necessitating different gating logic (e.g., enabling vs disabling Mean Reversion).

---

## 1. THE LAW OF DENSITY
Asset classification is derived mathematically via the `density` metric, not by coin name.

*   **Low Market Cap + Low Volume** = Dead coin. Ignored by Engine.
*   **Low Market Cap + High Volume Density** = Actively Manipulated (`SHITCOIN (PUMP/MANIPULATED)`). The primary target for short squeezes.
*   **High Market Cap + High Volume** = Macro Flow Driven (`MAJOR`). Highly mean-reverting.

---

## 2. SHITCOIN DNA: The 4-Phase Manipulation Blueprint

Shitcoins possess a structural vulnerability: **Illiquidity**. Because organic orderbook depth is non-existent, price action *must* be synthesized by HFT algorithms and solitary Market Makers (MM).

### PHASE 1: DORMANT (Illiquid / Coiling)
*   **Market State:** Volume is dead (`RVOL < 0.4x`). 
*   **Orderbook:** The spread is artificially tight to prevent the asset from looking abandoned, but depth is hollow.
*   **Actionable Signal:** Wait. The asset is accumulating silently.

### PHASE 2: IGNITION & MARKUP (The Trap)
*   **Market State:** Sudden explosion in Volume Density and Taker Buy ratios.
*   **The Anomaly (Negative Funding):** Retail typically attempts to short the "unjustified" pump, plunging the Funding Rate into extreme negative territory.
*   **The Squeeze:** The MM detects top-heavy short liquidity and weaponizes the hollow orderbook to violently drag price higher, triggering cascading liquidations.
*   **Actionable Signal:** *Do not front-run.* Mean Reversion logic is explicitly blocked. The engine defaults to `SQUEEZE_TARGET(50%)` to exploit the liquidation cascade.

### PHASE 3: TOXIC CLIMAX (Parabolic Distribution)
*   **Market State:** Price has expanded 100%-300%. Algorithms shift to **Toxic Distribution**.
*   **Orderbook:** Extreme spoofing. Massive Ask Walls herd retail buyers into limit sell orders.
*   **Indicators:** `Z-Score > 3.0` (Max Tension), `RVOL > 5x` (Volume Climax), Extreme Bearish Divergence.
*   **Actionable Signal:** The `toxic_mult = 0.5x` triggers, identifying the exact moment the MM runs out of inventory.

### PHASE 4: WATERFALL MARKDOWN (Gravity)
*   **Market State:** The MM terminates bid-support algorithms. 
*   **Price Action:** The asset collapses in a "waterfall" cascade because underlying bids were "Ghost Walls".

---

## 3. MAJOR COIN DNA: Institutional & Macro Flow

Major coins (BTC, ETH, SOL) are driven by a war between large institutions. Because their orderbooks are extremely dense, they cannot be manipulated by a single entity, resulting in entirely different quantitative behaviors.

### A. The Gravity of Liquidity (Mean-Reverting by Nature)
*   **Mechanic:** Dense orderbooks attract Arbitrageurs and Hedge Funds.
*   **Behavior:** If price is pulled too far from its moving averages (`Tension Z-Score > 2.5`), institutional mean-reversion algorithms automatically execute counter-trades to collect the premium.
*   **Engine Logic:** The `reversion_trigger` (catching the top/bottom) is highly effective and **must be enabled** for MAJORS.

### B. Funding Rate Anomaly (The Rubber Band)
*   **Mechanic:** Widespread "Cash and Carry" arbitrage prevents Funding Rates from going to extreme levels easily.
*   **Behavior:** When Funding Rate stays high/positive *and* Taker Buy is dominant *but* the price fails to rise, it signals **Passive Distribution**. Retail FOMO is crashing into institutional limit sell walls.

### C. Footprint & Passive Absorption (Whale Tracks)
*   **Mechanic:** Institutions use VWAP/TWAP algorithms. They do not use aggressive market orders like Shitcoin MMs.
*   **Behavior:** Bottoms in Major coins are formed through `INSTITUTIONAL BID ABSORPTION`. Price drops slowly, Taker Sells are high (retail panic), but price stalls at a specific level. Institutions are absorbing the sells via invisible limit bids (Iceberg orders). Once retail exhaustion occurs, the price smoothly reverses.

### D. The Beta Correlation
*   Major alts are highly correlated to BTC. If a Major alt pumps aggressively with high CVD while BTC remains flat (divergence), it signifies an idiosyncratic fundamental catalyst, not standard manipulation.

***

*End of Document. No Hopium. Math Only.*
