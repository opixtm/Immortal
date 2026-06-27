"""
omni_engine.py — Predator Engine v11.6 (OI Intelligence Edition)
==============================================================
"""
import urllib.request
import json
import time
import math
import gc
import os
import socket
import ssl
import struct
import threading
import sqlite3
try:
    from engine import lte_engine as _lte
except ImportError:
    import lte_engine as _lte
try:
    from engine import smc_engine as _smc
except ImportError:
    import smc_engine as _smc
import base64
from datetime import datetime, timezone, timedelta
from collections import deque
try:
    from .forensics import fetch, funding_forensics, oi_forensics, squeeze_forensics, taker_flow_forensics, ls_ratio_forensics, detect_failed_breakout
except (ImportError, ValueError):
    try:
        from engine.forensics import fetch, funding_forensics, oi_forensics, squeeze_forensics, taker_flow_forensics, ls_ratio_forensics, detect_failed_breakout
    except ImportError:
        from immortal_sniper.engine.forensics import fetch, funding_forensics, oi_forensics, squeeze_forensics, taker_flow_forensics, ls_ratio_forensics, detect_failed_breakout

try:
    from .indicators import macd as compute_macd
except (ImportError, ValueError):
    try:
        from engine.indicators import macd as compute_macd
    except ImportError:
        from immortal_sniper.engine.indicators import macd as compute_macd




WIB = timezone(timedelta(hours=7))
EMA_PERIODS = [8, 21, 34, 55, 89, 144, 233, 344, 610]
TF_LIST = ['1m', '3m', '5m', '15m']

hist_stats_cache = {}
last_update_map  = {}
wall_history     = {}  # {symbol: {'bids': [[p,q],..], 'asks': [[p,q],..], 'ts': t}}

# ── DNA Baseline Fallback Cache (Tier 2) ──
_DNA_BASELINE_CACHE = {}
_DNA_BASELINE_TS = 0

def _load_dna_baseline():
    global _DNA_BASELINE_CACHE, _DNA_BASELINE_TS
    if time.time() - _DNA_BASELINE_TS < 3600 and _DNA_BASELINE_CACHE:
        return
    path = os.path.join(os.path.dirname(__file__), "..", "data", "dna_baseline_metrics.json")
    try:
        if os.path.exists(path):
            with open(path, 'r') as f:
                _DNA_BASELINE_CACHE = json.load(f)
            _DNA_BASELINE_TS = time.time()
            print(f"[DNA BASELINE] Loaded Tier 2 Fallback Matrix (Keys: {list(_DNA_BASELINE_CACHE.keys())})")
    except Exception as e:
        print(f"[DNA BASELINE] Error loading: {e}")


# ── SMC DNA Cache (Option C: Liquidity Sweep Patterns) ──
_SMC_DNA_CACHE = {}
_SMC_DNA_TS = 0

def _load_smc_dna():
    global _SMC_DNA_CACHE, _SMC_DNA_TS
    if time.time() - _SMC_DNA_TS < 3600 and _SMC_DNA_CACHE:
        return
    path = os.path.join(os.path.dirname(__file__), "..", "data", "golden_patterns_mtf_15m.json")
    try:
        if os.path.exists(path):
            with open(path, 'r') as f:
                _SMC_DNA_CACHE = json.load(f)
            _SMC_DNA_TS = time.time()
            print(f"[SMC DNA] Loaded Option C logic for {len(_SMC_DNA_CACHE)} coins")
    except Exception as e:
        print(f"[SMC DNA] Error loading golden_patterns_mtf_15m.json: {e}")

def get_smc_dna(symbol):
    _load_smc_dna()
    return _SMC_DNA_CACHE.get(symbol, {})

def get_dna_baseline(symbol):
    _load_dna_baseline()
    rank = 9999
    # CoinGecko dependency eradicated in Phase 1
    base_class = "UNKNOWN"
    if rank <= 50: base_class = 'MAJOR'
    elif rank <= 150: base_class = 'MID-CAP'
    else: base_class = 'SHITCOIN'
    
    class_metrics = _DNA_BASELINE_CACHE.get("class_metrics", {})
    coin_profiles = _DNA_BASELINE_CACHE.get("coin_profiles", {})
    
    # Use .copy() to prevent mutating the shared cache object
    metrics = class_metrics.get(base_class, class_metrics.get('UNKNOWN', {})).copy()
    profile = coin_profiles.get(symbol, {})
    
    # Merge confidence into metrics for easy access
    metrics['setup_confidence'] = profile.get('confidence', 50.0)
    metrics['confidence_bull'] = profile.get('confidence_bull', 50.0)
    metrics['confidence_bear'] = profile.get('confidence_bear', 50.0)
    metrics['win_rate'] = profile.get('best_win_rate', 0.0)
    metrics['has_dna_profile'] = bool(profile)
    
    return metrics, base_class


# Per-TF historical deviation stats cache (computed from WS-cached klines, one entry per TF)
_hist_stats_tf_cache = {}  # {"symbol_tf": {'data': dict, 'ts': float}}
_HIST_TF_TTL = {'1m': 300, '3m': 600, '5m': 900, '15m': 1800}  # cache TTL in seconds

# SRSI REST cache for 1h / 4h — avoids 6x repeated external calls per /api/omni request
_srsi_rest_cache = {}  # {"srsi_symbol_tf": {'val': float, 'ts': float}}
_SRSI_REST_TTL   = {'1h': 60, '4h': 240, '1d': 600}  # 10 min for Daily SRSI

# CVD velocity tracking — rolling circular buffer (90 readings ≈ 7.5min at 5s polling)
_cvd_history  = {}   # {symbol: [(cvd_val, timestamp), ...]}
_srsi_prev    = {}   # {symbol: srsi_1h_prev} — for direction detection
_CVD_HIST_MAX = 90   # window size (extended for deeper sparkline footprint)

# Cross signal latch — sustains ✕ signal visibility for N seconds after detection
_cross_latch = {}    # {"symbol_tf_mode": {'cross': 'UP'|'DOWN', 'ts': float}}
_CROSS_LATCH_TTL = {'1m': 30, '3m': 30, '5m': 30, '15m': 45, '1h': 90, '4h': 180}

# Wall Intel history — rolling buffer (10 readings ≈ 50s at 5s polling)
# Each entry: (status_str, bid_spoof: bool, ask_spoof: bool, timestamp)
_wall_intel_history  = {}   # {symbol: [(status, bid_spoof, ask_spoof, ts), ...]}
_WALL_HIST_MAX       = 10   # window size

# Stronghold klines cache — multi-TF REST fetch, cached 30 min
# TFs scanned: 30m / 1H / 4H / 1D  (algorithm picks best EMA purely from bounce stats)
_stronghold_klines_cache = {}  # {symbol: {'data': {tf:[...]}, 'ts': float}}
_STRONGHOLD_TTL          = 1800
_STRONGHOLD_TFS          = [('30m', 180), ('1h', 300), ('4h', 200), ('1d', 100)]

# Price history for AIx Absorption Index — per-symbol rolling deque (max 90 entries)
_price_history   = {}   # {symbol: deque([(price, timestamp), ...], maxlen=90)}
_PRICE_HIST_MAX  = 90

# POC history — rolling buffer (90 readings ≈ 1s-2s intervals via polling)
_poc_history = {} # {symbol: [(poc_price, timestamp), ...]}
_POC_HIST_MAX = 90

# ─── WebSocket Klines Cache Manager ──────────────────────────────────────────────────
_FSTREAM_HOST  = "fstream.binance.com"
_INIT_LIMIT    = 3000         # candles warm-up via REST (needed for accurate EMA 610)
_TF_STREAMS    = {'1m':'kline_1m','3m':'kline_3m','5m':'kline_5m','15m':'kline_15m'}
_STALE_THRESH  = {'1m':30,'3m':60,'5m':90,'15m':120, '1d': 3600}  # 1 hour for Daily

_klines_data   = {}   # {symbol: {tf: [[t,o,h,l,c,v], ...]}}
_klines_ts     = {}   # {symbol: {tf: unix_timestamp}}
_klines_locks  = {}   # {symbol: threading.Lock()}
_ws_threads = {}      # symbol -> threading.Thread
_invalid_symbols = set() # Track non-existent symbols to prevent repeat hangs
_last_ws_ping  = {}   # {symbol: timestamp} for Option D heartbeat

# Real-time Forensics Buffers (Phase 1 & 2)
_rt_cvd_trades = {}   # {symbol: collections.deque([(ts_ms, val, is_buy), ...])}
_rt_depth      = {}   # {symbol: {'bids': [[p,q]..], 'asks': [[p,q]..], 'ts': ts_ms}}
_rt_price      = {}   # {symbol: last_price_float}
_rt_footprint  = {}   # {symbol: {price_bucket: {'buy': v, 'sell': v, 'ts': last_tick_ts}}}

# HYBRID ORDERFLOW BUFFERS (v19.0)
_rt_tick_clusters    = {} # {symbol: deque(maxlen=20)} - 500ms aggregated packets
_rt_liquidations     = {} # {symbol: deque(maxlen=20)} - price-binned liquidation events
_rt_divergence       = {} # {symbol: deque(maxlen=10)} - (ts, delta, price_chg)
_cluster_prev_price  = {} # {symbol: float} - price snapshot at previous cluster boundary

_active_symbol = None # Tracker for which symbol should receive high-fidelity binning
_rt_forensics_lock = threading.Lock()

# ── TRI-FACTOR FUSION BUFFERS (v17.12) ────────────────────────────────────────
_cvd_accel_hist = {}  # {symbol: deque([(ts, cvd_val), ...])} — ringbuffer for accel calc

# ── EXIT RADAR v2: Weighted Score Engine (v21.10.0) ─────────────────────────────
_exit_radar_state = {}  # {symbol: {"long": "STANDBY", "short": "STANDBY", "long_score": 0, "short_score": 0}}
_EXIT_RADAR_THRESHOLD = 30  # Calibrated via 9-scenario simulation (100% accuracy)
_EXIT_RADAR_CLASS_ATR = {"MAJOR": 0.5, "MID-CAP": 1.5, "SHITCOIN": 3.0, "UNKNOWN": 1.5}
_depth_snapshot  = {}  # {symbol: {'bids':[], 'asks':[], 'wall_price': float, 'ts': float}}

# ── LIQUIDITY MATRIX BUFFERS (v21.1) ──────────────────────────────────────────
_ghost_highs = {} # {symbol: deque([{'price': float, 'ts': float}], maxlen=5)}
_ghost_lows  = {} # {symbol: deque([{'price': float, 'ts': float}], maxlen=5)}
_local_max   = {} # {symbol: {'price': float, 'ts': float}}
_local_min   = {} # {symbol: {'price': float, 'ts': float}}
_ghost_lock  = threading.Lock()

# ── FRVP PERSISTENCE (v19.5) ──────────────────────────────────────────────────
_ENGINE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_FRVP_DB_PATH = os.path.join(_ENGINE_ROOT, "..", "data", "logs", "frvp_history.db")
_frvp_worker_active = False


def _safe_list(d):
    """Safely convert deque to list, preventing 'deque mutated during iteration'."""
    if not d: return []
    while True:
        try:
            return list(d)
        except RuntimeError:
            import time
            time.sleep(0.001)

def _init_frvp_db():
    """Ensure FRVP database and table exist with WAL mode."""
    try:
        os.makedirs(os.path.dirname(_FRVP_DB_PATH), exist_ok=True)
        conn = sqlite3.connect(_FRVP_DB_PATH, timeout=10)
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS frvp_bins (
                timestamp INTEGER NOT NULL,
                symbol TEXT NOT NULL,
                price REAL NOT NULL,
                buy_v REAL NOT NULL,
                sell_v REAL NOT NULL
            );
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_frvp_lookup ON frvp_bins (symbol, timestamp);")
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"⚠️ [FRVP_DB] Init error: {e}")

def _frvp_persistent_worker():
    """Background loop: Sync _rt_footprint to SQLite every 10s."""
    global _frvp_worker_active
    _frvp_worker_active = True
    print("[FRVP] Persistent worker started.", flush=True)
    _init_frvp_db()
    
    while _frvp_worker_active:
        try:
            time.sleep(10)
            now_ts = int(time.time())
            
            payload = []
            with _rt_forensics_lock:
                for symbol, fp in _rt_footprint.items():
                    for price, data in fp.items():
                        # Only sync buckets with actual volume to save space
                        if data['buy'] > 0 or data['sell'] > 0:
                            payload.append((now_ts, symbol, price, data['buy'], data['sell']))
            
            if payload:
                conn = sqlite3.connect(_FRVP_DB_PATH, timeout=10)
                conn.executemany(
                    "INSERT INTO frvp_bins VALUES (?, ?, ?, ?, ?)", payload
                )
                # Auto-purge: Keep last 48 hours (172800 seconds)
                conn.execute("DELETE FROM frvp_bins WHERE timestamp < ?", (now_ts - 172800,))
                conn.commit()
                conn.close()
        except Exception as e:
            print(f"⚠️ [FRVP_WORKER] Sync error: {e}")

# Start the worker thread automatically
threading.Thread(target=_frvp_persistent_worker, daemon=True).start()

def get_historical_frvp(symbol, start_ts, end_ts):
    """Aggregate volume buckets from DB for a fixed range."""
    try:
        conn = sqlite3.connect(_FRVP_DB_PATH, timeout=10)
        cursor = conn.execute("""
            SELECT price, SUM(buy_v), SUM(sell_v)
            FROM frvp_bins
            WHERE symbol = ? AND timestamp BETWEEN ? AND ?
            GROUP BY price
            ORDER BY price DESC
        """, (symbol, start_ts, end_ts))
        rows = cursor.fetchall()
        conn.close()
        
        profile = {round(r[0], 8): {'buy': r[1], 'sell': r[2]} for r in rows}
        return profile
    except Exception:
        return {}

def calculate_value_area(profile, va_percent=0.7):
    """
    Backend implementation of Value Area (70%) logic.
    Identifies high-liquidity zones (POC) and structural boundaries (VAH/VAL).
    """
    if not profile:
        return {'vah': None, 'val': None, 'poc': None}
    
    # Sort prices descending for consistency with canvas logic
    prices = sorted(profile.keys(), reverse=True)
    bins = []
    total_vol = 0
    max_vol = -1
    poc = None
    
    for p in prices:
        v = profile[p]['buy'] + profile[p]['sell']
        total_vol += v
        if v > max_vol:
            max_vol = v
            poc = p
        bins.append({'p': p, 'v': v})
        
    if not bins:
        return {'vah': None, 'val': None, 'poc': None}
        
    try:
        # Find POC index
        poc_idx = next(i for i, b in enumerate(bins) if b['p'] == poc)
        
        target_va_vol = total_vol * va_percent
        current_va_vol = max_vol
        va_idxs = {poc_idx}
        up_idx = poc_idx - 1
        dn_idx = poc_idx + 1
        
        while current_va_vol < target_va_vol and (up_idx >= 0 or dn_idx < len(bins)):
            v_up = bins[up_idx]['v'] if up_idx >= 0 else -1
            v_dn = bins[dn_idx]['v'] if dn_idx < len(bins) else -1
            
            if v_up >= v_dn:
                current_va_vol += v_up
                va_idxs.add(up_idx)
                up_idx -= 1
            else:
                current_va_vol += v_dn
                va_idxs.add(dn_idx)
                dn_idx += 1
                
        vah = bins[min(va_idxs)]['p']
        val = bins[max(va_idxs)]['p']
        
        return {'vah': vah, 'val': val, 'poc': poc}
    except Exception as e:
        print(f"⚠️ [VA_CALC_ERROR] {e}")
        return {'vah': None, 'val': None, 'poc': poc}

def _ws_connect(host, path):
    """Open SSL socket and complete WebSocket handshake."""
    sock  = socket.create_connection((host, 443), timeout=15)
    ctx   = ssl.create_default_context()
    ssock = ctx.wrap_socket(sock, server_hostname=host)
    key   = base64.b64encode(os.urandom(16)).decode()
    hs    = (f"GET {path} HTTP/1.1\r\nHost: {host}\r\n"
             "Upgrade: websocket\r\nConnection: Upgrade\r\n"
             f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n")
    ssock.sendall(hs.encode())
    resp = b""
    while b"\r\n\r\n" not in resp:
        resp += ssock.recv(512)
    if b"101" not in resp:
        raise ConnectionError("WS handshake failed")
    ssock.settimeout(60)
    return ssock

def _ws_recv_frame(ssock):
    """Receive one WebSocket frame. Returns (opcode, payload_bytes)."""
    def rx(n):
        buf = b""
        while len(buf) < n:
            chunk = ssock.recv(n - len(buf))
            if not chunk: raise ConnectionError("WS closed")
            buf += chunk
        return buf
    h  = rx(2)
    op = h[0] & 0x0F
    pl = h[1] & 0x7F
    if pl == 126: pl = struct.unpack(">H", rx(2))[0]
    elif pl == 127: pl = struct.unpack(">Q", rx(8))[0]
    return op, rx(pl)

_last_load_check = 0
_stb_crash_guard = False

def check_stb_load():
    """Phase 4.3 STB Crash-Guard: Monitor OpenWrt CPU Load"""
    global _last_load_check, _stb_crash_guard
    now = time.time()
    if now - _last_load_check > 5:
        _last_load_check = now
        try:
            load1, load5, load15 = os.getloadavg()
            # Assuming 4-core STB (Amlogic S905X), load > 3.5 is ~85%+
            _stb_crash_guard = load1 > 3.5
        except:
            _stb_crash_guard = False
    return _stb_crash_guard

def _ws_send_pong(ssock, data):
    """Send masked pong frame (RFC 6455 §5.5.3)."""
    mask   = os.urandom(4)
    masked = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
    ssock.sendall(bytes([0x8A, 0x80 | len(data)]) + mask + masked)

def _ws_update_cache(symbol, tf, k):
    """Apply one kline WS event into the in-memory cache."""
    candle = [int(k['t']), float(k['o']), float(k['h']),
              float(k['l']), float(k['c']), float(k['v']), float(k['q'])]
    lock = _klines_locks.get(symbol)
    if not lock:
        return
    with lock:
        if symbol not in _klines_data or symbol not in _klines_ts:
            return
        cache = _klines_data[symbol].get(tf)
        if not cache:
            return
        if cache[-1][0] == candle[0]:    # same open_time → update current
            cache[-1] = candle
        else:                            # new candle opened → append & trim
            cache.append(candle)
            if len(cache) > _INIT_LIMIT + 20:
                _klines_data[symbol][tf] = cache[-_INIT_LIMIT:]
        _klines_ts[symbol][tf] = time.time()

def _ws_worker(symbol):
    """Background daemon: subscribe to combined kline stream, update cache, auto-reconnect."""
    streams = '/'.join([f"{symbol.lower()}@{_TF_STREAMS[tf]}" for tf in TF_LIST] + 
                       [f"{symbol.lower()}@trade", f"{symbol.lower()}@depth20@100ms", f"{symbol.lower()}@forceOrder"])
    path    = f"/stream?streams={streams}"
    me      = threading.current_thread()
    while _ws_threads.get(symbol) is me:
        ssock = None
        try:
            ssock = _ws_connect(_FSTREAM_HOST, path)
            while _ws_threads.get(symbol) is me:
                op, data = _ws_recv_frame(ssock)
                if op == 8: break          # server close
                if op == 9:               # ping → pong
                    _ws_send_pong(ssock, data)
                    continue
                if op != 1: continue       # skip binary/continuation
                msg    = json.loads(data.decode())
                stream_name = msg.get('stream', '')
                
                # Remove DEBUG spam to save OpenWrt logs
                k_data = msg.get('data', {}).get('k')
                if k_data:
                    tf_part = msg.get('stream', '').split('kline_')[-1]
                    if tf_part in TF_LIST:
                        _ws_update_cache(symbol, tf_part, k_data)
                
                # Phase 1: trade Handler (Replaces aggTrade due to WS silent drop)
                elif '@trade' in stream_name:
                    t = msg.get('data', {})
                    ts_ms = int(t['T'])
                    p     = float(t['p'])
                    q     = float(t['q'])
                    if p <= 0 or q <= 0:
                        continue
                    
                    val   = p * q
                    is_buy = not t['m']  # m=True means buyer is maker -> sell trade
                    
                    # First trade marker for WS health check
                    if len(_rt_cvd_trades.get(symbol, [])) == 0:
                        if symbol == _active_symbol:
                            print(f"[WS] First trade received for {symbol}. Price: {p}", flush=True)
                    with _rt_forensics_lock:
                        _rt_price[symbol] = p
                        if symbol not in _rt_cvd_trades:
                            _rt_cvd_trades[symbol] = deque()
                        que = _rt_cvd_trades[symbol]
                        que.append((ts_ms, val, is_buy))
                        
                        # High-Fidelity Footprint Binning (Active Symbol Only + STB Crash-Guard)
                        if symbol in _rt_footprint and not check_stb_load():
                            
                            # Adaptive Bin Size Calculation (Pro-grade)
                            # Dynamically determine precision from the incoming price tick
                            p_str = str(p)
                            price_precision = len(p_str.split('.')[1]) if '.' in p_str else 2
                            
                            # Heuristic: 0.01% of price as bin size, but not smaller than tick size
                            bin_size = max(10**(-price_precision), round(p * 0.0001, price_precision))
                            bucket = round(p / bin_size) * bin_size
                            bucket = round(bucket, price_precision) # fix floating point noise
                            
                            if bucket not in _rt_footprint[symbol]:
                                _rt_footprint[symbol][bucket] = {'buy': 0, 'sell': 0, 'ts': ts_ms}
                            
                            if is_buy: _rt_footprint[symbol][bucket]['buy'] += val
                            else:      _rt_footprint[symbol][bucket]['sell'] += val
                            _rt_footprint[symbol][bucket]['ts'] = ts_ms

                    # Phase 1.5: Ghost Pivot Tracking (Liquidity Matrix)
                    with _ghost_lock:
                        if symbol not in _local_max:
                            _local_max[symbol] = {'price': p, 'ts': ts_ms}
                            _local_min[symbol] = {'price': p, 'ts': ts_ms}
                            _ghost_highs[symbol] = deque(maxlen=5)
                            _ghost_lows[symbol] = deque(maxlen=5)
                            
                        lmax = _local_max[symbol]
                        lmin = _local_min[symbol]
                        
                        # Update local extremes
                        if p > lmax['price']:
                            lmax['price'] = p
                            lmax['ts'] = ts_ms
                        if p < lmin['price']:
                            lmin['price'] = p
                            lmin['ts'] = ts_ms
                            
                        # Detect Ghost High (price drops 0.5% from local max)
                        if p < lmax['price'] * 0.995:
                            if lmax['price'] > 0:
                                _ghost_highs[symbol].append(dict(lmax))
                            _local_max[symbol] = {'price': p, 'ts': ts_ms}
                            _local_min[symbol] = {'price': p, 'ts': ts_ms}
                            
                        # Detect Ghost Low (price rises 0.5% from local min)
                        elif p > lmin['price'] * 1.005:
                            if lmin['price'] > 0:
                                _ghost_lows[symbol].append(dict(lmin))
                            _local_max[symbol] = {'price': p, 'ts': ts_ms}
                            _local_min[symbol] = {'price': p, 'ts': ts_ms}

                    with _rt_forensics_lock:
                        # Keep only last 65s (buffer for 60s sliding window)
                        cutoff = ts_ms - 65000
                        while que and que[0][0] < cutoff:
                            que.popleft()

                # Phase 2: depth20 Handler
                elif 'depth20' in msg.get('stream', ''):
                    d = msg.get('data', {})
                    with _rt_forensics_lock:
                        _rt_depth[symbol] = {
                            'bids': d.get('b', []),
                            'asks': d.get('a', []),
                            'ts': time.time()
                        }
                
                # Phase 3: forceOrder Handler (Liquidations)
                elif '@forceOrder' in stream_name:
                    f = msg.get('data', {}).get('o', {})
                    side = f.get('S')
                    price = float(f.get('p', 0))
                    qty = float(f.get('q', 0))
                    if price > 0 and qty > 0:
                        with _rt_forensics_lock:
                            if symbol not in _rt_liquidations:
                                _rt_liquidations[symbol] = deque(maxlen=20)
                            _rt_liquidations[symbol].append({
                                'p': price, 
                                'q': qty * price, 
                                's': side, 
                                'ts': int(time.time() * 1000)
                            })

                # Phase 4: Hybrid Clustering & Divergence (Every ~500ms)
                # We use the @trade flow as a heartbeat for the 500ms aggregator
                if '@trade' in stream_name:
                    # Auto-throttle: 1000ms if crash guard active, 500ms otherwise
                    agg_window = 1000 if _stb_crash_guard else 500
                    
                    with _rt_forensics_lock:
                        if symbol not in _rt_tick_clusters:
                            _rt_tick_clusters[symbol] = deque(maxlen=20)
                        
                        now_ms = int(time.time() * 1000)
                        # Check if it's time to finalize the next cluster
                        last_ts = _rt_tick_clusters[symbol][-1]['ts'] if _rt_tick_clusters[symbol] else 0
                        
                        if now_ms - last_ts >= agg_window:
                            que = _rt_cvd_trades.get(symbol, [])
                            recent = [t for t in que if t[0] > (now_ms - agg_window)]
                            
                            if recent:
                                b_vol = sum(t[1] for t in recent if t[2])
                                s_vol = sum(t[1] for t in recent if not t[2])
                                delta = b_vol - s_vol
                                # Use actual price for divergence (not trade value p*q)
                                price_now = _rt_price.get(symbol, 0)
                                price_prev = _cluster_prev_price.get(symbol, price_now)
                                price_chg = (price_now - price_prev) / price_prev if price_prev > 0 else 0
                                _cluster_prev_price[symbol] = price_now
                                
                                _rt_tick_clusters[symbol].append({
                                    'ts': now_ms,
                                    'b': round(b_vol, 2),
                                    's': round(s_vol, 2),
                                    'd': round(delta, 2)
                                })
                                
                                # Divergence Tracking (Correlation)
                                if symbol not in _rt_divergence:
                                    _rt_divergence[symbol] = deque(maxlen=10)
                                _rt_divergence[symbol].append((now_ms, delta, price_chg))

                
                # Option D: Smart WS Heartbeat Cleanup
                idle_time = time.time() - _last_ws_ping.get(symbol, time.time())
                # If tab closed (no ping from get_omni_api_data) > 60s, and not CORE BTC, kill thread to save RAM.
                if idle_time > 60 and symbol != "BTCUSDT":
                    _ws_threads.pop(symbol, None)
                    
                    # Memory Leak Fix: Explicitly free all per-symbol caches
                    # Safely remove klines data
                    lock = _klines_locks.get(symbol)
                    if lock:
                        with lock:
                            _klines_data.pop(symbol, None)
                            _klines_ts.pop(symbol, None)
                    _klines_locks.pop(symbol, None)
                    
                    # Safely remove live forensics
                    with _rt_forensics_lock:
                        _rt_depth.pop(symbol, None)
                        _rt_cvd_trades.pop(symbol, None)
                        _rt_tick_clusters.pop(symbol, None)
                        _rt_liquidations.pop(symbol, None)
                        _rt_divergence.pop(symbol, None)
                        _cluster_prev_price.pop(symbol, None)
                        
                    with _ghost_lock:
                        _local_max.pop(symbol, None)
                        _local_min.pop(symbol, None)
                        _ghost_highs.pop(symbol, None)
                        _ghost_lows.pop(symbol, None)
                        
                    # Remove from global state dictionaries
                    _cvd_history.pop(symbol, None)
                    _price_history.pop(symbol, None)
                    _wall_intel_history.pop(symbol, None)
                    _stronghold_klines_cache.pop(symbol, None)
                    wall_history.pop(symbol, None)
                    last_update_map.pop(symbol, None)
                    hist_stats_cache.pop(symbol, None)
                    _srsi_prev.pop(symbol, None)
                    _last_ws_ping.pop(symbol, None)
                    
                    # Remove from composite-key caches
                    for tf in ['1m', '3m', '5m', '15m']:
                        _hist_stats_tf_cache.pop(f"{symbol}_{tf}", None)
                    for tf in ['1m', '3m', '5m', '15m', '1h', '4h']:
                        for adaptive in [True, False]:
                            _srsi_rest_cache.pop(f"srsi_{symbol}_{tf}_{adaptive}", None)

                    if ssock:
                        try: ssock.close()
                        except: pass
                        
                    # Force garbage collection to recover RAM immediately on OpenWrt
                    gc.collect()
                    break
        except Exception as e:
            print(f"WS WORKER ERROR for {symbol}: {e}", flush=True)
        finally:
            if ssock:
                try: ssock.close()
                except: pass
        time.sleep(3)  # back-off before reconnect

def _ws_ensure(symbol):
    """Guarantee WS thread is running and cache is warm for symbol (Non-blocking)."""
    if symbol in _invalid_symbols: return
    
    if symbol not in _klines_data:
        _klines_data[symbol]  = {}
        _klines_ts[symbol]    = {}
        _klines_locks[symbol] = threading.Lock()
        
    t = _ws_threads.get(symbol)
    if t is None or not t.is_alive():
        # Only log if it's the active symbol to reduce log spam from background/throttled tabs
        # if symbol == _active_symbol:
        #     print(f"[ENGINE] Spawning WS thread for {symbol}", flush=True)

        def _warm_and_start():
            try:
                for tf in TF_LIST:
                    if not _klines_data[symbol].get(tf):
                        raw = fetch_klines(symbol, tf, _INIT_LIMIT)
                        if raw:
                            candles = [[int(x[0]), float(x[1]), float(x[2]),
                                        float(x[3]), float(x[4]), float(x[5])] for x in raw]
                            _klines_data[symbol][tf] = candles
                            _klines_ts[symbol][tf]   = time.time()
                        else:
                            # If even 1m fails on warm-up, mark as likely invalid
                            if tf == '1m': 
                                print(f"[ENGINE] Symbol {symbol} rejected (no klines)", flush=True)
                                _invalid_symbols.add(symbol)
                                return
                _ws_worker(symbol)
            except Exception as e:
                print(f"[WS_WARMER_ERROR] {symbol}: {e}", flush=True)

        t = threading.Thread(target=_warm_and_start, daemon=True, name=f"ws_manager_{symbol}")
        _ws_threads[symbol] = t
        t.start()

def klines_mgr_get(symbol, tf):
    """
    Get klines from WS cache (Binance-format: row[4]=close).
    Falls back to REST if cache is missing or stale.
    """
    _ws_ensure(symbol)
    last_ts  = _klines_ts.get(symbol, {}).get(tf, 0)
    is_fresh = (time.time() - last_ts) < _STALE_THRESH.get(tf, 60)
    has_data = len(_klines_data.get(symbol, {}).get(tf, [])) >= 100
    if not is_fresh or not has_data:      # cache stale → REST fallback
        raw = fetch_klines(symbol, tf, _INIT_LIMIT)
        if raw:
            candles = [[int(x[0]), float(x[1]), float(x[2]),
                        float(x[3]), float(x[4]), float(x[5]), float(x[7])] for x in raw]
            lock = _klines_locks.get(symbol)
            if lock:
                with lock:
                    if symbol not in _klines_data:
                        _klines_data[symbol] = {}
                        _klines_ts[symbol] = {}
                    _klines_data[symbol][tf] = candles
                    _klines_ts[symbol][tf]   = time.time()
            else:
                return candles
    lock = _klines_locks.get(symbol)
    if lock:
        with lock:
            return list(_klines_data.get(symbol, {}).get(tf, []))
    return list(_klines_data.get(symbol, {}).get(tf, []))

def fetch_klines(symbol, interval, limit=1000):
    try:
        # Binance limits per request is 1500. If we need more (e.g. 3000 for perfect EMA610), we paginate.
        max_batch = 1500
        remaining = limit
        all_data = []
        end_time_param = ""
        
        while remaining > 0:
            batch_size = min(remaining, max_batch)
            url = f'https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval={interval}&limit={batch_size}{end_time_param}'
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as response:
                batch = json.loads(response.read().decode())
                if not batch: break
                
                # Prepend because we are walking backwards in time
                all_data = batch + all_data
                
                # Set end_time to the timestamp of the very first candle we just received, minus 1ms
                first_ts = batch[0][0]
                end_time_param = f"&endTime={first_ts - 1}"
            
            remaining -= batch_size
            
        return all_data
    except: return None

# ─── Coin-adaptive Volatility Band ──────────────────────────────────────────────────
def _compute_volatility_band(close_prices, symbol=None, n_returns=50, default_multiplier=2.5):
    """
    Derive ±deviation band from recent price returns when EMA stats are incomplete.
    Tier 1 (Adaptive): Uses recent returns if available.
    Tier 2 (Categorical): Uses DNA baseline if data is sparse.
    Tier 3 (Baseline): Naked default fallback.
    """
    # Fat-tail adjustment based on asset class (Option C)
    multiplier = default_multiplier
    base_class = "UNKNOWN"
    baseline = {}
    
    if symbol:
        baseline, base_class = get_dna_baseline(symbol)
        if base_class == 'MAJOR': multiplier = 2.0
        elif base_class == 'MID-CAP': multiplier = 2.5
        elif base_class == 'SHITCOIN': multiplier = 3.5

    sample = close_prices[max(0, len(close_prices) - n_returns):]
    
    # Tier 2 / 3 Fallback if data is too sparse
    if len(sample) < 5:
        fallback_atr = baseline.get('avg_atr', 0) if baseline else 0
        if fallback_atr > 0 and len(close_prices) > 0:
            # Tier 2: Categorical ATR Fallback
            band_pct = (fallback_atr / close_prices[-1]) * 100 * multiplier
            return {"max": round(band_pct, 2), "min": round(-band_pct, 2)}
        else:
            # Tier 3: Absolute Cold Start
            return {"max": 2.0 * multiplier, "min": -2.0 * multiplier}

    # Tier 1: Real-time Variance
    returns  = [(sample[i] - sample[i-1]) / sample[i-1] * 100
                for i in range(1, len(sample)) if sample[i-1] > 0]
    variance = sum(r * r for r in returns) / max(len(returns), 1)
    band     = round(max(0.5, (variance ** 0.5) * multiplier), 2)
    return {"max": band, "min": -band}

# ─── Relative Volume (RVOL) ─────────────────────────────────────────────────────
def compute_rvol(klines, lookback: int = 20) -> dict:
    """
    Relative Volume: current candle notional (USDT) vs 20-period average.
    Returns {'vol_usdt', 'avg_usdt', 'vol_str', 'avg_str', 'ratio', 'label'}
    label: THIN (<0.5x) | NORMAL | ELEVATED (>=1.5x) | CLIMAX (>=3x)
    """
    if not klines or len(klines) < lookback + 1:
        return None
    # k[6] = quoteVolume (USDT) if available, else fallback to baseVol × close
    def _qvol(k):
        return k[6] if len(k) > 6 else float(k[5]) * float(k[4])
    cur_notional = _qvol(klines[-1])
    avg_notional = sum(_qvol(klines[i]) for i in range(-lookback - 1, -1)) / lookback
    ratio = round(cur_notional / avg_notional, 2) if avg_notional > 0 else 1.0
    label = ("CLIMAX"   if ratio >= 3.0 else
             "ELEVATED" if ratio >= 1.5 else
             "THIN"     if ratio < 0.5  else "NORMAL")
    def _fmt(v):
        if v >= 1e9: return f"${v/1e9:.2f}B"
        if v >= 1e6: return f"${v/1e6:.2f}M"
        if v >= 1e3: return f"${v/1e3:.1f}K"
        return f"${v:.0f}"
    return {
        "vol_usdt": round(cur_notional), "avg_usdt": round(avg_notional),
        "vol_str":  _fmt(cur_notional),  "avg_str":  _fmt(avg_notional),
        "ratio":    ratio,               "label":    label,
    }

# ─── Stronghold Detection ────────────────────────────────────────────────────
def _ema_series(closes, period):
    """ESS (Ehlers SuperSmoother) value list, index-aligned with closes."""
    if len(closes) < period:
        return []
    return ehlers_super_smoother(closes, period)

def _get_stronghold_klines(symbol):
    """Fetch real-time klines from WS cache for stronghold analysis.
    Uses micro and macro timeframes to find the best dynamic S/R.
    """
    data = {}
    target_tfs = ['1m', '3m', '5m', '15m', '1h']
    for tf in target_tfs:
        k = klines_mgr_get(symbol, tf)
        if k and len(k) > 650:  # Need at least 650 to compute EMA 610 reliably
            data[tf] = k
    return data

def compute_stronghold(symbol, current_price, ema_periods=None):
    """
    Scan 1H/4H klines for the EMA that price bounces from most reliably.
    Coin-agnostic: works for BTC, PEPE, RAVE, any asset.
    Weighted score = bounce_rate × log(touches) — more samples = more reliable.
    Returns: stronghold dict, deep_support dict, status string.
    """
    import math
    if ema_periods is None:
        ema_periods = [8, 13, 21, 34, 55, 89, 144, 233, 344, 610]

    klines_dict = _get_stronghold_klines(symbol)
    candidates  = []
    total_bars  = sum(len(v) for v in klines_dict.values())

    for tf, klines in klines_dict.items():
        if not klines or len(klines) < 50:
            continue
        closes = [float(k[4]) for k in klines]
        highs  = [float(k[2]) for k in klines]
        lows   = [float(k[3]) for k in klines]

        for period in ema_periods:
            series = _ema_series(closes, period)
            if not series:
                continue
            window = min(60, len(series) - 3)
            start  = len(series) - window
            touches = bounces = 0
            for i in range(start, len(series) - 2):
                ev = series[i]
                if ev is None:
                    continue
                margin = ev * 0.02
                if lows[i] <= ev + margin and highs[i] >= ev - margin:
                    touches += 1
                    if closes[i + 1] > ev:
                        bounces += 1
            if touches < 3:
                continue
            bounce_rate = bounces / touches
            score       = bounce_rate * math.log1p(touches)
            current_ema = series[-1]
            if current_ema is None:
                continue
            dist_pct = (current_price - current_ema) / current_ema * 100 if current_ema > 0 else 0
            
            # User Eye+Brain Logic: Skip EMAs that are too close to price (Not a real wall)
            # A wall needs at least 0.3% distance to act as a proper target/defense.
            if dist_pct > 35 or dist_pct < -5:
                continue
                
            abs_dist = abs(dist_pct)
            if abs_dist < 0.3:
                # Penalize score heavily if it's hugging the price, forcing it to find the NEXT wall
                score = score * 0.1 

            candidates.append({
                'tf': tf, 'period': period,
                'ema_price':   round(current_ema, 8),
                'dist_pct':    round(dist_pct, 2),
                'abs_dist':    round(abs_dist, 2),
                'touches':     touches,
                'bounce_rate': round(bounce_rate * 100, 1),
                'score':       round(score, 3),
            })

    if not candidates:
        status = 'WARMING_UP' if total_bars < 100 else 'NO_LEVEL'
        return {'stronghold': None, 'deep_support': None, 'status': status}

    # Sort by score first
    candidates.sort(key=lambda x: x['score'], reverse=True)
    stronghold = candidates[0]
    
    # Deep support: Find the next reliable wall that is explicitly lower and has safe distance
    deep_support = next((c for c in candidates[1:]
                         if c['ema_price'] < stronghold['ema_price'] * 0.98 and c['score'] > (stronghold['score'] * 0.3)), None)
                         
    return {'stronghold': stronghold, 'deep_support': deep_support, 'status': 'READY'}

def calculate_ema(prices, period):
    """Calculates Ehlers SuperSmoother (ESS) instead of standard EMA."""
    if len(prices) < period: return prices[-1]
    return ehlers_super_smoother(prices, period)[-1]

def detect_spoofing(symbol, current_bids, current_asks):
    """Compare current depth with historical snapshots to identify fake walls (spoofing)."""
    now = time.time()
    # Read BEFORE write — ensures hist is the PREVIOUS snapshot, not the current one
    hist = wall_history.get(symbol)
    wall_history[symbol] = {'bids': current_bids, 'asks': current_asks, 'ts': now}

    if not hist: return {"bid_spoof": False, "ask_spoof": False, "msg": "Calibrating..."}

    def find_decay(curr, prev, label):
        # Focus on the top 5 largest limit orders in the book
        curr_walls = sorted(curr, key=lambda x: float(x[1]), reverse=True)[:5]
        prev_walls = sorted(prev, key=lambda x: float(x[1]), reverse=True)[:5]

        # P0 GUARD: empty orderbook (thin/delisted coin) — skip, cannot determine spoof
        if not curr_walls or not prev_walls:
            return False

        # Dynamic Decay Threshold: BTC/ETH walls are very active, need deeper drop to be "spoof"
        is_major = symbol.startswith("BTC") or symbol.startswith("ETH")
        decay_trigger = 0.2 if is_major else 0.3 # BTC must drop > 80%, Alts > 70%

        spoof_found = False
        n_curr = len(curr_walls)

        for p_px, p_qty in prev_walls:
            p_px, p_qty = float(p_px), float(p_qty)
            # Find if this wall still exists or significantly decayed
            matching_curr = [float(c[1]) for c in curr if abs(float(c[0]) - p_px) < (p_px * 0.0001)]
            if not matching_curr:  # Wall vanished!
                # Guard: division safe — n_curr checked above
                avg_qty = sum(float(x[1]) for x in curr_walls) / n_curr
                # BTC needs a larger relative size to be considered a spoof wall
                size_mult = 2.0 if is_major else 1.5
                if avg_qty > 0 and p_qty > avg_qty * size_mult:
                    spoof_found = True
                    break
            else:
                curr_qty = matching_curr[0]
                # Dynamic sensitivity check
                if p_qty > 0 and curr_qty / p_qty < decay_trigger:
                    spoof_found = True
                    break
        return spoof_found

    bid_spoof = find_decay(current_bids, hist['bids'], "BID")
    ask_spoof = find_decay(current_asks, hist['asks'], "ASK")

    msg = "REAL WALLS"
    if bid_spoof and ask_spoof: msg = "DUELING SPOOFS"
    elif bid_spoof: msg = "FAKE BIDS (SPOOF)"
    elif ask_spoof: msg = "FAKE ASKS (SPOOF)"

    # ── TOP WALL DATA for UI split display ──────────────────────────────────
    # Largest single bid/ask wall: {price, usdt (notional = qty * price), status}
    def _top_wall(side_orders, is_spoof):
        if not side_orders:
            return {"price": 0, "usdt": 0, "status": "—"}
        top = max(side_orders, key=lambda x: float(x[1]))
        px  = float(top[0])
        qty = float(top[1])
        return {
            "price":  round(px, 8),
            "usdt":   round(qty * px, 2),    # notional in USDT
            "status": "SPOOF" if is_spoof else "REAL"
        }

    bid_wall_top = _top_wall(current_bids, bid_spoof)
    ask_wall_top = _top_wall(current_asks, ask_spoof)

    # Bid/Ask notional ratio — how thick is bid side vs ask side (top-5)
    def _side_notional(orders):
        walls = sorted(orders, key=lambda x: float(x[1]), reverse=True)[:5]
        return sum(float(x[1]) * float(x[0]) for x in walls)

    bid_usdt_5 = _side_notional(current_bids)
    ask_usdt_5 = _side_notional(current_asks)
    bid_ask_ratio = round(bid_usdt_5 / ask_usdt_5, 3) if ask_usdt_5 > 0 else 0.0

    return {
        "bid_spoof":     bid_spoof,
        "ask_spoof":     ask_spoof,
        "msg":           msg,
        "bid_wall_top":  bid_wall_top,    # {price, usdt, status}
        "ask_wall_top":  ask_wall_top,    # {price, usdt, status}
        "bid_ask_ratio": bid_ask_ratio,   # top-5 bid USDT / top-5 ask USDT
    }

def _update_wall_intel_history(symbol, status, bid_spoof, ask_spoof):
    """Append latest wall intel reading to rolling buffer."""
    buf = _wall_intel_history.setdefault(symbol, [])
    buf.append((status, bid_spoof, ask_spoof, time.time()))
    if len(buf) > _WALL_HIST_MAX:
        _wall_intel_history[symbol] = buf[-_WALL_HIST_MAX:]

def _compute_wall_intel_pattern(symbol):
    """Derive sustained manipulation pattern from rolling Wall Intel history.
    Returns a dict with: pattern, spoof_pct, dot_timeline (list of str codes).
    """
    buf = _safe_list(_wall_intel_history.get(symbol, []))
    if len(buf) < 2:
        return {'pattern': 'CALIBRATING', 'spoof_pct': 0, 'dot_timeline': []}

    # Encode each reading as a short code for the frontend dot timeline
    _code = {
        'REAL WALLS'       : 'R',
        'FAKE BIDS (SPOOF)': 'B',
        'FAKE ASKS (SPOOF)': 'A',
        'DUELING SPOOFS'   : 'D',
        'Calibrating...'   : 'C',
    }
    timeline   = [_code.get(r[0], '?') for r in buf]
    spoof_set  = {'B', 'A', 'D'}
    spoof_n    = sum(1 for c in timeline if c in spoof_set)
    spoof_pct  = round(spoof_n / len(timeline) * 100) if len(timeline) > 0 else 0

    # Pattern classification based on recency and trajectory
    recent   = timeline[-3:]   # last ~15s
    older    = timeline[:-3]   # everything before
    recent_spoof = sum(1 for c in recent if c in spoof_set)
    older_spoof  = sum(1 for c in older  if c in spoof_set) if older else 0
    older_tot    = len(older) or 1

    if spoof_pct == 0:
        pattern = 'CLEAN'
    elif spoof_pct >= 70:
        pattern = 'SUSTAINED_SPOOF'
    elif recent_spoof >= 2 and (older_spoof / older_tot) < 0.4:
        pattern = 'ESCALATING'        # was clean, now getting dirty
    elif recent_spoof == 0 and (older_spoof / older_tot) > 0.5:
        pattern = 'CLEARING'           # was dirty, now clean
    else:
        pattern = 'MIXED'

    return {'pattern': pattern, 'spoof_pct': spoof_pct, 'dot_timeline': timeline}

def get_optimized_stats(symbol):
    now = time.time()
    if symbol in last_update_map and (now - last_update_map[symbol]) < 1800:
        return hist_stats_cache[symbol]
    k = fetch_klines(symbol, '15m', 1500)
    if not k:
        hist_stats_cache[symbol] = None
        last_update_map[symbol] = now - 1800 + 30  # Retry in 30 seconds
        return None
    close_prices = [float(x[4]) for x in k]
    results = {}
    for p in EMA_PERIODS:
        if len(close_prices) < p:
            results[str(p)] = _compute_volatility_band(close_prices, symbol)
            continue
        mult, ema = 2/(p+1), sum(close_prices[:p])/p
        deviations = []
        for price in close_prices[p:]:
            ema = (price-ema)*mult + ema
            deviations.append((price-ema)/ema*100 if ema > 0 else 0)
        pos = sorted([d for d in deviations if d > 0], reverse=True)
        neg = sorted([d for d in deviations if d < 0])
        p_c = max(1, int(len(pos)*0.05)) if pos else 1
        n_c = max(1, int(len(neg)*0.05)) if neg else 1
        results[str(p)] = {"max": round(sum(pos[:p_c])/p_c, 2), "min": round(sum(neg[:n_c])/n_c, 2)}
    hist_stats_cache[symbol], last_update_map[symbol] = results, now
    gc.collect()
    return results

def _compute_stats_from_klines(klines):
    """Compute 95th-percentile EMA deviation stats from any klines list.
    Returns {str(period): {'max': float, 'min': float}} for EMA_PERIODS.
    Periods needing more bars than available are skipped (caller uses master fallback).
    """
    if not klines:
        return {}
    close_prices = [float(x[4]) for x in klines]
    n = len(close_prices)
    results = {}
    for p in EMA_PERIODS:
        if n < p + 20:
            continue  # insufficient history — skip, caller will use master fallback
        mult, ema_v = 2 / (p + 1), sum(close_prices[:p]) / p
        deviations = []
        for price in close_prices[p:]:
            ema_v = (price - ema_v) * mult + ema_v
            deviations.append((price - ema_v) / ema_v * 100 if ema_v > 0 else 0)
        pos = sorted([d for d in deviations if d > 0], reverse=True)
        neg = sorted([d for d in deviations if d < 0])
        p_c = max(1, int(len(pos) * 0.05)) if pos else 1
        n_c = max(1, int(len(neg) * 0.05)) if neg else 1
        pos_val = (round(sum(pos[:p_c]) / p_c, 2) if pos
                   else round(-(sum(neg[:n_c]) / n_c), 2) if neg else 1.0)
        neg_val = (round(sum(neg[:n_c]) / n_c, 2) if neg else -pos_val)
        results[str(p)] = {"max": pos_val, "min": neg_val}
    return results


def get_hist_stats_for_tf(symbol, tf, master_fallback=None):
    """Return per-TF EMA deviation stats using WS klines cache.
    Falls back to master_fallback (15m 1500-bar stats) for EMA periods
    that need more bars than the current TF cache holds.
    """
    cache_key = f"{symbol}_{tf}"
    now = time.time()
    cached = _hist_stats_tf_cache.get(cache_key)
    if cached and (now - cached['ts']) < _HIST_TF_TTL.get(tf, 900):
        return cached['data']
    klines = klines_mgr_get(symbol, tf)
    raw = _compute_stats_from_klines(klines) if klines else {}
    # Fill periods without enough bars using master_fallback (15D 15m stats)
    if master_fallback:
        closes_fb = [float(k[4]) for k in klines] if klines else []
        for p in EMA_PERIODS:
            if str(p) not in raw:
                # Master fallback (15D 15m stats) first; if period also missing there,
                # compute a volatility-based band from available klines
                raw[str(p)] = (master_fallback.get(str(p))
                               or _compute_volatility_band(closes_fb, symbol))
    _hist_stats_tf_cache[cache_key] = {'data': raw, 'ts': now}
    return raw


def _update_cvd_history(symbol, cvd_val):
    """Append latest CVD reading to per-symbol rolling deque (capped at _CVD_HIST_MAX)."""
    now = time.time()
    if symbol not in _cvd_history:
        _cvd_history[symbol] = deque(maxlen=_CVD_HIST_MAX)
    _cvd_history[symbol].append((cvd_val, now))


def _compute_cvd_velocity(symbol):
    """
    Compute CVD trend & rate-of-change from the rolling buffer (last 60s).
    Returns dict with 5m history for dual-sparkline.
    """
    buf = _safe_list(_cvd_history.get(symbol, []))
    # 60s window for velocity calculation (last 12 points at 5s polling)
    vel_buf = buf[-12:] if len(buf) >= 12 else buf
    
    # ~7.5m history for the UI Dual-Sparkline (Canvas)
    hist_cvd = [round(v, 0) for v, _ in buf]
    hist_ts  = [round(t, 1) for _, t in buf]
    p_buf = _safe_list(_price_history.get(symbol, []))
    hist_price = [round(p, 4) for p, _ in p_buf]

    if len(vel_buf) < 3:
        return {'velocity': 0, 'trend': 'LOADING', 'direction': 'BUY', 'delta': 0, 'history': hist_cvd, 'price_history': hist_price, 'timestamps': hist_ts}

    vals  = [c for c, _ in vel_buf]
    times = [t for _, t in vel_buf]
    latest_cvd  = vals[-1]
    oldest_cvd  = vals[0]
    delta       = latest_cvd - oldest_cvd
    time_span   = times[-1] - times[0]
    velocity    = (delta / time_span * 60) if time_span > 1 else 0
    direction   = 'BUY' if latest_cvd >= 0 else 'SELL'

    # Check for sign reversal (most actionable signal)
    sign_changes = sum(
        1 for i in range(1, len(vals))
        if (vals[i] >= 0) != (vals[i - 1] >= 0)
    )
    if sign_changes >= 1:
        trend = 'REVERSING'
    else:
        # Compare first-half avg vs second-half avg (momentum direction)
        mid        = max(1, len(vals) // 2)
        first_avg  = sum(vals[:mid]) / mid
        second_avg = sum(vals[mid:]) / max(len(vals) - mid, 1)
        ref        = max(abs(latest_cvd), abs(oldest_cvd), 1000)   # avoid div/0
        chg_pct    = (second_avg - first_avg) / ref

        if abs(chg_pct) < 0.03:
            trend = 'FLAT'
        # Moving further in the dominant direction (same sign)
        elif (chg_pct > 0 and latest_cvd >= 0) or (chg_pct < 0 and latest_cvd < 0):
            trend = 'ACCEL'
        # Moving toward zero (momentum decaying)
        else:
            trend = 'FADING'

    # Task 1.4: CVD Acceleration — rate of change over last 3 readings.
    # Positive = CVD getting more bullish. Negative = CVD getting more bearish.
    # Used as data prep for Phase 3 gating; does not affect FIRE logic now.
    _last3_vals = vals[-3:] if len(vals) >= 3 else vals
    _cvd_accel = 0.0
    if len(_last3_vals) >= 2:
        _cvd_accel = (_last3_vals[-1] - _last3_vals[0]) / max(len(_last3_vals) - 1, 1)

    return {
        'velocity'    : round(velocity, 0),
        'trend'       : trend,
        'direction'   : direction,
        'delta'       : round(delta, 0),
        'acceleration': round(_cvd_accel, 0),
        'history'     : hist_cvd,
        'price_history': hist_price,
        'timestamps'  : hist_ts,
    }


# ─── Price History & Absorption Index (Sentinel v16.2) ───────────────────────

def _update_price_history(symbol, price):
    """Append current price to per-symbol rolling deque for AIx range calc."""
    if symbol not in _price_history:
        _price_history[symbol] = deque(maxlen=_PRICE_HIST_MAX)
    _price_history[symbol].append((price, time.time()))


def _compute_price_range(symbol):
    """Compute price range % over the buffer window. Returns (high-low)/mid*100. Single pass."""
    buf = _safe_list(_price_history.get(symbol))
    if not buf or len(buf) < 3:
        return 0.0
    hi = lo = buf[0][0]
    for p, _ in buf:
        if p > hi: hi = p
        if p < lo: lo = p
    mid = (hi + lo) / 2
    if mid == 0:
        return 0.0
    return (hi - lo) / mid * 100


def _compute_atr(klines, period=14):
    """Average True Range using Wilder's smoothing. Returns ATR in price units."""
    if not klines or len(klines) < period + 1:
        if klines and len(klines) >= 3:
            return sum(float(k[2]) - float(k[3]) for k in klines[-min(period, len(klines)):]) / min(period, len(klines))
        return 0.0
    trs = []
    for i in range(1, len(klines)):
        h, l = float(klines[i][2]), float(klines[i][3])
        c_prev = float(klines[i-1][4])
        trs.append(max(h - l, abs(h - c_prev), abs(l - c_prev)))
    atr = sum(trs[:period]) / period
    for tr in trs[period:]:
        atr = (atr * (period - 1) + tr) / period
    return atr


def _calc_counter_zone(symbol, mode, curr_price, srsi_4h, klines_15m):
    """Counter-trend bounce zone — only active at SRSI 4H extremes (<10 or >90).
    Provides swing-based entry/TP/SL with ATR width for structured counter-trend entries.
    Returns None if not active, or dict with zone data.
    """
    # Gate 1: SRSI 4H must be extreme
    if mode == 'SHORT' and srsi_4h > 10:
        return None
    if mode == 'LONG' and srsi_4h < 90:
        return None
    # Gate 2: Need enough kline data
    if not klines_15m or len(klines_15m) < 30:
        return None
    # Swing detection (last 20 candles ≈ 5 hours)
    recent = klines_15m[-20:]
    lows   = [float(k[3]) for k in recent]
    highs  = [float(k[2]) for k in recent]
    swing_low  = min(lows)
    swing_high = max(highs)
    atr = _compute_atr(klines_15m, period=14)
    if atr <= 0:
        return None
    if mode == 'SHORT':  # Counter = LONG bounce
        c_entry   = swing_low
        c_tp      = swing_high  # Institutional logic: target the structural high
        c_sl      = swing_low - atr * 1.5
        direction = 'COUNTER_LONG'
    else:  # Counter = SHORT fade
        c_entry   = swing_high
        c_tp      = swing_low   # Institutional logic: target the structural low
        c_sl      = swing_high + atr * 1.5
        direction = 'COUNTER_SHORT'
    risk   = abs(c_entry - c_sl)
    reward = abs(c_tp - c_entry)
    rr     = reward / risk if risk > 0 else 0
    # Deep extremes (>95 / <5) get relaxed R:R gate
    rr_threshold = 1.0 if (srsi_4h > 95 or srsi_4h < 5) else 1.25
    if rr < rr_threshold:
        return None

    # Safety Valve: Ensure no zero/negative prices reach the UI
    if c_entry <= 0 or c_tp <= 0 or c_sl <= 0:
        return None
    return {
        'active': True, 'direction': direction,
        'entry': round(c_entry, 6), 'tp': round(c_tp, 6), 'sl': round(c_sl, 6),
        'rr': round(rr, 2), 'swing_low': round(swing_low, 6), 'swing_high': round(swing_high, 6),
        'srsi_4h': srsi_4h, 'atr': round(atr, 6),
    }


def _adaptive_sl_multiplier(klines_15m):
    """Scale SL by current ATR(14) / historical ATR(50). Clamped [0.7, 3.0]."""
    if not klines_15m or len(klines_15m) < 55:
        return 1.0
    current_atr    = _compute_atr(klines_15m, period=14)
    historical_atr = _compute_atr(klines_15m, period=50)
    if historical_atr <= 0:
        return 1.0
    return max(0.7, min(3.0, current_atr / historical_atr))


def _calc_absorption_index(symbol, cvd_val, rvol_data, is_parabolic):
    """
    Absorption Index (AIx) — Wyckoff Effort vs Result divergence detector.

    High AIx = large CVD effort with minimal price movement = institutional absorption.
    Returns dict with phase detection for FIRE collaboration.
    """
    price_range = _compute_price_range(symbol)
    buf = _safe_list(_price_history.get(symbol))
    buf_len = len(buf) if buf else 0

    # Guard 1: minimum data
    if buf_len < 5:
        return {'aix': 0, 'phase': None, 'active': False, 'cvd_direction': 'BUY', 'price_range': 0}

    # Guard 2: RVOL must be real (>= 0.7)
    rvol_5m = (rvol_data.get('5m', {}) or {}).get('ratio', 0)
    if rvol_5m < 0.7:
        return {'aix': 0, 'phase': None, 'active': False, 'cvd_direction': 'BUY' if cvd_val >= 0 else 'SELL', 'price_range': round(price_range, 4)}

    # Guard 3: skip Air Pocket (parabolic + wide range + low vol = not absorption)
    if is_parabolic and price_range > 0.25 and rvol_5m < 0.70:
        return {'aix': 0, 'phase': None, 'active': False, 'cvd_direction': 'BUY' if cvd_val >= 0 else 'SELL', 'price_range': round(price_range, 4)}

    # Core formula: AIx = |CVD| / max(price_range%, 0.005)
    aix = abs(cvd_val) / max(price_range, 0.005)
    direction = 'BUY' if cvd_val >= 0 else 'SELL'

    # Phase detection
    phase = None
    if aix > 3.0 and price_range < 0.25:
        if cvd_val < -500:      # Net selling but price flat = stealth accumulation
            phase = 'ACCUMULATION'
        elif cvd_val > 500:     # Net buying but price flat = stealth distribution
            phase = 'DISTRIBUTION'

    return {
        'aix': round(aix, 2),
        'phase': phase,
        'active': aix > 3.0 and price_range < 0.25,
        'cvd_direction': direction,
        'price_range': round(price_range, 4),
    }

# ── TRI-FACTOR FUSION: HELPER FUNCTIONS ──────────────────────────────────────

def _update_cvd_accel(symbol, cvd_val):
    """Task 1.2: Maintain CVD ringbuffer for 3-second acceleration calc."""
    now = time.time()
    if symbol not in _cvd_accel_hist:
        _cvd_accel_hist[symbol] = deque(maxlen=10)
    _cvd_accel_hist[symbol].append((now, cvd_val))


def _get_cvd_accel(symbol):
    """Return CVD acceleration = (cvd_now - cvd_3s_ago) / 3 in $/s²."""
    buf = _safe_list(_cvd_accel_hist.get(symbol))
    if not buf or len(buf) < 2:
        return 0.0
    now_ts, now_cvd = buf[-1]
    # Find sample closest to 3 seconds ago
    target_ts = now_ts - 3.0
    ref = min(buf, key=lambda x: abs(x[0] - target_ts))
    dt = now_ts - ref[0]
    if dt < 0.5:
        return 0.0
    return (now_cvd - ref[1]) / dt


def _capture_depth_snapshot(symbol, bids, asks, curr_price, wall_price):
    """Task 1.1: Store single depth snapshot per symbol with 10-second TTL."""
    _depth_snapshot[symbol] = {
        'bids': bids[:10], 'asks': asks[:10],
        'wall_price': wall_price,
        'ts': time.time()
    }


def _detect_absorption(symbol, mode, curr_price, cvd_accel, atr_5m, cvd_divisor, poc_price):
    """Task 1.3: Tri-Factor Fusion Engine.
    Returns (signal, absorption_price, tp_level, strength) or ("NONE", 0, 0, 0).
    Strength 1: Footprint Exhaustion only
    Strength 2: Footprint + Depth Wall confirmation
    Strength 3: Footprint + Depth Wall + CVD Accel (Institutional Grade)
    """
    try:
        fp = _rt_footprint.get(symbol, {})
        if len(fp) < 3:
            return "NONE", 0.0, 0.0, 0
            
        # Proportional thresholds
        vol_threshold = cvd_divisor * 0.3
        tick_atr = atr_5m * 0.1
        
        # Depth check
        snap = _depth_snapshot.get(symbol)
        snap_valid = snap and (time.time() - snap.get('ts', 0)) < 10.0
        
        absorption_price = 0.0
        best_vol = 0.0
        strength = 1
        
        for bucket_p, data in fp.items():
            total_vol = data['buy'] + data['sell']
            if total_vol < vol_threshold: continue
            if abs(bucket_p - curr_price) > (tick_atr * 4): continue
            
            # Anti-fakeout: CVD must OPPOSE price action
            if mode == "LONG" and cvd_accel >= 0: continue
            if mode == "SHORT" and cvd_accel <= 0: continue
            
            # Found candidate! Check depth for Strength 2
            wall_found = False
            if snap_valid and snap.get('wall_price', 0) > 0:
                wall_dist = abs(snap['wall_price'] - bucket_p) / bucket_p
                if wall_dist <= 0.01: wall_found = True
            
            if total_vol > best_vol:
                best_vol = total_vol
                absorption_price = bucket_p
                if wall_found:
                    # Check CVD Accel extreme for Strength 3
                    accel_mag = abs(cvd_accel)
                    if accel_mag > (cvd_divisor * 0.5): # Extreme institutional agression
                        strength = 3
                    else:
                        strength = 2
                else:
                    strength = 1

        if absorption_price == 0.0:
            return "NONE", 0.0, 0.0, 0

        signal = "ABSORPTION_LONG" if mode == "LONG" else "ABSORPTION_SHORT"
        
        # TP Level: Exhaustion point (POC or weakest opposing bucket)
        tp_level = 0.0
        opposing_buckets = [
            (p, d['buy'] + d['sell'])
            for p, d in fp.items()
            if (mode == "LONG" and p > (poc_price or absorption_price))
            or (mode == "SHORT" and p < (poc_price or absorption_price))
        ]
        if opposing_buckets:
            # Filter buckets that are too close to current price to prevent 0% targets
            min_dist = atr_5m * 0.5
            valid_targets = [x for x in opposing_buckets if abs(x[0] - curr_price) > min_dist]
            if valid_targets:
                weakest = min(valid_targets, key=lambda x: x[1])
                tp_level = weakest[0]
            else:
                tp_level = 0.0
        
        # --- Task 1.4: Institutional Trap Override ---
        # If Price-POC divergence is high and POC is stagnant while CVD is opposing action.
        poc_metrics = _calculate_poc_divergence(symbol, curr_price)
        # 0.5% Divergence threshold (ATR-normalized in future if needed)
        if poc_metrics['stagnant'] and abs(poc_metrics['div_pct']) > 0.5:
            # Confirming with CVD accel (opposing the price deviation)
            if (poc_metrics['div_pct'] > 0 and cvd_accel < 0) or (poc_metrics['div_pct'] < 0 and cvd_accel > 0):
                signal = "INSTITUTIONAL_TRAP"
                strength = 3
                tp_level = poc_price # Targeted back to fair value
            
        return signal, absorption_price, tp_level, strength

    except Exception:
        return "NONE", 0.0, 0.0, 0

def _calculate_poc_divergence(symbol, curr_price):
    """
    Calculate divergence between current price and POC rail.
    Institutional Trap logic: Price moves away while POC (Fair Value) is stagnant.
    """
    hist = _safe_list(_poc_history.get(symbol, []))
    if len(hist) < 10:
        return {'div_pct': 0.0, 'stagnant': False, 'slope': 0.0}
    
    last_pocs = [p for p, t in hist[-10:]]
    # Simple slope (first vs last in window)
    slope = (last_pocs[-1] - last_pocs[0]) / last_pocs[0] * 100 if last_pocs[0] > 0 else 0
    
    # Stagnant if POC hasn't moved more than 0.05% in the window
    stagnant = abs(slope) < 0.05
    
    current_poc = last_pocs[-1]
    div_pct = (curr_price - current_poc) / current_poc * 100 if current_poc > 0 else 0
    
    return {
        'div_pct': round(div_pct, 4),
        'stagnant': stagnant,
        'slope': round(slope, 4)
    }


def _calculate_orderflow_divergence(symbol):
    """Correlation between Delta and Price Change (last 10 clusters)"""
    with _rt_forensics_lock:
        div_data = _safe_list(_rt_divergence.get(symbol, []))
    if len(div_data) < 5: return 0.0
    
    # Simple correlation proxy
    deltas = [d[1] for d in div_data]
    price_chgs = [d[2] for d in div_data]
    
    # Detect specific divergence types
    bull_traps = 0 # Price UP, Delta DOWN
    bear_traps = 0 # Price DOWN, Delta UP
    
    for i in range(len(deltas)):
        if price_chgs[i] > 0 and deltas[i] < 0:
            bull_traps += 1
        elif price_chgs[i] < 0 and deltas[i] > 0:
            bear_traps += 1
            
    # Calculate score based on dominant trap
    if bear_traps > bull_traps:
        return bear_traps / len(div_data) # Positive = Accumulation Divergence (Price down, Delta up)
    elif bull_traps > bear_traps:
        return -(bull_traps / len(div_data)) # Negative = Distribution Divergence (Price up, Delta down)
        
    return 0.0


from engine.macro_usdt import get_usdt_dominance

CROSS_COIN_MACRO_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "cross_coin_forensics.json")
_macro_cache = {"data": None, "ts": 0}

def get_cross_coin_macro():
    global _macro_cache
    now = time.time()
    if now - _macro_cache["ts"] < 60:
        return _macro_cache["data"]
    
    try:
        if os.path.exists(CROSS_COIN_MACRO_FILE):
            with open(CROSS_COIN_MACRO_FILE, 'r') as f:
                data = json.load(f)
            
            phases = {}
            total = len(data)
            for sym, info in data.items():
                p = info.get("phase", "UNKNOWN")
                phases[p] = phases.get(p, 0) + 1
                
            summary = {k: round(v/total*100, 1) for k, v in phases.items()} if total > 0 else {}
            
            _macro_cache["data"] = {
                "total_shitcoins": total,
                "phase_distribution_pct": summary,
                "raw_data": data
            }
            _macro_cache["ts"] = now
            return _macro_cache["data"]
    except Exception as e:
        print(f"[ENGINE] Error reading macro shitcoin data: {e}")
        pass
        
    return None

def get_omni_api_data(symbol, mode_override=None, srsi_mode='standard', ehlers_k=3, rsi_len=14, is_background=False):
    t_start = time.time()
    """Auto-detects LONG/SHORT from EMA structural alignment. mode_override is silently ignored.
    is_background=True: caller is a background logger — must NOT touch _active_symbol or Footprint state.
    """
    try:
        t0 = time.time()
        symbol = symbol.upper().strip()
        if len(symbol) < 3: 
            return {"error": "Invalid symbol"}
            
        global _active_symbol

        if not is_background:
            _active_symbol = symbol
            
        # print(f"[ENGINE] Processing {symbol} (bg={is_background})...", flush=True)
        _last_ws_ping[symbol] = time.time()  # Option D heartbeat update
        _ws_ensure(symbol) # Ensure Phase 1 & 2 WS is hot
        
        # ── Multi-Symbol Footprint Management ──
        # Allow up to 5 symbols to have active footprints simultaneously (supports multi-tab)
        if not is_background:
            with _rt_forensics_lock:
                if symbol not in _rt_footprint:
                    # If we have too many, drop the oldest one that isn't the current
                    if len(_rt_footprint) >= 5:
                        oldest_sym = next(iter(_rt_footprint)) 
                        _rt_footprint.pop(oldest_sym, None)
                        print(f"[ENGINE] Footprint Cache Full. Dropped {oldest_sym}", flush=True)
                    _rt_footprint[symbol] = {}

        # Footprint Cleanup (keep only last 15 minutes of bins to prevent leak)
        with _rt_forensics_lock:
            if symbol in _rt_footprint:
                # Extended Footprint History (15 Minutes) - Safe because bins are memory-efficient
                cutoff_ms = int(time.time() * 1000) - 900000
                keys_to_del = [b for b, data in _rt_footprint[symbol].items() if data['ts'] < cutoff_ms]
                for k in keys_to_del: _rt_footprint[symbol].pop(k)
                
                # ── Hard Bucket Cap (Audit Finding #4: OOM Prevention) ────────
                # Even within 15 minutes, extreme volatility on low-price assets
                # can create thousands of unique price buckets. Cap at 5000.
                _MAX_FP_BUCKETS = 5000
                fp_dict = _rt_footprint[symbol]
                if len(fp_dict) > _MAX_FP_BUCKETS:
                    sorted_buckets = sorted(fp_dict.items(), key=lambda x: x[1]['ts'])
                    to_evict = len(fp_dict) - _MAX_FP_BUCKETS
                    for bucket_key, _ in sorted_buckets[:to_evict]:
                        fp_dict.pop(bucket_key, None)
        
        # ── Real-time Wall Intel Integration (Phase 2) ──
        spoof_signal = {"bid_spoof": False, "ask_spoof": False, "msg": "Real-time...ing"}
        curr_price = None
        with _rt_forensics_lock:
            rt_d = _rt_depth.get(symbol)
            if rt_d:
                spoof_signal = detect_spoofing(symbol, rt_d['bids'], rt_d['asks'])
            curr_price = _rt_price.get(symbol)
        
        if not curr_price:
            ticker = fetch(f"https://fapi.binance.com/fapi/v1/ticker/price?symbol={symbol}", ttl=2)
            if not ticker or "error" in ticker or "price" not in ticker: 
                print(f"[ENGINE] Error: Ticker not found for {symbol}. Response: {ticker}", flush=True)
                return {"error": "Symbol not found"}
            curr_price = float(ticker['price'])
            
        hist_raw = get_optimized_stats(symbol)
        if not hist_raw: return {"error": "History data failed"}
        mtf_ema_map, mtf_current = {}, {}
        for tf in TF_LIST:
            k = klines_mgr_get(symbol, tf)     # WS cache (warm once, update live)
            if not k: continue
            prices = [float(x[4]) for x in k]; prices[-1] = curr_price
            tf_emas = {p: calculate_ema(prices, p) for p in EMA_PERIODS}
            if tf == '15m': mtf_ema_map = tf_emas
            mtf_current[tf] = {p: (curr_price - tf_emas[p]) / tf_emas[p] * 100 if tf_emas[p] > 0 else 0.0 for p in EMA_PERIODS}
        if not mtf_ema_map: return {"error": "Data stream failed"}

        # ── MTF Bias calculations across all intervals ──
        mtf_bias_payload = {}
        for tf in ['1m', '3m', '5m', '15m', '1h', '4h', '1d']:
            k = klines_mgr_get(symbol, tf)
            if not k: continue
            prices = [float(x[4]) for x in k]
            prices[-1] = curr_price
            ema8_val = calculate_ema(prices, 8)
            ema21_val = calculate_ema(prices, 21)
            ema55_val = calculate_ema(prices, 55)
            
            # EMA 8 vs 21 gap
            gap_8_21 = (ema8_val - ema21_val) / ema21_val * 100 if ema21_val > 0 else 0.0
            if gap_8_21 > 0.1:
                ema8_21_bias = "LONG"
            elif gap_8_21 < -0.1:
                ema8_21_bias = "SHORT"
            else:
                mid_ribbon = (ema8_val + ema21_val) / 2
                ema8_21_bias = "LONG" if curr_price >= mid_ribbon else "SHORT"
                
            # EMA 21 vs 55
            ema21_55_bias = "UPTREND" if ema21_val > ema55_val else "DOWNTREND"
            
            mtf_bias_payload[tf] = {
                "ema8_21": ema8_21_bias,
                "ema21_55": ema21_55_bias,
                "gap_pct": round(gap_8_21, 3)
            }
        if srsi_mode == 'ehlers':
            srsi_map = {}
            srsi_info_map = {}
            for tf in TF_LIST + ['1h', '4h', '1d']:
                k_val = ehlers_k.get(tf, 3) if isinstance(ehlers_k, dict) else ehlers_k
                r_val = rsi_len.get(tf, 14) if isinstance(rsi_len, dict) else rsi_len
                srsi_map[tf] = round(get_srsi_value_ehlers(symbol, tf, curr_price, k_val, r_val), 0)
                srsi_info_map[tf] = get_srsi_full_ehlers(symbol, tf, curr_price, k_val, r_val)
        else:
            _adaptive = (srsi_mode == 'adaptive')
            srsi_map = {tf: round(get_srsi_value(symbol, tf, curr_price, adaptive=_adaptive, rsi_len=(rsi_len.get(tf, 14) if isinstance(rsi_len, dict) else rsi_len)), 0) for tf in TF_LIST + ['1h', '4h', '1d']}
            srsi_info_map = {tf: get_srsi_full(symbol, tf, curr_price, adaptive=_adaptive, rsi_len=(rsi_len.get(tf, 14) if isinstance(rsi_len, dict) else rsi_len)) for tf in TF_LIST + ['1h', '4h', '1d']}
        srsi_15m = srsi_map.get('15m', 50)
        srsi_1h  = srsi_map.get('1h', 50)
        # SRSI 1H direction: falling = turning down from previous poll (key SHORT timing signal)
        _srsi_1h_prev = _srsi_prev.get(symbol)
        srsi_1h_falling = (_srsi_1h_prev is not None) and (srsi_1h < _srsi_1h_prev)
        srsi_1h_rising  = (_srsi_1h_prev is not None) and (srsi_1h > _srsi_1h_prev)
        _srsi_prev[symbol] = srsi_1h
        # ── MTF EMAs for macro bias (15m base) ──
        ema8, ema21 = mtf_ema_map[8], mtf_ema_map[21]
        
        # ── NEW: DYNAMIC STRONGHOLD + SRSI VALIDATION MODE (v21.5 - Scalping Focus) ──
        # Pre-compute ATRs for risk management and gating
        _k5_cache = klines_mgr_get(symbol, '5m') or []
        _atr_5m = round(_compute_atr(_k5_cache, 14), 8) if _k5_cache and len(_k5_cache) >= 15 else 0.0

        # Temporary compute early to feed the mode gate:
        _k_1m_early = klines_mgr_get(symbol, '1m') or []
        _atr_1m_early = _compute_atr(_k_1m_early, 14) if _k_1m_early else _atr_5m
        _lte_early = _lte.update(symbol, _k_1m_early, _atr_1m_early) if _k_1m_early else {}
        _lte_st = _lte_early.get('lte_state', '')

        # 1. Top Priority: Liquidity Sweep (Pure Price Action)
        if _lte_early.get('lte_sweep_active') and 'REJECT' in _lte_st:
            if 'REJECT HIGH' in _lte_st:
                mode = "SHORT"
            elif 'REJECT LOW' in _lte_st:
                mode = "LONG"
            else:
                mode = "LONG" if ema8 >= ema21 else "SHORT"
        else:
            # 2. Second Priority: Dynamic Stronghold + SRSI
            sh_data_live = compute_stronghold(symbol, curr_price)
            sh = sh_data_live.get('stronghold', {})
            sh_ema_price = sh.get('ema_price', 0) if sh else 0
            dist_to_sh = (curr_price - sh_ema_price) / sh_ema_price * 100 if sh_ema_price > 0 else 999
            
            if abs(dist_to_sh) < 0.5:
                # Near Stronghold, SRSI validates
                if srsi_15m < 20: mode = "LONG"
                elif srsi_15m > 80: mode = "SHORT"
                else: mode = "LONG" if curr_price >= sh_ema_price else "SHORT"
            else:
                # 3. Fallback: Structural alignment
                ema_gap_pct = (ema8 - ema21) / ema21 * 100 if ema21 > 0 else 0.0
                if ema_gap_pct > 0.1: mode = "LONG"
                elif ema_gap_pct < -0.1: mode = "SHORT"
                else:
                    mode = "LONG" if ema8 >= ema21 else "SHORT"

        # ── Phase 4: Risk Management Calibration (Dynamic Ceiling) ──
        _atr_1m = _compute_atr(klines_mgr_get(symbol, '1m') or [], 14) or _atr_5m
        
        # Volatility check for downshifting
        if _atr_5m > (curr_price * 0.015): 
            sl_gap = _atr_1m * 1.5
        else:
            sl_gap = _atr_5m * 1.2
            
        # Re-inject Statistical DNA (Historical Deviation Grid)
        # We fetch the exact historical stretch limit for the active Stronghold.
        best_p = sh.get('period', 89) if sh else 89
        _tf = sh.get('tf', '15m') if sh else '15m'
        _stats = get_hist_stats_for_tf(symbol, _tf)
        _sh_dev = _stats.get(str(best_p), {'max': 1.6, 'min': -1.6})
        
        _anchor_ema = sh_ema_price if sh_ema_price > 0 else mtf_ema_map.get(best_p, curr_price)
        
        if mode == "LONG":
            # SCALPING TACTICAL TARGETS (High Leverage 20x-50x)
            # Entry Zone: Tight pocket using 1m ATR for precision sniper entries
            entry_bounds = [curr_price - _atr_1m_early, curr_price]
            # Target TP: 2.5x 5m ATR from current price (Aggressive Scalp TP)
            primary_tp = curr_price + (_atr_5m * 2.5)
            # Stop Loss: 1.5x 5m ATR (Strict cutoff to prevent liquidation at high leverage)
            retest_sl = curr_price - sl_gap
            target_label = "DYNAMIC_TP(SCALP_ATR)"
        else:
            # SCALPING TACTICAL TARGETS (High Leverage 20x-50x)
            entry_bounds = [curr_price, curr_price + _atr_1m_early]
            primary_tp = curr_price - (_atr_5m * 2.5)
            retest_sl = curr_price + sl_gap
            target_label = "DYNAMIC_TP(SCALP_ATR)"
            
        # ── TENSION CALCULATION (Fix for Reversal Probability bug) ──
        max_tension = -1.0
        for _p in [55, 89, 144, 233, 344, 610]:
            _act = mtf_current.get('15m', {}).get(_p, 0)
            _stats = hist_raw.get(str(_p), {'max': 1.0, 'min': -1.0})
            _denom = abs(_stats.get('max', 1.0) if _act > 0 else _stats.get('min', -1.0)) or 0.001
            _tension = abs(_act) / _denom
            if _tension > max_tension: max_tension = _tension

        # ── CVD: WebSocket Balanced / Optimized (Phase 1) ──────────────────────────
        cvd_val, taker_ratio = 0, 1.0
        try:
            with _rt_forensics_lock:
                q = _rt_cvd_trades.get(symbol)
                now_ms = int(time.time() * 1000)
                # Clear stuck WS cache if no trades received for > 90 seconds
                if q and len(q) > 0 and (now_ms - q[-1][0] > 90000):
                    q.clear()
                    
                if q and len(q) > 0:
                    latest_ts = q[-1][0]
                    start_ms = latest_ts - 60000
                    buy_v, sell_v = 0, 0
                    for ts, val, is_buy in q:
                        if ts >= start_ms:
                            if is_buy: buy_v += val
                            else:      sell_v += val
                    cvd_val = buy_v - sell_v
                    if sell_v > 0: taker_ratio = buy_v / sell_v
                else:
                    # Fallback to REST only if WS is not warm yet
                    start_ms  = now_ms - 60000
                    trades    = fetch(
                        f"https://fapi.binance.com/fapi/v1/aggTrades"
                        f"?symbol={symbol}&startTime={start_ms}&endTime={now_ms}",
                        ttl=2
                    )
                    buy_v, sell_v = 0, 0
                    for t in (trades if isinstance(trades, list) else []):
                        v = float(t['q']) * float(t['p'])
                        if not t['m']: cvd_val += v; buy_v += v
                        else:          cvd_val -= v; sell_v += v
                    if sell_v > 0: taker_ratio = buy_v / sell_v
        except: pass
        
        # ── POC Forensic Update ──
        # Find bucket with max volume in the current footprint
        current_poc = 0.0
        with _rt_forensics_lock:
            fp = _rt_footprint.get(symbol, {})
            if fp:
                max_v = -1.0
                for p_lvl, p_data in fp.items():
                    vol = p_data['buy'] + p_data['sell']
                    if vol > max_v:
                        max_v = vol
                        current_poc = p_lvl
        
        _update_poc_history(symbol, current_poc)
        poc_payload = _compute_poc_payload(symbol)
        
        _update_cvd_history(symbol, cvd_val)
        _update_cvd_accel(symbol, cvd_val)   # Task 1.2: feed accel ringbuffer
        cvd_accel = _get_cvd_accel(symbol)   # $/s²: negative = sell pressure accelerating
        _update_price_history(symbol, curr_price)  # Ensure updated before cvd_vel for sync
        cvd_vel     = _compute_cvd_velocity(symbol)
        # Parabolic regime: data-driven threshold (75% of coin's own EMA610 historical extreme)
        # Prevents false triggers on BTC/ETH; correctly fires for assets with actual parabolic history
        _hist_610     = hist_raw.get('610', {})
        _hist_610_ext = max(abs(_hist_610.get('max', 80.0)), abs(_hist_610.get('min', 80.0)))
        _para_thresh  = max(40.0, _hist_610_ext * 0.75)   # 75% of historical extreme, floor 40%
        is_parabolic  = abs(mtf_current.get('15m', {}).get(610, 0)) > _para_thresh

        # ── Asset Classification ───────────────────────────────────────────────
        ticker_24h = fetch(f"https://fapi.binance.com/fapi/v1/ticker/24hr?symbol={symbol}", ttl=60)
        vol_24h = float(ticker_24h.get('quoteVolume', 50000000.0)) if isinstance(ticker_24h, dict) else 50000000.0
        trades_count = float(ticker_24h.get('count', 1)) if isinstance(ticker_24h, dict) else 1.0

        density = vol_24h / trades_count if trades_count > 0 else 0
        cg_rank = 9999
        asset_class = 'UNKNOWN'
        
        try:
            if vol_24h >= 500_000_000:
                if density > 300: asset_class = 'MAJOR (ACTIVE)'
                elif density >= 100: asset_class = 'MAJOR'
                else: asset_class = 'MAJOR (DORMANT)'
            elif vol_24h >= 150_000_000:
                if density > 300: asset_class = 'MID-CAP (HOT)'
                elif density >= 100: asset_class = 'MID-CAP'
                else: asset_class = 'SHITCOIN (ILLIQUID MID-CAP)'
            else:
                if density > 300: asset_class = 'SHITCOIN (PUMP/MANIPULATED)'
                else: asset_class = 'SHITCOIN'
        except Exception as e:
            print(f"[ENGINE] Classification Error: {e}")

        # --- DNA PROFILING (Institutional Forensic v20.0) ---
        f_data = funding_forensics(symbol)
        f_rate_abs = abs(f_data.get('rate', 0))
        dev_610 = hist_raw.get('610', {"max": 0, "min": 0})
        max_610_dev = max(abs(dev_610['max']), abs(dev_610['min']))
        
        # Adjust toxic multiplier based on asset class
        is_major = "MAJOR" in asset_class or symbol.startswith("BTC") or symbol.startswith("ETH")
        is_shitcoin = "SHITCOIN" in asset_class
        if is_major: toxic_mult = 2.0
        elif is_shitcoin: toxic_mult = 0.5  # Shitcoins get flagged as toxic much faster
        else: toxic_mult = 1.0
        
        is_toxic = f_rate_abs > (0.03 * toxic_mult) or max_610_dev > (10.0 * toxic_mult)
        _dna_is_toxic = is_toxic or is_parabolic

        # --- SURGICAL LOGIC v15.5 (auto-mode aware) ---
        # NOTE: ema_aligned is REMOVED — it is always True by construction because mode is
        # derived directly from ema8 vs ema21. Including it was a tautology (dead code).
        momentum      = (curr_price > ema8) if mode == "LONG" else (curr_price < ema8)
        htf_safe      = (srsi_1h < 85)      if mode == "LONG" else (srsi_1h > 15)
        is_aggressive = (taker_ratio > 1.15) if mode == "LONG" else (taker_ratio < 0.85)

        # P3: Minimum CVD noise floor — $100 USDT. Prevents micro-cap CVD noise
        # (e.g. $12 net flow) from passing as a real directional signal.
        _CVD_NOISE_FLOOR = 100.0

        # Layer 1 — structural flow: momentum + CVD direction + taker minimum
        # CVD must exceed noise floor AND be in the correct direction.
        structural_strength = (
            momentum and cvd_val > _CVD_NOISE_FLOOR and taker_ratio > 1.05
        ) if mode == "LONG" else (
            momentum and cvd_val < -_CVD_NOISE_FLOOR and taker_ratio < 0.95
        )

        # Tension filter — asymmetric by direction:
        # SHORT ≥ 0.5x: tighter, because shorting carries squeeze risk
        # LONG  ≥ 0.2x: looser, ensures some rubber-band tension before FIRE
        tension_ok = (max_tension >= 0.5) if mode == "SHORT" else (max_tension >= 0.2)

        # --- CORE GATE (MTF CONFLUENCE) ---
        # 1. Price is above EMA Ribbon 15m
        # 2. SRSI 15m is deeply oversold (< 20) for Long, Overbought (> 80) for Short
        # 3. Macro Filter (Regime & Density)
        
        # Original SRSI Gate
        srsi_entry_ok = False
        if mode == "LONG":
            if curr_price > ema21 and srsi_15m < 20:
                srsi_entry_ok = True
        else:
            if curr_price < ema21 and srsi_15m > 80:
                srsi_entry_ok = True

        srsi_1m, srsi_3m, srsi_5m = srsi_map.get('1m', 50), srsi_map.get('3m', 50), srsi_map.get('5m', 50)
        daily_k = srsi_map.get('1d', 50)
        _dna_bypass = _dna_is_toxic
        daily_gate_ok = True if (_dna_bypass or (mode == "LONG" and daily_k <= 30) or (mode == "SHORT" and daily_k >= 70)) else False


        # --- RELATIVE VOLUME (5m + 15m + 1d) — MOVED HERE for AIx & Golden Fingerprint dependency ---
        rvol_data = {}
        for _tf_r in ['5m', '15m', '1d']:
            _k_r = klines_mgr_get(symbol, _tf_r)
            if _k_r:
                _rv = compute_rvol(_k_r)
                if _rv:
                    rvol_data[_tf_r] = _rv

        # --- GOLDEN FINGERPRINT (STANDALONE TENSION GAUGE) ---
        dist_ema55_pct = 0.0
        if mtf_current.get('5m', {}).get(55, 0) > 0:
            dist_ema55_pct = ((curr_price - mtf_current['5m'][55]) / mtf_current['5m'][55]) * 100
        
        # We use Trade Density from dna_metrics instead of raw Volume Z-Score if available, 
        # or just fallback to simple calculations for tension score.
        # Volatility Tension (Negative Z-Score is better)
        vol_z_score = -0.28 # Default to the median if missing
        try:
            curr_v = float(klines_mgr_get(symbol, '5m')[-1]['q'] if klines_mgr_get(symbol, '5m') else 0)
            vol_z_score = (curr_v - 100000) / 100000 # Dummy z-score if no real std is available
        except: pass

        # Golden Formula: SRSI ~ 50.39, Dist EMA ~ 0.033%, Vol Z ~ -0.28
        gf_srsi_tension = 100 - min(abs(srsi_5m - 50.39) * 2.0, 100)
        gf_ema_tension = max(100 - (abs(dist_ema55_pct) * 500), 0)
        
        golden_match_pct = (gf_srsi_tension * 0.5) + (gf_ema_tension * 0.5)
        is_golden_match = golden_match_pct >= 85.0


        if mode == "LONG":
            micro_overheat = (srsi_3m >= 90 or srsi_5m >= 90)
            srsi_entry_ok  = srsi_entry_ok and not micro_overheat and daily_gate_ok
            srsi_exhausted = not srsi_entry_ok or micro_overheat or not daily_gate_ok
        else:
            micro_overheat = (srsi_3m <= 10 or srsi_5m <= 10)
            srsi_entry_ok  = srsi_entry_ok and not micro_overheat and daily_gate_ok
            srsi_exhausted = not srsi_entry_ok or micro_overheat or not daily_gate_ok

        # P3 FIX: srsi_dir_ok LONG — previous logic was ambiguous:
        # `not srsi_1h_rising or srsi_1h <= 50` allowed FIRE when SRSI 1H was at 75
        # and happened to not update (srsi_1h_rising=False fluke).
        # FIXED: LONG FIRE only when 1H SRSI is NOT overbought (< 75) OR is actively turning down.
        # SHORT FIRE: only when 1H SRSI is actively falling (unchanged — already correct).
        if mode == "SHORT":
            srsi_dir_ok = srsi_1h_falling
        else:  # LONG
            # Allow FIRE if: 1H SRSI has room (< 75) AND not actively surging to overbought
            srsi_dir_ok = (srsi_1h < 75) and (not srsi_1h_rising or srsi_1h < 60)

        # ── AIx ABSORPTION INDEX (Sentinel v16.2) ──────────────────────────────
        aix_data = _calc_absorption_index(symbol, cvd_val, rvol_data, is_parabolic)

        # ── DEMAND COMPRESSION (Spring) ── (Throttled: 5 min cache)
        _now = time.time()
        _comp_cache_key = f"comp_{symbol}"
        _comp_cache_entry = _srsi_rest_cache.get(_comp_cache_key)
        
        if _comp_cache_entry and (_now - _comp_cache_entry['ts'] < 300):
            compression_data = _comp_cache_entry['val']
        else:
            k15m_for_comp = klines_mgr_get(symbol, '15m')
            try:
                from engine.indicators import detect_demand_compression
                compression_data = detect_demand_compression(k15m_for_comp)
            except:
                compression_data = {"is_compressed": False}
            _srsi_rest_cache[_comp_cache_key] = {'val': compression_data, 'ts': _now}

        # AIx FIRE Collaboration: BOOST bypasses is_aggressive, BLOCK hard-kills FIRE
        aix_boost = False
        aix_block = False
        if aix_data['active'] and aix_data['phase']:
            if mode == 'LONG':
                if aix_data['phase'] == 'ACCUMULATION':
                    aix_boost = True    # Smart money buying stealth — low taker expected
                elif aix_data['phase'] == 'DISTRIBUTION':
                    aix_block = True    # Smart money selling — FIRE is a trap
            else:  # SHORT
                if aix_data['phase'] == 'DISTRIBUTION':
                    aix_boost = True    # Smart money distributing stealth
                elif aix_data['phase'] == 'ACCUMULATION':
                    aix_block = True    # Smart money buying — don't short into absorption

        _ehlers_bias = _compute_ehlers_bias(srsi_info_map, srsi_map) if srsi_mode == 'ehlers' else None
        ehlers_block = False
        if _ehlers_bias:
            if mode == 'LONG' and _ehlers_bias['block_longs']: ehlers_block = True
            elif mode == 'SHORT' and _ehlers_bias['block_shorts']: ehlers_block = True

        if aix_boost:
            # BOOST: bypass is_aggressive — stealth accumulation has low taker by design
            is_tembak = structural_strength and htf_safe and srsi_entry_ok and tension_ok and srsi_dir_ok and not ehlers_block
        elif aix_block or ehlers_block:
            is_tembak = False  # Hard block — contra-absorption = trap or Ehlers extreme
        else:
            is_tembak = structural_strength and is_aggressive and htf_safe and srsi_entry_ok and tension_ok and srsi_dir_ok
            
        # ── DNA-Aware Hardening Gate ──
        _dna_metrics = get_dna_baseline(symbol)[0]
        _setup_conf = _dna_metrics.get('confidence_bull', 50.0) if mode == 'LONG' else _dna_metrics.get('confidence_bear', 50.0)
        if _setup_conf < 50.0:
            is_tembak = False  # Block low-probability trade setups based on empirical backtest
            
        # ── Macro Risk Gate (USDT.D) ──
        usdt_d = get_usdt_dominance()
        macro_blocked = False
        macro_block_reason = ""
        if is_major and mode == 'LONG' and usdt_d.get('trend') == 'UP':
            # USDT.D is spiking (Bearish for Crypto). Block LONG setups for Majors.
            is_tembak = False
            macro_blocked = True
            macro_block_reason = "USDT.D SPIKE"


        aix_data['fire_gate'] = aix_block or ehlers_block
        aix_data['fire_boost'] = aix_boost
        oi_data = oi_forensics(symbol)
        # Dynamic SL: Overridden above using Scalping ATR logic (Phase 4).
        # We REMOVE the old macro 15m deviation SL math because it produces 8%+ SL gaps.
        # retest_sl is already set properly based on sl_gap.
        _k15_for_atr = klines_mgr_get(symbol, '15m')
        _sl_mult = _adaptive_sl_multiplier(_k15_for_atr)
        counter_zone = _calc_counter_zone(symbol, mode, curr_price, srsi_map.get('4h', 50), _k15_for_atr)

        # ── Optimized Depth Integration (Phase 2 WS) ──
        # Priority: RT WS buffer -> REST fallback (only if WS cold)
        bids, asks = [], []
        with _rt_forensics_lock:
            rt_d = _rt_depth.get(symbol)
            if rt_d:
                # Clear stuck WS depth if older than 90 seconds
                if (time.time() - rt_d['ts']) < 90:
                    bids, asks = rt_d.get('bids', []), rt_d.get('asks', [])
                else:
                    _rt_depth.pop(symbol, None)

        if not bids:
            depth = fetch(f"https://fapi.binance.com/fapi/v1/depth?symbol={symbol}&limit=20", ttl=2) or {}
            bids, asks = depth.get("bids", []), depth.get("asks", [])
        
        t_start = time.time()
        # DNA Profiling moved to top of function (L1610)
        
        # ── AR-Lite Mean Reversion Engine ──
        reversion_trigger = False
        
        # Calculate Z-Score regardless of toxicity for UI telemetry
        ema21_dev = mtf_current['15m'].get(21, 0.0)
        _ema21_stats = hist_raw.get('21', {"max": 2.0, "min": -2.0})
        _ema21_range = max(abs(_ema21_stats.get('max', 2.0)), abs(_ema21_stats.get('min', -2.0)))
        reversion_z = round(ema21_dev / _ema21_range, 2) if _ema21_range > 0 else 0.0
        
        # Z >= 3.0 or Z <= -3.0 triggers the reversion signal
        if abs(reversion_z) >= 3.0:
            reversion_trigger = True
        
        # --- ZERO RISK SURGICAL LOCK (Disabled per User: Option A - Street Fighter Mode) ---
        # if is_toxic or is_parabolic:
        #     tension_ok = max_tension >= 0.90 # Banned from Void Zone
        #     is_tembak = structural_strength and is_aggressive and htf_safe and srsi_entry_ok and tension_ok and srsi_dir_ok
                
        # --- LIQUIDITY MATRIX (Forward Heatmap) ---
        fw_ask_wall = {'price': 0, 'vol': 0}
        fw_bid_wall = {'price': 0, 'vol': 0}
        
        for ask in asks:
            p, q = float(ask[0]), float(ask[1])
            q_usdt = p * q
            if curr_price < p <= curr_price * 1.05 and q_usdt > fw_ask_wall['vol']:
                fw_ask_wall = {'price': p, 'vol': q_usdt}
                
        for bid in bids:
            p, q = float(bid[0]), float(bid[1])
            q_usdt = p * q
            if curr_price * 0.95 <= p < curr_price and q_usdt > fw_bid_wall['vol']:
                fw_bid_wall = {'price': p, 'vol': q_usdt}

        # --- WALL INTELLIGENCE ---
        spoof_data = detect_spoofing(symbol, bids, asks)
        _update_wall_intel_history(symbol, spoof_data['msg'], spoof_data['bid_spoof'], spoof_data['ask_spoof'])
        wall_pattern = _compute_wall_intel_pattern(symbol)

        # --- STRONGHOLD DETECTION (non-blocking: cached 30min) ---
        stronghold_data = compute_stronghold(symbol, curr_price)

        # (RVOL already computed above before AIx — see L930)

        # --- ADVANCED FORENSICS (To match sniper.html logic) ---
        try:
            ls_data = ls_ratio_forensics(symbol)
            taker_data_new = taker_flow_forensics(symbol, "15m", 24)
            squeeze_data = squeeze_forensics(ls_data, f_data, taker_data_new, oi_data)
        except Exception:
            ls_data, taker_data_new, squeeze_data = {}, {}, {}

        # ── COUNTER SIGNAL DETECTION v2 ────────────────────────────────────────
        # Fires when order flow CONTRADICTS the structural EMA mode.
        # P1 FIX: Normalized to true 0-100 scale. Previous max was 80 (50+30),
        # making the "% label" in the UI misleading. Now each component is
        # weighted to a clean 100-point scale:
        #   Funding component : 0-60 pts (dominant signal, harder to fake)
        #   Taker component   : 0-40 pts (secondary signal, can be noisy)
        # Trigger threshold lowered from 40 to 35 to catch strong Taker-only
        # signals (e.g. Taker > 1.6x with moderate funding).
        funding_rate = f_data.get('rate', 0)
        counter_signal = None
        conflict_score = 0
        
        # Adaptive thresholds using toxic_mult (Shitcoins are more sensitive to Squeezes)
        f_thresh = 0.10 * toxic_mult
        f_max = 0.50 * toxic_mult

        if mode == "SHORT":
            # Engine sees SHORT (EMA bearish), but these signals point to SQUEEZE UP:
            fund_pts  = min(abs(funding_rate) / f_max * 60, 60) if funding_rate < -f_thresh else 0
            taker_pts = min((taker_ratio - 1.0) / 0.80 * 40, 40) if taker_ratio > 1.2 else 0
            raw_score = fund_pts + taker_pts
            conflict_score = int(min(raw_score, 100))
            if conflict_score >= 35:
                counter_signal = "SQUEEZE"

        elif mode == "LONG":
            # Engine sees LONG (EMA bullish), but these signals point to DUMP DOWN:
            # We don't block this based on asset class. The engine must report the objective truth.
            fund_pts  = min(abs(funding_rate) / f_max * 60, 60) if funding_rate > f_thresh else 0
            taker_pts = min((1.0 - taker_ratio) / 0.80 * 40, 40) if taker_ratio < 0.80 else 0
            raw_score = fund_pts + taker_pts
            conflict_score = int(min(raw_score, 100))
            if conflict_score >= 35:
                counter_signal = "DUMP"

        # ── VOLATILITY ALERT (Visual Aid Only) ────────────────────────────────
        # Triggers for dashboard warning when market is in a "Pressure Cooker" state.
        # This DOES NOT affect main is_tembak (FIRE) logic.
        vol_alert = (
            conflict_score >= 70 or 
            abs(funding_rate) >= 0.15 or 
            max_tension >= 0.85
        )

        # DNA Sentiment computed at top
        
        # --- DYNAMIC CVD TIERING (QUANT-OPTIMIZED) ---
        # Auto-scales CVD thresholds based on real 24h quote volume. No more hardcoded lists.

        # Override V24H display with rolling 24h quoteVolume (matches Binance UI)
        def _fmt_vol(v):
            if v >= 1e9: return f"${v/1e9:.2f}B"
            if v >= 1e6: return f"${v/1e6:.2f}M"
            if v >= 1e3: return f"${v/1e3:.1f}K"
            return f"${v:.0f}"
        if '1d' in rvol_data:
            rvol_data['1d']['vol_usdt'] = round(vol_24h)
            rvol_data['1d']['vol_str']  = _fmt_vol(vol_24h)
        else:
            rvol_data['1d'] = {'vol_usdt': round(vol_24h), 'vol_str': _fmt_vol(vol_24h),
                               'avg_usdt': 0, 'avg_str': '—', 'ratio': 1.0, 'label': 'NORMAL'}
        
        # Base CVD is 5% of average 1-minute volume, clamped between 2K and 100K
        _vol_per_min = vol_24h / 1440
        _cvd_base = max(2000.0, min(100000.0, _vol_per_min * 0.05))
            
        _cvd_divisor = (_cvd_base * 2.4) if _dna_is_toxic else _cvd_base
        _taker_mult  = 15 if _dna_is_toxic else 30
        _rvol_5m = (rvol_data.get('5m', {}) or {}).get('ratio', 1.0)
        _sent = 50
        _sent += (cvd_val / _cvd_divisor) * 20
        _sent += (taker_ratio - 1.0) * _taker_mult
        if cvd_vel.get('trend') == 'ACCEL': _sent += 15 if cvd_val > 0 else -15
        _sent = max(5, min(95, _sent))
        _raw_press = abs(_sent - 50) * 2
        if _rvol_5m < 0.5:
            _sent = 50 + (_sent - 50) * 0.5
            _raw_press *= 0.5

        # ── BACKEND DNA VERDICT (Phase 1+2: State Machine + Fuzzy Dominance) ──
        # Centralizing verdict here eliminates the IF/ELSE chain in omni.html, which
        # is the root cause of 180-degree badge flipping on every 750ms poll cycle.
        # flow_dominance: 0=Pure Bear, 50=Balanced, 100=Pure Bull (Tug-of-War gauge)
        _aix = aix_data
        _cvd_abs = abs(cvd_val)
        _is_stable_srv = max_tension < 0.10  # Proxy: low tension = price stuck in range

        # Compute raw flow_dominance (continuous, no threshold snapping)
        _fd = 50.0
        _fd += max(-40, min(40, (cvd_val / (_cvd_divisor * 0.5)) * 40))
        _fd += max(-20, min(20, (taker_ratio - 1.0) * 25))
        if cvd_vel.get('trend') == 'ACCEL': _fd += 10 if cvd_val > 0 else -10
        if cvd_vel.get('trend') == 'FADING': _fd += -5 if cvd_val > 0 else 5
        _fd = round(max(5.0, min(95.0, _fd)), 1)

        # Hard verdict: backend decides final label (no frontend re-derivation needed)
        # Thresholds now strictly inherit _cvd_divisor so toxic coins require 2.4x more flow to trigger
        _verdict_thresh = int(_cvd_divisor * 0.4)
        _aggr_thresh    = int(_cvd_divisor * 0.7)  # Stricter threshold for aggressive moves
        _fading_thresh  = int(_cvd_divisor * 0.2)

        if _aix.get('active') and _aix.get('phase') == 'ACCUMULATION':
            _dna_verdict = 'INSTITUTIONAL BID ABSORPTION'
        elif _aix.get('active') and _aix.get('phase') == 'DISTRIBUTION':
            _dna_verdict = 'INSTITUTIONAL ASK ABSORPTION'
        elif cvd_val > _verdict_thresh and _is_stable_srv:
            _dna_verdict = 'SUPPLY ABSORPTION'
        elif cvd_val < -_verdict_thresh and _is_stable_srv:
            _dna_verdict = 'DEMAND ABSORPTION'
        elif cvd_val > _aggr_thresh and not _is_stable_srv and taker_ratio > 1.1:
            _dna_verdict = 'BUY-SIDE IMBALANCE'
        elif cvd_val < -_aggr_thresh and not _is_stable_srv and taker_ratio < 0.9:
            _dna_verdict = 'SELL-SIDE IMBALANCE'
        elif max_tension >= 1.0:
            _dna_verdict = 'MOMENTUM EXHAUSTION'
        elif cvd_vel.get('trend') == 'FADING' and _cvd_abs > _fading_thresh:
            _dna_verdict = 'MOMENTUM DECAY'
        else:
            _dna_verdict = 'BALANCED FLOW'

        # ── FLOW DIVERGENCE v17.4 (Visual Aid: SRSI vs CVD Velocity) ──────
        # Fix: 3 root causes of 39.1% hit rate addressed:
        #   1. ATR-normalized threshold (was static, now adapts to market volatility)
        #   2. Unanimous 3/3 SRSI vote (was 2/3 majority — triggered too easily in trends)
        #   3. CVD Net Direction gate (velocity negative ≠ CVD flipped — this was the #1 miss source)

        # _atr_5m is already computed at the top of the function for Risk Management.
        # Task 1.3: ATR-normalized threshold. High-vol market → harder to trigger.
        _atr_pct = (_atr_5m / curr_price) if curr_price > 0 else 0.001
        _atr_norm = max(0.5, min(3.0, _atr_pct / 0.001))  # 0.1% ATR = baseline 1.0
        _fdiv_thresh = _cvd_divisor * 0.10 * _atr_norm

        _fdiv_vel = cvd_vel.get('velocity', 0)
        _s1m, _s3m, _s5m = srsi_map.get('1m', 50), srsi_map.get('3m', 50), srsi_map.get('5m', 50)

        # Task 1.1: Unanimous 3/3 + tighter extreme thresholds (was 2/3 >= 80/20 zones)
        _bear_cnt = sum([_s1m > 92, _s3m > 88, _s5m > 82])
        _bull_cnt = sum([_s1m < 8,  _s3m < 12, _s5m < 18])

        # Task 1.2: CVD Net Direction gate — velocity alone is insufficient.
        # DISTRIBUTION_DIVERGENCE requires CVD net already negative (real distribution, not just slowing).
        # ACCUMULATION_DIVERGENCE requires CVD net already positive (real accumulation, not just slowing).
        if _bear_cnt >= 3 and _fdiv_vel < -_fdiv_thresh and cvd_val < 0:
            _flow_div = 'DISTRIBUTION_DIVERGENCE'   # overbought + CVD net negative + vel selling → reversal DOWN
        elif _bull_cnt >= 3 and _fdiv_vel > _fdiv_thresh and cvd_val > 0:
            _flow_div = 'ACCUMULATION_DIVERGENCE'   # oversold + CVD net positive + vel buying → reversal UP
        else:
            _flow_div = 'NONE'


        # ── LTE: Liquidity Transfer Engine (sweep detection + acceptance gate) ──
        klines_1m_buf = klines_mgr_get(symbol, '1m') or []
        _lte_atr = _compute_atr(klines_1m_buf, 14) if klines_1m_buf else _atr_5m
        
        # ── FRVP CO-OP: Inject Value Area Levels into LTE (v20.3) ──
        _frvp_now = int(time.time())
        _frvp_prof = get_historical_frvp(symbol, _frvp_now - 3600, _frvp_now) # 1h range
        _va = calculate_value_area(_frvp_prof)
        
        # ── Volume Profile Regime (v22.0) ──
        volume_regime = "NEUTRAL"
        if _va and _va.get('vah') and _va.get('val'):
            vah = _va['vah']
            val = _va['val']
            if curr_price > vah:
                volume_regime = "BULL"
            elif curr_price < val:
                volume_regime = "BEAR"
        
        lte_data = _lte.update(symbol, klines_1m_buf, _lte_atr, frvp_va=_va)
        
        # Inject PDH/PDL/PWH/PWL levels for the LTE dashboard panel (Non-blocking)
        sr_lvls = _lte.get_sr_levels(symbol)
        lte_data['pdh'] = sr_lvls.get('pdh')
        lte_data['pdl'] = sr_lvls.get('pdl')
        lte_data['pwh'] = sr_lvls.get('pwh')
        lte_data['pwl'] = sr_lvls.get('pwl')
        lte_data['is_fetching_sr'] = sr_lvls.get('fetching', False)

        # FIRE gate: active sweep not yet accepted → suppress FIRE
        if lte_data.get('lte_sweep_active') and lte_data.get('lte_gate') == 'HOLD':
            is_tembak = False

        # CVD Veto Gate (Anti-Knife Catching)
        if mode == "LONG" and cvd_val < 0 and taker_ratio < 0.8:
            is_tembak = False
        elif mode == "SHORT" and cvd_val > 0 and taker_ratio > 1.2:
            is_tembak = False

        # Telegram alert for finalized LTE events
        for _lte_ev in _lte.get_pending_alerts(symbol):
            try:
                from engine.telegram_bot import bot as tele_bot
                tele_bot.send_message(_lte.format_telegram_alert(symbol, _lte_ev))
            except Exception as e:
                print(f"[LTE_ALERT_ERROR] {e}")

        # ── TACTICAL OVERRIDE FOR COUNTER-TREND SIGNALS (v17.8.11) ──
        # effective_dir tracks the ACTUAL trade direction after overrides.
        # mode = structural EMA direction. effective_dir may differ after reversion/counter flip.
        # All downstream TP/SL polarity decisions MUST use effective_dir, never mode.
        effective_dir = mode

        if reversion_trigger:
            effective_dir = "SHORT" if reversion_z > 0 else "LONG"
            entry_bounds = [curr_price, curr_price * (1.001 if effective_dir == "SHORT" else 0.999)]
            primary_tp = mtf_ema_map.get(21, curr_price * 0.95)
            retest_sl = curr_price + (_atr_5m * 1.5) if effective_dir == "SHORT" else curr_price - (_atr_5m * 1.5)
            target_label = "MEAN_REVERSION_TP(EMA21)"
        elif counter_signal:
            c_dir = "LONG" if (mode == "SHORT" and counter_signal == "SQUEEZE") else \
                    "SHORT" if (mode == "LONG" and counter_signal == "DUMP") else mode
            if c_dir != mode:
                effective_dir = c_dir
                entry_bounds = [curr_price, curr_price * (1.001 if effective_dir == "SHORT" else 0.999)]
                primary_tp = curr_price + (_atr_5m * 3.0) if effective_dir == "LONG" else curr_price - (_atr_5m * 3.0)
                retest_sl = curr_price - (_atr_5m * 1.5) if effective_dir == "LONG" else curr_price + (_atr_5m * 1.5)
                target_label = f"{counter_signal}_EXPANSION_TP(ATRx3)"

        # ── SQUEEZE TARGET OVERRIDE (Rule 1) ──
        # Unified Target Override for Extreme Funding Squeezes
        if is_toxic and f_rate_abs > (0.10 * toxic_mult):
            gap_to_21 = abs(mtf_ema_map.get(21, curr_price) - curr_price)
            if effective_dir == "LONG" and funding_rate < 0:
                primary_tp = curr_price + (gap_to_21 * 0.50) if gap_to_21 > 0 else curr_price * 1.05
                target_label = "SQUEEZE_TARGET(UP)"
            elif effective_dir == "SHORT" and funding_rate > 0:
                primary_tp = curr_price - (gap_to_21 * 0.50) if gap_to_21 > 0 else curr_price * 0.95
                target_label = "SQUEEZE_TARGET(DOWN)"

        # ── TRI-FACTOR ABSORPTION OVERRIDE (Task 1.3 + 1.4 + 1.5) ──────────────
        # Capture depth snapshot when price is near a wall
        bids_rt = bids[:20] if bids else []
        asks_rt = asks[:20] if asks else []
        _wall_price = 0.0
        if bids_rt and asks_rt:
            # Find largest bid/ask wall within 1.5% of current price
            for b in bids_rt:
                bp = float(b[0]); bq = float(b[1])
                if curr_price > 0 and abs(bp - curr_price) / curr_price < 0.015 and bq > (vol_24h / 1440 / curr_price * 0.5):
                    _wall_price = bp; break
            if not _wall_price:
                for a in asks_rt:
                    ap = float(a[0]); aq = float(a[1])
                    if curr_price > 0 and abs(ap - curr_price) / curr_price < 0.015 and aq > (vol_24h / 1440 / curr_price * 0.5):
                        _wall_price = ap; break
        _capture_depth_snapshot(symbol, bids_rt, asks_rt, curr_price, _wall_price)

        # Run absorption detection
        _poc_price = aix_data.get('poc_price', 0.0) if aix_data else 0.0
        tri_signal, tri_price, tri_tp, tri_strength = _detect_absorption(
            symbol, effective_dir, curr_price, cvd_accel, _atr_5m, _cvd_divisor, _poc_price
        )

        # ── SUPREME OVERRIDE: FUSION INTELLIGENCE (v17.13) ───────────────────
        # Fusion Verdict replaces legacy Technical Bias (Oversold/Overbought).
        # It also serves as the highest priority tactical target override.
        fusion_verdict = "NONE"
        if tri_signal != "NONE":
            # Map strength to visual labels
            s_map = {1: "+", 2: "++", 3: "+++"}
            suffix = s_map.get(tri_strength, "+")
            fusion_verdict = f"{tri_signal.replace('_', ' ')} {suffix}"
            
            # SUPREME COMMANDER: Overwrite targets if strength >= 2 or no other override exists
            if tri_strength >= 2 or (not reversion_trigger and not counter_signal):
                if tri_tp > 0 and abs(tri_tp - curr_price) > (_atr_5m * 0.5):
                    primary_tp   = tri_tp
                    target_label = f"ABSORPTION_TARGET({suffix})"
                    if tri_strength == 3: target_label = "INSTITUTIONAL_ABSORPTION_EXIT"

        # ── LIQUIDITY MATRIX: Tactical Target Capping & Mean Reversion Gating ──
        target_blocked = False
        _vol_per_min = vol_24h / 1440
        if effective_dir == "LONG":
            if fw_ask_wall['vol'] > (_vol_per_min * 0.1) and fw_ask_wall['price'] > curr_price and primary_tp > fw_ask_wall['price']:
                # Front-run safely: 95% of the distance from entry to wall, preventing negative ROE inversion
                primary_tp = curr_price + (fw_ask_wall['price'] - curr_price) * 0.95
                target_label = "CAPPED(FW_ASK_WALL)"
                target_blocked = True
        else:
            if fw_bid_wall['vol'] > (_vol_per_min * 0.1) and fw_bid_wall['price'] < curr_price and primary_tp < fw_bid_wall['price']:
                # Front-run safely: 95% of the distance from entry to wall, preventing negative ROE inversion
                primary_tp = curr_price - (curr_price - fw_bid_wall['price']) * 0.95
                target_label = "CAPPED(FW_BID_WALL)"
                target_blocked = True

        if counter_zone and counter_zone.get("active"):
            cz_entry = counter_zone.get("entry", 0)
            if effective_dir == "LONG": # counter long means bouncing off support
                if fw_bid_wall['vol'] > (_vol_per_min * 0.1) and abs(cz_entry - fw_bid_wall['price']) / curr_price < 0.005:
                    counter_zone['reinforced'] = True
            else: # counter short means rejecting off resistance
                if fw_ask_wall['vol'] > (_vol_per_min * 0.1) and abs(cz_entry - fw_ask_wall['price']) / curr_price < 0.005:
                    counter_zone['reinforced'] = True

        with _ghost_lock:
            ghosts = {
                'highs': _safe_list(_ghost_highs.get(symbol, [])),
                'lows': _safe_list(_ghost_lows.get(symbol, []))
            }
            
        # ── Market Structure (SMC Engine v2) ──
        # Full SMC detection via smc_engine module (6 components).
        # Replaces rudimentary 4-state detection.
        _smc_data = _smc.update(symbol, klines_1m_buf, klines_mgr_get(symbol, '15m'), curr_price, _atr_5m)
        smc_state = _smc_data.get('smc_state', 'INSIDE_STRUCTURE')
        last_sh = _smc_data.get('last_sh', 0)
        last_sl = _smc_data.get('last_sl', 0)
        dist_sh = _smc_data.get('dist_sh', 0)
        dist_sl = _smc_data.get('dist_sl', 0)
            
        _raw_smc_dna = get_smc_dna(symbol)
        smc_dna = {
            "top_bullish_anomalies": _raw_smc_dna.get("top_bullish_anomalies", []),
            "top_bearish_anomalies": _raw_smc_dna.get("top_bearish_anomalies", []),
            "prob_bos_up": 0.0,
            "prob_bos_down": 0.0,
            "sweep_win_rate": 0.0
        }
        
        def _get_best_anomaly(anomalies, live_state, live_rsi):
            if not anomalies: return None
            best_a = anomalies[0]
            best_score = -1
            for a in anomalies:
                score = 0
                a_state = a.get("smc_state", "")
                a_rsi = a.get("srsi_condition", "")
                
                # Expanded matching: supports both old vocabulary (POST_LIQ_SWEEP_BULLISH)
                # and new vocabulary (LIQ_SWEEP_LOW, CHOCH_BULL, BOS_UP)
                if live_state in ('LIQ_SWEEP_LOW', 'LIQUIDITY_SWEEP_LOW', 'CHOCH_BULL') and "BULLISH" in a_state: score += 2
                elif live_state in ('LIQ_SWEEP_HIGH', 'LIQUIDITY_SWEEP_HIGH', 'CHOCH_BEAR') and "BEARISH" in a_state: score += 2
                elif live_state in ('BOS_UP', 'BOS_UP (BULLISH)') and ("BULLISH" in a_state or "BOS" in a_state): score += 2
                elif live_state in ('BOS_DOWN', 'BOS_DOWN (BEARISH)') and ("BEARISH" in a_state or "BOS" in a_state): score += 2
                elif live_state == "INSIDE_STRUCTURE" and ("INSIDE" in a_state or "CHOP" in a_state): score += 2
                elif live_state in a_state: score += 1
                
                if live_rsi < 20 and "OVERSOLD" in a_rsi: score += 1
                elif live_rsi > 80 and "OVERBOUGHT" in a_rsi: score += 1
                elif 20 <= live_rsi <= 80 and "NEUTRAL" in a_rsi: score += 1
                
                if score > best_score:
                    best_score = score
                    best_a = a
            return best_a

        best_bull = _get_best_anomaly(smc_dna["top_bullish_anomalies"], smc_state, srsi_1m)
        best_bear = _get_best_anomaly(smc_dna["top_bearish_anomalies"], smc_state, srsi_1m)
        
        smc_dna["prob_bos_up"] = float(best_bull.get("prob_pump_pct", 0.0)) if best_bull else 0.0
        smc_dna["prob_bos_down"] = float(best_bear.get("prob_dump_pct", 0.0)) if best_bear else 0.0

        _pb_up = smc_dna["prob_bos_up"]
        _pb_down = smc_dna["prob_bos_down"]
        
        if _pb_up >= _pb_down and _pb_up > 0 and best_bull:
            _raw = best_bull.get("raw_hits", {})
            _p, _d = _raw.get("pump", 0), _raw.get("dump", 0)
            if _p + _d > 0: smc_dna["sweep_win_rate"] = (_p / (_p + _d)) * 100.0
        elif _pb_down > _pb_up and _pb_down > 0 and best_bear:
            _raw = best_bear.get("raw_hits", {})
            _p, _d = _raw.get("dump", 0), _raw.get("pump", 0)
            if _p + _d > 0: smc_dna["sweep_win_rate"] = (_p / (_p + _d)) * 100.0

        # ── MTF Confluence Score (Audit Finding #1: SSOT Migration) ────────
        # Previously computed entirely in omni-render.js (frontend).
        # Now authoritative in backend. Frontend renders badge only.
        _tf_weights = {'1m': 1, '3m': 1, '5m': 1, '15m': 2, '1h': 3, '4h': 4, '1d': 5}
        _conf_score = 0
        _conf_max = 0
        for _ctf in ['1m', '3m', '5m', '15m', '1h', '4h', '1d']:
            _cbias = mtf_bias_payload.get(_ctf)
            if not _cbias:
                continue
            _cw = _tf_weights.get(_ctf, 1)
            
            # SOURCE 1: TREND (EMA cluster)
            _c821_long = _cbias.get('ema8_21') == 'LONG'
            _c2155_up = _cbias.get('ema21_55') == 'UPTREND'
            _trend_vote = 0
            if _c821_long and _c2155_up: _trend_vote = 1
            elif not _c821_long and not _c2155_up: _trend_vote = -1
            
            # SOURCE 2: MOMENTUM (Ehlers Curvature)
            _mom_vote = 0
            _csrsi = srsi_info_map.get(_ctf)
            if _csrsi:
                _ck = _csrsi.get('k', 50) if isinstance(_csrsi, dict) else 50
                _ck_prev = _csrsi.get('k_prev', 50) if isinstance(_csrsi, dict) else 50
                _cslope = _ck - _ck_prev
                if _ck > 50 and _cslope < -0.5: _mom_vote = -1
                elif _ck < 50 and _cslope > 0.5: _mom_vote = 1
                elif _ck > 80: _mom_vote = -1
                elif _ck < 20: _mom_vote = 1
                elif _cslope > 0: _mom_vote = 1
                elif _cslope < 0: _mom_vote = -1
            
            _conf_score += _cw * (_trend_vote + _mom_vote)
            _conf_max += _cw * 2

        _mtf_confluence_pct = round((_conf_score / _conf_max) * 100, 0) if _conf_max > 0 else 0

        # ── Reversal Probability (Audit Finding #2: SSOT Migration) ────────
        # Previously assembled from multiple fields in omni-render.js.
        # Now a single pre-computed field.
        _rev_prob = 0.0
        _rev_prob += min(50.0, max_tension * 50.0)
        if 'FADING' in _dna_verdict or 'EXHAUSTED' in _dna_verdict or 'EXHAUSTION' in _dna_verdict or 'DECAY' in _dna_verdict:
            _rev_prob += 20.0
        if 'ABSORPTION' in _dna_verdict:
            _rev_prob += 15.0
        if is_toxic:
            _rev_prob += 10.0
        if spoof_data.get('bid_spoof') or spoof_data.get('ask_spoof'):
            _rev_prob += 10.0
        _reversal_probability = int(max(1, min(99, _rev_prob)))

        # ── EXIT RADAR v3: BOOLEAN EXHAUSTION CASCADE (MATHEMATICAL OPTIMUM) ──
        # Zero curve-fitting. Hard triggers for fat-tail exhaustion events.
        
        exit_radar_long = "STANDBY"
        exit_radar_short = "STANDBY"
        _er_tags_long = []
        _er_tags_short = []

        # Feature Extraction
        _bias_15m = mtf_bias_payload.get('15m', {})
        _c821_long = _bias_15m.get('ema8_21') == 'LONG'
        _c821_short = _bias_15m.get('ema8_21') == 'SHORT'

        _er_funding = f_data.get('rate', 0)
        _smc_bos_choch = _smc_data.get('bos_choch', {}) if _smc_data else {}
        _smc_bc_type = _smc_bos_choch.get('type', '')
        _smc_bc_dir = _smc_bos_choch.get('direction', '')

        # --- LONG RADAR ---
        _long_kill_triggers = []
        
        if _er_funding > 0.05:
            _long_kill_triggers.append(f"Fund {_er_funding:.3f}%")
        
        if _smc_bc_type == 'CHOCH' and _smc_bc_dir in ('BEAR', 'DOWN'):
            _long_kill_triggers.append("CHoCH ↓")
            
        if _flow_div == 'DISTRIBUTION_DIVERGENCE':
            _long_kill_triggers.append("Flow Div")

        if _long_kill_triggers:
            exit_radar_long = "KILL"
            _er_tags_long = _long_kill_triggers
        elif _c821_long and volume_regime != "BEAR":
            exit_radar_long = "HOLD"
        elif _c821_short and volume_regime == "BEAR":
            exit_radar_long = "KILL"
            _er_tags_long = ["Trend Break"]

        # --- SHORT RADAR ---
        _short_kill_triggers = []
        
        if _er_funding < -0.01:
            _short_kill_triggers.append(f"Fund {_er_funding:.3f}%")
            
        if _smc_bc_type == 'CHOCH' and _smc_bc_dir in ('BULL', 'UP'):
            _short_kill_triggers.append("CHoCH ↑")
            
        if _flow_div == 'ACCUMULATION_DIVERGENCE':
            _short_kill_triggers.append("Flow Div")

        if _short_kill_triggers:
            exit_radar_short = "KILL"
            _er_tags_short = _short_kill_triggers
        elif _c821_short and volume_regime != "BULL":
            exit_radar_short = "HOLD"
        elif _c821_long and volume_regime == "BULL":
            exit_radar_short = "KILL"
            _er_tags_short = ["Trend Break"]
        
        _er_payload = {
            'long':  {'state': exit_radar_long,  'tags': _er_tags_long},
            'short': {'state': exit_radar_short, 'tags': _er_tags_short}
        }

        # ── Macro Shitcoin Awareness (Cross-Coin Radar) ──
        macro_data = get_cross_coin_macro()
        symbol_macro = None
        if macro_data and "raw_data" in macro_data:
            # Cari berdasarkan symbol penuh (LABUSDT) atau tanpa USDT
            symbol_macro = macro_data["raw_data"].get(symbol)
            if not symbol_macro:
                symbol_macro = macro_data["raw_data"].get(f"{symbol}USDT")
            
        cross_macro_payload = {
            "global_distribution": macro_data.get("phase_distribution_pct", {}) if macro_data else {},
            "symbol_phase": symbol_macro.get("phase", "UNKNOWN") if symbol_macro else "UNKNOWN"
        }

        result = {
            "symbol": symbol, "auto_mode": effective_dir, "timestamp": int(time.time() * 1000), "price": curr_price,
            "asset_class": asset_class,
            "density": round(density, 2),
            "cg_rank": cg_rank,
            "is_toxic": is_toxic,
            "is_parabolic": is_parabolic,
            "exit_radar": _er_payload,
            "mtf_confluence_pct": _mtf_confluence_pct,
            "reversal_probability": _reversal_probability,
            "cross_coin_macro": cross_macro_payload,
            "dna_profile": "EXHAUSTION_PHASE" if _dna_is_toxic else "MEAN_REVERTING",
            "sentiment": round(_sent, 1),
            "sentiment_pressure": round(_raw_press, 1),
            "reversion_trigger": reversion_trigger,
            "reversion_z": reversion_z,
            "dna_verdict": _dna_verdict,
            "flow_dominance": _fd,
            "flow_divergence": _flow_div,
            "counter_signal": counter_signal,   # "SQUEEZE", "DUMP", or None
            "conflict_score": conflict_score,   # 0-100 numeric conflict intensity
            "volatility_alert": vol_alert,
            "smc_state": smc_state,
            "smc_dist_sh": round(dist_sh, 2),
            "smc_dist_sl": round(dist_sl, 2),
            "smc_last_sh": last_sh,
            "smc_last_sl": last_sl,
            "smc_dna": smc_dna,
            "smc": _smc_data,  # Full SMC payload (6 components)
            "retest_zone": [round(x, 6) for x in entry_bounds],
            "retest_sl": round(retest_sl, 6),
            "target_mean": round(primary_tp, 6), "target_label": target_label,
            "mean_fuel_pct": round(abs(curr_price - primary_tp)/primary_tp*100, 2) if primary_tp else 0,
            "max_tension": round(max_tension, 3),
            "is_omni_capitulation": max_tension >= 1.0, 
            "is_tembak": is_tembak,
            "is_fusion_strike": is_tembak and volume_regime == ("BULL" if effective_dir=="LONG" else "BEAR"),
            "structural_strength": structural_strength,
            "srsi_exhausted": srsi_exhausted,
            "gates": {
                "mode": momentum,
                "srsi": htf_safe and srsi_entry_ok and srsi_dir_ok,
                "flow": structural_strength and (aix_boost or is_aggressive),
                "tens": tension_ok,
                "aix": not aix_block
            },
            "golden_fingerprint": {
                "match": is_golden_match,
                "match_pct": round(golden_match_pct, 1),
                "srsi": round(srsi_15m, 2),
                "vol_z": round(vol_z_score, 2),
                "ema_dist": round(dist_ema55_pct, 4)
            },
            # Grid 2 fix: SHORT→min (downside), LONG→max (upside) — was inverted in v11.6
            "grid_actual": {tf: {p: round(v, 2) for p, v in mtf_current[tf].items()} for tf in mtf_current},
            "grid_hist":   {tf: {p: round(
                get_hist_stats_for_tf(symbol, tf, master_fallback=hist_raw).get(
                     str(p), hist_raw.get(str(p), hist_raw.get('8', {'max': 2.0, 'min': -2.0}))
                )['min' if mode == 'SHORT' else 'max'], 2
            ) for p in EMA_PERIODS} for tf in TF_LIST},
            "periods": EMA_PERIODS, "tfs": TF_LIST, "srsi": srsi_map, "srsi_info": srsi_info_map,
            "cvd": round(cvd_val, 2), "cvd_velocity": cvd_vel, "taker_ratio": round(taker_ratio, 4),
            "poc_price": round(current_poc, 8),
            "poc_history": poc_payload,
            "poc_metrics": _calculate_poc_divergence(symbol, curr_price),
            "taker": taker_data_new, "squeeze": squeeze_data,
            "funding": f_data.get('rate', 0), "funding_time": f_data.get('next_funding', '-'),
            "oi": oi_data,
            "spoof_signal": spoof_data,
            "wall_pattern": wall_pattern,
            "stronghold": stronghold_data,
            "rvol": rvol_data,
            "aix": aix_data,
            "lte": lte_data,
            "ls": ls_data,
            "compression": compression_data,
            "ehlers_bias": _ehlers_bias,
            
            "mtf_bias": mtf_bias_payload,
            "counter_zone": counter_zone or {"active": False},
            "sl_multiplier": round(_sl_mult, 2),
            "atr_5m": _atr_5m,
            "failed_breakout": detect_failed_breakout(klines_mgr_get(symbol, '15m'), _atr_pct),
            "atr_multi": {
                tf: round((_compute_atr(klines_mgr_get(symbol, tf), 14) / curr_price * 100), 2)
                for tf in ['1m', '5m', '15m', '1h']
                if (klines_mgr_get(symbol, tf) and len(klines_mgr_get(symbol, tf)) >= 15 and curr_price > 0)
            },
            "orderbook": {"bids": bids[:20], "asks": asks[:20]},
            "macd": {tf: compute_macd([float(c[4]) for c in (klines_mgr_get(symbol, tf) or [])]) for tf in ['15m', '1h', '4h']},
            "srsi_mode": srsi_mode,
            "fusion_verdict": fusion_verdict,
            "fusion_strength": tri_strength,
            "footprint": sorted([{"p": p, "b": round(d['buy'], 2), "s": round(d['sell'], 2)} for p, d in list(_rt_footprint.get(symbol, {}).items())], key=lambda x: x['p'], reverse=True) if symbol in _rt_footprint and not is_background and not _stb_crash_guard else [],
            "orderflow": _safe_list(_rt_tick_clusters.get(symbol, []))[-15:] if symbol in _rt_tick_clusters else [],
            "liquidations": _safe_list(_rt_liquidations.get(symbol, [])) if symbol in _rt_liquidations else [],
            "divergence_score": round(_calculate_orderflow_divergence(symbol), 2) if symbol in _rt_divergence else 0,
            "momentum_pulse": round(cvd_vel.get('velocity', 0), 2),
            "stb_crash_guard": _stb_crash_guard,
            "absorption_index": round(aix_data.get('aix', 0), 2),
            "momentum_exhausted": srsi_exhausted and abs(cvd_vel.get('velocity', 0)) < 0.5,
            "rsi_cvd_score": locals().get('rsi_cvd_score', 0),
            "rsi_cvd_label": locals().get('rsi_cvd_label', "NONE"),
            # ── Tri-Factor Fusion Output (Task 1.4) ──
            "tri_factor_signal": tri_signal,
            "tri_factor_price":  round(tri_price, 8),
            "tri_factor_tp":     round(tri_tp, 8),
            "cvd_accel":         round(cvd_accel, 2),
            "volume_regime":     volume_regime,
            "liquidity_matrix": {
                "fw_ask_wall": fw_ask_wall,
                "fw_bid_wall": fw_bid_wall,
                "ghosts": ghosts,
                "target_blocked": target_blocked
            },
            "setup_confidence": _dna_metrics.get('confidence_bull', 50.0) if effective_dir == 'LONG' else _dna_metrics.get('confidence_bear', 50.0),
            "has_dna_profile": _dna_metrics.get('has_dna_profile', False),
            "usdt_d": usdt_d,
            "macro_blocked": macro_blocked,
            "macro_block_reason": macro_block_reason,
            "mtf_confluence_pct": _mtf_confluence_pct,
            "reversal_probability": _reversal_probability,
        }

        return result

    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"error": str(e)}


def _apply_cross_latch(symbol, interval, mode_tag, cross, now=None):
    """Sustain cross signal for latch TTL. Returns latched cross value."""
    _now = now or time.time()
    lkey = f"{symbol}_{interval}_{mode_tag}"
    ttl = _CROSS_LATCH_TTL.get(interval, 30)
    if cross:
        _cross_latch[lkey] = {'cross': cross, 'ts': _now}
        return cross
    hit = _cross_latch.get(lkey)
    if hit and (_now - hit['ts']) < ttl:
        return hit['cross']
    _cross_latch.pop(lkey, None)
    return ''


def _compute_ehlers_bias(srsi_info_map, srsi_map):
    """Compute directional bias from Ehlers SRSI curvature for Sentinel Mode.
    Uses 15m as primary reference TF. Returns bias object for frontend.
    """
    try:
        ref_tf = '15m'
        info = srsi_info_map.get(ref_tf)
        if not info:
            return None
        k_val = info.get('k', 50)
        k_prev = info.get('k_prev', 50)
        d_val = info.get('d', 50)
        slope = k_val - k_prev

        # Determine curvature direction
        if k_val > 80:
            direction = 'OVERBOUGHT'
            label = 'EHL: OVERBOUGHT'
            detail = f"Ehlers 15m at {k_val:.0f} — reversal zone"
        elif k_val < 20:
            direction = 'OVERSOLD'
            label = 'EHL: OVERSOLD'
            detail = f"Ehlers 15m at {k_val:.0f} — bounce zone"
        elif k_val > 50 and slope < -0.5:
            direction = 'BEARISH_CURVE'
            label = 'EHL: TOPPING'
            detail = f"Ehlers 15m curving down at {k_val:.0f}"
        elif k_val < 50 and slope > 0.5:
            direction = 'BULLISH_CURVE'
            label = 'EHL: BOTTOMING'
            detail = f"Ehlers 15m curving up at {k_val:.0f}"
            direction = 'OVERSOLD'
            label = 'EHL: OVERSOLD'
            detail = f"Ehlers 15m at {k_val:.0f} — bounce zone"
        elif slope > 0:
            direction = 'RISING'
            label = 'EHL: RISING'
            detail = f"Ehlers 15m rising at {k_val:.0f}"
        elif slope < 0:
            direction = 'FALLING'
            label = 'EHL: FALLING'
            detail = f"Ehlers 15m falling at {k_val:.0f}"
        else:
            direction = 'FLAT'
            label = 'EHL: FLAT'
            detail = f"Ehlers 15m neutral at {k_val:.0f}"

        # Permission gate: should order flow entries be allowed?
        block_longs = k_val > 80 and slope < 0
        block_shorts = k_val < 20 and slope > 0

        return {
            'direction': direction,
            'label': label,
            'detail': detail,
            'k_15m': round(k_val, 1),
            'slope': round(slope, 2),
            'block_longs': block_longs,
            'block_shorts': block_shorts,
        }
    except Exception:
        return None


def get_srsi_value(symbol, interval, curr_price=None, adaptive=False, rsi_len=14):
    """Compute StochRSI for a given interval.
    - 1m/3m/5m/15m: uses WS klines cache + short result cache (5-30s TTL)
    - 1h / 4h    : REST with short cache to avoid repeated external calls per request
    """
    try:
        _rkey = f"srsi_{symbol}_{interval}_{adaptive}_{rsi_len}"
        _now  = time.time()

        # Check result cache first (all TFs benefit from short-TTL caching)
        _hit = _srsi_rest_cache.get(_rkey)
        _ttl = _SRSI_REST_TTL.get(interval) or {'1m': 0, '3m': 0, '5m': 0, '15m': 5}.get(interval, 15)
        if _hit and (_now - _hit['ts']) < _ttl:
            return _hit['val']

        k = klines_mgr_get(symbol, interval)
        if not k: return 50
        prices = [float(x[4]) for x in k]
        if curr_price: prices[-1] = curr_price
        if adaptive:
            if interval in ['1m', '3m']:
                period, stoch_period, k_smooth = 3, 5, 3
            elif interval == '5m':
                period, stoch_period, k_smooth = 5, 8, 3
            elif interval == '15m':
                period, stoch_period, k_smooth = 8, 13, 3
            else:
                period, stoch_period, k_smooth = rsi_len, 14, 3
        else:
            period, stoch_period, k_smooth = rsi_len, 14, 3

        if len(prices) < period + 2: return 50
        deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
        gains  = [d if d > 0 else 0 for d in deltas]
        losses = [-d if d < 0 else 0 for d in deltas]
        avg_gain, avg_loss = sum(gains[:period]) / period, sum(losses[:period]) / period
        rsi_series = []
        for i in range(period, len(deltas)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
            rs = avg_gain / avg_loss if avg_loss > 0 else 100
            rsi_series.append(100 - (100 / (1 + rs)) if avg_loss > 0 else 100)
        stoch_list = []
        for i in range(stoch_period, len(rsi_series) + 1):
            window = rsi_series[i-stoch_period:i]
            low, high = min(window), max(window)
            stoch_list.append((window[-1] - low) / (high - low) * 100 if high != low else 50)
        
        # apply %K smoothing
        result = sum(stoch_list[-k_smooth:]) / k_smooth if len(stoch_list) >= k_smooth else stoch_list[-1]
        # Cache result for all TFs (short TTL for WS, longer for REST)
        _srsi_rest_cache[_rkey] = {'val': result, 'ts': _now}
        return result
    except: return 50

def _detect_oscillator_divergence(prices, osc, lookback=40):
    """
    Proper Institutional Divergence Detector using 5-bar fractals (swing pivots).
    Eliminates phantom divergence caused by rolling window max/min.
    """
    if len(prices) < lookback + 5 or len(osc) < lookback + 5:
        return 'NONE'
        
    p_window = prices[-lookback:]
    o_window = osc[-lookback:]
    
    # 5-bar fractal pivot detection (2 left, 2 right)
    highs, lows = [], []
    for i in range(2, len(p_window) - 2):
        # Pivot High
        if p_window[i] > p_window[i-1] and p_window[i] > p_window[i-2] and p_window[i] > p_window[i+1] and p_window[i] > p_window[i+2]:
            highs.append(i)
        # Pivot Low
        elif p_window[i] < p_window[i-1] and p_window[i] < p_window[i-2] and p_window[i] < p_window[i+1] and p_window[i] < p_window[i+2]:
            lows.append(i)

    # Bearish Divergence: Price makes Higher High, Osc makes Lower High
    if len(highs) >= 2:
        p1, p2 = highs[-1], highs[-2]
        # p1 is the most recent peak. Check if it's a recent event (last 5-7 bars)
        if len(p_window) - p1 <= 7:
            if p_window[p1] > p_window[p2] and o_window[p1] < o_window[p2] and o_window[p1] > 70:
                return 'BEARISH'
                
    # Bullish Divergence: Price makes Lower Low, Osc makes Higher Low
    if len(lows) >= 2:
        p1, p2 = lows[-1], lows[-2]
        if len(p_window) - p1 <= 7:
            if p_window[p1] < p_window[p2] and o_window[p1] > o_window[p2] and o_window[p1] < 30:
                return 'BULLISH'
                
    return 'NONE'

def get_srsi_full(symbol, interval, curr_price=None, adaptive=False, rsi_len=14):
    """Compute full StochRSI stats: %K, %D, and crossover status."""
    try:
        k = klines_mgr_get(symbol, interval)
        if not k: return {'k': 50, 'd': 50, 'k_prev': 50, 'd_prev': 50, 'cross': ''}
        prices = [float(x[4]) for x in k]
        if curr_price: prices[-1] = curr_price
        
        if adaptive:
            if interval in ['1m', '3m']: period, stoch_period, k_smooth = 3, 5, 3
            elif interval == '5m':       period, stoch_period, k_smooth = 5, 8, 3
            elif interval == '15m':      period, stoch_period, k_smooth = 8, 13, 3
            else:                        period, stoch_period, k_smooth = rsi_len, 14, 3
        else:
            period, stoch_period, k_smooth = rsi_len, 14, 3
            
        d_smooth = 3
        if len(prices) < period + stoch_period + k_smooth + d_smooth:
            return {'k': 50, 'd': 50, 'k_prev': 50, 'd_prev': 50, 'cross': ''}
            
        deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
        gains  = [d if d > 0 else 0 for d in deltas]
        losses = [-d if d < 0 else 0 for d in deltas]
        avg_gain, avg_loss = sum(gains[:period]) / period, sum(losses[:period]) / period
        
        rsi_series = []
        for i in range(period, len(deltas)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
            rs = avg_gain / avg_loss if avg_loss > 0 else 100
            rsi_series.append(100 - (100 / (1 + rs)) if avg_loss > 0 else 100)
            
        stoch_list = []
        for i in range(stoch_period, len(rsi_series) + 1):
            window = rsi_series[i-stoch_period:i]
            low, high = min(window), max(window)
            stoch_list.append((window[-1] - low) / (high - low) * 100 if high != low else 50)
            
        k_list = []
        for i in range(k_smooth, len(stoch_list) + 1):
            k_list.append(sum(stoch_list[i-k_smooth:i]) / k_smooth)
            
        d_list = []
        for i in range(d_smooth, len(k_list) + 1):
            d_list.append(sum(k_list[i-d_smooth:i]) / d_smooth)
            
        if len(k_list) < 2 or len(d_list) < 2:
            return {'k': 50, 'd': 50, 'k_prev': 50, 'd_prev': 50, 'cross': ''}
            
        k, k_prev = k_list[-1], k_list[-2]
        d, d_prev = d_list[-1], d_list[-2]
        
        cross = ''
        if k_prev <= d_prev and k > d:
            cross = 'UP'
        elif k_prev >= d_prev and k < d:
            cross = 'DOWN'
        cross = _apply_cross_latch(symbol, interval, 'std' if not adaptive else 'adp', cross)
            
        _hl = 60
        # SRSI Divergence Detector (Institutional Pivot Logic)
        srsi_div = 'NONE'
        try:
            if len(prices) > 40 and len(k_list) > 40:
                srsi_div = _detect_oscillator_divergence(prices, k_list, lookback=40)
        except:
            pass

        return {
            'k': round(k, 1), 
            'd': round(d, 1), 
            'k_prev': round(k_prev, 1), 
            'd_prev': round(d_prev, 1),
            'cross': cross,
            'k_hist': [round(v, 1) for v in k_list[-_hl:]],
            'd_hist': [round(v, 1) for v in d_list[-_hl:]],
            'rsi_hist': [round(v, 1) for v in rsi_series[-_hl:]],
            'divergence': srsi_div
        }
    except Exception as e:
        return {'k': 50, 'd': 50, 'k_prev': 50, 'd_prev': 50, 'cross': ''}


# ── EHLERS-SMOOTHED STOCHASTIC RSI (Krypt Replication) ────────────────────────

def ehlers_super_smoother(src, period):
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


def get_srsi_full_ehlers(symbol, interval, curr_price=None, ehlers_k=3, rsi_len=14):
    """Full Krypt-replicated Ehlers-Smoothed StochRSI.
    Pipeline: log(price) → RMA RSI(14) → Stoch(14) → Ehlers SuperSmoother(K) → SMA(D=3)
    Curvature-based crossing: change(change(sig)) + change(change(ma)) for filtered signals.
    """
    try:
        _rkey = f"srsi_{symbol}_{interval}_ehlers_{ehlers_k}_{rsi_len}"
        _now = time.time()
        _hit = _srsi_rest_cache.get(_rkey)
        _ttl = _SRSI_REST_TTL.get(interval) or {'1m': 0, '3m': 0, '5m': 0, '15m': 5}.get(interval, 15)
        if _hit and (_now - _hit['ts']) < _ttl:
            return _hit['val']

        k_data = klines_mgr_get(symbol, interval)
        if not k_data:
            return {'k': 50, 'd': 50, 'k_prev': 50, 'd_prev': 50, 'cross': ''}

        raw_prices = [float(x[4]) for x in k_data]
        if curr_price:
            raw_prices[-1] = curr_price

        # Krypt's drop1st + log transform
        if len(raw_prices) < 2:
            return {'k': 50, 'd': 50, 'k_prev': 50, 'd_prev': 50, 'cross': ''}
        prices = [math.log(p) for p in raw_prices[1:] if p > 0]

        rsi_period = rsi_len
        stoch_period = 14
        d_smooth = 3
        min_len = rsi_period + stoch_period + ehlers_k + d_smooth + 6
        if len(prices) < min_len:
            return {'k': 50, 'd': 50, 'k_prev': 50, 'd_prev': 50, 'cross': ''}

        # RMA-based RSI (Wilder's method) on log prices
        deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
        gains = [max(d, 0) for d in deltas]
        losses = [max(-d, 0) for d in deltas]
        avg_gain = sum(gains[:rsi_period]) / rsi_period
        avg_loss = sum(losses[:rsi_period]) / rsi_period

        rsi_series = []
        for i in range(rsi_period, len(deltas)):
            avg_gain = (avg_gain * (rsi_period - 1) + gains[i]) / rsi_period
            avg_loss = (avg_loss * (rsi_period - 1) + losses[i]) / rsi_period
            if avg_loss > 0:
                rsi_series.append(100.0 - 100.0 / (1.0 + avg_gain / avg_loss))
            else:
                rsi_series.append(100.0)

        # Stochastic on RSI series (clamp 0-100)
        stoch_list = []
        for i in range(stoch_period, len(rsi_series) + 1):
            window = rsi_series[i-stoch_period:i]
            lo, hi = min(window), max(window)
            raw = 100 * (window[-1] - lo) / (hi - lo) if hi != lo else 50
            stoch_list.append(max(0.0, min(100.0, raw)))

        if len(stoch_list) < ehlers_k + d_smooth + 5:
            return {'k': 50, 'd': 50, 'k_prev': 50, 'd_prev': 50, 'cross': ''}

        # Ehlers SuperSmoother on raw stochastic (%K)
        smoothed = ehlers_super_smoother(stoch_list, ehlers_k)

        # %D = SMA of smoothed %K
        d_list = []
        for i in range(d_smooth, len(smoothed) + 1):
            d_list.append(sum(smoothed[i-d_smooth:i]) / d_smooth)

        if len(smoothed) < 6 or len(d_list) < 6:
            return {'k': 50, 'd': 50, 'k_prev': 50, 'd_prev': 50, 'cross': ''}

        k_val, k_prev = smoothed[-1], smoothed[-2]
        d_val, d_prev = d_list[-1], d_list[-2]

        # Curvature-based crossing (Krypt's method)
        # ms1 = change(change(sig,1),1) = sig - 2*sig[1] + sig[2]
        # ms2 = change(change(sig,2),2) = sig - 2*sig[2] + sig[4]
        ms1 = smoothed[-1] - 2 * smoothed[-2] + smoothed[-3]
        ms2 = smoothed[-1] - 2 * smoothed[-3] + smoothed[-5]
        mm1 = d_list[-1] - 2 * d_list[-2] + d_list[-3]
        mm2 = d_list[-1] - 2 * d_list[-3] + d_list[-5]

        # Institutional Curvature Cross: ms1/ms2 are acceleration vectors
        # ms1 > 0 means the K-line is starting to curve UP
        k_crossed_up = (k_prev <= d_prev and k_val > d_val) or (k_val < 30 and ms1 > 0.5 and ms2 > 0)
        k_crossed_down = (k_prev >= d_prev and k_val < d_val) or (k_val > 70 and ms1 < -0.5 and ms2 < 0)

        cross = ''
        if k_crossed_down and (mm1 + ms1 < 0 and mm2 + ms2 < 0) and smoothed[-2] > 50:
            cross = 'DOWN'
        elif k_crossed_up and (mm1 + ms1 > 0 and mm2 + ms2 > 0) and smoothed[-2] < 50:
            cross = 'UP'

        cross = _apply_cross_latch(symbol, interval, 'ehl', cross)

        # Double-sided robust clamp to prevent float overflow or out-of-bounds UI canvas rendering
        k_val = max(0.0, min(100.0, k_val)) if not (math.isnan(k_val) or math.isinf(k_val)) else 50.0
        d_val = max(0.0, min(100.0, d_val)) if not (math.isnan(d_val) or math.isinf(d_val)) else 50.0
        k_prev = max(0.0, min(100.0, k_prev)) if not (math.isnan(k_prev) or math.isinf(k_prev)) else 50.0
        d_prev = max(0.0, min(100.0, d_prev)) if not (math.isnan(d_prev) or math.isinf(d_prev)) else 50.0

        _hl = 60
        k_hist_clamped = [max(0.0, min(100.0, round(v, 1))) if not (math.isnan(v) or math.isinf(v)) else 50.0 for v in smoothed[-_hl:]]
        d_hist_clamped = [max(0.0, min(100.0, round(v, 1))) if not (math.isnan(v) or math.isinf(v)) else 50.0 for v in d_list[-_hl:]]

        # SRSI Divergence Detector (Institutional Pivot Logic)
        srsi_div = 'NONE'
        try:
            if len(raw_prices) > 40 and len(smoothed) > 40:
                srsi_div = _detect_oscillator_divergence(raw_prices, smoothed, lookback=40)
        except:
            pass

        result = {
            'k': round(k_val, 1),
            'd': round(d_val, 1),
            'k_prev': round(k_prev, 1),
            'd_prev': round(d_prev, 1),
            'cross': cross,
            'k_hist': k_hist_clamped,
            'd_hist': d_hist_clamped,
            'rsi_hist': [max(0.0, min(100.0, round(v, 1))) if not (math.isnan(v) or math.isinf(v)) else 50.0 for v in rsi_series[-_hl:]],
            'divergence': srsi_div
        }
        _srsi_rest_cache[_rkey] = {'val': result, 'ts': _now}
        return result
    except Exception:
        return {'k': 50, 'd': 50, 'k_prev': 50, 'd_prev': 50, 'cross': ''}


def get_srsi_value_ehlers(symbol, interval, curr_price=None, ehlers_k=3, rsi_len=14):
    """Return just %K value from Ehlers-Smoothed StochRSI."""
    info = get_srsi_full_ehlers(symbol, interval, curr_price, ehlers_k, rsi_len)
    return info['k']

def _update_poc_history(symbol, poc_price):
    """Append latest POC reading to rolling buffer."""
    if poc_price is None or poc_price <= 0: return
    buf = _poc_history.setdefault(symbol, [])
    buf.append((poc_price, time.time()))
    if len(buf) > _POC_HIST_MAX:
        _poc_history[symbol] = buf[-_POC_HIST_MAX:]

def _compute_poc_payload(symbol):
    """Generate POC history payload for frontend sparkline."""
    buf = _safe_list(_poc_history.get(symbol, []))
    p_buf = _safe_list(_price_history.get(symbol, []))
    return {
        "history": [round(p, 8) for p, _ in buf],
        "price_history": [round(p, 8) for p, _ in p_buf],
        "timestamps": [round(t, 1) for _, t in buf]
    }
