"""
lte_engine.py — Liquidity Transfer Engine for Omni Sniper
Standalone module. No circular imports with omni_engine.

Detects sweeps of institutional S/R levels (PDH, PDL, PWH, PWL, EQL, EQH)
and scores post-sweep auction acceptance via 5-component weighted model.
Port of phenlabs LTE Pine Script v6 → Python, adapted for real-time 1m klines.
"""

import time
import threading
import requests
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Tuple

# ── Constants ─────────────────────────────────────────────────────────────────
_FAPI     = "https://fapi.binance.com"
_MAX_EVT  = 10          # max active events per symbol (OpenWrt memory guard)
_OBS_BARS = 5           # observation window (bars = confirmed 1m closes)
_SWEEP_X  = 0.05        # min sweep penetration (fraction of ATR)
_TOL_EXT  = 0.25        # extreme defense tolerance (fraction of ATR)
_EQ_TOL   = 0.10        # equal H/L ATR tolerance
_EQ_SCAN  = 20          # bars to scan for equal H/L clusters
_SR_TTL   = 86400       # PDH/PDL/PWH/PWL cache TTL (1 day in seconds)
_PIVOT_LB = 5           # pivot lookback bars (must match Pine pivLen)

# Acceptance score weights (sum = 1.0, matching Pine defaults)
_W = dict(time=0.30, close=0.25, defense=0.20, wick=0.15, vol=0.10)

# Score thresholds
SCORE_HIGH   = 80   # "High-Confidence Transfer"
SCORE_ACCEPT = 60   # "Accepted Transfer"
SCORE_TEMP   = 35   # "Temporary Reclaim"
# < 35 = "Failed Sweep"

# ── Data structures ───────────────────────────────────────────────────────────
@dataclass
class LTEEvent:
    dir: int                # +1 bullish reclaim, -1 bearish reclaim
    pool_type: str          # PDH | PDL | PWH | PWL | EQL | EQH
    extreme_lvl: float      # the swept level (E)
    boundary: float         # reclaim boundary (B) — body mid of sweep candle
    ref_range: float        # ATR at detection time (normalization R)
    obs_total: int = _OBS_BARS
    obs_left: int  = _OBS_BARS
    # Accumulator components
    acc_time:  float = 0.0
    acc_close: float = 0.0
    acc_def:   float = 1.0  # starts intact; set to 0 if extreme violated
    acc_wick:  float = 0.0
    acc_vol:   float = 0.0
    # Output
    score: float  = 0.0
    state: str    = "Observing"
    finalized: bool = False
    start_ts: float = field(default_factory=time.time)

    @property
    def score_label(self) -> str:
        if self.score >= SCORE_HIGH:   return "High-Confidence Transfer"
        if self.score >= SCORE_ACCEPT: return "Accepted Transfer"
        if self.score >= SCORE_TEMP:   return "Temporary Reclaim"
        return "Failed Sweep"

    @property
    def progress(self) -> str:
        done = self.obs_total - self.obs_left
        return f"{done}/{self.obs_total}"


# ── Global state ──────────────────────────────────────────────────────────────
# {symbol: [LTEEvent, ...]}
_events: Dict[str, List[LTEEvent]] = {}

# {symbol: {pdh, pdl, pwh, pwl, ts}}
_sr_cache: Dict[str, dict] = {}
_sr_lock = threading.Lock()

# {symbol: set of candle open-times already processed}
_processed_bars: Dict[str, set] = {}


# ── Binance helpers ───────────────────────────────────────────────────────────
def _fetch_klines_raw(symbol: str, interval: str, limit: int = 2) -> list:
    """Low-frequency REST call for PDH/PDL/PWH/PWL only."""
    try:
        r = requests.get(
            f"{_FAPI}/fapi/v1/klines",
            params={"symbol": symbol, "interval": interval, "limit": limit},
            timeout=8
        )
        r.raise_for_status()
        return r.json()
    except Exception:
        return []


# ── S/R Level Fetcher ─────────────────────────────────────────────────────────
def get_sr_levels(symbol: str) -> dict:
    """
    Returns {pdh, pdl, pwh, pwl} for symbol.
    Fetches from Binance 1D/1W klines in background if missing/stale.
    """
    with _sr_lock:
        cached = _sr_cache.get(symbol, {})
        # If valid cache exists, return it
        if cached and cached.get('ts', 0) > 0 and (time.time() - cached.get('ts', 0)) < _SR_TTL:
            return cached
        
        # If already fetching in background, don't start another thread
        if cached and cached.get('fetching'):
            return cached if cached.get('ts', 0) > 0 else {'pdh': None, 'pdl': None, 'pwh': None, 'pwl': None, 'ts': 0}

        # Mark as fetching and start thread
        _sr_cache[symbol] = {'fetching': True, 'ts': cached.get('ts', 0), 
                             'pdh': cached.get('pdh'), 'pdl': cached.get('pdl'),
                             'pwh': cached.get('pwh'), 'pwl': cached.get('pwl')}

    threading.Thread(target=_bg_fetch_sr, args=(symbol,), daemon=True).start()
    return _sr_cache[symbol]

def _bg_fetch_sr(symbol):
    """Worker for background SR level fetching with status cleanup."""
    try:
        daily = _fetch_klines_raw(symbol, '1d', 3)
        weekly = _fetch_klines_raw(symbol, '1w', 3)

        result = {'pdh': None, 'pdl': None, 'pwh': None, 'pwl': None, 'ts': time.time(), 'fetching': False}
        if len(daily) >= 2:
            prev = daily[-2]
            result['pdh'] = float(prev[2])
            result['pdl'] = float(prev[3])
        if len(weekly) >= 2:
            prev = weekly[-2]
            result['pwh'] = float(prev[2])
            result['pwl'] = float(prev[3])

        with _sr_lock:
            _sr_cache[symbol] = result
    except Exception:
        with _sr_lock:
            if symbol in _sr_cache:
                _sr_cache[symbol]['fetching'] = False


# ── ATR helper ────────────────────────────────────────────────────────────────
def _compute_atr(klines: list, period: int = 14) -> float:
    """Wilder's ATR from klines [[t,o,h,l,c,v], ...]."""
    if len(klines) < period + 1:
        # Fallback: use range of recent candles
        if not klines:
            return 1e-8
        ranges = [float(k[2]) - float(k[3]) for k in klines[-period:]]
        return max(sum(ranges) / len(ranges), 1e-8)
    trs = []
    for i in range(1, len(klines)):
        h = float(klines[i][2])
        l = float(klines[i][3])
        pc = float(klines[i-1][4])
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    atr = sum(trs[:period]) / period
    for tr in trs[period:]:
        atr = (atr * (period - 1) + tr) / period
    return max(atr, 1e-8)


# ── Pivot detection ───────────────────────────────────────────────────────────
def _pivot_high(klines: list, lb: int) -> Optional[float]:
    """Returns confirmed pivot high lb bars ago, or None."""
    if len(klines) < 2 * lb + 1:
        return None
    idx = len(klines) - 1 - lb
    pivot = float(klines[idx][2])
    for i in range(idx - lb, idx + lb + 1):
        if i != idx and float(klines[i][2]) > pivot:
            return None
    return pivot

def _pivot_low(klines: list, lb: int) -> Optional[float]:
    """Returns confirmed pivot low lb bars ago, or None."""
    if len(klines) < 2 * lb + 1:
        return None
    idx = len(klines) - 1 - lb
    pivot = float(klines[idx][3])
    for i in range(idx - lb, idx + lb + 1):
        if i != idx and float(klines[i][3]) < pivot:
            return None
    return pivot


# ── Equal H/L Detection ───────────────────────────────────────────────────────
def detect_eql_eqh(klines: list, atr: float) -> List[dict]:
    """
    Scan last _EQ_SCAN bars for pivot high/low clusters within _EQ_TOL * ATR.
    Returns list of {type: 'EQL'|'EQH', level: float}.
    """
    scan = klines[-(_EQ_SCAN + _PIVOT_LB * 2):]
    results = []
    tol = _EQ_TOL * atr

    pivot_highs, pivot_lows = [], []
    for i in range(_PIVOT_LB, len(scan) - _PIVOT_LB):
        h = float(scan[i][2])
        l = float(scan[i][3])
        is_ph = all(float(scan[j][2]) <= h for j in range(i - _PIVOT_LB, i + _PIVOT_LB + 1) if j != i)
        is_pl = all(float(scan[j][3]) >= l for j in range(i - _PIVOT_LB, i + _PIVOT_LB + 1) if j != i)
        if is_ph:
            pivot_highs.append(h)
        if is_pl:
            pivot_lows.append(l)

    # Cluster equal highs
    for i in range(len(pivot_highs)):
        for j in range(i + 1, len(pivot_highs)):
            if abs(pivot_highs[i] - pivot_highs[j]) <= tol:
                level = (pivot_highs[i] + pivot_highs[j]) / 2.0
                results.append({'type': 'EQH', 'level': level})
                break  # one cluster per pivot

    # Cluster equal lows
    for i in range(len(pivot_lows)):
        for j in range(i + 1, len(pivot_lows)):
            if abs(pivot_lows[i] - pivot_lows[j]) <= tol:
                level = (pivot_lows[i] + pivot_lows[j]) / 2.0
                results.append({'type': 'EQL', 'level': level})
                break

    return results


# ── Sweep Detection ───────────────────────────────────────────────────────────
def _boundary_from_candle(candle: list) -> float:
    """Body mid of the sweep candle = reclaim boundary B."""
    o, c = float(candle[1]), float(candle[4])
    return (o + c) / 2.0


def _try_register_sweep(
    symbol: str,
    candle: list,  # confirmed 1m candle [t,o,h,l,c,v]
    extreme: float,
    pool_type: str,
    direction: int,  # +1 bullish reclaim, -1 bearish reclaim
    atr: float
) -> Optional[LTEEvent]:
    """
    Returns an LTEEvent if sweep conditions met, else None.
    Bullish reclaim:  low < extreme - sweep_x*atr AND close > boundary
    Bearish reclaim:  high > extreme + sweep_x*atr AND close < boundary
    """
    hi = float(candle[2])
    lo = float(candle[3])
    cl = float(candle[4])
    boundary = _boundary_from_candle(candle)
    sweep_x = _SWEEP_X * atr

    if direction == 1:   # bullish
        swept  = lo < extreme - sweep_x
        reclaimed = cl > boundary
    else:                # bearish
        swept  = hi > extreme + sweep_x
        reclaimed = cl < boundary

    if swept and reclaimed:
        return LTEEvent(
            dir=direction,
            pool_type=pool_type,
            extreme_lvl=extreme,
            boundary=boundary,
            ref_range=atr,
        )
    return None


# ── Acceptance Scoring ────────────────────────────────────────────────────────
def _score_bar(ev: LTEEvent, candle: list, vol_sma: float) -> None:
    """Update acceptance accumulators for one confirmed 1m bar."""
    hi = float(candle[2])
    lo = float(candle[3])
    op = float(candle[1])
    cl = float(candle[4])
    vol = float(candle[5])
    B = ev.boundary
    E = ev.extreme_lvl
    R = max(ev.ref_range, 1e-8)
    d = ev.dir

    # ── Time acceptance
    accept = 1.0 if d * (cl - B) > 0 else 0.0
    ev.acc_time += accept

    # ── Close depth (clamped 0..1)
    depth = max(0.0, min(1.0, d * (cl - B) / R))
    ev.acc_close += depth

    # ── Wick asymmetry
    rng = max(hi - lo, 1e-8)
    if d == 1:
        reoffer_wick = (min(op, cl) - lo) / rng   # bottom wick (toward swept zone)
        hold_wick    = (hi - max(op, cl)) / rng    # top wick
    else:
        reoffer_wick = (hi - max(op, cl)) / rng
        hold_wick    = (min(op, cl) - lo) / rng
    ev.acc_wick += max(0.0, hold_wick - reoffer_wick)

    # ── Volume persistence (only on accepted-side closes)
    v_rel = min(2.0, vol / max(vol_sma, 1.0)) / 2.0
    ev.acc_vol += accept * v_rel

    # ── Extreme defense (if violated, permanently broken)
    tol = _TOL_EXT * R
    violated = (lo < E - tol) if d == 1 else (hi > E + tol)
    if violated:
        ev.acc_def = 0.0

    ev.obs_left -= 1


def _finalize(ev: LTEEvent) -> None:
    """Compute final weighted score and state label."""
    n = float(ev.obs_total)
    aT = ev.acc_time  / n
    aC = ev.acc_close / n
    aW = min(1.0, ev.acc_wick / n)
    aV = min(1.0, ev.acc_vol  / n)
    aD = ev.acc_def

    w_sum = max(1e-6, _W['time'] + _W['close'] + _W['defense'] + _W['wick'] + _W['vol'])
    raw   = (_W['time']*aT + _W['close']*aC + _W['defense']*aD + _W['wick']*aW + _W['vol']*aV) / w_sum
    ev.score = round(100.0 * raw, 1)
    ev.finalized = True
    ev.state = ev.score_label


# ── Volume SMA ────────────────────────────────────────────────────────────────
def _vol_sma(klines: list, period: int = 20) -> float:
    vols = [float(k[5]) for k in klines[-period:] if k]
    return sum(vols) / max(len(vols), 1)


# ── Main update function ──────────────────────────────────────────────────────
def update(symbol: str, klines_1m: list, atr: Optional[float] = None, frvp_va: Optional[dict] = None) -> dict:
    """
    Called each cycle (after confirmed 1m candle closes).
    Returns LTE payload dict to be merged into omni_engine build_sniper_payload().

    klines_1m: list of [t,o,h,l,c,v] — last candle MUST be the newly closed one.
    atr: precomputed ATR from engine (1m). If None, computed internally.
    frvp_va: dict with {vah, val, poc} from volume profile co-op.
    """
    if not klines_1m or len(klines_1m) < _PIVOT_LB * 2 + 5:
        return _empty_payload()

    if atr is None or atr <= 0:
        atr = _compute_atr(klines_1m, 14)

    sr = get_sr_levels(symbol)
    
    # ── FRVP CO-OP: Inject dynamic institutional levels ──
    if frvp_va:
        if frvp_va.get('vah'): sr['vah'] = frvp_va['vah']
        if frvp_va.get('val'): sr['val'] = frvp_va['val']
        if frvp_va.get('poc'): sr['poc'] = frvp_va['poc']

    last_candle = klines_1m[-1]
    vol_sma = _vol_sma(klines_1m)

    # Deduplicate: only process each bar once (by open time)
    bar_ts = int(last_candle[0])
    if symbol not in _processed_bars:
        _processed_bars[symbol] = set()
    if bar_ts in _processed_bars[symbol]:
        return _build_payload(symbol, sr)
    _processed_bars[symbol].add(bar_ts)
    # Cap processed set size
    if len(_processed_bars[symbol]) > 500:
        _processed_bars[symbol] = set(list(_processed_bars[symbol])[-200:])

    # ── 1. Detect new sweeps ──────────────────────────────────────────────────
    if symbol not in _events:
        _events[symbol] = []

    # S/R levels to check (direction: +1 = bullish reclaim of lows, -1 = bearish reclaim of highs)
    sr_checks = []
    if sr.get('pdh'): sr_checks.append((sr['pdh'], 'PDH', -1))
    if sr.get('pdl'): sr_checks.append((sr['pdl'], 'PDL', +1))
    if sr.get('pwh'): sr_checks.append((sr['pwh'], 'PWH', -1))
    if sr.get('pwl'): sr_checks.append((sr['pwl'], 'PWL', +1))
    
    # FRVP VA Levels (Institutional Priority)
    if sr.get('vah'): sr_checks.append((sr['vah'], 'VAH', -1))
    if sr.get('val'): sr_checks.append((sr['val'], 'VAL', +1))
    if sr.get('poc'): sr_checks.append((sr['poc'], 'POC', 0)) # POC is neutral magnet, sweep detection handles dir

    # Equal H/L clusters from 1m klines
    eq_levels = detect_eql_eqh(klines_1m, atr)
    for eq in eq_levels:
        d = +1 if eq['type'] == 'EQL' else -1
        sr_checks.append((eq['level'], eq['type'], d))

    for extreme, pool_type, direction in sr_checks:
        # Skip if already tracking an event at this level
        already = any(abs(e.extreme_lvl - extreme) < atr * 0.5 for e in _events[symbol] if not e.finalized)
        if already:
            continue
        ev = _try_register_sweep(symbol, last_candle, extreme, pool_type, direction, atr)
        if ev:
            _events[symbol].append(ev)

    # Hard cap
    if len(_events[symbol]) > _MAX_EVT:
        _events[symbol] = _events[symbol][-_MAX_EVT:]

    # ── 2. Update active events ───────────────────────────────────────────────
    for ev in _events[symbol]:
        if ev.finalized or ev.obs_left <= 0:
            continue
        _score_bar(ev, last_candle, vol_sma)
        if ev.obs_left <= 0:
            _finalize(ev)

    # Purge old finalized events (keep last 5 for history)
    finalized = [e for e in _events[symbol] if e.finalized]
    active    = [e for e in _events[symbol] if not e.finalized]
    _events[symbol] = active + finalized[-5:]

    return _build_payload(symbol, sr)


# ── Payload builder ───────────────────────────────────────────────────────────
def _best_event(symbol: str) -> Optional[LTEEvent]:
    """Return the most relevant event: prefer active, then highest score."""
    evts = _events.get(symbol, [])
    active = [e for e in evts if not e.finalized]
    if active:
        return active[-1]   # most recently registered
    final = [e for e in evts if e.finalized]
    if final:
        return max(final, key=lambda e: e.score)
    return None


def _build_payload(symbol: str, sr: dict) -> dict:
    ev = _best_event(symbol)
    base = {
        'lte_sweep_active': False,
        'lte_score':        0,
        'lte_state':        'Idle',
        'lte_level_type':   None,
        'lte_direction':    None,
        'lte_boundary':     None,
        'lte_extreme':      None,
        'lte_progress':     None,
        'lte_ts':           0,
        'lte_gate':         'PASS',  # PASS | HOLD
        # Always-on S/R levels
        'sr_pdh': sr.get('pdh'),
        'sr_pdl': sr.get('pdl'),
        'sr_pwh': sr.get('pwh'),
        'sr_pwl': sr.get('pwl'),
        'sr_vah': sr.get('vah'),
        'sr_val': sr.get('val'),
        'sr_poc': sr.get('poc'),
    }
    if ev is None:
        return base

    base.update({
        'lte_sweep_active': not ev.finalized or ev.finalized,
        'lte_score':        ev.score,
        'lte_state':        ev.state,
        'lte_level_type':   ev.pool_type,
        'lte_direction':    'Bullish' if ev.dir == 1 else 'Bearish',
        'lte_boundary':     round(ev.boundary, 6),
        'lte_extreme':      round(ev.extreme_lvl, 6),
        'lte_progress':     ev.progress,
        'lte_ts':           ev.start_ts,
    })

    # FIRE gate: active + not yet confirmed
    if not ev.finalized:
        base['lte_gate'] = 'HOLD'    # suppress FIRE until observation complete
    elif ev.score < SCORE_ACCEPT:
        base['lte_gate'] = 'HOLD'    # failed/temporary sweep — do not FIRE into it
    else:
        base['lte_gate'] = 'PASS'    # score >= 60, accepted transfer

    return base


def _empty_payload() -> dict:
    return {
        'lte_sweep_active': False, 'lte_score': 0, 'lte_state': 'Idle',
        'lte_level_type': None, 'lte_direction': None, 'lte_boundary': None,
        'lte_extreme': None, 'lte_progress': None, 'lte_ts': 0, 'lte_gate': 'PASS',
        'sr_pdh': None, 'sr_pdl': None, 'sr_pwh': None, 'sr_pwl': None,
        'sr_vah': None, 'sr_val': None, 'sr_poc': None,
    }


# ── Telegram alert formatter ──────────────────────────────────────────────────
def format_telegram_alert(symbol: str, ev: LTEEvent) -> str:
    """Call this when ev.finalized and ev.score >= SCORE_ACCEPT."""
    dir_str = "Bullish Reclaim 🟢" if ev.dir == 1 else "Bearish Reclaim 🔴"
    return (
        f"🎯 *LTE SWEEP* `{symbol}`\n"
        f"Level: *{ev.pool_type}* @ `{ev.extreme_lvl:,.4f}`\n"
        f"Direction: {dir_str}\n"
        f"Score: *{ev.score:.0f}/100* — {ev.state}\n"
        f"Boundary: `{ev.boundary:,.4f}`"
    )


# ── Convenience: get events needing telegram alert ────────────────────────────
def get_pending_alerts(symbol: str, min_score: float = SCORE_ACCEPT) -> List[LTEEvent]:
    """Return finalized events above min_score that haven't been alerted yet."""
    evts = _events.get(symbol, [])
    out = []
    for ev in evts:
        if ev.finalized and ev.score >= min_score and not getattr(ev, '_alerted', False):
            ev._alerted = True  # type: ignore[attr-defined]
            out.append(ev)
    return out
