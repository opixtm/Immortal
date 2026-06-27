"""
smc_engine.py — Smart Money Concepts Engine for Omni Sniper
============================================================
Standalone module. No circular imports with omni_engine.
Pattern: identical to lte_engine.py (import, state, threading).

Detects 6 SMC components in real-time from WS klines:
  1. Market Structure (HH/HL/LL/LH swing labeling)
  2. CHoCH (Change of Character — early reversal signal)
  3. BOS (Break of Structure — trend continuation)
  4. Order Blocks (last opposing candle before impulsive move)
  5. Liquidity Zones (equal highs/lows, unswept levels)
  6. Fair Value Gaps (3-candle imbalance)

Design Constraints:
  - NO scipy (not available on OpenWrt) — pure numpy swing detection
  - Memory-bounded: deque(maxlen=N) on all per-tick buffers
  - Thread-safe: per-symbol locks
  - SSOT: all scoring in Python, frontend renders only
"""

import time
import threading
from collections import deque
from typing import List, Dict, Optional, Tuple

# ── Constants ─────────────────────────────────────────────────────────────────
# Swing detection
_DEFAULT_ORDER = 5          # Default pivot lookback bars
_MIN_ORDER     = 3          # Min order for high-volatility
_MAX_ORDER     = 8          # Max order for low-volatility
_ATR_BASELINE  = 0.003      # 0.3% ATR = baseline for order=5

# Memory caps (OpenWrt safe — [MEMORY-BOUNDED] protocol)
_MAX_SWINGS    = 100        # max swing points per symbol
_MAX_OB        = 20         # max order blocks per symbol
_MAX_FVG       = 50         # max fair value gaps per symbol
_MAX_LIQ       = 30         # max liquidity zones per symbol
_OB_MAX_AGE    = 50         # max candles before OB expires (if not mitigated)

# Detection thresholds
_IMPULSE_MULT   = 1.5       # body > ATR * mult = impulsive candle
_EQ_TOLERANCE   = 0.10      # equal H/L tolerance as fraction of ATR
_EQ_MIN_TOUCHES = 2         # min touches to qualify as EQ level
_FVG_MIN_GAP    = 0.0005    # min gap as fraction of price (0.05%)


# ── Pure Numpy Swing Detection ────────────────────────────────────────────────
def _numpy_argrelextrema_max(data, order):
    """Pure replacement for scipy.signal.argrelextrema(data, np.greater, order=N).
    Returns array of indices where data[i] is a local max within ±order bars.
    """
    n = len(data)
    if n < 2 * order + 1:
        return []
    result = []
    for i in range(order, n - order):
        is_max = True
        for j in range(1, order + 1):
            if data[i] <= data[i - j] or data[i] <= data[i + j]:
                is_max = False
                break
        if is_max:
            result.append(i)
    return result


def _numpy_argrelextrema_min(data, order):
    """Pure replacement for scipy.signal.argrelextrema(data, np.less, order=N).
    Returns array of indices where data[i] is a local min within ±order bars.
    """
    n = len(data)
    if n < 2 * order + 1:
        return []
    result = []
    for i in range(order, n - order):
        is_min = True
        for j in range(1, order + 1):
            if data[i] >= data[i - j] or data[i] >= data[i + j]:
                is_min = False
                break
        if is_min:
            result.append(i)
    return result


# ── Dynamic Swing Order ───────────────────────────────────────────────────────
def _compute_dynamic_order(atr, price):
    """Dynamic swing order based on ATR volatility.
    High ATR (volatile) → larger order (more bars to confirm swing).
    Low ATR (quiet) → smaller order (quicker detection).
    """
    if price <= 0 or atr <= 0:
        return _DEFAULT_ORDER
    atr_pct = atr / price
    # Scale: 0.3% ATR = order 5 (baseline)
    ratio = atr_pct / _ATR_BASELINE
    order = round(_DEFAULT_ORDER * ratio)
    return max(_MIN_ORDER, min(_MAX_ORDER, order))


# ── ATR Computation (standalone, no engine dependency) ────────────────────────
def _compute_atr(klines, period=14):
    """Compute ATR from klines. Each kline = [ts, open, high, low, close, vol, ...]"""
    if not klines or len(klines) < period + 1:
        return 0.0
    trs = []
    for i in range(1, len(klines)):
        h = float(klines[i][2])
        l = float(klines[i][3])
        prev_c = float(klines[i - 1][4])
        tr = max(h - l, abs(h - prev_c), abs(l - prev_c))
        trs.append(tr)
    if len(trs) < period:
        return sum(trs) / len(trs) if trs else 0.0
    # Wilder's smoothed ATR
    atr = sum(trs[:period]) / period
    for tr in trs[period:]:
        atr = (atr * (period - 1) + tr) / period
    return atr


# ── Swing Detection & Labeling ────────────────────────────────────────────────
def detect_swings(klines, order=5):
    """Detect swing highs/lows and label them as HH/HL/LL/LH.
    
    Args:
        klines: List of [ts, open, high, low, close, vol, ...]
        order: Lookback bars for pivot detection (dynamic from ATR)
    
    Returns:
        List of dicts: [{type: 'SH'|'SL', label: 'HH'|'HL'|'LL'|'LH'|'INIT',
                         price: float, index: int, ts: int}]
    """
    if not klines or len(klines) < 2 * order + 1:
        return []

    highs = [float(k[2]) for k in klines]
    lows = [float(k[3]) for k in klines]
    timestamps = [int(k[0]) for k in klines]

    sh_indices = _numpy_argrelextrema_max(highs, order)
    sl_indices = _numpy_argrelextrema_min(lows, order)

    # Merge and sort by index
    raw_pivots = []
    for i in sh_indices:
        raw_pivots.append({'type': 'SH', 'price': highs[i], 'index': i, 'ts': timestamps[i]})
    for i in sl_indices:
        raw_pivots.append({'type': 'SL', 'price': lows[i], 'index': i, 'ts': timestamps[i]})
    raw_pivots.sort(key=lambda x: x['index'])

    if not raw_pivots:
        return []

    # Label swings: compare each SH/SL with the previous of same type
    last_sh_price = None
    last_sl_price = None
    labeled = []

    for p in raw_pivots:
        if p['type'] == 'SH':
            if last_sh_price is None:
                p['label'] = 'INIT'
            elif p['price'] > last_sh_price:
                p['label'] = 'HH'
            else:
                p['label'] = 'LH'
            last_sh_price = p['price']
        else:  # SL
            if last_sl_price is None:
                p['label'] = 'INIT'
            elif p['price'] < last_sl_price:
                p['label'] = 'LL'
            else:
                p['label'] = 'HL'
            last_sl_price = p['price']
        labeled.append(p)

    return labeled


# ── Market Structure Classification ───────────────────────────────────────────
def classify_structure(swings):
    """Classify market structure from swing sequence.
    
    Returns:
        str: 'BULLISH' | 'BEARISH' | 'RANGING'
        float: trend_strength (0-100)
    """
    if len(swings) < 4:
        return 'RANGING', 0.0

    # Get last N swing labels
    recent = swings[-8:]  # Look at last 8 swings for robustness

    sh_labels = [s['label'] for s in recent if s['type'] == 'SH' and s['label'] != 'INIT']
    sl_labels = [s['label'] for s in recent if s['type'] == 'SL' and s['label'] != 'INIT']

    if not sh_labels or not sl_labels:
        return 'RANGING', 0.0

    # Count bullish vs bearish signals
    bull_count = sh_labels.count('HH') + sl_labels.count('HL')
    bear_count = sh_labels.count('LH') + sl_labels.count('LL')
    total = bull_count + bear_count

    if total == 0:
        return 'RANGING', 0.0

    bull_pct = (bull_count / total) * 100

    if bull_pct >= 70:
        return 'BULLISH', bull_pct
    elif bull_pct <= 30:
        return 'BEARISH', 100 - bull_pct
    else:
        return 'RANGING', 50.0


# ── BOS / CHoCH Detection ────────────────────────────────────────────────────
def detect_bos_choch(swings, current_price):
    """Detect Break of Structure (BOS) and Change of Character (CHoCH).
    
    BOS: Price breaks swing in SAME direction as trend → continuation.
    CHoCH: Price breaks swing in OPPOSITE direction → reversal.
    
    Returns:
        dict: {type: 'BOS'|'CHOCH'|None, direction: 'BULL'|'BEAR',
               level: float, broken_swing: dict}
    """
    result = {'type': None, 'direction': None, 'level': 0.0, 'broken_swing': None}

    if len(swings) < 4:
        return result

    # Get the last swing high and swing low
    last_sh = None
    last_sl = None
    for s in reversed(swings):
        if s['type'] == 'SH' and last_sh is None:
            last_sh = s
        elif s['type'] == 'SL' and last_sl is None:
            last_sl = s
        if last_sh and last_sl:
            break

    if not last_sh or not last_sl:
        return result

    # Determine current trend from structure
    trend, _ = classify_structure(swings)

    # Check for breaks
    broke_high = current_price > last_sh['price']
    broke_low = current_price < last_sl['price']

    if broke_high:
        if trend == 'BULLISH':
            # Breaking high in uptrend = BOS (continuation)
            result = {'type': 'BOS', 'direction': 'BULL',
                      'level': last_sh['price'], 'broken_swing': last_sh}
        elif trend == 'BEARISH':
            # Breaking high in downtrend = CHoCH (reversal)
            result = {'type': 'CHOCH', 'direction': 'BULL',
                      'level': last_sh['price'], 'broken_swing': last_sh}
        else:
            # Ranging → treat as BOS
            result = {'type': 'BOS', 'direction': 'BULL',
                      'level': last_sh['price'], 'broken_swing': last_sh}

    elif broke_low:
        if trend == 'BEARISH':
            # Breaking low in downtrend = BOS (continuation)
            result = {'type': 'BOS', 'direction': 'BEAR',
                      'level': last_sl['price'], 'broken_swing': last_sl}
        elif trend == 'BULLISH':
            # Breaking low in uptrend = CHoCH (reversal)
            result = {'type': 'CHOCH', 'direction': 'BEAR',
                      'level': last_sl['price'], 'broken_swing': last_sl}
        else:
            result = {'type': 'BOS', 'direction': 'BEAR',
                      'level': last_sl['price'], 'broken_swing': last_sl}

    return result


# ── Order Block Detection ─────────────────────────────────────────────────────
def detect_order_blocks(klines, swings, atr, current_price, candle_index_offset=0):
    """Detect Order Blocks — last opposing candle before an impulsive move.
    
    Bullish OB: Last bearish candle before a bullish impulse (body > ATR * 1.5)
    Bearish OB: Last bullish candle before a bearish impulse
    
    Args:
        klines: Candle data
        swings: Detected swing points (used for impulse direction confirmation)
        atr: Current ATR value
        current_price: For distance calculation
        candle_index_offset: Offset for candle index tracking
    
    Returns:
        List of dicts: [{type, high, low, mitigated, index, distance_pct, age}]
    """
    if not klines or len(klines) < 5 or atr <= 0:
        return []

    obs = []
    impulse_threshold = atr * _IMPULSE_MULT

    # Scan for impulsive moves (skip last candle — it's forming)
    for i in range(1, len(klines) - 1):
        curr_open = float(klines[i][1])
        curr_close = float(klines[i][4])
        curr_body = abs(curr_close - curr_open)

        if curr_body < impulse_threshold:
            continue

        prev_open = float(klines[i - 1][1])
        prev_close = float(klines[i - 1][4])
        prev_high = float(klines[i - 1][2])
        prev_low = float(klines[i - 1][3])

        is_bullish_impulse = curr_close > curr_open
        is_bearish_impulse = curr_close < curr_open
        prev_is_bearish = prev_close < prev_open
        prev_is_bullish = prev_close > prev_open

        # Bullish OB: previous candle was bearish, current is bullish impulse
        if is_bullish_impulse and prev_is_bearish:
            age = len(klines) - 1 - (i - 1) + candle_index_offset
            mitigated = current_price <= prev_low  # price came back into OB zone
            dist = ((current_price - prev_low) / current_price * 100) if current_price > 0 else 0
            if age <= _OB_MAX_AGE:
                obs.append({
                    'type': 'BULL_OB',
                    'high': prev_high,
                    'low': prev_low,
                    'mitigated': mitigated,
                    'index': i - 1,
                    'distance_pct': round(dist, 2),
                    'age': age
                })

        # Bearish OB: previous candle was bullish, current is bearish impulse
        elif is_bearish_impulse and prev_is_bullish:
            age = len(klines) - 1 - (i - 1) + candle_index_offset
            mitigated = current_price >= prev_high
            dist = ((current_price - prev_high) / current_price * 100) if current_price > 0 else 0
            if age <= _OB_MAX_AGE:
                obs.append({
                    'type': 'BEAR_OB',
                    'high': prev_high,
                    'low': prev_low,
                    'mitigated': mitigated,
                    'index': i - 1,
                    'distance_pct': round(dist, 2),
                    'age': age
                })

    # Return only unmitigated, sorted by distance (closest first)
    unmitigated = [ob for ob in obs if not ob['mitigated']]
    unmitigated.sort(key=lambda x: abs(x['distance_pct']))
    return unmitigated[:_MAX_OB]


# ── Liquidity Zone Detection ──────────────────────────────────────────────────
def detect_liquidity_zones(swings, atr, current_price):
    """Detect liquidity zones: equal highs/lows and unswept swing levels.
    
    Returns:
        List of dicts: [{type, level, touches, swept, distance_pct}]
    """
    if not swings or atr <= 0:
        return []

    zones = []
    tolerance = atr * _EQ_TOLERANCE

    # 1. Equal Highs — cluster swing highs within tolerance
    sh_prices = [s['price'] for s in swings if s['type'] == 'SH']
    sl_prices = [s['price'] for s in swings if s['type'] == 'SL']

    # Cluster equal highs
    used = set()
    for i, p1 in enumerate(sh_prices):
        if i in used:
            continue
        cluster = [p1]
        for j, p2 in enumerate(sh_prices):
            if j != i and j not in used and abs(p1 - p2) <= tolerance:
                cluster.append(p2)
                used.add(j)
        if len(cluster) >= _EQ_MIN_TOUCHES:
            level = sum(cluster) / len(cluster)
            swept = current_price > level
            dist = ((current_price - level) / current_price * 100) if current_price > 0 else 0
            zones.append({
                'type': 'EQH',
                'level': round(level, 8),
                'touches': len(cluster),
                'swept': swept,
                'distance_pct': round(dist, 2)
            })

    # Cluster equal lows
    used = set()
    for i, p1 in enumerate(sl_prices):
        if i in used:
            continue
        cluster = [p1]
        for j, p2 in enumerate(sl_prices):
            if j != i and j not in used and abs(p1 - p2) <= tolerance:
                cluster.append(p2)
                used.add(j)
        if len(cluster) >= _EQ_MIN_TOUCHES:
            level = sum(cluster) / len(cluster)
            swept = current_price < level
            dist = ((current_price - level) / current_price * 100) if current_price > 0 else 0
            zones.append({
                'type': 'EQL',
                'level': round(level, 8),
                'touches': len(cluster),
                'swept': swept,
                'distance_pct': round(dist, 2)
            })

    # 2. Unswept swing levels (last 10 swings)
    for s in swings[-10:]:
        if s['label'] == 'INIT':
            continue
        if s['type'] == 'SH':
            swept = current_price > s['price']
            if not swept:
                dist = ((current_price - s['price']) / current_price * 100) if current_price > 0 else 0
                zones.append({
                    'type': 'UNSWEPT_HIGH',
                    'level': round(s['price'], 8),
                    'touches': 1,
                    'swept': False,
                    'distance_pct': round(dist, 2)
                })
        else:  # SL
            swept = current_price < s['price']
            if not swept:
                dist = ((current_price - s['price']) / current_price * 100) if current_price > 0 else 0
                zones.append({
                    'type': 'UNSWEPT_LOW',
                    'level': round(s['price'], 8),
                    'touches': 1,
                    'swept': False,
                    'distance_pct': round(dist, 2)
                })

    # Deduplicate: remove unswept levels that overlap with EQH/EQL
    eq_levels = {z['level'] for z in zones if z['type'] in ('EQH', 'EQL')}
    deduped = []
    for z in zones:
        if z['type'] in ('UNSWEPT_HIGH', 'UNSWEPT_LOW'):
            # Skip if too close to an EQ level
            skip = False
            for eq_lvl in eq_levels:
                if abs(z['level'] - eq_lvl) <= tolerance:
                    skip = True
                    break
            if skip:
                continue
        deduped.append(z)

    # Sort by absolute distance (closest first)
    deduped.sort(key=lambda x: abs(x['distance_pct']))
    return deduped[:_MAX_LIQ]


# ── Fair Value Gap Detection ──────────────────────────────────────────────────
def detect_fvg(klines, current_price):
    """Detect Fair Value Gaps — 3-candle imbalance.
    
    Bull FVG: candle[i-2].high < candle[i].low  (gap up between wicks)
    Bear FVG: candle[i-2].low > candle[i].high   (gap down between wicks)
    
    Returns:
        List of dicts: [{type, high, low, filled, distance_pct, index}]
    """
    if not klines or len(klines) < 3:
        return []

    fvgs = []
    min_gap_price = current_price * _FVG_MIN_GAP if current_price > 0 else 0

    # Scan from bar 2 onward (need i-2, i-1, i)
    for i in range(2, len(klines)):
        c0_high = float(klines[i - 2][2])  # candle 2 bars ago
        c0_low = float(klines[i - 2][3])
        c2_high = float(klines[i][2])       # current candle
        c2_low = float(klines[i][3])

        # Bull FVG: gap between c0.high and c2.low
        if c2_low > c0_high and (c2_low - c0_high) > min_gap_price:
            gap_high = c2_low
            gap_low = c0_high
            filled = current_price <= gap_high and current_price >= gap_low
            dist = ((current_price - gap_low) / current_price * 100) if current_price > 0 else 0
            fvgs.append({
                'type': 'BULL_FVG',
                'high': round(gap_high, 8),
                'low': round(gap_low, 8),
                'filled': filled,
                'distance_pct': round(dist, 2),
                'index': i
            })

        # Bear FVG: gap between c2.high and c0.low
        elif c0_low > c2_high and (c0_low - c2_high) > min_gap_price:
            gap_high = c0_low
            gap_low = c2_high
            filled = current_price >= gap_low and current_price <= gap_high
            dist = ((current_price - gap_high) / current_price * 100) if current_price > 0 else 0
            fvgs.append({
                'type': 'BEAR_FVG',
                'high': round(gap_high, 8),
                'low': round(gap_low, 8),
                'filled': filled,
                'distance_pct': round(dist, 2),
                'index': i
            })

    # Return unfilled, sorted by distance (closest first)
    unfilled = [f for f in fvgs if not f['filled']]
    unfilled.sort(key=lambda x: abs(x['distance_pct']))
    return unfilled[:_MAX_FVG]


# ── SMC State String (backward-compatible with omni_engine) ───────────────────
def _compute_smc_state(swings, bos_choch, current_price):
    """Compute SMC state string compatible with DNA matching vocabulary."""
    bc = bos_choch
    if bc['type'] == 'CHOCH':
        return 'CHOCH_BULL' if bc['direction'] == 'BULL' else 'CHOCH_BEAR'
    if bc['type'] == 'BOS':
        return 'BOS_UP' if bc['direction'] == 'BULL' else 'BOS_DOWN'

    # Check for liquidity sweep (price just beyond last swing but not impulsively)
    if len(swings) >= 2:
        last_sh = None
        last_sl = None
        for s in reversed(swings):
            if s['type'] == 'SH' and last_sh is None:
                last_sh = s
            elif s['type'] == 'SL' and last_sl is None:
                last_sl = s
            if last_sh and last_sl:
                break

        if last_sl and current_price < last_sl['price'] and current_price > last_sl['price'] * 0.995:
            return 'LIQ_SWEEP_LOW'
        if last_sh and current_price > last_sh['price'] and current_price < last_sh['price'] * 1.005:
            return 'LIQ_SWEEP_HIGH'

    return 'INSIDE_STRUCTURE'


# ── Global Per-Symbol State ───────────────────────────────────────────────────
# Thread-safe state per symbol
_state_lock = threading.Lock()
_symbol_state: Dict[str, dict] = {}


def _get_state(symbol):
    """Get or create per-symbol state with bounded containers."""
    with _state_lock:
        if symbol not in _symbol_state:
            _symbol_state[symbol] = {
                'swings_15m': deque(maxlen=_MAX_SWINGS),
                'swings_1m': deque(maxlen=_MAX_SWINGS),
                'order_blocks': deque(maxlen=_MAX_OB),
                'fvgs': deque(maxlen=_MAX_FVG),
                'liquidity_zones': deque(maxlen=_MAX_LIQ),
                'last_update': 0,
            }
        return _symbol_state[symbol]


# ── Main Update Function ─────────────────────────────────────────────────────
def update(symbol, klines_1m, klines_15m, current_price, atr_5m=0.0):
    """Main entry point — called per tick from omni_engine.
    
    Multi-TF: 15m for structural swings (primary), 1m for FVG/OB precision.
    
    Args:
        symbol: Trading pair (e.g. 'BTCUSDT')
        klines_1m: WS klines buffer for 1m TF
        klines_15m: WS klines buffer for 15m TF
        current_price: Current market price
        atr_5m: ATR from 5m TF (passed from omni_engine)
    
    Returns:
        dict: Full SMC payload for frontend rendering.
    """
    state = _get_state(symbol)

    # Use 5m ATR as reference; fallback to computing from 1m if unavailable
    atr = atr_5m if atr_5m > 0 else _compute_atr(klines_1m, 14)
    if atr <= 0:
        atr = current_price * 0.003  # 0.3% fallback

    # ── 1. STRUCTURAL SWINGS (15m — primary TF) ──────────────────────────
    order_15m = _compute_dynamic_order(atr, current_price)
    swings_15m = detect_swings(klines_15m, order=order_15m) if klines_15m else []

    # ── 2. MARKET STRUCTURE ──────────────────────────────────────────────
    trend, trend_strength = classify_structure(swings_15m)

    # ── 3. BOS / CHoCH ──────────────────────────────────────────────────
    bos_choch = detect_bos_choch(swings_15m, current_price)

    # ── 4. SMC STATE (backward-compatible string for DNA matching) ────────
    smc_state = _compute_smc_state(swings_15m, bos_choch, current_price)

    # ── 5. ORDER BLOCKS (1m — precision TF) ──────────────────────────────
    order_blocks = detect_order_blocks(klines_1m, swings_15m, atr, current_price) if klines_1m else []

    # ── 6. LIQUIDITY ZONES (15m swings) ──────────────────────────────────
    liquidity_zones = detect_liquidity_zones(swings_15m, atr, current_price)

    # ── 7. FAIR VALUE GAPS (1m — precision TF) ──────────────────────────
    fvgs = detect_fvg(klines_1m, current_price) if klines_1m else []

    # ── Distance to last swing high/low ──────────────────────────────────
    last_sh_price = 0.0
    last_sl_price = 0.0
    for s in reversed(swings_15m):
        if s['type'] == 'SH' and last_sh_price == 0:
            last_sh_price = s['price']
        elif s['type'] == 'SL' and last_sl_price == 0:
            last_sl_price = s['price']
        if last_sh_price > 0 and last_sl_price > 0:
            break

    dist_sh = ((current_price - last_sh_price) / last_sh_price * 100) if last_sh_price > 0 else 0
    dist_sl = ((current_price - last_sl_price) / last_sl_price * 100) if last_sl_price > 0 else 0

    # ── Swing timeline (last 8 swings for UI) ────────────────────────────
    swing_timeline = []
    for s in swings_15m[-8:]:
        swing_timeline.append({
            'type': s['type'],
            'label': s['label'],
            'price': round(s['price'], 8),
            'ts': s['ts']
        })

    # ── Update state (bounded) ───────────────────────────────────────────
    state['last_update'] = time.time()

    # ── Build payload ────────────────────────────────────────────────────
    # Closest bull/bear OB for quick frontend access
    closest_bull_ob = None
    closest_bear_ob = None
    for ob in order_blocks:
        if ob['type'] == 'BULL_OB' and closest_bull_ob is None:
            closest_bull_ob = ob
        elif ob['type'] == 'BEAR_OB' and closest_bear_ob is None:
            closest_bear_ob = ob
        if closest_bull_ob and closest_bear_ob:
            break

    # Closest bull/bear FVG
    closest_bull_fvg = None
    closest_bear_fvg = None
    for f in fvgs:
        if f['type'] == 'BULL_FVG' and closest_bull_fvg is None:
            closest_bull_fvg = f
        elif f['type'] == 'BEAR_FVG' and closest_bear_fvg is None:
            closest_bear_fvg = f
        if closest_bull_fvg and closest_bear_fvg:
            break

    return {
        # ── Market Structure ──
        'trend': trend,                          # 'BULLISH' | 'BEARISH' | 'RANGING'
        'trend_strength': round(trend_strength, 1),
        'smc_state': smc_state,                  # backward-compatible state string
        'swing_order': order_15m,                # dynamic order used

        # ── Structural Events ──
        'bos_choch': {
            'type': bos_choch['type'],           # 'BOS' | 'CHOCH' | None
            'direction': bos_choch['direction'],  # 'BULL' | 'BEAR' | None
            'level': round(bos_choch['level'], 8) if bos_choch['level'] else 0,
        },

        # ── Swing Data ──
        'last_sh': round(last_sh_price, 8),
        'last_sl': round(last_sl_price, 8),
        'dist_sh': round(dist_sh, 2),
        'dist_sl': round(dist_sl, 2),
        'swing_timeline': swing_timeline,

        # ── Order Blocks ──
        'order_blocks': order_blocks[:5],        # top 5 closest unmitigated
        'closest_bull_ob': closest_bull_ob,
        'closest_bear_ob': closest_bear_ob,
        'ob_count': len(order_blocks),

        # ── Fair Value Gaps ──
        'fvgs': fvgs[:5],                       # top 5 closest unfilled
        'closest_bull_fvg': closest_bull_fvg,
        'closest_bear_fvg': closest_bear_fvg,
        'fvg_count': len(fvgs),

        # ── Liquidity Zones ──
        'liquidity_zones': liquidity_zones[:6],  # top 6 closest
        'liq_count': len(liquidity_zones),
    }


# ── Offline Classifier (for Quant Lab cheat_mode_miner.py) ────────────────────
def classify_structure_offline(highs, lows, vols, idx, sh_idx, sl_idx, order=5):
    """Offline SMC state classifier for historical mining.
    Compatible with cheat_mode_miner.py — works on numpy arrays.
    
    Returns: str (SMC state label in unified vocabulary)
    """
    sweep_window = 15
    valid_sl = [i for i in sl_idx if i < idx - sweep_window]
    valid_sh = [i for i in sh_idx if i < idx - sweep_window]

    if not valid_sl or not valid_sh:
        return "NO_STRUCTURE"

    last_sl_idx = valid_sl[-1]
    last_sh_idx = valid_sh[-1]
    last_sl_val = lows[last_sl_idx]
    last_sh_val = highs[last_sh_idx]

    recent_lows = lows[max(0, idx - sweep_window): idx + 1]
    recent_highs = highs[max(0, idx - sweep_window): idx + 1]
    recent_vols = vols[max(0, idx - sweep_window): idx + 1]

    if len(recent_lows) == 0:
        return "NO_STRUCTURE"

    import numpy as np
    avg_vol_50 = np.mean(vols[max(0, idx - 50):idx]) if idx > 0 else 0
    max_recent_vol = np.max(recent_vols) if len(recent_vols) > 0 else 0
    high_vol = max_recent_vol > (avg_vol_50 * 1.5) if avg_vol_50 > 0 else False

    min_low = np.min(recent_lows)
    max_high = np.max(recent_highs)

    is_sweep_low = min_low < last_sl_val
    is_sweep_high = max_high > last_sh_val
    is_bos_up = highs[idx] > last_sh_val * 1.005
    is_bos_down = lows[idx] < last_sl_val * 0.995

    # CHoCH: detect structure sequence break
    if len(valid_sl) >= 2 and len(valid_sh) >= 2:
        prev_sl_val = lows[valid_sl[-2]]
        prev_sh_val = highs[valid_sh[-2]]
        was_bullish = last_sl_val > prev_sl_val  # HL pattern
        was_bearish = last_sh_val < prev_sh_val  # LH pattern

        if was_bullish and is_sweep_low and not is_bos_up:
            return "CHOCH_BEAR"
        if was_bearish and is_sweep_high and not is_bos_down:
            return "CHOCH_BULL"

    if is_sweep_low and is_sweep_high:
        return "CHOP_SWEEP"
    elif is_sweep_low:
        return "LIQ_SWEEP_LOW_HVOL" if high_vol else "LIQ_SWEEP_LOW"
    elif is_sweep_high:
        return "LIQ_SWEEP_HIGH_HVOL" if high_vol else "LIQ_SWEEP_HIGH"
    elif is_bos_up:
        return "BOS_UP"
    elif is_bos_down:
        return "BOS_DOWN"
    else:
        return "INSIDE_STRUCTURE"
