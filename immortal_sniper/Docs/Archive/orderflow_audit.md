# 🔭 ORDERFLOW INFRASTRUCTURE AUDIT — Omni Sniper

> **Audit Mode:** `@institutional-quant` + `@omni-quant-mechanics` + `@backend-architect`
> **Date:** 2026-05-21 · **Scope:** End-to-end orderflow pipeline

---

## EXECUTIVE SUMMARY

| Domain | Score | Status |
|---|---|---|
| **Data Ingestion (WS)** | 82/100 | ✅ Production Ready |
| **CVD Computation** | 88/100 | ✅ Solid |
| **Footprint Binning** | 72/100 | ⚠️ Tech Debt |
| **Tri-Factor Fusion** | 80/100 | ✅ Functional |
| **Verdict / Alert Logic** | 75/100 | ⚠️ Bug Found |
| **Frontend Rendering** | 85/100 | ✅ Clean |
| **Memory Management** | 70/100 | ⚠️ Risk |

**Composite: 78/100** — Production Ready, carrying Tech Debt. No critical blockers.

---

## 1. DATA INGESTION (Binance WebSocket)

### Architecture

```mermaid
graph LR
    B[Binance fstream] -->|"WS Combined Stream"| W["_ws_worker()"]
    W -->|"@trade"| CVD["_rt_cvd_trades (deque)"]
    W -->|"@trade"| FP["_rt_footprint (dict)"]
    W -->|"@depth20"| D["_rt_depth"]
    W -->|"@forceOrder"| LIQ["_rt_liquidations"]
    W -->|"@trade 500ms agg"| TC["_rt_tick_clusters"]
    TC -->|"delta + price_chg"| DIV["_rt_divergence"]
    W -->|"kline_*"| KL["_klines_data (cache)"]
```

### Findings

**✅ CORRECT:**
- Raw SSL WS handshake ([_ws_connect:L266](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L266-L282)) — proper RFC 6455 compliance with pong masking
- `@trade` instead of deprecated `@aggTrade` — correct post-2024 Binance API
- Combined multi-stream subscription: `kline_1m`, `kline_3m`, `kline_5m`, `kline_15m`, `@trade`, `@depth20@100ms`, `@forceOrder` — single socket, minimal overhead
- Auto-reconnect with 3s backoff ([L548](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L548))
- Option D: Idle thread cleanup at 60s with full cache purge + `gc.collect()` — solid for OpenWrt RAM constraints

**🐛 BUG: Dead-Check Guard in Footprint Binning** ([L393-395](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L393-L395))

```python
# Line 393: Checks if symbol IS in _rt_footprint (guard)
if symbol in _rt_footprint and not check_stb_load():
    # Line 394: Then checks if symbol is NOT in _rt_footprint (dead code)
    if symbol not in _rt_footprint:  # ← ALWAYS FALSE (tautology)
        _rt_footprint[symbol] = {}   # ← NEVER EXECUTES
```

**Impact:** Zero functional impact because `_rt_footprint[symbol]` is always initialized by `get_omni_api_data()` before `_ws_worker` processes any trades for that symbol. But it's dead logic that adds cognitive load. Should be removed.

> [!WARNING]
> **Severity: LOW (cosmetic dead code)**. The outer `if symbol in _rt_footprint` already guarantees the inner check is always False.

---

## 2. CVD COMPUTATION

### Pipeline

```
@trade ticks → _rt_cvd_trades (65s deque) → _compute_cvd_velocity() (60s sliding window)
                                            → history[] (90-point sparkline)
                                            → trend: ACCEL/FADING/REVERSING/FLAT
```

### Findings

**✅ CORRECT per `omni_laws.md`:**
- 60-second time-normalized window ([L1010](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L1009-L1010)) — compliant with Section 3: "must be time-normalized to exactly 60 seconds"
- `REVERSING` signal fires on any sign change ([L1031-1036](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L1031-L1036)) — correct per "occurs exactly when CVD changes sign"
- Velocity = `delta / time_span * 60` — proper `/min` normalization
- `_CVD_HIST_MAX = 90` with `_PRICE_HIST_MAX = 90` — synchronized buffers for dual-sparkline

**✅ CVD Acceleration** ([L1054-1060](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L1054-L1060)):
- Uses last 3 readings, not time-based — acceptable for data-prep (non-critical path)
- Separate `_cvd_accel_hist` ring buffer ([L1223-1243](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L1223-L1243)) uses 3-second lookback with `maxlen=10` — clean

**No bugs found in CVD pipeline.**

---

## 3. FOOTPRINT BINNING

### Pipeline

```
@trade tick → adaptive bin_size = max(tick_size, price * 0.01%) → bucket[buy/sell] += val
           → 15-minute TTL cleanup per API call
           → sorted ladder sent to frontend as footprint[]
```

### Findings

**✅ Adaptive Bin Size** ([L397-405](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L397-L405)):
- Dynamically computes price precision from tick string — handles XAUT (2dp) and BTC (1dp) correctly
- Bin = `max(tick_size, price * 0.01%)` — appropriate for institutional granularity
- Double-round to fix floating point noise — necessary

**⚠️ ARCHITECTURAL RISK: Unbounded Dict Growth**

`_rt_footprint[symbol]` is a plain `dict`, not a `deque`. While cleanup runs every API call (every ~5s), between calls the WS thread continuously inserts new buckets. For volatile assets with wide price swings, this dict can grow to thousands of keys within 15 minutes.

```python
# L1484: Cleanup only runs in get_omni_api_data(), not in WS thread
cutoff_ms = int(time.time() * 1000) - 900000  # 15 min retention
keys_to_del = [b for b, data in _rt_footprint[symbol].items() if data['ts'] < cutoff_ms]
```

**Worst Case Math (XAUTUSDT, $3300, 0.01 tick):**
- 15 min price range ~$30 → 3000 price bins × 3 fields = ~72KB per symbol
- At 5 symbols max → ~360KB. **Not an OOM risk on OpenWrt (128MB RAM), but worth monitoring.**

> [!NOTE]
> **Severity: LOW**. The 5-symbol cap + 15-min TTL prevents runaway growth. No action required unless you add more symbols.

---

## 4. TRI-FACTOR FUSION

### Pipeline

```
_detect_absorption() combines:
  1. Footprint exhaustion (bin-level vol > 30% of cvd_divisor)
  2. Depth wall proximity (<1% from absorption bucket)
  3. CVD acceleration magnitude (>50% of cvd_divisor for Strength 3)
  
Verdict priority: INSTITUTIONAL_TRAP > ABSORPTION_LONG/SHORT > NONE
```

### Findings

**✅ CORRECT per `omni_laws.md` Section 11:**
- Tri-Factor requires 2/3 factors for ≥ Strength 2 — implemented correctly
- Anti-fakeout gate: CVD must OPPOSE price action ([L1284-1286](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L1284-L1286)) — prevents chasing
- POC divergence trap detection ([L1326-1333](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L1326-L1333)) — stagnant POC + divergent CVD = trap
- TP derived from weakest opposing bucket ([L1314-1322](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L1314-L1322)) — correct per "footprint exhaustion"

**✅ SUPREME OVERRIDE** ([L2122-2132](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L2122-L2132)):
- Strength ≥ 2 overrides TP target — correct hierarchy per Section 11c
- Strength 3 label = `INSTITUTIONAL_EXIT(🔥)` — clear visual escalation

**🐛 BUG: `price_chg` in Divergence Tracking** ([L468](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L468))

```python
price_chg = recent[-1][1]/recent[0][1] - 1  # ← WRONG
```

`recent[i][1]` is `val` (= `price * qty`, the trade value in USD), NOT the price. This computes **trade-value ratio**, not price change. Two $1M trades at different prices produce `price_chg ≈ 0`, masking real price movement.

**Impact:** `_calculate_orderflow_divergence()` uses this `price_chg` to detect bull/bear traps. Currently, trap detection is **partially functional** — it still works when trade sizes vary significantly, but misses traps when trade sizes are uniform.

> [!IMPORTANT]
> **Severity: MEDIUM**. Fix: use `_rt_price[symbol]` at cluster start vs end, or store price in the cluster tuple. This affects `divergence_score` accuracy.

---

## 5. VERDICT / ALERT LOGIC

### Pipeline

```
Backend DNA Verdict:
  AIx ACCUMULATION/DISTRIBUTION → INSTITUTIONAL BID/ASK ABSORPTION
  High CVD + Stable Price       → PASSIVE ABSORPTION/ACCUMULATION
  High CVD + Momentum           → AGGRESSIVE GREED/FEAR
  Max Tension ≥ 1.0             → EXHAUSTED RALLY
  CVD Fading                    → FADING MOMENTUM
  Default                       → BALANCED FLOW
```

### Findings

**✅ CORRECT: Backend-Authoritative Verdict**
- All verdict logic centralized in engine ([L1984-2007](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L1984-L2007))
- Frontend VERDICT_MAP is pure display mapping — no re-derivation
- `_cvd_divisor`-adaptive thresholds prevent false triggers on high-volume assets

**⚠️ NAMING INVERSION (Logic Correct, Labels Confusing):**

| CVD State | `_is_stable_srv` | Current Label | Semantics |
|---|---|---|---|
| `cvd > threshold` | `True` (price stuck) | `PASSIVE ABSORPTION` | Volume absorbed without movement → **correct** |
| `cvd < -threshold` | `True` (price stuck) | `PASSIVE ACCUMULATION` | Selling absorbed without drop → **correct** |

The labels are technically inverted from standard Wyckoff terminology (where "accumulation" = buying, not selling), but they're internally consistent and the frontend maps them correctly. **No action needed** unless you want Wyckoff-pure terminology.

**✅ HMM SUPREME Confluence** ([L2138-2162](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L2138)):
- SAFE_LONG = Macro(ACCUM/MARKUP) + Micro(ACCUM/MARKUP) — correct per `omni_laws.md` Section 12b
- DIVERGENCE = mismatched Micro/Macro — correctly triggers COUNTER-TREND
- Frontend dedup fix (this session) — no more duplicate alert text

---

## 6. FRONTEND RENDERING PIPELINE

### SSE Hash-Gate Architecture

```mermaid
graph TD
    SSE["SSE onmessage"] --> HASH{Hash Gates}
    HASH -->|"_coreHash (cvd+price+mode)"| CORE["CVD/Taker/Funding/OI labels"]
    HASH -->|"_hmmHash (state+label)"| HMM["HMM Intelligence Card"]
    HASH -->|"_tacticalHash (retest+target)"| TAC["Tactical/Grids/5-Gate"]
    HASH -->|"_srsiHash (%K values)"| SRSI["SRSI/RSI Sparklines"]
    HASH -->|"_macroHash (LS ratio)"| MACRO["Macro Sentiment"]
    HASH -->|"_volHash (velocity+price+srsi)"| VOL["Wall/Footprint/CVD Canvas/Tape/DNA"]
```

### Findings

**✅ CORRECT: No-Paint Optimization**
- Hash gating prevents redundant DOM writes — critical for OpenWrt CPU
- `requestAnimationFrame` wraps all renders — proper browser paint scheduling
- `typeof fn === 'function'` guards prevent ReferenceError on lazy-loaded scripts

**✅ Tape Synchronization (Fixed This Session):**
- `renderPsychologyDNA()` now fires on `_volHash` gate (tick-rate) instead of `_srsiHash` (candle-rate)
- All 5 lanes (FLOW/DNA/ABS/ABS_X/LIQ) fill at consistent tick frequency

**✅ Dead Code Cleanup Complete:**
- `logForensicEvent` — removed (was causing ReferenceError)
- `fpTapeHistory` / `renderForensicRibbon` / `fp-tape-canvas` — all removed
- Zero dangling references confirmed via grep

**⚠️ MINOR: CVD Canvas `Math.min/max(...array)` Performance**

```javascript
// omni-canvas.js L78
const mnCvd = Math.min(...hCvd);  // Spread on 90-element array
const mxCvd = Math.max(...hCvd);
```

For 90 elements this is fine. If `_CVD_HIST_MAX` ever increases to >10K, this will blow the call stack. **No action needed at current scale.**

---

## 7. MEMORY MANAGEMENT

### Buffer Lifecycle

| Buffer | Type | Max Size | TTL | Cleanup |
|---|---|---|---|---|
| `_rt_cvd_trades` | `deque` (unbounded) | ~780 entries/min | 65s sliding window | Per-tick `popleft()` |
| `_rt_footprint` | `dict` | 5 symbols × N bins | 15 min | Per-API-call |
| `_rt_tick_clusters` | `deque(20)` | 20 per symbol | Auto (deque) | Auto |
| `_rt_liquidations` | `deque(20)` | 20 per symbol | Auto (deque) | Auto |
| `_rt_divergence` | `deque(10)` | 10 per symbol | Auto (deque) | Auto |
| `_cvd_history` | `deque(90)` | 90 per symbol | Auto (deque) | Auto |
| `_price_history` | `deque(90)` | 90 per symbol | Auto (deque) | Auto |
| `_klines_data` | `list` | 3020 per TF × 4 TF | N/A | Trim at `_INIT_LIMIT + 20` |

### Findings

**✅ CORRECT:**
- Option D idle cleanup purges ALL per-symbol caches after 60s inactivity — no memory leak
- `gc.collect()` after cleanup — necessary on CPython with circular refs
- `_rt_cvd_trades` uses time-based `popleft()` — O(1) cleanup per tick

**⚠️ RISK: `_rt_cvd_trades` is Unbounded `deque()`**

```python
# L388: No maxlen specified
_rt_cvd_trades[symbol] = deque()  # ← UNBOUNDED
```

The `popleft()` cleanup at L414-417 keeps it to ~65s of data, but during a flash crash (thousands of trades/second), the deque could briefly spike to tens of thousands of entries before cleanup catches up.

**Worst Case:** XAUT at 500 trades/sec × 65s = 32,500 entries × ~120 bytes = ~3.9MB per symbol. With 5 symbols = ~20MB. **Survivable on 128MB OpenWrt**, but tight.

> [!TIP]
> **Mitigation (optional):** Add `maxlen=5000` to `_rt_cvd_trades`. This caps at ~600KB/symbol and still covers 65s at normal volume. Only flash-crash extremes would hit the cap, and those would lose oldest ticks (acceptable — CVD still computed from most recent 60s).

---

## 🔴 ACTIONABLE BUGS (Priority Order)

### BUG-1: `price_chg` Divergence Miscalculation [MEDIUM]

**File:** [omni_engine.py:L468](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L468)

```diff
- price_chg = recent[-1][1]/recent[0][1] - 1 if len(recent) > 1 else 0
+ # Use actual price from _rt_price for accurate divergence
+ p_now = _rt_price.get(symbol, 0)
+ p_start = recent[0][1] / (recent[0][0] * 1e-3) if recent[0][0] > 0 else p_now
+ price_chg = (p_now - p_start) / p_start if p_start > 0 else 0
```

**Better fix:** Store the actual price in the deque tuple: `que.append((ts_ms, val, is_buy, p))` and use `recent[-1][3] / recent[0][3] - 1`.

### BUG-2: Dead Guard in Footprint Binning [LOW]

**File:** [omni_engine.py:L394-395](file:///Users/opixtm/Downloads/IMMORTAL_BOT/immortal_sniper/engine/omni_engine.py#L394-L395)

```diff
  if symbol in _rt_footprint and not check_stb_load():
-     if symbol not in _rt_footprint:
-         _rt_footprint[symbol] = {}
```

Remove dead inner check. Outer guard is sufficient.

---

## ✅ WHAT'S WORKING WELL

1. **Single-socket combined stream** — minimal connection overhead for OpenWrt
2. **Backend-authoritative verdict** — zero frontend logic drift
3. **Hash-gated rendering** — no unnecessary DOM paints
4. **Option D idle cleanup** — prevents RAM leak from stale symbols
5. **Tri-Factor Fusion hierarchy** — correct priority (Supreme > Forensic > Indicator)
6. **Footprint crash guard** — STB CPU load > 85% disables binning
7. **CVD 60s normalization** — comparable velocity across asset classes
8. **Tape synchronization** — all 5 lanes now update at tick rate (fixed this session)

---

## 📊 PIPELINE LATENCY ESTIMATE

```
Binance WS → _ws_worker parse:     ~1ms
  → CVD deque append:               ~0.01ms
  → Footprint bin:                   ~0.05ms
  → 500ms cluster aggregation:      ~0.1ms
get_omni_api_data() computation:     ~50-100ms (heavy: EMA/SRSI/HMM)
SSE broadcast:                       ~1ms
Frontend hash + rAF:                 ~2ms
────────────────────────────────────────
Total tick-to-pixel:                 ~55-105ms (acceptable for HFT forensics)
```

> [!NOTE]
> The bottleneck is `get_omni_api_data()` computation, not the WS pipeline. Orderflow data (CVD, footprint, clusters) is available in RAM within ~1ms of Binance broadcast.
