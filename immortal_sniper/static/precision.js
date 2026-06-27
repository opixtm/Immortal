// Single Source of Truth (SSOT) for Binance Price Precision
// This file replaces ALL hardcoded logic across awacs, sniper, omni, and calc.

window._dynamicDecimals = null;
window._exchangeInfoCache = null;

// Mengambil dan menyimpan seluruh info exchange
window.fetchAssetPrecision = async function(sym) {
    try {
        if (!window._exchangeInfoCache) {
            const res = await fetch("https://fapi.binance.com/fapi/v1/exchangeInfo");
            if (res.ok) {
                const data = await res.json();
                window._exchangeInfoCache = data.symbols;
            }
        }
        
        if (sym && window._exchangeInfoCache) {
            const dec = window.getDecimalFromCache(sym);
            if (dec !== null) {
                window._dynamicDecimals = dec;
                return dec;
            }
        }
    } catch (e) {
        console.error("[PRECISION] Failed to fetch tickSize from exchangeInfo:", e);
    }
    // Fallback trigger jika gagal
    window._dynamicDecimals = null;
    return null;
};

window.getDecimalFromCache = function(sym) {
    if (!window._exchangeInfoCache || !sym) return null;
    const symbolData = window._exchangeInfoCache.find(s => s.symbol === sym);
    if (symbolData && symbolData.filters) {
        const priceFilter = symbolData.filters.find(f => f.filterType === 'PRICE_FILTER');
        if (priceFilter && priceFilter.tickSize) {
            let numStr = String(Number(priceFilter.tickSize));
            if (numStr.includes("e-")) return parseInt(numStr.split("e-")[1]);
            if (numStr.includes(".")) return numStr.split(".")[1].length;
            return 0;
        }
    }
    return null;
};

// Fungsi Universal
window.fmtPrice = function(p, sym) {
  if (p == null || isNaN(p) || p === '') return '—';
  const price = parseFloat(p);
  
  let dec = null;
  // Jika symbol diberikan dan cache tersedia, look up spesifik koin (mendukung Multi-Coin Scanner)
  if (sym && window._exchangeInfoCache) {
      dec = window.getDecimalFromCache(sym);
  }
  // Jika tidak, gunakan global singleton (untuk Omni/Awacs yang hanya pantau 1 koin)
  if (dec === null && window._dynamicDecimals !== null && window._dynamicDecimals !== undefined) {
      dec = window._dynamicDecimals;
  }
  
  // Fallback heuristik jika benar-benar gagal
  if (dec === null) {
    if (price === 0) dec = 2;
    else if (price > 50) dec = 2;
    else if (price > 1) dec = 3;
    else if (price > 0.001) dec = 7;
    else dec = 8;
  }
  
  return price.toLocaleString('en-US', {minimumFractionDigits: dec, maximumFractionDigits: dec});
};

window.getPrecisionForAsset = function(price, sym) {
  let dec = null;
  if (sym && window._exchangeInfoCache) {
      dec = window.getDecimalFromCache(sym);
  }
  if (dec === null && window._dynamicDecimals !== null && window._dynamicDecimals !== undefined) {
      dec = window._dynamicDecimals;
  }
  if (dec !== null) return dec;

  const p = parseFloat(price);
  if (p === 0) return 2;
  if (p > 50) return 2;
  if (p > 1) return 3;
  if (p > 0.001) return 7;
  return 8;
};
