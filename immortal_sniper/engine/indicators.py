"""
indicators.py — Core Technical Indicator Library
=================================================
Semua kalkulasi dari scratch, zero hardcoded.
Settings sesuai Pippin Master Plan (UMR Strategy):
  - StochRSI: 14,14,3,3
  - MACD: 12,26,9
  - EMA Ribbons: 8,13,21,34,55,89,144,200,233,377,610
"""

import math


# ─── EMA & Smoothing ────────────────────────────────────────────────────────
def ehlers_super_smoother(src: list, period: int) -> list:
    """Ehlers 2-pole SuperSmoother IIR filter.
    Removes high-frequency noise without significant lag.
    """
    if not src or period < 1:
        return list(src)
    a1 = math.exp(-math.pi * math.sqrt(2) / period)
    coeff2 = 2 * a1 * math.cos(math.sqrt(2) * math.pi / period)
    coeff3 = -(a1 ** 2)
    coeff1 = (1 - coeff2 - coeff3) / 2
    filt = [0.0] * len(src)
    filt[0] = src[0]
    if len(src) > 1:
        filt[1] = coeff1 * (src[1] + src[0]) + coeff2 * filt[0] + coeff3 * filt[0]
    for i in range(2, len(src)):
        filt[i] = coeff1 * (src[i] + src[i-1]) + coeff2 * filt[i-1] + coeff3 * filt[i-2]
    return filt


def ema(prices: list, period: int) -> float | None:
    if not prices or len(prices) < period:
        return None
    k = 2 / (period + 1)
    e = sum(prices[:period]) / period
    for p in prices[period:]:
        e = p * k + e * (1 - k)
    return e


def ema_series(prices: list, period: int) -> list:
    """Returns list of EMA values, None for first (period-1) elements."""
    if not prices or len(prices) < period:
        return [None] * len(prices)
    k = 2 / (period + 1)
    result = [None] * (period - 1)
    e = sum(prices[:period]) / period
    result.append(e)
    for p in prices[period:]:
        e = p * k + e * (1 - k)
        result.append(e)
    return result


def ema_ribbon(prices: list, periods: list = None) -> dict:
    """
    Compute EMA ribbon for given periods.
    Default: Fibonacci EMA ribbon dari master plan.
    Returns dict {period: latest_ema_value}
    """
    if periods is None:
        periods = [8, 13, 21, 34, 55, 89, 144, 200, 233, 377, 610]
    result = {}
    for p in periods:
        val = ema(prices, p)
        result[p] = round(val, 8) if val is not None else None
    return result


def ribbon_alignment(prices: list, current_price: float, periods: list = None) -> dict:
    """
    Classify ribbon alignment:
    - 'BULLISH_ALIGNED': price > all EMAs (strong uptrend)
    - 'BEARISH_ALIGNED': price < all EMAs (strong downtrend) — UMR entry zone!
    - 'MIXED': between EMAs
    Returns: alignment status + count above/below + slope direction
    """
    if periods is None:
        # EMA Komodo — full Fibonacci set sesuai master plan
        periods = [8, 13, 21, 34, 55, 89, 144, 233, 377, 610]
    ribbon = ema_ribbon(prices, periods)
    valid = {p: v for p, v in ribbon.items() if v is not None}
    if not valid:
        return {"status": "INSUFFICIENT_DATA", "above": 0, "below": 0}

    above = sum(1 for v in valid.values() if current_price > v)
    below = sum(1 for v in valid.values() if current_price < v)
    total = len(valid)

    if above == total:
        status = "BULLISH_ALIGNED"
    elif below == total:
        status = "BEARISH_ALIGNED"
    elif below >= total * 0.7:
        status = "MOSTLY_BELOW"
    elif above >= total * 0.7:
        status = "MOSTLY_ABOVE"
    else:
        status = "MIXED"

    return {
        "status": status,
        "above": above,
        "below": below,
        "total": total,
        "ribbon": {str(p): round(v, 8) for p, v in valid.items()}
    }


# ─── RSI ──────────────────────────────────────────────────────────────────────
def rsi(prices: list, period: int = 14) -> list:
    """Returns list of RSI values. First `period` values are None."""
    if len(prices) < period + 1:
        return [None] * len(prices)
    deltas = [prices[i+1] - prices[i] for i in range(len(prices) - 1)]
    gains  = [max(d, 0.0) for d in deltas]
    losses = [max(-d, 0.0) for d in deltas]
    ag = sum(gains[:period]) / period
    al = sum(losses[:period]) / period
    vals: list = [None] * period
    for i in range(period, len(deltas)):
        ag = (ag * (period - 1) + gains[i]) / period
        al = (al * (period - 1) + losses[i]) / period
        if al == 0:
            vals.append(100.0)
        else:
            vals.append(100.0 - 100.0 / (1.0 + ag / al))
    return vals


def rsi_latest(prices: list, period: int = 14) -> float | None:
    rv = rsi(prices, period)
    valid = [v for v in rv if v is not None]
    return round(valid[-1], 2) if valid else None


# ─── StochRSI ─────────────────────────────────────────────────────────────────
def stoch_rsi(prices: list, rsi_p: int = 14, stoch_p: int = 14,
              k_smooth: int = 3, d_smooth: int = 3) -> tuple[float, float]:
    """
    StochRSI (14,14,3,3) — setting dari Pippin Master Plan.
    Returns (K, D) latest values, range 0-100.
    """
    rv = rsi(prices, rsi_p)
    valid_rv = [v for v in rv if v is not None]
    if len(valid_rv) < stoch_p:
        return 50.0, 50.0

    # Stochastic of RSI
    stoch = []
    for i in range(len(rv)):
        if rv[i] is None:
            stoch.append(None)
            continue
        window = [v for v in rv[max(0, i - stoch_p + 1):i + 1] if v is not None]
        if len(window) < 2:
            stoch.append(50.0)
            continue
        lo, hi = min(window), max(window)
        stoch.append((rv[i] - lo) / (hi - lo) * 100.0 if hi != lo else 50.0)

    def sma_smooth(arr, n):
        out = []
        for i in range(len(arr)):
            win = [x for x in arr[max(0, i - n + 1):i + 1] if x is not None]
            out.append(sum(win) / len(win) if win else 50.0)
        return out

    # Ehlers-Smoothed %K pipeline (Krypt Replication)
    # Fill Nones with 50.0 before Ehlers to avoid math errors
    clean_stoch = [s if s is not None else 50.0 for s in stoch]
    k_series = ehlers_super_smoother(clean_stoch, k_smooth)
    
    # %D is SMA of %K
    d_series = sma_smooth(k_series, d_smooth)
    
    return round(k_series[-1], 2), round(d_series[-1], 2)


def stoch_rsi_signal(k: float, d: float, k_prev: float = None) -> dict:
    """Interpret StochRSI K/D per UMR Strategy rules.
    k_prev: optional previous K for velocity/slope calculation."""
    if k < 20:
        zone = "OVERSOLD"
    elif k > 80:
        zone = "OVERBOUGHT"
    else:
        zone = "NEUTRAL"

    cross = "BULLISH" if k > d else "BEARISH"

    # Golden Cross dari Dasar — entry terbaik per master plan
    if k > d and k < 20:
        signal = "GOLDEN_CROSS_FROM_BOTTOM"  # Entry terbaik!
    elif k < d and k > 80:
        signal = "DEATH_CROSS_FROM_TOP"      # TP/exit signal
    elif k > d and zone == "NEUTRAL":
        signal = "MID_BULLISH"
    elif k < d and zone == "NEUTRAL":
        signal = "MID_BEARISH"
    elif zone == "OVERSOLD":
        signal = "OVERSOLD_WATCH"
    elif zone == "OVERBOUGHT":
        signal = "OVERBOUGHT_WATCH"
    else:
        signal = "NEUTRAL"

    # Velocity: slope per bar (positive = rising, negative = falling)
    slope = round(k - k_prev, 2) if k_prev is not None else 0.0
    velocity = "RISING" if slope > 3 else "FALLING" if slope < -3 else "FLAT"

    # Falling Knife: K plunging from mid/high zone (danger signal)
    falling_knife = (k_prev is not None and k_prev > 40 and slope < -15)

    return {"k": k, "d": d, "zone": zone, "cross": cross, "signal": signal,
            "slope": slope, "velocity": velocity, "falling_knife": falling_knife}


# ─── MACD ─────────────────────────────────────────────────────────────────────
def macd(prices: list, fast: int = 12, slow: int = 26, sig: int = 9) -> dict:
    """
    MACD (12,26,9). Returns macd_line, signal_line, histogram, cross status.
    """
    if len(prices) < slow + sig:
        return {"line": None, "signal": None, "hist": None, "cross": None}

    ef = ema_series(prices, fast)
    es = ema_series(prices, slow)

    ml = []
    for f, s in zip(ef, es):
        ml.append(f - s if f is not None and s is not None else None)

    ml_clean = [x for x in ml if x is not None]
    if len(ml_clean) < sig:
        return {"line": None, "signal": None, "hist": None, "cross": None}

    sl = ema_series(ml_clean, sig)
    hist = [m - s if m is not None and s is not None else None
            for m, s in zip(ml_clean, sl)]

    # Recent cross detection (last 3 bars)
    crossed_up = any(
        hist[i] is not None and hist[i-1] is not None
        and hist[i] > 0 and hist[i-1] <= 0
        for i in range(max(1, len(hist) - 3), len(hist))
    )
    crossed_dn = any(
        hist[i] is not None and hist[i-1] is not None
        and hist[i] < 0 and hist[i-1] >= 0
        for i in range(max(1, len(hist) - 3), len(hist))
    )

    cross = "CROSS_UP" if crossed_up else ("CROSS_DN" if crossed_dn else None)
    
    valid_hist = [x for x in hist if x is not None]
    h_last = valid_hist[-1] if valid_hist else None
    hist_last_3 = [round(x, 8) for x in valid_hist[-3:]] if len(valid_hist) >= 3 else []

    return {
        "line":   round(ml_clean[-1], 8) if ml_clean else None,
        "signal": round(sl[-1], 8) if sl else None,
        "hist":   round(h_last, 8) if h_last is not None else None,
        "hist_last_3": hist_last_3,
        "cross":  cross,
        "bullish": h_last > 0 if h_last is not None else None
    }


# ─── ATR & Volatility ─────────────────────────────────────────────────────────
def atr(klines: list, period: int = 14) -> float:
    """
    ATR from klines. kline format: [ts, open, high, low, close, ...]
    """
    if len(klines) < period + 1:
        return 0.0
    trs = []
    for i in range(1, len(klines)):
        h  = float(klines[i][2])
        l  = float(klines[i][3])
        pc = float(klines[i-1][4])
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    if not trs:
        return 0.0
    # Wilder's smoothing
    a = sum(trs[:period]) / period
    for t in trs[period:]:
        a = (a * (period - 1) + t) / period
    return a


def bb_width(closes: list, period: int = 20, mult: float = 2.0) -> float:
    """
    Calculate Bollinger Band Width % ((Upper - Lower) / SMA * 100)
    """
    if len(closes) < period:
        return 100.0
    window = closes[-period:]
    sma = sum(window) / period
    if sma == 0:
        return 100.0
    variance = sum((c - sma) ** 2 for c in window) / period
    std = math.sqrt(variance)
    return ((sma + mult * std) - (sma - mult * std)) / sma * 100



# ─── Divergence Detector ──────────────────────────────────────────────────────
def detect_divergence(prices: list, rsi_vals: list, lookback: int = 20) -> dict:
    """
    Detect bullish/bearish divergence (kunci dari master plan).
    Bullish: price Lower Low, RSI Higher Low → reversal kuat
    Bearish: price Higher High, RSI Lower High → bahaya
    """
    if len(prices) < lookback or len(rsi_vals) < lookback:
        return {"type": "NONE", "strength": 0}

    p_slice = prices[-lookback:]
    r_slice = [v for v in rsi_vals[-lookback:] if v is not None]

    if len(r_slice) < lookback // 2:
        return {"type": "NONE", "strength": 0}

    # Find recent lows/highs
    p_min_idx  = p_slice.index(min(p_slice))
    p_max_idx  = p_slice.index(max(p_slice))
    r_min_val  = min(r_slice)
    r_max_val  = max(r_slice)

    # Bullish divergence: price near bottom but RSI not at bottom
    p_recent   = p_slice[-1]
    r_recent   = r_slice[-1]
    p_mid_low  = min(p_slice[len(p_slice)//2:])
    r_mid_low  = min(r_slice[len(r_slice)//2:])

    div_type = "NONE"
    strength = 0

    if p_recent <= p_mid_low * 1.02 and r_recent > r_min_val * 1.10:
        div_type = "BULLISH"
        strength = min(10, int((r_recent - r_min_val) / 5))
    elif p_recent >= p_mid_low * 0.98 and r_recent < r_max_val * 0.90:
        div_type = "BEARISH"
        strength = min(10, int((r_max_val - r_recent) / 5))

    return {"type": div_type, "strength": strength,
            "rsi_current": round(r_recent, 1) if r_slice else None}


# ─── Volume Analysis ──────────────────────────────────────────────────────────
def volume_analysis(klines: list, lookback: int = 20) -> dict:
    """
    Analyze volume vs price action.
    Returns volume ratio, climax detection, thin market.
    """
    if not klines or len(klines) < lookback:
        return {}

    vols   = [float(k[5]) for k in klines]   # base volume always at index 5
    # quote volume (USDT) at index 7 — fallback to base vol * close if absent
    qvols  = [float(k[7]) if len(k) > 7 else float(k[5]) * float(k[4]) for k in klines]
    closes = [float(k[4]) for k in klines]

    avg_vol   = sum(qvols[-lookback-1:-1]) / lookback if len(qvols) > lookback else sum(qvols) / len(qvols)
    curr_vol  = qvols[-1]
    vol_ratio = curr_vol / avg_vol if avg_vol > 0 else 1.0

    # Price move vs volume (fake pump/dump detection)
    price_chg = abs(closes[-1] - closes[-2]) / closes[-2] * 100 if len(closes) >= 2 else 0

    # Climax = vol > 3x avg
    is_climax = vol_ratio > 3.0

    # Thin market = vol < 0.3x avg (weak conviction, easy to manipulate)
    is_thin   = vol_ratio < 0.3

    # Divergence: big move on low volume = suspect
    is_suspect = price_chg > 1.5 and vol_ratio < 0.5

    return {
        "current_usdt": round(curr_vol, 0),
        "avg_usdt": round(avg_vol, 0),
        "ratio": round(vol_ratio, 2),
        "price_chg_pct": round(price_chg, 2),
        "is_climax": is_climax,
        "is_thin": is_thin,
        "is_suspect_move": is_suspect,
    }


# ─── SRSI Multi-TF Quick Summary ─────────────────────────────────────────────
def mtf_summary(tf_data: dict, is_toxic: bool = False) -> dict:
    """
    Given dict of {tf_name: list_of_closes}, compute SRSI + MACD for each.
    tf_data = {"15m": [...], "1h": [...], "4h": [...], "1d": [...], "1w": [...]}
    Returns UMR confidence score per master plan.
    """
    result = {}
    umr_score = 0
    max_umr   = 0

    for tf, closes in tf_data.items():
        k, d    = stoch_rsi(closes)
        sig     = stoch_rsi_signal(k, d)
        rsi_v   = rsi_latest(closes)
        mac     = macd(closes)
        result[tf] = {
            "srsi": sig,
            "rsi": rsi_v,
            "macd": mac,
        }

        # UMR scoring: Daily/Weekly SRSI ≤20 = highest weight (master plan)
        max_umr += 3
        if tf in ("1d", "1w"):
            if k <= 20: umr_score += 3
            elif k <= 30: umr_score += 1
        elif tf in ("4h",):
            if k <= 20: umr_score += 2
            elif k <= 30: umr_score += 1
            max_umr -= 1
            daily_k = result.get("1d", {}).get("srsi", {}).get("k", 100)
            if tf == "15m" and not is_toxic and daily_k > 30:
                max_umr -= 1  # 15m disqualified for Normal coins — daily not yet oversold
            elif k <= 20:
                umr_score += 1
                max_umr -= 1
            else:
                max_umr -= 1

    result["umr_srsi_score"] = umr_score
    result["umr_srsi_max"]   = max_umr
    return result


def detect_demand_compression(klines: list, ema_periods: list = [9, 21, 55, 89]) -> dict:
    """
    Demand Compression: EMA bandwidth < 1.5% + ATR drop > 30% vs historical avg.
    Detects extreme volatility contraction (coiling) prior to expansion.
    """
    if len(klines) < 90:
        return {"is_compressed": False}

    closes = [float(k[4]) for k in klines]

    def _ema(data, n):
        if len(data) < n: return data[-1]
        a = 2 / (n + 1)
        e = sum(data[:n]) / n
        for x in data[n:]: e = a * x + (1 - a) * e
        return e

    def _atr(kl, period=14):
        trs = [max(float(kl[i][2]) - float(kl[i][3]),
                   abs(float(kl[i][2]) - float(kl[i-1][4])),
                   abs(float(kl[i][3]) - float(kl[i-1][4])))
               for i in range(1, len(kl))]
        if len(trs) < period: return 0.0
        a = sum(trs[:period]) / period
        for t in trs[period:]: a = (a * (period - 1) + t) / period
        return a

    ema_vals = [_ema(closes, p) for p in ema_periods if len(closes) >= p]
    if not ema_vals:
        return {"is_compressed": False}

    ema_max, ema_min = max(ema_vals), min(ema_vals)
    mid = (ema_max + ema_min) / 2 or 1
    bandwidth_pct = (ema_max - ema_min) / mid * 100

    atr_current = _atr(klines[-15:])
    atr_hist    = _atr(klines[-45:-15])
    atr_ratio   = atr_current / atr_hist if atr_hist > 0 else 1.0

    return {
        "is_compressed": bandwidth_pct < 1.5 and atr_ratio < 0.7,
        "bandwidth_pct": round(bandwidth_pct, 2),
        "atr_ratio":     round(atr_ratio, 2),
    }
