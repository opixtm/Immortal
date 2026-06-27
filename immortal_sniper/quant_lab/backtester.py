import os
import glob
import json
import pandas as pd
import numpy as np
import sys

# Add parent dir to path to import engine
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from engine.indicators import ema_series

DATA_LAKE_DIR = os.path.join(os.path.dirname(__file__), "data_lake")

def compute_fib_emas(df):
    fibs = [8, 13, 21, 34, 55, 89, 144, 233, 377, 610]
    closes_list = df['close'].tolist()
    for fib in fibs:
        df[f'ema_{fib}'] = ema_series(closes_list, fib)
    # Trend validator: Bullish if fast EMAs > slow EMAs
    df['trend_bull'] = (df['ema_8'] > df['ema_13']) & (df['ema_13'] > df['ema_21']) & (df['ema_21'] > df['ema_34'])
    df['trend_bear'] = (df['ema_8'] < df['ema_13']) & (df['ema_13'] < df['ema_21']) & (df['ema_21'] < df['ema_34'])
    return df

def run_empirical_backtest_mtf(target_symbols=None):
    files_1m = glob.glob(os.path.join(DATA_LAKE_DIR, "*_1m.parquet"))
    if target_symbols:
        files_1m = [f for f in files_1m if os.path.basename(f).split('_')[0] in target_symbols]
    
    coin_profiles = {}
    
    for file_1m in files_1m:
        try:
            sym = os.path.basename(file_1m).split('_')[0]
            
            # Load 1m data
            df_1m = pd.read_parquet(file_1m)
            if len(df_1m) < 1000: continue
            
            # Load 15m data for macro
            file_15m = os.path.join(DATA_LAKE_DIR, f"{sym}_15m.parquet")
            df_15m = pd.read_parquet(file_15m) if os.path.exists(file_15m) else None
            
            # 1. MTF Matrix Alignment (Anti-Leakage)
            if df_15m is not None and not df_15m.empty:
                # We expect df_15m to now contain ema_233 and ema_610 after app.py update
                cols_to_extract = ['ts', 'cvd_step']
                if 'ema_233' in df_15m.columns and 'ema_610' in df_15m.columns:
                    cols_to_extract.extend(['ema_233', 'ema_610'])
                df_15m_macro = df_15m[cols_to_extract].copy()
                rename_dict = {'cvd_step': 'cvd_step_15m'}
                if 'ema_233' in df_15m_macro.columns:
                    rename_dict.update({'ema_233': 'ema_233_15m', 'ema_610': 'ema_610_15m'})
                df_15m_macro.rename(columns=rename_dict, inplace=True)
                df_1m = pd.merge_asof(df_1m.sort_values('ts'), df_15m_macro.sort_values('ts'), on='ts', direction='backward')
            else:
                closes_list = df_1m['close'].tolist()
                df_1m['ema_233_15m'] = ema_series(closes_list, 233 * 15)
                df_1m['ema_610_15m'] = ema_series(closes_list, 610 * 15)
                df_1m['cvd_step_15m'] = df_1m['cvd_step'] if 'cvd_step' in df_1m.columns else 0.0
                
            # Compute Fibonacci EMAs on 1m
            df_1m = compute_fib_emas(df_1m)
            
            # StochRSI on 1m (Direct from Parquet)
            if 'srsi_13_k' in df_1m.columns:
                df_1m['srsi_k'] = df_1m['srsi_13_k']
            else:
                df_1m['srsi_k'] = 50.0
            
            # ATR on 1m
            high_low = df_1m['high'] - df_1m['low']
            high_close = (df_1m['high'] - df_1m['close'].shift()).abs()
            low_close = (df_1m['low'] - df_1m['close'].shift()).abs()
            tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
            df_1m['atr_14'] = tr.rolling(window=14).mean().bfill() if hasattr(tr.rolling(window=14).mean(), 'bfill') else tr.rolling(window=14).mean().fillna(method='bfill')
            
            # HYBRID DATA-DRIVEN SETUPS (Model A + B + C) - TIGHTENED (ANOMALY ONLY)
            # A. Pure Volatility Breakout (Extreme Momentum)
            setup_breakout = (df_1m['vol_z_score'] > 3.5) & (df_1m['close'] > df_1m['high'].shift(1))
            
            # B. SMC Liquidation Sweep (Extreme Tail / 85% wick)
            setup_sweep = (df_1m['wick_absorption'] > 0.85) & (df_1m['close'] > df_1m['open'])
            
            # C. Order Flow Imbalance (Massive Buy Wall / Anomalous CVD)
            cvd_cond = (df_1m['cvd_step'] > 100.0) if 'cvd_step' in df_1m.columns else False
            
            # Gabungkan skenario
            df_1m['setup_bull'] = setup_breakout | setup_sweep | cvd_cond
            
            # Filter Opsional: Jangan masuk saat badai macro bearish (opsional, kita bypass sementara agar tidak overfit)
            # if 'ema_233_15m' in df_1m.columns and 'ema_610_15m' in df_1m.columns:
            #     df_1m['setup_bull'] = df_1m['setup_bull'] & (df_1m['ema_233_15m'] > df_1m['ema_610_15m'])
                    
            # Grid Search for Dynamic Parameter Sweep
            sl_multipliers = [1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0]
            tp_multipliers = [1.0, 1.5, 2.0, 3.0, 4.0, 5.0]
            
            best_bull_rr = 0.0
            best_bull_sl_mult = 0.0
            best_bull_tp_mult = 0.0
            best_bull_win_rate = 0.0
            
            setups_bull_idx = df_1m.index[df_1m['setup_bull']].tolist()
            
            forward_window = 60 # 60 candles = 1 hour forward check on 1m
            results_bull = []
            
            # Numpy conversion for 1000x speedup
            closes_arr = df_1m['close'].values
            highs_arr = df_1m['high'].values
            lows_arr = df_1m['low'].values
            atrs_arr = df_1m['atr_14'].values
            
            for idx in setups_bull_idx:
                if idx + forward_window >= len(closes_arr): continue
                entry_price = closes_arr[idx]
                atr = atrs_arr[idx]
                
                future_highs = highs_arr[idx+1 : idx+forward_window+1]
                future_lows = lows_arr[idx+1 : idx+forward_window+1]
                
                mfe = future_highs.max() - entry_price
                mae = entry_price - future_lows.min()
                
                results_bull.append({
                    'entry': entry_price,
                    'atr': atr,
                    'mfe': mfe,
                    'mae': mae
                })
                
            if len(results_bull) > 5:
                for sl_m in sl_multipliers:
                    for tp_m in tp_multipliers:
                        wins = 0
                        losses = 0
                        neutral = 0
                        total_profit = 0.0
                        total_loss = 0.0
                        for r in results_bull:
                            sl_dist = sl_m * r['atr']
                            tp_dist = tp_m * r['atr']
                            if r['mae'] > sl_dist:
                                losses += 1
                            elif r['mfe'] > tp_dist:
                                wins += 1
                            else:
                                neutral += 1 # Neutral exit (did not hit SL or TP in forward window)
                                
                        win_rate = wins / len(results_bull) * 100 if len(results_bull) > 0 else 0
                        loss_rate = losses / len(results_bull) if len(results_bull) > 0 else 0
                        
                        # Expectancy in R-multiples: (Win% * Reward) - (Loss% * 1R)
                        rr_ratio = tp_m / sl_m
                        expectancy_r = (wins / len(results_bull)) * rr_ratio - loss_rate * 1.0
                        
                        if expectancy_r > best_bull_rr:
                            best_bull_rr = expectancy_r
                            best_bull_sl_mult = sl_m
                            best_bull_tp_mult = tp_m
                            best_bull_win_rate = win_rate

            score_bull = 50.0
            if best_bull_win_rate > 0:
                score_bull = (best_bull_win_rate * 0.7) + (best_bull_rr * 10)

            # ZERO-HOPIUM VERBOSE LOGGING
            print(f"[BACKTESTER] {sym} | Opt SL: {best_bull_sl_mult}x | Opt TP: {best_bull_tp_mult}x | WR: {best_bull_win_rate:.1f}% | Max R:R: {best_bull_rr:.2f}")

            coin_profiles[sym] = {
                "confidence_bull": min(round(score_bull, 1), 100.0),
                "confidence_bear": 50.0,
                "confidence": min(round(score_bull, 1), 100.0),
                "optimal_sl_atr": best_bull_sl_mult,
                "optimal_tp_atr": best_bull_tp_mult,
                "best_win_rate": round(best_bull_win_rate, 1),
                "max_rr": round(best_bull_rr, 4)
            }
            
        except Exception as e:
            print(f"Error processing {file_1m}: {e}")
            
    return coin_profiles

if __name__ == "__main__":
    profiles = run_empirical_backtest_mtf()
    print(json.dumps(profiles, indent=2))
