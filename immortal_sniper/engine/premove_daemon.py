"""
premove_daemon.py - 24/7 Autonomous Telegram AI Veto Gate
Runs scan_premove() on the 15m candle close, passes candidates (score >= 100) to Gemini, 
and dispatches Telegram alerts.
"""
import time
import threading
from datetime import datetime
from engine.premove_scanner import scan_premove
from engine.telegram_bot import bot as tg_bot
from engine.narrative import gemini_analysis
import requests
from engine.indicators import atr

def _get_atr(symbol, tf):
    try:
        url = f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval={tf}&limit=15"
        res = requests.get(url, timeout=3).json()
        if isinstance(res, list) and len(res) >= 14:
            atr_val = atr(res, 14)
            last_close = float(res[-1][4])
            if last_close > 0:
                return (atr_val / last_close) * 100
    except:
        pass
    return 0.0

_DAEMON_ACTIVE = False
_DAEMON_THREAD = None
_COOLDOWN_MAP = {}  # {symbol: last_alert_timestamp}

def _run_daemon():
    print("[PREMOVE-DAEMON] Autonomous AI Veto Gate Started (15m Interval)")
    
    # Track the last scanned candle minute to prevent double scanning
    last_scanned_min = -1
    
    while _DAEMON_ACTIVE:
        try:
            now = datetime.now()
            minute = now.minute
            
            # Target exact candle close: 00, 15, 30, 45 
            if minute in [0, 15, 30, 45] and minute != last_scanned_min:
                last_scanned_min = minute
                print(f"[PREMOVE-DAEMON] Waiting 3 seconds for exchange candle close...")
                time.sleep(3)
                print(f"[PREMOVE-DAEMON] Triggering Scan at {datetime.now().strftime('%H:%M:%S')}")
                
                # Scan all categories (Fast Memory Scan)
                all_candidates = []
                for mode in ['normal', 'mid', 'shit']:
                    all_candidates.extend(scan_premove(timeframe='15m', mode=mode, ignore_cache=True))
                
                # Filter high confidence candidates (Score >= 100)
                targets = [c for c in all_candidates if c.get('score', 0) >= 100]
                
                if targets:
                    print(f"[PREMOVE-DAEMON] Found {len(targets)} candidates with score >= 100. Dispatching Telegram alerts...")
                    
                    for target in targets:
                        sym = target['symbol']
                        funding = float(target.get('funding', 0))
                        vol_24h = float(target.get('vol_24h', 0))
                        
                        # Hard Filter: Volume minimum mutlak $10M
                        if vol_24h < 10_000_000:
                            print(f"[PREMOVE-DAEMON] Skipping {sym} (Vol < $10M)")
                            continue

                        # Soft Filter: Jika volume antara $10M - $50M, hanya munculkan jika funding fee negatif
                        if vol_24h < 50_000_000 and funding >= 0:
                            print(f"[PREMOVE-DAEMON] Skipping {sym} (Vol < $50M & Funding Positif)")
                            continue
                            
                        # Cooldown Check (2 hours)
                        now_ts = time.time()
                        if now_ts - _COOLDOWN_MAP.get(sym, 0) < 7200:
                            print(f"[PREMOVE-DAEMON] Skipping {sym} (2-Hour Cooldown active)")
                            continue
                        _COOLDOWN_MAP[sym] = now_ts

                        score = target.get('score', 0)
                        price = target.get('price', 0)
                        signals = target.get('signals', [])
                        direction = target.get('direction', 'N/A')
                        conf = target.get('dir_confidence', 0)
                        
                        msg = f"🔥 <b>PREMOVE ALERT (TECH SCORE: {score}%)</b> 🔥\n"
                        msg += f"<b>Symbol:</b> #{sym}\n"
                        msg += f"<b>Price:</b> {price}\n"
                        msg += f"<b>Density:</b> {target.get('density', 0):.2f}\n"
                        msg += f"<b>Category:</b> {target.get('asset_class', 'N/A')}\n"
                        
                        vol_str = f"${vol_24h/1e6:.1f}M" if vol_24h >= 1e6 else f"${vol_24h:,.0f}"
                        chg_1h = target.get('price_chg_1h', 0)
                        
                        atr_1m = _get_atr(sym, '1m')
                        atr_3m = _get_atr(sym, '3m')
                        atr_5m = _get_atr(sym, '5m')
                        atr_15m = _get_atr(sym, '15m')
                        atr_1h = _get_atr(sym, '1h')
                        
                        msg += f"<b>Funding:</b> {funding:.4f}%\n"
                        msg += f"<b>Vol 24H:</b> {vol_str}\n"
                        msg += f"<b>Chg 1H:</b> {chg_1h:+.2f}%\n"
                        msg += f"<b>ATR:</b> 1m({atr_1m:.2f}%) 3m({atr_3m:.2f}%) 5m({atr_5m:.2f}%) 15m({atr_15m:.2f}%) 1h({atr_1h:.2f}%)\n\n"
                        
                        msg += f"<b>Trend:</b> {direction}\n"
                        msg += f"<b>Confidence:</b> {conf}%\n\n"
                        
                        msg += f"<b>Signals:</b>\n"
                        for s in signals:
                            msg += f"• {s}\n"
                        
                        # Push to Telegram API
                        success = tg_bot.send_message(msg)
                        if success:
                            print(f"[PREMOVE-DAEMON] Telegram Alert sent for {sym}")
                        else:
                            print(f"[PREMOVE-DAEMON] Failed to send Telegram Alert for {sym}")
                            
                        # Respect Telegram rate limits
                        time.sleep(1.5)
                else:
                    print("[PREMOVE-DAEMON] No high-score candidates this cycle.")
                    
        except Exception as e:
            print(f"[PREMOVE-DAEMON] Error: {e}")
            
        time.sleep(10) # Check every 10 seconds

def start_daemon():
    global _DAEMON_ACTIVE, _DAEMON_THREAD
    if _DAEMON_ACTIVE: return
    _DAEMON_ACTIVE = True
    _DAEMON_THREAD = threading.Thread(target=_run_daemon, daemon=True)
    _DAEMON_THREAD.start()

def stop_daemon():
    global _DAEMON_ACTIVE
    _DAEMON_ACTIVE = False

if __name__ == "__main__":
    # Test execution
    start_daemon()
    while True: time.sleep(1)
