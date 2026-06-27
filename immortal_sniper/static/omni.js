/* ═══════════════════════════════════════════════════════
   omni.js — Omni Sniper Dashboard Engine
   Extracted from omni.html — Architecture Refactor Phase 1
   Version: 19.9.7 | DO NOT edit omni.html script blocks directly
   ═══════════════════════════════════════════════════════ */

/* ── Block 1: System Stats Poller ── */
    setInterval(() => {
        fetch('/api/system').then(r=>r.json()).then(d => {
            const et = document.getElementById('st-temp');
            const em = document.getElementById('st-mem');
            if(et) { et.textContent = d.temp; et.style.color = parseFloat(d.temp)>70 ? 'var(--red)' : 'var(--text2)'; }
            if(em) { em.textContent = d.memPercent + '%'; em.style.color = parseFloat(d.memPercent)>85 ? 'var(--yellow)' : 'var(--text2)'; }
        }).catch(e => console.warn('[SYS] Stats fetch failed:', e.message));
    }, 10000);

/* ── Block 2: Main Engine ── */
// ── CONSTANTS & TUNING PARAMETERS ────────────────────────────────────────────
// TUNING: Sentiment now computed by backend (DNA-aware per coin profile).
// Frontend constants below are for polling/UI behavior only.
// (Constants moved to omni-state.js)

// ── BULLETPROOF RECONNECT v2.0 ──
// (Variables and _backoffDelay moved to omni-state.js)

// ── DATA FINGERPRINT (debounce: skip render when data unchanged) ──
// (Hashes moved to omni-state.js)
// Stale data tracking (overlay removed, keep timestamp for diagnostics)
function _resetStaleTimer() { lastDataTs = Date.now(); }

// ── ARMING STATE (Backend Persisted) ──
// (Initial _armState moved to omni-state.js)

fetch('/api/arming')
  .then(r => r.json())
  .then(data => {
    if (data) {
      // Migration: old boolean adaptiveSRSI → new string srsiMode
      if (data.adaptiveSRSI !== undefined && data.srsiMode === undefined) {
        data.srsiMode = data.adaptiveSRSI ? 'adaptive' : 'standard';
        delete data.adaptiveSRSI;
      }
      _armState = { ..._armState, ...data };
      if (!_armState.ehlersK || typeof _armState.ehlersK !== 'object') _armState.ehlersK = {"1m":3,"3m":3,"5m":3,"15m":3,"1h":3,"4h":3};
      if (!_armState.rsiLen || typeof _armState.rsiLen !== 'object') _armState.rsiLen = {"1m":14,"3m":14,"5m":14,"15m":14,"1h":14,"4h":14,"1d":14};
      if (!_armState.rsiSmaLen || typeof _armState.rsiSmaLen !== 'object') _armState.rsiSmaLen = {"1m":14,"3m":14,"5m":14,"15m":14,"1h":14,"4h":14,"1d":14};
      _syncArmUI();
    }
  })
  .catch(e => console.error('Arm sync err:', e));

function _saveArm() { 
  fetch('/api/arming', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(_armState)
  }).catch(e => console.error('Arm save err:', e));
}

function changeSrsiMode() {
  _armState.srsiMode = $('srsi-mode').value;
  _saveArm(); _syncArmUI();
  _lastDataHash = '';
  if (isRunning) startOmniStream($('asset-input').value.trim().toUpperCase());
}

function changeEhlersK(event) {
  const tf = event.target.getAttribute('data-tf');
  const v = parseInt(event.target.value) || 3;
  _armState.ehlersK[tf] = Math.max(2, Math.min(10, v));
  _saveArm();
  _lastDataHash = '';
  if (isRunning) startOmniStream($('asset-input').value.trim().toUpperCase());
}

// ── ADVANCED CONFIG MODAL ────────────────────────────────────────────────────
function openAdvConfigModal() {
  const modal = document.getElementById('adv-config-modal');
  const rowsContainer = document.getElementById('adv-config-rows');
  if (!modal || !rowsContainer) return;
  
  rowsContainer.innerHTML = '';
  const tfs = ['1m', '3m', '5m', '15m', '1h', '4h', '1d'];
  
  tfs.forEach(tf => {
    const rsiLen = _armState.rsiLen?.[tf] || 14;
    const smaLen = _armState.rsiSmaLen?.[tf] || 14;
    const ehlersK = _armState.ehlersK?.[tf] || 3;
    
    const row = document.createElement('div');
    row.style.display = 'grid';
    row.style.gridTemplateColumns = '1fr 1fr 1fr 1fr';
    row.style.gap = '8px';
    row.style.alignItems = 'center';
    
    row.innerHTML = `
      <div style="font-size:11px; font-weight:bold; color:var(--text1); text-transform:uppercase;">${tf}</div>
      <input type="number" id="adv-rsi-${tf}" value="${rsiLen}" min="2" max="50" style="width:100%; background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.1); border-radius:4px; color:#f59e0b; font-family:var(--mono); font-size:11px; padding:4px 0; text-align:center; outline:none;">
      <input type="number" id="adv-sma-${tf}" value="${smaLen}" min="2" max="50" style="width:100%; background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.1); border-radius:4px; color:#a78bfa; font-family:var(--mono); font-size:11px; padding:4px 0; text-align:center; outline:none;">
      <input type="number" id="adv-ehlers-${tf}" value="${ehlersK}" min="2" max="10" style="width:100%; background:rgba(255,255,255,0.05); border:1px solid rgba(255,255,255,0.1); border-radius:4px; color:#00ccff; font-family:var(--mono); font-size:11px; padding:4px 0; text-align:center; outline:none;">
    `;
    rowsContainer.appendChild(row);
  });
  
  modal.style.display = 'flex';
}

function _saveAdvConfig() {
  const tfs = ['1m', '3m', '5m', '15m', '1h', '4h', '1d'];
  
  if (!_armState.rsiLen) _armState.rsiLen = {};
  if (!_armState.rsiSmaLen) _armState.rsiSmaLen = {};
  if (!_armState.ehlersK) _armState.ehlersK = {};
  
  tfs.forEach(tf => {
    const rsiVal = parseInt(document.getElementById(`adv-rsi-${tf}`)?.value) || 14;
    const smaVal = parseInt(document.getElementById(`adv-sma-${tf}`)?.value) || 14;
    const ehlersVal = parseInt(document.getElementById(`adv-ehlers-${tf}`)?.value) || 3;
    
    _armState.rsiLen[tf] = Math.max(2, Math.min(50, rsiVal));
    _armState.rsiSmaLen[tf] = Math.max(2, Math.min(50, smaVal));
    _armState.ehlersK[tf] = Math.max(2, Math.min(10, ehlersVal));
  });
  
  _saveArm();
  _syncArmUI(); // Update any inline UI if present
  
  document.getElementById('adv-config-modal').style.display = 'none';
  
  _lastDataHash = '';
  if (isRunning) startOmniStream($('asset-input').value.trim().toUpperCase());
}

function _syncArmUI() {
  const modeDropdown = $('srsi-mode');
  if (modeDropdown) modeDropdown.value = _armState.srsiMode || 'standard';
  
  const inlines = document.querySelectorAll('.ehlers-k-inline');
  inlines.forEach(inp => {
    inp.style.display = _armState.srsiMode === 'ehlers' ? 'block' : 'none';
    const tf = inp.getAttribute('data-tf');
    inp.value = _armState.ehlersK[tf] || 3;
  });
}

// ── Counter Arm Panel: auto-populate from engine counter_zone ────────────────
let _lastCounterEntry = 0;
let _counterDir = 'SHORT';
function _updateCounterArm(d) {
  const panel = $('counter-arm-panel');
  if (!panel) return;

  const cz = d.counter_zone;
  // Strict numerical validation: entry, tp, and sl must all be valid positive numbers
  const entry = parseFloat(cz?.entry);
  const tp = parseFloat(cz?.tp);
  const sl = parseFloat(cz?.sl);

  if (!cz || !cz.active || isNaN(entry) || entry <= 0 || isNaN(tp) || tp <= 0) {
    panel.classList.remove('visible');
    return;
  }

  panel.classList.add('visible');

  // Use backend-computed direction directly (Omni Law §7 — already gated by SRSI 4H extreme)
  // 'COUNTER_LONG' = engine was SHORT, counter is LONG
  // 'COUNTER_SHORT' = engine was LONG, counter is SHORT
  _counterDir = (cz.direction === 'COUNTER_LONG') ? 'LONG' : 'SHORT';
  const dirEl = $('counter-arm-dir');
  if (dirEl) {
    dirEl.textContent = _counterDir;
    dirEl.style.background = _counterDir === 'SHORT' ? 'rgba(255,68,102,0.15)' : 'rgba(0,255,136,0.15)';
    dirEl.style.color = _counterDir === 'SHORT' ? 'var(--red)' : 'var(--green)';
    dirEl.style.borderColor = _counterDir === 'SHORT' ? 'rgba(255,68,102,0.3)' : 'rgba(0,255,136,0.3)';
  }

  const riskBadge = $('risk-sizing-badge');
  if (riskBadge) {
      if (!d.has_dna_profile) {
          riskBadge.textContent = 'NO TRADE (COLD START)';
          riskBadge.style.color = '#71717a';
          riskBadge.style.background = 'rgba(255,255,255,0.05)';
      } else {
          const conf = d.setup_confidence || 50;
          if (conf >= 80) {
              riskBadge.textContent = 'FULL SIZE (80%+)';
              riskBadge.style.color = '#10b981';
              riskBadge.style.background = 'rgba(16,185,129,0.1)';
          } else if (conf >= 50) {
              riskBadge.textContent = 'REDUCE SIZE';
              riskBadge.style.color = '#f59e0b';
              riskBadge.style.background = 'rgba(245,158,11,0.1)';
          } else {
              riskBadge.textContent = 'DO NOT TRADE';
              riskBadge.style.color = '#f43f5e';
              riskBadge.style.background = 'rgba(244,63,94,0.1)';
          }
      }
  }

  _lastCounterEntry = parseFloat(cz.entry);
  const sym = d.symbol || '';

  if ($('ca-entry')) $('ca-entry').textContent = '$' + fmtPrice(_lastCounterEntry, sym);
  if ($('ca-tp') && cz.tp) $('ca-tp').textContent = '$' + fmtPrice(parseFloat(cz.tp), sym);
  if ($('ca-sl') && cz.sl) $('ca-sl').textContent = '$' + fmtPrice(parseFloat(cz.sl), sym);
  if ($('ca-rr') && cz.rr) $('ca-rr').textContent = parseFloat(cz.rr).toFixed(2) + 'x';

  // Aligning metrics for pending limit orders
  if (_lastCounterEntry > 0 && lastWsPrice > 0) {
    const levEl = document.getElementById('tac-leverage');
    const lev = levEl ? (parseFloat(levEl.value) || 1) : 1;
    const isRoe = lev > 1;

    // Dist to Entry (Unleveraged, distance from current price to pending entry)
    const rawDistToEntry = ((_lastCounterEntry - lastWsPrice) / lastWsPrice) * 100;
    const pnlEl = document.getElementById('ca-pnl');
    if (pnlEl) {
      pnlEl.textContent = (rawDistToEntry > 0 ? '+' : '') + rawDistToEntry.toFixed(2) + '%';
      pnlEl.style.color = Math.abs(rawDistToEntry) < 0.5 ? 'var(--amber)' : '#71717a'; // Highlight if close
    }

    // Target ROE (Leveraged, potential ROE if trade executes at entry)
    const tp = parseFloat($('ca-tp')?.textContent?.replace('$', '') || 0);
    const curTpEl = document.getElementById('ca-cur-tp');
    if (curTpEl && tp > 0) {
      const rawTargetRoe = _counterDir === 'SHORT'
        ? (_lastCounterEntry - tp) / _lastCounterEntry * 100
        : (tp - _lastCounterEntry) / _lastCounterEntry * 100;
        
      const targetRoe = rawTargetRoe * lev;
      const prefix = isRoe ? 'ROE ' : '';
      curTpEl.textContent = prefix + (targetRoe > 0 ? '+' : '') + targetRoe.toFixed(2) + '%';
      curTpEl.style.color = targetRoe > 0 ? 'var(--green)' : 'var(--red)';
    }
  }
}

// ── TILT RADAR LOGIC (Decoupled from Counter Zone) ──
window.updateShadowTrackerTick = function(currentPrice) {
  if (window._shadowTrackerActive && window._shadowEntryPrice > 0 && currentPrice > 0) {
    let liveRoe = 0;
    let livePnl = 0;
    const lev = window._shadowLev || 20;
    const margin = window._shadowMargin || 0;
    const balance = window._shadowBalance || 0;
    
    if (window._shadowDir === 'SHORT') {
      liveRoe = ((window._shadowEntryPrice - currentPrice) / window._shadowEntryPrice) * 100 * lev;
    } else {
      liveRoe = ((currentPrice - window._shadowEntryPrice) / window._shadowEntryPrice) * 100 * lev;
    }
    
    livePnl = (margin * liveRoe) / 100;
    let accDrawdown = 0;
    if (balance > 0) {
      accDrawdown = (livePnl / balance) * 100;
    }
    
    // Update global overlay telemetry
    const roeDisplay = document.getElementById('tilt-live-roe');
    if (roeDisplay) {
      roeDisplay.textContent = (liveRoe > 0 ? '+' : '') + liveRoe.toFixed(2) + '%';
      roeDisplay.style.color = liveRoe > 0 ? '#10b981' : '#ef4444';
    }
    
    const pnlDisplay = document.getElementById('tilt-live-pnl');
    if (pnlDisplay) {
      pnlDisplay.textContent = (livePnl > 0 ? '+$' : '-$') + Math.abs(livePnl).toFixed(2);
      pnlDisplay.style.color = livePnl > 0 ? '#10b981' : '#ef4444';
    }
    
    const ddDisplay = document.getElementById('tilt-live-drawdown');
    if (ddDisplay && balance > 0) {
      ddDisplay.textContent = (accDrawdown > 0 ? '+' : '') + accDrawdown.toFixed(2) + '%';
      ddDisplay.style.color = accDrawdown > 0 ? '#10b981' : '#f59e0b';
    } else if (ddDisplay) {
      ddDisplay.textContent = '—';
    }
    
    // Update inline card telemetry
    const inlineRoe = document.getElementById('shadow-live-roe');
    if (inlineRoe) {
      inlineRoe.textContent = (liveRoe > 0 ? '+' : '') + liveRoe.toFixed(2) + '%';
      inlineRoe.style.color = liveRoe > 0 ? '#10b981' : '#ef4444';
    }
    const inlinePnl = document.getElementById('shadow-live-pnl');
    if (inlinePnl) {
      inlinePnl.textContent = (livePnl > 0 ? '+$' : '-$') + Math.abs(livePnl).toFixed(2);
      inlinePnl.style.color = livePnl > 0 ? '#10b981' : '#ef4444';
    }
    const inlineDd = document.getElementById('shadow-live-dd');
    if (inlineDd && balance > 0) {
      inlineDd.textContent = (accDrawdown > 0 ? '+' : '') + accDrawdown.toFixed(2) + '%';
      inlineDd.style.color = accDrawdown > 0 ? '#10b981' : '#f59e0b';
    } else if (inlineDd) {
      inlineDd.textContent = '—';
    }
    
    if (liveRoe < -25) {
      document.body.classList.add('tilt-mode');
    } else {
      document.body.classList.remove('tilt-mode');
    }
  }
};

window._shadowTrackerActive = false;
window._shadowEntryPrice = 0;
window._shadowDir = 'SHORT';
window._shadowLev = 20;
window._shadowMargin = 0;
window._shadowBalance = 0;

window.toggleShadowTracker = function() {
  const btn = document.getElementById('btn-engage-shadow');
  const inputPrice = document.getElementById('shadow-input-price');
  const inputDir = document.getElementById('shadow-input-dir');
  const inputLev = document.getElementById('shadow-input-lev');
  const inputMargin = document.getElementById('shadow-input-margin');
  const inputBalance = document.getElementById('shadow-input-balance');
  const telemetry = document.getElementById('shadow-telemetry');
  
  if (!window._shadowTrackerActive) {
    const entryPrice = parseFloat(inputPrice.value);
    const lev = parseFloat(inputLev?.value) || 20;
    const margin = parseFloat(inputMargin?.value) || 0;
    const balance = parseFloat(inputBalance?.value) || 0;
    
    if (isNaN(entryPrice) || entryPrice <= 0) {
      alert("Please input a valid entry price before engaging Tilt Radar.");
      return;
    }
    
    window._shadowTrackerActive = true;
    window._shadowEntryPrice = entryPrice;
    window._shadowDir = inputDir?.value || 'LONG';
    window._shadowLev = lev;
    window._shadowMargin = margin;
    window._shadowBalance = balance;
    
    // Disable inputs while active
    if (inputPrice) inputPrice.disabled = true;
    if (inputDir) inputDir.disabled = true;
    if (inputLev) inputLev.disabled = true;
    if (inputMargin) inputMargin.disabled = true;
    if (inputBalance) inputBalance.disabled = true;
    
    if (telemetry) telemetry.style.display = 'block';
    
    if (btn) {
      btn.innerHTML = `<span>🛑</span> DISENGAGE TILT RADAR`;
      btn.style.background = 'rgba(239, 68, 68, 0.1)';
      btn.style.borderColor = 'rgba(239, 68, 68, 0.3)';
      btn.style.color = '#ef4444';
    }
  } else {
    // Disengage
    window._shadowTrackerActive = false;
    document.body.classList.remove('tilt-mode');
    
    // Restore inputs
    if (inputPrice) inputPrice.disabled = false;
    if (inputDir) inputDir.disabled = false;
    if (inputLev) inputLev.disabled = false;
    if (inputMargin) inputMargin.disabled = false;
    if (inputBalance) inputBalance.disabled = false;
    
    if (telemetry) telemetry.style.display = 'none';
    
    if (btn) {
      btn.innerHTML = `<span>🎯</span> ENGAGE TILT RADAR`;
      btn.style.background = 'rgba(16, 185, 129, 0.1)';
      btn.style.borderColor = 'rgba(16, 185, 129, 0.3)';
      btn.style.color = '#10b981';
    }
  }
};

// ── DOM HELPER ───────────────────────────────────────────────────────────────

// ── DOM HELPER (Moved to omni-state.js) ──
const fmtD = n => n == null || n === 0 ? '—' : (n>0?'+':'')+Number(n).toFixed(2)+'%';

// ── STATE (Moved to omni-state.js) ──

function manualReconnect() {
    console.log('[OMNI] Manual Reconnect Triggered');
    lastDataTs = Date.now();
    startOmniStream($('asset-input').value.trim().toUpperCase());
}
let wakeLock = null;
async function requestWakeLock() {
  if ('wakeLock' in navigator) {
    try {
      wakeLock = await navigator.wakeLock.request('screen');
      console.log('[OMNI] Screen Wake Lock Active ✅');
      wakeLock.addEventListener('release', () => {
        console.log('[OMNI] Wake Lock Released');
      });
    } catch (err) {
      console.warn(`[OMNI] Wake Lock Error: ${err.name}, ${err.message}`);
    }
  }
}

// (State variables moved to omni-state.js)
// ── CONNECTION STATUS ────────────────────────────────────────────────────────
// ── CONNECTION STATUS (Moved to omni-ws.js) ──
// ── SCALP-GRADE: Active WS Heartbeat Watchdog (Moved to omni-ws.js) ──

// ── MARKDOWN PARSER (lightweight) ────────────────────────────────────────────
function parseMarkdown(text) {
  if (!text) return '';
  return text
    .replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/^### (.+)$/gm, '<div style="font-size:13px;font-weight:normal;color:var(--blue);margin:12px 0 6px">$1</div>')
    .replace(/^## (.+)$/gm, '<div style="font-size:14px;font-weight:normal;color:var(--text1);margin:14px 0 8px;border-bottom:1px solid var(--border);padding-bottom:4px">$1</div>')
    .replace(/^- (.+)$/gm, '<div style="padding-left:12px;margin:2px 0">• $1</div>')
    .replace(/^(\d+)\. (.+)$/gm, '<div style="padding-left:12px;margin:2px 0">$1. $2</div>')
    .replace(/\n{2,}/g, '<br><br>')
    .replace(/\n/g, '<br>');
}

// ── FORENSIC VOLUME BUFFERS (Moved to omni-state.js) ──
// priceHistory, smoothedSentiment, etc.

function updatePriceBuffer(price) {
  if (!price) return;
  priceHistory.push(parseFloat(price));
  if (priceHistory.length > 40) priceHistory.shift(); // 40 ticks = ~30s stability window
}
function getPriceRange() {
  if (priceHistory.length < 2) return 0;
  return ((Math.max(...priceHistory) - Math.min(...priceHistory)) / Math.min(...priceHistory)) * 100;
}

// EMA Smoother (Institutional Tone)
function lerp(start, end, alpha) { return start + (end - start) * alpha; }

// ── Grid Toggle ──────────────────────────────────────────────────────────────
function toggleGrids() {
  gridVisible = !gridVisible;
  const col = $('grid-collapsible');
  const btn = $('grid-toggle-btn');
  if (gridVisible) {
    col.classList.add('open');
    btn.textContent = '▲ HIDE';
    btn.style.color = 'var(--blue)';
  } else {
    col.classList.remove('open');
    btn.textContent = '▼ SHOW';
    btn.style.color = '';
  }
}

// ── Load Symbols Autocomplete (Parity with AWACS.html) ──
let exchangeInfoCache = { 'spot': null, 'futures': null };

async function initializeExchangeInfo(marketType) {
  if (exchangeInfoCache[marketType]) return;
  try {
    const url = marketType === 'spot' ? 'https://api.binance.com/api/v3/exchangeInfo' : 'https://fapi.binance.com/fapi/v1/exchangeInfo';
    const response = await fetch(url);
    if (!response.ok) throw new Error(`Failed to fetch ${marketType} exchange info.`);
    const data = await response.json();
    exchangeInfoCache[marketType] = data.symbols;
    populateAssetDatalist(data.symbols, marketType);
  } catch (error) {
    console.warn(`[SYMBOLS] Could not load ${marketType} info:`, error.message);
    exchangeInfoCache[marketType] = []; 
  }
}

function populateAssetDatalist(symbols, marketType) {
  const dl = $('asset-list');
  if (!dl) return;
  dl.innerHTML = '';
  const filterFn = s => s.quoteAsset === 'USDT' && s.status === 'TRADING' && (marketType === 'spot' || s.contractType === 'PERPETUAL') && ((s.underlyingType || 'COIN') === 'COIN' || s.symbol === 'XAUUSDT');
  symbols.filter(filterFn).sort((a, b) => a.symbol.localeCompare(b.symbol)).forEach(s => {
    const opt = document.createElement('option');
    opt.value = s.symbol;
    dl.appendChild(opt);
  });
}

async function loadSymbols() {
  // Default to futures symbols on load
  await initializeExchangeInfo('futures');
}
window.onload = () => {
  loadSymbols();
  _syncArmUI();

  // ── Smart Symbol Input Handler ──
  const symInp = $('asset-input');
  if (!symInp) return;

  // change event: fires ONLY when user explicitly picks from dropdown or blurs
  symInp.addEventListener('change', function() {
    let val = this.value.trim().toUpperCase();
    if (!val) return;

    // ── Smart Aliasing for "1000" tickers (Meme-coin Standard) ──
    const ALIASES = { 'PEPE': '1000PEPE', 'BONK': '1000BONK', 'SHIB': '1000SHIB', 'FLOKI': '1000FLOKI', 'LUNC': '1000LUNC', 'XEC': '1000XEC' };
    const baseRaw = val.endsWith('USDT') ? val.slice(0, -4) : val;
    const base = ALIASES[baseRaw] || baseRaw;
    const fullSym = base + 'USDT';
    
    this.value = fullSym;

    // Only stop current running engine if different symbol is selected
    if (isRunning) {
      if (typeof lastSymbol !== 'undefined' && lastSymbol === fullSym) return;
      toggleOmni(); // Stop current tracking
    }
  });

  // Enter key: explicit manual commit
  symInp.addEventListener('keydown', function(e) {
    if (e.key === 'Enter') {
      e.preventDefault();
      this.blur(); // blur triggers change event above
    }
  });

  // Handle cross-tab communication initialization
  const target = localStorage.getItem('omni_target_symbol');
  if (target) {
      const parts = target.split('_');
      if (parts.length === 2 && Date.now() - parseInt(parts[1]) < 5000) { // If clicked within last 5 seconds
          document.getElementById('asset-input').value = parts[0];
          setTimeout(() => toggleOmni(), 300); // Wait briefly then start
      }
  }

  // ── Visibility Aware Re-sync (Prevents AFK/Background Throttling Desync) ──
  document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible' && isRunning) {
          console.log('[OMNI] Tab Focus Restored - Re-syncing...');
          requestWakeLock(); // Re-acquire if lost
          const now = Date.now();
          if (now - lastDataTs > 10000) { // If away for more than 10s
              manualReconnect();
          }
      }
  });
};


// ── Forensic Tape History (Triple-Lane v18.0) ──
let tapeHistory = []; // {cvd, spoof, price, ts}
let dnaHistory  = []; // {state, cls, icon, ts} — Momentum DNA lane
let absHistory  = []; // {side, ts} — Dedicated Footprint Absorption lane
let orderflowHistory = []; // {ts, b, s, d} — 500ms clusters (v19.0)
let bubbleHistory = []; // {x, y, r, alpha, color, vol} — Impact Bubbles (v19.0)

const TAPE_MAX = 100;

// ── SRSI CANVAS STATE ──
const _TF_SECONDS = {'1m': 60, '3m': 180, '5m': 300, '15m': 900, '1h': 3600, '4h': 14400};

// DNA state color map (consistent with pill CSS)
const _dnaColorMap = {
  'dna-accum': 'rgba(0,170,255,0.5)',
  'dna-eater': 'rgba(0,255,136,0.5)',
  'dna-dist':  'rgba(255,100,0,0.5)',
  'dna-pocket':'rgba(251,146,60,0.45)',
  'dna-climax':'rgba(255,215,0,0.5)',
  'dna-neut':  'rgba(255,255,255,0.05)',
  'dna-abs-long': 'rgba(245, 158, 11, 0.8)',  // Gold Absorption
  'dna-abs-short': 'rgba(244, 63, 94, 0.8)', // Red Absorption
};





let momentumHistory = []; // {pulse, ts}
const MOMENTUM_MAX = 100;





// ── Gemini AI (Markdown Rendering) ───────────────────────────────────────────
async function callGemini() {
  const btn = $('gemini-btn'), res = $('gemini-result'), sym = $('asset-input').value.trim().toUpperCase();
  if (!sym) { alert('⚠️ SYMBOL?'); return; }
  btn.disabled = true; btn.innerHTML = '<span class="pulse">⏳</span> ANALYZING...'; res.style.display = 'none';
  try {
    const r = await fetch('/api/gemini', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({symbol: sym, mode: lastAutoMode})
    });
    const d = await r.json();
    if (d.error) throw new Error(d.error);
    res.innerHTML = parseMarkdown(d.analysis || 'No response');
    res.style.display = 'block';
  } catch(e) { res.innerHTML = '❌ ' + e.message; res.style.display = 'block'; }
  finally { btn.disabled = false; btn.innerHTML = '<span>🤖</span> ANALISIS DEEP AI'; }
}

// ── On-Demand Telegram Alert ──────────────────────────────────────────────────
async function sendTelegramAlert() {
  const sym = $('asset-input').value.trim().toUpperCase();
  if (!sym) { alert('⚠️ SYMBOL?'); return; }
  
  const btn = $('telegram-btn');
  if (!btn) return;
  const oldHtml = btn.innerHTML;
  btn.innerHTML = '⏳';
  btn.disabled = true;
  
  try {
    const res = await fetch('/api/omni/telegram_on_demand', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbol: sym })
    });
    const d = await res.json();
    if (d.error) throw new Error(d.error);
    
    btn.innerHTML = '✅';
    setTimeout(() => { btn.innerHTML = oldHtml; btn.disabled = false; }, 2000);
  } catch (e) {
    alert('❌ Telegram failed: ' + e.message);
    btn.innerHTML = oldHtml; 
    btn.disabled = false;
  }
}

// ── Dynamic Precision Fetcher ────────────────────────────────────────────────

// ── Toggle ───────────────────────────────────────────────────────────────────
function toggleOmni() {
  let sym = $('asset-input').value.trim().toUpperCase();
  if (sym && !sym.endsWith('USDT')) { sym += 'USDT'; $('asset-input').value = sym; }
  if (!sym) { alert('⚠️ SYMBOL?'); return; }
  isRunning = !isRunning;
  const btn = $('start-btn');
  if (isRunning) {
    btn.textContent = '⏹'; btn.className = 'running';
    lastDataTs = Date.now();
    window._dynamicDecimals = null;
    fetchAssetPrecision(sym);
    if(typeof window.startOmniStream === 'function') window.startOmniStream(sym);
    if(typeof window.fetchBtcCorrelation === 'function') window.fetchBtcCorrelation(sym);
    requestWakeLock();
  } else {
    btn.textContent = '▶'; btn.className = '';
    if (window.omniEventSource) { window.omniEventSource.close(); window.omniEventSource = null; }
    if (wakeLock) { wakeLock.release(); wakeLock = null; }
    resetOmni();
    if (ws) { ws.onclose = null; ws.close(); ws = null; }
    if (depthWs) { depthWs.onclose = null; depthWs.onerror = null; depthWs.close(); depthWs = null; }
    stopWsHeartbeat();
  }
}
function resetOmni() {
  $('signal-badge').textContent = '⏳ STANDBY';
  $('signal-badge').className = '';
  if ($('atr-multi-vals')) $('atr-multi-vals').textContent = '—';
  $('price-big').textContent = '—';
  if ($('asset-class-badge')) $('asset-class-badge').style.display = 'none';
  lastWsPrice = 0; lastAutoMode = 'LONG';
  lastSymbol = '';
  lastDataTs = 0; isFetching = false;
  window._dynamicDecimals = null; window._lastPriceStr = null;
  _latestSrsiInfo = null; // Clear SRSI canvas data on reset
  _lastAggTrades = []; _lastLiquidation = null; _depthSnapshot = null;
  _emaSpread = null; _emaImbalance = null;
  if ($('header-mtf-confluence-badge')) { $('header-mtf-confluence-badge').className = 'mtf-confluence-badge sticky-signal'; $('header-mtf-confluence-badge').textContent = 'STANDBY'; }
  const aixBadge = $('aix-gate-badge');
  if (aixBadge) aixBadge.style.display = 'none';
  if ($('btc-corr-val')) {
    $('btc-corr-val').textContent = '—';
    $('btc-corr-val').style.color = '';
  }
  if (window._btcCorrInterval) { clearInterval(window._btcCorrInterval); window._btcCorrInterval = null; }
  // Reset scalp-grade UI
  const els = ['whale-flash','liq-flash','ob-spread','ob-imbalance'];
  els.forEach(id => { const el = $(id); if (el) el.textContent = '—'; });
  hideConnStatus();
}

// ── Heatmap Cell Class ───────────────────────────────────────────────────────
function heatClass(val, goodDir) {
  if (val == null || val === 0) return 'heat-neut';
  const abs = Math.abs(val);
  const isGood = goodDir(val);
  if (abs >= 5) return isGood ? 'heat-hi-green' : 'heat-hi-red';
  if (abs >= 1.5) return isGood ? 'heat-lo-green' : 'heat-lo-red';
  return 'heat-neut';
}

// ── Format Helpers ───────────────────────────────────────────────────────────
const fmtUsdt = v => v >= 1_000_000 ? `$${(v/1_000_000).toFixed(2)}M` : v >= 1_000 ? `$${(v/1_000).toFixed(1)}K` : `$${v.toFixed(0)}`;
const fmtM = n => n >= 1e9 ? (n/1e9).toFixed(2)+'B' : n >= 1e6 ? (n/1e6).toFixed(2)+'M' : (n/1e3).toFixed(1)+'K';



// ── WALL VIEW TOGGLE ─────────────────────────────────────────────────────────
let _wallActiveView = 'orig';
let _lastObData = null; // cache last orderbook for re-render on toggle

function _wallView(v) {
  _wallActiveView = v;
  $('wall-intel-box').style.display = v === 'orig' ? 'flex' : 'none';
  $('wall-depth-box').style.display = v === 'depth' ? 'block' : 'none';
  const btnOrig = $('wall-view-orig'), btnDepth = $('wall-view-depth');
  if (btnOrig && btnDepth) {
    btnOrig.style.background   = v === 'orig'  ? 'rgba(59,130,246,0.2)' : 'rgba(255,255,255,0.05)';
    btnOrig.style.color        = v === 'orig'  ? '#3b82f6' : '#71717a';
    btnOrig.style.borderColor  = v === 'orig'  ? 'rgba(59,130,246,0.5)' : 'rgba(255,255,255,0.1)';
    btnDepth.style.background  = v === 'depth' ? 'rgba(59,130,246,0.2)' : 'rgba(255,255,255,0.05)';
    btnDepth.style.color       = v === 'depth' ? '#3b82f6' : '#71717a';
    btnDepth.style.borderColor = v === 'depth' ? 'rgba(59,130,246,0.5)' : 'rgba(255,255,255,0.1)';
  }
  // Re-render chart NOW that the container is visible
  if (v === 'depth' && _lastObData) {
    requestAnimationFrame(() => renderDepthChart(_lastObData));
  }
}


// ── RENDER: Wall Intel ───────────────────────────────────────────────────────



// ── Shared Tactical Utilities ────────────────────────────────────────────────
const _pctDist = (t, b) => t && b ? ((t - b)/b)*100 : 0;
const _fmtPct = p => (p>0?'+':'') + p.toFixed(2) + '%';
const _getTaker = d => d.taker?.last ?? d.taker_ratio ?? 1.0;














// ── Main Fetch (Orchestrator) ────────────────────────────────────────────────
// ── startOmniStream (Moved to omni-ws.js) ──








// ── FRVP LOGIC ───────────────────────────────────────────────────────────────
// _frvpData — canonical declaration in omni-state.js (window._frvpData)
window._frvpRange = 3600;

function _setFrvpRange(secs, el) {
    _frvpRange = secs;
    document.querySelectorAll('#frvp-section .srsi-tf-btn').forEach(b => b.classList.remove('active-tf'));
    el.classList.add('active-tf');
    _fetchFrvp();
}

async function _fetchFrvp() {
    if (!lastSymbol) return;
    try {
        const now = Math.floor(Date.now() / 1000);
        const start = now - _frvpRange;
        const resp = await fetch(`/api/omni/frvp?symbol=${lastSymbol}&start=${start}&end=${now}`);
        const data = await resp.json();
        if (data && data.profile) {
            _frvpData = data.profile;
            if (data.va) {
                _frvpVa = data.va;
                const fmt = p => p ? fmtPrice(p, lastSymbol) : '—';
                const elVah = $('frvp-vah'); if (elVah) elVah.textContent = fmt(_frvpVa.vah);
                const elPoc = $('frvp-poc'); if (elPoc) elPoc.textContent = fmt(_frvpVa.poc);
                const elVal = $('frvp-val'); if (elVal) elVal.textContent = fmt(_frvpVa.val);
            }
            _drawFrvp();
        }
    } catch (e) { console.error("FRVP Fetch Error:", e); }
}


// Run FRVP fetch periodically — guarded to prevent timer accumulation on reload
if (!window._frvpIntervalId) {
  window._frvpIntervalId = setInterval(_fetchFrvp, 15000);
  setTimeout(_fetchFrvp, 2000);
}

// ── SRSI CANVAS: TF Selection ────────────────────────────────────────────────
function setSrsiCanvasTf(tf) {
  window._activeSrsiTf = tf;
  document.querySelectorAll('.srsi-canvas-header .srsi-tf-btn').forEach(el => {
    if (el.dataset.srsiTf === tf) el.classList.add('active-tf');
    else el.classList.remove('active-tf');
  });
  const lbl = $('srsi-canvas-tf-label');
  if (lbl) lbl.textContent = tf.toUpperCase();
  const rlbl = $('rsi-canvas-tf-label');
  if (rlbl) rlbl.textContent = tf.toUpperCase();
  
  _drawSrsiCanvas();
  _drawRsiCanvas();
}




// ── LAYOUT MANAGER ──
function toggleLayoutDrawer() {
  const overlay = document.getElementById('layout-overlay');
  const drawer = document.getElementById('layout-drawer');
  if (drawer.classList.contains('open')) {
    drawer.classList.remove('open');
    overlay.classList.remove('show');
  } else {
    drawer.classList.add('open');
    overlay.classList.add('show');
  }
}

const DEFAULT_LAYOUT = {
  'toggle-cmd-card': true,
  'toggle-psy-card': true,
  'toggle-sq-card': true,
  'toggle-macro-panel': true,
  'toggle-entry-setup-top': true,
  // Hidden by default based on config:
  'toggle-wall-card': false,
  'toggle-arming-card': false,
  'toggle-counter-arm-panel': false,
  'toggle-grid-card': false,
  'toggle-footprint-card': true,
  'toggle-volume-card': true,
  'toggle-mtf-bias-card': true,
  'toggle-event-log-card': false
};

function updateLayoutPref(toggleId, targetId) {
  const toggle = document.getElementById(toggleId);
  const target = document.getElementById(targetId);
  if (target) {
    if (toggle.checked) {
      target.classList.remove('section-hidden');
    } else {
      target.classList.add('section-hidden');
    }
  }
  
  // Save to local storage
  let prefs = JSON.parse(localStorage.getItem('omni_layout_prefs') || '{}');
  prefs[toggleId] = toggle.checked;
  localStorage.setItem('omni_layout_prefs', JSON.stringify(prefs));
}

function initLayoutManager() {
  let prefs = JSON.parse(localStorage.getItem('omni_layout_prefs'));
  if (!prefs) {
    prefs = DEFAULT_LAYOUT;
    localStorage.setItem('omni_layout_prefs', JSON.stringify(prefs));
  }
  
  const togglesAndTargets = [
    { toggle: 'toggle-cmd-card', target: 'cmd-card' },
    { toggle: 'toggle-psy-card', target: 'psy-card' },
    { toggle: 'toggle-wall-card', target: 'wall-card' },
    { toggle: 'toggle-sq-card', target: 'sq-card-wrapper' },
    { toggle: 'toggle-macro-panel', target: 'macro-panel-wrapper' },
    { toggle: 'toggle-entry-setup-top', target: 'entry-setup-top' },
    { toggle: 'toggle-arming-card', target: 'arming-card' },
    { toggle: 'toggle-counter-arm-panel', target: 'counter-arm-panel' },
    { toggle: 'toggle-grid-card', target: 'grid-card' },
    { toggle: 'toggle-footprint-card', target: 'footprint-card' },
    { toggle: 'toggle-volume-card', target: 'volume-card' },
    { toggle: 'toggle-mtf-bias-card', target: 'mtf-bias-card' },
    { toggle: 'toggle-event-log-card', target: 'event-log-card' }
  ];
  
  togglesAndTargets.forEach(({toggle, target}) => {
    const elToggle = document.getElementById(toggle);
    const elTarget = document.getElementById(target);
    if (elToggle && elTarget) {
      const isVisible = prefs[toggle] !== undefined ? prefs[toggle] : DEFAULT_LAYOUT[toggle];
      elToggle.checked = isVisible;
      if (isVisible) {
        elTarget.classList.remove('section-hidden');
      } else {
        elTarget.classList.add('section-hidden');
      }
    }
  });
}

// ── FLEX MASONRY & SORTABLE MANAGER ──
function setupFlexColumns() {
  const container = document.getElementById('sortable-grid');
  if (!container) return;
  
  // Transform container to flex cols
  container.className = 'dashboard-cols';
  container.id = 'dashboard-cols'; // Rename id for clarity
  
  const col1 = document.createElement('div'); col1.className = 'masonry-col'; col1.id = 'col-1';
  const col2 = document.createElement('div'); col2.className = 'masonry-col'; col2.id = 'col-2';
  const col3 = document.createElement('div'); col3.className = 'masonry-col'; col3.id = 'col-3';
  
  const cards = Array.from(container.children).filter(c => c.tagName === 'DIV');
  
  container.innerHTML = '';
  container.appendChild(col1);
  container.appendChild(col2);
  container.appendChild(col3);
  
  // Load saved order or default
  const saved = localStorage.getItem('omni_cols_order');
  if (saved) {
    try {
      const cols = JSON.parse(saved);
      if(cols[0]) cols[0].forEach(id => { const el = cards.find(c => c.dataset.id === id); if(el) col1.appendChild(el); });
      if(cols[1]) cols[1].forEach(id => { const el = cards.find(c => c.dataset.id === id); if(el) col2.appendChild(el); });
      if(cols[2]) cols[2].forEach(id => { const el = cards.find(c => c.dataset.id === id); if(el) col3.appendChild(el); });
    } catch(e) { console.warn('[LAYOUT] Failed to restore column order from localStorage:', e.message); }
  }
  
  // Distribute unassigned cards (including macro)
  cards.forEach(card => {
    if (!card.parentElement || card.parentElement === container) {
      const h1 = col1.children.length; // Use count instead of scrollHeight for better initial distribution
      const h2 = col2.children.length;
      const h3 = col3.children.length;
      if (h1 <= h2 && h1 <= h3) col1.appendChild(card);
      else if (h2 <= h1 && h2 <= h3) col2.appendChild(card);
      else col3.appendChild(card);
    }
  });
  
  // Macro Sentiment is now handled within the sortable grid (integrated v19.6)
  
  // Initialize cross-column Sortable
  const opt = {
    group: 'shared',
    animation: 200,
    handle: '.zone-title, .macro-title',
    ghostClass: 'sortable-ghost',
    dragClass: 'sortable-drag',
    onEnd: saveFlexLayout
  };
  
  if (typeof Sortable !== 'undefined') {
    Sortable.create(col1, opt);
    Sortable.create(col2, opt);
    Sortable.create(col3, opt);
  }
}

function saveFlexLayout() {
  const cols = [
    Array.from(document.getElementById('col-1').children).map(c => c.dataset.id).filter(Boolean),
    Array.from(document.getElementById('col-2').children).map(c => c.dataset.id).filter(Boolean),
    Array.from(document.getElementById('col-3').children).map(c => c.dataset.id).filter(Boolean)
  ];
  localStorage.setItem('omni_cols_order', JSON.stringify(cols));
}

// Ensure execution on load
document.addEventListener('DOMContentLoaded', () => {
  initLayoutManager();
  setupFlexColumns();
});
// If it's already loaded
if (document.readyState === 'complete' || document.readyState === 'interactive') {
  initLayoutManager();
  setupFlexColumns();
}

// ── CROSS-TAB COMMUNICATION (Listen from Market Scanner) ──
window.addEventListener('storage', (e) => {
    if (e.key === 'omni_target_symbol' && e.newValue) {
        const symbol = e.newValue.split('_')[0];
        const input = document.getElementById('asset-input');
        if (input && symbol) {
            input.value = symbol;
            if (!isRunning) {
                toggleOmni(); // Start if stopped
            } else if (lastSymbol !== symbol) {
                // If running on a different coin, stop then restart
                toggleOmni(); // Stops current
                input.value = symbol; 
                if (_omniSwitchTimeout) clearTimeout(_omniSwitchTimeout);
                _omniSwitchTimeout = setTimeout(() => {
                    toggleOmni();
                    _omniSwitchTimeout = null;
                }, 300); // Starts new
            }
        }
    }
});

// ── DYNAMIC HEADER HEIGHT (Anti-Overlap) ──
function adjustMainPadding() {
    const header = document.getElementById('omni-top-sticky');
    const main = document.getElementById('main');
    if (header && main) {
        const height = header.offsetHeight;
        // Apply height + margin as padding to main
        main.style.setProperty('padding-top', (height + 12) + 'px', 'important');
    }
}
window.addEventListener('load', adjustMainPadding);
window.addEventListener('resize', adjustMainPadding);
// Also trigger on symbol change or layout switch
const _origToggleLayoutDrawer = window.toggleLayoutDrawer;
window.toggleLayoutDrawer = function() {
    if (_origToggleLayoutDrawer) _origToggleLayoutDrawer();
    setTimeout(adjustMainPadding, 300);
};

// Initial trigger
setTimeout(adjustMainPadding, 500);

// ── BTC CORRELATION ENGINE (Real-Time 1m Pearson, 21 periods) ──
window.fetchBtcCorrelation = async function(symbol, isUpdate = false) {
  const badgeVal = document.getElementById('btc-corr-val');
  if (!badgeVal) return;
  if (!symbol) {
    badgeVal.textContent = '—';
    return;
  }

  const cleanSymbol = symbol.trim().toUpperCase();
  if (cleanSymbol === 'BTCUSDT') {
    badgeVal.textContent = '1.00';
    badgeVal.style.color = '#10b981';
    return;
  }
  
  if (!isUpdate) {
    badgeVal.textContent = '⏳ ...';
    badgeVal.style.color = '#a1a1aa';
    if (window._btcCorrInterval) clearInterval(window._btcCorrInterval);
  }
  
  try {
    const [assetRes, btcRes] = await Promise.all([
      fetch(`https://fapi.binance.com/fapi/v1/klines?symbol=${cleanSymbol}&interval=1m&limit=21`),
      fetch(`https://fapi.binance.com/fapi/v1/klines?symbol=BTCUSDT&interval=1m&limit=21`)
    ]);
    
    if (!assetRes.ok || !btcRes.ok) throw new Error("Klines fetch failed");
    
    const [assetKlines, btcKlines] = await Promise.all([assetRes.json(), btcRes.json()]);
    
    if (!assetKlines?.length || !btcKlines?.length) throw new Error("Empty data");
    
    // Ensure timestamp alignment (Time-Series Sync)
    const assetMap = new Map(assetKlines.map(k => [k[0], parseFloat(k[4])]));
    const btcMap = new Map(btcKlines.map(k => [k[0], parseFloat(k[4])]));
    
    const commonTs = [...assetMap.keys()].filter(ts => btcMap.has(ts)).sort((a, b) => a - b);
    
    const dataX = commonTs.map(ts => assetMap.get(ts));
    const dataY = commonTs.map(ts => btcMap.get(ts));
    
    const corr = calculatePearsonCorrelation(dataX, dataY);
    
    if (corr === null || isNaN(corr)) {
      if (!isUpdate) { badgeVal.textContent = 'N/A'; badgeVal.style.color = '#a1a1aa'; }
      return;
    }
    
    badgeVal.textContent = corr.toFixed(2);
    if (corr >= 0.7) badgeVal.style.color = '#10b981';
    else if (corr <= -0.3) badgeVal.style.color = '#ef4444';
    else badgeVal.style.color = '#f59e0b';
    
    if (!isUpdate) {
      window._btcCorrInterval = setInterval(() => {
        if (window.isRunning && window.lastSymbol === symbol) window.fetchBtcCorrelation(symbol, true);
      }, 5000); // Real-time pulse every 5s
    }
    
  } catch (error) {
    console.warn("[CORR] Failed to fetch BTC correlation:", error.message);
    if (!isUpdate) { badgeVal.textContent = 'ERR'; badgeVal.style.color = '#ef4444'; }
  }
};

function calculatePearsonCorrelation(x, y) {
  const n = x.length;
  if (n === 0 || x.length !== y.length) return null;
  
  let meanX = 0, meanY = 0;
  for (let i = 0; i < n; i++) {
    meanX += x[i];
    meanY += y[i];
  }
  meanX /= n;
  meanY /= n;
  
  let sumXY = 0, sumX2 = 0, sumY2 = 0;
  for (let i = 0; i < n; i++) {
    const dx = x[i] - meanX;
    const dy = y[i] - meanY;
    sumXY += dx * dy;
    sumX2 += dx * dx;
    sumY2 += dy * dy;
  }
  
  const den = Math.sqrt(sumX2 * sumY2);
  if (den === 0) return 0;
  return sumXY / den;
}

window.exportForensicLog = function() {
    if (!window.omniEventLog || window.omniEventLog.length === 0) {
        alert("Event log is empty!");
        return;
    }
    let csvContent = "Timestamp,Type,Event\n";
    
    // Reverse the array so the oldest is at the top of the CSV (optional, but good for backtesting)
    const reversedLog = [...window.omniEventLog].reverse();
    
    reversedLog.forEach(log => {
        let match = log.match(/\[(.*?)\] (.*?): (.*)/);
        if (!match) {
            match = log.match(/\[(.*?)\] (.*?) : (.*)/);
        }
        
        if (match) {
            let ts = match[1];
            // Remove emojis and trim spaces
            let type = match[2].replace(/[🟢🔴⚪⚡🛡️⚖️🚨⚠️]/g, '').trim(); 
            let event = match[3].replace(/"/g, '""').trim(); // escape quotes just in case
            csvContent += `"${ts}","${type}","${event}"\n`;
        } else {
            // Fallback if regex fails
            csvContent += `"${log.replace(/"/g, '""')}"\n`;
        }
    });

    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.setAttribute("download", `omni_forensic_log_${Date.now()}.csv`);
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
};

// --- MARKET SESSION LOGIC ---
function updateMarketSession() {
    const now = new Date();
    const utcDay = now.getUTCDay();
    const utcHour = now.getUTCHours();
    
    let isWeekend = false;
    // Weekend starts exactly when NY closes on Friday (Friday 22:00 UTC) 
    // and ends when Sydney opens on Sunday (Sunday 22:00 UTC)
    if ((utcDay === 5 && utcHour >= 22) || utcDay === 6 || (utcDay === 0 && utcHour < 22)) {
        isWeekend = true;
    }
    
    let session = "UNKNOWN";
    let color = "#a1a1aa";
    let targetDate = new Date(now);
    
    if (isWeekend) {
        session = "WEEKEND OTC";
        color = "#71717a";
        // Target is Sunday 22:00:00 UTC
        let daysUntilSunday = (0 - utcDay + 7) % 7;
        if (daysUntilSunday === 0 && utcHour >= 22) {
             daysUntilSunday = 7; 
        }
        targetDate.setUTCDate(now.getUTCDate() + daysUntilSunday);
        targetDate.setUTCHours(22, 0, 0, 0);
    } else {
        if (utcHour >= 13 && utcHour < 17) {
            session = "LONDON / NY"; color = "#f43f5e"; targetDate.setUTCHours(17, 0, 0, 0);
        } else if (utcHour >= 17 && utcHour < 22) {
            session = "NEW YORK"; color = "#f59e0b"; targetDate.setUTCHours(22, 0, 0, 0);
        } else if (utcHour >= 8 && utcHour < 13) {
            session = "LONDON"; color = "#10b981"; targetDate.setUTCHours(13, 0, 0, 0);
        } else if (utcHour >= 0 && utcHour < 7) {
            session = "TOKYO / SYD"; color = "#3b82f6"; targetDate.setUTCHours(7, 0, 0, 0);
        } else if (utcHour >= 22 || utcHour < 0) {
            session = "SYDNEY"; color = "#a1a1aa"; 
            if (utcHour >= 22) targetDate.setUTCDate(now.getUTCDate() + 1);
            targetDate.setUTCHours(0, 0, 0, 0); // Transitions to TOKYO/SYD at 00:00
        } else if (utcHour >= 7 && utcHour < 8) {
            session = "PRE-LONDON"; color = "#8b5cf6"; targetDate.setUTCHours(8, 0, 0, 0);
        }
    }
    
    let diffMs = targetDate - now;
    if (diffMs < 0) diffMs = 0;
    
    let hLeft = Math.floor(diffMs / (1000 * 60 * 60));
    let mLeft = Math.floor((diffMs % (1000 * 60 * 60)) / (1000 * 60));
    let sLeft = Math.floor((diffMs % (1000 * 60)) / 1000);
    
    const timerStr = `${hLeft.toString().padStart(2, '0')}:${mLeft.toString().padStart(2, '0')}:${sLeft.toString().padStart(2, '0')}`;

    const valEl = document.getElementById('market-session-val');
    const timerEl = document.getElementById('market-session-timer');
    if (valEl) {
        valEl.textContent = session;
        valEl.style.color = color;
    }
    if (timerEl) {
        timerEl.textContent = timerStr;
    }
}

// Start immediately and update every second
setTimeout(() => {
    updateMarketSession();
    setInterval(updateMarketSession, 1000);
}, 1000);

document.addEventListener('DOMContentLoaded', () => {
    // Load shadow tracker config from localStorage
    const savedMargin = localStorage.getItem('shadowMargin');
    const savedLev = localStorage.getItem('shadowLev');
    const savedBalance = localStorage.getItem('shadowBalance');
    
    if (savedMargin) {
        const el = document.getElementById('shadow-input-margin');
        if (el) el.value = savedMargin;
    }
    if (savedLev) {
        const el = document.getElementById('shadow-input-lev');
        if (el) el.value = savedLev;
    }
    if (savedBalance) {
        const el = document.getElementById('shadow-input-balance');
        if (el) el.value = savedBalance;
    }
    
    // Attach change listeners to save automatically
    ['shadow-input-margin', 'shadow-input-lev', 'shadow-input-balance'].forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.addEventListener('input', (e) => {
                localStorage.setItem(id.replace('shadow-input-', 'shadow'), e.target.value);
            });
        }
    });
});
