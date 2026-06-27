// ── OMNI CANVAS ENGINE ──
// Graphics and CanvasRenderingContext2D ops

function _drawMomentumPulse(d) {
  const canvas = $('momentum-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  ctx.scale(dpr, dpr);

  const pulse = d.momentum_pulse || 0;
  momentumHistory.push({ pulse, ts: Date.now() });
  if (momentumHistory.length > MOMENTUM_MAX) momentumHistory.shift();

  ctx.clearRect(0, 0, rect.width, rect.height);
  
  const w = rect.width / MOMENTUM_MAX;
  const mid = rect.height / 2;
  
  // Scaling based on history
  const maxPulse = Math.max(...momentumHistory.map(m => Math.abs(m.pulse))) || 1000;

  momentumHistory.forEach((m, i) => {
    const x = i * w;
    const h = (Math.abs(m.pulse) / maxPulse) * (mid - 2);
    const color = m.pulse > 0 ? `rgba(16, 185, 129, ${0.3 + (h/mid)*0.7})` : `rgba(244, 63, 94, ${0.3 + (h/mid)*0.7})`;
    
    ctx.fillStyle = color;
    if (m.pulse > 0) ctx.fillRect(x, mid - h, w - 0.5, h);
    else ctx.fillRect(x, mid, w - 0.5, h);
  });

  // Zero line
  ctx.strokeStyle = 'rgba(255,255,255,0.05)';
  ctx.setLineDash([2, 2]);
  ctx.beginPath(); ctx.moveTo(0, mid); ctx.lineTo(rect.width, mid); ctx.stroke();
  ctx.setLineDash([]);
  
  // Phase 4.2: Exhaustion Detector Overlay
  if (d.momentum_exhausted) {
    ctx.fillStyle = 'rgba(245, 158, 11, 0.8)'; // amber
    ctx.font = 'bold 9px monospace';
    ctx.textAlign = 'right';
    ctx.fillText('⚠ EXHAUSTED', rect.width - 5, 12);
  }
}


// ── RENDER: CVD Canvas Sparkline (Directional Coloring) ──────────────────────
function _drawCvdCanvas(d) {
  const canvas = $('cvd-canvas');
  if (!canvas || !d.cvd_velocity || !d.cvd_velocity.history || d.cvd_velocity.history.length < 3) return;

  const hCvd   = d.cvd_velocity.history;
  const hPrice = d.cvd_velocity.price_history || [];
  const hTs    = d.cvd_velocity.timestamps || [];

  // DPI-aware sizing
  const dpr  = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  const W    = rect.width;
  const H    = rect.height;
  canvas.width  = W * dpr;
  canvas.height = H * dpr;
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);

  // Layout constants
  const padL = 0, padR = 0, padT = 4, padB = 16; // bottom padding for timestamps
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  // CVD normalization
  const mnCvd  = Math.min(...hCvd), mxCvd = Math.max(...hCvd);
  const midCvd = (mxCvd + mnCvd) / 2;
  const rngCvd = Math.max(mxCvd - mnCvd, 5000); // More sensitive than 20k

  function cvdY(v) { return padT + plotH - ((v - (midCvd - rngCvd/2)) / rngCvd * plotH); }
  function xPos(i, len) { return padL + (i / Math.max(len - 1, 1)) * plotW; }

  // Price normalization (independent Y-axis)
  let priceYFn = null;
  if (hPrice.length > 2) {
    const mnP  = Math.min(...hPrice), mxP = Math.max(...hPrice);
    const midP = (mxP + mnP) / 2;
    const rngP = Math.max(mxP - mnP, midP * 0.0001); // 0.01% min range for high-res micro movements
    priceYFn = (p) => padT + plotH - ((p - (midP - rngP/2)) / rngP * plotH);
  }

  // Clear
  ctx.clearRect(0, 0, W, H);

  // ── Layer 1: Gap Fill (between CVD and Price) ──
  if (priceYFn && hPrice.length === hCvd.length) {
    const isAix = d.aix && d.aix.active;
    if (isAix) {
      ctx.beginPath();
      for (let i = 0; i < hCvd.length; i++) {
        const x = xPos(i, hCvd.length);
        const y = cvdY(hCvd[i]);
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      for (let i = hPrice.length - 1; i >= 0; i--) {
        ctx.lineTo(xPos(i, hPrice.length), priceYFn(hPrice[i]));
      }
      ctx.closePath();
      ctx.fillStyle = 'rgba(255, 215, 0, 0.12)';
      ctx.fill();
    }
  }

  if (priceYFn && hPrice.length > 2) {
    ctx.beginPath();
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.45)'; // Brighter
    ctx.lineWidth = 1;
    ctx.shadowBlur = 4; ctx.shadowColor = 'rgba(255,255,255,0.2)'; // Add glow for visibility
    for (let i = 0; i < hPrice.length; i++) {
      const x = xPos(i, hPrice.length);
      const y = priceYFn(hPrice[i]);
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.shadowBlur = 0; // Reset shadow
  }

  // ── Layer 3: CVD Line (per-segment directional coloring) ──
  ctx.lineWidth   = 1.8;
  ctx.lineCap     = 'round';
  ctx.lineJoin    = 'round';
  for (let i = 1; i < hCvd.length; i++) {
    const x0 = xPos(i - 1, hCvd.length);
    const y0 = cvdY(hCvd[i - 1]);
    const x1 = xPos(i, hCvd.length);
    const y1 = cvdY(hCvd[i]);
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x1, y1);
    ctx.strokeStyle = hCvd[i] >= hCvd[i - 1] ? '#00ff88' : '#ff4466';
    ctx.stroke();
  }

  // ── Layer 4: Timestamp Labels (X-axis) ──
  if (hTs.length > 2) {
    ctx.font      = '9px JetBrains Mono, monospace';
    ctx.fillStyle = 'rgba(113, 113, 122, 0.8)';
    ctx.textAlign = 'center';
    const labelCount = Math.min(5, hTs.length);
    const step = Math.floor((hTs.length - 1) / (labelCount - 1));
    for (let li = 0; li < labelCount; li++) {
      const idx = Math.min(li * step, hTs.length - 1);
      const ts  = hTs[idx];
      const dt  = new Date(ts * 1000);
      const hh  = String(dt.getHours()).padStart(2, '0');
      const mm  = String(dt.getMinutes()).padStart(2, '0');
      const ss  = String(dt.getSeconds()).padStart(2, '0');
      const x   = xPos(idx, hTs.length);
      ctx.fillText(`${hh}:${mm}:${ss}`, x, H - 2);
    }
  }
}


// ── RENDER: POC Canvas Sparkline (Value Trend) ──────────────────────────────
function _drawPocCanvas(d) {
  const canvas = $('poc-canvas');
  if (!canvas || !d.poc_history || !d.poc_history.history || d.poc_history.history.length < 3) return;

  const hPoc   = d.poc_history.history;
  const hPrice = d.poc_history.price_history || [];
  
  // DPI-aware sizing
  const dpr  = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  const W    = rect.width;
  const H    = rect.height;
  canvas.width  = W * dpr;
  canvas.height = H * dpr;
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);

  const padL = 0, padR = 0, padT = 4, padB = 16;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  // Shared Y-axis Normalization (Price & POC)
  const combined = hPrice.length > 2 ? [...hPoc, ...hPrice] : hPoc;
  const mnVal = Math.min(...combined);
  const mxVal = Math.max(...combined);
  const midVal = (mxVal + mnVal) / 2;
  const rngVal = Math.max(mxVal - mnVal, midVal * 0.001); // 0.1% min range

  function pocY(v) { return padT + plotH - ((v - (midVal - rngVal/2)) / rngVal * plotH); }
  function xPos(i, len) { return padL + (i / Math.max(len - 1, 1)) * plotW; }
  const priceYFn = hPrice.length > 2 ? pocY : null;

  ctx.clearRect(0, 0, W, H);

  // Layer 1: Price Reference (Dashed)
  if (priceYFn && hPrice.length > 2) {
    ctx.beginPath();
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = 'rgba(255, 255, 255, 0.15)';
    ctx.lineWidth = 1;
    for (let i = 0; i < hPrice.length; i++) {
      const x = xPos(i, hPrice.length);
      const y = priceYFn(hPrice[i]);
      i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.setLineDash([]);
  }

  // Layer 2: POC Line (Amber)
  ctx.beginPath();
  ctx.lineWidth = 2;
  ctx.strokeStyle = '#fbbf24';
  ctx.shadowBlur = 8;
  ctx.shadowColor = 'rgba(251, 191, 36, 0.3)';
  for (let i = 0; i < hPoc.length; i++) {
    const x = xPos(i, hPoc.length);
    const y = pocY(hPoc[i]);
    i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.shadowBlur = 0;

  // Update numerical label
  const pocValEl = $('poc-price-val');
  if (pocValEl && d.poc_price) {
    pocValEl.textContent = '$' + fmtPrice(d.poc_price, d.symbol);
  }

  // Task 1.5: Area Shading for Divergence
  if (priceYFn && hPrice.length === hPoc.length) {
    const isTrap = d.tri_factor_signal === 'INSTITUTIONAL_TRAP';
    const isHighDiv = d.poc_metrics && Math.abs(d.poc_metrics.div_pct) > 0.4;
    
    if (isTrap || isHighDiv) {
      ctx.beginPath();
      for (let i = 0; i < hPoc.length; i++) {
        const x = xPos(i, hPoc.length);
        const y = pocY(hPoc[i]);
        i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
      }
      for (let i = hPrice.length - 1; i >= 0; i--) {
        ctx.lineTo(xPos(i, hPrice.length), priceYFn(hPrice[i]));
      }
      ctx.closePath();
      ctx.fillStyle = isTrap ? 'rgba(244, 63, 94, 0.15)' : 'rgba(251, 191, 36, 0.08)';
      ctx.fill();
    }
  }
}


function _drawFrvp() {
    const canvas = $('frvp-canvas');
    if (!canvas || !_frvpData) return;
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;
    ctx.scale(dpr, dpr);
    const w = rect.width;
    const h = rect.height;

    const sortedKeys = Object.keys(_frvpData).sort((a, b) => Number(b) - Number(a));
    if (sortedKeys.length === 0) return;

    let totalVol = 0;
    let maxBinVol = 0;
    const bins = sortedKeys.map(k => {
        const p = Number(k);
        const v = _frvpData[k].buy + _frvpData[k].sell;
        totalVol += v;
        if (v > maxBinVol) { maxBinVol = v; }
        return { p, v };
    });

    // VAL/VAH/POC from Backend Co-op (Single Source of Truth)
    const vah = _frvpVa.vah || 0;
    const val = _frvpVa.val || 0;
    const pocPrice = _frvpVa.poc || 0;

    const pad = 10;
    const pMin = bins[bins.length-1].p;
    const pMax = bins[0].p;
    const getY = (p) => pad + (h - 2 * pad) * (1 - (p - pMin) / (pMax - pMin || 1));

    // Draw Histogram
    bins.forEach(b => {
        const y = getY(b.p);
        const barW = (b.v / maxBinVol) * (w - 20);
        const isVA = b.p <= vah && b.p >= val;
        
        ctx.fillStyle = isVA ? 'rgba(34, 211, 238, 0.4)' : 'rgba(255, 255, 255, 0.05)';
        if (b.p === pocPrice) ctx.fillStyle = '#fbbf24';
        
        ctx.fillRect(0, y - 1, barW, 2);
    });

    // VAL/VAH Border (Glassmorphism)
    const yVAH = getY(vah);
    const yVAL = getY(val);
    ctx.strokeStyle = 'rgba(34, 211, 238, 0.6)';
    ctx.setLineDash([4, 2]);
    ctx.lineWidth = 1;
    ctx.strokeRect(0, yVAH, w, yVAL - yVAH);
    ctx.setLineDash([]);
}


// ── SRSI CANVAS: Per-Candle Historical Renderer ─────────────────────────────
function _drawSrsiCanvas() {
  const canvas = $('srsi-canvas');
  if (!canvas) return;
  const info = _latestSrsiInfo && _latestSrsiInfo[window._activeSrsiTf];
  const kH = info && info.k_hist ? info.k_hist : [];
  const dH = info && info.d_hist ? info.d_hist : [];
  const len = Math.min(kH.length, dH.length);

  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  const W = rect.width, H = rect.height;
  canvas.width = W * dpr;
  canvas.height = H * dpr;
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);

  const badge = $('srsi-div-badge');
  if (badge) {
    if (info && info.divergence && info.divergence !== 'NONE') {
      badge.style.display = 'inline-block';
      badge.textContent = `DIV: ${info.divergence.substring(0,4)}`;
      badge.style.color = info.divergence === 'BULLISH' ? '#10b981' : '#f43f5e';
      badge.style.background = info.divergence === 'BULLISH' ? 'rgba(16,185,129,0.1)' : 'rgba(244,63,94,0.1)';
      badge.style.border = `1px solid ${info.divergence === 'BULLISH' ? 'rgba(16,185,129,0.3)' : 'rgba(244,63,94,0.3)'}`;
    } else {
      badge.style.display = 'none';
    }
  }

  if (len < 5) {
    ctx.clearRect(0, 0, W, H);
    ctx.font = '10px JetBrains Mono, monospace';
    ctx.fillStyle = 'rgba(113,113,122,0.5)';
    ctx.textAlign = 'center';
    ctx.fillText('Waiting for SRSI candle data...', W / 2, H / 2);
    return;
  }

  // Align arrays from tail
  const kArr = kH.slice(-len);
  const dArr = dH.slice(-len);

  const padL = 28, padR = 28, padT = 6, padB = 18;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const yVal = v => padT + plotH - (v / 100 * plotH);
  const xPos = i => padL + (i / Math.max(len - 1, 1)) * plotW;

  ctx.clearRect(0, 0, W, H);

  // ── Layer 0: Overbought/Oversold Zone Fills ──
  ctx.fillStyle = 'rgba(255,68,102,0.06)';
  ctx.fillRect(padL, yVal(100), plotW, yVal(80) - yVal(100));
  ctx.fillStyle = 'rgba(0,255,136,0.06)';
  ctx.fillRect(padL, yVal(20), plotW, yVal(0) - yVal(20));

  // ── Layer 1: Reference Lines (80, 50, 20) ──
  [80, 50, 20].forEach(level => {
    const y = yVal(level);
    ctx.beginPath();
    ctx.setLineDash(level === 50 ? [4, 4] : [2, 4]);
    ctx.strokeStyle = level === 50 ? 'rgba(255,255,255,0.12)' : 'rgba(255,255,255,0.07)';
    ctx.lineWidth = 0.8;
    ctx.moveTo(padL, y);
    ctx.lineTo(padL + plotW, y);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.font = '8px JetBrains Mono, monospace';
    ctx.fillStyle = 'rgba(113,113,122,0.6)';
    ctx.textAlign = 'right';
    ctx.fillText(String(level), padL - 4, y + 3);
  });

  // ── Layer 2: %D Line (dashed teal — signal MA) ──
  ctx.beginPath();
  ctx.setLineDash([4, 3]);
  ctx.strokeStyle = '#5eead4';
  ctx.lineWidth = 1.3;
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  for (let i = 0; i < len; i++) {
    const x = xPos(i), y = yVal(dArr[i]);
    i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.setLineDash([]);

  // ── Layer 3: %K Line (solid, per-segment directional coloring) ──
  ctx.lineWidth = 1.8;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  for (let i = 1; i < len; i++) {
    const x0 = xPos(i - 1), y0 = yVal(kArr[i - 1]);
    const x1 = xPos(i), y1 = yVal(kArr[i]);
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x1, y1);
    ctx.strokeStyle = kArr[i] >= kArr[i - 1] ? '#00ccff' : '#ff6b8a';
    ctx.stroke();
  }

  // ── Layer 4: Cross Markers (computed client-side from history) ──
  for (let i = 1; i < len; i++) {
    const kPrev = kArr[i-1], kCur = kArr[i];
    const dPrev = dArr[i-1], dCur = dArr[i];
    let cross = '';
    if (kPrev <= dPrev && kCur > dCur) cross = 'UP';
    else if (kPrev >= dPrev && kCur < dCur) cross = 'DOWN';
    if (cross) {
      const x = xPos(i), y = yVal(kCur);
      ctx.beginPath();
      ctx.arc(x, y, 3, 0, Math.PI * 2);
      ctx.fillStyle = cross === 'UP' ? '#22c55e' : '#ef4444';
      ctx.fill();
    }
  }

  // ── Layer 5: Current K/D Values (right edge labels) ──
  const lastK = kArr[len - 1], lastD = dArr[len - 1];
  ctx.font = '9px JetBrains Mono, monospace';
  ctx.textAlign = 'left';
  const ky = yVal(lastK);
  ctx.fillStyle = '#00ccff';
  ctx.fillText(lastK.toFixed(0), padL + plotW + 4, Math.max(padT + 8, Math.min(H - padB - 2, ky + 3)));
  const dy = yVal(lastD);
  ctx.fillStyle = '#5eead4';
  const dLabelY = Math.abs(dy - ky) < 12 ? dy + 12 : dy + 3;
  ctx.fillText(lastD.toFixed(0), padL + plotW + 4, Math.max(padT + 8, Math.min(H - padB - 2, dLabelY)));

  // ── Layer 6: Candle Timestamps (X-axis, derived from TF interval) ──
  const interval = _TF_SECONDS[window._activeSrsiTf] || 300;
  const nowSec = Date.now() / 1000;
  ctx.font = '8px JetBrains Mono, monospace';
  ctx.fillStyle = 'rgba(113,113,122,0.7)';
  ctx.textAlign = 'center';
  const labelCount = Math.min(5, len);
  const step = Math.floor((len - 1) / Math.max(labelCount - 1, 1));
  for (let li = 0; li < labelCount; li++) {
    const idx = Math.min(li * step, len - 1);
    const candleTs = nowSec - (len - 1 - idx) * interval;
    const dt = new Date(candleTs * 1000);
    const hh = String(dt.getHours()).padStart(2, '0');
    const mm = String(dt.getMinutes()).padStart(2, '0');
    ctx.fillText(`${hh}:${mm}`, xPos(idx), H - 3);
  }
}


// ── RSI(13) CANVAS: Per-Candle Historical + SMA(13) Smoothing ────────────────
function _drawRsiCanvas() {
  const canvas = $('rsi-canvas');
  if (!canvas) return;
  const info = _latestSrsiInfo && _latestSrsiInfo[window._activeSrsiTf];
  const rsiH = info && info.rsi_hist ? info.rsi_hist : [];
  const len = rsiH.length;

  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  const W = rect.width, H = rect.height;
  canvas.width = W * dpr;
  canvas.height = H * dpr;
  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);

  // Update TF label
  const tfLabel = $('rsi-canvas-tf-label');
  if (tfLabel) tfLabel.textContent = window._activeSrsiTf.toUpperCase();

  if (len < 5) {
    ctx.clearRect(0, 0, W, H);
    ctx.font = '10px JetBrains Mono, monospace';
    ctx.fillStyle = 'rgba(113,113,122,0.5)';
    ctx.textAlign = 'center';
    ctx.fillText('Waiting for RSI candle data...', W / 2, H / 2);
    return;
  }

  const rsiArr = rsiH.slice(-len);

  // Compute SMA(13) of RSI
  let smaPeriod = window._armState?.rsiSmaLen?.[window._activeSrsiTf] || 14;
  smaPeriod = parseInt(smaPeriod);
  if (isNaN(smaPeriod) || smaPeriod < 2) smaPeriod = 14;
  
  const smaArr = [];
  for (let i = 0; i < len; i++) {
    if (i < smaPeriod - 1) {
      smaArr.push(null);
    } else {
      let sum = 0;
      for (let j = i - smaPeriod + 1; j <= i; j++) sum += rsiArr[j];
      smaArr.push(sum / smaPeriod);
    }
  }

  const padL = 28, padR = 4, padT = 6, padB = 18;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const yVal = v => padT + plotH - (v / 100 * plotH);
  const xPos = i => padL + (i / Math.max(len - 1, 1)) * plotW;

  ctx.clearRect(0, 0, W, H);

  // ── Layer 0: Overbought/Oversold Zone Fills ──
  ctx.fillStyle = 'rgba(255,68,102,0.06)';
  ctx.fillRect(padL, yVal(100), plotW, yVal(70) - yVal(100));
  ctx.fillStyle = 'rgba(0,255,136,0.06)';
  ctx.fillRect(padL, yVal(30), plotW, yVal(0) - yVal(30));

  // ── Layer 1: Reference Lines (70, 50, 30) ──
  [70, 50, 30].forEach(level => {
    const y = yVal(level);
    ctx.beginPath();
    ctx.setLineDash(level === 50 ? [4, 4] : [2, 4]);
    ctx.strokeStyle = level === 50 ? 'rgba(255,255,255,0.12)' : 'rgba(255,255,255,0.07)';
    ctx.lineWidth = 0.8;
    ctx.moveTo(padL, y);
    ctx.lineTo(padL + plotW, y);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.font = '8px JetBrains Mono, monospace';
    ctx.fillStyle = 'rgba(113,113,122,0.6)';
    ctx.textAlign = 'right';
    ctx.fillText(String(level), padL - 4, y + 3);
  });

  // ── Layer 2: SMA(13) Line (dashed purple — smoothing) ──
  ctx.beginPath();
  ctx.setLineDash([4, 3]);
  ctx.strokeStyle = '#a78bfa';
  ctx.lineWidth = 1.3;
  ctx.lineJoin = 'round';
  ctx.lineCap = 'round';
  let smaStarted = false;
  for (let i = 0; i < len; i++) {
    if (smaArr[i] === null) continue;
    const x = xPos(i), y = yVal(smaArr[i]);
    if (!smaStarted) { ctx.moveTo(x, y); smaStarted = true; }
    else ctx.lineTo(x, y);
  }
  ctx.stroke();
  ctx.setLineDash([]);

  // ── Layer 3: RSI Line (solid, per-segment directional coloring) ──
  ctx.lineWidth = 1.8;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  for (let i = 1; i < len; i++) {
    const x0 = xPos(i - 1), y0 = yVal(rsiArr[i - 1]);
    const x1 = xPos(i), y1 = yVal(rsiArr[i]);
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x1, y1);
    ctx.strokeStyle = rsiArr[i] >= rsiArr[i - 1] ? '#f59e0b' : '#ff6b8a';
    ctx.stroke();
  }

  // ── Update header DOM labels (R / S values) ──
  const lastRsi = rsiArr[len - 1];
  const lastSma = smaArr[len - 1];
  const rLabel = $('rsi-val-label');
  const sLabel = $('rsi-sma-label');
  if (rLabel) rLabel.textContent = lastRsi.toFixed(2);
  if (sLabel) sLabel.textContent = lastSma !== null ? lastSma.toFixed(2) : '—';

  // ── Layer 4: Candle Timestamps (X-axis) ──
  const interval = _TF_SECONDS[window._activeSrsiTf] || 300;
  const nowSec = Date.now() / 1000;
  ctx.font = '8px JetBrains Mono, monospace';
  ctx.fillStyle = 'rgba(113,113,122,0.7)';
  ctx.textAlign = 'center';
  const labelCount = Math.min(5, len);
  const step = Math.floor((len - 1) / Math.max(labelCount - 1, 1));
  for (let li = 0; li < labelCount; li++) {
    const idx = Math.min(li * step, len - 1);
    const candleTs = nowSec - (len - 1 - idx) * interval;
    const dt = new Date(candleTs * 1000);
    const hh = String(dt.getHours()).padStart(2, '0');
    const mm = String(dt.getMinutes()).padStart(2, '0');
    ctx.fillText(`${hh}:${mm}`, xPos(idx), H - 3);
  }
}




function updateTape(data) {
  const canvas = $('tape-canvas');
  if(!canvas) return;
  const ctx = canvas.getContext('2d');
  
  // High-DPI scaling
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  ctx.scale(dpr, dpr);

  // ── Sync Tape Buffers ──
  tapeHistory.push({
    cvd: data.cvd || 0,
    ts: Date.now()
  });
  if(tapeHistory.length > TAPE_MAX) tapeHistory.shift();

  // DNA & ABS push REMOVED here — authoritative push is in renderPsychologyDNA()
  // This prevents double-push into dnaHistory/absHistory per tick

  // ── Triple-Lane Geometry (Proportional) ──
  const gutter = 42;
  const drawW  = rect.width - gutter;
  const w      = drawW / TAPE_MAX;
  
  const lanes  = [
    {id:'FLOW', y:4,  h:40},
    {id:'DNA',  y:48, h:16},
    {id:'ABS',  y:68, h:16}
  ];

  // Draw Gutter Labels
  ctx.font = '7px JetBrains Mono'; ctx.textAlign = 'left';
  ctx.fillStyle = 'rgba(255,255,255,0.85)';
  lanes.forEach(l => ctx.fillText(l.id, 8, l.y + l.h/2 + 3));

  // ── Lane 1: FLOW (CVD) ──
  const maxCvd = Math.max(...tapeHistory.map(d=>Math.abs(d.cvd))) || 1;
  tapeHistory.forEach((d, i) => {
    const x = gutter + (i * w);
    const h = (Math.abs(d.cvd) / maxCvd) * (lanes[0].h/2 - 2);
    ctx.fillStyle = d.cvd > 0 ? 'rgba(0, 255, 136, 0.6)' : 'rgba(255, 68, 102, 0.6)';
    if(d.cvd > 0) ctx.fillRect(x, lanes[0].y + lanes[0].h/2 - h, w-0.5, h);
    else          ctx.fillRect(x, lanes[0].y + lanes[0].h/2, w-0.5, h);
  });

  // ── Lane 2: DNA ──
  dnaHistory.forEach((d, i) => {
    const x = gutter + (i * w);
    ctx.fillStyle = _dnaColorMap[d.cls] || _dnaColorMap['dna-neut'];
    ctx.fillRect(x, lanes[1].y, w - 0.5, lanes[1].h);
  });

  // ── Lane 3: ABS ──
  absHistory.forEach((d, i) => {
    const x = gutter + (i * w);
    if(d.side !== 'NONE') {
        ctx.fillStyle = d.side === 'LONG' ? '#f59e0b' : '#f43f5e';
        ctx.fillRect(x, lanes[2].y, w - 0.5, lanes[2].h);
    } else {
        ctx.fillStyle = 'rgba(255,255,255,0.02)';
        ctx.fillRect(x, lanes[2].y, w - 0.5, lanes[2].h);
    }
  });

  // Separators
  ctx.strokeStyle = 'rgba(255,255,255,0.04)';
  lanes.forEach(l => {
      ctx.beginPath(); ctx.moveTo(0, l.y + l.h + 2); ctx.lineTo(rect.width, l.y + l.h + 2); ctx.stroke();
  });

  // ── IMPACT BUBBLES OVERLAY (v19.0) ──
  renderImpactBubbles(ctx, gutter, drawW, rect.height);
}
