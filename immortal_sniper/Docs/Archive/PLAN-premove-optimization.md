# 🔭 Master Plan: Pre-Move Scanner (The Omni Way)

**Goal:** Transform `premove_scanner.py` into a zero-latency, high-frequency "Omni Way" screener. We will eradicate Binance REST rate limits, bypass CoinGecko API dependencies, and leverage the OpenWrt STB's 1GB+ RAM to maintain real-time in-memory indicators, capped by a Gemini AI Validation Gate.

---

## 🏛️ Phase 1: Architectural Overhaul (The Data Layer)
**Objective:** Replace blocking REST calls with a persistent WebSocket multiplexer and local RAM buffers.

- [ ] **Task 1: The WebSocket Engine (`premove_ws.py`)**
  - Implement a WebSocket multiplexer using `websockets` or `websocket-client`.
  - Subscribe to `@kline_15m` (and optionally `1h` for MTF) for the Top 50-100 Binance Futures coins.
  - *Rate Limit Impact: ZERO REST weight.*
- [ ] **Task 2: In-Memory Ring Buffers**
  - Use `collections.deque(maxlen=100)` to store rolling candle closes for each coin.
  - Implement an asynchronous warm-up function (`aiohttp`) that fetches the initial 100 historical klines once upon boot, pacing it to respect Binance limits.
- [ ] **Task 3: CoinGecko Decoupling**
  - Completely remove the `_get_cg_ranking()` dependency.
  - Base asset classification (`MAJOR`, `MID-CAP`, `SHITCOIN`) purely on Binance's `/fapi/v1/ticker/24hr` (Volume vs Trade Count density). This requires only 1 REST call per hour (Weight: 40).

## 🧮 Phase 2: Vectorized Quant Engine (The Logic Layer)
**Objective:** Ensure indicator calculations do not bottleneck the STB's ARM CPU.

- [ ] **Task 1: Math Optimization**
  - Calculate `bb_width`, `stoch_rsi`, and `ema` efficiently. Since we are updating only the *latest* candle incrementally via WS, we avoid recalculating the entire 100-candle array from scratch every tick.
  - Integrate strict `omni_laws.md` mathematical logic (Ehlers-smoothed SRSI if applicable).
- [ ] **Task 2: Continuous Scoring Pipeline**
  - On every 15m candle close (or every 1 minute if using 1m polling), recalculate the Squeeze/Compression score.
  - If a coin reaches `score >= 80`, push it to the **Veto Queue**.

## 🧠 Phase 3: The Multi-Agent AI Gate (The Validation Layer)
**Objective:** Prevent false positive Telegram alerts by sending the final technical picture to an LLM for "Squint" analysis.

- [ ] **Task 1: Veto Pipeline Integration**
  - When the scanner flags a coin (e.g., "🔥 PRIMED"), gather its current parameters (BB Squeeze %, EMA spread, Volatility Density).
  - Fire an async request to `gemini_proxy.py`.
- [ ] **Task 2: The "No Hopium" Prompt**
  - Instruct the AI to act as an Institutional Risk Manager. It must evaluate if the squeeze is organic or a toxic trap.
  - Only dispatch to Telegram if the AI explicitly returns `{"veto": "PASS", "confidence": > 75}`.
  - Implement a deterministic Hard-Reject if the LLM hallucinates or returns an unparseable response.

## 🛡️ Phase 4: Production Deployment & Verification
- [ ] **Task 1:** Audit RAM usage on the OpenWrt STB (must remain stable with < 50MB footprint for this daemon).
- [ ] **Task 2:** Update `market.html` and UI to display `[🧠 AI VERIFIED]` badges on screened coins.
