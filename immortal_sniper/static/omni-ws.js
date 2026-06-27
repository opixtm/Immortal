/**
 * omni-ws.js — WebSocket and SSE Connection Management
 * Architecture Refactor Phase 2
 */

// ── CONNECTION STATUS ────────────────────────────────────────────────────────
window.showConnStatus = function(msg, type) {
  const el = $('conn-status');
  if (!el) return;
  el.textContent = msg;
  el.className = type + ' visible';
}
window.hideConnStatus = function() {
  const el = $('conn-status');
  if (el) el.className = '';
}

// ── SCALP-GRADE: Active WS Heartbeat Watchdog (15s threshold) ──
window.startWsHeartbeat = function(symbol) {
  if (_wsHeartbeatTimer) clearInterval(_wsHeartbeatTimer);
  _wsHeartbeatTimer = setInterval(() => {
    if (!window.isRunning) return;
    const now = Date.now();
    const lastMsg = window.lastWsMessageTs || 0;
    if (lastMsg && (now - lastMsg > 15000)) {
      // WS silent for >15s — genuine disconnect, not just ISP lag
      const silence = ((now - lastMsg) / 1000).toFixed(0);
      console.warn(`[OMNI-WS] Silent ${silence}s — force reconnect (retry #${window._wsRetryCount + 1})`);
      showConnStatus(`⚡ WS Silent ${silence}s — Reconnecting #${window._wsRetryCount + 1}...`, 'stale');
      if (window.ws) { window.ws.onclose = null; window.ws.onerror = null; window.ws.close(); }
      if (window.depthWs) { window.depthWs.onclose = null; window.depthWs.onerror = null; window.depthWs.close(); }
      window.wsConnected = false;
      _scheduleWsReconnect(symbol);
    }
  }, 5000);
}

window.stopWsHeartbeat = function() {
  if (_wsHeartbeatTimer) { clearInterval(_wsHeartbeatTimer); _wsHeartbeatTimer = null; }
}

window._scheduleWsReconnect = function(symbol) {
  if (_wsRetryCount >= _MAX_RETRIES) {
    showConnStatus(`❌ WS Failed after ${_MAX_RETRIES} retries — refresh page`, 'error');
    console.error('[OMNI-WS] Max retries reached.');
    return;
  }
  const delay = _backoffDelay(_wsRetryCount);
  _wsRetryCount++;
  setTimeout(() => connectWS(symbol), delay);
}

// ── CONNECT WEB SOCKET ────────────────────────────────────────────────────────
window.connectWS = function(symbol) {
  // ── Close existing connections ──
  if (ws) { ws.onclose = null; ws.onerror = null; ws.close(); }
  if (depthWs) { depthWs.onclose = null; depthWs.onerror = null; depthWs.close(); }
  wsConnected = false;
  const sym = symbol.toLowerCase();

  const lowerSym = sym.toLowerCase();
  const marketStreams = `${lowerSym}@trade/${lowerSym}@forceOrder`;
  ws = new WebSocket(`wss://fstream.binance.com/stream?streams=${marketStreams}`);

  ws.onopen = () => { wsConnected = true; _wsRetryCount = 0; hideConnStatus(); startWsHeartbeat(symbol); };
  ws.onmessage = (e) => {
    window.lastWsMessageTs = Date.now();
    if (typeof _resetStaleTimer === 'function') _resetStaleTimer();
    const msg = JSON.parse(e.data);
    const stream = msg.stream || '';
    const d = msg.data || msg;
    const sType = d.e || '';

    // ── TICKER ──
    if (stream.endsWith('@ticker') || sType === '24hrTicker') {
      const p = parseFloat(d.c);
      if (isNaN(p)) return;
      // DILARANG keras extract decimal length dari d.c (@ticker) karena membawa padding desimal palsu!
      const prev = lastWsPrice;
      lastWsPrice = p;
      const now = Date.now();
      window.lastWsPriceTs = now;
      if (window._lastDataPayload) window._lastDataPayload.price = p;
      
      if (!window._lastPriceUiUpdate || now - window._lastPriceUiUpdate > 250) {
        window._lastPriceUiUpdate = now;
        const priceEl = $('price-big');
        if (priceEl) {
          priceEl.textContent = (typeof fmtPrice === 'function' ? fmtPrice(p, symbol) : p);
          if (p !== prev && prev) {
              priceEl.style.color = p > prev ? 'var(--green)' : 'var(--red)';
              if (window._priceColorTimer) clearTimeout(window._priceColorTimer);
              window._priceColorTimer = setTimeout(() => { if (priceEl) priceEl.style.color = ''; }, 200);
          }
        }
        if (typeof window.updateShadowTrackerTick === 'function') {
          window.updateShadowTrackerTick(p);
        }
      }
    }

    // ── TRADE ──
    else if (stream.endsWith('@trade') || sType === 'trade') {
      const p = parseFloat(d.p);
      if (isNaN(p)) return;
      const prev = lastWsPrice;
      lastWsPrice = p;
      const now = Date.now();
      window.lastWsPriceTs = now;
      
      if (!window._lastPriceUiUpdate || now - window._lastPriceUiUpdate > 250) {
        window._lastPriceUiUpdate = now;
        const priceEl = $('price-big');
        if (priceEl) {
            priceEl.textContent = (typeof fmtPrice === 'function' ? fmtPrice(p, symbol) : p);
            if (p !== prev && prev) {
                priceEl.style.color = p > prev ? 'var(--green)' : 'var(--red)';
                if (window._priceColorTimer) clearTimeout(window._priceColorTimer);
                window._priceColorTimer = setTimeout(() => { if (priceEl) priceEl.style.color = ''; }, 200);
            }
        }
        if (typeof window.updateShadowTrackerTick === 'function') {
            window.updateShadowTrackerTick(p);
        }
      }
      
      const trade = { price: p, qty: parseFloat(d.q), isBuyerMaker: d.m, ts: d.T };
      trade.value = trade.price * trade.qty;
      _lastAggTrades.push(trade);
      if (_lastAggTrades.length > 50) _lastAggTrades.shift();
      
      let whaleThreshold = 50000;
      const s = symbol.toUpperCase();
      if (s.includes('BTC')) whaleThreshold = 500000;
      else if (s.includes('ETH')) whaleThreshold = 250000;
      else if (['SOLUSDT', 'BNBUSDT'].includes(s)) whaleThreshold = 100000;

      if (trade.value > whaleThreshold) {
        const whaleEl = $('whale-flash');
        if (whaleEl) {
          const side = trade.isBuyerMaker ? 'SELL' : 'BUY';
          const col = trade.isBuyerMaker ? 'var(--red)' : 'var(--green)';
          const sizeStr = trade.value >= 1e6 ? (trade.value/1e6).toFixed(2)+'M' : (trade.value/1e3).toFixed(0)+'K';
          whaleEl.innerHTML = `<span style="color:${col};font-weight:normal">🐋 ${side} $${sizeStr}</span>`;
          whaleEl.style.opacity = '1';
          setTimeout(() => { whaleEl.style.opacity = '0.4'; }, 2000);
        }
      }
    }

    // ── FORCE ORDER ──
    else if (stream.endsWith('@forceOrder')) {
      const o = d.o || d;
      _lastLiquidation = {
        side: o.S, price: parseFloat(o.p), qty: parseFloat(o.q),
        value: parseFloat(o.p) * parseFloat(o.q), ts: Date.now()
      };
      const liqEl = $('liq-flash');
      if (liqEl && _lastLiquidation.value > 10000) {
        const col = _lastLiquidation.side === 'SELL' ? 'var(--red)' : 'var(--green)';
        const tag = _lastLiquidation.side === 'SELL' ? '🔴 LONG LIQ' : '🟢 SHORT LIQ';
        const sizeStr = _lastLiquidation.value >= 1e6 ? (_lastLiquidation.value/1e6).toFixed(2)+'M' : (_lastLiquidation.value/1e3).toFixed(0)+'K';
        liqEl.innerHTML = `<span style="color:${col};font-weight:normal">${tag} $${sizeStr}</span>`;
        liqEl.style.opacity = '1';
        setTimeout(() => { liqEl.style.opacity = '0.4'; }, 3000);
      }
    }
  };
  ws.onclose = () => {
    wsConnected = false;
    if (isRunning) {
      showConnStatus(`⚡ Market WS disconnected — reconnecting #${_wsRetryCount + 1}...`, 'offline');
      _scheduleWsReconnect(symbol);
    }
  };
  ws.onerror = () => { if (ws) ws.close(); };

  // ── DEPTH STREAM ──
  depthWs = new WebSocket(`wss://fstream.binance.com/ws/${lowerSym}@depth20@100ms`);
  depthWs.onmessage = (e) => {
    window.lastWsMessageTs = Date.now();
    const ob = JSON.parse(e.data);
    if (!ob.b || !ob.a) return;
    _depthSnapshot = ob;
    let maxBid = {p:0,v:0}, maxAsk = {p:0,v:0};
    ob.b.forEach(([price, qty]) => {
      const val = parseFloat(price) * parseFloat(qty);
      if (val > maxBid.v) { maxBid = {p:parseFloat(price), v:val}; }
    });
    ob.a.forEach(([price, qty]) => {
      const val = parseFloat(price) * parseFloat(qty);
      if (val > maxAsk.v) { maxAsk = {p:parseFloat(price), v:val}; }
    });
    const bestBid = parseFloat(ob.b[0][0]), bestAsk = parseFloat(ob.a[0][0]);
    const spread = bestAsk - bestBid;
    const spreadBps = (spread / bestBid * 10000);
    _emaSpread = _emaSpread === null ? spreadBps : (_emaSpread * 0.8 + spreadBps * 0.2);
    
    let totalBid = 0, totalAsk = 0;
    ob.b.forEach(([,q]) => totalBid += parseFloat(q));
    ob.a.forEach(([,q]) => totalAsk += parseFloat(q));
    const imbalance = totalBid / (totalAsk || 1);
    _emaImbalance = _emaImbalance === null ? imbalance : (_emaImbalance * 0.8 + imbalance * 0.2);
    
    const now = Date.now();
    if (now - _lastScalpUiUpdate > 750) {
      _lastScalpUiUpdate = now;
      const spreadEl = $('ob-spread');
      if (spreadEl) {
        if (_emaSpread > 3.0) {
          spreadEl.innerHTML = `<span style="color:var(--red);font-weight:bold;">${_emaSpread.toFixed(1)} bps ⚠️ TOXIC</span>`;
        } else {
          spreadEl.innerHTML = `<span style="color:var(--text2);">${_emaSpread.toFixed(1)} bps</span>`;
        }
      }
      
      const imbEl = $('ob-imbalance');
      if (imbEl) {
        imbEl.textContent = _emaImbalance.toFixed(2) + 'x';
        imbEl.style.color = _emaImbalance > 1.3 ? 'var(--green)' : _emaImbalance < 0.77 ? 'var(--red)' : 'var(--text2)';
      }
    }
  };
  depthWs.onopen = () => {
    // Depth stream watchdog is handled by shared startWsHeartbeat() via lastWsMessageTs
    console.log('[OMNI-WS] Depth20 stream connected ✅');
  };
  depthWs.onerror = () => { if (depthWs) depthWs.close(); };
}

// ── START OMNI STREAM (SSE) ──────────────────────────────────────────────────
window.startOmniStream = async function(sym) {
  if (window.omniEventSource) window.omniEventSource.close();
  if (sym !== lastSymbol) { connectWS(sym); lastSymbol = sym; }
  
  // Reset streaming data timestamp and stale flags to give the new connection a clean warm window
  window.lastDataTs = Date.now();
  window.omniTelemetryStale = false;
  if (typeof _setTelemetryStaleState === 'function') _setTelemetryStaleState(false);
  
  let url = `/api/omni/stream?symbol=${sym}`;
  if (_armState.srsiMode && _armState.srsiMode !== 'standard') url += `&srsi_mode=${_armState.srsiMode}`;
  if (_armState.srsiMode === 'ehlers') url += `&ehlers_k=${encodeURIComponent(JSON.stringify(_armState.ehlersK))}`;
  if (_armState.rsiLen) url += `&rsi_len=${encodeURIComponent(JSON.stringify(_armState.rsiLen))}`;

  
  window.omniEventSource = new EventSource(url);
  
  if (window._sseHeartbeatTimer) clearInterval(window._sseHeartbeatTimer);
  window._sseHeartbeatTimer = setInterval(() => {
     if (!window.isRunning) return;
     const now = Date.now();
     const lastData = window.lastDataTs || 0;
     
     // 1. Soft Warn / Stale Hysteresis at 15.0 seconds (allows natural 3-5s SSE broadcast + OpenWrt API lag)
     if (lastData && now - lastData > 15000) {
         if (!window.omniTelemetryStale) {
             window.omniTelemetryStale = true;
             console.warn(`[SSE-WATCHDOG] Engine quiet for ${((now-lastData)/1000).toFixed(1)}s. Dimming UI.`);
             if (typeof _setTelemetryStaleState === 'function') _setTelemetryStaleState(true);
         }
     }
     
     // 2. Hard Watchdog Reconnect at 30.0 seconds
     if (lastData && now - lastData > 30000) {
         console.warn(`[SSE-WATCHDOG] Engine silent for ${((now-lastData)/1000).toFixed(0)}s. Forcing reconnect...`);
         showConnStatus(`⚡ Engine Stale — Reconnecting...`, 'stale');
         window.omniEventSource.close();
         window.startOmniStream(sym);
     }
  }, 1000);
  
  window.omniEventSource.onmessage = function(event) {
    if (!isRunning) {
        window.omniEventSource.close();
        return;
    }
    
    window.lastDataTs = Date.now(); 
    if (window.omniTelemetryStale) {
        window.omniTelemetryStale = false;
        if (typeof _setTelemetryStaleState === 'function') _setTelemetryStaleState(false);
    }
    
    try {
        if (!event.data) return;
        const d = JSON.parse(event.data);
        
        if (d.type === 'heartbeat') return;
        
        if (d.error) {
            console.error('[OMNI] Engine Error:', d.error);
            showConnStatus(`❌ Engine Error: ${d.error}`, 'error');
            return;
        }
        
        const wsPriceFresh = window.lastWsPriceTs && (Date.now() - window.lastWsPriceTs < 2000);
        if (wsConnected && wsPriceFresh && lastWsPrice) {
            d.price = lastWsPrice; 
        }

        _sseRetryCount = 0; 
        window._lastDataPayload = d;
        window._lastOmniData = d;
        hideConnStatus();

        // --- FORENSIC EVENT LOG LOGIC ---
        if (!window.omniEventLog) window.omniEventLog = [];
        if (!window._prevEventState) window._prevEventState = { regime: null, verdict: null, toxic: false, spoof: false, radarLong: null, radarShort: null };
        
        let newEvents = [];
        const tNow = new Date().toLocaleTimeString('en-US', { hour12: false, hour: '2-digit', minute: '2-digit', second: '2-digit' });
        
        if (d.volume_regime && d.volume_regime !== window._prevEventState.regime) {
            const rCol = d.volume_regime === 'BULL' ? '🟢' : (d.volume_regime === 'BEAR' ? '🔴' : '⚪');
            if (window._prevEventState.regime !== null) {
                newEvents.push(`[${tNow}] ${rCol} REGIME : Flipped to ${d.volume_regime}`);
            }
            window._prevEventState.regime = d.volume_regime;
        }
        
        // Wait for 'd.dna_verdict' mapping. It's actually in d._dna_verdict or we map it via backend. 
        // Wait, the backend returns 'dna_verdict' in the JSON? No, the backend returns `dna_verdict`. 
        if (d.dna_verdict && d.dna_verdict !== window._prevEventState.verdict) {
            let vCol = '⚡';
            if (d.dna_verdict.includes('ABSORPTION')) vCol = '🛡️';
            if (d.dna_verdict.includes('BALANCED')) vCol = '⚖️';
            if (d.dna_verdict.includes('EXHAUSTION')) vCol = '🚨';
            if (window._prevEventState.verdict !== null) {
                newEvents.push(`[${tNow}] ${vCol} VERDICT: ${d.dna_verdict}`);
            }
            window._prevEventState.verdict = d.dna_verdict;
        }
        
        if (d.is_toxic && !window._prevEventState.toxic) {
            newEvents.push(`[${tNow}] ⚠️ RISK   : Extreme High-Frequency Trading`);
            window._prevEventState.toxic = true;
        } else if (!d.is_toxic) {
            window._prevEventState.toxic = false;
        }
        
        const isSpoof = d.spoof_signal && (d.spoof_signal.bid_spoof || d.spoof_signal.ask_spoof);
        if (isSpoof && !window._prevEventState.spoof) {
            newEvents.push(`[${tNow}] 🚨 RISK   : Orderbook Spoofing Detected`);
            window._prevEventState.spoof = true;
        } else if (!isSpoof) {
            window._prevEventState.spoof = false;
        }

        // ── EXIT RADAR AUTO-ALERT ──
        const radarLong = (d.exit_radar && d.exit_radar.long) ? d.exit_radar.long.state : null;
        const radarShort = (d.exit_radar && d.exit_radar.short) ? d.exit_radar.short.state : null;
        let radarChanged = false;
        
        if (radarLong && window._prevEventState.radarLong !== null && radarLong !== window._prevEventState.radarLong) {
            newEvents.push(`[${tNow}] 📡 RADAR  : LONG flipped to ${radarLong}`);
            radarChanged = true;
        }
        window._prevEventState.radarLong = radarLong || window._prevEventState.radarLong;
        
        if (radarShort && window._prevEventState.radarShort !== null && radarShort !== window._prevEventState.radarShort) {
            newEvents.push(`[${tNow}] 📡 RADAR  : SHORT flipped to ${radarShort}`);
            radarChanged = true;
        }
        window._prevEventState.radarShort = radarShort || window._prevEventState.radarShort;

        if (radarChanged && typeof sendTelegramAlert === 'function') {
            if (!window._lastAutoTelegramTs || (Date.now() - window._lastAutoTelegramTs > 10000)) {
                window._lastAutoTelegramTs = Date.now();
                console.log('[OMNI-WS] Exit Radar changed, auto-triggering Telegram Alert...');
                setTimeout(() => sendTelegramAlert(), 500);
            }
        }
        
        if (newEvents.length > 0) {
            window.omniEventLog = [...newEvents, ...window.omniEventLog].slice(0, 100);
            const logBox = document.getElementById('event-log-content');
            if (logBox) {
                logBox.innerHTML = window.omniEventLog.map(ev => {
                    let col = '#a1a1aa';
                    if (ev.includes('REGIME')) col = '#f43f5e';
                    if (ev.includes('VERDICT')) col = '#fbbf24';
                    if (ev.includes('RISK')) col = '#f97316';
                    return `<div style="color:${col}; margin-bottom:4px; padding-bottom:4px; border-bottom:1px solid rgba(255,255,255,0.02); line-height:1.4;">${ev}</div>`;
                }).join('');
            }
        }
        // --------------------------------

        const assetBadge = $('asset-class-badge');
        if (assetBadge) {
            if (d.asset_class) {
                assetBadge.textContent = d.asset_class;
                
                // Construct Binance URL
                const activeSymbol = $('asset-input').value.trim().toUpperCase() || sym;
                assetBadge.href = `https://www.binance.com/en/futures/${activeSymbol}`;
                
                assetBadge.style.display = 'block';
                if (d.asset_class.includes('MAJOR')) {
                    assetBadge.style.color = '#10b981';
                    assetBadge.style.background = 'rgba(16,185,129,0.1)';
                    assetBadge.style.borderColor = 'rgba(16,185,129,0.2)';
                } else if (d.asset_class.includes('MID-CAP')) {
                    assetBadge.style.color = '#f59e0b';
                    assetBadge.style.background = 'rgba(245,158,11,0.1)';
                    assetBadge.style.borderColor = 'rgba(245,158,11,0.2)';
                } else {
                    assetBadge.style.color = '#f43f5e';
                    assetBadge.style.background = 'rgba(244,63,94,0.1)';
                    assetBadge.style.borderColor = 'rgba(244,63,94,0.2)';
                }
            } else {
                assetBadge.style.display = 'none';
            }
        }

        if (d.orderflow) {
            d.orderflow.forEach(pkg => {
                if(typeof orderflowHistory !== 'undefined') {
                    orderflowHistory.push(pkg);
                    if (orderflowHistory.length > (typeof TAPE_MAX !== 'undefined' ? TAPE_MAX : 50)) orderflowHistory.shift();
                }
            });
        }
        if (d.liquidations) {
            d.liquidations.forEach(l => {
                // liqHistory removed for Triple-Lane Forensic Tape
                if(typeof bubbleHistory !== 'undefined') {
                    bubbleHistory.push({
                        x: 1, y: Math.random(), r: Math.sqrt(l.q) / 100,
                        alpha: 1.0, color: l.s === 'BUY' ? '#10b981' : '#f43f5e', ts: Date.now()
                    });
                }
            });
        }
        if (d.divergence_score != null) {
            // absXHistory removed for Triple-Lane Forensic Tape
            const psyCard = $('psy-card');
            if (psyCard) {
                psyCard.classList.remove('card-anomaly-glow-red', 'card-anomaly-glow-green');
                if (d.divergence_score > 0.7) psyCard.classList.add('card-anomaly-glow-green');
                else if (d.divergence_score < -0.7) psyCard.classList.add('card-anomaly-glow-red');
            }
        }

        const mode = d.auto_mode || 'LONG';
        lastAutoMode = mode;

        const _srsiHash = d.srsi_info ? `${d.srsi_info['1m'].k}_${d.srsi_info['3m'].k}_${d.srsi_info['5m'].k}_${d.srsi_info['15m'].k}` : '';
        const _macroHash = (d.ls||{}).ratio + '_' + (d.ls||{}).whale_ratio;
        const _tacticalHash = JSON.stringify(d.retest_zone || {}) + '_' + (d.target_mean || 0) + '_' + mode;
        const _getTakerVal = (typeof _getTaker === 'function') ? _getTaker(d) : 1.0;
        const _coreHash = `${mode}_${d.cvd}_${d.price}_${_getTakerVal}_${d.funding}_${(d.oi||{}).chg_1h}`;
        const _volHash = (d.cvd_velocity||{}).velocity + '_' + _srsiHash;
        const _volumeCardHash = d.volume_regime + '_' + JSON.stringify(d.lte || {});
        const _fpHash = JSON.stringify(d.footprint || []) + '_' + d.absorption_index + '_' + d.tri_factor_price;
        const _wallHash = JSON.stringify(d.wall_pattern || {}) + '_' + JSON.stringify(d.spoof_signal || {});
        const _cvdCanvasHash = d.cvd;
        const _pocCanvasHash = d.poc_price;
        const _momHash = d.momentum_pulse;

        requestAnimationFrame(() => {
          if (_hashes.core !== _coreHash) {
            if (d.atr_multi) {
                const vals = ['1m','5m','15m','1h'].map(tf => {
                    const v = d.atr_multi[tf];
                    if (v == null) return null;
                    return `<span style="color:#71717a;font-size:8px;">${tf.toUpperCase()}</span> ${v}%`;
                }).filter(x => x !== null).join(' <span style="color:rgba(255,255,255,0.1)">|</span> ');
                if ($('atr-multi-vals')) $('atr-multi-vals').innerHTML = vals;
            }
            if(typeof renderExitRadar === 'function') renderExitRadar(d);
            if(typeof renderModeBadge === 'function') renderModeBadge(d, mode);
            if(typeof renderConflictScore === 'function') renderConflictScore(d);
            if(typeof renderSignalBadge === 'function') renderSignalBadge(d, mode);
            if(typeof renderSqueeze === 'function') renderSqueeze(d, mode);
            if(typeof renderStronghold === 'function') renderStronghold(d, sym);
            
            if (d.cvd != null) {
              let txt = Math.abs(d.cvd/1000) >= 1000 ? (d.cvd/1000000).toFixed(2)+'M' : (d.cvd/1000).toFixed(1)+'K';
              if($('cvd')) $('cvd').innerHTML = `<span class="${d.cvd>0?'c-green':'c-red'}">${d.cvd>0?'+':''}$${txt}</span>`;
            }
            const cvdVelEl = $('cvd-vel'), cv = d.cvd_velocity;
            if (cvdVelEl && cv && cv.trend !== 'LOADING') {
              const isBuy = d.cvd >= 0;
              const cfg = { ACCEL:{arrow:isBuy?'▲▲':'▼▼',color:isBuy?'var(--green)':'var(--red)'}, FADING:{arrow:isBuy?'↘':'↗',color:'var(--yellow)'}, REVERSING:{arrow:'⚡',color:'var(--yellow)'}, FLAT:{arrow:'→',color:'var(--text3)'} }[cv.trend] || {arrow:'→',color:'var(--text3)'};
              const va = Math.abs(cv.velocity);
              const vs = va >= 1e6 ? (cv.velocity/1e6).toFixed(1)+'M/m' : va >= 1e3 ? (cv.velocity/1e3).toFixed(0)+'K/m' : va > 0 ? cv.velocity.toFixed(0)+'/m' : '';
              const _mw = va >= 500000 ? '900' : va >= 100000 ? '700' : '600';
              cvdVelEl.innerHTML = `<span style="color:${cfg.color};font-weight:${_mw};">${cfg.arrow} ${cv.trend}${vs?' '+vs:''}</span>`;
            } else if (cvdVelEl && cv) { cvdVelEl.textContent = '⋯'; }

            const t = d.taker || {};
            const tr = t.last != null ? t.last : (d.taker_ratio || 1.0);
            if($('taker')) {
                $('taker').textContent = tr.toFixed(2) + 'x';
                $('taker').className = 'stat-val ' + (tr > 1.1 ? 'c-green' : tr < 0.9 ? 'c-red' : '');
            }
            if (d.funding != null && $('funding')) $('funding').innerHTML = `<span class="${d.funding>0?'c-red':'c-green'}">${Number(d.funding).toFixed(4)}%</span>`;
            if (d.funding_time && $('funding-time')) $('funding-time').textContent = d.funding_time;
            if (d.oi && $('oi')) {
              const oiUsd = (d.oi.current || 0) * (d.price || 0);
              $('oi').innerHTML = `<span class="${d.oi.chg_1h>0?'c-green':'c-red'}">${oiUsd > 0 ? '$'+(typeof fmtM==='function'?fmtM(oiUsd):oiUsd) : '—'}</span>`;
              const oiSub = $('oi-chg-sub');
              if (oiSub) {
                const chg1h = d.oi.chg_1h || 0;
                oiSub.textContent = (chg1h > 0 ? '+' : '') + Number(chg1h).toFixed(2) + '% 1H';
                oiSub.style.color = chg1h > 0 ? 'var(--green)' : chg1h < 0 ? 'var(--red)' : 'var(--text3)';
              }
            }

            const pulseEl = $('taker-pulse');
            if (pulseEl) {
              const tkVal = _getTakerVal;
              const pct = Math.min(95, Math.max(5, (tkVal / (tkVal + 1)) * 100));
              pulseEl.style.width = pct + '%';
              pulseEl.style.background = tkVal > 1.1 ? 'var(--green)' : tkVal < 0.9 ? 'var(--red)' : 'var(--blue)';
            }

            const macdEl = $('macd-badge');
            if (macdEl && d.macd) {
              const tfs = ['15m', '1h', '4h'];
              let bullish = 0, cross = null;
              tfs.forEach(tf => {
                const m = d.macd[tf];
                if (m && m.bullish) bullish++;
                if (m && m.cross === 'CROSS_UP') cross = { tf, dir: '▲' };
                if (m && m.cross === 'CROSS_DN') cross = { tf, dir: '▼' };
              });
              if (cross) {
                macdEl.textContent = `⚡ MACD ${cross.dir} ${cross.tf.toUpperCase()}`;
                macdEl.style.background = cross.dir === '▲' ? 'rgba(0,255,136,0.15)' : 'rgba(255,68,102,0.15)';
                macdEl.style.color = cross.dir === '▲' ? 'var(--green)' : 'var(--red)';
                macdEl.style.animation = 'none';
              } else {
                macdEl.textContent = `MACD ${bullish}/${tfs.length} ${bullish >= 2 ? '▲' : '▼'}`;
                macdEl.style.background = bullish >= 2 ? 'rgba(0,255,136,0.1)' : 'rgba(255,68,102,0.1)';
                macdEl.style.color = bullish >= 2 ? 'var(--green)' : 'var(--red)';
                macdEl.style.animation = 'none';
              }
            }
            _hashes.core = _coreHash;
          }

          if (_hashes.volumeCard !== _volumeCardHash) {
            if(typeof renderVolumeCard === 'function') renderVolumeCard(d);
            _hashes.volumeCard = _volumeCardHash;
          }

          if (_hashes.tactical !== _tacticalHash) {
            if(typeof renderTactical === 'function') renderTactical(d, sym, mode);
            if(typeof renderGrids === 'function') renderGrids(d, mode);
            if(typeof renderFiveGate === 'function') renderFiveGate(d);
            _hashes.tactical = _tacticalHash;
          }

          if (_hashes.srsi !== _srsiHash) {
            if(typeof renderSRSI === 'function') renderSRSI(d);
            if(typeof renderRsiCvdBadge === 'function') renderRsiCvdBadge(d);
            _hashes.srsi = _srsiHash;
          }

          if (_hashes.macro !== _macroHash) {
            if(typeof renderMacroSentiment === 'function') renderMacroSentiment(d);
            if(typeof renderMacroUSDT === 'function') renderMacroUSDT(d);
            _hashes.macro = _macroHash;
          }

          if (_hashes.wall !== _wallHash) {
            if(typeof renderWallIntel === 'function') renderWallIntel(d, sym);
            if(typeof renderWallPattern === 'function') renderWallPattern(d);
            _hashes.wall = _wallHash;
          }

          if (_hashes.fp !== _fpHash) {
            if(typeof renderFootprint === 'function') renderFootprint(d);
            _hashes.fp = _fpHash;
          }

          if (_hashes.vol !== _volHash) {
            if(typeof renderRVOL === 'function') renderRVOL(d);
            if(typeof renderLTE === 'function') renderLTE(d);
            if(typeof window.renderSMCCard === 'function') window.renderSMCCard(d);
            if(typeof renderMtfBias === 'function') renderMtfBias(d);
            if(typeof renderCompression === 'function') renderCompression(d);
            if(typeof _renderPocAlerts === 'function') _renderPocAlerts(d);
            if(typeof renderPsychologyDNA === 'function') renderPsychologyDNA(d);
            _latestSrsiInfo = d.srsi_info;
            if(typeof _drawSrsiCanvas === 'function') _drawSrsiCanvas();
            if(typeof _drawRsiCanvas === 'function') _drawRsiCanvas();
            _hashes.vol = _volHash;
          }

          if (_hashes.cvdCanvas !== _cvdCanvasHash) {
            if(typeof _drawCvdCanvas === 'function') _drawCvdCanvas(d);
            _hashes.cvdCanvas = _cvdCanvasHash;
          }

          if (_hashes.pocCanvas !== _pocCanvasHash) {
            if(typeof _drawPocCanvas === 'function') _drawPocCanvas(d);
            _hashes.pocCanvas = _pocCanvasHash;
          }

          if (_hashes.mom !== _momHash) {
            if(typeof _drawMomentumPulse === 'function') _drawMomentumPulse(d);
            _hashes.mom = _momHash;
          }

          if(typeof _updateCounterArm === 'function') _updateCounterArm(d);
          if(typeof _renderPriceFallback === 'function') _renderPriceFallback(d, sym);
        });
    } catch(e) { console.error('[OMNI] SSE Error:', e); }
  };

  window.omniEventSource.onerror = function() {
    if (isRunning) {
        const delay = _backoffDelay(_sseRetryCount);
        _sseRetryCount++;
        if (_sseRetryCount >= _MAX_RETRIES) {
          showConnStatus(`❌ SSE Failed after ${_MAX_RETRIES} retries — refresh page`, 'error');
          console.error('[OMNI] SSE max retries reached.');
          window.omniEventSource.close();
          return;
        }
        console.error(`[OMNI] SSE disconnected. Retry #${_sseRetryCount} in ${(delay/1000).toFixed(1)}s`);
        showConnStatus(`❌ SSE Disconnected. Retry #${_sseRetryCount} in ${(delay/1000).toFixed(1)}s...`, 'error');
        window.omniEventSource.close();
        setTimeout(() => { if (isRunning) window.startOmniStream(sym); }, delay);
    }
  };
}

// ── TELEMETRY WATCHDOG STATE MANAGER (Edge Case 1) ──
window._setTelemetryStaleState = function(isStale) {
    const grid = document.getElementById('sortable-grid');
    if (!grid) return;
    
    let overlay = document.getElementById('omni-stale-overlay');
    
    if (isStale) {
        grid.style.transition = 'opacity 0.5s ease';
        grid.style.opacity = '0.35';
        grid.style.pointerEvents = 'none'; // Lock interactions for trade safety
        
        if (!overlay) {
            overlay = document.createElement('div');
            overlay.id = 'omni-stale-overlay';
            overlay.style.position = 'fixed';
            overlay.style.top = '100px';
            overlay.style.left = '50%';
            overlay.style.transform = 'translateX(-50%)';
            overlay.style.zIndex = '99999';
            overlay.style.background = 'rgba(239, 68, 68, 0.12)';
            overlay.style.border = '1px solid rgba(239, 68, 68, 0.35)';
            overlay.style.borderRadius = '16px';
            overlay.style.padding = '12px 24px';
            overlay.style.backdropFilter = 'blur(12px)';
            overlay.style.webkitBackdropFilter = 'blur(12px)';
            overlay.style.boxShadow = '0 8px 32px 0 rgba(239, 68, 68, 0.18)';
            overlay.style.display = 'flex';
            overlay.style.alignItems = 'center';
            overlay.style.gap = '10px';
            overlay.style.color = '#ef4444';
            overlay.style.fontFamily = 'var(--mono)';
            overlay.style.fontSize = '12px';
            overlay.style.fontWeight = 'bold';
            overlay.style.letterSpacing = '1px';
            overlay.style.animation = 'pulse-stale 1.5s infinite';
            
            overlay.innerHTML = `
                <span class="pulse-dot" style="width: 8px; height: 8px; background: #ef4444; border-radius: 50%; display: inline-block;"></span>
                <span>⚠️ TELEMETRY STALE - MEMULIHKAN ALIRAN DATA...</span>
            `;
            
            if (!document.getElementById('omni-pulse-stale-style')) {
                const style = document.createElement('style');
                style.id = 'omni-pulse-stale-style';
                style.textContent = `
                    @keyframes pulse-stale {
                        0% { opacity: 0.6; }
                        50% { opacity: 1.0; }
                        100% { opacity: 0.6; }
                    }
                `;
                document.head.appendChild(style);
            }
            
            document.body.appendChild(overlay);
        }
    } else {
        grid.style.opacity = '1.0';
        grid.style.pointerEvents = 'auto';
        if (overlay) overlay.remove();
    }
};

console.log('[OMNI-WS] Module Initialized ✅');
