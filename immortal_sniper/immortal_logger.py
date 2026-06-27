"""
immortal_logger.py — Forensic Analysis Backend (Port 5003)
===========================================================
Separated from core trading backend (port 5002) to prevent:
  - Binance API rate limit contamination
  - SQLite lock contention
  - Flask thread starvation on omni.html

Handles ONLY: Omni Logs, Performance Analytics, FIRE Diagnosis, Gemini Audit

Routes:
  GET  /omni-logs            → omni_logs.html
  GET  /omni-performance     → omni_performance.html
  GET  /api/logs/watchlist   → list watched symbols
  POST /api/logs/watchlist   → add/remove symbol (max 5)
  GET  /api/logs/data        → signal log from SQLite
  GET  /api/omni/performance → aggregate hit-rate analytics
  POST /api/performance-gemini → Gemini AI deep dive
  POST /api/gemini-audit     → per-symbol engine audit
  GET  /api/omni             → PROXY → port 5002 (live telemetry)
  GET  /omni                 → REDIRECT → port 5002
  GET  /market               → REDIRECT → port 5002
"""

import os, sys, json, time, sqlite3

sys.path.insert(0, os.path.dirname(__file__))

try:
    import config as _cfg
    GEMINI_API_KEY  = _cfg.GEMINI_API_KEY
    GEMINI_MODEL    = _cfg.GEMINI_MODEL
    try:
        GEMINI_API_KEYS = _cfg.GEMINI_API_KEYS
    except Exception:
        GEMINI_API_KEYS = [GEMINI_API_KEY]
except Exception:
    GEMINI_API_KEY  = ""
    GEMINI_MODEL    = "gemini-2.0-flash"
    GEMINI_API_KEYS = []

try:
    from flask import Flask, jsonify, request, render_template, redirect
except ImportError:
    print("[ERROR] Flask not installed. Run: pip3 install flask")
    sys.exit(1)

try:
    import requests as _req
except ImportError:
    _req = None

# ── Config ────────────────────────────────────────────────────────────────────
PORT      = 5003
HOST      = "0.0.0.0"
MAIN_PORT = 5002   # core trading backend

BASE_DIR              = os.path.dirname(os.path.abspath(__file__))
LOGS_DIR              = os.path.join(BASE_DIR, "..", "data", "logs")
OMNI_LOG_DB_FILE      = os.path.join(LOGS_DIR, "omni_logs.db")
OMNI_WATCH_FILE       = os.path.join(BASE_DIR, "..", "data", "watched_coins.json")
MAX_WATCHLIST         = 5   # hard cap — >5 coins risks Binance rate limit

os.makedirs(LOGS_DIR, exist_ok=True)

app = Flask(__name__, template_folder="templates")

# ── DB helper ─────────────────────────────────────────────────────────────────
def db_connect():
    con = sqlite3.connect(OMNI_LOG_DB_FILE, timeout=15)
    con.execute("PRAGMA journal_mode=WAL")  # allow concurrent reads alongside writer
    con.row_factory = sqlite3.Row
    return con

# ── Watchlist helpers ─────────────────────────────────────────────────────────
def load_watched_symbols():
    if os.path.exists(OMNI_WATCH_FILE):
        try:
            with open(OMNI_WATCH_FILE, "r") as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    return data
        except Exception:
            pass
    return ["1000PEPEUSDT", "BTCUSDT", "SOLUSDT"]

def save_watched_symbols(symbols):
    # Hard cap — adding too many coins → Binance rate limit
    if len(symbols) > MAX_WATCHLIST:
        symbols = symbols[:MAX_WATCHLIST]
    with open(OMNI_WATCH_FILE, "w") as f:
        json.dump(symbols, f)

# ── Page routes ───────────────────────────────────────────────────────────────
@app.route("/omni-logs")
def page_omni_logs():
    return render_template("omni_logs.html")

@app.route("/omni-performance")
def page_omni_performance():
    return render_template("omni_performance.html")

# ── Redirect main-app pages to port 5002 ──────────────────────────────────────
@app.route("/omni")
def redir_omni():
    return redirect(f"http://192.168.1.100:{MAIN_PORT}/omni")

@app.route("/market")
def redir_market():
    return redirect(f"http://192.168.1.100:{MAIN_PORT}/market")

@app.route("/")
def redir_root():
    return redirect(f"http://192.168.1.100:{MAIN_PORT}/")

@app.route("/manual")
def redir_manual():
    return redirect(f"http://192.168.1.100:{MAIN_PORT}/manual")

@app.route("/terminal")
def redir_terminal():
    return redirect(f"http://192.168.1.100:{MAIN_PORT}/terminal")

# ── Proxy /api/omni → port 5002 (live telemetry for performance page) ─────────
@app.route("/api/omni")
def proxy_api_omni():
    symbol    = request.args.get("symbol", "BTCUSDT").upper()
    srsi_mode = request.args.get("srsi_mode", "standard")
    ehlers_k  = request.args.get("ehlers_k", "3")
    url = f"http://127.0.0.1:{MAIN_PORT}/api/omni?symbol={symbol}&srsi_mode={srsi_mode}&ehlers_k={ehlers_k}"
    try:
        if _req:
            r = _req.get(url, timeout=15)
            return jsonify(r.json())
        else:
            import urllib.request
            with urllib.request.urlopen(url, timeout=15) as resp:
                return jsonify(json.loads(resp.read()))
    except Exception as e:
        return jsonify({"error": f"Proxy error: {e}"}), 502

# ── /api/logs/watchlist ───────────────────────────────────────────────────────
@app.route("/api/logs/watchlist", methods=["GET", "POST"])
def api_logs_watchlist():
    if request.method == "POST":
        data   = request.json or {}
        action = data.get("action")
        symbol = data.get("symbol", "").upper().replace(" ", "")

        if not symbol:
            return jsonify({"error": "Symbol is required"}), 400

        current = load_watched_symbols()
        if action == "add":
            if symbol not in current:
                if len(current) >= MAX_WATCHLIST:
                    return jsonify({
                        "error": f"Watchlist capped at {MAX_WATCHLIST} coins (rate limit protection). "
                                 f"Remove one first.",
                        "symbols": current
                    }), 400
                current.append(symbol)
                save_watched_symbols(current)
        elif action == "remove":
            if symbol in current:
                current.remove(symbol)
                save_watched_symbols(current)

        return jsonify({"success": True, "symbols": current})

    return jsonify({"symbols": load_watched_symbols()})

# ── /api/logs/data ────────────────────────────────────────────────────────────
@app.route("/api/logs/data")
def api_logs_data():
    symbol = request.args.get("symbol", "1000PEPEUSDT").upper()
    try:
        limit = int(request.args.get("limit", 100))
    except (TypeError, ValueError):
        limit = 100

    logs = []
    try:
        con = db_connect()
        cur = con.cursor()
        query = """
            SELECT ts, symbol, price, mode, is_fire, tension, cvd, taker,
                   srsi_15m, srsi_1h, is_parabolic, is_toxic, wall, exhaustion,
                   bid_ask_ratio, wall_spoof_pct, srsi_4h, aix_phase, sl_multiplier,
                   srsi_3m, srsi_5m, flow_divergence, counter_signal
            FROM omni_signals
            WHERE symbol=?
            ORDER BY ts DESC
        """
        if limit > 0:
            query += f" LIMIT {limit}"
        cur.execute(query, (symbol,))
        for r in cur.fetchall():
            record = dict(r)
            record["is_fire"]              = bool(record["is_fire"])
            record["is_parabolic"]         = bool(record["is_parabolic"])
            record["is_toxic"]             = bool(record["is_toxic"])
            record["is_omni_capitulation"] = bool(record["exhaustion"])
            logs.append(record)
        con.close()
    except Exception as e:
        return jsonify({"error": f"DB read failed: {e}"}), 500

    return jsonify({"symbol": symbol, "logs": logs})

# ── /api/omni/performance ─────────────────────────────────────────────────────
@app.route("/api/omni/performance")
def api_omni_performance():
    try:
        con = db_connect()
        cur = con.cursor()

        cur.execute("""
            SELECT ts, symbol, price, mode, is_fire, is_toxic, is_parabolic,
                   flow_divergence, counter_signal, atr_5m, tension, cvd, taker,
                   srsi_15m, srsi_1h, aix_phase
            FROM omni_signals
            WHERE (flow_divergence IS NOT NULL AND flow_divergence != 'NONE')
               OR is_fire = 1
               OR counter_signal IS NOT NULL
            ORDER BY symbol, ts ASC
        """)
        raw_rows = [dict(r) for r in cur.fetchall()]

        cur.execute("SELECT ts, symbol, price FROM omni_signals ORDER BY symbol, ts ASC")
        all_rows = [dict(r) for r in cur.fetchall()]
        con.close()

        price_timeline = {}
        for r in all_rows:
            price_timeline.setdefault(r["symbol"], []).append((r["ts"], r["price"]))

        eval_items = []
        for r in raw_rows:
            if r.get("flow_divergence") and r["flow_divergence"] != "NONE":
                exp = "DOWN" if r["flow_divergence"] == "DISTRIBUTION_DIVERGENCE" else "UP"
                eval_items.append({"source": "DIVERGENCE", "type": r["flow_divergence"], "expect": exp, "row": r})
            if r.get("is_fire") == 1:
                exp = "UP" if r.get("mode") == "LONG" else "DOWN"
                eval_items.append({"source": "VALIDATED_ENTRY", "type": f"VALIDATED {r.get('mode')}", "expect": exp, "row": r})
            if r.get("counter_signal"):
                exp = "UP" if r["counter_signal"] == "SQUEEZE" else "DOWN"
                eval_items.append({"source": "COUNTER", "type": r["counter_signal"], "expect": exp, "row": r})

        summary = {
            "total": 0, "hits": 0, "misses": 0, "pending": 0,
            "VALIDATED_ENTRY": {"total": 0, "hits": 0},
            "DIVERGENCE": {"total": 0, "hits": 0},
            "COUNTER": {"total": 0, "hits": 0}
        }
        results = []
        LOOKFORWARD = 5
        ATR_MULT = 0.5

        for item in eval_items:
            sig       = item["row"]
            sym       = sig["symbol"]
            sig_price = sig["price"]
            sig_ts    = sig["ts"]
            src       = item["source"]
            expect    = item["expect"]

            atr       = sig.get("atr_5m") or 0
            threshold = atr * ATR_MULT if atr > 0 else sig_price * 0.002

            timeline = price_timeline.get(sym, [])
            sig_idx  = next((i for i, (ts, _) in enumerate(timeline) if ts == sig_ts), None)
            if sig_idx is None:
                continue

            future = timeline[sig_idx + 1: sig_idx + 1 + LOOKFORWARD]
            if len(future) < LOOKFORWARD:
                status      = "PENDING"
                miss_reason = ""
                summary["pending"] += 1
            else:
                hit = False
                max_fav = max_adv = 0
                for _, fp in future:
                    move = fp - sig_price
                    if expect == "UP":
                        if move  > max_fav: max_fav =  move
                        if -move > max_adv: max_adv = -move
                        if move >= threshold: hit = True; break
                    else:
                        if -move > max_fav: max_fav = -move
                        if  move > max_adv: max_adv =  move
                        if -move >= threshold: hit = True; break

                miss_reason = ""
                if not hit:
                    if max_adv >= threshold:
                        t_val = sig.get("tension")
                        miss_reason = f"🚂 T:{t_val:.2f}" if t_val else "🚂 Steamrolled"
                    elif max_fav > max_adv:
                        miss_reason = "🐢 Weak"
                    else:
                        miss_reason = "⚖️ Choppy"

                status = "HIT" if hit else "MISS"
                summary["total"] += 1
                if hit:
                    summary["hits"] += 1
                else:
                    summary["misses"] += 1
                summary[src]["total"] += 1
                if hit:
                    summary[src]["hits"] += 1

            results.append({
                "ts": sig_ts, "symbol": sym, "source": src, "type": item["type"],
                "price": sig_price, "atr_5m": atr, "threshold": round(threshold, 8),
                "status": status, "mode": sig.get("mode"),
                "tension": sig.get("tension"), "aix_phase": sig.get("aix_phase"),
                "miss_reason": miss_reason
            })

        def hr(src):
            t = summary[src]["total"]
            return round(summary[src]["hits"] / t * 100, 1) if t > 0 else 0

        hit_rate   = round(summary["hits"] / summary["total"] * 100, 1) if summary["total"] > 0 else 0
        fire_hr    = hr("VALIDATED_ENTRY")
        div_hr     = hr("DIVERGENCE")
        counter_hr = hr("COUNTER")

        advice = []
        if summary["total"] < 100:
            advice.append("⚠️ Sample data keseluruhan masih kurang (<100). Biarkan engine mengumpulkan data sebelum tuning definitif.")
        if summary["VALIDATED_ENTRY"]["total"] >= 5:
            if fire_hr < 60:
                advice.append("🔥 Verdict Keamanan FIRE: BERESIKO TINGGI (Leaking). Akurasi eksekusi master engine di bawah 60%. Perketat filter SRSI/Tension.")
            elif fire_hr >= 75:
                advice.append("🔥 Verdict Keamanan FIRE: LAYAK & SANGAT AMAN. Engine menangkap eksekusi pucuk dengan akurasi tinggi.")
        if summary["DIVERGENCE"]["total"] >= 5 and div_hr < 60:
            advice.append("🪤 Verdict DIVERGENCE (Flow Divergence): Sering memberikan false signal. Filter CVD kurang ketat.")
        if summary["COUNTER"]["total"] >= 5 and counter_hr >= 75:
            advice.append("⚡ Verdict COUNTER Anomaly: Squeeze/Dump beroperasi sempurna melawan arah mode EMA.")
        if not advice and summary["hits"] > summary["misses"]:
            advice.append("✅ Engine performa sangat baik pada rezim market saat ini. Jangan ubah parameter core.")

        return jsonify({
            "hit_rate": hit_rate, "fire_hr": fire_hr,
            "div_hr": div_hr, "counter_hr": counter_hr,
            "summary": summary, "signals": results[-300:],
            "config": {"lookforward": LOOKFORWARD, "atr_multiplier": ATR_MULT},
            "tuning_advice": advice
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ── /api/performance-gemini ───────────────────────────────────────────────────
@app.route("/api/performance-gemini", methods=["POST"])
def api_performance_gemini():
    body          = request.get_json(silent=True) or {}
    keys          = GEMINI_API_KEYS if GEMINI_API_KEYS else [GEMINI_API_KEY]
    if not any(keys):
        return jsonify({"error": "Gemini API key missing"}), 400

    summary       = body.get("summary", {})
    hit_rate      = body.get("hit_rate", 0)
    tuning_advice = body.get("tuning_advice", [])
    live_tele     = body.get("live_telemetry", {})

    live_section = ""
    if live_tele:
        live_section = f"""
- Coins Tracked    : {live_tele.get('coins_tracked', 0)}
- AIx Blocking Now : {live_tele.get('aix_blocking_now', 0)} coins
- Verdict Flips    : {live_tele.get('total_verdict_flips', 0)} (session)
- FD Saturation    : {live_tele.get('fd_saturation_pct', 0)}%
- SL Wide (>1.2x)  : {live_tele.get('sl_wide_count', 0)} coins"""

    prompt = f"""=== OMNI ENGINE v17.8.11 — FORENSIC DEEP DIVE ===

**LIVE DATA TELEMETRY:**
- Total Sinyal Dievaluasi : {summary.get('total', 0)}
- Hit Rate Keseluruhan    : {hit_rate}%
- Hits (Sukses)           : {summary.get('hits', 0)}
- Misses (Gagal)          : {summary.get('misses', 0)}{live_section}

**HARDCODED SYSTEM DIAGNOSTICS:**
{chr(10).join(tuning_advice) if tuning_advice else "Tidak ada anomali terdeteksi oleh rule dasar."}

**ROLE (REQUIRED):**
Kamu adalah Omni Forensic AI (HFT Architect). Analisa performa engine scalping sub-second ini. 
PENTING: JANGAN PERNAH merekomendasikan lagging indicator (seperti menaikkan SRSI > 14 period) atau time-based cooldown (seperti berhenti statis sekian jam). Rekomendasi harus murni berbasis "Phase-Based" (AIx Shift), Volume Delta (CVD), dan Anti-Flicker.

**TASK STRUCTURE:**
1. **MARKET AUDIT:** Evaluasi apakah market sedang trending kuat atau ranging berdasarkan Hit/Miss Ratio dan FD Saturation.
2. **TELEMETRY DIAGNOSIS:** Analisa angka Verdict Flips dan AIx Blocking. Apakah engine mengalami "indecision"?
3. **ACTIONABLE TUNING (omni_engine.py):** Berikan rekomendasi teknikal untuk mengoptimalkan CVD Threshold, Tension Threshold, atau Micro Overheat Shield (SRSI 3m/5m). Tuliskan parameter eksak.
4. **FINAL VERDICT:** Kesimpulan brutal apakah engine siap jalan, butuh tuning, atau bocor (Critical Leakage).

Gunakan bahasa Indonesia. Tone: BRUTAL, MATEMATIS, TEKNIS, NO HOPIUM. Dilarang keras ngasih saran trading manual ala ritel.
"""
    api_key = keys[0]
    url     = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={api_key}"
    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.3}}

    try:
        if _req:
            r   = _req.post(url, json=payload, timeout=20)
            res = r.json()
        else:
            import urllib.request as ureq
            data_bytes = json.dumps(payload).encode()
            req  = ureq.Request(url, data=data_bytes, headers={"Content-Type": "application/json"}, method="POST")
            with ureq.urlopen(req, timeout=20) as resp:
                res = json.loads(resp.read())

        if "candidates" in res:
            text = res["candidates"][0]["content"]["parts"][0]["text"]
            return jsonify({"result": text})
        return jsonify({"error": f"API Error: {res}"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ── /api/gemini-audit ─────────────────────────────────────────────────────────
@app.route("/api/gemini-audit", methods=["POST"])
def api_gemini_audit():
    body   = request.get_json(silent=True) or {}
    symbol = body.get("symbol", "BTCUSDT").upper()
    keys   = GEMINI_API_KEYS if GEMINI_API_KEYS else [GEMINI_API_KEY]
    if not any(keys):
        return jsonify({"error": "Gemini API key not configured"}), 400

    try:
        con = db_connect()
        cur = con.cursor()
        cur.execute("""
            SELECT ts, price, mode, is_fire, tension, cvd, taker,
                   srsi_15m, srsi_1h, srsi_4h, is_parabolic, is_toxic, wall,
                   exhaustion, bid_ask_ratio, wall_spoof_pct, aix_phase, sl_multiplier
            FROM omni_signals WHERE symbol=? ORDER BY ts DESC
        """, (symbol,))
        rows = [dict(r) for r in cur.fetchall()]
        con.close()
    except Exception as e:
        return jsonify({"error": f"DB read failed: {e}"}), 500

    if not rows:
        return jsonify({"error": f"Tidak ada data log untuk {symbol}"}), 404

    rows.reverse()
    total          = len(rows)
    fire_count     = sum(1 for r in rows if r["is_fire"])
    toxic_count    = sum(1 for r in rows if r["is_toxic"])
    parabolic_count= sum(1 for r in rows if r["is_parabolic"])
    modes          = {}
    for r in rows:
        m = r.get("mode", "?")
        modes[m] = modes.get(m, 0) + 1
    mode_str = ", ".join(f"{k}: {v} tick ({v*100//total if total else 0}%)" for k, v in modes.items())

    srsi_1h_vals = [r["srsi_1h"] for r in rows if r.get("srsi_1h") is not None]
    srsi_4h_vals = [r["srsi_4h"] for r in rows if r.get("srsi_4h") is not None]
    srsi_1h_avg  = round(sum(srsi_1h_vals) / len(srsi_1h_vals), 1) if srsi_1h_vals else 0
    srsi_4h_avg  = round(sum(srsi_4h_vals) / len(srsi_4h_vals), 1) if srsi_4h_vals else 0
    aix_acc      = sum(1 for r in rows if r.get("aix_phase") == "ACCUMULATION")
    aix_dist     = sum(1 for r in rows if r.get("aix_phase") == "DISTRIBUTION")
    sl_vals      = [r["sl_multiplier"] for r in rows if r.get("sl_multiplier") is not None]
    sl_avg       = round(sum(sl_vals) / len(sl_vals), 2) if sl_vals else 1.0

    fire_rate_pct = round(fire_count / total * 100, 1) if total else 0
    prompt = f"""=== OMNI ENGINE v17.4 — AUDIT SIGNAL: {symbol} ===
Total Ticks Logged : {total}
Mode Distribution  : {mode_str}
FIRE Rate          : {fire_count} / {total} ({fire_rate_pct}%)
Toxic Ticks        : {toxic_count}
Parabolic Ticks    : {parabolic_count}
SRSI 1H Avg        : {srsi_1h_avg}
SRSI 4H Avg        : {srsi_4h_avg}
AIx Accumulation   : {aix_acc} ticks
AIx Distribution   : {aix_dist} ticks
SL Multiplier Avg  : {sl_avg}x

=== INSTRUKSI ===
Evaluasi kelayakan engine untuk {symbol}. Apakah engine:
1. Terlalu konservatif (FIRE rate <5% = mungkin over-filtering)?
2. Terlalu agresif (FIRE rate >20% = mungkin under-filtering)?
3. AIx bekerja dengan benar (distribution vs accumulation consistent dengan mode)?
4. SL multiplier wajar atau perlu disesuaikan?
Berikan verdict singkat dan langkah tuning konkret jika diperlukan.
Gunakan bahasa Indonesia. Brutal dan teknis. Tidak lebih dari 8 paragraf.
"""
    api_key = keys[0]
    url     = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={api_key}"
    payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.2}}

    try:
        if _req:
            r   = _req.post(url, json=payload, timeout=20)
            res = r.json()
        else:
            import urllib.request as ureq
            data_bytes = json.dumps(payload).encode()
            req  = ureq.Request(url, data=data_bytes, headers={"Content-Type": "application/json"}, method="POST")
            with ureq.urlopen(req, timeout=20) as resp:
                res = json.loads(resp.read())

        if "candidates" in res:
            text = res["candidates"][0]["content"]["parts"][0]["text"]
            return jsonify({"analysis": text})
        return jsonify({"error": str(res)}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ── Health ────────────────────────────────────────────────────────────────────
@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "immortal_logger", "port": PORT})

# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 55)
    print("  IMMORTAL LOGGER — Forensic Analysis Backend")
    print(f"  Port      : {PORT}")
    print(f"  DB        : {OMNI_LOG_DB_FILE}")
    print(f"  Core App  : http://127.0.0.1:{MAIN_PORT}")
    print(f"  Watchlist : {load_watched_symbols()}")
    print(f"  Max List  : {MAX_WATCHLIST} coins (rate limit guard)")
    print("=" * 55)
    app.run(host=HOST, port=PORT, debug=False, threaded=True)
