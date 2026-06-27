"""
btc_macro.py — BTC Macro Analysis Module
==========================================
BTC sebagai:
1. Macro filter sebelum entry altcoin (confluence check)
2. Target trading sendiri (jika symbol = BTCUSDT)

Key dari Pippin Master Plan:
- EMA233 1W = Holy Grail macro filter
- EMA200 1D = institutional trend
- USDT Dominance trend
- BTC Dominance (altcoin season indicator)
- Correlation: BTC dump → alt dump 2-3x lebih keras
"""

import urllib.request
import json
import time
from .indicators import (
    ema_ribbon, stoch_rsi, stoch_rsi_signal, macd, rsi_latest, ribbon_alignment
)
from .sr_zones import load_history
from .macro_usdt import get_usdt_dominance

BASE = "https://fapi.binance.com"

_cache: dict = {}

def _fetch(url: str, ttl: int = 60) -> any:
    now = time.time()
    if url in _cache:
        data, ts = _cache[url]
        if now - ts < ttl:
            return data
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode())
        _cache[url] = (data, now)
        return data
    except Exception:
        return None


def _get_klines_rest(symbol: str, interval: str, limit: int = 300) -> list:
    """Fetch klines dari Binance REST — fallback jika tidak ada SQLite/JSON history."""
    url = f"{BASE}/fapi/v1/klines?symbol={symbol}&interval={interval}&limit={limit}"
    data = _fetch(url, ttl=120)
    return data if isinstance(data, list) else []


def get_market_dominance() -> dict:
    """
    Fetch USDT Dominance + BTC Dominance dari CoinGecko (free, no API key).
    Fetch Fear & Greed Index dari alternative.me (free, no API key).
    Cache 5 menit agar tidak abuse free tier.
    """
    result = {
        "usdt_dominance": None,
        "btc_dominance": None,
        "total_mcap_chg_24h": None,
        "fear_greed_value": None,
        "fear_greed_label": None,
    }

    # ── CoinGecko Global ──────────────────────────────────────────────────────
    cg_url = "https://api.coingecko.com/api/v3/global"
    cg = _fetch(cg_url, ttl=300)  # 5 min cache
    if cg and "data" in cg:
        d = cg["data"]
        pct = d.get("market_cap_percentage", {})
        
        # SSOT: Pull USDT Dominance directly from the macro_usdt background daemon
        macro_usdt_data = get_usdt_dominance()
        result["usdt_dominance"]    = round(macro_usdt_data["value"], 2) if macro_usdt_data["value"] > 0 else round(pct.get("usdt", 0), 2)
        
        result["btc_dominance"]     = round(pct.get("btc",  0), 2)
        result["total_mcap_chg_24h"]= round(d.get("market_cap_change_percentage_24h_usd", 0), 2)

    # ── Fear & Greed Index (alternative.me) ───────────────────────────────────
    fng_url = "https://api.alternative.me/fng/?limit=1"
    fng = _fetch(fng_url, ttl=3600)  # 1 hour cache
    if fng and fng.get("data"):
        entry = fng["data"][0]
        result["fear_greed_value"] = int(entry.get("value", 50))
        result["fear_greed_label"] = entry.get("value_classification", "Neutral")

    return result


def btc_macro_analysis() -> dict:
    """
    Full BTC macro snapshot.
    Cek kondisi BTC sebelum entry APAPUN — filter utama dari master plan.
    """
    symbol = "BTCUSDT"

    # ── Load historical data: SQLite/JSON first, then REST fallback ───────────
    klines_1w  = load_history(symbol, "1w") or _get_klines_rest(symbol, "1w", 300)
    klines_1d  = load_history(symbol, "1d") or _get_klines_rest(symbol, "1d", 300)
    klines_4h  = load_history(symbol, "4h") or _get_klines_rest(symbol, "4h", 300)
    klines_1h  = load_history(symbol, "1h") or _get_klines_rest(symbol, "1h", 200)

    # ── Current Price ─────────────────────────────────────────────────────────
    ticker = _fetch(f"{BASE}/fapi/v1/ticker/24hr?symbol={symbol}", ttl=10)
    if ticker:
        current_price = float(ticker["lastPrice"])
        chg_24h = float(ticker["priceChangePercent"])
        high_24h = float(ticker["highPrice"])
        low_24h  = float(ticker["lowPrice"])
        vol_24h  = float(ticker["quoteVolume"])
    else:
        current_price = chg_24h = high_24h = low_24h = vol_24h = 0

    # ── EMA Structure ─────────────────────────────────────────────────────────
    ema_1w_result  = {}
    ema_1d_result  = {}
    ema_4h_result  = {}

    if klines_1w:
        closes_1w = [float(k[4]) for k in klines_1w]
        # Weekly key EMAs from master plan
        ema_1w_result = ema_ribbon(closes_1w, [13, 21, 55, 89, 144, 200, 233])

    if klines_1d:
        closes_1d = [float(k[4]) for k in klines_1d]
        ema_1d_result = ema_ribbon(closes_1d, [8, 21, 55, 89, 200])

    if klines_4h:
        closes_4h = [float(k[4]) for k in klines_4h]
        ema_4h_result = ema_ribbon(closes_4h, [8, 21, 55, 89, 200])

    # ── EMA233 Weekly — HOLY GRAIL from master plan ───────────────────────────
    ema233_1w = ema_1w_result.get(233)
    ema200_1d = ema_1d_result.get(200)
    ema89_4h  = ema_4h_result.get(89)
    ema55_4h  = ema_4h_result.get(55)

    # BTC above EMA233 1W = macro bull = safe for altcoin long
    macro_bull = current_price > ema233_1w if ema233_1w else None
    inst_bull  = current_price > ema200_1d if ema200_1d else None  # Institutional trend

    # ── SRSI Multi-TF ─────────────────────────────────────────────────────────
    btc_srsi = {}
    for tf_name, kl in [("4h", klines_4h), ("1d", klines_1d), ("1w", klines_1w)]:
        if kl:
            closes = [float(k[4]) for k in kl]
            k_val, d_val = stoch_rsi(closes)
            btc_srsi[tf_name] = stoch_rsi_signal(k_val, d_val)

    # ── MACD Daily ────────────────────────────────────────────────────────────
    btc_macd_1d = {}
    if klines_1d:
        closes_1d = [float(k[4]) for k in klines_1d]
        btc_macd_1d = macd(closes_1d)

    # ── RSI Daily ─────────────────────────────────────────────────────────────
    btc_rsi_1d = None
    if klines_1d:
        btc_rsi_1d = rsi_latest([float(k[4]) for k in klines_1d])

    # ── Funding Rate BTC ──────────────────────────────────────────────────────
    pr = _fetch(f"{BASE}/fapi/v1/premiumIndex?symbol={symbol}", ttl=30)
    btc_funding = float(pr.get("lastFundingRate", 0)) * 100 if pr else 0

    # ── Open Interest BTC ─────────────────────────────────────────────────────
    oi_data = _fetch(f"{BASE}/fapi/v1/openInterest?symbol={symbol}", ttl=30)
    btc_oi  = float(oi_data.get("openInterest", 0)) * current_price if oi_data else 0

    # ── Market Dominance + Fear & Greed ───────────────────────────────────────
    dom = get_market_dominance()
    usdt_d = dom["usdt_dominance"]
    btc_d  = dom["btc_dominance"]
    fg_val = dom["fear_greed_value"]
    fg_lbl = dom["fear_greed_label"]

    conf_score = 0
    conf_max   = 0
    conf_items = []

    # 1. EMA233 1W (most critical — from master plan)
    conf_max += 3
    if macro_bull is True:
        conf_score += 3
        conf_items.append("✅ BTC ATAS EMA233 Weekly (Macro Bull)")
    elif macro_bull is False:
        conf_items.append("❌ BTC BAWAH EMA233 Weekly (Macro Bear — CAUTION on altcoin long!)")
    else:
        conf_items.append("⚪ EMA233 Weekly: data tidak cukup")

    # 2. EMA200 Daily (institutional)
    conf_max += 2
    if inst_bull is True:
        conf_score += 2
        conf_items.append("✅ BTC ATAS EMA200 Daily (Institutional Bull)")
    elif inst_bull is False:
        conf_items.append("❌ BTC BAWAH EMA200 Daily (Institutional Bear)")
    else:
        conf_items.append("⚪ EMA200 Daily: data tidak cukup")

    # 3. BTC SRSI 4H
    conf_max += 2
    if btc_srsi.get("4h"):
        k4 = btc_srsi["4h"]["k"]
        if k4 < 20:
            conf_score += 2
            conf_items.append(f"✅ BTC SRSI 4H OVERSOLD (K={k4}) — bounce imminent")
        elif k4 > 80:
            conf_items.append(f"⚠️ BTC SRSI 4H OVERBOUGHT (K={k4}) — tunggu pullback dulu")
        else:
            conf_score += 1
            conf_items.append(f"⚪ BTC SRSI 4H Neutral (K={k4})")

    # 4. BTC MACD Daily cross
    conf_max += 1
    if btc_macd_1d.get("cross") == "CROSS_UP":
        conf_score += 1
        conf_items.append("✅ BTC MACD Daily BULLISH CROSS — momentum baru!")
    elif btc_macd_1d.get("bullish"):
        conf_score += 0.5
        conf_items.append("⚪ BTC MACD Daily Bullish (no fresh cross)")

    # 5. BTC Funding
    conf_max += 1
    if btc_funding < -0.03:
        conf_score += 1
        conf_items.append(f"✅ BTC Funding NEGATIF ({btc_funding:.3f}%) — fear zone, opportunity")
    elif btc_funding > 0.10:
        conf_items.append(f"⚠️ BTC Funding TINGGI ({btc_funding:.3f}%) — market overcrowded long")
    else:
        conf_score += 0.5
        conf_items.append(f"⚪ BTC Funding Neutral ({btc_funding:.3f}%)")

    # 6. USDT Dominance (from CoinGecko)
    conf_max += 1
    if usdt_d is not None:
        if usdt_d > 9:
            conf_items.append(f"❌ USDT.D TINGGI ({usdt_d}%) — uang kabur ke cash, macro bearish")
        elif usdt_d > 7:
            conf_score += 0.5
            conf_items.append(f"⚠️ USDT.D Elevated ({usdt_d}%) — sedikit risk-off")
        else:
            conf_score += 1
            conf_items.append(f"✅ USDT.D Rendah ({usdt_d}%) — uang di pasar, risk-on")
    else:
        conf_score += 0.5
        conf_items.append("⚪ USDT.D: data tidak tersedia")

    # 7. Fear & Greed
    conf_max += 1
    if fg_val is not None:
        if fg_val <= 25:  # Extreme Fear
            conf_score += 1
            conf_items.append(f"✅ Fear & Greed: {fg_val} ({fg_lbl}) — zona fear = peluang entry")
        elif fg_val >= 75:  # Extreme Greed
            conf_items.append(f"⚠️ Fear & Greed: {fg_val} ({fg_lbl}) — euforia, hati-hati FOMO")
        else:
            conf_score += 0.5
            conf_items.append(f"⚪ Fear & Greed: {fg_val} ({fg_lbl})")
    else:
        conf_score += 0.5
        conf_items.append("⚪ Fear & Greed: data tidak tersedia")

    conf_pct = round(conf_score / conf_max * 100, 0) if conf_max > 0 else 0

    # ── Overall BTC Verdict for Altcoin Entry ─────────────────────────────────
    if conf_pct >= 80:
        macro_verdict = "GREEN_LIGHT"
        macro_msg     = "BTC kondisi SANGAT BAIK — entry altcoin AMAN."
    elif conf_pct >= 60:
        macro_verdict = "YELLOW_LIGHT"
        macro_msg     = "BTC kondisi CUKUP — entry altcoin dengan SIZE LEBIH KECIL."
    elif conf_pct >= 40:
        macro_verdict = "CAUTION"
        macro_msg     = "BTC kondisi CAMPURAN — TUNDA entry altcoin, wait for clarity."
    else:
        macro_verdict = "RED_LIGHT"
        macro_msg     = "BTC kondisi LEMAH/BEARISH — JANGAN entry altcoin baru! Tunggu."

    # ── Drawdown from ATH ─────────────────────────────────────────────────────
    btc_ath = max(float(k[2]) for k in klines_1d) if klines_1d else current_price
    drawdown_from_ath = round((btc_ath - current_price) / btc_ath * 100, 1) if btc_ath else 0

    return {
        "symbol": "BTCUSDT",
        "price": current_price,
        "chg_24h": round(chg_24h, 2),
        "high_24h": high_24h,
        "low_24h": low_24h,
        "vol_24h_usdt": round(vol_24h, 0),
        "ath": round(btc_ath, 2),
        "drawdown_from_ath_pct": drawdown_from_ath,
        "ema233_1w": round(ema233_1w, 2) if ema233_1w else None,
        "ema200_1d": round(ema200_1d, 2) if ema200_1d else None,
        "ema89_4h":  round(ema89_4h, 2)  if ema89_4h  else None,
        "above_ema233_1w": macro_bull,
        "above_ema200_1d": inst_bull,
        "srsi": btc_srsi,
        "macd_1d": btc_macd_1d,
        "rsi_1d": btc_rsi_1d,
        "funding": round(btc_funding, 4),
        "oi_usd": round(btc_oi, 0),
        "macro_confluence_score": conf_score,
        "macro_confluence_max": conf_max,
        "macro_confluence_pct": conf_pct,
        "macro_verdict": macro_verdict,
        "macro_msg": macro_msg,
        "confluence_items": conf_items,
        "ema_1w": {str(p): round(v, 2) for p, v in ema_1w_result.items() if v},
        "ema_1d": {str(p): round(v, 2) for p, v in ema_1d_result.items() if v},
        # Market Dominance
        "usdt_dominance":     usdt_d,
        "btc_dominance":      btc_d,
        "total_mcap_chg_24h": dom["total_mcap_chg_24h"],
        "fear_greed_value":   fg_val,
        "fear_greed_label":   fg_lbl,
    }
