"""
sr_zones.py — Support/Resistance Zone Engine
=============================================
Data source priority:
  1. sniper_cache.db  — DB MILIK SENDIRI (write: 1m/5m/15m cache)
  2. focus_history.db — DB SHARED alligator-bot (READ ONLY: 1h/4h/1d/1w history)
  3. JSON files /data/*.json (fallback)

PENTING: Immortal Sniper TIDAK BOLEH NULIS ke focus_history.db.
Semua write dilakukan ke sniper_cache.db yang terpisah untuk
mencegah corrupt pada DB milik alligator-bot dan focus-service.

Metodologi (dari Pippin Master Plan):
1. Swing High/Low detection (ZigZag algorithm)
2. Volume Profile — High Volume Nodes sebagai S/R
3. EMA dynamic S/R (EMA8/21/55/89/200 daily)
4. Fibonacci dari swing ATH-ATL
5. Entry Zones: S1 (immediate support), S2 (core support), S3 (critical drain/capitulation)
6. Exit Targets: T1-T4 berbasis EMA daily structure (UMR exit strategy)
"""

import json
import os
import sqlite3
import threading
import time
from .indicators import ema_ribbon


# Auto-detect data directory
def _find_data_dir() -> str:
    base = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(base, "..", "data"),
        os.path.join(base, "..", "..", "data"),
        os.path.join(base, "..", "..", "..", "data"),
    ]
    for c in candidates:
        if os.path.isdir(c):
            return os.path.abspath(c)
    return candidates[0]

DATA_DIR = _find_data_dir()

# ─── READ-ONLY: DB milik alligator-bot/focus-service (JANGAN DITULIS!) ────────
# Hanya digunakan untuk load_history (1h/4h/1d/1w historical S/R data)
_FOCUS_DB_CANDIDATES = [
    "/mnt/mmcblk2p4/trading-bot/focus_history.db",
    os.path.join(os.path.dirname(__file__), "..", "..", "..", "trading-bot", "focus_history.db"),
]

def _find_focus_db() -> str:
    for p in _FOCUS_DB_CANDIDATES:
        if os.path.exists(p):
            return os.path.abspath(p)
    return ""

_SQLITE_PATH = _find_focus_db()   # READ-ONLY alias (untuk load_history)
_sqlite_lock = threading.Lock()

if _SQLITE_PATH:
    print(f"[SR_ZONES] ✅ Focus DB (READ-ONLY): {_SQLITE_PATH}")
else:
    print("[SR_ZONES] ⚠️  Focus DB not found — JSON fallback mode")

# ─── WRITE: DB milik sendiri (sniper_cache.db) — aman untuk ditulis ──────────
# Digunakan untuk simpan 1m/5m/15m cache dari background warmer
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
_CACHE_DB_CANDIDATES = [
    "/mnt/mmcblk2p4/immortal-sniper/sniper_cache.db",   # Server path
    os.path.join(_BASE_DIR, "..", "sniper_cache.db"),    # Local path
]

_CACHE_DB_PATH = _CACHE_DB_CANDIDATES[0]  # default ke server path
# Jika server path tidak writeable, fallback ke local path
try:
    _test_dir = os.path.dirname(_CACHE_DB_CANDIDATES[0])
    if not os.path.isdir(_test_dir):
        _CACHE_DB_PATH = os.path.abspath(_CACHE_DB_CANDIDATES[1])
except Exception:
    _CACHE_DB_PATH = os.path.abspath(_CACHE_DB_CANDIDATES[1])

_cache_lock = threading.Lock()
print(f"[SR_ZONES] ✅ Sniper Cache DB (READ-WRITE): {_CACHE_DB_PATH}")


def _query_focus_db(symbol: str, interval: str, limit: int = 500) -> list:
    """
    Query klines dari focus_history.db milik alligator-bot.
    READ-ONLY — JANGAN PERNAH TULIS KE SINI.
    Dipakai untuk load historical S/R data (1h/4h/1d/1w).
    LIMIT default 500 — cukup untuk EMA233, StochRSI, S/R zones.
    Menggunakan DESC+reverse untuk efisiensi index (hindari full table scan).
    """
    if not _SQLITE_PATH:
        return []
    try:
        with _sqlite_lock:
            # uri=True dengan mode=ro memastikan READ ONLY
            con = sqlite3.connect(
                f"file:{_SQLITE_PATH}?mode=ro",
                uri=True,
                timeout=5,
                check_same_thread=False
            )
            cur = con.cursor()
            # DESC LIMIT → ambil N terbaru, lalu balik urutannya
            cur.execute("""
                SELECT open_time, open, high, low, close, volume
                FROM focus_klines
                WHERE symbol = ? AND timeframe = ?
                ORDER BY open_time DESC
                LIMIT ?
            """, (symbol, interval, limit))
            rows = cur.fetchall()
            con.close()
        # Balik urutan supaya chronological (oldest first)
        rows = list(reversed(rows))
        result = [[r[0], r[1], r[2], r[3], r[4], r[5], 0, 0] for r in rows]
        if result:
            print(f"[FOCUS_DB] {symbol} {interval}: {len(result)} candles ✅")
        return result
    except Exception as e:
        print(f"[FOCUS_DB] Query error {symbol} {interval}: {e}")
        return []



def _query_cache_db(symbol: str, interval: str) -> list:
    """
    Query klines dari sniper_cache.db milik sendiri.
    Dipakai untuk small TF (1m/5m/15m) yang di-cache oleh background warmer.
    """
    try:
        with _cache_lock:
            con = sqlite3.connect(_CACHE_DB_PATH, timeout=5, check_same_thread=False)
            cur = con.cursor()
            # Buat tabel jika belum ada
            con.execute("""CREATE TABLE IF NOT EXISTS sniper_klines (
                symbol TEXT NOT NULL, timeframe TEXT NOT NULL,
                open_time INTEGER NOT NULL, open REAL NOT NULL,
                high REAL NOT NULL, low REAL NOT NULL,
                close REAL NOT NULL, volume REAL NOT NULL,
                close_time INTEGER,
                PRIMARY KEY (symbol, timeframe, open_time))"""
            )
            cur.execute("""
                SELECT open_time, open, high, low, close, volume
                FROM sniper_klines
                WHERE symbol = ? AND timeframe = ?
                ORDER BY open_time ASC
            """, (symbol, interval))
            rows = cur.fetchall()
            con.close()
        result = [[r[0], r[1], r[2], r[3], r[4], r[5], 0, 0] for r in rows]
        if result:
            print(f"[CACHE_DB] {symbol} {interval}: {len(result)} candles ✅")
        return result
    except Exception as e:
        print(f"[CACHE_DB] Query error {symbol} {interval}: {e}")
        return []


def save_klines_to_sqlite(symbol: str, interval: str, klines: list):
    """
    Simpan klines ke sniper_cache.db (DB MILIK SENDIRI — bukan focus_history.db!).
    Dipanggil oleh background warmer untuk 1m/5m/15m.
    Klines format: Binance [[ts,o,h,l,c,v,...], ...]
    """
    if not klines:
        return
    try:
        rows = [
            (symbol, interval, int(k[0]),
             float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5]),
             int(k[6]) if len(k) > 6 else None)
            for k in klines
        ]
        with _cache_lock:
            con = sqlite3.connect(_CACHE_DB_PATH, timeout=10, check_same_thread=False)
            con.execute("""CREATE TABLE IF NOT EXISTS sniper_klines (
                symbol TEXT NOT NULL, timeframe TEXT NOT NULL,
                open_time INTEGER NOT NULL, open REAL NOT NULL,
                high REAL NOT NULL, low REAL NOT NULL,
                close REAL NOT NULL, volume REAL NOT NULL,
                close_time INTEGER,
                PRIMARY KEY (symbol, timeframe, open_time))"""
            )
            con.executemany("""
                INSERT OR REPLACE INTO sniper_klines
                (symbol, timeframe, open_time, open, high, low, close, volume, close_time)
                VALUES (?,?,?,?,?,?,?,?,?)
            """, rows)
            con.commit()
            con.close()
        # Invalidate RAM cache
        cache_key = f"{symbol}_{interval}"
        _HISTORY_CACHE.pop(cache_key, None)
        print(f"[CACHE_DB] Saved {symbol} {interval}: {len(rows)} candles ✅")
    except Exception as e:
        print(f"[CACHE_DB] Save error {symbol} {interval}: {e}")


# ─── In-memory History Cache ──────────────────────────────────────────────────
_HISTORY_CACHE: dict = {}   # key = "SYMBOL_interval"


# ─── Load History ─────────────────────────────────────────────────────────────
# Small TF yang di-cache warmer (1m/5m/15m) → sniper_cache.db
_SMALL_TF = {"1m", "5m", "15m"}

def load_history(symbol: str, interval: str, limit: int = 500) -> list:
    """
    Load history dengan strategi dua-DB:
    - Small TF (1m/5m/15m): cek sniper_cache.db dulu (data dari warmer)
    - Large TF (1h/4h/1d/1w): baca focus_history.db (READ ONLY, milik alligator)
    - Fallback: JSON /data/*.json
    Results di-cache di RAM dengan TTL 5 menit.
    LIMIT default 500 — cukup untuk semua kalkulasi teknikal.
    """
    cache_key = f"{symbol}_{interval}"
    now = time.time()
    # TTL cache: 5 menit untuk large TF, 30 detik untuk small TF
    ttl = 30 if interval in _SMALL_TF else 300
    if cache_key in _HISTORY_CACHE:
        data, ts = _HISTORY_CACHE[cache_key]
        if now - ts < ttl:
            return data

    result = []

    if interval in _SMALL_TF:
        # 1a. Small TF → cek sniper_cache.db dulu
        result = _query_cache_db(symbol, interval)
        # 1b. Jika masih kosong, boleh coba baca focus_history.db juga (READ-ONLY)
        if not result:
            result = _query_focus_db(symbol, interval, limit=limit)
    else:
        # 2. Large TF → cek sniper_cache.db (untuk koin dynamic)
        result = _query_cache_db(symbol, interval)
        # Fallback ke focus_history.db (koin alligator)
        if not result:
            result = _query_focus_db(symbol, interval, limit=limit)

    # 3. Fallback ke JSON jika semua DB kosong
    if not result:
        candidates = [
            f"{symbol}_{interval}_history.json",
            f"{symbol}_{interval}.json",
            f"{symbol}_history.json",
        ]
        for fname in candidates:
            fpath = os.path.join(DATA_DIR, fname)
            if os.path.exists(fpath):
                with open(fpath, "r") as f:
                    data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    result = _normalize_dict_klines(data) if isinstance(data[0], dict) else data
                    result = result[-limit:]  # trim JSON history juga
                    print(f"[HISTORY] JSON fallback {fname} → {len(result)} candles")
                break

    _HISTORY_CACHE[cache_key] = (result, now)
    return result



def _normalize_dict_klines(data: list) -> list:
    """Convert dict-format klines to Binance list format."""
    result = []
    for d in data:
        ts    = d.get("t", d.get("openTime", d.get("timestamp", 0)))
        open_ = d.get("o", d.get("open", 0))
        high  = d.get("h", d.get("high", 0))
        low   = d.get("l", d.get("low", 0))
        close = d.get("c", d.get("close", 0))
        vol   = d.get("v", d.get("volume", 0))
        qvol  = d.get("q", d.get("quoteVolume", d.get("quoteAssetVolume", 0)))
        result.append([ts, open_, high, low, close, vol, 0, qvol])
    return result


# ─── Swing High/Low Detection ─────────────────────────────────────────────────
def detect_swings(klines: list, window: int = 5) -> dict:
    """
    ZigZag-style swing detection.
    window = candles on each side that must be lower/higher.
    Returns: {highs: [(price, ts), ...], lows: [(price, ts), ...]}
    """
    if len(klines) < window * 2 + 1:
        return {"highs": [], "lows": []}

    highs = []
    lows  = []

    for i in range(window, len(klines) - window):
        h = float(klines[i][2])
        l = float(klines[i][3])
        ts = klines[i][0]

        # Swing High: highest in window
        is_swing_high = all(
            float(klines[j][2]) <= h
            for j in range(i - window, i + window + 1) if j != i
        )
        # Swing Low: lowest in window
        is_swing_low = all(
            float(klines[j][3]) >= l
            for j in range(i - window, i + window + 1) if j != i
        )

        if is_swing_high:
            highs.append((h, ts))
        if is_swing_low:
            lows.append((l, ts))

    return {"highs": highs, "lows": lows}


def cluster_levels(levels: list, tolerance_pct: float = 0.015) -> list:
    """
    Cluster nearby price levels into zones.
    tolerance_pct: levels within X% of each other = same zone.
    Returns sorted list of (zone_price, touch_count, strength)
    """
    if not levels:
        return []

    sorted_levels = sorted(levels)
    clusters = []
    current_cluster = [sorted_levels[0]]

    for price in sorted_levels[1:]:
        ref = sum(current_cluster) / len(current_cluster)
        if abs(price - ref) / ref <= tolerance_pct:
            current_cluster.append(price)
        else:
            clusters.append(current_cluster)
            current_cluster = [price]
    clusters.append(current_cluster)

    result = []
    for cluster in clusters:
        zone_price = sum(cluster) / len(cluster)
        touch_count = len(cluster)
        strength = min(10, touch_count * 2)
        result.append({
            "price": round(zone_price, 8),
            "touches": touch_count,
            "strength": strength
        })

    return sorted(result, key=lambda x: x["price"])


# ─── Volume Profile ───────────────────────────────────────────────────────────
def volume_profile(klines: list, bins: int = 50) -> list:
    """
    Build volume profile (price histogram weighted by volume).
    Returns top High Volume Nodes (HVN) — strong S/R zones.
    """
    if len(klines) < 10:
        return []

    prices = [float(k[4]) for k in klines]
    qvols  = [float(k[7]) if len(k) > 7 else float(k[5]) for k in klines]

    p_min, p_max = min(prices), max(prices)
    if p_max == p_min:
        return []

    bin_size = (p_max - p_min) / bins
    histogram = [0.0] * bins

    for price, vol in zip(prices, qvols):
        idx = min(int((price - p_min) / bin_size), bins - 1)
        histogram[idx] += vol

    total_vol = sum(histogram)
    hvn = []
    for i, vol in enumerate(histogram):
        price_level = p_min + (i + 0.5) * bin_size
        vol_pct = vol / total_vol * 100 if total_vol > 0 else 0
        if vol_pct >= 4.0:  # HVN = min 4% of total volume
            hvn.append({
                "price": round(price_level, 8),
                "vol_pct": round(vol_pct, 1),
                "strength": min(10, int(vol_pct / 2))
            })

    return sorted(hvn, key=lambda x: x["vol_pct"], reverse=True)[:10]


# ─── Fibonacci Levels ─────────────────────────────────────────────────────────
def fibonacci_levels(swing_low: float, swing_high: float) -> dict:
    """
    Fibonacci retracement + extension levels.
    Based on ATH-ATL swing (macro Fibo dari master plan).
    """
    diff = swing_high - swing_low
    levels = {
        # Retracements (support zones on pullback)
        "0.000": round(swing_high, 8),
        "0.236": round(swing_high - 0.236 * diff, 8),
        "0.382": round(swing_high - 0.382 * diff, 8),  # Jaring 1 di sini (master plan)
        "0.500": round(swing_high - 0.500 * diff, 8),
        "0.618": round(swing_high - 0.618 * diff, 8),  # Golden Ratio bounce
        "0.786": round(swing_high - 0.786 * diff, 8),
        "1.000": round(swing_low, 8),
        # Extensions (resistance / target zones on recovery)
        "1.272": round(swing_low + 1.272 * diff, 8),
        "1.414": round(swing_low + 1.414 * diff, 8),
        "1.618": round(swing_low + 1.618 * diff, 8),   # Golden Extension target
        "2.000": round(swing_low + 2.000 * diff, 8),
        "2.618": round(swing_low + 2.618 * diff, 8),
    }
    return levels


# ─── Master S/R Zone Calculator ───────────────────────────────────────────────
def compute_sr_zones(
    symbol: str,
    current_price: float,
    rest_klines_4h: list = None,
    rest_klines_1h: list = None,
    rest_klines_1d: list = None,
) -> dict:
    """
    Main function: compute all S/R zones for a symbol.
    Uses all-time history (SQLite/JSON) + EMA structure.
    Falls back to REST klines if no history available (e.g. new coins).

    Returns:
      entry_zones: {S1..S5} with distance_pct + quality score
      exit_targets: {T1, T2, T3, T4} based on EMA daily structure
      fibo: fibonacci levels from ATH/ATL
      hvn: high volume nodes
    """
    # Load data — prefer passed REST/merged klines (current), fallback to local history
    klines_4h = rest_klines_4h or load_history(symbol, "4h") or []
    klines_1d = rest_klines_1d or load_history(symbol, "1d") or []
    klines_1h = rest_klines_1h or load_history(symbol, "1h") or []

    klines = klines_4h or klines_1h or []
    klines_daily = klines_1d or []

    if not klines:
        return {"error": "No history data available", "symbol": symbol}

    closes_4h  = [float(k[4]) for k in klines]
    closes_1d  = [float(k[4]) for k in klines_daily]
    highs_4h   = [float(k[2]) for k in klines]
    lows_4h    = [float(k[3]) for k in klines]

    # ── ATH / ATL ──────────────────────────────────────────────────────────────
    ath_all = max(highs_4h) if highs_4h else current_price
    atl_all = min(lows_4h)  if lows_4h  else current_price * 0.1

    # ── Swing detection (All available history for macro supports) ─────────────────
    swings = detect_swings(klines, window=8)

    swing_high_prices = [p for p, _ in swings["highs"]]
    swing_low_prices  = [p for p, _ in swings["lows"]]

    # ── Cluster S/R levels ────────────────────────────────────────────────────
    support_clusters    = cluster_levels(
        [p for p in swing_low_prices if p < current_price], tolerance_pct=0.02
    )
    resistance_clusters = cluster_levels(
        [p for p in swing_high_prices if p > current_price], tolerance_pct=0.02
    )

    # ── Volume Profile (HVN) ──────────────────────────────────────────────────
    hvn_all = volume_profile(klines)
    hvn_supports    = [z for z in hvn_all if z["price"] < current_price]
    hvn_resistances = [z for z in hvn_all if z["price"] > current_price]

    # ── Fibonacci (ATH → ATL for supports; ATL → ATH for extensions) ──────────
    fibo = fibonacci_levels(atl_all, ath_all)
    fibo_supports    = sorted(
        [v for v in fibo.values() if v < current_price], reverse=True
    )
    fibo_resistances = sorted(
        [v for v in fibo.values() if v > current_price]
    )

    # ── EMA Dynamic S/R (Daily — Fibonacci Ribbon, bukan traditional EMA) ──────
    # Wajib pakai Fibonacci set: 8,21,55,89,144,233,344,610
    # Ini adalah mean reversion magnet yang dipakai omni_sniper / UMR methodology
    # BUKAN EMA50/100/200 tradisional — mereka tidak relevan di sini
    if closes_1d:
        ema_daily = ema_ribbon(closes_1d, [8, 21, 55, 89, 144, 233, 344, 610])
    else:
        ema_daily = {}

    # EMA di bawah harga = potential support / mean reversion magnet
    ema_supports_daily = {p: round(v, 8) for p, v in ema_daily.items()
                          if v and v < current_price}
    # EMA di atas harga = exit target (mean reversion ke atas)
    ema_resistances_daily = {p: round(v, 8) for p, v in ema_daily.items()
                             if v and v > current_price}

    # Alias untuk backward compat (dipakai di ema_daily return key)
    ema_supports    = {str(p): v for p, v in ema_supports_daily.items()}
    ema_resistances = {str(p): v for p, v in ema_resistances_daily.items()}

    # ── EMA 4H Fibonacci for near-term S/R ───────────────────────────────────
    if closes_4h:
        ema_4h = ema_ribbon(closes_4h, [8, 21, 55, 89, 144, 233])
    else:
        ema_4h = {}

    # ── Build Entry Zones (S1/S2/S3) ─────────────────────────────────────────
    # S1: Nearest support (immediate dip buy — ~-5% to -15%)
    # S2: Core support (DCA layer 1 — ~-15% to -35%)
    # S3: Critical drain / capitulation (~-35% to -60%)
    def score_level(price: float, clusters, hvn, fibo_list) -> int:
        """Score a price level based on confluence of S/R types."""
        score = 0
        # Cluster confluence
        for c in clusters:
            if abs(c["price"] - price) / price < 0.02:
                score += c["strength"]
        # HVN confluence
        for h in hvn:
            if abs(h["price"] - price) / price < 0.03:
                score += h["strength"]
        # Fibo confluence
        for fp in fibo_list:
            if abs(fp - price) / price < 0.02:
                score += 3
        return min(score, 10)

    # Collect all support candidates
    all_supports = sorted(
        list(set(
            [c["price"] for c in support_clusters] +
            [z["price"] for z in hvn_supports] +
            fibo_supports[:5] +
            list(ema_supports.values())
        )),
        reverse=True
    )
    # Filter: only below current price
    all_supports = [p for p in all_supports if p < current_price * 0.995]

    # ── Build Entry Zones (S1/S2/S3/S4/S5) ───────────────────────────────────
    # REFACTOR: Completely removed hardcoded percentage buckets (the "bands" system).
    # Adopting pure `omni_sniper.py` philosophy: Targets are derived strictly from
    # empirical levels (EMA Fib constraints + Historical Clusters), dynamically spaced.
    
    entry_zones = {}
    MIN_ENTRY_GAP_PCT = 0.03  # Minimum 3% gap between DCA layers to prevent over-stacking
    
    # 1. Gather all dynamic support (EMA Fibs below price)
    EMA_FIB_SEQUENCE = [8, 21, 55, 89, 144, 233, 344, 610]
    ema_fib_supports = sorted(
        [(ep, float(ema_daily[ep])) for ep in EMA_FIB_SEQUENCE
         if ema_daily.get(ep) and ema_daily[ep] < current_price * 0.995],
        key=lambda x: x[1], reverse=True
    )
    
    # 2. Gather all static support (Clusters, HVN, Fibo)
    non_ema_supports = sorted(
        list(set(
            [c["price"] for c in support_clusters] +
            [z["price"] for z in hvn_supports] +
            fibo_supports[:6]
        )),
        reverse=True
    )
    non_ema_supports = [p for p in non_ema_supports if p < current_price * 0.995]
    
    last_support_price = current_price
    s_fib_idx = 0
    non_ema_idx = 0
    
    for name in ["S1", "S2", "S3", "S4", "S5"]:
        chosen_price = None
        chosen_score = 0
        chosen_label = ""
        is_ema = False
        
        # 3. Find the next valid EMA Fib Support that satisfies the gap
        ema_cand_price = None
        ema_cand_ep = None
        while s_fib_idx < len(ema_fib_supports):
            ep, ev = ema_fib_supports[s_fib_idx]
            if ev <= last_support_price * (1 - MIN_ENTRY_GAP_PCT):
                ema_cand_price = ev
                ema_cand_ep = ep
                break
            s_fib_idx += 1
            
        # 4. Find the next valid Historical Support that satisfies the gap
        hist_cand_price = None
        while non_ema_idx < len(non_ema_supports):
            p = non_ema_supports[non_ema_idx]
            if p <= last_support_price * (1 - MIN_ENTRY_GAP_PCT):
                hist_cand_price = p
                break
            non_ema_idx += 1
            
        # 5. Competition: Pick the best candidate (nearest + highest score)
        if ema_cand_price and hist_cand_price:
            # If historical cluster is very close to EMA Fib, merge them
            if abs(ema_cand_price - hist_cand_price) / hist_cand_price < 0.02:
                chosen_price = ema_cand_price
                chosen_label = f"EMA{ema_cand_ep} Daily + Cluster"
                is_ema = True
                chosen_score = min(10, 8 + score_level(hist_cand_price, support_clusters, hvn_supports, fibo_supports))
                s_fib_idx += 1
                non_ema_idx += 1
            # Otherwise, pick whichever is closest to current action
            elif ema_cand_price > hist_cand_price:
                chosen_price = ema_cand_price
                chosen_label = f"EMA{ema_cand_ep} Daily"
                is_ema = True
                chosen_score = 8
                s_fib_idx += 1
            else:
                chosen_price = hist_cand_price
                chosen_label = "Historical Cluster"
                chosen_score = score_level(hist_cand_price, support_clusters, hvn_supports, fibo_supports)
                non_ema_idx += 1
        elif ema_cand_price:
            chosen_price = ema_cand_price
            chosen_label = f"EMA{ema_cand_ep} Daily"
            is_ema = True
            chosen_score = 7
            s_fib_idx += 1
        elif hist_cand_price:
            chosen_price = hist_cand_price
            chosen_label = "Historical Cluster"
            chosen_score = score_level(hist_cand_price, support_clusters, hvn_supports, fibo_supports)
            non_ema_idx += 1
            
        if not chosen_price:
            break # No more real supports below this point
            
        dist_pct = (current_price - chosen_price) / current_price * 100
        
        # Check for invisible historical confluence even if we picked plain EMA
        if is_ema and "Cluster" not in chosen_label:
             for c in support_clusters:
                if abs(c["price"] - chosen_price) / chosen_price < 0.02:
                    chosen_score = min(10, chosen_score + c["strength"])
                    chosen_label += " + Cluster"
                    break
        
        entry = {
            "price": round(chosen_price, 8),
            "dist_pct": round(dist_pct, 1),
            "score": chosen_score,
            "quality": "HIGH" if chosen_score >= 6 else "MEDIUM" if chosen_score >= 3 else "LOW",
            "note": chosen_label
        }
        
        if dist_pct > 50:
            entry["cycle_note"] = "⚠️ BLACK SWAN LEVEL — Hanya relevan jika terjadi kolaps sistemik."
            entry["quality"] = "LOW"
            entry["score"] = min(chosen_score, 2)
        elif dist_pct > 35:
            entry["cycle_note"] = "🔸 Level kapitulasi dalam — butuh konfirmasi multi-TF sebelum DCA."
            
        entry_zones[name] = entry
        last_support_price = chosen_price


    # ── Build Exit Targets (T1/T2/T3/T4) — Fibonacci EMA Mean Reversion ────────
    # Filosofi UMR / omni_sniper: exit = mean reversion ke EMA Fibonacci di atas harga
    # T1 = EMA Fibonacci terdekat di atas harga (mean reversion cepat)
    # T2 = EMA Fibonacci berikutnya
    # T3 = EMA Fibonacci medium-term
    # T4 = EMA Fibonacci long-term (runner/moonbag)
    #
    # Priority: EMA Fib > resistance cluster > HVN > Fibo extension
    # TIDAK menggunakan fixed % band — target bergerak bersama market
    #
    # Urutan EMA Fibonacci: 8, 21, 55, 89, 144, 233, 344, 610
    EMA_FIB_SEQUENCE = [8, 21, 55, 89, 144, 233, 344, 610]

    # Ambil semua EMA Fib yang ada di atas current_price (mean reversion targets)
    ema_fib_targets = sorted(
        [(ep, float(ema_daily[ep])) for ep in EMA_FIB_SEQUENCE
         if ema_daily.get(ep) and ema_daily[ep] > current_price],
        key=lambda x: x[1]   # sort ascending = terdekat dulu
    )

    # Resistance non-EMA (cluster swing + HVN + fibo extension) sebagai suplemen
    non_ema_resistances = sorted(
        list(set(
            [c["price"] for c in resistance_clusters] +
            [z["price"] for z in hvn_resistances] +
            fibo_resistances[:6]
        ))
    )
    non_ema_resistances = [p for p in non_ema_resistances if p > current_price * 1.005]

    exit_targets = {}
    MIN_GAP_PCT = 0.04   # minimum 4% gap antar target (diturunkan agar tidak melompat terlalu jauh)

    # Assign T1–T4 dari EMA Fib terdekat ke terjauh
    last_target_price = current_price
    fib_idx = 0   # index ke ema_fib_targets

    for name in ["T1", "T2", "T3", "T4"]:
        chosen_price = None
        chosen_ema  = None
        chosen_score = 0
        chosen_label = ""

        # Cari EMA Fib berikutnya yang belum dipakai dan gap-nya cukup
        while fib_idx < len(ema_fib_targets):
            ep, ev = ema_fib_targets[fib_idx]
            fib_idx += 1
            if ev >= last_target_price * (1 + MIN_GAP_PCT):
                chosen_price = ev
                chosen_ema   = ep
                # Score relatif: EMA lebih dekat = lebih tebal orderflow = lebih reliable
                chosen_score = max(1, 10 - fib_idx)  # T1=9, T2=8, T3=7, T4=6...
                chosen_label = f"EMA{ep} Daily"
                break

        # Jika tidak ada EMA Fib tersisa, cari dari non-EMA resistances
        if chosen_price is None:
            candidates = [p for p in non_ema_resistances
                          if p >= last_target_price * (1 + MIN_GAP_PCT)]
            if candidates:
                best = max(candidates, key=lambda p: score_level(
                    p, resistance_clusters, hvn_resistances, fibo_resistances
                ))
                chosen_price = best
                chosen_score = score_level(best, resistance_clusters, hvn_resistances, fibo_resistances)
                chosen_label = "Resistance Cluster"

        # Last resort: tidak ada target nyata — jangan tampilkan hopium
        # Hanya masukkan jika ada level nyata di atas
        if chosen_price is None:
            # Tidak ada target valid — skip, biarkan T ini tidak muncul
            # Lebih baik kosong daripada angka fiktif
            continue

        dist_pct = (chosen_price - current_price) / current_price * 100
        entry = {
            "price": round(chosen_price, 8),
            "dist_pct": round(dist_pct, 1),
            "score": chosen_score,
            "label": chosen_label,
        }
        # Jika EMA Fib ini juga punya resistance cluster confluence, bonus score
        if chosen_ema:
            for c in resistance_clusters:
                if abs(c["price"] - chosen_price) / chosen_price < 0.02:
                    entry["score"] = min(10, chosen_score + c["strength"])
                    entry["confluence"] = True
                    break
        exit_targets[name] = entry
        last_target_price = chosen_price

    # ── Price position context ────────────────────────────────────────────────
    price_vs_ath  = round((current_price - ath_all) / ath_all * 100, 1)
    price_vs_atl  = round((current_price - atl_all) / atl_all * 100, 1)
    drawdown_from_ath = round((ath_all - current_price) / ath_all * 100, 1)

    return {
        "symbol": symbol,
        "current_price": current_price,
        "ath": round(ath_all, 8),
        "atl": round(atl_all, 8),
        "drawdown_from_ath_pct": drawdown_from_ath,
        "price_vs_atl_pct": price_vs_atl,
        "entry_zones": entry_zones,   # S1, S2, S3
        "exit_targets": exit_targets, # T1, T2, T3, T4
        "fibo": fibo,
        "ema_daily": {str(p): round(v, 8) for p, v in ema_daily.items() if v},
        "ema_4h": {str(p): round(v, 8) for p, v in ema_4h.items() if v},
        "hvn": hvn_all[:6],
        "swing_highs": [round(p, 8) for p in sorted(swing_high_prices, reverse=True)[:5]],
        "swing_lows":  [round(p, 8) for p in sorted(swing_low_prices)[:5]],
        "support_clusters":    [{"price": c["price"], "strength": c["strength"]}
                                 for c in support_clusters[-10:]],
        "resistance_clusters": [{"price": c["price"], "strength": c["strength"]}
                                 for c in resistance_clusters[:10]],
    }
