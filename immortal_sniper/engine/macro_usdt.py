import threading
import time
import requests
import json
import os

USDT_DOMINANCE_DATA = {"value": 0.0, "slope": 0.0, "trend": "STABLE"}
_macro_lock = threading.Lock()
MACRO_CACHE_FILE = os.path.join("data", "macro_usdt_cache.json")

def _load_history():
    if os.path.exists(MACRO_CACHE_FILE):
        try:
            with open(MACRO_CACHE_FILE, "r") as f:
                data = json.load(f)
                now = time.time()
                # Keep only data from the last 70 minutes
                return [x for x in data if now - x["ts"] < 4200]
        except:
            pass
    return []

def _save_history(history):
    os.makedirs(os.path.dirname(MACRO_CACHE_FILE), exist_ok=True)
    try:
        with open(MACRO_CACHE_FILE, "w") as f:
            json.dump(history, f)
    except Exception as e:
        print(f"[MACRO] Error saving history: {e}")

def get_usdt_dominance():
    with _macro_lock:
        return USDT_DOMINANCE_DATA.copy()

def _calc_trend(history):
    if len(history) < 2:
        return 0.0, "STABLE"
    
    current = history[-1]
    oldest = history[0]
    delta_val = current["value"] - oldest["value"]
    delta_t = current["ts"] - oldest["ts"]
    
    if delta_t < 60: # Less than 1 minute gap is too noisy
        return 0.0, "STABLE"
        
    # Extrapolate to 1-hour slope (Z-Score approximation for hourly rate)
    hourly_slope = delta_val / (delta_t / 3600.0)
    
    # We require a minimum absolute change OR a strong extrapolated hourly slope
    # If the time window is very small, we enforce a higher threshold to avoid noise
    if delta_t < 1800: # Under 30 minutes
        trend = "UP" if (delta_val > 0.04 or hourly_slope > 0.12) else "DOWN" if (delta_val < -0.04 or hourly_slope < -0.12) else "STABLE"
    else:
        trend = "UP" if hourly_slope > 0.05 else "DOWN" if hourly_slope < -0.05 else "STABLE"
        
    return hourly_slope, trend

def usdt_dominance_warmer():
    """Background thread specifically for CoinGecko USDT.D with Persistent State & Z-Score Rate"""
    history = _load_history()
    
    # Wait pattern for HTTP 429
    backoff = 300
    
    while True:
        try:
            # 1. Fetch exact USDT.D from TradingView API to match trader expectations
            payload = {
                "symbols": {"tickers": ["CRYPTOCAP:USDT.D"]},
                "columns": ["close"]
            }
            resp = requests.post(
                "https://scanner.tradingview.com/global/scan", 
                json=payload, 
                timeout=10,
                headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
            )
            
            if resp.status_code == 429:
                print("[MACRO] TradingView Rate Limited. Backing off.")
                backoff = min(backoff * 1.5, 900)
            elif resp.status_code == 200:
                backoff = 300 # Reset
                data = resp.json()
                tv_data = data.get("data", [])
                
                if tv_data and len(tv_data) > 0:
                    usdt_d = float(tv_data[0].get("d", [0])[0])
                    
                    if usdt_d > 0:
                        now = time.time()
                        history.append({"ts": now, "value": usdt_d})
                        
                        # Prune > 70 mins old
                        history = [x for x in history if now - x["ts"] < 4200]
                        _save_history(history)
                        
                        slope, trend = _calc_trend(history)
                        
                        with _macro_lock:
                            USDT_DOMINANCE_DATA["value"] = usdt_d
                            USDT_DOMINANCE_DATA["slope"] = slope
                            USDT_DOMINANCE_DATA["trend"] = trend
                        print(f"[MACRO] USDT.D updated (TV): {usdt_d:.2f}% | Trend: {trend} (Hourly Slope: {slope:.3f})")
        except Exception as e:
            print(f"[MACRO] Error fetching USDT.D: {e}")
            
        time.sleep(backoff)

def start_usdt_warmer():
    t = threading.Thread(target=usdt_dominance_warmer, daemon=True, name="usdt-warmer")
    t.start()
