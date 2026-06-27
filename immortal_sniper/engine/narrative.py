"""
narrative.py — Battle Narrative Engine
========================================
Menghasilkan narasi taktis dari data forensik.
Rule-based (selalu available) + Gemini AI (on-demand only).

Semua output berdasarkan data — BUKAN opini atau mental math.
Per catatan master plan: AI wajib jujur, realistis, bukan cuma bikin senang.
"""

import urllib.request
import urllib.error
import json


# ─── UMR Confluence Scoring (8 Pillars dari Master Plan) ─────────────────────
def compute_confluence_score(
    symbol: str,
    current_price: float,
    srsi_data: dict,       # {tf: {k, d, zone, signal}}
    ema_ribbon: dict,      # {"8": val, "21": val, ...}
    orderbook: dict,       # {ratio_5pct, state}
    taker: dict,           # {last, state}
    oi: dict,              # {chg_1h, signal}
    funding: float,        # rate %
    ls_ratio: dict,        # {long_pct, signal}
    btc_macro: dict,       # {macro_verdict, macro_confluence_pct}
    volume_data: dict,     # {ratio, is_climax, is_thin}
    fake_move: dict,       # {verdict, score}
    macd_data: dict = None,# {15m/1h/4h/1d: {hist_last_3}}
    climax_data: dict = None,
) -> dict:
    """
    UMR Strategy 8-Pillar scoring.
    Returns score 0-100 + entry signal + individual pillar scores.
    """
    pillars = {}
    total   = 0
    max_total = 0

    # ── PILLAR 1: SRSI Multi-TF Screener (Max 25pts) ───────────────────────
    srsi_score = 0
    srsi_max   = 0
    tf_weights = {"1w": 8, "1d": 8, "4h": 5, "1h": 2, "15m": 2}

    srsi_reasons = []
    for tf, weight in tf_weights.items():
        srsi_max += weight
        data = srsi_data.get(tf)
        if not data:
            srsi_reasons.append(f"{tf.upper()}: no data")
            continue
        k = data.get("k", 50)
        signal = data.get("signal", "")
        if k <= 20:
            srsi_score += weight
            srsi_reasons.append(f"{tf.upper()}: K={k:.0f} ✅ oversold")
        elif k <= 30:
            srsi_score += weight * 0.5
            srsi_reasons.append(f"{tf.upper()}: K={k:.0f} ⚠️ near oversold")
        elif signal == "GOLDEN_CROSS_FROM_BOTTOM":
            srsi_score += weight
            srsi_reasons.append(f"{tf.upper()}: K={k:.0f} ✅ golden cross")
        elif "BULLISH" in data.get("cross", ""):
            srsi_score += weight * 0.3
            srsi_reasons.append(f"{tf.upper()}: K={k:.0f} ⚠️ bullish cross")
        else:
            srsi_reasons.append(f"{tf.upper()}: K={k:.0f} ❌ neutral/overbought")

    pillars["P1_SRSI"] = {
        "score": round(srsi_score, 1),
        "max": srsi_max,
        "label": "SRSI Multi-TF Oversold",
        "reason": " | ".join(srsi_reasons)
    }
    total += srsi_score
    max_total += srsi_max

    # ── PILLAR 2: EMA Ribbon Position (Max 15pts) ───────────────────────────
    ema_score = 0
    ema_max   = 15
    if ema_ribbon and current_price:
        valid_emas = [v for v in ema_ribbon.values() if v and isinstance(v, (int, float))]
        if valid_emas:
            below_count = sum(1 for v in valid_emas if current_price < v)
            below_ratio = below_count / len(valid_emas)
            ema_score = round(below_ratio * ema_max, 1)

    ema_reason = f"Harga di bawah {below_count if ema_ribbon else 0}/{len(valid_emas) if (ema_ribbon and valid_emas) else 0} EMA. Makin banyak = makin dalam = makin bagus untuk UMR entry."
    pillars["P2_EMA"] = {
        "score": ema_score,
        "max": ema_max,
        "label": "EMA Ribbon (Fully Below = Max Score for UMR Entry)",
        "reason": ema_reason
    }
    total += ema_score
    max_total += ema_max

    # ── PILLAR 3: Order Flow Forensics (Max 15pts) ──────────────────────────
    of_score = 0
    of_max   = 15

    ob_state = orderbook.get("state", "NEUTRAL")
    t_state  = taker.get("state", "NEUTRAL")
    t_last   = taker.get("last", 1.0)
    ob_ratio = orderbook.get("ratio_5pct", 1.0)

    if ob_state == "STRONG_BID":    of_score += 5
    elif ob_state == "BID_DOM":     of_score += 3
    elif ob_state == "STRONG_ASK":  of_score -= 2

    if t_state == "BUYER_AGGRESSIVE": of_score += 5
    elif t_state == "BUYER_DOM":      of_score += 3
    elif t_state == "SELLER_AGGRESSIVE": of_score -= 3

    oi_sig = oi.get("signal", "")
    oi_1h  = oi.get("chg_1h", 0)
    if oi_sig == "FRESH_LONGS":            of_score += 3
    elif oi_sig == "SHORT_SQUEEZE_SETUP":  of_score += 2
    elif oi_sig == "DELEVERAGING":         of_score -= 2

    of_score = max(0, min(of_max, of_score))
    of_reason = f"OB: {ob_state} (ratio {ob_ratio:.2f}) | Taker: {t_last:.2f} ({t_state}) | OI 1H: {oi_1h:+.1f}% ({oi_sig})"
    pillars["P3_ORDER_FLOW"] = {
        "score": of_score,
        "max": of_max,
        "label": "Order Flow Forensics",
        "reason": of_reason
    }
    total += of_score
    max_total += of_max

    # ── PILLAR 4: Volume Profile (Max 10pts) ────────────────────────────────
    vol_score = 0
    vol_max   = 10
    vol_reason = "no data"
    if volume_data:
        v_ratio = volume_data.get("ratio", 1)
        if climax_data and climax_data.get("is_selling_climax"):
            vol_score = 10
            vol_reason = f"SELLING CLIMAX (Drop {climax_data.get('drop_pct',0):.1f}%, Vol {v_ratio:.1f}x) — capitulation signal, smart money menyerap panic!"
        elif volume_data.get("is_climax"):
            vol_score = 8
            vol_reason = f"Volume Spike ({v_ratio:.1f}x avg) — indikasi aktivitas bandar."
        elif v_ratio > 1.5:
            vol_score = 7
            vol_reason = f"Volume {v_ratio:.1f}x di atas rata-rata — strong interest"
        elif v_ratio > 1.0:
            vol_score = 4
            vol_reason = f"Volume {v_ratio:.1f}x — above average"
        elif v_ratio < 0.3:
            vol_score = 5
            vol_reason = f"Volume TIPIS ({v_ratio:.1f}x) — coiling, pre-pump setup"
        else:
            vol_reason = f"Volume {v_ratio:.1f}x — normal"

    pillars["P4_VOLUME"] = {
        "score": vol_score,
        "max": vol_max,
        "label": "Volume Profile",
        "reason": vol_reason
    }
    total += vol_score
    max_total += vol_max

    # ── PILLAR 5: Sentiment (Funding + L/S) (Max 15pts) ─────────────────────
    sent_score = 0
    sent_max   = 15

    ls_sig  = ls_ratio.get("signal", "BALANCED")
    ls_long = ls_ratio.get("long_pct", 50)
    if funding < -0.10:
        sent_score += 8
        sent_reason_f = f"Funding {funding:.3f}% (EKSTREM NEG) ✔ fear max = best entry!"
    elif funding < -0.03:
        sent_score += 6
        sent_reason_f = f"Funding {funding:.3f}% (negatif kuat) ✔"
    elif funding < 0:
        sent_score += 3
        sent_reason_f = f"Funding {funding:.3f}% (negatif mild) ⚠️"
    elif funding < 0.05:
        sent_score += 1
        sent_reason_f = f"Funding {funding:.3f}% (neutral)"
    elif funding > 0.30:
        sent_score -= 3
        sent_reason_f = f"Funding {funding:.3f}% (EUFORIA!) ❌"
    else:
        sent_reason_f = f"Funding {funding:.3f}% (positif)"

    if ls_sig == "SHORT_SQUEEZE_SETUP":
        sent_score += 5
        sent_reason_ls = f"L/S: {ls_long:.0f}% long (squeeze setup) ✔"
    elif ls_sig == "SHORT_DOMINANT":
        sent_score += 3
        sent_reason_ls = f"L/S: {ls_long:.0f}% long (shorts dominant) ⚠️"
    elif ls_sig == "LONG_OVERCROWDED":
        sent_score -= 2
        sent_reason_ls = f"L/S: {ls_long:.0f}% long (overcrowded!) ❌"
    else:
        sent_reason_ls = f"L/S: {ls_long:.0f}% long (balanced)"

    sent_score = max(0, min(sent_max, sent_score))
    pillars["P5_SENTIMENT"] = {
        "score": sent_score,
        "max": sent_max,
        "label": "Sentiment (Funding + L/S)",
        "reason": f"{sent_reason_f} | {sent_reason_ls}"
    }
    total += sent_score
    max_total += sent_max

    # ── PILLAR 6: BTC Macro Alignment (Max 10pts) ────────────────────────────
    mac_score = 0
    mac_max   = 10
    verdict   = btc_macro.get("macro_verdict", "")
    btc_pct   = btc_macro.get("macro_confluence_pct", 0)
    if verdict == "GREEN_LIGHT":    mac_score = 10
    elif verdict == "YELLOW_LIGHT": mac_score = 6
    elif verdict == "CAUTION":      mac_score = 3
    elif verdict == "RED_LIGHT":    mac_score = 0

    mac_reason = f"BTC confluence: {btc_pct:.0f}% ({verdict}). {'Aman entry altcoin.' if mac_score >= 6 else 'BTC lemah — tunda entry altcoin!'}"
    pillars["P6_BTC_MACRO"] = {
        "score": mac_score,
        "max": mac_max,
        "label": "BTC Macro Alignment",
        "reason": mac_reason
    }
    total += mac_score
    max_total += mac_max

    # ── PILLAR 7: Fake Move Filter (Max 5pts — bonus/penalty) ───────────────
    fake_score = 0
    fake_max   = 5
    fake_mv    = fake_move.get("verdict", "ORGANIC")
    fake_vol   = fake_move.get("vol_ratio", 1.0)
    fake_move3 = fake_move.get("move_3c_pct", 0)
    if "FAKE" not in fake_mv and "DISTRIBUTION" not in fake_mv:
        fake_score = 5
        fake_reason = f"Verdict: {fake_mv}. Volume {fake_vol:.1f}x, move {fake_move3:+.1f}% — sinyal organik."
    elif "SUSPICIOUS" in fake_mv:
        fake_score = 2
        fake_reason = f"Verdict: {fake_mv}. Beberapa sinyal mencurigakan — hati-hati."
    else:
        fake_score = 0
        fake_reason = f"Verdict: {fake_mv}. Indikasi FAKE — jangan entry ikut momentum ini!"

    pillars["P7_FAKE_FILTER"] = {
        "score": fake_score,
        "max": fake_max,
        "label": "Fake Move Filter",
        "reason": fake_reason
    }
    total += fake_score
    max_total += fake_max

    # ── PILLAR 8: Weekend/Liquidity Context (Max 5pts) ──────────────────────
    ctx_score = 5
    ctx_max   = 5
    is_wknd = fake_move.get("is_weekend", False)
    if is_wknd and volume_data.get("ratio", 1) < 0.4:
        ctx_score = 0
        ctx_reason = "Weekend + volume tipis — manipulasi tinggi, jangan entry!"
    elif is_wknd:
        ctx_score = 2
        ctx_reason = "Weekend — likuiditas berkurang, hati-hati."
    else:
        ctx_reason = "Weekday normal — likuiditas penuh."

    pillars["P8_CONTEXT"] = {
        "score": ctx_score,
        "max": ctx_max,
        "label": "Liquidity Context (Weekend/Normal)",
        "reason": ctx_reason
    }
    total += ctx_score
    max_total += ctx_max

    # ── PILLAR 9: MTF MACD Momentum (Max 15pts) ─────────────────────────────
    macd_score = 0
    macd_max = 15
    macd_reason = "No data"
    if macd_data:
        m15 = macd_data.get("15m", {}).get("hist_last_3", [])
        m1h = macd_data.get("1h", {}).get("hist_last_3", [])
        m4h = macd_data.get("4h", {}).get("hist_last_3", [])
        m1d = macd_data.get("1d", {}).get("hist_last_3", [])

        # Helpers to read curl
        def is_curl_up(h):
            if len(h) < 2: return False
            return h[-1] > h[-2] and h[-1] < 0 # red bars getting shorter
        def is_heavy_dump(h):
            if len(h) < 2: return False
            return h[-1] < h[-2] and h[-1] < 0 # red bars getting deeper

        if is_heavy_dump(m1d) or is_heavy_dump(m4h):
            macd_score = -20
            macd_reason = "ANCHOR 1D/4H HEAVY DUMPING (Pisau Jatuh). Tahan entry!"
        elif is_curl_up(m4h) and is_curl_up(m1h):
            macd_score = 15
            macd_reason = "4H & 1H Early Bullish Curl (Seller exhausted) ✔"
        elif is_curl_up(m1h):
            macd_score = 10
            macd_reason = "1H Early Bullish Curl. Tunggu trigger 15M."
        elif is_heavy_dump(m1h):
            macd_score = -10
            macd_reason = "1H Dumping (Rawan koreksi). Tahan."
        else:
            macd_score = 5
            macd_reason = "MACD Momentum Normal/Mixed"

    pillars["P9_MACD_MOMENTUM"] = {
        "score": macd_score,
        "max": macd_max,
        "label": "MTF MACD Momentum Anti-Lag",
        "reason": macd_reason
    }
    total += macd_score
    max_total += macd_max

    # ── Entry Signal (from total score) ──────────────────────────────────────
    pct = round(total / max_total * 100, 0) if max_total > 0 else 0
    # Clamping pct to 0 - 100 logically
    if pct > 100: pct = 100
    if pct < 0: pct = 0

    if pct >= 80:
        signal = "FIRE"
        signal_color = "#00ff88"
        signal_msg   = "SEMUA KONFLUENSI ALIGN — ENTRY DIBENARKAN! Size normal."
        action_needed = "Pasang limit order di S1 SEKARANG. Size: normal (bukan DCA dulu)."
    elif pct >= 65:
        signal = "READY"
        signal_color = "#ffd700"
        signal_msg   = "Setup kuat terbentuk. Tunggu trigger 15M (SRSI cross dari bawah 20)."
        action_needed = "Set alarm. Siapkan limit order di S1. Jangan market buy."
    elif pct >= 45:
        signal = "STANDBY"
        signal_color = "#ff8800"
        signal_msg   = "Kondisi CAMPURAN. Standby — jangan entry dulu. Tunggu lebih banyak konfirmasi."
        action_needed = "Tidak ada aksi. Pantau saja. Cek pillar mana yang masih merah."
    else:
        signal = "HOLD_FIRE"
        signal_color = "#ff4444"
        signal_msg   = "KONDISI TIDAK MENDUKUNG ENTRY. TAHAN. Risiko dump > peluang gain."
        action_needed = "Cash is position. Jangan entry apapun sekarang."

    return {
        "symbol": symbol,
        "signal": signal,
        "signal_color": signal_color,
        "signal_msg": signal_msg,
        "action_needed": action_needed,
        "score_total": round(total, 1),
        "score_max": max_total,
        "score_pct": pct,
        "pillars": pillars,
    }


# ─── Rule-Based Battle Narrative ──────────────────────────────────────────────
def build_narrative(
    symbol: str,
    current_price: float,
    chg_24h: float,
    confluence: dict,
    srsi_data: dict,
    btc_macro: dict,
    fake_move: dict,
    entry_zones: dict,
    exit_targets: dict,
    funding: float,
    taker: dict,
    oi: dict,
    whale: dict,
    dump_alert_data: dict,
) -> dict:
    """
    Tactical Brief — compact 3-field synthesis.
    WHY: dominant reason behind signal.
    ACTION: clear directive.
    WATCH: trigger that changes thesis.
    Zero data repetition — pure interpretation.
    """
    signal = confluence.get("signal", "HOLD_FIRE")
    score  = confluence.get("score_pct", 0)

    # ── Data extraction ────────────────────────────────────────────────────
    btc_v       = btc_macro.get("macro_verdict", "UNKNOWN")
    btc_price   = btc_macro.get("price", 0)
    dump_level  = dump_alert_data.get("level", "CLEAR")
    dump_alerts = dump_alert_data.get("alerts", [])
    fake_verdict= fake_move.get("verdict", "ORGANIC")
    taker_state = taker.get("state", "NEUTRAL")
    taker_trend = taker.get("trend", "STABLE")
    oi_chg1h    = oi.get("chg_1h", 0)

    # SRSI summary across TFs
    overbought_tfs, oversold_tfs = [], []
    for tf in ["4h", "1d", "1h", "1w", "15m"]:
        d = srsi_data.get(tf)
        if not d:
            continue
        zone = d.get("zone", "NEUTRAL")
        k    = d.get("k", 50)
        if zone == "OVERBOUGHT":
            overbought_tfs.append(f"{tf.upper()}(K={k:.0f})")
        elif zone == "OVERSOLD":
            oversold_tfs.append(f"{tf.upper()}(K={k:.0f})")

    # S1 entry for directive
    s1       = entry_zones.get("S1") or {}
    s1_price = s1.get("price")
    s1_dist  = s1.get("dist_pct", 0)

    # ── WHY ────────────────────────────────────────────────────────────────
    why_parts = []

    if symbol != "BTCUSDT":
        if btc_v == "RED_LIGHT":
            why_parts.append(
                f"BTC macro merah (${btc_price:,.0f} di bawah EMA233 Weekly) — "
                f"fondasi macro tidak aman, altcoin long berisiko tinggi."
            )
        elif btc_v == "GREEN_LIGHT":
            why_parts.append(f"BTC macro hijau — fondasi aman untuk altcoin long.")
        elif btc_v in ("YELLOW_LIGHT", "CAUTION"):
            why_parts.append(f"BTC macro {btc_v.replace('_', ' ').lower()} — "
                             f"fondasi belum solid, hati-hati sizing.")

    if overbought_tfs:
        why_parts.append(
            f"SRSI jenuh beli di {', '.join(overbought_tfs[:2])} — "
            f"momentum exhausted, koreksi teknikal sangat mungkin."
        )
    elif oversold_tfs:
        why_parts.append(
            f"SRSI oversold di {', '.join(oversold_tfs[:2])} — "
            f"tekanan jual ekstrem, potensi reversal mulai terbentuk."
        )
    else:
        why_parts.append("SRSI netral lintas TF — belum ada sinyal directional yang dominan.")

    if dump_level == "CAPITULATION":
        why_parts.append("🟢 SELLING CLIMAX / CAPITULATION terdeteksi — smart money menyapu likuiditas dari kepanikan retail.")
    elif dump_level in ("CAUTION", "WARNING", "DANGER", "HIGH", "CRITICAL") and dump_alerts:
        why_parts.append(f"Dump risk {dump_level}: {dump_alerts[0]}")

    if taker_state == "BUYER_AGGRESSIVE" and oi_chg1h < 0:
        why_parts.append(
            f"Paradoks: buyer agresif tapi OI turun {oi_chg1h:+.2f}% — "
            f"kemungkinan short covering bukan akumulasi organik."
        )
    elif taker_trend == "FALLING" and signal not in ("FIRE", "READY"):
        why_parts.append("Taker flow melemah — tekanan beli mulai kering.")

    if fake_verdict == "SUSPICIOUS":
        why_parts.append("⚠️ Pergerakan memiliki karakteristik pump yang mencurigakan.")
    elif fake_verdict == "FAKE":
        why_parts.append("🚨 Fake move terdeteksi — kemungkinan jebakan likuiditas!")

    why_text = " ".join(why_parts) or \
        "Kondisi konsolidasi. Belum ada tekanan dominan yang teridentifikasi."

    # ── ACTION ─────────────────────────────────────────────────────────────
    s1_str = f"${'$'+f'{s1_price:,.8g}' if s1_price else 'support terdekat'}"
    if signal == "FIRE":
        action_text = (
            f"ENTRY SEKARANG — limit di S1 {s1_str}. "
            f"TP parsial T1→T2, sisakan runner 20-30%."
        )
    elif signal == "READY":
        action_text = (
            f"STANDBY — pasang limit di S1 {s1_str} "
            f"({s1_dist:.1f}% di bawah harga). "
            f"Tunggu SRSI 15M golden cross dari bawah 20, atau volume spike 1.5x."
        )
    elif signal == "STANDBY":
        action_text = (
            f"TUNGGU — belum saatnya. "
            f"{'Pantau S1 $'+f'{s1_price:,.8g}' if s1_price else 'Pantau support'} "
            f"sebagai area masuk potensial. Jika bounce dan hold → upgrade ke READY."
        )
    else:
        action_text = (
            "HOLD FIRE — risiko > peluang. Cash is position. "
            "Tidak ada trade yang justified saat ini."
        )

    # ── WATCH ─────────────────────────────────────────────────────────────
    watch_parts = []
    if btc_v in ("RED_LIGHT", "CAUTION") and symbol != "BTCUSDT":
        watch_parts.append(
            "BTC close di atas EMA233 Weekly 2 candle berurutan "
            "→ macro filter upgrade ke YELLOW/GREEN."
        )
    if overbought_tfs:
        tf_label = overbought_tfs[0].split("(")[0]
        watch_parts.append(
            f"SRSI {tf_label} turun dan cross di bawah 70 "
            f"→ overbought relief, risiko koreksi berkurang."
        )
    elif oversold_tfs:
        tf_label = oversold_tfs[0].split("(")[0]
        watch_parts.append(
            f"SRSI {tf_label} golden cross dari bawah 20 "
            f"→ reversal terkonfirmasi, signal jadi READY/FIRE."
        )
    elif s1_price:
        watch_parts.append(
            f"Harga test S1 ${s1_price:,.8g} dan hold dengan volume "
            f"→ setup menjadi READY."
        )
    if dump_level in ("CAUTION", "WARNING"):
        watch_parts.append(
            "SRSI 4H turun ke bawah 85 + OI stabil → dump risk clear."
        )
    if not watch_parts:
        watch_parts.append(
            "Skor menembus 65% dengan 2 pillar merah berubah → signal upgrade ke READY."
        )

    watch_text = " | ".join(watch_parts[:2])

    return {
        "signal": signal,
        "score_pct": score,
        "brief": {
            "why":    why_text,
            "action": action_text,
            "watch":  watch_text,
        },
        "narrative": f"{why_text}\n\n{action_text}\n\n{watch_text}",
    }



def _funding_label(rate: float) -> str:
    if rate < -0.10: return "🟢 EKSTREM NEGATIF — ZONA FEAR MAKSIMUM = ENTRY TERBAIK!"
    if rate < -0.03: return "🟢 Negatif kuat — shorts yang bayar"
    if rate < 0:     return "🟢 Sedikit negatif — mild bullish"
    if rate < 0.05:  return "⚪ Netral"
    if rate < 0.10:  return "🟡 Positif — longs mulai bayar"
    if rate < 0.30:  return "🔴 Tinggi — pasar overcrowded long"
    return "🔴 EKSTREM POSITIF — EUFORIA! RED FLAG!"


# ─── Gemini AI (On-Demand Only) ───────────────────────────────────────────────
# ─── Gemini AI (On-Demand Only) ───────────────────────────────────────────────
def gemini_analysis(
    api_key: str = None,
    symbol: str = "BTCUSDT",
    forensic_snapshot: dict = None,
) -> dict:
    """
    Call Gemini AI untuk analisis mendalam berbasis data forensik sniper & omni.
    """
    import requests
    import time
    from config import GEMINI_MODEL, GEMINI_API_KEYS as CONFIG_KEYS, GEMINI_API_KEY as SINGLE_KEY
    
    keys = CONFIG_KEYS if (CONFIG_KEYS and len(CONFIG_KEYS) > 0) else [SINGLE_KEY or api_key]
    if not any(keys):
        return {"error": "Semua Gemini API key belum dikonfigurasi", "analysis": None}

    is_omni = "auto_mode" in forensic_snapshot          # omni_engine returns 'auto_mode', sniper returns 'mode'
    mode    = forensic_snapshot.get("auto_mode", forensic_snapshot.get("mode", "LONG"))
    price = forensic_snapshot.get("price", 0) or 0
    sym_label = forensic_snapshot.get("symbol", symbol).replace("USDT", "")

    # ── Ekstrak Data SRSI ─────────────────────────────────────────────────────
    srsi = forensic_snapshot.get("srsi", {}) or {}
    srsi_tfs = ["15m", "1h", "4h", "1d", "1w"] if not is_omni else ["15m", "1h", "4h", "1d"]
    # srsi.get(tf) bisa berupa dict — format K/D/zone secara eksplisit
    srsi_parts = []
    for tf in srsi_tfs:
        d = srsi.get(tf)
        if not d:
            continue
        if isinstance(d, dict):
            srsi_parts.append(f"{tf.upper()}: K={d.get('k', 0):.1f} D={d.get('d', 0):.1f} [{d.get('zone', '?')}]")
        else:
            srsi_parts.append(f"{tf.upper()}: {d}")
    srsi_text = " | ".join(srsi_parts) or "N/A"

    # ── Ekstrak Data Forensik ─────────────────────────────────────────────────
    # fund di payload sniper adalah dict {rate, label} — ekstrak rate-nya
    fund_raw = forensic_snapshot.get("funding", 0)
    fund = fund_raw.get("rate", 0) if isinstance(fund_raw, dict) else (fund_raw or 0)
    oi = forensic_snapshot.get("oi", {}) or {}
    oi_chg = oi.get("chg_1h") or 0
    oi_sig = oi.get("signal", "N/A")
    # Adapt to different snapshot formats
    if is_omni:
        taker = forensic_snapshot.get("taker_ratio", 1.0)
        cvd = forensic_snapshot.get("cvd", 0)
    else:
        taker = (forensic_snapshot.get("taker", {}) or {}).get("last", 1.0)
        cvd = "N/A"
    
    ls_ratio = (forensic_snapshot.get("ls_ratio", {}) or {}).get("ratio", "N/A")

    # ── Omni Specific: Grid 2 & Tension ───────────────────────────────────────
    grid_text = ""
    if is_omni:
        actual = forensic_snapshot.get("grid_actual", {}).get("15m", {})
        hist   = forensic_snapshot.get("grid_hist",   {}).get("15m", {})
        tensions = []
        for p in [89, 144, 233, 610]:
            act_v  = actual.get(str(p), 0)
            hist_v = hist.get(str(p), 0)
            if hist_v != 0:
                ratio = abs(act_v) / abs(hist_v)
                tensions.append(f"  EMA{p}: {act_v:+.2f}% vs limit {hist_v:+.1f}% [tension {ratio:.2f}x]")
        grid_text = "\n".join(tensions)

    # ── Build Prompt ──────────────────────────────────────────────────────────
    def _fmt(px): return f"${px:,.6g}"

    if is_omni:
        # ── Extract rich OMNI telemetry ────────────────────────────────────────
        is_tembak  = forensic_snapshot.get("is_tembak", False)
        is_para    = forensic_snapshot.get("is_parabolic", False)
        is_toxic   = forensic_snapshot.get("is_toxic", False)
        dna_profile= forensic_snapshot.get("dna_profile", "ORGANIC")
        is_cap     = forensic_snapshot.get("is_omni_capitulation", False)
        tension    = forensic_snapshot.get("max_tension", 0)
        str_str    = forensic_snapshot.get("structural_strength", False)
        srsi_exh   = forensic_snapshot.get("srsi_exhausted", False)
        entry_z    = forensic_snapshot.get("retest_zone", [0, 0])
        target_px  = forensic_snapshot.get("target_mean", 0)
        tgt_label  = forensic_snapshot.get("target_label", "?")
        sl_px      = forensic_snapshot.get("retest_sl", 0)
        fuel_pct   = forensic_snapshot.get("mean_fuel_pct", 0)
        cvd_vel    = forensic_snapshot.get("cvd_velocity", {})
        cvd_trend  = cvd_vel.get("trend", "LOADING")
        cvd_speed  = cvd_vel.get("velocity", 0)
        wall_pat   = forensic_snapshot.get("wall_pattern", {})
        wall_ptrn  = wall_pat.get("pattern", "CALIBRATING")
        wall_spoof = wall_pat.get("spoof_pct", 0)
        sh_data    = forensic_snapshot.get("stronghold", {}) or {}
        sh         = sh_data.get("stronghold")
        ds         = sh_data.get("deep_support")
        oi_chg     = oi.get("chg_1h",  0)
        oi_sig     = oi.get("signal",  "N/A")
        rvol       = forensic_snapshot.get("rvol", {})
        rvol_5m    = rvol.get("5m", {})
        rvol_15m   = rvol.get("15m", {})
        vol_5m_str  = (f"{rvol_5m.get('vol_str','?')} ({rvol_5m.get('ratio','?')}x {rvol_5m.get('label','')})" if rvol_5m else "N/A")
        vol_15m_str = (f"{rvol_15m.get('vol_str','?')} ({rvol_15m.get('ratio','?')}x {rvol_15m.get('label','')})" if rvol_15m else "N/A")

        # Format numbers
        cvd_abs = abs(cvd) if isinstance(cvd, (int, float)) else 0
        cvd_str = (f"${cvd_abs/1e6:.2f}M" if cvd_abs >= 1e6
                   else f"${cvd_abs/1e3:.1f}K") + (f" (+)" if cvd > 0 else f" (-)")
        entry_str = f"{_fmt(entry_z[0])} – {_fmt(entry_z[1])}"

        # Stronghold text
        if sh and sh_data.get("status") == "READY":
            sh_str = (f"EMA{sh['period']} {sh['tf'].upper()} = {_fmt(sh['ema_price'])} "
                      f"({sh['bounce_rate']}% bounce, -{sh['dist_pct']:.1f}% from price)")
            ds_str = (f"EMA{ds['period']} {ds['tf'].upper()} = {_fmt(ds['ema_price'])} "
                      f"({ds['bounce_rate']}% bounce, -{ds['dist_pct']:.1f}%)" if ds else "None detected")
        else:
            sh_str = ds_str = "Warming up..."

        # Regime flags
        regime = [f"🧬 DNA: {dna_profile}"]
        if is_para:  regime.append("🚀 PARABOLIC")
        if is_toxic: regime.append("☣ HFT-TOXIC")
        if is_cap:   regime.append("⚡ CAPITULATION (tension ≥1.0x)")
        regime_str = " | ".join(regime)

        # v20.1: AIx extraction
        aix_data   = forensic_snapshot.get("aix", {}) or {}
        aix_phase  = aix_data.get("phase", "NEUTRAL")
        aix_ratio  = aix_data.get("ratio", 0)
        aix_active = aix_data.get("active", False)
        aix_gate   = aix_data.get("fire_gate", "")

        # v20.1: Counter Zone extraction
        cz_data    = forensic_snapshot.get("counter_zone", {}) or {}
        cz_active  = cz_data.get("active", False)
        cz_entry   = cz_data.get("entry", 0)
        cz_tp      = cz_data.get("tp", 0)
        cz_sl      = cz_data.get("sl", 0)
        cz_rr      = cz_data.get("rr", 0)
        cz_dir     = cz_data.get("direction", "")

        # v20.1: SL Adaptive
        sl_mult    = forensic_snapshot.get("sl_multiplier", 1.0) or 1.0

        # v20.1: Wyckoff Extraction
        
        wyckoff      = forensic_snapshot.get("wyckoff_phase", "UNKNOWN")

        # Omni signals
        sigs = []
        if is_tembak:  sigs.append("✅ VALIDATED_ENTRY")
        if is_cap:     sigs.append("✅ CAPITULATION")
        if str_str:    sigs.append("✅ STRUCTURAL")
        if srsi_exh:   sigs.append("⚠️ SRSI_EXHAUSTED")

        if not sigs:   sigs.append("❌ No active signal")
        sig_str = " | ".join(sigs)

        taker_lbl = ("BUYERS DOMINAN" if taker > 1.15
                     else "SELLER DOMINAN" if taker < 0.85
                     else "NETRAL")

        # Counter Zone text
        cz_text = "Tidak aktif"
        if cz_active:
            cz_text = (f"AKTIF ({cz_dir}) — Entry: {_fmt(cz_entry)}, "
                       f"TP: {_fmt(cz_tp)}, SL: {_fmt(cz_sl)}, R:R: {cz_rr:.1f}x")

        # AIx text
        aix_text = f"{aix_phase}"
        if aix_active:
            aix_text += f" (ratio: {aix_ratio:.2f})"
        if aix_gate:
            aix_text += f" [FIRE Gate: {aix_gate}]"

        # SL multiplier label
        sl_label = ("⚡ WIDE" if sl_mult > 1.2 else "🎯 TIGHT" if sl_mult < 0.8 else "NORMAL")

        telemetry_text = f"""=== OMNI PREDATOR v20.1 — TACTICAL SNAPSHOT ===
Aset   : {sym_label}/USDT  |  Mode : AUTO:{mode}
Harga  : {_fmt(price)}
Regime : {regime_str}
Wyckoff: {wyckoff}

--- ENTRY / EXIT ZONES ---
Entry Zone  : {entry_str}
Target (TP) : {_fmt(target_px)}  [{tgt_label}]  ({fuel_pct:+.1f}% dari harga)
Stop Loss   : {_fmt(sl_px)}  [SL Adaptive: {sl_mult:.2f}x {sl_label}]

--- STRONGHOLD (EMA paling sering di-bounce, data-driven) ---
Primary   : {sh_str}
Secondary : {ds_str}

--- COUNTER-TREND BOUNCE ZONE (v20.1) ---
Status: {cz_text}
SRSI 4H: {srsi.get('4h', 'N/A')}  (Zone aktif jika <10 atau >90)

--- SRSI MULTI-TIMEFRAME ---
{srsi_text}
Active Signals: {sig_str}

--- GRID TENSION (15M actual vs historical max) ---
{grid_text or 'N/A'}

--- ABSORPTION INDEX (AIx) ---
Phase: {aix_text}
Active: {aix_active}  |  FIRE Gate: {aix_gate or 'NONE'}

--- LIQUIDITY FORENSICS ---
CVD         : {cvd_str}   Velocity: {cvd_trend} ({cvd_speed:+,.0f}/min)
Taker Ratio : {taker:.2f}x  [{taker_lbl}]
Funding     : {fund:.4f}%  |  OI 1H: {oi_chg:+.1f}% ({oi_sig})
Wall Intel  : {wall_ptrn}  ({wall_spoof}% spoof rate dalam window terakhir)
VOL 5M      : {vol_5m_str}
VOL 15M     : {vol_15m_str}"""

    else:
        # ── UMR SNIPER PROMPT ─────────────────────────────────────
        engine_name = "UMR SNIPER"
        telemetry_text = f"""### TACTICAL ANALYSIS: {engine_name} ###
Symbol: {sym_label}/USDT | Mode: {mode}
Current Price: ${_fmt(price)}

[TECHNICAL & MATRIX]
SRSI Matrix: {srsi_text}
[EMA POSITION]
N/A

[LIQUIDITY FORENSICS]
Funding: {fund:.4f}% | OI 1H: {oi_chg:+.1f}% ({oi_sig})
Taker Ratio: {taker:.2f} | CVD: {cvd if isinstance(cvd, (int, float)) else 'N/A'} | L/S: {ls_ratio}"""

    import concurrent.futures
    import json
    import time
    import requests
    from config import GEMINI_MODEL, GEMINI_API_KEYS as CONFIG_KEYS, GEMINI_API_KEY as SINGLE_KEY, GROQ_KEYS, OPENROUTER_KEYS

    prompt_tech = """Kamu adalah Technical Analyst (The Sniper) di sebuah Quant Hedge Fund.
KARAKTER: Kejam, dingin, 100% berbasis probabilitas matematis. Dilarang menggunakan bahasa Inggris dalam deskripsi, WAJIB Bahasa Indonesia.
TUGAS: Fokus absolut ke price-action, divergensi SRSI, deteksi trap (failed breakout), orderbook spoofing, dan konfirmasi EMA. Abaikan data makro.
ATURAN: Jika ada indikasi jebakan likuiditas, turunkan tactical_strength secara drastis.
Output WAJIB JSON:
{
  "directional_bias": "LONG | SHORT | NEUTRAL",
  "tactical_strength": 85,
  "key_levels_detected": ["Support/Resist terdekat"],
  "tech_rationale": "Justifikasi teknikal maksimal 3 kalimat dalam Bahasa Indonesia yang tajam dan analitis."
}"""

    prompt_risk = """Kamu adalah Risk / Macro Analyst (The Shield) di Quant Hedge Fund.
KARAKTER: Paranoid ekstrim, benci risiko, fokus pada proteksi modal. WAJIB Bahasa Indonesia.
TUGAS: Evaluasi USDT.D, Funding Rates, CVD, taker ratio, dan spoofing orderbook.
ATURAN: Jika ada anomali (taker ratio sangat jomplang, volume tipis, spoofing tinggi, funding rate ekstrem), WAJIB flag CRITICAL dan berikan rekomendasi BLOCK. Modal harus dilindungi dari manipulasi.
Output WAJIB JSON:
{
  "macro_threat_level": "LOW | MEDIUM | CRITICAL",
  "liquidity_risk_flag": "SAFE | TOXIC_SQUEEZE | LOW_DENSITY",
  "veto_recommendation": "PASS | BLOCK",
  "risk_rationale": "Justifikasi paranoid maksimal 3 kalimat dalam Bahasa Indonesia."
}"""

    def call_agent(sys_prompt, telemetry):
        def extract_json(text):
            text = text.replace("```json", "").replace("```", "").strip()
            start = text.find('{')
            end = text.rfind('}')
            if start != -1 and end != -1:
                return text[start:end+1]
            return text

        keys = CONFIG_KEYS if (CONFIG_KEYS and len(CONFIG_KEYS) > 0) else [SINGLE_KEY or api_key]
        payload = {
            "contents": [{"parts": [{"text": telemetry + "\n\n=== INSTRUKSIMU ===\n" + sys_prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}
        }
        
        # Local proxy call (auto-rolling key)
        try:
            proxy_url = f"http://127.0.0.1:5004/v1beta/models/{GEMINI_MODEL or 'gemini-3-flash-preview'}:generateContent"
            resp = requests.post(proxy_url, json=payload, timeout=15)
            if resp.status_code == 200:
                text = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "{}")
                return extract_json(text)
        except Exception:
            pass
            
        # Fallback direct call
        for current_key in keys:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL or 'gemini-3-flash-preview'}:generateContent?key={current_key}"
                resp = requests.post(url, json=payload, timeout=20)
                if resp.status_code == 200:
                    text = resp.json().get("candidates", [{}])[0].get("content", {}).get("parts", [{}])[0].get("text", "{}")
                    return extract_json(text)
                if resp.status_code in [429, 500, 503]:
                    time.sleep(1.5); continue
                break
            except Exception:
                continue

        # Fallback 2: Groq
        groq_payload = {
            "model": "llama-3.3-70b-versatile",
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": telemetry}
            ],
            "response_format": {"type": "json_object"}
        }
        for g_key in GROQ_KEYS:
            try:
                resp = requests.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={"Authorization": f"Bearer {g_key}"},
                    json=groq_payload,
                    timeout=20
                )
                if resp.status_code == 200:
                    text = resp.json().get("choices", [{}])[0].get("message", {}).get("content", "{}")
                    return extract_json(text)
                if resp.status_code in [429, 500, 503]:
                    time.sleep(1.5); continue
                break
            except Exception:
                continue

        # Fallback 3: OpenRouter (Hanya menggunakan model GRATIS)
        or_payload = {
            "model": "meta-llama/llama-3.3-70b-instruct:free", # Explicitly request the free tier
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": telemetry}
            ]
        }
        for o_key in OPENROUTER_KEYS:
            try:
                resp = requests.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization": f"Bearer {o_key}"},
                    json=or_payload,
                    timeout=20
                )
                if resp.status_code == 200:
                    text = resp.json().get("choices", [{}])[0].get("message", {}).get("content", "{}")
                    return extract_json(text)
                if resp.status_code in [429, 500, 503]:
                    time.sleep(1.5); continue
                break
            except Exception:
                continue

        return '{"error": "Failed"}'

    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        f_tech = executor.submit(call_agent, prompt_tech, telemetry_text)
        f_risk = executor.submit(call_agent, prompt_risk, telemetry_text)
        tech_res = f_tech.result()
        risk_res = f_risk.result()

    prompt_manager = f"""Kamu adalah Head Trader / Manager Agent (The Executioner).
KARAKTER: Fasis terhadap probabilitas. Membenci 'hopium' dan trader retail. WAJIB Bahasa Indonesia.
TUGAS: Eksekutor akhir. Baca output JSON dari Tech Analyst dan Risk Analyst di bawah ini.
ATURAN MUTLAK: Kalau Risk Analyst bilang CRITICAL atau BLOCK, ATAU Tech Analyst memberikan tactical_strength < 50, kamu WAJIB REJECT tanpa toleransi.

--- OUTPUT TECHNICAL ANALYST ---
{tech_res}

--- OUTPUT RISK ANALYST ---
{risk_res}

Output WAJIB JSON:
{{
  "final_verdict": "APPROVE | REJECT",
  "execution_bias": "LONG | SHORT | NONE",
  "confidence_score": 85,
  "manager_summary": "Justifikasi akhir yang brutal, institusional, maksimal 2 kalimat dalam Bahasa Indonesia. Tanpa basa-basi."
}}"""

    manager_res = call_agent(prompt_manager, telemetry_text)

    try:
        try:
            tech_json = json.loads(tech_res)
            if isinstance(tech_json, list): tech_json = tech_json[0] if tech_json else {}
            if not isinstance(tech_json, dict): raise ValueError("Not a dict")
        except: tech_json = {"directional_bias": "ERROR", "tactical_strength": 0, "tech_rationale": tech_res, "key_levels_detected": []}
        
        try:
            risk_json = json.loads(risk_res)
            if isinstance(risk_json, list): risk_json = risk_json[0] if risk_json else {}
            if not isinstance(risk_json, dict): raise ValueError("Not a dict")
        except: risk_json = {"macro_threat_level": "ERROR", "liquidity_risk_flag": "ERROR", "veto_recommendation": "ERROR", "risk_rationale": risk_res}
        
        mgr_json = json.loads(manager_res)
        if isinstance(mgr_json, list): mgr_json = mgr_json[0] if mgr_json else {}
        if not isinstance(mgr_json, dict): mgr_json = {"final_verdict": "ERROR", "manager_summary": manager_res}
        
        # ── DETERMINISTIC VETO OVERRIDE (Audit Finding #7) ──────────────────
        # LLM compliance is probabilistic. These rules are absolute:
        # 1. Risk Analyst BLOCK/CRITICAL → hard REJECT
        # 2. Tech tactical_strength < 50 → hard REJECT
        # 3. Parse errors on agents → hard REJECT (fail-closed)
        _risk_veto = risk_json.get("veto_recommendation") in ("BLOCK", "ERROR")
        _risk_critical = risk_json.get("macro_threat_level") in ("CRITICAL", "ERROR")
        _tech_weak = (tech_json.get("tactical_strength") or 0) < 50
        
        if _risk_veto or _risk_critical or _tech_weak:
            _override_reasons = []
            if _risk_veto: _override_reasons.append(f"Risk VETO={risk_json.get('veto_recommendation')}")
            if _risk_critical: _override_reasons.append(f"Threat={risk_json.get('macro_threat_level')}")
            if _tech_weak: _override_reasons.append(f"TechStrength={tech_json.get('tactical_strength', 0)}")
            
            mgr_json["final_verdict"] = "REJECT"
            mgr_json["confidence_score"] = 0
            mgr_json["_deterministic_override"] = True
            mgr_json["_override_reason"] = " | ".join(_override_reasons)
            mgr_json["manager_summary"] = f"[HARD OVERRIDE] {' | '.join(_override_reasons)}. " + mgr_json.get("manager_summary", "")
        # ────────────────────────────────────────────────────────────────────
        
        bias_color = "🟢" if tech_json.get("directional_bias") == "LONG" else "🔴" if tech_json.get("directional_bias") == "SHORT" else "⚪"
        threat_color = "🔴" if risk_json.get("macro_threat_level") == "CRITICAL" else "🟡" if risk_json.get("macro_threat_level") == "MEDIUM" else "🟢"
        veto_color = "🔴" if mgr_json.get("final_verdict") == "REJECT" else "🟢"
        
        levels = ", ".join(tech_json.get("key_levels_detected", []))
        
        analysis_markdown = f"""## 🏛️ INSTITUTIONAL DEBATE LOG

### 🎯 1. TECHNICAL ANALYST (The Sniper)
- **Bias**: {bias_color} {tech_json.get("directional_bias", "N/A")}
- **Strength**: **{tech_json.get("tactical_strength", 0)}/100**
- **Levels**: {levels}
> *"{tech_json.get("tech_rationale", "")}"*

### 🛡️ 2. RISK ANALYST (The Shield)
- **Threat Level**: {threat_color} {risk_json.get("macro_threat_level", "N/A")}
- **Liquidity**: {risk_json.get("liquidity_risk_flag", "N/A")}
- **Recommendation**: **{risk_json.get("veto_recommendation", "N/A")}**
> *"{risk_json.get("risk_rationale", "")}"*

---

### 👑 3. HEAD TRADER VERDICT
- **Final Decision**: {veto_color} **{mgr_json.get("final_verdict", "N/A")}**
- **Confidence**: **{mgr_json.get("confidence_score", 0)}/100**
- **Execution Bias**: {mgr_json.get("execution_bias", "NONE")}

**Executive Summary:**
> **"{mgr_json.get("manager_summary", "")}"**
"""
        return {"error": None, "analysis": analysis_markdown, "manager_verdict": mgr_json}
    except Exception as e:
        return {"error": None, "analysis": f"**Raw Manager Output:**\n{manager_res}\n\n*Error parsing JSON: {str(e)}*"}
