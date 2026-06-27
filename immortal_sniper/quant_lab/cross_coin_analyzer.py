import os
import glob
import json
import pandas as pd
import numpy as np
from datetime import datetime

DATA_LAKE_DIR = os.path.join(os.path.dirname(__file__), "data_lake")
CROSS_COIN_OUTPUT = os.path.join(os.path.dirname(__file__), "..", "data", "cross_coin_forensics.json")

# Blacklist Major/Mid-Cap untuk murni mendeteksi manipulasi bandar Shitcoin
EXCLUDED_SYMBOLS = {
    'BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT', 'XRPUSDT', 'ADAUSDT', 'TRXUSDT', 'LINKUSDT', 
    'DOTUSDT', 'MATICUSDT', 'LTCUSDT', 'BCHUSDT', 'AVAXUSDT', 'XLMUSDT', 'UNIUSDT', 'ATOMUSDT', 
    'XMRUSDT', 'ETCUSDT', 'FILUSDT', 'TONUSDT', 'NEARUSDT', 'ICPUSDT', 'APTUSDT', 'ARUSDT', 
    'INJUSDT', 'RNDRUSDT', 'OPUSDT', 'ARBUSDT', 'DOGEUSDT', '1000SHIBUSDT'
}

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

def compute_indicators(df):
    if len(df) < 50: return df
    
    # EMAs
    fibs = [8, 13, 21, 34, 55, 89, 144]
    for fib in fibs:
        df[f'ema_{fib}'] = df['close'].ewm(span=fib, adjust=False).mean()
        
    # SRSI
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
    
    # ATR (simple proxy)
    df['tr'] = np.maximum(df['high'] - df['low'], 
               np.maximum(abs(df['high'] - df['close'].shift(1)), 
                          abs(df['low'] - df['close'].shift(1))))
    df['atr_14'] = df['tr'].rolling(14).mean()
    
    # Volume SMA
    df['vol_sma_20'] = df['volume'].rolling(20).mean()
    
    return df

def analyze_cross_coin():
    files = glob.glob(os.path.join(DATA_LAKE_DIR, "*_1m.parquet"))
    results = {}
    
    for f in files:
        sym = os.path.basename(f).split('_')[0]
        
        # Filter koin major
        base_sym = sym.upper().replace('USDT', '')
        # Handle 1000PEPE -> PEPE dsb
        if base_sym.startswith('1000'):
            base_sym = base_sym[4:]
            
        if sym in EXCLUDED_SYMBOLS:
            continue
            
        try:
            df = pd.read_parquet(f)
            if len(df) < 1000: continue
            
            # Resample to 1H for macro phases
            df['datetime'] = pd.to_datetime(df['ts'], unit='ms')
            df.set_index('datetime', inplace=True)
            resampled = df.resample('1h').agg({
                'ts': 'first',
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum'
            }).dropna()
            
            if len(resampled) < 50: continue
            
            resampled = compute_indicators(resampled)
            latest = resampled.iloc[-1]
            prev = resampled.iloc[-2]
            
            # Phase Detection Logic (Whale Playbook)
            price = latest['close']
            ema89 = latest.get('ema_89', price)
            srsi = latest.get('srsi_k', 50)
            vol_ratio = latest['volume'] / latest.get('vol_sma_20', 1) if latest.get('vol_sma_20', 1) > 0 else 1
            
            # Default state
            phase = "UNKNOWN"
            phase_num = 0
            score = 0
            
            # Phase 1: Stealth Accumulation (Boring chart, low vol, below EMA)
            if price < ema89 and vol_ratio < 1.0 and srsi < 40:
                phase = "1 - STEALTH ACCUMULATION"
                phase_num = 1
                score = 80
            
            # Phase 2: Stop Hunt / Bear Trap (Sudden drop, huge volume, OS)
            elif price < ema89 and vol_ratio > 3.0 and latest['close'] > latest['open'] and srsi < 20:
                phase = "2 - BEAR TRAP / STOP HUNT"
                phase_num = 2
                score = 95
            
            # Phase 3: Walking the Wall Up (Price climbing, above EMA 8 but below 89)
            elif latest.get('ema_8', price) < price < ema89 and vol_ratio > 1.0:
                phase = "3 - WALKING THE WALL UP"
                phase_num = 3
                score = 70
                
            # Phase 5: Staircase Pump (Price > EMA89, strong momentum)
            elif price > ema89 and srsi > 60 and vol_ratio > 1.5:
                phase = "5 - STAIRCASE PUMP"
                phase_num = 5
                score = 90
                
            # Phase 6: Retail FOMO Distribution (Extreme Overbought, Huge Vol, Upper Wick)
            elif price > ema89 and srsi > 90 and vol_ratio > 3.0 and (latest['high'] - latest['close']) > (latest['close'] - latest['low']):
                phase = "6 - FOMO DISTRIBUTION"
                phase_num = 6
                score = 100
            else:
                if price > ema89:
                    phase = "4 - CONSOLIDATION / SHORT TRAP"
                    phase_num = 4
                    score = 60
                else:
                    phase = "1 - ACCUMULATION (SLOW BLEED)"
                    phase_num = 1
                    score = 40
            
            # UMR Setup Check (Bi-directional)
            umr_long = price < ema89 and srsi <= 20
            umr_short = price > ema89 and srsi >= 80
            umr_active = bool(umr_long or umr_short)
            
            if umr_long:
                umr_direction = "LONG_REVERSION"
            elif umr_short:
                umr_direction = "SHORT_REVERSION"
            else:
                umr_direction = "NONE"
            
            results[sym] = {
                "phase": phase,
                "phase_num": phase_num,
                "score": score,
                "price": float(price),
                "distance_to_ema89_pct": float((price - ema89) / ema89 * 100) if ema89 > 0 else 0,
                "srsi": float(srsi),
                "vol_ratio": float(vol_ratio),
                "umr_active": umr_active,
                "umr_direction": umr_direction,
                "last_update": datetime.now().isoformat()
            }
            
        except Exception as e:
            print(f"Error analyzing {sym}: {e}")
            
    # Augment with Binance Real-time Data
    try:
        import requests
        ticker_res = requests.get('https://fapi.binance.com/fapi/v1/ticker/24hr', timeout=10).json()
        ticker_map = {t['symbol']: t for t in ticker_res if 'symbol' in t}
        
        funding_res = requests.get('https://fapi.binance.com/fapi/v1/premiumIndex', timeout=10).json()
        funding_map = {f['symbol']: f for f in funding_res if 'symbol' in f}
        
        for sym, data in results.items():
            if sym in ticker_map:
                data['vol_24h'] = float(ticker_map[sym].get('quoteVolume', 0))
                data['price_change_24h'] = float(ticker_map[sym].get('priceChangePercent', 0))
            else:
                data['vol_24h'] = 0.0
                data['price_change_24h'] = 0.0
                
            if sym in funding_map:
                data['funding_rate'] = float(funding_map[sym].get('lastFundingRate', 0))
            else:
                data['funding_rate'] = 0.0
    except Exception as e:
        print(f"Failed to fetch real-time Binance data: {e}")
        for sym, data in results.items():
            data['vol_24h'] = data.get('vol_24h', 0.0)
            data['price_change_24h'] = data.get('price_change_24h', 0.0)
            data['funding_rate'] = data.get('funding_rate', 0.0)
            
    # Save to JSON
    os.makedirs(os.path.dirname(CROSS_COIN_OUTPUT), exist_ok=True)
    with open(CROSS_COIN_OUTPUT, 'w') as f:
        json.dump(results, f, indent=2)
        
    print(f"Cross-Coin Forensics generated for {len(results)} symbols.")
    return results

if __name__ == "__main__":
    analyze_cross_coin()
