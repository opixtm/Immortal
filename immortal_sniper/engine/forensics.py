"""
forensics.py — Market Forensics Engine
========================================
Real-time order flow, whale detection, fake pump/dump, sentiment.
Berbasis Pippin Master Plan metodologi:
  - Whale Ladder Bot detection
  - Fake pump/dump (volume vs price divergence)
  - OI + Price trend analysis
  - Weekend anomaly check
  - CVD (Cumulative Volume Delta)
  - L/S ratio interpretation
"""

import urllib.request
import json
import time
import threading
from datetime import datetime, timezone, timedelta

WIB = timezone(timedelta(hours=7))
BASE = "https://fapi.binance.com"

import requests

_session = requests.Session()
_session.headers.update({"User-Agent": "Mozilla/5.0"})

# ─── HTTP Fetch with timeout ───────────────────────────────────────────────────
def _fetch(url: str, timeout: int = 3) -> any:
    try:
        r = _session.get(url, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except Exception:
        return None


# ─── Cache ────────────────────────────────────────────────────────────────────
_cache: dict = {}
_cache_lock = threading.Lock()

def fetch(url: str, ttl: int = 1) -> any:
    now = time.time()
    with _cache_lock:
        if ttl > 0 and url in _cache:
            data, ts = _cache[url]
            if now - ts < ttl:
                return data
            else:
                del _cache[url]
                
        # Prune unbounded cache to prevent memory leaks (OpenWrt OOM prevention)
        if len(_cache) > 250:
            to_del = [k for k, v in _cache.items() if now - v[1] > max(60, ttl)]
            for k in to_del:
                del _cache[k]

    data = _fetch(url)
    with _cache_lock:
        if data is not None:
            _cache[url] = (data, now)
        else:
            # Negative cache to prevent rate-limit spam (cache None for 5 seconds)
            _cache[url] = (None, now - ttl + 5)
    return data


# ─── Order Book Forensics ─────────────────────────────────────────────────────
def orderbook_forensics(symbol: str, current_price: float) -> dict:
    """
    Full order book analysis:
    - Bid/Ask ratio (5% and 10% range)
    - Wall detection (large orders at round numbers)
    - Whale ladder bot pattern detection
    """
    depth = fetch(f"{BASE}/fapi/v1/depth?symbol={symbol}&limit=500", ttl=1)
    if not depth:
        return {"error": "no data"}

    bids = [(float(p), float(q)) for p, q in depth.get("bids", [])]
    asks = [(float(p), float(q)) for p, q in depth.get("asks", [])]

    # Bid/Ask ratios at different ranges
    bid_5pct  = sum(q for p, q in bids if p >= current_price * 0.95)
    ask_5pct  = sum(q for p, q in asks if p <= current_price * 1.05)
    bid_10pct = sum(q for p, q in bids if p >= current_price * 0.90)
    ask_10pct = sum(q for p, q in asks if p <= current_price * 1.10)

    ratio_5  = round(bid_5pct / ask_5pct, 3) if ask_5pct else 0
    ratio_10 = round(bid_10pct / ask_10pct, 3) if ask_10pct else 0

    # Top walls (largest single orders)
    top_bids = sorted(bids, key=lambda x: x[1], reverse=True)[:5]
    top_asks = sorted(asks, key=lambda x: x[1], reverse=True)[:5]

    # Classify orderbook state
    # Dynamic Wall Threshold: 0.01% of 24h quote volume (baseline for institutional presence)
    ticker = fetch(f"{BASE}/fapi/v1/ticker/24hr?symbol={symbol}", ttl=1)
    vol24  = float(ticker.get("quoteVolume", 0)) if ticker else 1e8
    
    # Dynamic threshold: min $25K, max $1M, baseline 0.01% of daily volume
    WALL_THRESHOLD_USD = max(25_000, min(1_000_000, vol24 * 0.0001))
    
    # ROUND_LEVELS context
    ROUND_LEVELS = _get_round_levels(current_price)
    walls = []

    for level in ROUND_LEVELS:
        # Check ask walls at or near this level
        wall_ask = sum(q * p for p, q in asks
                       if abs(p - level) / level < 0.003)
        if wall_ask * current_price > WALL_THRESHOLD_USD:
            # Whale Ladder: 5x the wall threshold
            is_ladder = wall_ask * current_price > (WALL_THRESHOLD_USD * 5)
            walls.append({
                "level": round(level, 8),
                "side": "SELL",
                "usdt_value": round(wall_ask * current_price, 0),
                "dist_pct": round((level - current_price) / current_price * 100, 2),
                "type": "WHALE_LADDER" if is_ladder else "WALL"
            })

        # Check bid walls
        wall_bid = sum(q * p for p, q in bids
                      if abs(p - level) / level < 0.003)
        if wall_bid * current_price > WALL_THRESHOLD_USD:
            walls.append({
                "level": round(level, 8),
                "side": "BUY",
                "usdt_value": round(wall_bid * current_price, 0),
                "dist_pct": round((current_price - level) / current_price * 100, 2),
                "type": "SUPPORT_WALL"
            })

    # Classify orderbook state
    if ratio_5 > 1.5:
        ob_state = "STRONG_BID"
    elif ratio_5 > 1.1:
        ob_state = "BID_DOM"
    elif ratio_5 < 0.5:
        ob_state = "STRONG_ASK"  # Fake ceiling or distribution
    elif ratio_5 < 0.9:
        ob_state = "ASK_DOM"
    else:
        ob_state = "NEUTRAL"

    return {
        "ratio_5pct": ratio_5,
        "ratio_10pct": ratio_10,
        "bid_5pct_qty": round(bid_5pct, 0),
        "ask_5pct_qty": round(ask_5pct, 0),
        "state": ob_state,
        "walls": walls[:8],
        "top_bids": [{"price": round(p, 8), "qty": round(q, 0),
                      "usdt": round(p * q, 0)} for p, q in top_bids],
        "top_asks": [{"price": round(p, 8), "qty": round(q, 0),
                      "usdt": round(p * q, 0)} for p, q in top_asks],
    }


def _get_round_levels(price: float) -> list:
    """Generate round number levels around current price."""
    if price > 10000:
        step = 500
    elif price > 1000:
        step = 50
    elif price > 100:
        step = 5
    elif price > 10:
        step = 0.5
    elif price > 1:
        step = 0.05
    elif price > 0.1:
        step = 0.005
    elif price > 0.01:
        step = 0.001
    else:
        step = price * 0.05

    base = round(price / step) * step
    return [round(base + i * step, 10) for i in range(-10, 15)]


# ─── Taker Flow (CVD) ─────────────────────────────────────────────────────────
def taker_flow_forensics(symbol: str, period: str = "15m", limit: int = 24) -> dict:
    """
    Taker buy/sell ratio + CVD trend.
    Ratio > 1.2 = buyers aggressive
    Ratio < 0.8 = sellers aggressive
    """
    data = fetch(
        f"{BASE}/futures/data/takerlongshortRatio?symbol={symbol}&period={period}&limit={limit}",
        ttl=15
    )
    if not data or not isinstance(data, list):
        return {"error": "no data"}

    ratios    = [float(d["buySellRatio"]) for d in data]
    buy_vols  = [float(d.get("buyVol", 0)) for d in data]
    sell_vols = [float(d.get("sellVol", 0)) for d in data]

    # CVD: Cumulative Volume Delta
    cvd = []
    running = 0.0
    for b, s in zip(buy_vols, sell_vols):
        running += (b - s)
        cvd.append(round(running / 1e6, 2))

    avg_ratio   = sum(ratios) / len(ratios) if ratios else 1.0
    last_ratio  = ratios[-1] if ratios else 1.0
    avg_3p      = sum(ratios[-3:]) / 3 if len(ratios) >= 3 else last_ratio

    # Trend: last 3 periods vs previous 3
    if len(ratios) >= 6:
        trend = "RISING" if avg_3p > sum(ratios[-6:-3]) / 3 else "FALLING"
    else:
        trend = "UNKNOWN"

    if last_ratio > 1.2:
        state = "BUYER_AGGRESSIVE"
    elif last_ratio > 1.05:
        state = "BUYER_DOM"
    elif last_ratio < 0.8:
        state = "SELLER_AGGRESSIVE"
    elif last_ratio < 0.95:
        state = "SELLER_DOM"
    else:
        state = "NEUTRAL"

    # Net flow last 6 periods
    net_flow_6 = sum(buy_vols[-6:]) - sum(sell_vols[-6:])

    return {
        "last": round(last_ratio, 3),
        "avg_24": round(avg_ratio, 3),
        "avg_3": round(avg_3p, 3),
        "trend": trend,
        "state": state,
        "net_flow_6_M": round(net_flow_6 / 1e6, 2),
        "cvd": cvd[-12:],
        "history": [round(r, 3) for r in ratios[-12:]],
    }


# ─── Whale Trade Detection ────────────────────────────────────────────────────
def whale_forensics(symbol: str, current_price: float) -> dict:
    """
    Detect whale activity from aggTrades.
    Threshold dynamic: 0.1% of 24h quote volume.
    """
    # Get 24h volume to set dynamic whale threshold
    ticker = fetch(f"{BASE}/fapi/v1/ticker/24hr?symbol={symbol}", ttl=1)
    vol24  = float(ticker.get("quoteVolume", 0)) if ticker else 0

    # Dynamic threshold: trade > 0.05% of 24h vol = whale
    dyn_threshold_usdt = vol24 * 0.0005
    # Clamp: min $10K, max $500K
    whale_threshold_usdt = max(10_000, min(500_000, dyn_threshold_usdt))

    # Fetch recent trades
    trades = fetch(f"{BASE}/fapi/v1/aggTrades?symbol={symbol}&limit=500", ttl=2)
    if not trades:
        return {"error": "no data", "whale_threshold_usdt": whale_threshold_usdt}

    buy_vol  = sum(float(t["q"]) for t in trades if not t["m"])
    sell_vol = sum(float(t["q"]) for t in trades if t["m"])
    total    = buy_vol + sell_vol
    buy_pct  = buy_vol / total * 100 if total else 50

    # Whale orders (above dynamic threshold)
    w_buys  = [(float(t["p"]), float(t["q"]))
               for t in trades if not t["m"]
               and float(t["q"]) * float(t["p"]) >= whale_threshold_usdt]
    w_sells = [(float(t["p"]), float(t["q"]))
               for t in trades if t["m"]
               and float(t["q"]) * float(t["p"]) >= whale_threshold_usdt]

    w_buy_v  = sum(q for _, q in w_buys)
    w_sell_v = sum(q for _, q in w_sells)
    w_ratio  = w_buy_v / (w_buy_v + w_sell_v) * 100 \
               if (w_buy_v + w_sell_v) > 0 else 50

    # Whale sentiment
    if w_ratio > 65:
        w_state = "WHALE_ACCUMULATE"
    elif w_ratio < 35:
        w_state = "WHALE_DISTRIBUTE"
    else:
        w_state = "WHALE_NEUTRAL"

    # Top whale trades
    all_whale = ([(p, q, "BUY")  for p, q in w_buys] +
                 [(p, q, "SELL") for p, q in w_sells])
    top_whale = sorted(all_whale, key=lambda x: x[1] * x[0], reverse=True)[:5]

    return {
        "buy_pct": round(buy_pct, 1),
        "sell_pct": round(100 - buy_pct, 1),
        "whale_threshold_usdt": round(whale_threshold_usdt, 0),
        "whale_count": {"buy": len(w_buys), "sell": len(w_sells)},
        "whale_vol": {"buy": round(w_buy_v, 0), "sell": round(w_sell_v, 0)},
        "whale_ratio": round(w_ratio, 1),
        "whale_state": w_state,
        "top_trades": [
            {"price": p, "qty": round(q, 0),
             "usdt": round(p * q, 0), "side": side}
            for p, q, side in top_whale
        ],
    }


# ─── Open Interest ────────────────────────────────────────────────────────────
def oi_forensics(symbol: str) -> dict:
    """OI current + 24H trend analysis."""
    oi_now  = fetch(f"{BASE}/fapi/v1/openInterest?symbol={symbol}", ttl=15)
    oi_hist = fetch(
        f"{BASE}/futures/data/openInterestHist?symbol={symbol}&period=1h&limit=24",
        ttl=15
    )
    if not oi_now:
        return {}

    curr_oi = float(oi_now.get("openInterest", 0))

    if oi_hist and isinstance(oi_hist, list) and len(oi_hist) >= 4:
        vals = [float(x["sumOpenInterest"]) for x in oi_hist]
        chg_1h  = (vals[-1] - vals[-2]) / vals[-2] * 100 if len(vals) >= 2 else 0
        chg_6h  = (vals[-1] - vals[-7]) / vals[-7] * 100 if len(vals) >= 7 else 0
        chg_24h = (vals[-1] - vals[0])  / vals[0]  * 100 if vals[0] else 0

        # OI + Price interpretation (master plan table)
        # Needs current price trend — approximated from 1h OI timestamps
        if chg_1h > 2 and chg_6h > 0:
            oi_signal = "FRESH_LONGS"     # OI up + price likely up = trending
        elif chg_1h > 2 and chg_6h < 0:
            oi_signal = "SHORT_SQUEEZE_SETUP"  # OI up + price down = new shorts
        elif chg_1h < -2:
            oi_signal = "DELEVERAGING"    # OI falling = positions closing
        else:
            oi_signal = "STABLE"
    else:
        vals, chg_1h, chg_6h, chg_24h = [], 0, 0, 0
        oi_signal = "UNKNOWN"

    return {
        "current": round(curr_oi, 0),
        "chg_1h": round(chg_1h, 2),
        "chg_6h": round(chg_6h, 2),
        "chg_24h": round(chg_24h, 2),
        "signal": oi_signal,
        "history": [round(v, 0) for v in vals[-12:]],
    }


# ─── Funding Rate ─────────────────────────────────────────────────────────────
def funding_forensics(symbol: str) -> dict:
    """
    Funding rate analysis.
    Negative = shorts pay longs = bullish (fear = opportunity per master plan)
    """
    pr = fetch(f"{BASE}/fapi/v1/premiumIndex?symbol={symbol}", ttl=15)
    if not pr:
        return {}

    rate  = float(pr.get("lastFundingRate", 0)) * 100
    next_ts = pr.get("nextFundingTime", 0)
    annual  = rate * 3 * 365

    if rate < -0.10:
        state = "EXTREME_NEGATIVE"   # Max fear = best entry zone!
        color = "green"
    elif rate < -0.03:
        state = "NEGATIVE_STRONG"    # Shorts paying heavily
        color = "green"
    elif rate < 0:
        state = "NEGATIVE_MILD"      # Mild bullish bias
        color = "green"
    elif rate < 0.05:
        state = "NEUTRAL"
        color = "gray"
    elif rate < 0.10:
        state = "POSITIVE_MILD"      # Longs paying
        color = "orange"
    elif rate < 0.30:
        state = "POSITIVE_HIGH"      # Market overcrowded long
        color = "red"
    else:
        state = "EXTREME_POSITIVE"   # Euphoria — distribution zone!
        color = "red"

    next_str = ""
    if next_ts:
        next_dt = datetime.fromtimestamp(next_ts / 1000, tz=WIB)
        next_str = next_dt.strftime("%H:%M WIB")

    return {
        "rate": round(rate, 4),
        "annual_equiv": round(annual, 1),
        "state": state,
        "color": color,
        "next_funding": next_str,
        "daily_cost_long": round(rate * 3, 4),  # 3 periods/day
    }


# ─── Long/Short Ratio ─────────────────────────────────────────────────────────
def ls_ratio_forensics(symbol: str) -> dict:
    """
    Macro Sentiment: Global vs Top Trader (Whale) L/S Ratios.
    Uses 5m granularity for sniper-grade responsiveness.
    """
    # 1. Global Account Ratio (Retail + Everyone)
    ls_global = fetch(
        f"{BASE}/futures/data/globalLongShortAccountRatio?symbol={symbol}&period=5m&limit=12",
        ttl=15
    )
    
    # 2. Top Trader Account Ratio (The Whales)
    ls_top = fetch(
        f"{BASE}/futures/data/topLongShortAccountRatio?symbol={symbol}&period=5m&limit=12",
        ttl=15
    )

    if not ls_global or not isinstance(ls_global, list):
        return {"ratio": 1.0, "whale_ratio": 1.0, "signal": "UNKNOWN"}

    curr_g = ls_global[-1] if ls_global else {}
    ratio_g = float(curr_g.get("longShortRatio", 1.0))
    # Binance API returns longAccount as a decimal (e.g., 0.382). Multiply by 100 to get percentage.
    long_pct_g = float(curr_g.get("longAccount", 0.5)) * 100.0
    
    # Whale processing
    ratio_t = 1.0
    long_pct_t = 50.0
    if ls_top and isinstance(ls_top, list) and ls_top:
        curr_t = ls_top[-1]
        ratio_t = float(curr_t.get("longShortRatio", 1.0))
        long_pct_t = float(curr_t.get("longAccount", 0.5)) * 100.0

    # Trend detection (5m vs 30m ago)
    trend = "STABLE"
    if len(ls_global) >= 6:
        prev_ratio = float(ls_global[-6].get("longShortRatio", ratio_g))
        trend = "LONGS_INCREASING" if ratio_g > prev_ratio else "SHORTS_INCREASING"

    # Institutional Signal
    # If Whales are LONG (ratio_t > 1.3) but Global is SHORT (ratio_g < 0.9) = BULLISH ABSORPTION
    if ratio_t > 1.3 and ratio_g < 0.9:
        signal = "INSTITUTIONAL_ACCUMULATION"
    elif ratio_t < 0.7 and ratio_g > 1.1:
        signal = "INSTITUTIONAL_DISTRIBUTION"
    elif long_pct_t > 60:
        signal = "WHALE_LONG_BIAS"
    elif long_pct_t < 40:
        signal = "WHALE_SHORT_BIAS"
    else:
        signal = "BALANCED"

    return {
        "ratio": round(ratio_g, 3),
        "long_pct": round(long_pct_g, 1),
        "whale_ratio": round(ratio_t, 3),
        "whale_long_pct": round(long_pct_t, 1),
        "trend": trend,
        "signal": signal
    }



# ─── Fake Pump / Dump Detector ────────────────────────────────────────────────
def detect_fake_move(
    klines_15m: list,
    current_price: float,
    oi_data: dict,
    taker_data: dict,
    funding_rate: float,
    is_weekend: bool,
    ob_data: dict,
    whale_data: dict,
) -> dict:
    """
    Detect fake pump/dump signals per Pippin Master Plan.
    Combines: volume vs price, OI, taker flow, weekend anomaly.
    """
    signals  = []
    fake_score = 0

    if not klines_15m or len(klines_15m) < 10:
        return {"verdict": "UNKNOWN", "score": 0, "signals": []}

    # ── Volume analysis ──────────────────────────────────────────────────────
    recent_qvols = [float(k[7]) if len(k) > 7 else float(k[5]) for k in klines_15m[-25:]]
    avg_vol = sum(recent_qvols[:-1]) / max(len(recent_qvols) - 1, 1)
    curr_vol = recent_qvols[-1]
    vol_ratio = curr_vol / avg_vol if avg_vol > 0 else 1.0

    # Price move in last 3 candles
    c_now  = float(klines_15m[-1][4])
    c_3ago = float(klines_15m[-4][4]) if len(klines_15m) >= 4 else c_now
    move_3c = (c_now - c_3ago) / c_3ago * 100 if c_3ago else 0

    # ── Fake Pump checks ────────────────────────────────────────────────────
    if move_3c > 3.0 and vol_ratio < 0.4:
        signals.append({
            "type": "FAKE_PUMP_LOW_VOL",
            "msg": f"Pump +{move_3c:.1f}% tapi volume HANYA {vol_ratio:.2f}x — JEBAKAN BANDAR!",
            "severity": "HIGH"
        })
        fake_score += 3

    if move_3c > 2.5 and is_weekend:
        signals.append({
            "type": "WEEKEND_TRAP",
            "msg": f"Pump {move_3c:.1f}% di weekend — likuiditas tipis, mudah dimanipulasi!",
            "severity": "HIGH"
        })
        fake_score += 2

    # OI not rising during pump = short cover, not fresh longs
    oi_1h_chg = oi_data.get("chg_1h", 0)
    if move_3c > 2.0 and oi_1h_chg < 0.5:
        signals.append({
            "type": "SHORT_COVER_RALLY",
            "msg": "Harga naik tapi OI tidak naik — SHORT COVER bukan long baru, rally tidak sustainable.",
            "severity": "MEDIUM"
        })
        fake_score += 2

    # Taker sell during pump = distribution
    t_last = taker_data.get("last", 1.0)
    if move_3c > 2.0 and t_last < 0.95:
        signals.append({
            "type": "DISTRIBUTION",
            "msg": "Harga naik tapi taker SELL dominant — bandar distribusi di balik pump!",
            "severity": "HIGH"
        })
        fake_score += 3

    # Sell wall incoming during pump
    if ob_data and ob_data.get("state") in ("STRONG_ASK", "ASK_DOM") and move_3c > 1.5:
        signals.append({
            "type": "SELL_WALL_CEILING",
            "msg": "Tembok JUAL besar di atas harga saat pump — bisa berhenti tiba-tiba!",
            "severity": "MEDIUM"
        })
        fake_score += 1

    # Funding extreme positive during pump = euphoria risk
    if move_3c > 3 and funding_rate > 0.08:
        signals.append({
            "type": "EUPHORIA_PUMP",
            "msg": f"Pump + funding tinggi ({funding_rate:.3f}%) — market terlalu greedy, reversal imminent!",
            "severity": "HIGH"
        })
        fake_score += 2

    # ── Fake Dump / Shakeout checks ──────────────────────────────────────────
    if move_3c < -2.5 and vol_ratio < 0.4:
        signals.append({
            "type": "FAKE_DUMP_SHAKEOUT",
            "msg": f"Dump {move_3c:.1f}% tapi volume rendah ({vol_ratio:.2f}x) — SHAKEOUT! Ini bukan distribusi real.",
            "severity": "INFO"
        })
        fake_score -= 2  # Negative = bullish context

    if move_3c < -2.0 and oi_1h_chg < -3:
        signals.append({
            "type": "LIQUIDATION_CASCADE",
            "msg": "Dump + OI turun tajam = LONG KE-LIKUIDASI — tunggu stabilisasi dulu!",
            "severity": "HIGH"
        })
        fake_score += 3

    if move_3c < -2.0 and funding_rate < -0.05:
        signals.append({
            "type": "OVERSOLD_SHAKEOUT",
            "msg": f"Dump tapi funding NEGATIF ({funding_rate:.3f}%) — shorts yang bayar, squeeze akan terjadi setelah ini.",
            "severity": "INFO"
        })
        fake_score -= 2

    # Whale absorb on dip = smart money loading
    if whale_data:
        w_ratio = whale_data.get("whale_ratio", 50)
        if w_ratio > 65 and move_3c < -1.5:
            signals.append({
                "type": "WHALE_ABSORB_DIP",
                "msg": f"Whale BELI AGRESIF ({w_ratio:.0f}%) saat harga turun — smart money akumulasi!",
                "severity": "INFO"
            })
            fake_score -= 2

    # ── Verdict ──────────────────────────────────────────────────────────────
    if fake_score >= 6:
        verdict = "DEFINITE_FAKE"
    elif fake_score >= 4:
        verdict = "LIKELY_FAKE"
    elif fake_score >= 2:
        verdict = "SUSPICIOUS"
    elif fake_score <= -4:
        verdict = "ORGANIC_DIP_SHAKEOUT"
    elif fake_score <= -2:
        verdict = "LIKELY_SHAKEOUT"
    else:
        verdict = "ORGANIC"

    return {
        "verdict": verdict,
        "score": fake_score,
        "move_3c_pct": round(move_3c, 2),
        "vol_ratio": round(vol_ratio, 2),
        "is_weekend": is_weekend,
        "signals": signals,
    }


# ─── Selling Climax Detection ─────────────────────────────────────────────────
def detect_selling_climax(klines_15m: list, current_price: float) -> dict:
    """
    Selling Climax = volume spike > 3x avg + price drop > 4% + rapid recovery > 1.5%
    """
    if not klines_15m or len(klines_15m) < 10:
        return {"is_selling_climax": False}

    closes = [float(k[4]) for k in klines_15m]
    lows = [float(k[3]) for k in klines_15m]
    vols = [float(k[7]) if len(k) > 7 else float(k[5]) for k in klines_15m]

    curr_vol = vols[-1]
    avg_vol = sum(vols[:-1]) / max(len(vols) - 1, 1)
    vol_ratio = curr_vol / avg_vol if avg_vol > 0 else 1.0

    # Local high before the dump
    local_high = max(closes[-10:])
    
    # Lowest point recently
    recent_low = min(lows[-3:])

    drop_pct = (local_high - recent_low) / local_high * 100 if local_high else 0
    recovery_pct = (current_price - recent_low) / recent_low * 100 if recent_low else 0

    is_climax = vol_ratio > 3.0 and drop_pct > 4.0 and recovery_pct > 1.5

    return {
        "is_selling_climax": is_climax,
        "vol_ratio": round(vol_ratio, 2),
        "drop_pct": round(drop_pct, 2),
        "recovery_pct": round(recovery_pct, 2)
    }


def detect_m_pattern(klines_15m: list, srsi_1h_k: float, atr_pct: float = 0.001) -> dict:
    """
    M-Pattern Detection (v20.1.8 - DNA Adaptive)
    Detects Double Top distribution where 2 peaks occur within a dynamic
    proximity threshold based on coin's ATR DNA.
    """
    if not klines_15m or len(klines_15m) < 24:
        return {"detected": False}

    # DNA-Aware Proximity: Scale tolerance by volatility (min 0.5%, max 3.0%)
    # Baseline: 0.1% ATR = 1.0% proximity. 
    dna_threshold = max(0.005, min(0.03, (atr_pct / 0.001) * 0.01))

    highs = [float(k[2]) for k in klines_15m[-24:]]
    lows = [float(k[3]) for k in klines_15m[-24:]]
    closes = [float(k[4]) for k in klines_15m[-24:]]
    vols = [float(k[7]) if len(k) > 7 else float(k[5]) for k in klines_15m[-24:]]
    
    avg_vol = sum(vols[:-12]) / max(len(vols)-12, 1) # Avg of older candles for baseline
    
    # 1. Find local peaks
    peaks = [] # list of (index, price)
    for i in range(1, len(highs) - 1):
        if highs[i] > highs[i-1] and highs[i] > highs[i+1]:
            peaks.append((i, highs[i]))
            
    if len(peaks) < 2:
        return {"detected": False}
        
    # 2. Iterate pairs of peaks to find M
    for i in range(len(peaks) - 1, 0, -1):
        p2_idx, p2_val = peaks[i]
        for j in range(i - 1, -1, -1):
            p1_idx, p1_val = peaks[j]
            
            # Distance check: peaks should not be too close or too far (v20.1.7 - Tightened)
            dist = p2_idx - p1_idx
            if dist < 5 or dist > 20:
                continue

            # Proximity check: peaks must be within DNA threshold
            diff = abs(p1_val - p2_val) / max(p1_val, p2_val)
            if diff <= dna_threshold:
                # Found similar peaks. Find neckline between them
                neckline_val = min(lows[p1_idx:p2_idx+1])
                
                # Confirmation: price broke below neckline
                curr_price = closes[-1]
                if curr_price < neckline_val:
                    # Check volume on breakdown (last 2 candles)
                    breakdown_vol = max(vols[-1], vols[-2])
                    if breakdown_vol > avg_vol * 1.5:
                        return {
                            "detected": True,
                            "peak1": round(p1_val, 8),
                            "peak2": round(p2_val, 8),
                            "neckline": round(neckline_val, 8),
                            "dna_threshold": round(dna_threshold, 4),
                            "breakdown_confirmed": True,
                            "is_distribution": srsi_1h_k > 80
                        }
                        
    return {"detected": False}


def detect_w_pattern(klines_15m: list, srsi_1h_k: float, atr_pct: float = 0.001) -> dict:
    """
    W-Pattern Detection (v20.1.8 - DNA Adaptive)
    Detects Double Bottom accumulation with dynamic proximity based on ATR DNA.
    """
    if not klines_15m or len(klines_15m) < 24:
        return {"detected": False}

    # DNA-Aware Proximity: Scale tolerance by volatility (min 0.5%, max 3.0%)
    dna_threshold = max(0.005, min(0.03, (atr_pct / 0.001) * 0.01))

    highs = [float(k[2]) for k in klines_15m[-24:]]
    lows = [float(k[3]) for k in klines_15m[-24:]]
    closes = [float(k[4]) for k in klines_15m[-24:]]
    vols = [float(k[7]) if len(k) > 7 else float(k[5]) for k in klines_15m[-24:]]
    
    avg_vol = sum(vols[:-12]) / max(len(vols)-12, 1)
    
    # 1. Find local troughs (minima)
    troughs = [] # list of (index, price)
    for i in range(1, len(lows) - 1):
        if lows[i] < lows[i-1] and lows[i] < lows[i+1]:
            troughs.append((i, lows[i]))
            
    if len(troughs) < 2:
        return {"detected": False}
        
    # 2. Iterate pairs of troughs to find W
    for i in range(len(troughs) - 1, 0, -1):
        t2_idx, t2_val = troughs[i]
        for j in range(i - 1, -1, -1):
            t1_idx, t1_val = troughs[j]
            
            # Distance check: troughs should not be too close or too far (v20.1.7 - Tightened)
            dist = t2_idx - t1_idx
            if dist < 5 or dist > 20:
                continue

            # Proximity check: troughs must be within DNA threshold
            diff = abs(t1_val - t2_val) / max(t1_val, t2_val)
            if diff <= dna_threshold:
                # Found similar troughs. Find neckline between them (highest high)
                neckline_val = max(highs[t1_idx:t2_idx+1])
                
                # Confirmation: price broke above neckline
                curr_price = closes[-1]
                if curr_price > neckline_val:
                    # Check volume on breakout
                    breakout_vol = max(vols[-1], vols[-2])
                    if breakout_vol > avg_vol * 1.5:
                        return {
                            "detected": True,
                            "trough1": round(t1_val, 8),
                            "trough2": round(t2_val, 8),
                            "neckline": round(neckline_val, 8),
                            "dna_threshold": round(dna_threshold, 4),
                            "breakout_confirmed": True,
                            "is_accumulation": srsi_1h_k < 20
                        }
                        
    return {"detected": False}


# ─── Failed Breakout / Trap Detection ─────────────────────────────────────────
def detect_failed_breakout(klines_15m: list, atr_pct: float = 0.001) -> dict:
    """
    Failed Breakout (Trap) Detection (v20.5.1)
    Distribution Divergence: price broke above range high then reversed below → SHORT signal.
    Accumulation Divergence: price broke below range low then reversed above → LONG signal.
    Highest-probability scalp setup — trapped retail creates directional fuel.
    """
    if not klines_15m or len(klines_15m) < 48:
        return {"detected": False}

    candles = klines_15m[-48:]
    highs = [float(k[2]) for k in candles]
    lows = [float(k[3]) for k in candles]
    closes = [float(k[4]) for k in candles]
    vols = [float(k[7]) if len(k) > 7 else float(k[5]) for k in candles]

    # Range from candles [0:-5], last 5 used for breakout detection
    range_high = max(highs[:-5])
    range_low = min(lows[:-5])
    avg_vol = sum(vols[:-5]) / max(len(vols) - 5, 1)
    curr_close = closes[-1]

    recent_highs = highs[-5:]
    recent_lows = lows[-5:]
    recent_vols = vols[-5:]

    # DNA-adaptive: minimum breakout threshold to filter noise
    break_thresh = max(0.001, atr_pct * 0.3)

    # ── DISTRIBUTION DIVERGENCE: broke above range_high, reversed below ──
    broke_above = any(h > range_high * (1 + break_thresh) for h in recent_highs)
    if broke_above and curr_close < range_high:
        trap_high = max(recent_highs)
        bi = recent_highs.index(trap_high)
        if recent_vols[bi] > avg_vol * 1.2:
            return {
                "detected": True, "type": "DISTRIBUTION_DIVERGENCE", "direction": "SHORT",
                "trap_level": round(range_high, 8),
                "trap_peak": round(trap_high, 8),
                "current": round(curr_close, 8),
                "dist_pct": round((range_high - curr_close) / range_high * 100, 2),
                "vol_ratio": round(recent_vols[bi] / avg_vol, 2),
            }

    # ── ACCUMULATION DIVERGENCE: broke below range_low, reversed above ──
    broke_below = any(l < range_low * (1 - break_thresh) for l in recent_lows)
    if broke_below and curr_close > range_low:
        trap_low = min(recent_lows)
        bi = recent_lows.index(trap_low)
        if recent_vols[bi] > avg_vol * 1.2:
            return {
                "detected": True, "type": "ACCUMULATION_DIVERGENCE", "direction": "LONG",
                "trap_level": round(range_low, 8),
                "trap_peak": round(trap_low, 8),
                "current": round(curr_close, 8),
                "dist_pct": round((curr_close - range_low) / range_low * 100, 2),
                "vol_ratio": round(recent_vols[bi] / avg_vol, 2),
            }

    return {"detected": False}


# ─── Dump Alert (for post-entry protection) ───────────────────────────────────
def dump_alert(
    funding_rate: float,
    taker_data: dict,
    oi_data: dict,
    climax_data: dict,
    srsi_15m_k: float,
    srsi_1h_k: float,
    srsi_4h_k: float,
) -> dict:
    """
    Post-entry dump risk assessment dengan context chain.
    Setiap alert menyertakan: data mentah + interpretasi + implikasi untuk long setup.
    """
    alerts = []
    risk_score = 0
    context_chain = []  # Rangkaian alasan yang bisa ditampilkan ke user

    if climax_data and climax_data.get("is_selling_climax"):
        msg = f"🟢 SELLING CLIMAX DETECTED: Drop {climax_data['drop_pct']:.1f}% + Vol {climax_data['vol_ratio']:.1f}x — INSTITUSI MENYERAP RETAIL PANIC!"
        alerts.append(msg)
        context_chain.append({
            "factor": "Selling Climax", 
            "value": "DETECTED",
            "context_type": "CAPITULATION",
            "meaning": "Paus menyerok! Kepanikan sudah mencapai puncaknya.",
            "action": "OPPORTUNITY — Cari setup DCA/Entry di Support terdekat"
        })
        risk_score -= 8  # Safe, reduces overall risk rating

    t_last = taker_data.get("last", 1.0)
    oi_1h  = oi_data.get("chg_1h", 0)
    oi_24h = oi_data.get("chg_24h", 0)

    # ── Funding Rate ─────────────────────────────────────────────────────────
    if funding_rate > 0.30:
        msg = f"🔴 Funding +{funding_rate:.3f}% (EKSTREM POSITIF) — pasar euforia, longs bayar shorts. RED FLAG EXIT!"
        alerts.append(msg)
        context_chain.append({"factor": "Funding", "value": f"+{funding_rate:.3f}%",
                               "meaning": "Terlalu banyak long → tekanan jual akan muncul",
                               "action": "Pertimbangkan partial exit"})
        risk_score += 5
    elif funding_rate > 0.10:
        msg = f"🔴 Funding +{funding_rate:.3f}% (tinggi) — longs bayar mahal, tekanan jual meningkat"
        alerts.append(msg)
        context_chain.append({"factor": "Funding", "value": f"+{funding_rate:.3f}%",
                               "meaning": "Market overcrowded long",
                               "action": "Kurangi size, pasang TP lebih cepat"})
        risk_score += 3
    elif funding_rate > 0.05:
        alerts.append(f"⚠️ Funding +{funding_rate:.3f}% (moderat) — monitor, belum bahaya")
        risk_score += 1
    elif funding_rate < -0.03:
        context_chain.append({"factor": "Funding", "value": f"{funding_rate:.3f}%",
                               "meaning": "Shorts bayar longs → Fear zone = peluang",
                               "action": "Tahan posisi, ini zona DCA ideal"})

    # ── Taker Flow + OI Cross-Analysis ───────────────────────────────────────
    # KUNCI: Taker sell agresif bisa CAPITULATION (bagus) atau DISTRIBUTION (bahaya)
    if t_last < 0.80:
        # Cross-analyze dengan OI untuk tentukan konteks
        if oi_1h < -2:
            # Taker sell + OI turun = long liquidation cascade = CAPITULATION
            # Setelah cascade selesai, bounce cepat terjadi (per master plan)
            ctx = f"OI -{abs(oi_1h):.1f}%/1h → ini LONG KE-LIKUIDASI (capitulation)"
            meaning = "Setelah cascade selesai → bounce. Tahan posisi jika di support."
            action = "TAHAN — ini panic exit, bukan distribusi. Setup DCA jika di S1/S2."
            ctx_type = "CAPITULATION"
        elif oi_1h > 2:
            # Taker sell + OI naik = short baru masuk = DISTRIBUTION
            ctx = f"OI +{oi_1h:.1f}%/1h → SHORT BARU masuk (distribusi)"
            meaning = "Smart money SHORT, bukan retail panic. Lebih berbahaya."
            action = "HATI-HATI — jangan add posisi dulu. Tunggu OI stabil."
            ctx_type = "DISTRIBUTION"
        else:
            ctx = f"OI {oi_1h:+.1f}%/1h → sell biasa tanpa lonjakan OI"
            meaning = "Tekanan jual normal, bukan sistemik."
            action = "Monitor saja. Belum perlu aksi."
            ctx_type = "ORGANIC_SELL"

        msg = f"🔴 TAKER: {t_last:.2f} (sell agresif) — {ctx}"
        alerts.append(msg)
        context_chain.append({
            "factor": "Taker Flow",
            "value": f"{t_last:.2f}",
            "context_type": ctx_type,
            "meaning": meaning,
            "action": action
        })
        risk_score += 3 if ctx_type == "DISTRIBUTION" else 1  # Capitulation lebih aman

    elif t_last < 0.90:
        alerts.append(f"⚠️ Taker: {t_last:.2f} — mengarah sell, watch closely")
        risk_score += 1

    # ── OI Standalone ────────────────────────────────────────────────────────
    if oi_1h < -3 and t_last >= 0.80:  # Already handled above if taker sell
        alerts.append(f"🔴 OI -{abs(oi_1h):.1f}%/1h — posisi ditutup massal / long liquidation!")
        context_chain.append({"factor": "OI 1H", "value": f"{oi_1h:+.1f}%",
                               "meaning": "Long dibersihkan → setelah bersih, bounce mungkin",
                               "action": "Tunggu OI stabil sebelum DCA"})
        risk_score += 3
    if oi_24h < -10:
        alerts.append(f"🔴 OI {oi_24h:.1f}% dalam 24H — smart money menutup posisi besar")
        risk_score += 2

    # OI naik + taker sell = short baru
    if oi_1h > 3 and t_last < 0.90:
        alerts.append(f"⚠️ OI +{oi_1h:.1f}% + taker sell = SHORT BARU masuk, potensi dump berlanjut")
        risk_score += 2

    # ── StochRSI Overbought ───────────────────────────────────────────────────
    if srsi_4h_k > 85:
        alerts.append(f"🔴 SRSI 4H: K={srsi_4h_k:.0f} (OVERBOUGHT >85) — koreksi 4H imminent")
        context_chain.append({"factor": "StochRSI 4H", "value": f"K={srsi_4h_k:.0f}",
                               "meaning": "Momentum 4H exhausted",
                               "action": "Pasang TP, jangan tambah posisi"})
        risk_score += 2
    elif srsi_1h_k > 88:
        alerts.append(f"⚠️ SRSI 1H: K={srsi_1h_k:.0f} (overbought) — cooling down jangka pendek")
        risk_score += 1
    if srsi_15m_k > 92:
        alerts.append(f"⚠️ SRSI 15M: K={srsi_15m_k:.0f} (sangat overbought) — pullback teknikal mungkin")
        risk_score += 1

    if climax_data and climax_data.get("is_selling_climax"):
        level = "CAPITULATION"
    else:
        level = (
            "CRITICAL" if risk_score >= 8 else
            "HIGH"     if risk_score >= 5 else
            "WARNING"  if risk_score >= 3 else
            "CAUTION"  if risk_score >= 1 else
            "CLEAR"
        )

    return {
        "level": level,
        "score": risk_score,
        "alerts": alerts,
        "context_chain": context_chain,  # Detail reasoning untuk UI display
    }


# ─── Weekend Anomaly ──────────────────────────────────────────────────────────
def weekend_check(klines_15m: list) -> dict:
    """Detect weekend thin liquidity anomalies."""
    now = datetime.now(WIB)
    is_weekend = now.weekday() >= 5  # Sat=5, Sun=6

    if not klines_15m or len(klines_15m) < 24:
        return {"is_weekend": is_weekend, "anomaly": False}

    recent_vols = [float(k[7]) if len(k) > 7 else float(k[5]) for k in klines_15m[-97:]]
    curr_vol    = recent_vols[-1]
    avg_vol     = sum(recent_vols[:-1]) / max(len(recent_vols) - 1, 1)
    vol_ratio   = curr_vol / avg_vol if avg_vol else 1

    price_chg = abs(float(klines_15m[-1][4]) - float(klines_15m[-1][1])) / \
                float(klines_15m[-1][1]) * 100 if float(klines_15m[-1][1]) else 0

    anomaly = is_weekend and price_chg > 0.8 and vol_ratio < 0.4

    return {
        "is_weekend": is_weekend,
        "vol_ratio": round(vol_ratio, 2),
        "price_chg_15m": round(price_chg, 2),
        "anomaly": anomaly,
        "warning": "🚨 WEEKEND + GERAK TINGGI + VOLUME RENDAH = LIKELY MANIPULATION!" if anomaly else None,
    }


# ─── Squeeze Proximity ────────────────────────────────────────────────────────
def squeeze_forensics(ls_ratio_data: dict, fund_data: dict, taker_data: dict, oi_data: dict) -> dict:
    """
    Menghitung probabilitas pergerakan Squeeze (capitulation/trap).
    Dipindahkan dari client-side UI agar bisa di-log oleh server secara background.
    """
    ls = float(ls_ratio_data.get("ratio", 1))
    fr = float(fund_data.get("rate", 0))
    trend = taker_data.get("trend", "STABLE")
    oi1h = float(oi_data.get("chg_1h", 0))
    oi24h = float(oi_data.get("chg_24h", 0))

    # ── LONG SQUEEZE SCORE (Potensi dump untuk me-liquidate Longs)
    long_score = 0
    if ls > 1.8: long_score += 35
    elif ls > 1.5: long_score += 20
    elif ls > 1.2: long_score += 10
    
    if fr > 0.07: long_score += 25
    elif fr > 0.01: long_score += 12
    
    if trend == 'FALLING': long_score += 20
    
    if oi1h > 1.0: long_score += 20
    elif oi24h > 5: long_score += 10

    # ── SHORT SQUEEZE SCORE (Potensi pump untuk me-liquidate Shorts)
    short_score = 0
    if ls < 0.7: short_score += 35
    elif ls < 0.85: short_score += 20
    elif ls < 1.0: short_score += 10
    
    if fr < -0.03: short_score += 25
    elif fr < 0: short_score += 12
    
    if trend == 'RISING': short_score += 20
    
    if oi1h > 1.0: short_score += 20
    elif oi24h > 5: short_score += 10

    long_score = min(long_score, 100)
    short_score = min(short_score, 100)

    # Label tagging
    if long_score >= 70: long_tag = 'DANGER'
    elif long_score >= 45: long_tag = 'WATCH'
    else: long_tag = 'LOW'

    if short_score >= 70: short_tag = 'DANGER'
    elif short_score >= 45: short_tag = 'WATCH'
    else: short_tag = 'LOW'

    return {
        "long_score": long_score,
        "long_tag": long_tag,
        "short_score": short_score,
        "short_tag": short_tag,
    }


# ─── Wyckoff Phase Detection ──────────────────────────────────────────────────
def detect_wyckoff_phase(klines_15m: list, klines_1h: list, climax_data: dict) -> dict:
    """
    Detects Wyckoff accumulation phases (A–E) based on price structure,
    volume, and OI context from available kline data.

    Phase A = Selling Climax + Automatic Rally (SC + AR)
    Phase B = Sideways accumulation (price ranging, volume declining)
    Phase C = Spring / Last Shakeout (price dips below range low + recovers)
    Phase D = Sign of Strength — breakout above range high with volume
    Phase E = Markup — sustained uptrend above Phase D breakout
    """
    _no_data = {"phase": "UNKNOWN", "is_spring": False, "confidence": 0.0, "detail": "insufficient data"}

    if not klines_15m or len(klines_15m) < 30:
        return _no_data
    if not klines_1h or len(klines_1h) < 20:
        return _no_data

    closes_15m = [float(k[4]) for k in klines_15m]
    highs_15m  = [float(k[2]) for k in klines_15m]
    lows_15m   = [float(k[3]) for k in klines_15m]
    vols_15m   = [float(k[7]) if len(k) > 7 else float(k[5]) for k in klines_15m]

    closes_1h  = [float(k[4]) for k in klines_1h]
    highs_1h   = [float(k[2]) for k in klines_1h]
    lows_1h    = [float(k[3]) for k in klines_1h]
    vols_1h    = [float(k[7]) if len(k) > 7 else float(k[5]) for k in klines_1h]

    curr_price = closes_15m[-1]
    avg_vol_15m = sum(vols_15m[:-1]) / max(len(vols_15m) - 1, 1)

    # ── Phase A: Selling Climax ──────────────────────────────────────────────
    # SC = volume spike + price drop + recovery (already computed)
    is_sc = climax_data.get("is_selling_climax", False) if climax_data else False

    # ── Define Trading Range (last 40 candles on 15m ≈ 10h) ─────────────────
    range_candles = closes_15m[-40:]
    range_high = max(range_candles)
    range_low  = min(range_candles)
    range_width_pct = (range_high - range_low) / range_low * 100 if range_low else 0

    # Current position within range
    pos_in_range = (curr_price - range_low) / (range_high - range_low) if (range_high - range_low) > 0 else 0.5

    # ── Volume declining in range = accumulation behavior ───────────────────
    vol_first_half = sum(vols_15m[-40:-20]) / 20
    vol_second_half = sum(vols_15m[-20:]) / 20
    vol_declining = vol_second_half < vol_first_half * 0.85

    # ── Phase C: Spring detection ────────────────────────────────────────────
    # Price dips below the range low within last 5 candles, then recovers back above it
    recent_lows = lows_15m[-5:]
    spring_break = any(l < range_low * 0.98 for l in recent_lows)
    spring_recovery = curr_price > range_low * 1.005
    is_spring = spring_break and spring_recovery

    # Spring confidence boosted if volume spiked on the dip
    spring_vol_spike = vols_15m[-3] > avg_vol_15m * 1.8 or vols_15m[-4] > avg_vol_15m * 1.8

    # ── Phase D: Sign of Strength (SOS) ─────────────────────────────────────
    # Price closes above range high with above-average volume
    sos_breakout = curr_price > range_high * 1.005
    sos_vol = vols_15m[-1] > avg_vol_15m * 1.3 or vols_15m[-2] > avg_vol_15m * 1.3

    # ── Phase E: Markup ──────────────────────────────────────────────────────
    # Sustained close above SOS level over last 10 candles on 1h
    markup_closes = closes_1h[-10:]
    range_high_1h = max(closes_1h[-50:-10]) if len(closes_1h) >= 50 else range_high
    in_markup = all(c > range_high_1h for c in markup_closes[-5:]) if len(markup_closes) >= 5 else False

    # ── Phase Decision ───────────────────────────────────────────────────────
    if in_markup:
        phase = "E"
        detail = f"MARKUP — Sustained close above range high ({range_high_1h:.4f})"
        confidence = 0.80
        is_spring = False

    elif sos_breakout and sos_vol:
        phase = "D"
        detail = f"SIGN OF STRENGTH — Breakout above {range_high:.4f} w/ volume {vols_15m[-1]/avg_vol_15m:.1f}x avg"
        confidence = 0.78
        is_spring = False

    elif is_spring:
        phase = "C"
        detail = f"SPRING/SHAKEOUT — Price swept below {range_low:.4f} and recovered"
        confidence = 0.72 + (0.10 if spring_vol_spike else 0.0)
        is_spring = True

    elif is_sc:
        phase = "A"
        detail = f"SELLING CLIMAX — Vol {climax_data.get('vol_ratio', 0):.1f}x avg, drop {climax_data.get('drop_pct', 0):.1f}%"
        confidence = 0.75

    elif range_width_pct < 12 and vol_declining and not sos_breakout:
        phase = "B"
        detail = f"ACCUMULATION RANGE — Width {range_width_pct:.1f}%, volume declining: {vol_declining}"
        confidence = 0.60

    else:
        phase = "UNKNOWN"
        detail = f"No clear Wyckoff structure. Range width {range_width_pct:.1f}%, pos {pos_in_range:.0%}"
        confidence = 0.0

    return {
        "phase": phase,
        "is_spring": is_spring,
        "confidence": round(confidence, 2),
        "detail": detail,
        "range_high": round(range_high, 8),
        "range_low": round(range_low, 8),
        "range_width_pct": round(range_width_pct, 2),
        "pos_in_range": round(pos_in_range, 2),
    }
