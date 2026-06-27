"""
immortal_sniper.py — Multi-Coin Sniper Dashboard Backend
==========================================================
Port: 5001 (terpisah dari alligator-bot)
Supported symbols: 1000PEPEUSDT, SOLUSDT, XRPUSDT, BTCUSDT, ETHUSDT, 1000FLOKIUSDT

Data flow:
  All-time history  → /data/*.json (local)
  Real-time price   → Binance Futures REST (with 15s cache)
  Indicators        → engine/indicators.py
  S/R Zones         → engine/sr_zones.py
  Forensics         → engine/forensics.py
  BTC Macro         → engine/btc_macro.py
  Narrative         → engine/narrative.py

Endpoints:
  GET /                   → sniper.html (dashboard)
  GET /api/sniper?symbol= → full forensic payload
  GET /api/btc_macro      → BTC macro snapshot
  GET /api/sr_zones?sym=  → S/R zones only
  POST /api/gemini        → On-demand Gemini AI analysis
  GET /health             → health check
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))
try:
    import config as _cfg
    _GEMINI_KEY_DEFAULT = _cfg.GEMINI_API_KEY
    _GEMINI_MODEL       = _cfg.GEMINI_MODEL
except Exception:
    _GEMINI_KEY_DEFAULT = ""
    _GEMINI_MODEL       = "gemini-3-flash-preview"
import json
import time
import threading
import urllib.request
from datetime import datetime, timezone, timedelta

# ── Path setup ───────────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(__file__))

try:
    from flask import Flask, jsonify, request, render_template, Response, stream_with_context
except ImportError:
    print("[ERROR] Flask not installed. Run: pip3 install flask")
    sys.exit(1)

import requests

from engine.indicators import (
    ema_ribbon, stoch_rsi, stoch_rsi_signal, macd as calc_macd,
    rsi_latest, atr, volume_analysis, mtf_summary, ribbon_alignment
)
from engine.sr_zones   import compute_sr_zones, load_history, save_klines_to_sqlite
from engine.forensics  import (
    orderbook_forensics, taker_flow_forensics, whale_forensics,
    oi_forensics, funding_forensics, ls_ratio_forensics,
    detect_fake_move, dump_alert, weekend_check, fetch as ff,
    detect_selling_climax, squeeze_forensics, detect_wyckoff_phase
)
from engine.telegram_bot import bot as tele_bot
from engine.btc_macro  import btc_macro_analysis
from engine.narrative  import (
    compute_confluence_score, build_narrative, gemini_analysis
)
from engine.omni_engine import get_omni_api_data, get_historical_frvp, calculate_value_area, get_dna_baseline
from engine.premove_scanner import scan_premove, _premove_hit
from engine.premove_daemon import start_daemon as start_premove_daemon

# ── Config ───────────────────────────────────────────────────────────────────
PORT         = 5002
HOST         = "0.0.0.0"
CACHE_TTL    = 1
WARM_INTERVAL  = 60         # 60s — Longgarin biar CPU adem
IDLE_INTERVAL  = 3600       # 1h  — Idle mode (dashboard tidak dibuka)
ACTIVE_WINDOW  = 300        # 5m  — Inactivity threshold sebelum masuk idle
_last_api_hit  = 0.0        # Timestamp request API terakhir dari dashboard
DATA_DIR     = os.path.join(os.path.dirname(__file__), "..", "data")
PRE_ANALYSIS_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "preanalysis")
PRE_ANALYSIS_TTL = 3600   # 1 jam — S/R zones harus adaptif terhadap pergerakan pasar crypto
LOGS_DIR         = os.path.join(os.path.dirname(__file__), "..", "data", "logs")

os.makedirs(PRE_ANALYSIS_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)


SUPPORTED_SYMBOLS = {}

def init_watchlist():
    global SUPPORTED_SYMBOLS
    from engine.sr_zones import _CACHE_DB_PATH
    import sqlite3
    try:
        con = sqlite3.connect(_CACHE_DB_PATH, timeout=5, check_same_thread=False)
        con.execute("""
            CREATE TABLE IF NOT EXISTS sniper_watchlist (
                symbol TEXT PRIMARY KEY,
                decimals INTEGER,
                label TEXT,
                active INTEGER DEFAULT 1
            )
        """)
        cur = con.cursor()
        cur.execute("SELECT symbol, decimals, label FROM sniper_watchlist WHERE active = 1")
        rows = cur.fetchall()
            
        con.close()
        
        SUPPORTED_SYMBOLS.clear()
        for row in rows:
            SUPPORTED_SYMBOLS[row[0]] = {"decimals": row[1], "label": row[2]}
        print(f"[WATCHLIST] Loaded {len(SUPPORTED_SYMBOLS)} active symbols from SQLite")
    except Exception as e:
        print(f"[WATCHLIST] Init error: {e}")

def add_coin_to_watchlist(symbol: str, label: str, decimals: int):
    global SUPPORTED_SYMBOLS
    from engine.sr_zones import _CACHE_DB_PATH
    import sqlite3
    try:
        con = sqlite3.connect(_CACHE_DB_PATH, timeout=5, check_same_thread=False)
        con.execute("INSERT OR REPLACE INTO sniper_watchlist (symbol, decimals, label, active) VALUES (?, ?, ?, 1)", (symbol, decimals, label))
        con.commit()
        con.close()
        SUPPORTED_SYMBOLS[symbol] = {"decimals": decimals, "label": label}
        print(f"[WATCHLIST] Added {symbol}")
    except Exception as e:
        print(f"[WATCHLIST] Error adding {symbol}: {e}")

def remove_coin_from_watchlist(symbol: str):
    global SUPPORTED_SYMBOLS
    from engine.sr_zones import _CACHE_DB_PATH
    import sqlite3
    try:
        con = sqlite3.connect(_CACHE_DB_PATH, timeout=5, check_same_thread=False)
        con.execute("UPDATE sniper_watchlist SET active = 0 WHERE symbol = ?", (symbol,))
        con.commit()
        con.close()
        if symbol in SUPPORTED_SYMBOLS:
            del SUPPORTED_SYMBOLS[symbol]
        print(f"[WATCHLIST] Removed {symbol}")
    except Exception as e:
        print(f"[WATCHLIST] Error removing {symbol}: {e}")
# Real All-Time Highs (verified from Binance Futures monthly klines, Apr 2026)
# Used to compute accurate drawdown — critical for coins with limited SQLite history
KNOWN_ATH = {
    "1000PEPEUSDT":  0.0283795,  # Dec 2024
    "SOLUSDT":       295.83,     # Jan 2025
    "XRPUSDT":       3.6646,     # Jul 2025 (futures high)
    "BTCUSDT":       126208.5,   # Jan 2025 (ATH Binance Futures — confirmed)
    "ETHUSDT":       4868.0,     # Nov 2021 (ATH Binance Futures — confirmed)
    "1000FLOKIUSDT": 0.32834,   # Jun 2024 (ATH Binance Futures — confirmed)
}
DEFAULT_SYMBOL = "1000PEPEUSDT"
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", _GEMINI_KEY_DEFAULT)
GEMINI_MODEL   = os.environ.get("GEMINI_MODEL",   _GEMINI_MODEL)

BASE = "https://fapi.binance.com"

# ── App ───────────────────────────────────────────────────────────────────────
app = Flask(__name__, template_folder="templates")

# ── Cache ─────────────────────────────────────────────────────────────────────
_payload_cache: dict = {}
_cache_lock = threading.Lock()

def get_cached(key: str, ignore_ttl: bool = False):
    with _cache_lock:
        if key in _payload_cache:
            cache_tuple = _payload_cache[key]
            data = cache_tuple[0]
            ts = cache_tuple[1]
            ttl = cache_tuple[2] if len(cache_tuple) > 2 else CACHE_TTL
            
            if ignore_ttl or (time.time() - ts < ttl):
                return data
    return None

def set_cached(key: str, data, ttl: int = None):
    with _cache_lock:
        _payload_cache[key] = (data, time.time(), ttl if ttl is not None else CACHE_TTL)


# ── Alert State Tracking (edge-triggered, bukan time-based) ───────────────
# Bot hanya kirim alert saat kondisi TRANSISI: inactive → active.
# Jika kondisi tetap aktif (stay elevated), bot diam — tidak ada info baru.
# Jika kondisi pulih lalu trigger lagi, alert baru terkirim (genuine new event).
#
# State per key: True = kondisi SEDANG aktif (sudah dikirim alertnya)
#                False/missing = kondisi tidak aktif
ALERT_COOLDOWN_SECS = 300   # 5 menit grace period minimum antar alert (anti-oscillation)
_alert_state: dict = {}     # key → {"active": bool, "last_sent": float}
_alert_lock = threading.Lock()

def _should_fire_alert(alert_key: str, condition_active: bool, ttl: int = None, cooldown: int = ALERT_COOLDOWN_SECS) -> bool:
    """
    Edge-triggered alert logic with optional periodic re-fire (TTL):
    - Kirim alert jika: kondisi baru aktif DAN sebelumnya tidak aktif
    - Jika ttl diberikan: kirim ulang jika kondisi masih aktif tapi sudah lewat durasi ttl
    - Grace period cooldown: mencegah fluktuasi cepat
    """
    with _alert_lock:
        state = _alert_state.get(alert_key, {"active": False, "last_sent": 0})
        was_active = state["active"]
        last_sent  = state["last_sent"]
        now = time.time()
        
        if condition_active:
            # 1. Edge trigger: Inactive -> Active
            is_edge = not was_active and (now - last_sent) >= cooldown
            
            # 2. Periodic trigger: Masih Active tapi sudah lewat TTL
            is_periodic = was_active and ttl is not None and (now - last_sent) >= ttl
            
            if is_edge or is_periodic:
                _alert_state[alert_key] = {"active": True, "last_sent": now}
                return True
            else:
                # Update state tapi jangan kirim (sudah tahu, kondisi sama)
                _alert_state[alert_key] = {"active": True, "last_sent": last_sent}
                return False
        else:
            # Kondisi tidak aktif: reset state active ke False tapi simpan last_sent
            _alert_state[alert_key] = {"active": False, "last_sent": last_sent}
            return False

def _pre_arm_cooldowns():
    """
    Saat startup/restart, set semua state ke inactive.
    Ini berarti alert baru akan terkirim setelah restart
    HANYA jika kondisi memang aktif — tapi cuma sekali.
    """
    with _alert_lock:
        _alert_state.clear()
    print("[ALERT] State tracker reset — edge-triggered mode aktif.")


# ── Pre-Analysis Cache (S/R zones via all-time history — computed ONCE/day) ──────
_PA_LOCK = threading.Lock()

def _pa_path(symbol: str) -> str:
    return os.path.join(PRE_ANALYSIS_DIR, f"preanalysis_{symbol}.json")

def load_pre_analysis(symbol: str, current_price: float = 0) -> dict | None:
    """Load pre-analysis from JSON if exists, not older than TTL, and price hasn't deviated > 2%."""
    path = _pa_path(symbol)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r") as f:
            data = json.load(f)
        
        # 1. Check age
        age = time.time() - data.get("computed_at", 0)
        if age >= PRE_ANALYSIS_TTL:
            print(f"[PRE] {symbol} cache expired ({age/3600:.1f}h old)")
            return None
            
        # 2. Check price deviation (if price moves > 2%, S/R priorities might shift)
        if current_price > 0:
            base_price = data.get("current_price", 0)
            if base_price > 0:
                deviation = abs(current_price - base_price) / base_price
                if deviation > 0.02: # 2% deviation trigger
                    print(f"[PRE] {symbol} price shifted {deviation*100:.1f}% — forcing re-computation")
                    return None

        return data
    except Exception as e:
        print(f"[PRE] Load error {symbol}: {e}")
        return None

def _telegram_handler(command: str, args: list, chat_id: int = 0) -> str | None:
    """Handler for telegram commands dispatch."""
    command = command.lower()
    symbol = (args[0] if args else DEFAULT_SYMBOL).upper()
    if not symbol.endswith("USDT"):
        symbol += "USDT"

    if command == "/menu":
        markup = {
            "inline_keyboard": [
                [
                    {"text": "🎯 HUNT (Default)", "callback_data": "/hunt"},
                    {"text": "🎯 HUNT (Toxic Only)", "callback_data": "/hunt fund=toxic"}
                ],
                [
                    {"text": "👑 MACRO STATUS", "callback_data": "/macro"},
                    {"text": "🔮 PRE-MOVE RADAR", "callback_data": "/premove"}
                ],
                [
                    {"text": "⚡ SNIPER (BTC)", "callback_data": "/sniper BTCUSDT"},
                    {"text": "⚡ SNIPER (ETH)", "callback_data": "/sniper ETHUSDT"}
                ]
            ]
        }
        tele_bot.send_message("🛠 <b>OMNI TERMINAL MENU</b>\nPilih command dari list di bawah:", reply_markup=markup)
        return ""

    if command == "/premove":
        tf = args[0] if args else '1h'
        if tf not in ['15m', '1h', '4h']:
            return "❌ Timeframe tidak didukung. Gunakan: 15m, 1h, atau 4h."
            
        tele_bot.send_message(f"🔮 <b>PRE-MOVE HUNTER</b>\nScanning top 60 coins ({tf})...")
        results = scan_premove(tf)
        if not results:
            return "❌ Gagal melakukan scan atau tidak ada koin yang ditemukan."
            
        # Top 5 gems only to avoid message length limits
        top_gems = results[:5]
        msg = f"🔮 <b>PRE-MOVE TOP GEMS ({tf})</b>\n\n"
        for i, gem in enumerate(top_gems, 1):
            sym = gem['symbol']
            score = gem['score']
            price = gem['price']
            direction = gem['direction']
            conf = gem['dir_confidence']
            status = gem['status']
            
            msg += f"{i}. <b>{sym}</b> (Score: {score})\n"
            msg += f"   Price: {price} | Conf: {conf}%\n"
            msg += f"   Status: {status}\n"
            msg += f"   Prediction: <b>{direction}</b>\n\n"
            
        return msg

    if command == "/hunt":
        tfs = ["15m", "1h", "4h", "1d"]
        fund_filters = ["TOXIC"]
        struct = "ANY"
        min_vol = 50
        srsi_min = 0
        srsi_max = 5
        
        for arg in args:
            arg_lower = arg.lower()
            if arg_lower.startswith("tf="):
                tfs = arg_lower.split("=")[1].split(",")
            elif arg_lower.startswith("fund="):
                mapping = {"toxic": "TOXIC", "neg": "NEGATIVE", "pos": "POSITIVE", "any": "ANY"}
                fund_filters = [mapping.get(f.strip(), "ANY") for f in arg_lower.split("=")[1].split(",")]
                fund_filters = [f for f in fund_filters if f != "ANY"]
            elif arg_lower.startswith("struct="):
                val = arg_lower.split("=")[1].strip()
                if val == "spring": struct = "SPRING"
                elif val == "trend" or val == "trending": struct = "TRENDING"
                else: struct = "ANY"
            elif arg_lower.startswith("vol="):
                try: min_vol = int(arg_lower.split("=")[1])
                except: pass
            elif arg_lower.startswith("srsi="):
                try: 
                    parts = arg_lower.split("=")[1].split("-")
                    if len(parts) == 2:
                        srsi_min = int(parts[0])
                        srsi_max = int(parts[1])
                except: pass

        tele_bot.send_message(f"🎯 <b>ON-DEMAND INDICATOR HUNTER</b>\nMemulai scan:\nTF: {','.join(tfs)}\nFund: {','.join(fund_filters) if fund_filters else 'ANY'}\nStruct: {struct}\nSRSI: {srsi_min}-{srsi_max}")
        
        conditions = []
        for tf in tfs:
            conditions.append({
                "timeframe": tf, "rsi_p": 13, "stoch_p": 13, "k_smooth": 3, "d_smooth": 8, 
                "srsi_k_min": srsi_min, "srsi_k_max": srsi_max, "macd_cross": "", "structure": struct
            })
            
        payload = {
            "min_vol_24h": min_vol,
            "funding_fees": fund_filters,
            "limit": 50,
            "conditions": conditions
        }
        try:
            import requests
            resp = requests.post("http://127.0.0.1:5002/api/hunt", json=payload, timeout=60)
            if resp.status_code == 200:
                data = resp.json()
                if data.get("success") and data.get("results"):
                    results = data["results"]
                    msg = f"🎯 <b>HUNT RESULTS ({len(results)} coins)</b>\n\n"
                    for r in results[:10]: # Top 10 max
                        fund = r.get("funding", 0) * 100
                        msg += f"<b>{r['symbol']}</b> (Fund: {fund:.4f}%)\n"
                        for m in r.get("matches", []):
                            mac = m['macd_cross'].replace('CROSS_', '') if m.get('macd_cross') else 'NO'
                            msg += f"  └ {m['tf']}: %K {m['srsi_k']:.1f} | MACD {mac}\n"
                        msg += "\n"
                    return msg
                else:
                    return "❌ Tidak ada koin yang memenuhi kriteria ekstrim (Confluence 4 TF + Toxic Squeeze) saat ini."
            else:
                return "❌ Engine Hunter sedang sibuk."
        except Exception as e:
            return f"❌ Hunter Error: {e}"

    if command == "/sniper":
        try:
            payload = get_cached(f"sniper_{symbol}", ignore_ttl=True)
            if not payload:
                # Cache kosong (baru restart) → build on-demand, jangan kasih error
                tele_bot.send_message(f"⏳ Sedang mengambil data <b>{symbol}</b>... tunggu sebentar.")
                payload = build_sniper_payload(symbol)
                if payload and "error" not in payload:
                    set_cached(f"sniper_{symbol}", payload)
                else:
                    return f"❌ Gagal ambil data {symbol}: {payload.get('error', 'unknown')}"
            
            label = SUPPORTED_SYMBOLS.get(symbol, {}).get("label", symbol)
            brief_data = payload.get("narrative", {}).get("brief", {})
            if isinstance(brief_data, dict):
                brief_text = (
                    f"<b>🧠 Why:</b> {brief_data.get('why', '-')}\n\n"
                    f"<b>🎯 Action:</b> {brief_data.get('action', '-')}\n\n"
                    f"<b>👀 Watch:</b> {brief_data.get('watch', '-')}"
                )
            else:
                brief_text = str(brief_data)

            sq = payload.get("squeeze", {})
            ez = payload.get("entry_zones", {}) or {}
            ex = payload.get("exit_targets", {}) or {}
            
            s1 = ez.get('S1', {}).get('price', 0) if isinstance(ez.get('S1'), dict) else 0
            s2 = ez.get('S2', {}).get('price', 0) if isinstance(ez.get('S2'), dict) else 0
            r1 = ex.get('T1', {}).get('price', 0) if isinstance(ex.get('T1'), dict) else (ex.get('R1', {}).get('price', 0) if isinstance(ex.get('R1'), dict) else 0)
            r2 = ex.get('T2', {}).get('price', 0) if isinstance(ex.get('T2'), dict) else (ex.get('R2', {}).get('price', 0) if isinstance(ex.get('R2'), dict) else 0)
            
            summary = (
                f"🎯 <b>{label} Sniper Update</b>\n\n"
                f"💰 Price: ${float(payload.get('price', 0)):.6g}\n"
                f"🎯 Entry S1: ${float(s1):.6g} | S2: ${float(s2):.6g}\n"
                f"🚀 Exit  T1: ${float(r1):.6g} | T2: ${float(r2):.6g}\n"
                f"🔥 Score: {payload.get('confluence',{}).get('score',0)}/10\n"
                f"⚠️ Squeeze: L: <b>{sq.get('long_tag','-')}</b> | S: <b>{sq.get('short_tag','-')}</b>\n"
                f"〰️ CVD Trend: {payload.get('taker',{}).get('trend','N/A')}\n\n"
                f"📑 <b>TACTICAL BRIEF:</b>\n{brief_text}"
            )
            return summary
        except Exception as e:
            import traceback
            err = traceback.format_exc()
            print(f"TELEGRAM SNIPER ERROR: {err}")
            return f"❌ System Error on /sniper: {e}"

    elif command in ["/sniperai", "/sniperAI"]:
        payload = get_cached(f"sniper_{symbol}", ignore_ttl=True)
        if not payload:
            # Call local functions directly (no need to import from self)
            payload = build_sniper_payload(symbol)
            if payload and "error" not in payload:
                set_cached(f"sniper_{symbol}", payload)
            else:
                return f"❌ Data belum tersedia & Gagal build: {payload.get('error', 'unknown') if payload else 'empty'}"
        from engine.narrative import gemini_analysis
        try:
            ai_resp = gemini_analysis(
                symbol=symbol,
                forensic_snapshot=payload
            )
            
            if isinstance(ai_resp, dict):
                text = ai_resp.get("analysis") or ai_resp.get("error", "Empty AI response")
            else:
                text = str(ai_resp)
                
            return f"🤖 <b>AI Analysis ({symbol})</b>\n\n{text}"
        except Exception as e:
            return f"❌ AI Error: {e}"

    elif command == "/lookback":
        # LOGS_DIR sudah tersedia di module scope — tidak perlu import dari config
        today = datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d")
        fname = f"sq_tracker_{symbol.replace('USDT', '')}_{today}.jsonl"
        fpath = os.path.join(LOGS_DIR, fname)
        
        if not os.path.exists(fpath):
            return f"📂 History {symbol} hari ini belum ada. Bot belum mendeteksi lonjakan anomali."
            
        try:
            with open(fpath, "r") as f:
                lines = f.read().splitlines()
                
            if not lines:
                return f"📂 History {symbol} hari ini kosong."
                
            # Get last 5 entries
            recent_lines = lines[-5:]
            
            summary = f"🕰️ <b>{symbol} Lookback (Today)</b>\nLast {len(recent_lines)} Squeeze Alerts:\n\n"
            for line in recent_lines:
                try:
                    data = json.loads(line)
                    t_str = data.get("time", "")
                    p_str = f"${data.get('price', 0):.4g}"
                    l_tag = data.get("squeeze_long_tag", "")
                    s_tag = data.get("squeeze_short_tag", "")
                    
                    alert_type = ""
                    if data.get("is_capitulation"):
                        alert_type = "🩸 CAPITULATION"
                    elif "SQUEEZE WARNING" in l_tag or "SQUEEZE WARNING" in s_tag:
                        alert_type = "⚠️ SQUEEZE"
                    else:
                        alert_type = "⚡ ALERT"
                        
                    msg = f"• <code>{t_str}</code>: {alert_type} @ {p_str}\n  L: {l_tag} | S: {s_tag}\n"
                    summary += msg
                except Exception:
                    continue
                    
            summary += "\n<i>Untuk melihat data visual, cek Dashboard web.</i>"
            return summary
            
        except Exception as e:
            return f"❌ Lookback Error: {e}"

    elif command == "/macro":
        mac = get_cached("btc_macro", ignore_ttl=True)
        if not mac:
            try:
                mac = btc_macro_analysis()
                set_cached("btc_macro", mac)
            except Exception as e:
                return f"❌ Macro data unavailable: {e}"
        return (
            f"👑 <b>BTC Macro Status</b>\n\n"
            f"Price: ${mac.get('price', 0):.2f}\n"
            f"Verdict: <b>{mac.get('macro_verdict', 'N/A')}</b>\n"
            f"Reason: {mac.get('macro_msg', 'N/A')}\n"
            f"ESS-233(1W): ${mac.get('ema233_1w', 0):.2f}"
        )

    elif command == "/start":
        return (
            "🎯 <b>Immortal Sniper Bot Aktif!</b>\n\n"
            "Gunakan command berikut:\n"
            "• <code>/sniper BTC</code> — Forensic Analysis\n"
            "• <code>/sniperai BTC</code> — AI Forensic Narrative\n"
            "• <code>/macro</code> — BTC Macro Status\n"
            "• <code>/lookback BTC</code> — Recent Anomalies\n\n"
            "<i>Note: Pastikan dashboard port 5002 sedang jalan.</i>"
        )

    # Only respond with error in private chats to avoid spamming groups
    if chat_id > 0:
        return f"❓ Command <code>{command}</code> tidak dikenal. Ketik /help untuk bantuan."
    return None

def _check_push_alerts(symbol, payload):
    """
    Edge-triggered alert: hanya kirim saat kondisi PERTAMA KALI aktif.
    Jika kondisi tetap elevated, bot diam. Jika reset lalu aktif lagi → alert baru.
    """
    label = SUPPORTED_SYMBOLS.get(symbol, {}).get("label", symbol)
    price = payload.get('price', 0)

    # 1. Selling Climax / Capitulation
    is_cap = payload.get("dump_alert", {}).get("level", "") == "CAPITULATION"
    if _should_fire_alert(f"alert_cap_{symbol}", is_cap, cooldown=3600):
        btc = payload.get("btc_macro", {})
        msg = (
            f"🟢 <b>CAPITULATION DETECTED!</b>\n\n"
            f"<b>{label}</b> @ ${price:.6g}\n"
            f"Massive drop + volume spike → potensi whale accumulation.\n\n"
            f"<i>Cek Dashboard segera untuk entry point!</i>"
        )
        tele_bot.send_message(msg)

    # 2. Long Squeeze Warning (longs terancam, harga bisa dump)
    sq = payload.get("squeeze", {})
    ls_ratio_val = payload.get("ls_ratio", {}).get("ratio", 1)
    is_long_sq = sq.get("long_score", 0) >= 75
    is_short_sq = sq.get("short_score", 0) >= 75

    # Reset short jika long aktif dan sebaliknya (mutual exclusive)
    if is_long_sq:
        _should_fire_alert(f"alert_sq_sh_{symbol}", False)  # reset short state
        if _should_fire_alert(f"alert_sq_lg_{symbol}", True, cooldown=3600):
            vol = payload.get('vol_24h_usdt', 0)
            vol_str = f"${vol/1e9:.2f}B" if vol >= 1e9 else f"${vol/1e6:.1f}M" if vol >= 1e6 else f"${vol:,.0f}"
            msg = (
                f"🔴 <b>LONG SQUEEZE WARNING!</b>\n\n"
                f"<b>{label}</b> @ ${price:.6g}\n"
                f"Volume 24h: {vol_str}\n"
                f"Long Score: {sq.get('long_score')}% — longs tertekan, dump risk tinggi.\n"
                f"L/S Ratio: {ls_ratio_val}\n\n"
                f"<i>Whales berpotensi flush long positions ke bawah.</i>"
            )
            tele_bot.send_message(msg)
    elif is_short_sq:
        _should_fire_alert(f"alert_sq_lg_{symbol}", False)  # reset long state
        if _should_fire_alert(f"alert_sq_sh_{symbol}", True, cooldown=3600):
            vol = payload.get('vol_24h_usdt', 0)
            vol_str = f"${vol/1e9:.2f}B" if vol >= 1e9 else f"${vol/1e6:.1f}M" if vol >= 1e6 else f"${vol:,.0f}"
            msg = (
                f"🔴 <b>SHORT SQUEEZE WARNING!</b>\n\n"
                f"<b>{label}</b> @ ${price:.6g}\n"
                f"Volume 24h: {vol_str}\n"
                f"Short Score: {sq.get('short_score')}% — shorts tertekan, pump risk tinggi.\n"
                f"L/S Ratio: {ls_ratio_val}\n\n"
                f"<i>Whales berpotensi squeeze short positions ke atas.</i>"
            )
            tele_bot.send_message(msg)
    else:
        # Kondisi normal → reset kedua state
        _should_fire_alert(f"alert_sq_lg_{symbol}", False)
        _should_fire_alert(f"alert_sq_sh_{symbol}", False)

    # 3. BTC Macro Shift (Hanya dieksekusi 1x saat iterasi BTCUSDT agar tidak reset/spam)
    if symbol == "BTCUSDT":
        btc = payload.get("btc_macro", {})
        is_red = btc.get("macro_verdict", "") == "RED_LIGHT"
        if _should_fire_alert("alert_btc_red", is_red, cooldown=3600):
            msg = (
                f"〽️ <b>BTC MACRO SHIFT — RED LIGHT</b>\n\n"
                f"BTC kehilangan support kritis. Altcoin berisiko tinggi.\n"
                f"BTC: ${btc.get('price', 0):.2f} | EMA-233(1W): ${btc.get('ema233_1w', 0):.2f}\n"
                f"<i>Hindari entry altcoin sampai BTC stabil kembali.</i>"
            )
            tele_bot.send_message(msg)

def save_pre_analysis(symbol: str, sr_data: dict):
    """Save computed S/R analysis to JSON on disk."""
    path = _pa_path(symbol)
    payload = {
        "symbol":        symbol,
        "computed_at":   time.time(),
        "current_price": sr_data.get("current_price", 0),
        "entry_zones":   sr_data.get("entry_zones", {}),
        "exit_targets":  sr_data.get("exit_targets", {}),
        "fibo":          sr_data.get("fibo", {}),
        "hvn":           sr_data.get("hvn", []),
        "swing_highs":   sr_data.get("swing_highs", []),
        "swing_lows":    sr_data.get("swing_lows", []),
        "ath":           sr_data.get("ath"),
        "atl":           sr_data.get("atl"),
        "drawdown_from_ath_pct": sr_data.get("drawdown_from_ath_pct"),
    }
    try:
        with _PA_LOCK:
            with open(path, "w") as f:
                json.dump(payload, f)
        print(f"[PRE] {symbol} pre-analysis saved ✅")
    except Exception as e:
        print(f"[PRE] Save error {symbol}: {e}")

def compute_and_cache_pre_analysis(symbol: str, price: float) -> dict:
    """
    Run heavy S/R computation via all-time history (SQLite LIMIT 500),
    save result to JSON. Returns the sr_data dict.
    """
    print(f"[PRE] Computing pre-analysis for {symbol}...")
    try:
        sr_data = compute_sr_zones(
            symbol, price,
            rest_klines_4h=merge_with_history(symbol, "4h", get_klines(symbol, "4h", 450)),
            rest_klines_1h=merge_with_history(symbol, "1h", get_klines(symbol, "1h", 450)),
            rest_klines_1d=merge_with_history(symbol, "1d", get_klines(symbol, "1d", 450)),
        )
        save_pre_analysis(symbol, sr_data)
        return sr_data
    except Exception as e:
        print(f"[PRE] Compute error {symbol}: {e}")
        return {}

def get_sr_data(symbol: str, price: float) -> dict:
    """
    Return pre-analysis (from JSON cache if fresh, else recompute).
    Real-time payload builder calls this instead of compute_sr_zones() directly.
    """
    data = load_pre_analysis(symbol, current_price=price)
    if data:
        return data
    # Not cached or expired or price shifted → compute now (blocking, heavy but necessary)
    return compute_and_cache_pre_analysis(symbol, price)



# ── REST fetch helper ─────────────────────────────────────────────────────────
def rest(url: str, ttl: int = 15) -> any:
    return ff(url, ttl=ttl)


# ── Background Cache Pre-Warmer + Small TF SQLite Sync ───────────────────────
# Small TF: simpan ke SQLite incremental — tidak butuh all-time history
# Cukup rolling window terbaru. Makin lama jalan, makin akurat.
_SMALL_TF = [
    ("1m",  150),   # ~2.5 jam — scalp context
    ("5m",  300),   # ~25 jam — short-term momentum
    ("15m", 500),   # ~5 hari — StochRSI/MACD context
]
def _log_forensics(symbol: str, payload: dict):
    """Merekam snapshot data forensics ke JSONL file (dirotasi harian)."""
    try:
        if "error" in payload:
            return
        today = datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d")
        fname = f"sq_tracker_{symbol.replace('USDT', '')}_{today}.jsonl"
        fpath = os.path.join(LOGS_DIR, fname)
        
        log_entry = {
            "ts": payload["timestamp"],
            "time": datetime.fromtimestamp(payload["timestamp"]/1000, tz=timezone(timedelta(hours=7))).strftime("%H:%M:%S"),
            "price": payload["price"],
            "squeeze_long": payload.get("squeeze", {}).get("long_score", 0),
            "squeeze_long_tag": payload.get("squeeze", {}).get("long_tag", "LOW"),
            "squeeze_short": payload.get("squeeze", {}).get("short_score", 0),
            "squeeze_short_tag": payload.get("squeeze", {}).get("short_tag", "LOW"),
            "ls_ratio": payload["ls_ratio"].get("ratio", 1),
            "funding_rate": payload["funding"].get("rate", 0),
            "taker_trend": payload["taker"].get("trend", "STABLE"),
            "oi_1h_chg": payload["oi"].get("chg_1h", 0),
            "confluence": payload.get("confluence", {}).get("score", 0)
        }
        with open(fpath, "a") as f:
            f.write(json.dumps(log_entry) + "\n")
    except Exception as e:
        print(f"[LOG] Failed to log {symbol}: {e}")

def _warm_one(symbol: str):
    """Refresh payload cache untuk satu symbol."""
    try:
        payload = build_sniper_payload(symbol)
        set_cached(f"sniper_{symbol}", payload)
        _log_forensics(symbol, payload)
        _check_push_alerts(symbol, payload)
        print(f"[WARM] {symbol} cached ✅")
    except Exception as e:
        print(f"[WARM] {symbol} error: {e}")

def _sync_small_tf(symbol: str):
    """Fetch 1m/5m/15m dari REST lalu simpan ke SQLite (incremental)."""
    for interval, limit in _SMALL_TF:
        try:
            url  = f"{BASE}/fapi/v1/klines?symbol={symbol}&interval={interval}&limit={limit}"
            data = rest(url, ttl=30)
            if data and isinstance(data, list):
                save_klines_to_sqlite(symbol, interval, data)
        except Exception as e:
            print(f"[SMALL_TF] {symbol} {interval}: {e}")
        time.sleep(1)  # jeda 1s per TF — hindari rate limit

def _background_warmer():
    """
    Thread loop setiap WARM_INTERVAL (30s):

    Cycle 0 (startup): Jalankan pre-analysis SEMUA koin dari all-time history.
                       Simpan hasilnya ke JSON di /data/preanalysis/.
                       Ini yang berat — hanya 1x per hari.

    Cycle 1+:          Warm payload cache (ambil REST 50 candle saja, baca
                       pre-analysis dari JSON yang sudah ada).
                       Sync 1m/5m/15m hanya untuk SATU koin per cycle (rotating)
                       supaya Binance API tidak dibombardir.
    """
    time.sleep(5)  # tunggu Flask start
    cycle = 0
    sym_list = list(SUPPORTED_SYMBOLS.keys())
    sym_index = 0  # rotating index untuk small-TF sync

    while True:
        if cycle == 0:
            # ── STARTUP: Pre-analysis semua koin (berat, 1x saja) ────────────────
            print("[WARMER] 🔍 Startup pre-analysis semua koin...")
            for sym in sym_list:
                try:
                    # Ambil harga sekarang untuk context
                    ticker = rest(f"{BASE}/fapi/v1/ticker/24hr?symbol={sym}", ttl=5)
                    price  = float(ticker["lastPrice"]) if ticker else 0
                    # Cek dulu apakah JSON cache masih fresh
                    existing = load_pre_analysis(sym)
                    if existing:
                        print(f"[PRE] {sym}: JSON cache masih fresh, skip recompute")
                    else:
                        compute_and_cache_pre_analysis(sym, price)
                    time.sleep(5)  # jeda antar koin saat startup
                except Exception as e:
                    print(f"[PRE] Startup error {sym}: {e}")

            # Setelah pre-analysis selesai, warm payload semua koin
            for sym in sym_list:
                _warm_one(sym)
                time.sleep(2)
        else:
            # ── REAL-TIME CYCLE: ringan, hanya update live data ──────────────────
            # 1. Warm payload satu per satu (gunakan pre-analysis JSON, cepat)
            for sym in sym_list:
                # Dapatkan harga terbaru untuk cek deviasi
                ticker = rest(f"{BASE}/fapi/v1/ticker/24hr?symbol={sym}", ttl=5)
                price  = float(ticker["lastPrice"]) if ticker else 0
                
                # Cek apakah butuh refresh SR (age atau price deviation)
                if not load_pre_analysis(sym, current_price=price):
                    compute_and_cache_pre_analysis(sym, price)
                
                _warm_one(sym)
                time.sleep(1)

            # 2. Sync small TF hanya untuk SATU koin (rotating, bukan semua sekaligus)
            sym_to_sync = sym_list[sym_index % len(sym_list)]
            _sync_small_tf(sym_to_sync)
            sym_index += 1

        cycle += 1
        # Smart interval: aktif jika ada request dashboard dalam ACTIVE_WINDOW detik terakhir
        idle = (time.time() - _last_api_hit) >= ACTIVE_WINDOW
        sleep_secs = IDLE_INTERVAL if idle else WARM_INTERVAL
        mode_label = "IDLE 💤" if idle else "ACTIVE 🔥"
        print(f"[WARMER] Cycle {cycle} done — {mode_label}, sleeping {sleep_secs}s")
        time.sleep(sleep_secs)


from engine.macro_usdt import start_usdt_warmer, get_usdt_dominance

def start_warmer():
    _pre_arm_cooldowns()  # ← cegah alert spam saat PM2 restart
    t = threading.Thread(target=_background_warmer, daemon=True, name="cache-warmer")
    t.start()
    start_usdt_warmer()
    print("[WARMER] Started 🔥 (payload warm + 1m/5m/15m SQLite sync + USDT.D macro)")



# ── Klines (recent, via REST — supplement historical) ─────────────────────────
def get_klines(symbol: str, interval: str, limit: int = 200) -> list:
    """Fetch recent klines from Binance REST."""
    url  = f"{BASE}/fapi/v1/klines?symbol={symbol}&interval={interval}&limit={limit}"
    data = rest(url, ttl=CACHE_TTL)
    return data if isinstance(data, list) else []


def merge_with_history(symbol: str, interval: str, recent_klines: list) -> list:
    """
    Merge all-time history + recent REST klines.
    Ensures zero gaps. If a gap exists, rejects history to protect indicator integrity.
    """
    history = load_history(symbol, interval)
    if not history:
        return recent_klines
    if not recent_klines:
        return history

    last_hist_ts = float(history[-1][0])
    first_recent_ts = float(recent_klines[0][0])
    
    # Calculate expected interval in ms from recent data
    interval_ms = (float(recent_klines[1][0]) - float(recent_klines[0][0])) if len(recent_klines) > 1 else 3600000
    
    # 1d = 86400000ms, 1h = 3600000ms
    diff = first_recent_ts - last_hist_ts
    
    # If gap is larger than 1.5x the interval, history is too stale to merge safely
    if diff > 0:
        # Check if first_recent is immediately after last_hist
        if diff > (interval_ms * 1.5):
             print(f"[MERGE] Gap detected for {symbol} {interval} (diff={diff}ms, expected={interval_ms}ms). Reverting to REST-only data.")
             return recent_klines

    # Overlap detection and stitching
    cut = next(
        (i for i, k in enumerate(history) if float(k[0]) >= first_recent_ts),
        len(history)
    )
    return history[:cut] + recent_klines


# ── Full Sniper Payload Builder ───────────────────────────────────────────────
def build_sniper_payload(symbol: str, srsi_mode="standard", ehlers_k=3, rsi_len=14) -> dict:
    """Main function: build complete forensic payload for a symbol."""

    # ── Ticker (current price) ─────────────────────────────────────────────
    ticker = rest(f"{BASE}/fapi/v1/ticker/24hr?symbol={symbol}", ttl=5)
    if not ticker:
        return {"error": "Cannot reach Binance API", "symbol": symbol}
        
    has_full_history = True if len(load_history(symbol, "1d")) > 0 else False

    price    = float(ticker["lastPrice"])
    chg_24h  = float(ticker["priceChangePercent"])
    high_24h = float(ticker["highPrice"])
    low_24h  = float(ticker["lowPrice"])
    vol_24h  = float(ticker["quoteVolume"])
    vol_base = float(ticker["volume"])
    trades_count = float(ticker.get("count", 1))
    
    # ── Asset Classification ───────────────────────────────────────────────
    # Calculate density (Quote Vol / Trades Count)
    density = vol_24h / trades_count if trades_count > 0 else 0
    
    # Fetch rank
    rank = 9999 # Deprecated _get_cg_ranking() as per PLAN
    
    # Apply Law of Assets (Quant Lab Matrix)
    asset_class = "UNKNOWN"
    if rank <= 50:
        if density > 300: asset_class = 'MAJOR (ACTIVE)'
        elif density >= 100: asset_class = 'MAJOR'
        else: asset_class = 'MAJOR (DORMANT)'
    elif rank <= 150:
        if density > 300: asset_class = 'MID-CAP (HOT)'
        elif density >= 100: asset_class = 'MID-CAP'
        else: asset_class = 'SHITCOIN (ILLIQUID MID-CAP)'
    else:
        if density > 300: asset_class = 'SHITCOIN (PUMP/MANIPULATED)'
        else: asset_class = 'SHITCOIN'

    # ── Load klines per interval ───────────────────────────────────────────────
    # 15m: REAL-TIME (REST 50)
    # 1h/4h/1d: HYBRID (SQLite + REST 450 patch) — 450 handles ESS convergence.
    klines_15m = get_klines(symbol, "15m", 50)

    klines_1h = merge_with_history(symbol, "1h", get_klines(symbol, "1h", 450))
    klines_4h = merge_with_history(symbol, "4h", get_klines(symbol, "4h", 450))
    klines_1d = merge_with_history(symbol, "1d", get_klines(symbol, "1d", 450))
    klines_1w = merge_with_history(symbol, "1w", get_klines(symbol, "1w", 100))

    # ── Closes per TF ─────────────────────────────────────────────────────
    def closes(kl): return [float(k[4]) for k in kl] if kl else []

    c15m = closes(klines_15m)
    c1h  = closes(klines_1h)
    c4h  = closes(klines_4h)
    c1d  = closes(klines_1d)
    c1w  = closes(klines_1w)

    # ── StochRSI per TF ───────────────────────────────────────────────────
    def get_srsi(cl, tf="15m"):
        if len(cl) < 30: return {"k": 50, "d": 50, "zone": "NEUTRAL", "signal": "NEUTRAL", "cross": "BULLISH"}
        
        # Determine k_smooth based on mode
        curr_k = ehlers_k
        if isinstance(ehlers_k, dict):
            curr_k = ehlers_k.get(tf, 3)
            
        if srsi_mode == "ehlers":
            k, d = stoch_rsi(cl, rsi_p=rsi_len, stoch_p=rsi_len, k_smooth=curr_k, d_smooth=3)
        elif srsi_mode == "adaptive":
            k, d = stoch_rsi(cl, rsi_p=rsi_len, stoch_p=rsi_len, k_smooth=3, d_smooth=3)
            # Adaptive logic (optional custom smoothing could go here, fallback to standard)
        else: # standard
            k, d = stoch_rsi(cl, rsi_p=rsi_len, stoch_p=rsi_len, k_smooth=3, d_smooth=3)
            
        return stoch_rsi_signal(k, d)

    srsi = {
        "15m": get_srsi(c15m, "15m"),
        "1h":  get_srsi(c1h, "1h"),
        "4h":  get_srsi(c4h, "4h"),
        "1d":  get_srsi(c1d, "1d"),
        "1w":  get_srsi(c1w, "1w"),
    }

    # ── MACD per TF ───────────────────────────────────────────────────────
    def get_macd(cl):
        if len(cl) < 35: return {}
        return calc_macd(cl)

    macd_data = {
        "15m": get_macd(c15m),
        "1h":  get_macd(c1h),
        "4h":  get_macd(c4h),
        "1d":  get_macd(c1d),
        "1w":  get_macd(c1w),
    }

    # ── RSI ───────────────────────────────────────────────────────────────
    rsi_data = {
        "15m": rsi_latest(c15m),
        "1h":  rsi_latest(c1h),
        "4h":  rsi_latest(c4h),
        "1d":  rsi_latest(c1d),
    }

    # ── ATR ───────────────────────────────────────────────────────────────
    atr_15m = atr(klines_15m[-30:]) if len(klines_15m) >= 15 else 0
    atr_1h  = atr(klines_1h[-30:])  if len(klines_1h)  >= 15 else 0
    atr_4h  = atr(klines_4h[-30:])  if len(klines_4h)  >= 15 else 0

    # ── ESS ribbons ───────────────────────────────────────────────────────
    ema_periods = [8, 13, 21, 34, 55, 89, 144, 200, 233]
    ema_1h  = ema_ribbon(c1h,  ema_periods)
    ema_4h  = ema_ribbon(c4h,  ema_periods)
    ema_1d  = ema_ribbon(c1d,  ema_periods)
    ribbon  = ribbon_alignment(c1d, price, [8, 21, 55, 89, 200])

    # ── Volume ────────────────────────────────────────────────────────────
    vol_data = volume_analysis(klines_15m[-30:] if klines_15m else [], 20)

    # ── S/R Zones — HYBRID (History + Real-time Flash) ────────────────────
    # Structural levels (Clusters, HVN) are computed with long history.
    # ESS Distances are recalculated instantly using the current price.
    sr_data = compute_sr_zones(
        symbol, price,
        rest_klines_4h=klines_4h,
        rest_klines_1h=klines_1h,
        rest_klines_1d=klines_1d,
    )
    entry_zones  = sr_data.get("entry_zones", {})
    exit_targets = sr_data.get("exit_targets", {})


    # ── Forensics ─────────────────────────────────────────────────────────
    ob_data     = orderbook_forensics(symbol, price)
    taker_data  = taker_flow_forensics(symbol, "15m", 24)
    whale_data  = whale_forensics(symbol, price)
    oi_data     = oi_forensics(symbol)
    fund_data   = funding_forensics(symbol)
    ls_data     = ls_ratio_forensics(symbol)
    squeeze_data = squeeze_forensics(ls_data, fund_data, taker_data, oi_data)

    funding_rate = fund_data.get("rate", 0)

    # ── Weekend anomaly ───────────────────────────────────────────────────
    wknd = weekend_check(klines_15m[-100:] if klines_15m else [])

    # ── Fake move detection ───────────────────────────────────────────────
    fake_mv = detect_fake_move(
        klines_15m=klines_15m[-25:] if klines_15m else [],
        current_price=price,
        oi_data=oi_data,
        taker_data=taker_data,
        funding_rate=funding_rate,
        is_weekend=wknd.get("is_weekend", False),
        ob_data=ob_data,
        whale_data=whale_data,
    )

    # ── Selling Climax ────────────────────────────────────────────────────
    climax_data = detect_selling_climax(klines_15m[-30:] if klines_15m else [], price)

    # ── Wyckoff Phase Detection ───────────────────────────────────────────
    wyckoff_data = detect_wyckoff_phase(
        klines_15m=klines_15m[-50:] if klines_15m else [],
        klines_1h=klines_1h[-50:]   if klines_1h  else [],
        climax_data=climax_data,
    )

    # ── Dump alert ────────────────────────────────────────────────────────
    dump_info = dump_alert(
        funding_rate=funding_rate,
        taker_data=taker_data,
        oi_data=oi_data,
        climax_data=climax_data,
        srsi_15m_k=srsi["15m"].get("k", 50),
        srsi_1h_k=srsi["1h"].get("k", 50),
        srsi_4h_k=srsi["4h"].get("k", 50),
    )

    # ── BTC Macro ─────────────────────────────────────────────────────────
    btc_key = "btc_macro"
    btc_mac = get_cached(btc_key)
    if not btc_mac:
        btc_mac = btc_macro_analysis()
        set_cached(btc_key, btc_mac)
    # Force BTC price to be fresh from ticker (not stale from cache)
    btc_ticker = rest(f"{BASE}/fapi/v1/ticker/24hr?symbol=BTCUSDT", ttl=1)
    if btc_ticker and btc_mac:
        btc_mac = dict(btc_mac)
        btc_mac["price"] = float(btc_ticker["lastPrice"])
        btc_mac["chg_24h"] = float(btc_ticker["priceChangePercent"])

    # ── Confluence Score (UMR 8-Pillar) ──────────────────────────────────
    confluence = compute_confluence_score(
        symbol=symbol,
        current_price=price,
        srsi_data=srsi,
        ema_ribbon={str(p): v for p, v in ema_1d.items()},
        orderbook=ob_data,
        taker=taker_data,
        oi=oi_data,
        funding=funding_rate,
        ls_ratio=ls_data,
        btc_macro=btc_mac,
        volume_data=vol_data,
        fake_move=fake_mv,
        macd_data=macd_data,
        climax_data=climax_data,
    )

    # ── Narrative ─────────────────────────────────────────────────────────
    narrative = build_narrative(
        symbol=symbol,
        current_price=price,
        chg_24h=chg_24h,
        confluence=confluence,
        srsi_data=srsi,
        btc_macro=btc_mac,
        fake_move=fake_mv,
        entry_zones=entry_zones,
        exit_targets=exit_targets,
        funding=funding_rate,
        taker=taker_data,
        oi=oi_data,
        whale=whale_data,
        dump_alert_data=dump_info,
    )

    # ── Assemble payload ──────────────────────────────────────────────────
    return {
        "symbol": symbol,
        "label": SUPPORTED_SYMBOLS.get(symbol, {}).get("label", symbol),
        "timestamp": int(time.time() * 1000),
        "has_full_history": has_full_history,

        # Price context
        "price": price,
        "asset_class": asset_class,
        "density": round(density, 2),
        "cg_rank": rank,
        "chg_24h": round(chg_24h, 2),
        "high_24h": high_24h,
        "low_24h": low_24h,
        "vol_24h_usdt": round(vol_24h, 0),
        "vol_24h_base": round(vol_base, 0),
        # ATH: use KNOWN_ATH (verified real ATH) as floor, override limited-history estimate
        "ath": max(KNOWN_ATH.get(symbol, 0), sr_data.get("ath") or 0) or None,
        "atl": sr_data.get("atl"),
        "drawdown_from_ath_pct": round(
            (max(KNOWN_ATH.get(symbol, 0), sr_data.get("ath") or 0) - price)
            / max(KNOWN_ATH.get(symbol, 0), sr_data.get("ath") or 0) * 100, 1
        ) if KNOWN_ATH.get(symbol) else sr_data.get("drawdown_from_ath_pct"),

        # Technical indicators
        "srsi": srsi,
        "macd": macd_data,
        "rsi": rsi_data,
        "atr": {"15m": round(atr_15m, 8), "1h": round(atr_1h, 8), "4h": round(atr_4h, 8)},
        "ema_ribbon": {
            "1h": {str(p): round(v, 8) if v else None for p, v in ema_1h.items()},
            "4h": {str(p): round(v, 8) if v else None for p, v in ema_4h.items()},
            "1d": {str(p): round(v, 8) if v else None for p, v in ema_1d.items()},
        },
        "ribbon_alignment": ribbon,
        "volume": vol_data,

        # S/R zones
        "entry_zones": entry_zones,
        "exit_targets": exit_targets,
        "fibo": sr_data.get("fibo", {}),
        "hvn": sr_data.get("hvn", []),
        "swing_highs": sr_data.get("swing_highs", []),
        "swing_lows": sr_data.get("swing_lows", []),

        # Forensics
        "orderbook": ob_data,
        "taker": taker_data,
        "whale": whale_data,
        "oi": oi_data,
        "funding": fund_data,
        "ls_ratio": ls_data,
        "squeeze": squeeze_data,
        "fake_move": fake_mv,
        "dump_alert": dump_info,
        "selling_climax": climax_data if climax_data else {"is_selling_climax": False},
        "wyckoff": wyckoff_data,
        "weekend": wknd,

        # BTC Macro & USDT.D
        "btc_macro": btc_mac,
        "usdt_d": get_usdt_dominance(),

        # Signal & Narrative
        "confluence": confluence,
        "narrative": narrative,
        "dna": get_dna_baseline(symbol)[0],
    }


# ── Routes ────────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("sniper.html", symbols=list(SUPPORTED_SYMBOLS.keys()))

@app.route("/omni")
def omni_index():
    return render_template("omni.html")

@app.route("/omni-logs")
def omni_logs():
    return render_template("omni_logs.html")

@app.route("/manual")
def manual():
    return render_template("manual.html")

@app.route("/market")
def market_page():
    return render_template("market.html")

@app.route("/awacs")
@app.route("/awacs.html")
def awacs_page():
    return render_template("awacs.html")

@app.route("/calc")
@app.route("/calc.html")
def calc_page():
    return render_template("calc.html")


ARMING_FILE = os.path.join(DATA_DIR, "arming_state.json")

@app.route("/api/arming", methods=["GET", "POST"])
def api_arming():
    if request.method == "POST":
        data = request.json or {}
        try:
            with open(ARMING_FILE, "w") as f:
                json.dump(data, f)
            return jsonify({"success": True})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    else:
        try:
            if os.path.exists(ARMING_FILE):
                with open(ARMING_FILE, "r") as f:
                    return jsonify(json.load(f))
        except Exception:
            pass
        return jsonify({"on": False, "entry": 0, "dir": "LONG", "maxDD": 0, "srsiMode": "standard", "ehlersK": 3})


import sqlite3
import queue

# ── Omni Signal Logger (Asynchronous SQLite) ──────────────────────────────
# Background thread: poll tokens every 60s via get_omni_api_data().
# Logs FIRE signal + key metrics to SQLite via Async Queue. No UI required.
OMNI_WATCH_SYMBOLS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "watched_coins.json")

def load_watched_symbols():
    if os.path.exists(OMNI_WATCH_SYMBOLS_FILE):
        try:
            with open(OMNI_WATCH_SYMBOLS_FILE, "r") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    return data
        except:
            pass
    return ["1000PEPEUSDT", "BTCUSDT", "SIRENUSDT", "WIFUSDT", "POPCATUSDT", "MEWUSDT"]

def save_watched_symbols(symbols):
    with open(OMNI_WATCH_SYMBOLS_FILE, "w") as f:
        json.dump(symbols, f)

OMNI_LOG_INTERVAL  = 60                             # seconds between polls (per coin)
# Forward test mode: SQLite logs are kept indefinitely.
# OMNI_LOG_RETAIN_DAYS only applies to cleaning up old legacy .jsonl files.
OMNI_LOG_RETAIN_DAYS = 7                            
OMNI_LOG_DB_FILE = os.path.join(LOGS_DIR, "omni_logs.db")
omni_log_queue = queue.Queue()

def init_omni_log_db():
    try:
        con = sqlite3.connect(OMNI_LOG_DB_FILE)
        cur = con.cursor()
        cur.execute('''
            CREATE TABLE IF NOT EXISTS omni_signals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT,
                symbol TEXT,
                price REAL,
                mode TEXT,
                is_fire INTEGER,
                tension REAL,
                cvd REAL,
                taker REAL,
                srsi_15m REAL,
                srsi_1h REAL,
                is_parabolic INTEGER,
                is_toxic INTEGER,
                wall TEXT,
                exhaustion INTEGER,
                bid_ask_ratio REAL,
                wall_spoof_pct INTEGER
            )
        ''')
        cur.execute("CREATE INDEX IF NOT EXISTS idx_symbol_ts ON omni_signals(symbol, ts DESC)")
        # ── Migration: add new columns to existing DB safely ──────────────────
        for col, col_def in [("bid_ask_ratio", "REAL"), ("wall_spoof_pct", "INTEGER"),
                              ("srsi_4h", "REAL"), ("aix_phase", "TEXT"), ("sl_multiplier", "REAL"),
                              ("flow_divergence", "TEXT"), ("counter_signal", "TEXT"), ("atr_5m", "REAL"),
                              ("srsi_3m", "REAL"), ("srsi_5m", "REAL"),
                              ("hmm_macro", "TEXT"), ("hmm_micro", "TEXT"), ("hmm_supreme", "TEXT"), ("wyckoff", "TEXT")]:
            try:
                cur.execute(f"ALTER TABLE omni_signals ADD COLUMN {col} {col_def}")
            except Exception:
                pass  # column already exists — safe to ignore
        con.commit()
    except Exception as e:
        print("[OMNI_DB] Error init db:", e)
    finally:
        con.close()

def _omni_db_worker():
    print("[OMNI_DB] Async SQLite logger worker started")
    while True:
        try:
            item = omni_log_queue.get()
            if item is None:
                break
            
            con = sqlite3.connect(OMNI_LOG_DB_FILE, timeout=10)
            cur = con.cursor()
            cur.execute("""
                INSERT INTO omni_signals (
                    ts, symbol, price, mode, is_fire, tension, cvd, taker, 
                    srsi_15m, srsi_1h, is_parabolic, is_toxic, wall, exhaustion,
                    bid_ask_ratio, wall_spoof_pct, srsi_4h, aix_phase, sl_multiplier,
                    flow_divergence, counter_signal, atr_5m, srsi_3m, srsi_5m,
                    hmm_macro, hmm_micro, hmm_supreme, wyckoff
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                item["ts"], item.get("symbol"), item.get("price"), item.get("mode"), int(item.get("is_fire", 0)),
                item.get("tension"), item.get("cvd"), item.get("taker"), item.get("srsi_15m"), item.get("srsi_1h"),
                int(item.get("is_parabolic", 0)), int(item.get("is_toxic", 0)), item.get("wall"), int(item.get("exhaustion", 0)),
                item.get("bid_ask_ratio"), item.get("wall_spoof_pct"),
                item.get("srsi_4h"), item.get("aix_phase"), item.get("sl_multiplier"),
                item.get("flow_divergence"), item.get("counter_signal"), item.get("atr_5m"),
                item.get("srsi_3m"), item.get("srsi_5m"),
                item.get("hmm_macro"), item.get("hmm_micro"), item.get("hmm_supreme"), item.get("wyckoff")
            ))
            con.commit()
            con.close()
            omni_log_queue.task_done()
        except Exception as e:
            print(f"[OMNI_DB] ERROR writing to sqlite: {e}")

def _omni_log_write(symbol: str, data: dict):
    """Queue one Omni signal snapshot to be written to SQLite asynchronously."""
    try:
        srsi = data.get("srsi", {})
        wp   = data.get("wall_pattern", {})
        sp   = data.get("spoof_signal", {}) or {}
        entry = {
            "ts": datetime.now(timezone(timedelta(hours=7))).strftime("%Y-%m-%d %H:%M:%S"),
            "symbol": symbol,
            "price": round(data.get("price", 0), 8),
            "mode": data.get("auto_mode", "?"),
            "is_fire": data.get("is_tembak", False),
            "tension": round(data.get("max_tension", 0), 3),
            "cvd": round(data.get("cvd", 0), 2),
            "taker": round(data.get("taker_ratio", 1), 3),
            "srsi_15m": srsi.get("15m"),
            "srsi_1h": srsi.get("1h"),
            "is_parabolic": data.get("is_parabolic", False),
            "is_toxic": data.get("is_toxic", False),
            "wall": wp.get("pattern", "?"),
            "exhaustion": data.get("is_omni_capitulation", False),
            "bid_ask_ratio": round(sp.get("bid_ask_ratio", 0), 3) if sp.get("bid_ask_ratio") is not None else None,
            "wall_spoof_pct": wp.get("spoof_pct"),
            "srsi_4h": srsi.get("4h"),
            "aix_phase": (data.get("aix") or {}).get("phase"),
            "sl_multiplier": data.get("sl_multiplier"),
            "flow_divergence": data.get("flow_divergence"),
            "counter_signal": data.get("counter_signal"),
            "atr_5m": data.get("atr_5m"),
            "srsi_3m": srsi.get("3m"),
            "srsi_5m": srsi.get("5m"),
            "hmm_macro": (data.get("hmm_macro") or {}).get("regime"),
            "hmm_micro": (data.get("hmm_micro") or {}).get("regime"),
            "hmm_supreme": (data.get("hmm_supreme") or {}).get("type"),
            "wyckoff": data.get("wyckoff_phase"),
        }
        omni_log_queue.put(entry)
        fire_tag = " 🔥 FIRE" if entry["is_fire"] else ""
        print(f"[OMNI_LOG] QUEUED {symbol} mode={entry['mode']} tension={entry['tension']}{fire_tag}")
    except Exception as e:
        print(f"[OMNI_LOG] Queue error {symbol}: {e}")

def _omni_log_prune():
    """Cleanup old legacy jsonl files. SQLite logs are strictly KEPT FOREVER for Strategic Macro-Auditing."""
    try:
        # 1. Clean JSONL legacy (Hanya hapus file sampah lama)
        cutoff_ts = time.time() - (OMNI_LOG_RETAIN_DAYS * 86400)
        for fname in os.listdir(LOGS_DIR):
            if fname.startswith("omni_signal_") and fname.endswith(".jsonl"):
                fpath = os.path.join(LOGS_DIR, fname)
                if os.path.getmtime(fpath) < cutoff_ts:
                    os.remove(fpath)
                    print(f"[OMNI_LOG] Pruned old legacy jsonl: {fname}")
        
        # 2. SQLite dibiarkan utuh (TIDAK ADA DELETE LAGI)
        # Data Lake dipelihara tanpa batas waktu untuk keperluan Machine Learning / Audit jangka panjang.
    except Exception as e:
        print(f"[OMNI_LOG] Prune error: {e}")

def _omni_signal_logger():
    """
    Background daemon: polls OMNI_WATCH_SYMBOLS sequentially every OMNI_LOG_INTERVAL.
    Completely independent of UI — runs 24/7 as long as PM2 keeps the process alive.
    Sequential (not parallel) to stay within Binance API rate limits on OpenWrt.
    """
    time.sleep(15)  # tunggu WS klines cache warm dulu
    print(f"[OMNI_LOG] 🎯 Signal logger started — watching: {load_watched_symbols()}")
    prune_counter = 0
    while True:
        current_symbols = load_watched_symbols()
        for symbol in current_symbols:
            try:
                data = get_omni_api_data(symbol, is_background=True)
                if data and "error" not in data:
                    _omni_log_write(symbol, data)
                    
                    # Alert telegram dimatikan secara permanen untuk omni_logs
                    # karena omni_logs murni berfungsi sebagai instrumen audit.
            except Exception as e:
                print(f"[OMNI_LOG] Poll error {symbol}: {e}")
            time.sleep(5)   # 5s jeda antar coin — anti rate-limit
        # Prune old files setiap ~100 cycles (~1.7 jam)
        prune_counter += 1
        if prune_counter >= 100:
            _omni_log_prune()
            prune_counter = 0
        time.sleep(OMNI_LOG_INTERVAL)
def start_omni_logger():
    init_omni_log_db()
    t_db = threading.Thread(target=_omni_db_worker, daemon=True, name="omni-db-worker")
    t_db.start()
    t = threading.Thread(target=_omni_signal_logger, daemon=True, name="omni-signal-logger")
    t.start()
    # ── New: Pre-Move Hunter Background Thread ──
    t_pre = threading.Thread(target=_premove_alert_worker, daemon=True, name="premove-hunter")
    t_pre.start()
    # ── Toxic Scanner: zero-weight WS monitor ──
    print(f"[OMNI_LOG] Logger threads started (Omni + Pre-Move + Toxic-WS)", flush=True)

def _premove_alert_worker():
    """
    Background hunter for Pre-Move high-confidence signals.
    Runs every 15 minutes to warm cache and send Telegram alerts for Top 3 gems.
    """
    # No sleep, start immediately
    # Persistence is enabled via engine/premove_scanner.py
    print("[PREMOVE_HUNTER] Engine activated 🎯 (Loading persistent cache)", flush=True)
    
    while True:
        try:
            for tf in ('1h', '15m', '4h', '1d'):
                print(f"[PREMOVE_HUNTER] Starting routine scan ({tf}) for NORMAL...", flush=True)
                scan_premove(tf, ignore_cache=True, mode='normal')
                time.sleep(10)
                print(f"[PREMOVE_HUNTER] Starting routine scan ({tf}) for SHIT...", flush=True)
                scan_premove(tf, ignore_cache=True, mode='shit')
                time.sleep(10)
                print(f"[PREMOVE_HUNTER] Starting routine scan ({tf}) for MID...", flush=True)
                scan_premove(tf, ignore_cache=True, mode='mid')
                time.sleep(10) # gap to prevent OpenWrt CPU overload
            
            # Get 1h results for alerts (primary TF), enforcing dynamic volume thresholds for Telegram
            res_normal = scan_premove('1h', only_cache=True, mode='normal', min_vol=500_000_000)
            res_mid    = scan_premove('1h', only_cache=True, mode='mid',    min_vol=150_000_000)
            res_shit   = scan_premove('1h', only_cache=True, mode='shit',   min_vol= 50_000_000)
            
            # Aggregate all valid results across all tiers
            results = res_normal + res_mid + res_shit
            
            # Filter for high-score gems (The "Ganas" Update)
            top_gems = [r for r in results if r['score'] >= 85]
            top_gems.sort(key=lambda x: x['score'], reverse=True)
            top_gems = top_gems[:5]  # Increased to 5 since we are scanning 3 categories now
            
            for gem in top_gems:
                sym = gem['symbol']
                score = gem['score']
                price = gem['price']
                vol_24h = float(gem.get('vol_24h', 0))
                if vol_24h >= 1e9: vol_str = f"${vol_24h/1e9:.2f}B"
                elif vol_24h >= 1e6: vol_str = f"${vol_24h/1e6:.1f}M"
                else: vol_str = f"${vol_24h:,.0f}"

                # Deduplicate alerts for same coin (1 hour cooldown)
                if _should_fire_alert(f"premove_v1_{sym}", True, ttl=3600):
                    direction = gem['direction']
                    status = gem['status']
                    conf = gem['dir_confidence']
                    
                    # Tactical labeling: If low confidence, it's a Squeeze alert
                    alert_type = "🎯 DIRECTIONAL SIGNAL" if conf >= 50 else "💎 DIAMOND SQUEEZE"
                    conf_info = f"Confidence: {conf}%" if conf >= 50 else "Direction: Neutral / Waiting Breakout"
                    
                    # --- AI VETO GATEKEEPER (PHASE 2) --- [MATIKAN SEMENTARA UNTUK MENGHEMAT KUOTA GEMINI]
                    # print(f"[VETO GATEKEEPER] Running multi-agent debate for {sym}...", flush=True)
                    # from engine.narrative import gemini_analysis
                    # payload = get_cached(f"sniper_{sym}", ignore_ttl=True)
                    # if not payload:
                    #     payload = build_sniper_payload(sym)
                    
                    ai_note = ""
                    # if payload and "error" not in payload:
                    #     ai_resp = gemini_analysis(symbol=sym, forensic_snapshot=payload)
                    #     if isinstance(ai_resp, dict) and not ai_resp.get("error"):
                    #         mgr = ai_resp.get("manager_verdict", {})
                    #         if mgr.get("final_verdict") == "REJECT":
                    #             print(f"[VETO REJECTED] {sym} Telegram alert BLOCKED by Manager: {mgr.get('manager_summary')}")
                    #             # Silently drop the alert (continue loop without sending message)
                    #             continue
                    #         
                    #         # Jika lolos VETO, tambahkan summary manager ke alert
                    #         ai_note = f"\n\n👑 <b>MANAGER VETO: APPROVED</b>\n<i>\"{mgr.get('manager_summary', '')}\"</i>\nConfidence: {mgr.get('confidence_score', 0)}/100"
                    #     else:
                    #         ai_note = "\n\n⚠️ <i>[AI Veto Gatekeeper Offline/Error]</i>"
                    # else:
                    #     ai_note = "\n\n⚠️ <i>[AI Veto: Missing Forensic Data]</i>"
                    # ------------------------------------
                    
                    msg = (
                        f"🔮 <b>{alert_type}</b>\n"
                        f"Symbol: <b>{sym}</b>\n"
                        f"Class: <code>{gem.get('asset_class', 'UNKNOWN')}</code>\n"
                        f"Price: <code>{price}</code>\n"
                        f"Status: <code>{status}</code> (Score: {score})\n"
                        f"Volume 24h: <b>{vol_str}</b>\n\n"
                        f"<b>Trend: {direction}</b>\n"
                        f"{conf_info}\n\n"
                        f"🔍 <b>Conditions:</b>\n"
                    )
                    for sig in gem['signals']:
                        msg += f"• {sig}\n"
                    
                    msg += ai_note
                    
                    tele_bot.send_message(msg)
                    
        except Exception as e:
            print(f"[PREMOVE_HUNTER] Worker Error: {e}")
            
        time.sleep(300)  # Scan every 5 minutes instead of 15

@app.route("/api/logs/watchlist", methods=["GET", "POST"])
def api_logs_watchlist():
    if request.method == "POST":
        data = request.json or {}
        action = data.get("action")
        symbol = data.get("symbol", "").upper().replace(" ", "")
        
        if not symbol:
            return jsonify({"error": "Symbol is required"}), 400
        
        current = load_watched_symbols()
        if action == "add":
            if symbol not in current:
                current.append(symbol)
                save_watched_symbols(current)
        elif action == "remove":
            if symbol in current:
                current.remove(symbol)
                save_watched_symbols(current)
        
        return jsonify({"success": True, "symbols": current})
    
    # GET method
    return jsonify({"symbols": load_watched_symbols()})

@app.route("/api/logs/data")
def api_logs_data():
    symbol = request.args.get("symbol", "1000PEPEUSDT").upper()
    try:
        limit = int(request.args.get("limit", 100))
    except (TypeError, ValueError):
        limit = 100
        
    logs = []
    try:
        con = sqlite3.connect(OMNI_LOG_DB_FILE)
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        cur.execute("""
            SELECT ts, symbol, price, mode, is_fire, tension, cvd, taker, 
                   srsi_15m, srsi_1h, is_parabolic, is_toxic, wall, exhaustion,
                   bid_ask_ratio, wall_spoof_pct, srsi_4h, aix_phase, sl_multiplier
            FROM omni_signals 
            WHERE symbol=? 
            ORDER BY ts DESC 
            LIMIT ?
        """, (symbol, limit))
        rows = cur.fetchall()
        for r in rows:
            record = dict(r)
            # Ensure boolean fields are represented correctly for frontend
            record["is_fire"] = bool(record["is_fire"])
            record["is_parabolic"] = bool(record["is_parabolic"])
            record["is_toxic"] = bool(record["is_toxic"])
            record["is_omni_capitulation"] = bool(record["exhaustion"])
            logs.append(record)
        con.close()
    except Exception as e:
        return jsonify({"error": f"Failed to read sqlite log: {str(e)}"}), 500
            
    # SQLite 'ORDER BY ts DESC' returns newest first, perfectly matching the required output format.
    return jsonify({"symbol": symbol, "logs": logs})


@app.route("/api/omni")
def api_omni():
    global _last_api_hit
    _last_api_hit = time.time()  # dashboard aktif → warmer tetap agresif
    symbol = request.args.get("symbol", "BTCUSDT").upper()
    mode = request.args.get("mode", "LONG").upper()
    srsi_mode = request.args.get("srsi_mode", "standard").lower()
    ehlers_k_raw = request.args.get("ehlers_k", "3")
    try:
        if ehlers_k_raw.startswith('{'):
            import json
            ehlers_k = json.loads(ehlers_k_raw)
        else:
            ehlers_k = int(ehlers_k_raw)
    except:
        ehlers_k = 3
    
    rsi_len_raw = request.args.get("rsi_len", "14")
    try:
        if rsi_len_raw.startswith('{'):
            import json
            rsi_len = json.loads(rsi_len_raw)
        else:
            rsi_len = int(rsi_len_raw)
    except:
        rsi_len = 14

    if request.args.get("adaptive_srsi", "false").lower() == "true" and srsi_mode == "standard":
        srsi_mode = "adaptive"
    try:
        data = get_omni_api_data(symbol, mode, srsi_mode=srsi_mode, ehlers_k=ehlers_k, rsi_len=rsi_len)
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e), "symbol": symbol}), 500

@app.route("/api/omni/telegram_on_demand", methods=["POST"])
def telegram_on_demand():
    try:
        req = request.get_json()
        if not req:
            return jsonify({"error": "No JSON payload"}), 400
        symbol = req.get("symbol", "").upper()
        if not symbol:
            return jsonify({"error": "No symbol"}), 400
        
        data = get_omni_api_data(symbol)
        
        price = data.get("price", 0)
        funding = data.get("funding", 0) * 100
        
        # Exit Radar format
        exit_r = data.get("exit_radar", {})
        long_state = exit_r.get("long", {}).get("state", "HOLD")
        short_state = exit_r.get("short", {}).get("state", "HOLD")
        
        radar_str = f"🟢  {long_state.ljust(5)} 🟢   ---  🔴  {short_state.ljust(5)} 🔴"
        
        # MTF
        mtf = data.get("mtf_bias", {})
        mtf_str = ""
        for tf in ["1m", "3m", "5m", "15m", "1h"]:
            bias = mtf.get(tf, {}).get("ema8_21", "LONG")
            arr = "⬆" if bias == "LONG" else "⬇"
            mtf_str += f"{tf.upper()}({arr}) "
            
        # ATR
        atr = data.get("atr_multi", {})
        atr_1m = atr.get("1m", 0)
        atr_5m = atr.get("5m", 0)
        atr_15m = atr.get("15m", 0)
        atr_1h = atr.get("1h", 0)
        
        # Fusion
        fusion = data.get("fusion_verdict", "NONE")
        if fusion == "NONE":
            fusion = data.get("dna_verdict", "BALANCED FLOW")
        flow_dom = data.get("flow_dominance", 50)
        dom_net = flow_dom - 50
        
        # Volume
        rvol = data.get("rvol", {})
        r5m = rvol.get("5m", {}).get("ratio", 1.0)
        r15m = rvol.get("15m", {}).get("ratio", 1.0)
        r24h = rvol.get("1d", {}).get("ratio", 1.0)
        
        # Targets
        mode = data.get("auto_mode", "LONG")
        zone = data.get("retest_zone", [0, 0])
        target = data.get("target_mean", 0)
        sl = data.get("retest_sl", 0)
        entry_mid = sum(zone) / 2 if len(zone) == 2 else price
        
        rr = 0.0
        if mode == "LONG" and entry_mid > sl:
            rr = (target - entry_mid) / (entry_mid - sl)
        elif mode == "SHORT" and sl > entry_mid:
            rr = (entry_mid - target) / (sl - entry_mid)
            
        msg = f"""<b>{symbol}</b> - <code>{price}</code>
Funding     : {funding:.4f}%
{radar_str}
{mtf_str.strip()}

ATR            : 1m ({atr_1m:.2f}%)    5m ({atr_5m:.2f}%) 
                     15m ({atr_15m:.2f}%)    1h ({atr_1h:.2f}%)

Fusion        : ⚖️ {fusion} ({dom_net:+.1f}%)
Volume       : 5M({r5m:.1f}x) | 15M({r15m:.1f}x) | 24H({r24h:.1f}x) 
Tension       : {data.get('max_tension', 0):.3f}x {'⚠️ MAX' if data.get('max_tension', 0) >= 0.8 else ''}
Z-Score      : {data.get('reversion_z', 0):+.2f}  
Taker Flow  : {data.get('taker_ratio', 1.0):.2f}x 

{mode.capitalize()} Entry :  ${zone[0]:.5f} - ${zone[1]:.5f}  
Target        :  ${target:.5f}  (R:R {rr:.1f}x) 
Stop Loss   :  ${sl:.5f} ( 🎯 TIGHT) 
Defense      :   ${data.get('smc_last_sl', 0):.5f} (SL) | ${data.get('smc_last_sh', 0):.5f} (SH)"""

        try:
            from engine.telegram_bot import bot as tele_bot
            tele_bot.send_message(msg, parse_mode="HTML")
            return jsonify({"status": "success"})
        except Exception as e:
            return jsonify({"error": f"Telegram Error: {str(e)}"}), 500
            
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/omni/frvp")
def api_omni_frvp():
    symbol   = request.args.get("symbol", "1000PEPEUSDT").upper()
    # default range: last 1 hour
    now      = int(time.time())
    start_ts = int(request.args.get("start", now - 3600))
    end_ts   = int(request.args.get("end", now))
    
    profile = get_historical_frvp(symbol, start_ts, end_ts)
    va = calculate_value_area(profile)
    return jsonify({
        "symbol": symbol,
        "start": start_ts,
        "end": end_ts,
        "profile": profile,
        "va": va
    })

@app.route("/api/omni/stream")
def api_omni_stream():
    """Server-Sent Events (SSE) endpoint to replace aggressive REST polling."""
    global _last_api_hit
    _last_api_hit = time.time()
    symbol = request.args.get("symbol", "BTCUSDT").upper()
    mode = request.args.get("mode", "LONG").upper()
    srsi_mode = request.args.get("srsi_mode", "standard").lower()
    ehlers_k_raw = request.args.get("ehlers_k", "3")
    try:
        if ehlers_k_raw.startswith('{'):
            import json
            ehlers_k = json.loads(ehlers_k_raw)
        else:
            ehlers_k = int(ehlers_k_raw)
    except:
        ehlers_k = 3

    rsi_len_raw = request.args.get("rsi_len", "14")
    try:
        if rsi_len_raw.startswith('{'):
            import json
            rsi_len = json.loads(rsi_len_raw)
        else:
            rsi_len = int(rsi_len_raw)
    except:
        rsi_len = 14

    if request.args.get("adaptive_srsi", "false").lower() == "true" and srsi_mode == "standard":
        srsi_mode = "adaptive"
    
    def generate():
        global _last_api_hit
        import json, time
        print(f"[SSE] Client connected: {symbol} (mode={mode}, srsi={srsi_mode})", flush=True)
        try:
            last_heartbeat = time.time()
            while True:
                _last_api_hit = time.time() # Keep background warmer alive
                try:
                    data = get_omni_api_data(symbol, mode, srsi_mode=srsi_mode, ehlers_k=ehlers_k, rsi_len=rsi_len)
                    yield f"data: {json.dumps(data)}\n\n"
                    # print(f"[SSE] Data sent to {symbol}", flush=True)
                    last_heartbeat = time.time()
                except Exception as e:
                    print(f"[SSE_ERROR] {symbol}: {e}", flush=True)
                    yield f"data: {json.dumps({'error': str(e)})}\n\n"
                
                # Heartbeat every 15s to keep proxy alive
                if time.time() - last_heartbeat > 15:
                    yield f"data: {json.dumps({'type': 'heartbeat', 'ts': time.time()})}\n\n"
                    print(f"[SSE] Heartbeat sent to {symbol}", flush=True)
                    last_heartbeat = time.time()
                    
                time.sleep(0.5) # Throttled to 500ms (Real-Time Forensic)
        except GeneratorExit:
            # print(f"[SSE] Client disconnected: {symbol}", flush=True)
            pass 
            
    return Response(stream_with_context(generate()), 
                    mimetype="text/event-stream",
                    headers={
                        'Cache-Control': 'no-cache',
                        'X-Accel-Buffering': 'no',
                        'Connection': 'keep-alive'
                    })


@app.route("/api/sniper")
def api_sniper():
    global _last_api_hit
    _last_api_hit = time.time()  # dashboard aktif → warmer tetap agresif
    symbol = request.args.get("symbol", DEFAULT_SYMBOL).upper()
    if symbol not in SUPPORTED_SYMBOLS:
        return jsonify({"error": f"Unsupported symbol. Choose from: {list(SUPPORTED_SYMBOLS.keys())}"}), 400

    srsi_mode = request.args.get("srsi_mode", "standard").lower()
    rsi_len = int(request.args.get("rsi_len", 14))
    
    ehlers_k_raw = request.args.get("ehlers_k", "3")
    try:
        if ehlers_k_raw.startswith('{'):
            import json
            ehlers_k = json.loads(ehlers_k_raw)
        else:
            ehlers_k = int(ehlers_k_raw)
    except:
        ehlers_k = 3

    # Dynamic cache key
    config_hash = f"{srsi_mode}_{rsi_len}_{ehlers_k_raw}"
    cache_key = f"sniper_{symbol}_{config_hash}"

    cached = get_cached(cache_key)
    if cached:
        return jsonify(cached)

    try:
        payload = build_sniper_payload(symbol, srsi_mode=srsi_mode, ehlers_k=ehlers_k, rsi_len=rsi_len)
        set_cached(cache_key, payload)
        return jsonify(payload)
    except Exception as e:
        return jsonify({"error": str(e), "symbol": symbol}), 500

def fetch_all_time_history(symbol: str):
    """
    Fetch all-time history for 1d, 4h, 1h and insert them into sqlite.
    This runs in a background thread to prevent blocking.
    """
    import time
    from engine.sr_zones import save_klines_to_sqlite
    
    intervals = ["1d", "4h", "1h"]
    
    for interval in intervals:
        end_time = int(time.time() * 1000)
        total_fetched = 0
        while True:
            url = f"{BASE}/fapi/v1/klines?symbol={symbol}&interval={interval}&limit=1000&endTime={end_time}"
            data = rest(url, ttl=0)
            if not data or not isinstance(data, list) or len(data) == 0:
                break
                
            save_klines_to_sqlite(symbol, interval, data)
            total_fetched += len(data)
            
            # The oldest candle is data[0]
            oldest_time = int(data[0][0])
            if oldest_time >= end_time:
                break # safeguard against infinite loops if the API returns same data
            end_time = oldest_time - 1
            
            if len(data) < 1000:
                break # reached genesis
                
            time.sleep(0.5) # Prevent rate limit (429)
            
        print(f"[HISTORY] Finished fetching {total_fetched} candles for {symbol} {interval}", flush=True)

@app.route("/api/sniper/add_coin", methods=["POST"])
def api_add_coin():
    data = request.json
    if not data or "symbol" not in data:
        return jsonify({"success": False, "error": "Missing symbol"}), 400
        
    symbol = str(data["symbol"]).upper().strip()
    if not symbol.endswith("USDT"):
        symbol += "USDT"
        
    if symbol in SUPPORTED_SYMBOLS:
        return jsonify({"success": False, "error": "Coin already in watchlist"}), 400
        
    # Check if coin exists on Binance
    url = f"{BASE}/fapi/v1/ticker/price?symbol={symbol}"
    res = rest(url, ttl=0)
    if not res or "price" not in res:
        return jsonify({"success": False, "error": "Invalid symbol or not found on Binance Futures"}), 400
        
    # Attempt to fetch exchangeInfo to get precision/decimals
    decimals = 4
    try:
        ex_info = rest(f"{BASE}/fapi/v1/exchangeInfo", ttl=3600)
        if ex_info and "symbols" in ex_info:
            for s in ex_info["symbols"]:
                if s["symbol"] == symbol:
                    decimals = s.get("pricePrecision", 4)
                    break
    except:
        pass
        
    label = symbol.replace("USDT", "")
    add_coin_to_watchlist(symbol, label, decimals)
    
    # Start history fetcher in background
    import threading
    t = threading.Thread(target=fetch_all_time_history, args=(symbol,))
    t.daemon = True
    t.start()
    
    return jsonify({"success": True, "message": f"{symbol} added. Fetching history in background."})

@app.route("/api/sniper/remove_coin", methods=["POST"])
def api_remove_coin():
    data = request.json
    if not data or "symbol" not in data:
        return jsonify({"success": False, "error": "Missing symbol"}), 400
        
    symbol = str(data["symbol"]).upper().strip()
    if symbol not in SUPPORTED_SYMBOLS:
        return jsonify({"success": False, "error": "Coin not found in watchlist"}), 400
        
    remove_coin_from_watchlist(symbol)
    return jsonify({"success": True, "message": f"{symbol} removed from watchlist. SQLite history preserved."})

@app.route("/api/sniper/watchlist", methods=["GET"])
def api_sniper_watchlist():
    watchlist_data = []
    for sym in SUPPORTED_SYMBOLS.keys():
        has_full_history = True if len(load_history(sym, "1d")) > 0 else False
        watchlist_data.append({"symbol": sym, "has_full_history": has_full_history})
        
    return jsonify({
        "success": True,
        "symbols": list(SUPPORTED_SYMBOLS.keys()),
        "watchlist_data": watchlist_data,
        "details": SUPPORTED_SYMBOLS
    })

@app.route("/api/btc_macro")
def api_btc_macro():
    cached = get_cached("btc_macro")
    if cached:
        return jsonify(cached)
    try:
        data = btc_macro_analysis()
        set_cached("btc_macro", data)
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500





@app.route("/api/binance_symbols")
def api_binance_symbols():
    """Fetch all USDT-Margined Perpetual symbols from Binance sorted by 24h volume."""
    try:
        # Cache for 15 minutes instead of 1 hour to keep volume sorting somewhat fresh
        cached = get_cached("binance_symbols_sorted")
        if cached: return jsonify(cached)

        import concurrent.futures
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            info_future = executor.submit(requests.get, f"{BASE}/fapi/v1/exchangeInfo", timeout=5)
            ticker_future = executor.submit(requests.get, f"{BASE}/fapi/v1/ticker/24hr", timeout=5)
            
            info_resp = info_future.result()
            ticker_resp = ticker_future.result()

        if info_resp.status_code != 200 or ticker_resp.status_code != 200:
            return jsonify({"success": False, "error": "Failed to fetch Binance data"}), 400
        
        info_data = info_resp.json()
        valid_symbols = {
            s['symbol'] for s in info_data.get('symbols', []) 
            if s.get('quoteAsset') == 'USDT' and s.get('contractType') == 'PERPETUAL'
        }

        tickers = ticker_resp.json()
        
        # Filter, calculate volume, sort, and extract symbols in one pass using generator pipeline
        sorted_tickers = sorted(
            (t for t in tickers if t.get('symbol') in valid_symbols),
            key=lambda t: float(t.get("quoteVolume", 0)),
            reverse=True
        )
        
        final_list = [t['symbol'].replace("USDT", "") for t in sorted_tickers]

        res = {"success": True, "symbols": final_list}
        set_cached("binance_symbols_sorted", res, ttl=900) # 15 min cache
        return jsonify(res)

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/sr_zones")
def api_sr_zones():
    symbol = request.args.get("symbol", DEFAULT_SYMBOL).upper()
    if symbol not in SUPPORTED_SYMBOLS:
        return jsonify({"error": "Unsupported symbol"}), 400

    try:
        ticker = rest(f"{BASE}/fapi/v1/ticker/24hr?symbol={symbol}", ttl=5)
        price  = float(ticker["lastPrice"]) if ticker else 0
        data   = compute_sr_zones(symbol, price)
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/gemini-audit", methods=["POST"])
def api_gemini_audit():
    """Engine audit via Gemini AI — evaluates signal quality from historical logs."""
    import requests as req_lib
    from config import GEMINI_MODEL, GEMINI_API_KEYS as CONFIG_KEYS, GEMINI_API_KEY as SINGLE_KEY

    body   = request.get_json(silent=True) or {}
    symbol = body.get("symbol", DEFAULT_SYMBOL).upper()
    keys   = CONFIG_KEYS if (CONFIG_KEYS and len(CONFIG_KEYS) > 0) else [SINGLE_KEY]
    if not any(keys):
        return jsonify({"error": "Gemini API key not configured"}), 400

    # ── Pull last 200 log rows ────────────────────────────────────────────────
    try:
        con = sqlite3.connect(OMNI_LOG_DB_FILE)
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        cur.execute("""
            SELECT ts, price, mode, is_fire, tension, cvd, taker, 
                   srsi_15m, srsi_1h, srsi_4h, is_parabolic, is_toxic, wall,
                   exhaustion, bid_ask_ratio, wall_spoof_pct, aix_phase, sl_multiplier,
                   hmm_macro, hmm_micro, hmm_supreme, wyckoff
            FROM omni_signals WHERE symbol=? ORDER BY ts DESC LIMIT 200
        """, (symbol,))
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
    except Exception as e:
        return jsonify({"error": f"DB read failed: {e}"}), 500

    if not rows:
        return jsonify({"error": f"Tidak ada data log untuk {symbol}"}), 404

    # ── Compute audit statistics ──────────────────────────────────────────────
    rows.reverse()  # chronological order
    total = len(rows)
    fire_count     = sum(1 for r in rows if r["is_fire"])
    toxic_count    = sum(1 for r in rows if r["is_toxic"])
    parabolic_count= sum(1 for r in rows if r["is_parabolic"])
    cap_count      = sum(1 for r in rows if r["exhaustion"])
    modes          = {}
    for r in rows:
        m = r.get("mode", "?")
        modes[m] = modes.get(m, 0) + 1
    mode_str = ", ".join(f"{k}: {v} tick ({v*100//total}%)" for k,v in modes.items())

    # SRSI extremes
    srsi_1h_vals = [r["srsi_1h"] for r in rows if r["srsi_1h"] is not None]
    srsi_4h_vals = [r["srsi_4h"] for r in rows if r["srsi_4h"] is not None]
    srsi_1h_avg  = sum(srsi_1h_vals)/len(srsi_1h_vals) if srsi_1h_vals else 0
    srsi_4h_avg  = sum(srsi_4h_vals)/len(srsi_4h_vals) if srsi_4h_vals else 0
    srsi_4h_extreme = sum(1 for v in srsi_4h_vals if v < 10 or v > 90)

    # AIx
    aix_acc  = sum(1 for r in rows if r.get("aix_phase") == "ACCUMULATION")
    aix_dist = sum(1 for r in rows if r.get("aix_phase") == "DISTRIBUTION")

    # SL multiplier
    sl_vals = [r["sl_multiplier"] for r in rows if r.get("sl_multiplier") is not None]
    sl_avg  = sum(sl_vals)/len(sl_vals) if sl_vals else 1.0
    sl_max  = max(sl_vals) if sl_vals else 1.0

    # Wall Intel
    ba_vals   = [r["bid_ask_ratio"] for r in rows if r.get("bid_ask_ratio") is not None]
    ba_avg    = sum(ba_vals)/len(ba_vals) if ba_vals else 1.0
    spoof_vals= [r["wall_spoof_pct"] for r in rows if r.get("wall_spoof_pct") is not None]
    spoof_avg = sum(spoof_vals)/len(spoof_vals) if spoof_vals else 0

    # FIRE sequence analysis
    fire_sequences = []
    seq = None
    for r in rows:
        if r["is_fire"]:
            if seq is None:
                seq = {"start": r, "end": r, "count": 1, "prices": [r["price"]]}
            else:
                seq["end"] = r
                seq["count"] += 1
                seq["prices"].append(r["price"])
        else:
            if seq is not None:
                fire_sequences.append(seq)
                seq = None
    if seq: fire_sequences.append(seq)

    fire_analysis = ""
    for i, fs in enumerate(fire_sequences[-5:]):  # last 5 sequences
        p_start = fs["start"]["price"]
        p_end   = fs["end"]["price"]
        p_peak  = max(fs["prices"]) if fs["start"].get("mode") == "LONG" else min(fs["prices"])
        mode    = fs["start"].get("mode", "?")
        move_pct = ((p_end - p_start) / p_start * 100) if p_start else 0
        peak_pct = ((p_peak - p_start) / p_start * 100) if p_start else 0
        fire_analysis += (f"\n  Seq#{i+1}: {fs['count']} tick, mode={mode}, "
                          f"start=${p_start:.6g} → end=${p_end:.6g} ({move_pct:+.2f}%), "
                          f"peak=${p_peak:.6g} ({peak_pct:+.2f}%)")

    # Tension stats
    tensions = [r["tension"] for r in rows if r["tension"] is not None]
    t_avg    = sum(tensions)/len(tensions) if tensions else 0
    t_max    = max(tensions) if tensions else 0

    # Price range
    prices    = [r["price"] for r in rows if r["price"]]
    p_min     = min(prices) if prices else 0
    p_max     = max(prices) if prices else 0
    p_last    = rows[-1]["price"] if rows else 0
    time_from = rows[0]["ts"] if rows else "?"
    time_to   = rows[-1]["ts"] if rows else "?"

    sym_label = symbol.replace("USDT", "")

    # v20.1: HMM Stats
    hmm_mac_bull = sum(1 for r in rows if r.get("hmm_macro") == "BULLISH")
    hmm_mac_bear = sum(1 for r in rows if r.get("hmm_macro") == "BEARISH")
    hmm_mic_bull = sum(1 for r in rows if r.get("hmm_micro") == "BULLISH")
    hmm_mic_bear = sum(1 for r in rows if r.get("hmm_micro") == "BEARISH")
    hmm_sup_fire = sum(1 for r in rows if r.get("hmm_supreme") in ["LONG", "SHORT"])

    wyckoff_stats = {}
    for r in rows:
        w = r.get("wyckoff", "?")
        wyckoff_stats[w] = wyckoff_stats.get(w, 0) + 1
    wyckoff_str = ", ".join(f"{k}: {v} tick" for k, v in wyckoff_stats.items() if v > 0)

    prompt = f"""=== OMNI ENGINE v20.1 — UJI KELAYAKAN (AUDIT) ===
Aset      : {sym_label}/USDT
Periode   : {time_from} → {time_to}  ({total} tick dianalisa)
Harga     : ${p_min:.6g} – ${p_max:.6g} (terakhir: ${p_last:.6g})

--- STATISTIK SINYAL ---
Mode Distribution : {mode_str}
FIRE Signals      : {fire_count}/{total} ({fire_count*100//total}% dari total tick)
Toxic Ticks       : {toxic_count}/{total} ({toxic_count*100//total}%)
Parabolic Ticks   : {parabolic_count}/{total}
Capitulation      : {cap_count}/{total}
Tension Avg/Max   : {t_avg:.3f} / {t_max:.3f}

--- HMM INTELLIGENCE & WYCKOFF (v20.1) ---
Wyckoff Phase     : {wyckoff_str}
Macro HMM         : Bullish={hmm_mac_bull}, Bearish={hmm_mac_bear}
Micro HMM         : Bullish={hmm_mic_bull}, Bearish={hmm_mic_bear}
HMM Supreme       : {hmm_sup_fire}/{total} ticks with Supreme convergence

--- SRSI BEHAVIOR ---
SRSI 1H Avg       : {srsi_1h_avg:.1f}
SRSI 4H Avg       : {srsi_4h_avg:.1f}
SRSI 4H Extreme (Counter Zone triggers): {srsi_4h_extreme}/{len(srsi_4h_vals)} tick

--- AIx ABSORPTION INDEX (EVR) ---
BID ABSORPTION    : {aix_acc} tick ({aix_acc*100//total}%)
ASK ABSORPTION    : {aix_dist} tick ({aix_dist*100//total}%)
Neutral/Unknown   : {total - aix_acc - aix_dist} tick

--- SL ADAPTIVE ---
SL Multiplier Avg : {sl_avg:.2f}x  |  Max: {sl_max:.2f}x
Label: {'⚡ WIDE (crash mode)' if sl_avg > 1.2 else '🎯 TIGHT (calm)' if sl_avg < 0.8 else 'NORMAL'}

--- WALL INTEL ---
Bid/Ask Ratio Avg : {ba_avg:.2f}x  ({'BID DOMINAN' if ba_avg >= 1.3 else 'ASK DOMINAN' if ba_avg <= 0.77 else 'SEIMBANG'})
Avg Spoof%        : {spoof_avg:.0f}%

--- FIRE SEQUENCE FORENSICS (last 5 tembakan) ---{fire_analysis or chr(10) + '  Tidak ada FIRE sequence tercatat.'}

=== INSTRUKSI ===
Kamu adalah AI AUDITOR ENGINE TRADING v20.1 (Omni Sentinel). Tugasmu BUKAN analisa market, tapi menguji KELAYAKAN dan KUALITAS engine Omni berdasarkan log data historis di atas.

⚠️ ATURAN KRITIS (WAJIB DIPATUHI):
1. BEDAKAN "ENGINE RUSAK" vs "MARKET STRUCTURAL WEAKNESS": Engine yang menahan FIRE di kondisi yang tidak mendukung (seperti divergensi Harga vs CVD, atau overbought/oversold pada LTF) = KERJA BAGUS (Market Weakness), bukan paralyzed. Hanya beri label PARALYZED (Generic Engine Issue) jika engine menahan FIRE padahal SRSI mendukung + tension tercapai + mode searah TANPA adanya anomali EVR / Spoof.
2. AIx ABSORPTION (EVR): Jika Bid/Ask Absorption mendominasi tapi berlawanan arah dengan Mode, engine BENAR menahan (mencegah False FIRE). Jangan pernah menyarankan "longgarkan filter" jika engine menahan karena mendeteksi absorpsi institusi.
3. CROSS-REFERENCE SPOOF: Jika Spoof% > 50%, Bid/Ask Ratio PALSU. Jangan jadikan Bid/Ask ratio sebagai dasar rekomendasi jika spoof tinggi.
4. FALSE TUNING TERLARANG: Jangan menyarankan untuk "menurunkan batas tension" atau "melonggarkan batas SRSI" jika 0 FIRE disebabkan oleh market yang memang tidak menawarkan setup berkualitas.

Gunakan Bahasa Indonesia. Format WAJIB:

**[1] ENGINE HEALTH**: [EXCELLENT / GOOD / NEEDS TUNING / CRITICAL]
- Analisa rasio FIRE vs STANDBY relatif terhadap MARKET STRUCTURAL WEAKNESS.
- Jika 0 FIRE saat market tidak sehat/sideways: Puji disiplin engine.
- Apakah engine merespons divergensi EVR (Absorption) dengan tepat?

**[2] FILTER AUDIT**:
- **HMM & Wyckoff**: Evaluasi kinerja filter ini. Apakah Wyckoff phase selaras dengan Macro HMM? 
- **Macro Filter (SRSI 1H/4H)**: Terlalu ketat atau TEPAT sasaran mengamankan tren makro?
- **AIx Gating (EVR)**: Apakah distribusi Bid vs Ask Absorption masuk akal dengan CVD? Jika engine menahan di tengah anomali, sebut itu keberhasilan.
- **Toxic/Parabolic Detection & Spoof**: Jika Spoof% > 50%, peringatkan bahwa kedalaman pasar tidak reliable.

**[3] FIRE QUALITY** (dari FIRE Sequence Forensics):
- Apakah cut-off timing tepat (memotong sebelum loss besar)?
- Jika 0 FIRE, tegaskan apakah ini karena "Engine bermasalah" atau "Kondisi market tidak ideal".

**[4] REKOMENDASI TUNING** (SUPER KETAT):
- Jika engine sudah benar menahan: "Tidak ada tuning diperlukan — engine disiplin beroperasi sesuai desain."
- Rekomendasi tuning HANYA jika engine terbukti PARALYZED pada market yang jelas sehat dan ideal.

**[5] VERDICT KELAYAKAN**: [LAYAK OPERASI / PERLU TUNING / TIDAK LAYAK]
Confidence: [0-100]%
Ringkasan 1-2 kalimat (tegas, jangan bertele-tele)."""

    # ── Call Gemini ────────────────────────────────────────────────────────────
    import time as _t
    last_error = "No keys"
    for i, current_key in enumerate(keys):
        try:
            print(f"[AI-AUDIT] Trying Key #{i+1}...")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL or 'gemini-3-flash-preview'}:generateContent?key={current_key}"
            resp = req_lib.post(url, json={"contents": [{"parts": [{"text": prompt}]}]}, timeout=30)
            if resp.status_code == 200:
                g_json = resp.json()
                text = g_json.get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text")
                if text:
                    return jsonify({"error": None, "analysis": text})
            last_error = f"HTTP {resp.status_code}"
            if resp.status_code in [429, 500, 503]:
                _t.sleep(1.5); continue
            break
        except Exception as e:
            last_error = str(e); continue
    return jsonify({"error": f"Gemini Error: {last_error}", "analysis": None})


@app.route("/api/hunt", methods=["POST"])
def api_hunt():
    """On-demand indicator hunting endpoint (Static Scan)."""
    data = request.json or {}
    # Volume min in millions (USDT), e.g., 50 means 50,000,000
    min_vol_m = float(data.get("min_vol_24h", 0))
    min_vol = min_vol_m * 1000000
    
    conditions = data.get("conditions", [])
    if not conditions:
        conditions = [{
            "timeframe": data.get("timeframe", "15m"),
            "srsi_k_min": data.get("srsi_k_min"),
            "srsi_k_max": data.get("srsi_k_max"),
            "rsi_p": data.get("rsi_p", 14),
            "stoch_p": data.get("stoch_p", 14),
            "k_smooth": data.get("k_smooth", 3),
            "d_smooth": data.get("d_smooth", 3),
            "macd_cross": data.get("macd_cross", "")
        }]
    
    limit_coins = int(data.get("limit", 50))
    
    try:
        # 1. Fetch exchangeInfo to filter out EQUITY, INDEX, COMMODITY (like SOXLUSDT)
        info_url = f"{BASE}/fapi/v1/exchangeInfo"
        info_resp = requests.get(info_url, timeout=5)
        if info_resp.status_code != 200:
            return jsonify({"success": False, "error": "Failed to fetch exchangeInfo"}), 500
            
        info_data = info_resp.json()
        valid_symbols = set()
        for s in info_data.get('symbols', []):
            if s.get('quoteAsset') == 'USDT' and s.get('contractType') == 'PERPETUAL':
                u_type = s.get('underlyingType', 'COIN')
                sym = s.get('symbol')
                if u_type == 'COIN' or sym == 'XAUUSDT':
                    valid_symbols.add(sym)

        # 2. Fetch 24h ticker for volume filtering
        ticker_url = f"{BASE}/fapi/v1/ticker/24hr"
        ticker_resp = requests.get(ticker_url, timeout=5)
        if ticker_resp.status_code != 200:
            return jsonify({"success": False, "error": "Failed to fetch ticker data"}), 500
            
        tickers = ticker_resp.json()
        
        # 2.1 Fetch Funding Rates via premiumIndex
        funding_fees = data.get("funding_fees", [])
        premium_url = f"{BASE}/fapi/v1/premiumIndex"
        premium_resp = requests.get(premium_url, timeout=5)
        funding_map = {}
        if premium_resp.status_code == 200:
            for item in premium_resp.json():
                sym = item.get("symbol")
                if sym:
                    funding_map[sym] = float(item.get("lastFundingRate", 0))
                    
        # 3. Filter and Sort by Volume & Funding
        symbols_vol = []
        for t in tickers:
            sym = t.get('symbol', '')
            if sym in valid_symbols:
                vol = float(t.get("quoteVolume", 0))
                if vol >= min_vol:
                    fund_rate = funding_map.get(sym, 0)
                    if funding_fees:
                        matched = False
                        for f_fee in funding_fees:
                            if f_fee == "NEGATIVE" and fund_rate < 0: matched = True
                            elif f_fee == "POSITIVE" and fund_rate > 0: matched = True
                            elif f_fee == "TOXIC" and fund_rate <= -0.0001: matched = True
                        if not matched:
                            continue
                    
                    symbols_vol.append({
                        "symbol": sym,
                        "volume": vol,
                        "price": float(t.get("lastPrice", 0)),
                        "change_pct": float(t.get("priceChangePercent", 0)),
                        "funding": fund_rate
                    })
                    
        symbols_vol.sort(key=lambda x: x['volume'], reverse=True)
        target_symbols = symbols_vol[:limit_coins]
        
        # 4. Fetch Klines and Calculate Indicators
        results = []
        from engine.indicators import stoch_rsi, macd, ema_ribbon, detect_demand_compression
        import concurrent.futures
        
        def process_symbol(item):
            sym = item['symbol']
            try:
                matches = []
                for cond in conditions:
                    tf = cond.get("timeframe", "15m")
                    rsi_p = int(cond.get("rsi_p") or 14)
                    stoch_p = int(cond.get("stoch_p") or 14)
                    k_smooth = int(cond.get("k_smooth") or 3)
                    d_smooth = int(cond.get("d_smooth") or 3)
                    macd_filter = cond.get("macd_cross", "")
                    structure_filter = cond.get("structure", "ANY")
                    
                    srsi_min_raw = cond.get("srsi_k_min")
                    srsi_max_raw = cond.get("srsi_k_max")
                    srsi_min = float(srsi_min_raw) if srsi_min_raw not in [None, ""] else None
                    srsi_max = float(srsi_max_raw) if srsi_max_raw not in [None, ""] else None

                    klines = get_klines(sym, tf, 250)
                    if not klines or len(klines) < 35: return None
                    closes = [float(k[4]) for k in klines]
                    
                    # Apply Structural Filter
                    if structure_filter == "TRENDING":
                        # Check Choppy Zone (gap <= 0.1%)
                        ribbon = ema_ribbon(closes, [8, 21])
                        if ribbon.get(8) and ribbon.get(21):
                            gap = abs(ribbon[8] - ribbon[21]) / ribbon[21] * 100
                            if gap <= 0.1: return None # Discard choppy
                            
                    elif structure_filter == "SPRING":
                        # Use custom omni_laws logic: Bandwidth < 8% and ATR ratio < 0.7
                        comp = detect_demand_compression(klines, [8, 21, 34, 55])
                        if comp.get("bandwidth_pct", 100) >= 8.0 or comp.get("atr_ratio", 1.0) >= 0.7:
                            return None
                    
                    # Calc SRSI
                    k, d = stoch_rsi(closes, rsi_p, stoch_p, k_smooth, d_smooth)
                    
                    # Calc MACD
                    m = macd(closes)
                    
                    # Apply Filters
                    if srsi_min is not None and k < srsi_min: return None
                    if srsi_max is not None and k > srsi_max: return None
                    
                    if macd_filter:
                        if macd_filter == "CROSS_UP" and m.get("cross") != "CROSS_UP": return None
                        if macd_filter == "CROSS_DN" and m.get("cross") != "CROSS_DN": return None
                        
                    matches.append({
                        "tf": tf,
                        "srsi_k": k,
                        "srsi_d": d,
                        "macd_cross": m.get("cross"),
                        "macd_hist": m.get("hist"),
                        "structure": structure_filter
                    })
                    
                item['matches'] = matches
                return item
            except Exception as e:
                print(f"[HUNT] Error processing {sym}: {e}")
                return None

        # ThreadPool to fetch faster (I/O bound)
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(process_symbol, item) for item in target_symbols]
            for future in concurrent.futures.as_completed(futures):
                res = future.result()
                if res:
                    results.append(res)
                    
        # Sort results by volume
        results.sort(key=lambda x: x['volume'], reverse=True)
        
        return jsonify({
            "success": True,
            "count": len(results),
            "scanned": len(target_symbols),
            "results": results
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)}), 500


# ── AWACS Compatibility API ──────────────────────────────────────────────────

USER_SETTINGS_PATH = os.path.join(os.path.dirname(__file__), "scratch", "user_settings.json")

def get_user_settings():
    if os.path.exists(USER_SETTINGS_PATH):
        try:
            with open(USER_SETTINGS_PATH, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_user_settings(settings):
    os.makedirs(os.path.dirname(USER_SETTINGS_PATH), exist_ok=True)
    with open(USER_SETTINGS_PATH, "w") as f:
        json.dump(settings, f)

@app.route("/api/user-settings", methods=["GET", "POST"])
def api_user_settings():
    if request.method == "POST":
        data = request.get_json()
        settings = get_user_settings()
        settings.update(data)
        save_user_settings(settings)
        return jsonify({"status": "success"})
    return jsonify(get_user_settings())

@app.route("/api/ai-proxy", methods=["POST"])
def api_ai_proxy():
    """Proxy for Gemini AI requests from AWACS."""
    try:
        data = request.get_json()
        parts = data.get("parts", [])
        is_json = data.get("isJsonOutput", True)
        
        settings = get_user_settings()
        api_key = settings.get("geminiApiKey") or _GEMINI_KEY_DEFAULT
        
        if not api_key:
            return jsonify({"error": "Gemini API Key not found. Please configure in AWACS settings."}), 400
            
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{_GEMINI_MODEL}:generateContent?key={api_key}"
        
        payload = {
            "contents": [{"role": "user", "parts": parts}]
        }
        if is_json:
            payload["generationConfig"] = {"response_mime_type": "application/json"}
            
        resp = requests.post(url, json=payload, timeout=30)
        
        if resp.status_code == 200:
            return jsonify(resp.json()), 200
            
        # Fallback Lapis 2: Groq Llama 3.3
        from config import GROQ_KEYS, OPENROUTER_KEYS
        prompt_text = parts[0]["text"] if parts and isinstance(parts[0], dict) and "text" in parts[0] else str(parts)
        
        if GROQ_KEYS:
            try:
                g_url = "https://api.groq.com/openai/v1/chat/completions"
                g_payload = {
                    "model": "llama-3.3-70b-versatile",
                    "messages": [{"role": "user", "content": prompt_text}],
                    "temperature": 0.2
                }
                if is_json: g_payload["response_format"] = {"type": "json_object"}
                for g_key in GROQ_KEYS:
                    r = requests.post(g_url, headers={"Authorization": f"Bearer {g_key}", "Content-Type": "application/json"}, json=g_payload, timeout=30)
                    if r.status_code == 200:
                        content = r.json().get("choices", [{}])[0].get("message", {}).get("content", "{}")
                        return jsonify({"candidates": [{"content": {"parts": [{"text": content}]}}]}), 200
            except:
                pass
                
        # Fallback Lapis 3: OpenRouter Llama 3.3
        if OPENROUTER_KEYS:
            try:
                o_url = "https://openrouter.ai/api/v1/chat/completions"
                o_payload = {
                    "model": "meta-llama/llama-3.3-70b-instruct:free",
                    "messages": [{"role": "user", "content": prompt_text}],
                    "temperature": 0.2
                }
                for o_key in OPENROUTER_KEYS:
                    r = requests.post(o_url, headers={"Authorization": f"Bearer {o_key}", "Content-Type": "application/json"}, json=o_payload, timeout=30)
                    if r.status_code == 200:
                        content = r.json().get("choices", [{}])[0].get("message", {}).get("content", "{}")
                        return jsonify({"candidates": [{"content": {"parts": [{"text": content}]}}]}), 200
            except:
                pass
                
        return jsonify(resp.json()), resp.status_code
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/proxy-request", methods=["POST"])
def api_proxy_request():
    """Generic proxy for AWACS (Binance, CoinGecko, etc.)"""
    try:
        data = request.get_json()
        url = data.get("url")
        method = data.get("method", "GET")
        headers = data.get("headers", {})
        body = data.get("body")
        
        if not url:
            return jsonify({"error": "No URL provided"}), 400
            
        # Security: Only allow specific domains
        allowed_domains = ["binance.com", "coingecko.com", "geckoterminal.com", "tradingview.com"]
        if not any(domain in url for domain in allowed_domains):
            return jsonify({"error": "Domain not allowed"}), 403
            
        resp = requests.request(
            method=method,
            url=url,
            headers=headers,
            json=body if method != "GET" else None,
            timeout=10
        )
        return resp.text, resp.status_code
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/gemini", methods=["POST"])
def api_gemini():
    """On-demand Gemini AI analysis. POST {symbol: str, mode: str (optional), key: str (optional)}"""
    body       = request.get_json(silent=True) or {}
    symbol     = body.get("symbol", DEFAULT_SYMBOL).upper()
    mode       = body.get("mode") # if present, it's an OMNI request
    api_key    = body.get("key") or GEMINI_API_KEY

    if not api_key:
        return jsonify({"error": "Gemini API key required."}), 400

    if mode:
        # ── OMNI CONTEXT ──
        try:
            # CRITICAL: Must use is_background=True to avoid hijacking _active_symbol (Footprint reset bug)
            snapshot = get_omni_api_data(symbol, mode, is_background=True)
            if "error" in snapshot: raise Exception(snapshot["error"])
        except Exception as e:
            return jsonify({"error": f"Failed to get Omni data: {e}"}), 500
    else:
        # ── SNIPER CONTEXT ──
        snapshot = get_cached(f"sniper_{symbol}")
        if not snapshot:
            try:
                snapshot = build_sniper_payload(symbol)
                set_cached(f"sniper_{symbol}", snapshot)
            except Exception as e:
                return jsonify({"error": f"Failed to build payload: {e}"}), 500

    result = gemini_analysis(api_key, symbol, snapshot)
    return jsonify(result)

def get_openwrt_hardware():
    stats = {"load": "0.00", "temp": "N/A", "memUsed": "0MB", "memTotal": "0MB", "memPercent": 0, "diskPercent": 0}
    try:
        with open("/proc/loadavg", "r") as f: stats["load"] = f.read().split(" ")[0]
    except: pass
    try:
        temp_paths = ["/sys/class/thermal/thermal_zone0/temp", "/sys/devices/virtual/thermal/thermal_zone0/temp"]
        for p in temp_paths:
            if os.path.exists(p):
                with open(p, "r") as f:
                    t = float(f.read().strip())
                    if t > 1000: t = t/1000.0
                    stats["temp"] = f"{round(t, 1)}°C"
                break
    except: pass
    try:
        with open("/proc/meminfo", "r") as f:
            lines = f.readlines()
            mt = mf = ma = 0
            for line in lines:
                if line.startswith("MemTotal:"): mt = int(line.split()[1])
                elif line.startswith("MemFree:"): mf = int(line.split()[1])
                elif line.startswith("MemAvailable:"): ma = int(line.split()[1])
            if ma == 0: ma = mf
            mu = mt - ma
            stats["memTotal"] = f"{int(mt/1024)}MB"
            stats["memUsed"] = f"{int(mu/1024)}MB"
            stats["memPercent"] = int((mu/mt)*100) if mt > 0 else 0
    except: pass
    try:
        # Check bot disk usage
        statvfs = os.statvfs('/mnt/mmcblk2p4')
        total = statvfs.f_frsize * statvfs.f_blocks
        free = statvfs.f_frsize * statvfs.f_bfree
        stats["diskPercent"] = int(((total - free) / total) * 100) if total > 0 else 0
    except: pass
    return stats

@app.route("/api/system")
def api_system():
    hw = get_openwrt_hardware()
    hw["ts"] = int(time.time())
    hw["active_signals"] = sum(1 for sym in _alert_state if _alert_state[sym].get("active"))
    try:
        coins = load_watched_symbols()
        hw["omni_coins"] = len(coins)
        hw["omni_weight"] = len(coins) * 10  # ~10 weight per min per coin (REST payload + WS overhead)
        hw["omni_ws"] = len(coins)  # 1 multiplexed WS connection per coin
        
        # Sniper engine calculates SUPPORTED_SYMBOLS background warmer
        hw["sniper_coins"] = len(SUPPORTED_SYMBOLS)
        hw["sniper_weight"] = len(SUPPORTED_SYMBOLS) * 5  # ~5 weight per min per coin (REST klines)
        
        hw["total_weight"] = hw["omni_weight"] + hw["sniper_weight"]
    except:
        hw["omni_coins"] = 0
        hw["omni_weight"] = 0
        hw["omni_ws"] = 0
        hw["sniper_coins"] = 0
        hw["sniper_weight"] = 0
        hw["total_weight"] = 0
    return jsonify(hw)

@app.route("/api/system/logs")
def api_system_logs():
    import subprocess
    try:
        # Strip ANSI codes and get last 40 lines
        # pm2 logs --nostream usually includes ANSI codes, we can just return it and parse frontend,
        # or use env NO_COLOR=1 
        import os
        env = os.environ.copy()
        env["NO_COLOR"] = "1"
        out = subprocess.check_output(
            ["pm2", "logs", "--nostream", "--lines", "40"], 
            stderr=subprocess.STDOUT, 
            timeout=5,
            env=env
        )
        return jsonify({"logs": out.decode("utf-8", errors="ignore")})
    except Exception as e:
        return jsonify({"error": str(e)})

@app.route("/terminal")
def page_terminal():
    return render_template("terminal.html")



@app.route("/api/premove-scan")
def api_premove_scan():
    """Pre-Move Hunter — scans for coins about to explode."""
    tf = request.args.get('tf', '1h')
    mode = request.args.get('mode', 'shit') # normal or shit
    min_vol = float(request.args.get('min_vol', 0))  # USDT volume floor
    
    if tf not in ('15m', '1h', '4h', '1d'):
        tf = '1h'
    
    try:
        # All modes are BACKGROUND now, we use cache only to keep it fast and prevent JS race condition
        data = scan_premove(tf, ignore_cache=False, only_cache=True, mode=mode, min_vol=min_vol)
        status = 'ready' if data or _premove_hit(tf, mode) else 'warming'
        
        return jsonify({
            'results': data, 
            'tf': tf, 
            'mode': mode,
            'status': status,
            'ts': int(time.time() * 1000)
        })
    except Exception as e:
        return jsonify({'error': str(e), 'results': []}), 500





@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "service": "immortal_sniper",
        "port": PORT,
        "symbols": list(SUPPORTED_SYMBOLS.keys()),
        "ts": int(time.time()),
    })


# ── JOURNAL FORENSIC ──────────────────────────────────────────────────────────
@app.route("/journal_pro")
def journal_pro_page():
    return render_template("journal_pro.html")

@app.route("/api/journal/v2/stats")
def journal_v2_stats():
    import sqlite3
    db_path = os.path.join(os.path.dirname(__file__), "journal_pro.db")
    if not os.path.exists(db_path):
        return jsonify({"error": "Database not found. Please sync first."}), 404
        
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Filtering logic
        symbol = request.args.get('symbol', '')
        start_date = request.args.get('start', '2000-01-01')
        end_date = request.args.get('end', '2100-01-01')
        
        query = "SELECT SUM(total_pnl), SUM(trade_count), SUM(win_count) FROM daily_pnl WHERE date >= ? AND date <= ?"
        params = [start_date, end_date]
        
        cursor.execute(query, params)
        row = cursor.fetchone()
        total_pnl = row[0] or 0
        trade_count = row[1] or 0
        win_count = row[2] or 0
        
        win_rate = (win_count / trade_count * 100) if trade_count > 0 else 0
        
        conn.close()
        return jsonify({
            "total_pnl": round(total_pnl, 2),
            "trade_count": trade_count,
            "win_rate": round(win_rate, 2),
            "profit_factor": 0
        })
    except Exception as e:
        print(f"❌ [JOURNAL_API] Stats Error: {str(e)}")
        return jsonify({
            "total_pnl": 0,
            "trade_count": 0,
            "win_rate": 0,
            "profit_factor": 0
        }), 200

@app.route("/api/journal/v2/calendar")
def journal_v2_calendar():
    import sqlite3
    db_path = os.path.join(os.path.dirname(__file__), "journal_pro.db")
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT date, total_pnl, trade_count FROM daily_pnl ORDER BY date DESC LIMIT 31")
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return jsonify(rows)
    except Exception as e:
        print(f"❌ [JOURNAL_API] Calendar Error: {str(e)}")
        return jsonify([]), 200

@app.route("/api/journal/v2/trades")
def journal_v2_trades():
    import sqlite3
    db_path = os.path.join(os.path.dirname(__file__), "journal_pro.db")
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        symbol = request.args.get('symbol', '')
        query = "SELECT * FROM trades"
        params = []
        if symbol:
            query += " WHERE symbol LIKE ?"
            params.append(f"%{symbol}%")
            
        query += " ORDER BY timestamp DESC LIMIT 100"
        
        cursor.execute(query, params)
        rows = [dict(r) for r in cursor.fetchall()]
        conn.close()
        return jsonify(rows)
    except Exception as e:
        print(f"❌ [JOURNAL_API] Trades Error: {str(e)}")
        return jsonify([]), 200

@app.route("/api/journal/sync_pro", methods=["POST"])
def journal_sync_pro():
    import subprocess
    script_path = os.path.join(os.path.dirname(__file__), "utils", "binance_sync_pro.py")
    try:
        subprocess.Popen([sys.executable, script_path], cwd=os.path.dirname(os.path.dirname(__file__)))
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 200


# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    init_watchlist()
    
    print("=" * 60)
    print("  IMMORTAL SNIPER DASHBOARD — v1.1")
    print(f"  Port      : {PORT}")
    print(f"  Symbols   : {', '.join(SUPPORTED_SYMBOLS.keys())}")
    print(f"  Data Dir  : {DATA_DIR}")
    print(f"  Cache TTL : {CACHE_TTL}s (warm every {WARM_INTERVAL}s)")
    print(f"  Gemini    : {'✅ Configured' if GEMINI_API_KEY else '⚠️  Not set (optional)'}")
    print("  Terminal  : tail -f data/logs/...")
    print(f"  Omni Log  : {', '.join(load_watched_symbols())} every {OMNI_LOG_INTERVAL}s → {LOGS_DIR}")
    print("──────────────────────────────────────────────────")

    # Start Telegram Polling Thread
    # tele_bot.start_polling(_telegram_handler) # [FIX] Disabled to prevent Telegram API polling conflict with Hermes Gateway
    start_warmer()        # 🔥 pre-warm semua koin di background
    start_omni_logger()   # 📊 Omni signal logger (UI-independent, background)
    start_premove_daemon() # Diaktifkan kembali tanpa Gemini AI (pure technical alert)
    app.run(host=HOST, port=PORT, debug=False, threaded=True)
