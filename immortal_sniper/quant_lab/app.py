import os
import time
import threading
import requests
import pandas as pd
import numpy as np
import duckdb
import glob
from backtester import run_empirical_backtest_mtf
from flask import Flask, render_template, request, jsonify
from scipy.signal import argrelextrema

import urllib.request
import json
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from engine.indicators import ema_series

app = Flask(__name__)

# --- CoinGecko Cache ---
_CG_CACHE = {'data': [], 'ts': 0, 'dict': {}}
_CG_TTL = 43200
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

_load_cg_cache()

def get_cg_ranking():
    global _CG_CACHE
    if time.time() - _CG_CACHE['ts'] < _CG_TTL and _CG_CACHE['data']:
        return _CG_CACHE['dict']
        
    symbols = []
    try:
        for page in range(1, 4):
            url = f"https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=250&page={page}"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as r:
                data = json.loads(r.read().decode())
                for coin in data:
                    sym = coin['symbol'].upper()
                    symbols.append(sym + 'USDT')
                    symbols.append('1000' + sym + 'USDT')
                    symbols.append('10000' + sym + 'USDT')
            time.sleep(0.5)
        
        if not symbols:
            raise Exception("Empty data from CoinGecko")
            
        _CG_CACHE['data'] = symbols
        # Calculate actual rank: each coin adds 3 items to the list
        cg_dict = {}
        for idx, sym in enumerate(symbols):
            if sym not in cg_dict:
                cg_dict[sym] = (idx // 3) + 1
        _CG_CACHE['dict'] = cg_dict
        _CG_CACHE['ts'] = time.time()
        _save_cg_cache()
        return _CG_CACHE['dict']
    except Exception as e:
        print(f"CG Ranking error: {e}. Fallback to Binance Volume...", flush=True)
        try:
            req = urllib.request.Request('https://fapi.binance.com/fapi/v1/ticker/24hr', headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=5) as r:
                tickers = json.loads(r.read().decode())
                sorted_t = sorted(tickers, key=lambda x: float(x.get('quoteVolume', 0)), reverse=True)
                cg_dict = {}
                for idx, t in enumerate(sorted_t):
                    cg_dict[t['symbol']] = idx + 1
                _CG_CACHE['dict'] = cg_dict
                _CG_CACHE['ts'] = time.time() - (_CG_TTL - 3600) # cache fallback for 1 hour
                _save_cg_cache()
                return cg_dict
        except Exception as fe:
            print(f"Fallback Ranking error: {fe}", flush=True)
            
        return _CG_CACHE.get('dict', {})


# In-memory status tracker for the frontend
harvest_status = {
    "is_running": False,
    "current_symbol": "",
    "current_tf": "",
    "candles_fetched": 0,
    "total_symbols": 0,
    "completed_symbols": 0,
    "logs": [],
    "cancel_requested": False
}

DATA_LAKE_DIR = os.path.join(os.path.dirname(__file__), "data_lake")
os.makedirs(DATA_LAKE_DIR, exist_ok=True)

def add_log(msg):
    # Keep last 50 logs
    harvest_status["logs"].append(f"[{time.strftime('%H:%M:%S')}] {msg}")
    if len(harvest_status["logs"]) > 50:
        harvest_status["logs"].pop(0)
    print(msg)

def ehlers_super_smoother_np(src, period):
    if len(src) == 0 or period < 1:
        return src
    
    a1 = np.exp(-np.pi * np.sqrt(2) / period)
    coeff2 = 2 * a1 * np.cos(np.sqrt(2) * np.pi / period)
    coeff3 = -(a1 ** 2)
    coeff1 = (1 - coeff2 - coeff3) / 2
    
    filt = np.zeros_like(src, dtype=float)
    filt[0] = src[0]
    if len(src) > 1:
        filt[1] = coeff1 * (src[1] + src[0]) + coeff2 * filt[0] + coeff3 * filt[0]
        
    for i in range(2, len(src)):
        filt[i] = coeff1 * (src[i] + src[i-1]) + coeff2 * filt[i-1] + coeff3 * filt[i-2]
        
    return filt

def compute_tri_factor(df):
    """
    Computes the Tri-Factor Deep Profiling Matrix.
    DataFrame columns expected:
    [ts, open, high, low, close, volume, close_time, quote_vol, trades, taker_buy_base, taker_buy_quote, ignore]
    """
    for col in ['open', 'high', 'low', 'close', 'volume', 'trades', 'taker_buy_base']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
        
    df['vol_sma_100'] = df['volume'].rolling(window=100).mean()
    df['vol_std_100'] = df['volume'].rolling(window=100).std()
    df['vol_z_score'] = (df['volume'] - df['vol_sma_100']) / df['vol_std_100']
    
    df['cvd_step'] = df['taker_buy_base'] - (df['volume'] - df['taker_buy_base'])
    df['trade_density'] = df['volume'] / df['trades'].replace(0, 1)
    
    min_oc = df[['open', 'close']].min(axis=1)
    high_low_range = df['high'] - df['low']
    df['wick_absorption'] = (min_oc - df['low']) / high_low_range.replace(0, 1e-8)
    
    # --- SRSI Ehlers (13, 13, 8) Implementation (Krypt's Math) ---
    rsi_period = 13
    stoch_period = 13
    ehlers_k = 8
    
    # 1. Log Transform
    log_close = np.log(df['close'].replace(0, np.nan).dropna())
    
    # 2. RMA-based RSI(13) on log closes
    delta = log_close.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    
    avg_gain = gain.ewm(alpha=1/rsi_period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/rsi_period, adjust=False).mean()
    
    rs = avg_gain / avg_loss.replace(0, 1e-8)
    rsi_series = 100 - (100 / (1 + rs))
    
    # 3. Stochastic(13)
    rsi_min = rsi_series.rolling(window=stoch_period).min()
    rsi_max = rsi_series.rolling(window=stoch_period).max()
    
    stoch_raw = 100 * (rsi_series - rsi_min) / (rsi_max - rsi_min).replace(0, 1e-8)
    stoch_raw = stoch_raw.clip(0, 100).fillna(50)
    
    # 4. Ehlers SuperSmoother(8)
    df['srsi_13_k'] = ehlers_super_smoother_np(stoch_raw.values, ehlers_k)
    
    # EMAs (Absolute Fibonacci Sequence)
    fibs = [8, 13, 21, 34, 55, 89, 144, 233, 377, 610]
    closes_list = df['close'].tolist()
    for p in fibs:
        df[f'ema_{p}'] = ema_series(closes_list, p)
        
    df['dist_ema55'] = (df['close'] - df['ema_55']) / df['ema_55'] * 100
    
    # Bollinger Bands (20, 2)
    df['bb_mid'] = df['close'].rolling(window=20).mean()
    bb_std = df['close'].rolling(window=20).std()
    df['bb_upper'] = df['bb_mid'] + (bb_std * 2)
    df['bb_lower'] = df['bb_mid'] - (bb_std * 2)
    df['bb_width'] = (df['bb_upper'] - df['bb_lower']) / df['bb_mid']
    
    # MACD (12, 26, 9)
    ema_12 = df['close'].ewm(span=12, adjust=False).mean()
    ema_26 = df['close'].ewm(span=26, adjust=False).mean()
    df['macd'] = ema_12 - ema_26
    df['macd_signal'] = df['macd'].ewm(span=9, adjust=False).mean()
    df['macd_hist'] = df['macd'] - df['macd_signal']
    
    # ATR (14)
    high_low = df['high'] - df['low']
    high_close = (df['high'] - df['close'].shift()).abs()
    low_close = (df['low'] - df['close'].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df['atr_14'] = tr.rolling(window=14).mean()
    
    df.fillna(0, inplace=True)
    return df

def fetch_history_worker(symbols, timeframes, force_update=False):
    global harvest_status
    harvest_status["is_running"] = True
    harvest_status["total_symbols"] = len(symbols) * len(timeframes)
    harvest_status["completed_symbols"] = 0
    harvest_status["candles_fetched"] = 0
    harvest_status["current_fraction"] = 0.0
    harvest_status["logs"].clear()
    harvest_status["cancel_requested"] = False
    
    add_log(f"🚀 Starting Deep Profiling Harvest for {len(symbols)} symbols...")
    
    try:
        for sym in symbols:
            if harvest_status.get("cancel_requested"):
                add_log("🛑 HARVEST CANCELLED BY USER.")
                break
            for tf in timeframes:
                harvest_status["current_symbol"] = sym
                harvest_status["current_tf"] = tf
                harvest_status["candles_fetched"] = 0
                
                out_path = os.path.join(DATA_LAKE_DIR, f"{sym}_{tf}.parquet")
                
                is_update = False
                last_ts = None
                existing_df = None
                
                if not force_update and os.path.exists(out_path):
                    try:
                        existing_df = pd.read_parquet(out_path)
                        if not existing_df.empty:
                            last_ts = int(existing_df['ts'].max())
                            last_date_str = pd.to_datetime(last_ts, unit='ms').strftime('%Y-%m-%d %H:%M:%S')
                            add_log(f"🔄 Updating {sym} [{tf}] (Last data: {last_date_str})...")
                            is_update = True
                    except Exception as e:
                        add_log(f"⚠️ Corrupted parquet {sym} [{tf}]: {str(e)}. Forcing full harvest.")
                
                if not is_update:
                    add_log(f"📡 Fetching {sym} [{tf}]...")
                
                all_klines = []
                current_start_time = last_ts if is_update else None
                end_time = int(time.time() * 1000) if not is_update else None
                retry_count = 0
                
                while True:
                    url = "https://fapi.binance.com/fapi/v1/klines"
                    if harvest_status.get("cancel_requested"):
                        break
                    params = {
                        "symbol": sym,
                        "interval": tf,
                        "limit": 1500,
                    }
                    if is_update:
                        params["startTime"] = current_start_time
                    else:
                        params["endTime"] = end_time
                    
                    try:
                        res = requests.get(url, params=params, timeout=15)
                        
                        if res.status_code in [429, 418, 403]:
                            add_log(f"⚠️ RATE LIMIT/BAN (HTTP {res.status_code}). Hibernating for 3 minutes...")
                            time.sleep(180)
                            continue
                            
                        data = res.json()
                        
                    except Exception as e:
                        add_log(f"⚠️ Network error: {str(e)}. Retrying in 5s...")
                        time.sleep(5)
                        retry_count += 1
                        if retry_count > 5:
                            add_log(f"❌ Max retries reached for {sym}. Skipping remaining.")
                            break
                        continue
                        
                    # Reset retry count on success
                    retry_count = 0
                        
                    if type(data) is dict:
                        msg_lower = str(data.get('msg', '')).lower()
                        code = data.get('code', 0)
                        
                        if code in [-1003, -1015] or "banned" in msg_lower or "too many requests" in msg_lower or "way too many" in msg_lower:
                            add_log(f"⚠️ RATE LIMIT/BAN. Hibernating for 5 minutes...")
                            time.sleep(300)
                            continue
                        elif code == -1121: # Invalid symbol
                            add_log(f"⏭️ Skipping {sym} (Not listed on Binance Futures).")
                            break
                        elif 'msg' in data:
                            add_log(f"❌ API Error for {sym}: {data['msg']}")
                            break
                        
                    if not data or len(data) == 0:
                        # No more data
                        break
                        
                    all_klines.extend(data)
                    harvest_status["candles_fetched"] += len(data)
                    
                    if harvest_status["candles_fetched"] % 30000 == 0 and harvest_status["candles_fetched"] > 0:
                        add_log(f"⏳ {sym} [{tf}]: Fetched {harvest_status['candles_fetched']:,} candles...")
                        
                    if is_update:
                        new_start_time = data[-1][0] + 1
                        if new_start_time <= current_start_time or len(data) < 1500:
                            break
                        current_start_time = new_start_time
                        
                        current_time = int(time.time() * 1000)
                        total_range = max(current_time - last_ts, 1)
                        fraction = (current_start_time - last_ts) / total_range
                        harvest_status["current_fraction"] = min(max(fraction, 0.0), 1.0)
                    else:
                        new_end_time = data[0][0] - 1
                        
                        if new_end_time >= end_time:
                            break
                            
                        end_time = new_end_time
                        
                        # Calculate granular progress
                        current_time = int(time.time() * 1000)
                        assumed_start = 1577836800000 # 2020-01-01
                        fraction = (current_time - end_time) / max(current_time - assumed_start, 1)
                        harvest_status["current_fraction"] = min(max(fraction, 0.0), 1.0)
                    
                    # Safe Throttle: Binance weight limit is 2400/min.
                    # 1 request of 1500 limit = 10 weight. Max = 240 req/min = 4 req/sec.
                    # 1.0s sleep = 1 req/sec (Safe zone, 600 weight/min).
                    time.sleep(1.0) 
                    
                if all_klines:
                    new_df = pd.DataFrame(all_klines, columns=[
                        'ts', 'open', 'high', 'low', 'close', 'volume', 'close_time', 
                        'quote_vol', 'trades', 'taker_buy_base', 'taker_buy_quote', 'ignore'
                    ])
                    new_df['ts'] = pd.to_numeric(new_df['ts'])
                    
                    if is_update and existing_df is not None:
                        add_log(f"🧬 Appending {len(new_df)} candles & Re-computing Tri-Factor...")
                        combined_df = pd.concat([existing_df, new_df], ignore_index=True)
                        combined_df = combined_df.drop_duplicates(subset=['ts'], keep='last').sort_values('ts').reset_index(drop=True)
                        df = compute_tri_factor(combined_df)
                    else:
                        add_log(f"🧬 Computing Tri-Factor for {sym} [{tf}] ({len(all_klines):,} rows)")
                        new_df = new_df.sort_values('ts').reset_index(drop=True)
                        df = compute_tri_factor(new_df)
                    
                    out_path = os.path.join(DATA_LAKE_DIR, f"{sym}_{tf}.parquet")
                    df.to_parquet(out_path, index=False)
                    add_log(f"💾 Saved Tri-Factor Parquet: {out_path}")
                else:
                    if is_update:
                        add_log(f"✅ {sym} [{tf}] is already up-to-date.")
                    elif "Not listed" not in str(harvest_status["logs"][-1:]):
                        add_log(f"⚠️ No data extracted for {sym} [{tf}]")
                    
                harvest_status["completed_symbols"] += 1
                
        if not harvest_status.get("cancel_requested"):
            add_log("✅ HARVEST COMPLETE. Data Lake is ready.")
            add_log("🔄 Aggregating DNA Baseline Metrics...")
            aggregate_baseline_metrics(symbols)
        add_log("✅ DNA Baseline Synced to JSON!")
        
        add_log("🤖 Triggering Autonomous MTF Miners (15m)...")
        try:
            import subprocess
            miner_path = os.path.join(os.path.dirname(__file__), "cheat_mode_miner.py")
            # Run 15m Miner synchronously, passing the specific symbols
            sym_str = ",".join(symbols)
            subprocess.run([sys.executable, miner_path, "1m", "15m", "4", sym_str], check=True)
            add_log("✅ Ultra-Scalp Miner (15m) Completed!")
        except Exception as ex:
            add_log(f"⚠️ Failed to launch miners: {ex}")
            
        add_log("🚀 Auto-Deploying DNA to OpenWrt Router...")
        try:
            import subprocess
            sync_script = os.path.join(os.path.dirname(__file__), "..", "deploy", "sync_dna.sh")
            subprocess.run(["bash", sync_script], check=True)
            add_log("✅ DNA Successfully Sent to Router! Omni Dashboard is now Live with new Data.")
        except Exception as e:
            add_log(f"⚠️ Failed to auto-deploy DNA: {e}")
            
    except Exception as e:
        add_log(f"❌ FATAL ERROR: {str(e)}")
    finally:
        harvest_status["is_running"] = False

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/cross_coin")
def cross_coin():
    return render_template("cross_coin.html")

@app.route("/api/cross_coin_data", methods=["GET"])
def get_cross_coin_data():
    path = os.path.join(os.path.dirname(__file__), "..", "data", "cross_coin_forensics.json")
    if os.path.exists(path):
        try:
            with open(path, 'r') as f:
                data = json.load(f)
            return jsonify(data)
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    return jsonify({})


@app.route("/api/harvest", methods=["POST"])
def start_harvest():
    if harvest_status["is_running"]:
        return jsonify({"status": "error", "message": "Harvest already in progress"}), 400
        
    data = request.json
    symbols = [s.strip().upper() for s in data.get("symbols", "").split(",") if s.strip()]
    timeframes = data.get("timeframes", [])
    force_update = data.get("force_update", False)
    
    if not symbols or not timeframes:
        return jsonify({"status": "error", "message": "Symbols and Timeframes required"}), 400
        
    thread = threading.Thread(target=fetch_history_worker, args=(symbols, timeframes, force_update))
    thread.daemon = True
    thread.start()
    
    return jsonify({"status": "ok", "message": "Harvesting started"})

@app.route("/api/status", methods=["GET"])
def get_status():
    return jsonify(harvest_status)

@app.route("/api/get_existing_symbols", methods=["GET"])
def get_existing_symbols():
    files = glob.glob(os.path.join(DATA_LAKE_DIR, "*_1m.parquet"))
    symbols = []
    for file in files:
        filename = os.path.basename(file)
        sym = filename.split('_')[0]
        if sym and sym not in symbols:
            symbols.append(sym)
    return jsonify({"status": "ok", "symbols": symbols})

@app.route("/api/cancel_harvest", methods=["POST"])
def cancel_harvest():
    if harvest_status["is_running"]:
        harvest_status["cancel_requested"] = True
        return jsonify({"status": "ok", "message": "Cancel requested"})
    return jsonify({"status": "error", "message": "Not running"}), 400

@app.route("/api/analyze", methods=["GET"])
def analyze_data():
    symbols_filter = request.args.get("symbols", "").strip()
    target_symbols = []
    if symbols_filter:
        target_symbols = [s.strip().upper() for s in symbols_filter.split(",") if s.strip()]

    files = glob.glob(os.path.join(DATA_LAKE_DIR, "*_1m.parquet"))
    if not files:
        return jsonify({"status": "error", "message": "No parquet files found in data lake."}), 400
    
    try:
        conn = duckdb.connect(database=':memory:')
        results = []
        for file in files:
            filename = os.path.basename(file)
            parts = filename.replace('.parquet', '').split('_')
            if len(parts) >= 2:
                sym = parts[0]
                tf = parts[1]
                
                if target_symbols and sym not in target_symbols:
                    continue
                
                cols_df = conn.execute(f"DESCRIBE '{file}'").df()
                cols = cols_df['column_name'].tolist()
                
                density_col = "AVG(CAST(quote_vol AS DOUBLE) / NULLIF(CAST(trades AS DOUBLE), 0))" if "quote_vol" in cols else "0.0"
                rsi_col = "arg_max(srsi_13_k, ts)" if "srsi_13_k" in cols else "0.0"
                dist_ema_col = "arg_max(dist_ema55, ts)" if "dist_ema55" in cols else "0.0"
                atr_col = "AVG(atr_14)" if "atr_14" in cols else "0.0"
                
                query = f"""
                SELECT 
                    COUNT(*) as candles,
                    AVG(vol_z_score) as avg_z_score,
                    AVG(cvd_step) as avg_cvd,
                    {density_col} as avg_density,
                    AVG(wick_absorption) as avg_wick_absorption,
                    {rsi_col} as latest_srsi_k,
                    {atr_col} as avg_atr,
                    {dist_ema_col} as latest_dist_ema55
                FROM '{file}'
                """
                res = conn.execute(query).fetchone()
                
                results.append({
                    "symbol": sym,
                    "candles": res[0],
                    "avg_z_score": res[1],
                    "avg_cvd": res[2],
                    "avg_density": res[3],
                    "avg_wick_absorption": res[4],
                    "latest_srsi_k": res[5],
                    "avg_atr": res[6],
                    "latest_dist_ema55": res[7]
                })
                
        if not results:
            return jsonify({"status": "error", "message": "Could not parse any parquet files."}), 400
            
        final_df = pd.DataFrame(results)
        
        # Group by symbol across timeframes
        grouped = final_df.groupby('symbol').agg({
            'avg_z_score': 'mean',
            'avg_cvd': 'mean',
            'avg_density': 'mean',
            'avg_wick_absorption': 'mean',
            'latest_srsi_k': 'mean',
            'avg_atr': 'mean',
            'latest_dist_ema55': 'mean',
            'candles': 'sum'
        }).reset_index()
        
        # Sort by avg_cvd to surface the most manipulated/volatile
        grouped = grouped.sort_values('avg_cvd', ascending=False)
        
        cg_rank_dict = get_cg_ranking()
        
        # Load baseline metrics to get backtest results
        baseline_path = os.path.join(os.path.dirname(__file__), "..", "data", "dna_baseline_metrics.json")
        baseline_data = {}
        if os.path.exists(baseline_path):
            try:
                with open(baseline_path, 'r') as f:
                    baseline_data = json.load(f).get("coin_profiles", {})
            except:
                pass
        
        def classify_asset(row):
            sym = row['symbol']
            rank = cg_rank_dict.get(sym, 9999)
            density = row['avg_density']
            
            # Hybrid 2D Matrix: Market Cap Rank vs Orderflow Density
            if sym in ['XAUUSDT', 'XAGUSDT', 'US30USDT', 'SPXUSDT', 'NDXUSDT']:
                return 'TRADFI (COMMODITIES/INDICES)'
            elif rank <= 50:
                if density > 300: return 'MAJOR (ACTIVE)'
                elif density >= 100: return 'MAJOR'
                else: return 'MAJOR (DORMANT)'
            elif rank <= 150:
                if density > 300: return 'MID-CAP (HOT)'
                elif density >= 100: return 'MID-CAP'
                else: return 'SHITCOIN (ILLIQUID MID-CAP)'
            else:
                if density > 300: return 'SHITCOIN (PUMP/MANIPULATED)'
                else: return 'SHITCOIN'
            
        grouped['rank'] = grouped['symbol'].apply(lambda sym: cg_rank_dict.get(sym, 9999))
        grouped['asset_class'] = grouped.apply(classify_asset, axis=1)
        
        grouped['optimal_sl_atr'] = grouped['symbol'].apply(lambda sym: baseline_data.get(sym, {}).get('optimal_sl_atr', 'N/A'))
        grouped['optimal_tp_atr'] = grouped['symbol'].apply(lambda sym: baseline_data.get(sym, {}).get('optimal_tp_atr', 'N/A'))
        grouped['best_win_rate'] = grouped['symbol'].apply(lambda sym: baseline_data.get(sym, {}).get('best_win_rate', 'N/A'))
        grouped['max_rr'] = grouped['symbol'].apply(lambda sym: baseline_data.get(sym, {}).get('max_rr', 'N/A'))
        
        data = grouped.to_dict(orient='records')
        return jsonify({"status": "ok", "data": data})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route("/api/export_history", methods=["GET"])
def export_history():
    symbol = request.args.get("symbol", "").upper().strip()
    if not symbol:
        return jsonify({"status": "error", "message": "Symbol required"}), 400
        
    intervals = ["1d", "4h", "1h", "1w"]
    data = {}
    
    try:
        conn = duckdb.connect(database=':memory:')
        for tf in intervals:
            file_path = os.path.join(DATA_LAKE_DIR, f"{symbol}_{tf}.parquet")
            if not os.path.exists(file_path):
                continue
            
            query = f"SELECT ts, open, high, low, close, volume, close_time, quote_vol FROM '{file_path}' ORDER BY ts ASC"
            df = conn.execute(query).df()
            
            records = []
            for row in df.itertuples(index=False):
                # Ensure Binance standard format: [ts, open, high, low, close, volume, close_time, quote_asset_volume]
                records.append([
                    int(row[0]),
                    float(row[1]),
                    float(row[2]),
                    float(row[3]),
                    float(row[4]),
                    float(row[5]),
                    int(row[6]),
                    float(row[7])
                ])
            data[tf] = records
        conn.close()
            
        if not data:
            return jsonify({"status": "error", "message": f"No parquet data found for {symbol}"}), 404
            
        return jsonify({"status": "ok", "data": data})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

import functools

@functools.lru_cache(maxsize=10)
def get_cached_mtf_data(symbol, tf):
    file_path = os.path.join(DATA_LAKE_DIR, f"{symbol}_1m.parquet")
    if not os.path.exists(file_path):
        return None
    df = pd.read_parquet(file_path)
    df['ts_datetime'] = pd.to_datetime(df['ts'], unit='ms')
    df.set_index('ts_datetime', inplace=True)
    
    if tf != '1m':
        df = df.resample(tf.replace('m', 'min')).agg({
            'ts': 'first',
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum'
        }).dropna()
        
    # Recalculate indicators
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss.replace(0, 1e-8)
    rsi_series = 100 - (100 / (1 + rs))
    
    rsi_min = rsi_series.rolling(window=14).min()
    rsi_max = rsi_series.rolling(window=14).max()
    stoch_raw = 100 * (rsi_series - rsi_min) / (rsi_max - rsi_min).replace(0, 1e-8)
    stoch_raw = stoch_raw.clip(0, 100).fillna(50)
    
    ehlers_k = {"1m": 0.5, "3m": 0.4, "5m": 0.3, "15m": 0.2}.get(tf, 0.5)
    df['srsi_k'] = ehlers_super_smoother_np(stoch_raw.values, ehlers_k)
    
    fibs = [8, 13, 21, 34, 55, 89, 144, 233, 377, 610]
    for p in fibs:
        df[f'ema_{p}'] = df['close'].ewm(span=p, adjust=False).mean()
        
    return df

@app.route("/api/visualizer_chunk", methods=["GET"])
def get_visualizer_chunk():
    symbol = request.args.get("symbol", "").upper().strip()
    offset = int(request.args.get("offset", 0))
    limit = int(request.args.get("limit", 1000))
    tf = request.args.get("tf", "1m")
    
    if not symbol:
        return jsonify({"status": "error", "message": "Symbol required"}), 400
        
    try:
        df = get_cached_mtf_data(symbol, tf)
        if df is None or df.empty:
            return jsonify({"status": "ok", "data": {"klines": [], "emas": {}, "srsi": [], "pivots": [], "sweeps": []}})
            
        # apply offset and limit
        df_chunk = df.iloc[offset:offset+limit]
        if df_chunk.empty:
            return jsonify({"status": "ok", "data": {"klines": [], "emas": {}, "srsi": [], "pivots": [], "sweeps": []}})
            
        klines = []
        srsi = []
        emas = {str(p): [] for p in [8, 13, 21, 34, 55, 89, 144, 233, 377, 610]}
        
        for _, record in df_chunk.iterrows():
            t = int(record['ts'] / 1000)
            klines.append({
                "time": t,
                "open": float(record['open']),
                "high": float(record['high']),
                "low": float(record['low']),
                "close": float(record['close'])
            })
            if not pd.isna(record["srsi_k"]):
                srsi.append({"time": t, "value": float(record['srsi_k'])})
            for p in emas.keys():
                k = f"ema_{p}"
                if k in record and not pd.isna(record[k]):
                    emas[str(p)].append({"time": t, "value": float(record[k])})
                    
        return jsonify({
            "status": "ok",
            "data": {
                "klines": klines,
                "srsi": srsi,
                "emas": emas,
                "pivots": [], # Disable pivots in visualizer for now to improve performance
                "sweeps": []
            }
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

def aggregate_baseline_metrics(target_symbols=None):
    """Aggregates metrics from Data Lake by Asset Class and saves to JSON."""
    files = glob.glob(os.path.join(DATA_LAKE_DIR, "*_1m.parquet"))
    if target_symbols:
        files = [f for f in files if os.path.basename(f).split('_')[0] in target_symbols]
    if not files: return
    try:
        conn = duckdb.connect(database=':memory:')
        results = []
        for file in files:
            filename = os.path.basename(file)
            parts = filename.replace('.parquet', '').split('_')
            if len(parts) >= 2:
                sym = parts[0]
                cols_df = conn.execute(f"DESCRIBE '{file}'").df()
                cols = cols_df['column_name'].tolist()
                
                density_col = "AVG(CAST(quote_vol AS DOUBLE) / NULLIF(CAST(trades AS DOUBLE), 0))" if "quote_vol" in cols else "0.0"
                rsi_col = "AVG(srsi_13_k)" if "srsi_13_k" in cols else "0.0"
                atr_col = "AVG(atr_14)" if "atr_14" in cols else "0.0"
                
                query = f"""
                SELECT 
                    AVG(vol_z_score) as avg_z_score,
                    {density_col} as avg_density,
                    {rsi_col} as avg_rsi,
                    {atr_col} as avg_atr
                FROM '{file}'
                """
                res = conn.execute(query).fetchone()
                if res[0] is not None:
                    results.append({
                        "symbol": sym,
                        "avg_z_score": res[0],
                        "avg_density": res[1],
                        "avg_rsi": res[2],
                        "avg_atr": res[3]
                    })
        if not results: return
        df = pd.DataFrame(results)
        grouped = df.groupby('symbol').mean(numeric_only=True).reset_index()
        
        cg_rank_dict = get_cg_ranking()
        def classify(sym, density):
            rank = cg_rank_dict.get(sym, 9999)
            if rank <= 50:
                return 'MAJOR'
            elif rank <= 150:
                return 'MID-CAP'
            else:
                return 'SHITCOIN'
                
        grouped['base_class'] = grouped.apply(lambda row: classify(row['symbol'], row['avg_density']), axis=1)
        
        class_agg = grouped.groupby('base_class').agg({
            'avg_z_score': 'mean',
            'avg_density': 'mean',
            'avg_atr': 'mean'
        }).reset_index()
        
        # --- PHASE 3: EMPIRICAL BACKTEST MTF (EHLERS + EMA + LTE) ---
        try:
            coin_profiles = run_empirical_backtest_mtf(target_symbols)
        except Exception as e:
            print(f"[BACKGROUND] Backtest error: {e}")
            coin_profiles = {}
        # ------------------------------------------------
        
        for _, row in grouped.iterrows():
            sym = row['symbol']
            if sym not in coin_profiles:
                coin_profiles[sym] = {}
            coin_profiles[sym]['dynamic_category'] = row['base_class']

        output = {"class_metrics": {}, "coin_profiles": coin_profiles}
        for _, row in class_agg.iterrows():
            output["class_metrics"][row['base_class']] = {
                'avg_z_score': float(row['avg_z_score']),
                'avg_density': float(row['avg_density']),
                'avg_atr': float(row['avg_atr'])
            }
            
        output["class_metrics"]['UNKNOWN'] = {
            'avg_z_score': 0.0,
            'avg_density': 0.0,
            'avg_atr': 0.0
        }
        
        out_path = os.path.join(os.path.dirname(__file__), "..", "data", "dna_baseline_metrics.json")
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        
        existing_data = {"class_metrics": {}, "coin_profiles": {}}
        if os.path.exists(out_path):
            try:
                with open(out_path, 'r') as f:
                    existing_data = json.load(f)
            except: pass
            
        # Merge class metrics if applicable (don't overwrite all if only target_symbols provided)
        if not target_symbols:
            existing_data["class_metrics"] = output["class_metrics"]
        else:
            for cls_name, cls_data in output["class_metrics"].items():
                if cls_name != 'UNKNOWN' or 'UNKNOWN' not in existing_data["class_metrics"]:
                    existing_data["class_metrics"][cls_name] = cls_data

        for sym, prof in output["coin_profiles"].items():
            existing_data["coin_profiles"][sym] = prof

        with open(out_path, 'w') as f:
            json.dump(existing_data, f, indent=4)
        print(f"[BACKGROUND] Baseline metrics aggregated and saved to {out_path}")
    except Exception as e:
        print(f"[BACKGROUND] Error aggregating baseline: {e}")

if __name__ == "__main__":
    print(f"🚀 Quant Lab Starting. Data Lake Directory: {DATA_LAKE_DIR}")
    app.run(host="0.0.0.0", port=5051, debug=True, use_reloader=False)
