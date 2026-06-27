import os
import glob
import json
import pandas as pd
import numpy as np
import itertools
from collections import defaultdict
from scipy.signal import argrelextrema

import sys
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

DATA_LAKE_DIR = os.path.join(os.path.dirname(__file__), "data_lake")
MIN_SAMPLE_SIZE = 50

# Categorical DNA Isolation (Dynamic from DuckDB Rank)
DNA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "dna_baseline_metrics.json")
try:
    with open(DNA_PATH, 'r') as f:
        dna_data = json.load(f)
        coin_profiles = dna_data.get('coin_profiles', {})
except Exception as e:
    print(f"Warning: Failed to load DNA metrics for categorization: {e}")
    coin_profiles = {}

TF_PANDAS_MAP = {'1m': '1min', '3m': '3min', '5m': '5min', '15m': '15min', '1h': '1h', '4h': '4h', '1d': '1D'}

def get_category(sym):
    profile = coin_profiles.get(sym, {})
    return profile.get('dynamic_category', 'UNKNOWN_CLASS')

def ehlers_super_smoother_np(src, period):
    if len(src) == 0 or period < 1: return src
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

def compute_mtf_srsi(df):
    rsi_period, stoch_period, ehlers_k = 13, 13, 8
    log_close = np.log(df['close'].replace(0, np.nan).dropna())
    delta = log_close.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(alpha=1/rsi_period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/rsi_period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, 1e-8)
    rsi_series = 100 - (100 / (1 + rs))
    rsi_min = rsi_series.rolling(window=stoch_period).min()
    rsi_max = rsi_series.rolling(window=stoch_period).max()
    stoch_raw = 100 * (rsi_series - rsi_min) / (rsi_max - rsi_min).replace(0, 1e-8)
    stoch_raw = stoch_raw.clip(0, 100).fillna(50)
    df['srsi_k'] = ehlers_super_smoother_np(stoch_raw.values, ehlers_k)
    return df

def resample_to_mtf(df, target_tf):
    if target_tf == '1m':
        return df
    pd_tf = TF_PANDAS_MAP.get(target_tf, target_tf)
    df['datetime'] = pd.to_datetime(df['ts'], unit='ms')
    df.set_index('datetime', inplace=True)
    
    # Aggregation rules
    resampled = df.resample(pd_tf).agg({
        'ts': 'first',
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'volume': 'sum'
    }).dropna()
    resampled.reset_index(drop=True, inplace=True)
    return resampled

def compute_fib_emas(df):
    fibs = [8, 13, 21, 34, 55, 89, 144, 233, 377, 610]
    for fib in fibs:
        df[f'ema_{fib}'] = df['close'].ewm(span=fib, adjust=False).mean()
    return df, fibs

def get_srsi_zone(val):
    if pd.isna(val): return "UNKNOWN"
    if val < 20: return "OVERSOLD (<20)"
    if val > 80: return "OVERBOUGHT (>80)"
    return "NEUTRAL (20-80)"

def get_smc_state(idx, highs, lows, vols, sh_idx, sl_idx, order=5):
    """Enhanced SMC state classifier — aligned with smc_engine.py vocabulary.
    Detects: LIQ_SWEEP_LOW/HIGH, BOS_UP/DOWN, CHOCH_BULL/BEAR, CHOP_SWEEP.
    """
    sweep_window = 15
    valid_sl = sl_idx[sl_idx < idx - sweep_window]
    valid_sh = sh_idx[sh_idx < idx - sweep_window]
    
    if len(valid_sl) == 0 or len(valid_sh) == 0:
        return "NO_STRUCTURE"
        
    last_sl_idx = valid_sl[-1]
    last_sh_idx = valid_sh[-1]
    last_sl_val = lows[last_sl_idx]
    last_sh_val = highs[last_sh_idx]
    
    recent_lows = lows[idx - sweep_window : idx + 1]
    recent_highs = highs[idx - sweep_window : idx + 1]
    recent_vols = vols[idx - sweep_window : idx + 1]
    
    if len(recent_lows) == 0: return "NO_STRUCTURE"
    
    min_recent_low = np.min(recent_lows)
    max_recent_high = np.max(recent_highs)
    
    avg_vol_50 = np.mean(vols[max(0, idx-50):idx]) if idx > 0 else 0
    max_recent_vol = np.max(recent_vols)
    high_vol_sweep = max_recent_vol > (avg_vol_50 * 1.5) if avg_vol_50 > 0 else False
    
    is_sweep_low = min_recent_low < last_sl_val
    is_sweep_high = max_recent_high > last_sh_val
    is_bos_up = highs[idx] > last_sh_val * 1.005
    is_bos_down = lows[idx] < last_sl_val * 0.995

    # CHoCH: structure sequence break (need 2+ swings of each type)
    if len(valid_sl) >= 2 and len(valid_sh) >= 2:
        prev_sl_val = lows[valid_sl[-2]]
        prev_sh_val = highs[valid_sh[-2]]
        was_bullish = last_sl_val > prev_sl_val  # HL pattern = bullish structure
        was_bearish = last_sh_val < prev_sh_val  # LH pattern = bearish structure
        
        if was_bullish and is_sweep_low and not is_bos_up:
            return "CHOCH_BEAR"  # Bullish structure broken downward
        if was_bearish and is_sweep_high and not is_bos_down:
            return "CHOCH_BULL"  # Bearish structure broken upward

    if is_sweep_low and is_sweep_high:
        return "CHOP_SWEEP"
    elif is_sweep_low:
        return "LIQ_SWEEP_LOW_HVOL" if high_vol_sweep else "LIQ_SWEEP_LOW"
    elif is_sweep_high:
        return "LIQ_SWEEP_HIGH_HVOL" if high_vol_sweep else "LIQ_SWEEP_HIGH"
    elif is_bos_up:
        return "BOS_UP"
    elif is_bos_down:
        return "BOS_DOWN"
    else:
        return "INSIDE_STRUCTURE"

def cheat_mode_miner(base_tf="1m", target_tf="15m", forward_window=4, target_symbols=None):
    files = glob.glob(os.path.join(DATA_LAKE_DIR, f"*_{base_tf}.parquet"))
    
    if target_symbols:
        files = [f for f in files if os.path.basename(f).split('_')[0] in target_symbols]
    
    stats = defaultdict(lambda: defaultdict(lambda: {'total': 0, 'pump': 0, 'dump': 0, 'neutral': 0}))
    
    for file_1m in files:
        sym = os.path.basename(file_1m).split('_')[0]
        cat = get_category(sym)
        
        print(f"Mining {sym} ({cat}) -> MTF Resampling: {base_tf} to {target_tf}...")
        try:
            df = pd.read_parquet(file_1m)
            if len(df) < 1000: continue
            
            # Resample strictly BEFORE indicator math
            if target_tf != '1m':
                df = resample_to_mtf(df, target_tf)
            
            # Compute new indicators on new timeframe
            df = compute_mtf_srsi(df)
            df, fibs = compute_fib_emas(df)
            
            closes = df['close'].values
            highs = df['high'].values
            lows = df['low'].values
            vols = df['volume'].values
            n = len(df)
            if n <= forward_window: continue
            
            # Find swing pivots for the whole series (vectorized)
            order = 5
            sh_idx = argrelextrema(highs, np.greater, order=order)[0]
            sl_idx = argrelextrema(lows, np.less, order=order)[0]
            
            # Forward Excursion calculated in target_tf candles
            rev_highs = pd.Series(highs[::-1])
            rev_lows = pd.Series(lows[::-1])
            
            mfe_arr = rev_highs.rolling(forward_window, min_periods=1).max().values[::-1]
            mae_arr = rev_lows.rolling(forward_window, min_periods=1).min().values[::-1]
            
            mfe_pct = (mfe_arr - closes) / closes * 100
            mae_pct = (closes - mae_arr) / closes * 100
            
            # Ground Truth Definition
            is_pump = (mfe_pct > 2.0) & (mae_pct < 0.5)
            is_dump = (mae_pct > 2.0) & (mfe_pct < 0.5)
            
            srsi_k = df['srsi_k'].values
            
            for fast_fib, slow_fib in itertools.combinations(fibs, 2):
                ema_fast = df[f'ema_{fast_fib}'].values
                ema_slow = df[f'ema_{slow_fib}'].values
                
                prev_fast = np.roll(ema_fast, 1)
                prev_slow = np.roll(ema_slow, 1)
                prev_fast[0] = ema_fast[0]
                prev_slow[0] = ema_slow[0]
                
                cross_up = (ema_fast > ema_slow) & (prev_fast <= prev_slow)
                cross_down = (ema_fast < ema_slow) & (prev_fast >= prev_slow)
                
                events_up = np.where(cross_up)[0]
                events_down = np.where(cross_down)[0]
                
                for idx in events_up:
                    if idx >= n - forward_window: continue
                    zone = get_srsi_zone(srsi_k[idx])
                    smc = get_smc_state(idx, highs, lows, vols, sh_idx, sl_idx, order=order)
                    key = (fast_fib, slow_fib, "GOLDEN_CROSS", zone, smc)
                    stats[sym][key]['total'] += 1
                    if is_pump[idx]: stats[sym][key]['pump'] += 1
                    elif is_dump[idx]: stats[sym][key]['dump'] += 1
                    else: stats[sym][key]['neutral'] += 1
                    
                for idx in events_down:
                    if idx >= n - forward_window: continue
                    zone = get_srsi_zone(srsi_k[idx])
                    smc = get_smc_state(idx, highs, lows, vols, sh_idx, sl_idx, order=order)
                    key = (fast_fib, slow_fib, "DEATH_CROSS", zone, smc)
                    stats[sym][key]['total'] += 1
                    if is_dump[idx]: stats[sym][key]['dump'] += 1
                    elif is_pump[idx]: stats[sym][key]['pump'] += 1
                    else: stats[sym][key]['neutral'] += 1
                    
        except Exception as e:
            print(f"Error on {sym}: {e}")
            
    # Resolve Probabilities
    results = {}
    for sym_key, patterns in stats.items():
        sym_results = []
        for key, counts in patterns.items():
            if counts['total'] < MIN_SAMPLE_SIZE: continue
            
            fast, slow, ctype, zone, smc = key
            p_pump = (counts['pump'] / counts['total']) * 100
            p_dump = (counts['dump'] / counts['total']) * 100
            
            sym_results.append({
                "pattern_signature": f"EMA_{fast} crosses EMA_{slow} ({ctype})",
                "srsi_condition": zone,
                "smc_state": smc,
                "total_occurrences": counts['total'],
                "prob_pump_pct": round(p_pump, 2),
                "prob_dump_pct": round(p_dump, 2),
                "raw_hits": {"pump": counts['pump'], "dump": counts['dump'], "neutral": counts['neutral']}
            })
            
        bullish = sorted([r for r in sym_results if "GOLDEN" in r['pattern_signature']], key=lambda x: x['prob_pump_pct'], reverse=True)[:15]
        bearish = sorted([r for r in sym_results if "DEATH" in r['pattern_signature']], key=lambda x: x['prob_dump_pct'], reverse=True)[:15]
        
        results[sym_key] = {
            "top_bullish_anomalies": bullish,
            "top_bearish_anomalies": bearish
        }
        
    out_path = os.path.join(os.path.dirname(__file__), "..", "data", f"golden_patterns_mtf_{target_tf}.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    
    existing_data = {}
    if os.path.exists(out_path):
        try:
            with open(out_path, 'r') as f:
                existing_data = json.load(f)
        except Exception as e:
            print(f"Warning: Failed to load existing {out_path}, starting fresh. Error: {e}")
            
    for sym_key, sym_data in results.items():
        existing_data[sym_key] = sym_data
        
    with open(out_path, 'w') as f:
        json.dump(existing_data, f, indent=4)
        
    print(f"\n[!] MTF Permutation Mining Complete ({target_tf}).")
    print(f"[!] Evaluated dynamic combination planes across {(len(fibs)*(len(fibs)-1))//2} EMA pairs.")
    print(f"[!] Golden Patterns DNA saved to: {os.path.abspath(out_path)}")

if __name__ == "__main__":
    base_tf = sys.argv[1] if len(sys.argv) > 1 else "1m"
    target_tf = sys.argv[2] if len(sys.argv) > 2 else "15m"
    window = int(sys.argv[3]) if len(sys.argv) > 3 else 4 # Forward window in terms of target_tf candles
    
    target_symbols = None
    if len(sys.argv) > 4 and sys.argv[4]:
        target_symbols = [s.strip().upper() for s in sys.argv[4].split(",") if s.strip()]
    
    print(f"Running CHEAT MODE V3: MTF Resampling Miner (Base: {base_tf} -> Target: {target_tf}, Fwd: {window} candles, Target: {target_symbols})")
    cheat_mode_miner(base_tf, target_tf, window, target_symbols)
    
    # Auto-trigger cross coin forensics update if running 15m target
    if target_tf == "15m":
        try:
            from cross_coin_analyzer import analyze_cross_coin
            import subprocess
            import os
            print("\n[!] Triggering auto-update for Cross-Coin Forensics...")
            analyze_cross_coin()
            json_path = os.path.join(os.path.dirname(__file__), "..", "data", "cross_coin_forensics.json")
            if os.path.exists(json_path):
                subprocess.run(["scp", json_path, "root@192.168.1.100:/mnt/mmcblk2p4/immortal-sniper/data/"], check=False)
                print("[!] Cross-Coin Forensics successfully synced to OpenWrt.")
        except Exception as e:
            print(f"[!] Failed to auto-update cross coin forensics: {e}")
