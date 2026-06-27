"""
premove_scanner.py — Pre-Move Hunter Engine (The Sleeping Snake Update)
=============================================
Scans top-volume Binance Futures coins for LEADING indicators
that suggest an explosive move is building but hasn't happened yet.

Now with MTF (Multi-Timeframe) Confluence and 1D support.
"""

import os
import json
import time
import math
import threading
import urllib.request

from engine.indicators import ema, bb_width, rsi_latest, stoch_rsi
from engine.premove_ws import pm_ws

# Start WS daemon
pm_ws.start()

_SCAN_CACHE = {}    # {tf_mode: {'data': [...], 'ts': float}}
_SCAN_TTL   = 3600  # cache 1 hour
_CG_CACHE   = {'data': [], 'ts': 0}
_CG_TTL     = 43200 # cache 12 hours
_EXCHANGE_INFO_CACHE = {'data': set(), 'ts': 0}
_EXCHANGE_INFO_TTL = 86400 # cache 24 hours
_scan_lock  = threading.Lock()
_CACHE_FILE = os.path.join(os.path.dirname(__file__), 'scanner_cache.json')

_BLACKLIST = {
    'USDCUSDT', 'USDPUSDT', 'TUSDUSDT', 'FDUSDUSDT', 'EURUSDT',
    'NVDAUSDT', 'TSLAUSDT', 'AAPLUSDT', 'MSFTUSDT', 'AMZNUSDT',
    'GOOGUSDT', 'METAUSDT', 'NFLXUSDT', 'COINUSDT', 'MSTRUSDT',
    'QQQUSDT', 'SPYUSDT', 'OILUSDT', 'BRENTUSDT', 'GOLDUSDT', 'SILVERUSDT',
    'HOODUSDT', 'VUSDT', 'GMEUSDT', 'AMCUSDT', 'DJIAUSDT', 'NDXUSDT'
}

def _save_cache():
    try:
        with open(_CACHE_FILE, 'w') as f:
            json.dump(_SCAN_CACHE, f)
    except Exception:
        pass

def _load_cache():
    global _SCAN_CACHE
    try:
        if os.path.exists(_CACHE_FILE):
            with open(_CACHE_FILE, 'r') as f:
                _SCAN_CACHE = json.load(f)
    except Exception:
        pass

_CG_CACHE_FILE = os.path.join(os.path.dirname(__file__), 'cg_cache.json')
def _save_cg_cache():
    try:
        with open(_CG_CACHE_FILE, 'w') as f:
            json.dump(_CG_CACHE, f)
    except Exception: pass

def _load_cg_cache():
    global _CG_CACHE
    try:
        if os.path.exists(_CG_CACHE_FILE):
            with open(_CG_CACHE_FILE, 'r') as f:
                _CG_CACHE = json.load(f)
    except Exception: pass

# Load on startup
_load_cache()
_load_cg_cache()

# ── Helpers ──────────────────────────────────────────────────────────────────

def _fetch_json(url, timeout=5):
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None

def _get_valid_crypto_symbols():
    global _EXCHANGE_INFO_CACHE
    now = time.time()
    if _EXCHANGE_INFO_CACHE['data'] and (now - _EXCHANGE_INFO_CACHE['ts'] < _EXCHANGE_INFO_TTL):
        return _EXCHANGE_INFO_CACHE['data']
    
    info = _fetch_json('https://fapi.binance.com/fapi/v1/exchangeInfo')
    valid_symbols = set()
    if info and 'symbols' in info:
        for s in info['symbols']:
            if s.get('underlyingType') == 'COIN':
                valid_symbols.add(s['symbol'])
        
        if valid_symbols:
            _EXCHANGE_INFO_CACHE['data'] = valid_symbols
            _EXCHANGE_INFO_CACHE['ts'] = now
            
    return valid_symbols

# ── Indicators ────────────────────────────────────────────────────────────────
# All mathematical indicators are now centralized in engine/indicators.py

# ── Main Engine ───────────────────────────────────────────────────────────────

def _premove_hit(timeframe, mode):
    cache_key = f"{timeframe}_{mode}"
    with _scan_lock:
        hit = _SCAN_CACHE.get(cache_key)
        if hit and (time.time() - hit.get('ts', 0) < _SCAN_TTL):
            return hit
        return None

def scan_premove(timeframe='1h', ignore_cache=False, only_cache=False, mode='shit', min_vol=0):
    """
    Main Entry Point: Handles caching and coordination.
    min_vol: minimum 24h USDT volume in raw number (e.g. 50_000_000 for $50M)
    """
    cache_key = f"{timeframe}_{mode}"
    
    # 2. Check Cache
    if not ignore_cache:
        hit = _premove_hit(timeframe, mode)
        if hit:
            # Apply blacklist filter even on cache to prune legacy junk
            pruned_data = [r for r in hit['data'] if r['symbol'] not in _BLACKLIST]
            # Apply volume filter on cached data
            if min_vol > 0:
                pruned_data = [r for r in pruned_data if float(r.get('vol_24h') or 0) >= min_vol]
            return pruned_data

    if only_cache: return []

    # Execute Scan
    results = _execute_mtf_scan(timeframe, mode, min_vol)
    
    # Update Cache (store unfiltered so different min_vol can re-filter)
    with _scan_lock:
        _SCAN_CACHE[cache_key] = {'data': results, 'ts': time.time()}
        _save_cache()
        
    return results

def _execute_mtf_scan(target_tf, mode, min_vol=0):
    """
    Core Scanner Logic with MTF Confluence.
    """
    try:
        # 1. Get Top Coins from WS manager
        pm_ws.start()
        candidates_symbols = pm_ws.top_coins
        if not candidates_symbols:
            return []

        # Fetch latest ticker for 24h volume and price change (1 REST call only)
        tickers = _fetch_json('https://fapi.binance.com/fapi/v1/ticker/24hr')
        if not tickers: return []
        
        # Build candidate map
        ticker_map = {t['symbol']: t for t in tickers}
        filtered_candidates = []
        gate_threshold = 4.5 if target_tf != '1d' else 12.0
        
        # Determine rank purely based on the top_coins order (which is sorted by volume)
        rank_dict = {sym: idx for idx, sym in enumerate(candidates_symbols)}
        
        valid_cryptos = _get_valid_crypto_symbols()

        for symbol in candidates_symbols:
            if symbol in _BLACKLIST: continue
            if valid_cryptos and symbol not in valid_cryptos: continue
            
            t = ticker_map.get(symbol)
            if not t: continue
            if abs(float(t.get('priceChangePercent', 0))) > gate_threshold: continue
            if min_vol > 0 and float(t.get('quoteVolume', 0)) < min_vol: continue
            filtered_candidates.append(t)
            
        if mode == 'normal':
            candidates = filtered_candidates[:30]
        elif mode == 'mid':
            candidates = filtered_candidates[30:70]
        else:
            candidates = filtered_candidates[70:]

        # Funding map
        fundings = _fetch_json('https://fapi.binance.com/fapi/v1/premiumIndex')
        funding_map = {f['symbol']: float(f['lastFundingRate']) * 100 for f in fundings} if fundings else {}

        # HTF Map for confluence
        htf_map = {'15m': '1h', '1h': '4h', '4h': '1d', '1d': None}
        htf = htf_map.get(target_tf)

        results = []
        count = 0
        total = len(candidates)
        for coin in candidates:
            symbol = coin['symbol']
            count += 1
            if count % 10 == 0:
                print(f"  [SCAN] Progress: {count}/{total} coins...", flush=True)

            try:
                # Fetch Klines from Memory Buffer
                klines = pm_ws.get_klines(symbol, target_tf)
                if not klines or len(klines) < 50:
                    if target_tf != '15m':
                        res = _fetch_json(f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval={target_tf}&limit=100")
                        if res and isinstance(res, list):
                            klines = res
                    if not klines or len(klines) < 50:
                        continue

                closes = [float(k[4]) for k in klines]
                volumes = [float(k[5]) for k in klines]
                price = closes[-1]
                
                # Indicators
                bb_w = bb_width(closes, 20, 2)
                srsi, _ = stoch_rsi(closes)
                ema8 = ema(closes, 8) or closes[-1]
                ema21 = ema(closes, 21) or closes[-1]
                ema89 = ema(closes, 89) or closes[-1]
                funding = funding_map.get(symbol, 0)
                price_24h = float(coin.get('priceChangePercent', 0))
                
                # --- ASSET CLASSIFICATION ---
                vol_24h = float(coin.get('quoteVolume', 0))
                trades_count = float(coin.get('count', 1))
                density = vol_24h / trades_count if trades_count > 0 else 0
                rank = rank_dict.get(symbol, 9999)
                
                if rank <= 30:
                    if density > 300: asset_class = 'MAJOR (ACTIVE)'
                    elif density >= 100: asset_class = 'MAJOR'
                    else: asset_class = 'MAJOR (DORMANT)'
                elif rank <= 70:
                    if density > 300: asset_class = 'MID-CAP (HOT)'
                    elif density >= 100: asset_class = 'MID-CAP'
                    else: asset_class = 'SHITCOIN (ILLIQUID MID-CAP)'
                else:
                    if density > 300: asset_class = 'SHITCOIN (PUMP/MANIPULATED)'
                    else: asset_class = 'SHITCOIN'
                
                # Volume & Range
                avg_vol = sum(volumes[-21:-1]) / 20 if len(volumes) >= 21 else 1.0
                rvol = round(volumes[-1] / avg_vol, 2) if avg_vol > 0 else 1.0
                p_min = min(closes[-20:])
                p_range = ((max(closes[-20:]) - p_min) / p_min * 100) if p_min > 0 else 0
                price_chg_1h = ((closes[-1] / closes[-5]) - 1) * 100 if len(closes) >= 5 else 0

                # --- EXHAUSTION GATES ---
                if srsi > 97 or srsi < 3: continue

                # --- SCORING ---
                score = 0
                signals = []

                # 1. BB Squeeze (0-40)
                if bb_w < 5: score += 40; signals.append('🔴 ULTRA TIGHT SQUEEZE')
                elif bb_w < 8: score += 30; signals.append('🟠 TIGHT SQUEEZE')
                elif bb_w < 12: score += 15; signals.append('🟡 MILD SQUEEZE')

                # 2. Compression (0-20)
                if p_range < 0.8: score += 20; signals.append(f'📏 DEAD FLAT ({p_range:.1f}%)')
                elif p_range < 1.5: score += 12; signals.append(f'📏 COMPRESSED ({p_range:.1f}%)')

                # 3. EMA Sleep (0-30)
                spread = (abs(ema8 - ema21)/ema21 + abs(ema21 - ema89)/ema89) * 100
                if spread < 1.2: score += 30; signals.append('💤 DEEP ACCUMULATION')
                elif spread < 2.5: score += 15; signals.append('💤 SLEEPING')

                # 4. Dead Vol (0-25)
                if rvol < 0.4: score += 25; signals.append(f'🤫 INSTI SILENCE ({rvol}x)')
                elif rvol < 0.7: score += 15; signals.append(f'📉 LOW VOL ({rvol}x)')

                # 5. MTF CONFLUENCE (Memory-Buffered HTF or REST Fallback)
                if htf and score >= 30:
                    h_klines = pm_ws.get_klines(symbol, htf)
                    if not h_klines or len(h_klines) < 20:
                        res = _fetch_json(f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval={htf}&limit=50")
                        if res and isinstance(res, list):
                            h_klines = res
                            
                    if h_klines and len(h_klines) >= 20:
                        h_closes = [float(k[4]) for k in h_klines]
                        h_bbw = bb_width(h_closes, 20, 2)
                        if h_bbw < 10:
                            score += 25
                            signals.append(f'🌌 HTF {htf.upper()} SQUEEZE CONFIRMED')

                # 6. SRSI Position
                if 20 <= srsi <= 80: score += 10
                else: score -= 20

                # 7. WHALE FOOTPRINT (Manipulation Multiplier)
                if ('SHITCOIN' in asset_class or 'MID-CAP' in asset_class) and density > 300 and bb_w < 8:
                    score += 25
                    signals.append('🐋 MM ACCUMULATION')

                if score < 50: continue

                # --- DIRECTION (EMA alignment + funding confluence) ---
                ema_dir = 'BULL' if ema8 > ema21 > ema89 else 'BEAR' if ema8 < ema21 < ema89 else 'NEUTRAL'

                if ('SHITCOIN' in asset_class or 'MID-CAP' in asset_class) and funding < -0.0075 and ema_dir == 'BULL':
                    direction = '☢️ TOXIC SQUEEZE'
                    conf = 90
                elif ema_dir == 'BULL' and funding < 0:
                    direction = 'PUMP SETUP ↑'
                    conf = 75
                elif ema_dir == 'BEAR' and funding > 0:
                    direction = 'DUMP SETUP ↓'
                    conf = 75
                elif ema_dir == 'BULL':
                    direction = 'LEAN LONG ↑'
                    conf = 65
                elif ema_dir == 'BEAR':
                    direction = 'LEAN SHORT ↓'
                    conf = 65
                elif bb_w < 7 and spread < 1.5:
                    direction = '💎 COILING'
                    conf = 50
                else:
                    direction = '⚖️ NEUTRAL'
                    conf = 50

                # --- BADGE (direction-neutral) ---
                if score >= 90: status, badge = '🔥 PRIMED', 'cooker'
                elif score >= 70: status, badge = '🔮 COILING', 'cooker'
                else: status, badge = '⚡ BUILDING', 'building'

                results.append({
                    'symbol': symbol, 'price': price, 'price_chg': price_24h, 'price_chg_1h': price_chg_1h,
                    'score': score, 'status': status, 'badge': badge,
                    'direction': direction, 'dir_confidence': conf,
                    'bb_width': round(bb_w, 2), 'rsi': round(rsi_latest(closes, 14) or 50, 1), 'srsi': round(srsi, 1),
                    'ema_align': 'BULL' if ema8 > ema21 > ema89 else 'BEAR' if ema8 < ema21 < ema89 else 'NEUTRAL',
                    'rvol': rvol, 'funding': round(funding, 4), 'price_range': round(p_range, 2),
                    'vol_24h': coin.get('quoteVolume', '0'), 'signals': signals, 'asset_class': asset_class,
                    'density': round(density, 2)
                })
                time.sleep(0.05)
            except Exception:
                continue

        results.sort(key=lambda x: x['score'], reverse=True)
        return results[:15]
    except Exception as e:
        print(f"MTF Scan Error: {e}")
        return []
