// ── OMNI RENDER ENGINE ──
// Pure DOM manipulation and UI updates


function renderImpactBubbles(ctx, gutter, drawW, canvasH) {
    bubbleHistory.forEach((b, i) => {
        const age = (Date.now() - b.ts) / 1000;
        if (age > 5) { bubbleHistory.splice(i, 1); return; }
        
        // Bubbles float from right to left
        const x = (gutter + drawW) - (age * (drawW / 5));
        const y = 30 + (b.y * (canvasH - 60));
        
        ctx.beginPath();
        ctx.arc(x, y, b.r * (1 + age), 0, Math.PI*2);
        ctx.fillStyle = b.color.replace(')', `, ${1 - age/5})`).replace('rgb', 'rgba');
        ctx.fill();
        
        // Pulse effect
        if (age < 0.5) {
            ctx.strokeStyle = '#fff';
            ctx.lineWidth = 1;
            ctx.stroke();
        }
    });
}


// ── ORDERFLOW FOOTPRINT (v17.11) ─────────────────────────────────────────────
function renderFootprint(d) {
  const ladder = $('fp-ladder');
  if (!ladder) return;
  
  if (d.stb_crash_guard) {
    ladder.innerHTML = '<div style="text-align:center; padding: 20px; color: #f43f5e; font-size: 11px; font-weight: 600; border: 1px dashed #f43f5e; border-radius: 4px;">⚠️ FOOTPRINT DISABLED<br><br>OpenWrt CPU Load > 85%<br>(Crash-Guard Active)</div>';
    return;
  }
  
  if (!d.footprint || d.footprint.length === 0) {
    ladder.innerHTML = '';
    return;
  }

  // Find POC (Point of Control)
  let pocPrice = null;
  let pocVol = 0;
  d.footprint.forEach(row => {
    const vol = row.b + row.s;
    if (vol > pocVol) {
      pocVol = vol;
      pocPrice = row.p;
    }
  });

  const maxVol = Math.max(...d.footprint.map(x => x.b + x.s)) || 1;
  const sym = d.symbol;

  // Phase 4.1: Absorption Marker
  let absHeader = ladder.querySelector('.fp-abs-header');
  if (d.absorption_index > 0) {
     if (!absHeader) {
       absHeader = document.createElement('div');
       absHeader.className = 'fp-abs-header';
       ladder.insertBefore(absHeader, ladder.firstChild);
     }
     absHeader.style.cssText = 'font-size: 10px; color: #f59e0b; text-align: center; margin-bottom: 8px; padding: 4px; border: 1px solid rgba(245, 158, 11, 0.3); background: rgba(245, 158, 11, 0.1); border-radius: 4px;';
     absHeader.textContent = `🛡️ INSTITUTIONAL ABSORPTION (AIx: ${d.absorption_index})`;
  } else if (absHeader) {
     absHeader.remove();
  }

  // Tri-Factor context: absorption price and TP level from backend
  const triSignal = d.tri_factor_signal || 'NONE';
  const triPrice  = d.tri_factor_price  || 0;
  const triTp     = d.tri_factor_tp     || 0;
  const isLongAbs = triSignal === 'ABSORPTION_LONG';
  const isShortAbs = triSignal === 'ABSORPTION_SHORT';

  let existingRows = ladder.querySelectorAll('.footprint-row');
  let rowCount = 0;

  d.footprint.forEach((row, i) => {
    const buyPct = (row.b / maxVol) * 100;
    const sellPct = (row.s / maxVol) * 100;
    const net = row.b - row.s;
    const isPoc = row.p === pocPrice;

    // Task 2.1: Absorption highlighter — gold for LONG, red for SHORT
    const isAbsorption = triPrice > 0 && Math.abs(row.p - triPrice) < (triPrice * 0.0002);
    // Task 2.2: TP marker — weakest opposing bucket
    const isTpLevel = triTp > 0 && Math.abs(row.p - triTp) < (triTp * 0.0002);

    let rowBorder = '1px solid transparent';
    let rowBg = 'transparent';
    let boxShadow = 'none';
    if (isPoc) {
      rowBg = 'rgba(255, 255, 255, 0.06)';
      rowBorder = '1px solid rgba(255, 255, 255, 0.2)';
    }
    if (isAbsorption) {
      rowBorder = isLongAbs ? '1px solid #f59e0b' : '1px solid #f43f5e';
      boxShadow = isLongAbs ? '0 0 6px rgba(245,158,11,0.4)' : '0 0 6px rgba(244,63,94,0.4)';
      rowBg = isLongAbs ? 'rgba(245,158,11,0.08)' : 'rgba(244,63,94,0.08)';
    }

    const pocLabel = isPoc ? '<span style="font-size: 8px; color: #fbbf24; margin-right: 4px;">POC</span>' : '';
    const absLabel = isAbsorption ? `<span style="font-size: 7px; font-weight:700; color:${isLongAbs ? '#f59e0b' : '#f43f5e'}; margin-right:3px;">${isLongAbs ? '▲ABS' : '▼ABS'}</span>` : '';
    const tpLabel = isTpLevel && !isAbsorption ? '<span style="font-size: 7px; color: #22c55e; margin-right: 3px;">🎯TP</span>' : '';

    let rowEl = existingRows[i];
    if (!rowEl) {
      rowEl = document.createElement('div');
      rowEl.className = 'footprint-row';
      rowEl.innerHTML = `
        <div class="fp-price"></div>
        <div class="fp-vol-box buy-box">
          <div class="fp-vol-fill fp-buy-fill"></div>
          <div class="fp-vol-text buy-text"></div>
        </div>
        <div class="fp-vol-box sell-box">
          <div class="fp-vol-fill fp-sell-fill"></div>
          <div class="fp-vol-text sell-text"></div>
        </div>
      `;
      ladder.appendChild(rowEl);
    }

    rowEl.style.background = rowBg;
    rowEl.style.border = rowBorder;
    rowEl.style.boxShadow = boxShadow;

    const priceEl = rowEl.querySelector('.fp-price');
    priceEl.innerHTML = `${pocLabel}${absLabel}${tpLabel}${typeof fmtPrice==='function'?fmtPrice(row.p, sym):row.p}`;

    const buyBox = rowEl.querySelector('.buy-box');
    buyBox.title = `BUY: $${typeof fmtM==='function'?fmtM(row.b):row.b}`;
    rowEl.querySelector('.fp-buy-fill').style.width = buyPct + '%';
    const buyText = rowEl.querySelector('.buy-text');
    buyText.textContent = typeof fmtM==='function'?fmtM(row.b):row.b;
    buyText.style.color = net > 0 ? '#fff' : 'rgba(255,255,255,0.4)';

    const sellBox = rowEl.querySelector('.sell-box');
    sellBox.title = `SELL: $${typeof fmtM==='function'?fmtM(row.s):row.s}`;
    rowEl.querySelector('.fp-sell-fill').style.width = sellPct + '%';
    const sellText = rowEl.querySelector('.sell-text');
    sellText.textContent = typeof fmtM==='function'?fmtM(row.s):row.s;
    sellText.style.color = net < 0 ? '#fff' : 'rgba(255,255,255,0.4)';

    rowCount++;
  });

  // Remove any extra rows
  for (let i = rowCount; i < existingRows.length; i++) {
    existingRows[i].remove();
  }
}


// ── RENDER: AIx Gate + Reversion (Formerly Mode Badge) ────────────────────────────────
function renderModeBadge(d, mode) {
  // mode-badge is deprecated and replaced by header-mtf-confluence-badge via SSOT Bias
  // AIx FIRE Gate indicator
  const aixBadge = $('aix-gate-badge');
  if (aixBadge) {
    const aix = d.aix || {};
    if (aix.fire_gate) {
      aixBadge.style.display = 'inline-block';
      aixBadge.style.background = 'rgba(255,68,102,0.15)';
      aixBadge.style.color = 'var(--red)';
      aixBadge.textContent = `🔒 AIx ${aix.phase || 'BLOCK'}`;
    } else if (aix.fire_boost) {
      aixBadge.style.display = 'inline-block';
      aixBadge.style.background = 'rgba(0,255,136,0.15)';
      aixBadge.style.color = 'var(--green)';
      aixBadge.textContent = `⚡ AIx ${aix.phase || 'BOOST'}`;
    } else {
      aixBadge.style.display = 'none';
    }
  }
}


// ── RENDER: Conflict Score ───────────────────────────────────────────────────
function renderConflictScore(d) {
  const csRow = $('conflict-score-row'), csVal = $('conflict-score-val'), csLabel = $('conflict-score-label');
  const score = d.conflict_score || 0;
  if (!csRow || !csVal || !csLabel) return;
  if (score >= 40) {
    csVal.textContent = score;
    csLabel.textContent = d.counter_signal === 'SQUEEZE' ? 'Squeeze Risk bagi posisi SHORT' : 'Dump Risk bagi posisi LONG';
    csRow.style.display = 'block';
  } else { csRow.style.display = 'none'; }
}


// ── RENDER: Depth Chart ───────────────────────────────────────────────────────
function renderDepthChart(ob) {
  const canvas = $('depth-canvas');
  if (!canvas || !ob || !ob.bids || !ob.asks) return;

  _lastObData = ob;

  // Use depth box clientWidth — naturally constrained by CSS, no feedback loop
  const depthBox = $('wall-depth-box');
  const W = (depthBox && depthBox.clientWidth > 0) ? depthBox.clientWidth : 300;
  const H = 160;
  const BASE = H - 18; // baseline Y for price labels
  const dpr = window.devicePixelRatio || 1;
  canvas.width  = Math.floor(W * dpr);
  canvas.height = Math.floor(H * dpr);
  canvas.style.width  = W + 'px';
  canvas.style.height = H + 'px';

  const ctx = canvas.getContext('2d');
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, W, H);

  // Sort: bids desc (best bid first = closest to mid), asks asc (best ask first)
  const bids = ob.bids.map(b => ({ p: parseFloat(b[0]), q: parseFloat(b[1]) })).sort((a,b) => b.p - a.p);
  const asks = ob.asks.map(a => ({ p: parseFloat(a[0]), q: parseFloat(a[1]) })).sort((a,b) => a.p - b.p);
  if (!bids.length || !asks.length) return;

  const midPrice = (bids[0].p + asks[0].p) / 2;

  // Clip to ±1.5% from mid to prevent outlier walls dominating the X-axis
  const CLIP = 0.015;
  const vBids = bids.filter(b => b.p >= midPrice * (1 - CLIP));
  const vAsks = asks.filter(a => a.p <= midPrice * (1 + CLIP));
  if (!vBids.length || !vAsks.length) return;

  // Build cumulative USDT value from mid outward (Binance standard)
  const cumBids = [], cumAsks = [];
  let q = 0;
  for (const b of vBids)  { q += b.q * b.p; cumBids.push({ p: b.p, c: q }); }
  q = 0;
  for (const a of vAsks)  { q += a.q * a.p; cumAsks.push({ p: a.p, c: q }); }

  // Cap Y at 90th percentile so one wall doesn't flatten everything else
  const allC   = [...cumBids, ...cumAsks].map(x => x.c).sort((a,b) => a-b);
  const maxC   = allC[Math.floor(allC.length * 0.90)] || allC[allC.length-1] || 1;

  const pMin   = vBids[vBids.length-1].p;
  const pMax   = vAsks[vAsks.length-1].p;
  const pRange = pMax - pMin || midPrice * 0.001;

  const px = p => ((p - pMin) / pRange) * W;
  const cy = c => BASE - Math.min(c / maxC, 1) * (BASE - 4);

  // ── BID staircase: starts HIGH-LEFT (far from mid, high cum) steps DOWN toward mid ──
  // cumBids[0] = best bid (low cum, closest to mid), cumBids[last] = worst bid (high cum, far left)
  ctx.beginPath();
  ctx.moveTo(px(cumBids[cumBids.length-1].p), cy(cumBids[cumBids.length-1].c));
  for (let i = cumBids.length-2; i >= 0; i--) {
    ctx.lineTo(px(cumBids[i].p), cy(cumBids[i+1].c)); // horizontal right
    ctx.lineTo(px(cumBids[i].p), cy(cumBids[i].c));   // vertical drop
  }
  // Fill down to baseline and close
  ctx.lineTo(px(cumBids[0].p), BASE);
  ctx.lineTo(px(cumBids[cumBids.length-1].p), BASE);
  ctx.closePath();
  const bgBid = ctx.createLinearGradient(0, 0, 0, BASE);
  bgBid.addColorStop(0, 'rgba(16,185,129,0.38)');
  bgBid.addColorStop(1, 'rgba(16,185,129,0.04)');
  ctx.fillStyle = bgBid;
  ctx.fill();

  // Bid outline
  ctx.beginPath();
  ctx.strokeStyle = '#10b981';
  ctx.lineWidth = 1.5;
  ctx.moveTo(px(cumBids[cumBids.length-1].p), cy(cumBids[cumBids.length-1].c));
  for (let i = cumBids.length-2; i >= 0; i--) {
    ctx.lineTo(px(cumBids[i].p), cy(cumBids[i+1].c));
    ctx.lineTo(px(cumBids[i].p), cy(cumBids[i].c));
  }
  ctx.stroke();

  // ── Ask staircase: starts LOW near mid (low cum) steps UP toward far right ──
  // cumAsks[0] = best ask (low cum, closest to mid), cumAsks[last] = worst ask (high cum, far right)
  ctx.beginPath();
  ctx.moveTo(px(cumAsks[0].p), cy(cumAsks[0].c));
  for (let i = 1; i < cumAsks.length; i++) {
    ctx.lineTo(px(cumAsks[i].p), cy(cumAsks[i-1].c)); // horizontal right
    ctx.lineTo(px(cumAsks[i].p), cy(cumAsks[i].c));   // vertical rise
  }
  // Fill down to baseline and close
  ctx.lineTo(px(cumAsks[cumAsks.length-1].p), BASE);
  ctx.lineTo(px(cumAsks[0].p), BASE);
  ctx.closePath();
  const bgAsk = ctx.createLinearGradient(0, 0, 0, BASE);
  bgAsk.addColorStop(0, 'rgba(244,63,94,0.38)');
  bgAsk.addColorStop(1, 'rgba(244,63,94,0.04)');
  ctx.fillStyle = bgAsk;
  ctx.fill();

  // Ask outline
  ctx.beginPath();
  ctx.strokeStyle = '#f43f5e';
  ctx.lineWidth = 1.5;
  ctx.moveTo(px(cumAsks[0].p), cy(cumAsks[0].c));
  for (let i = 1; i < cumAsks.length; i++) {
    ctx.lineTo(px(cumAsks[i].p), cy(cumAsks[i-1].c));
    ctx.lineTo(px(cumAsks[i].p), cy(cumAsks[i].c));
  }
  ctx.stroke();

  // ── Binance-Style Gridlines & Y-Axis Scale ──
  const mx = px(midPrice);
  ctx.strokeStyle = 'rgba(255,255,255,0.038)';
  ctx.lineWidth = 1;

  // Draw 25% and 75% vertical gridlines
  ctx.beginPath();
  ctx.moveTo(W * 0.25, 0); ctx.lineTo(W * 0.25, BASE);
  ctx.moveTo(W * 0.75, 0); ctx.lineTo(W * 0.75, BASE);
  ctx.stroke();

  // Draw horizontal gridlines & corresponding Y-axis scale labels
  const numGridlines = 4;
  ctx.font = '7px JetBrains Mono, monospace';
  ctx.fillStyle = 'rgba(156,163,175,0.55)'; // Premium grey scale
  ctx.textAlign = 'right';

  for (let i = 1; i <= numGridlines; i++) {
    const ratio = i / (numGridlines + 1); // e.g. 0.2, 0.4, 0.6, 0.8
    const y = 4 + ratio * (BASE - 4);

    // Draw horizontal gridline
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(W, y);
    ctx.stroke();

    // Calculate corresponding cumulative volume at this height
    const val = maxC * (1 - ratio);

    // Format volume beautifully (e.g. 120.00K, 1.25M)
    let formattedVal = '';
    if (val >= 1000000) {
      formattedVal = (val / 1000000).toFixed(2) + 'M';
    } else if (val >= 1000) {
      formattedVal = (val / 1000).toFixed(2) + 'K';
    } else {
      formattedVal = val.toFixed(0);
    }

    // Render scale label aligned on the right edge, slightly above the gridline
    ctx.fillText(formattedVal, W - 4, y - 3);
  }

  // ── Midprice dashed vertical line ──
  ctx.setLineDash([3, 4]);
  ctx.strokeStyle = 'rgba(255,255,255,0.18)';
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(mx, 0); ctx.lineTo(mx, BASE); ctx.stroke();
  ctx.setLineDash([]);

  // ── Baseline ──
  ctx.strokeStyle = 'rgba(255,255,255,0.07)';
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(0, BASE); ctx.lineTo(W, BASE); ctx.stroke();

  // ── Price axis labels ──
  ctx.font = '8px JetBrains Mono, monospace';
  const fmtDepthPrice = p => {
    return typeof window.fmtPrice === 'function' ? window.fmtPrice(p) : Number(p).toString();
  };

  ctx.textAlign = 'left';  ctx.fillStyle = '#4b5563';
  ctx.fillText(fmtDepthPrice(pMin), 2, H - 3);
  ctx.textAlign = 'center'; ctx.fillStyle = '#9ca3af';
  ctx.fillText(fmtDepthPrice(midPrice), mx, H - 3);
  ctx.textAlign = 'right'; ctx.fillStyle = '#4b5563';
  ctx.fillText(fmtDepthPrice(pMax), W - 2, H - 3);

  // ── Stat labels ──
  const dm = $('depth-midprice');
  if (dm) dm.textContent = 'Spread ' + ((vAsks[0].p - vBids[0].p) / midPrice * 100).toFixed(4) + '%';

  const fmtUsdtVal = val => {
    if (val >= 1000000) return '$' + (val / 1000000).toFixed(2) + 'M';
    if (val >= 1000) return '$' + (val / 1000).toFixed(1) + 'K';
    return '$' + val.toFixed(0);
  };
  const coinName = (window.lastSymbol || '').replace('USDT', '');

  const db = $('depth-bid-total');
  if (db) {
    const totalRawBid = vBids.reduce((acc, curr) => acc + curr.q, 0);
    const totalUsdtBid = cumBids[cumBids.length - 1].c;
    db.textContent = `Bid: ${fmtUsdtVal(totalUsdtBid)} (${totalRawBid.toFixed(2)} ${coinName})`;
  }
  const da = $('depth-ask-total');
  if (da) {
    const totalRawAsk = vAsks.reduce((acc, curr) => acc + curr.q, 0);
    const totalUsdtAsk = cumAsks[cumAsks.length - 1].c;
    da.textContent = `Ask: ${fmtUsdtVal(totalUsdtAsk)} (${totalRawAsk.toFixed(2)} ${coinName})`;
  }
}


function renderWallIntel(d, sym) {
  // Update depth chart cache and render
  if (d.orderbook) {
    _lastObData = d.orderbook;
    if (_wallActiveView === 'depth') renderDepthChart(d.orderbook);
  }

  if (!d.spoof_signal) return;
  const sp = d.spoof_signal;
  // BID wall
  const bw = sp.bid_wall_top || {};
  if (bw.price && $('bid-wall-price')) {
    $('bid-wall-price').textContent = `$${fmtPrice(bw.price, sym)}`;
    $('bid-wall-size').textContent = fmtUsdt(bw.usdt || 0);
    $('bid-wall-badge').textContent = bw.status || '—';
    $('bid-wall-badge').className = 'wall-side-badge ' + (bw.status === 'SPOOF' ? 'wsb-spoof' : bw.status === 'REAL' ? 'wsb-real' : 'wsb-cal');
  }
  // ASK wall
  const aw = sp.ask_wall_top || {};
  if (aw.price && $('ask-wall-price')) {
    $('ask-wall-price').textContent = `$${fmtPrice(aw.price, sym)}`;
    $('ask-wall-size').textContent = fmtUsdt(aw.usdt || 0);
    $('ask-wall-badge').textContent = aw.status || '—';
    $('ask-wall-badge').className = 'wall-side-badge ' + (aw.status === 'SPOOF' ? 'wsb-spoof' : aw.status === 'REAL' ? 'wsb-real' : 'wsb-cal');
  }
  // Ratio bar
  const ratio = sp.bid_ask_ratio || 0;
  const ratioBar = $('wall-ratio-bar'), ratioVal = $('wall-ratio-val');
  if (ratioBar && ratioVal) {
    if (d.wall_pattern && d.wall_pattern.pattern === 'SUSTAINED_SPOOF') {
      // Trust the Tape, Not the Book: Invalidate ratio
      ratioBar.style.width = '50%';
      ratioBar.style.background = 'var(--text3)';
      ratioVal.textContent = 'SPOOFED';
      ratioVal.style.color = 'var(--red)';
    } else {
      const bidPct = Math.min(Math.max(ratio / (ratio + 1) * 100, 5), 95);
      ratioBar.style.width = bidPct + '%';
      ratioVal.textContent = ratio.toFixed(2) + 'x';
      if (ratio >= 1.3) { ratioBar.style.background = 'var(--green)'; ratioVal.style.color = 'var(--green)'; }
      else if (ratio <= 0.77) { ratioBar.style.background = 'var(--red)'; ratioVal.style.color = 'var(--red)'; }
      else { ratioBar.style.background = 'var(--blue)'; ratioVal.style.color = 'var(--text2)'; }
    }
  }
  // SUSTAINED_SPOOF: dim wall prices — data cannot be trusted (Quant Mechanics §3)
  const _wallBox = $('wall-intel-box');
  if (_wallBox && d.wall_pattern && d.wall_pattern.pattern === 'SUSTAINED_SPOOF') {
    _wallBox.style.opacity = '0.4';
    _wallBox.style.filter = 'grayscale(40%)';
  } else if (_wallBox) {
    _wallBox.style.opacity = '1';
    _wallBox.style.filter = 'none';
  }
}


// ── RENDER: Wall Pattern Timeline ────────────────────────────────────────────
function renderWallPattern(d) {
  const wp = d.wall_pattern, dotEl = $('wall-dot-timeline'), patEl = $('wall-pattern-label');
  if (!wp || !dotEl || !wp.dot_timeline || !wp.dot_timeline.length) return;
  const _dotColor = { 'R':'#22c55e','B':'#facc15','A':'#fb923c','D':'#f87171','C':'#4b5563','?':'#4b5563' };
  const _dotTitle = { 'R':'REAL WALLS','B':'FAKE BIDS','A':'FAKE ASKS','D':'DUELING SPOOFS','C':'Calibrating','?':'?' };
  dotEl.innerHTML = wp.dot_timeline.map(code =>
    `<span title="${_dotTitle[code]||code}" style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${_dotColor[code]||'#4b5563'};box-shadow:${code!=='R'&&code!=='C'?'0 0 4px '+(_dotColor[code]||'#fff')+'80':'none'};transition:background 0.3s"></span>`
  ).join('');
  if (patEl) {
    const _patColor = { 'CLEAN':'var(--green)','SUSTAINED_SPOOF':'#f87171','ESCALATING':'#fb923c','CLEARING':'#a3e635','MIXED':'var(--yellow)','CALIBRATING':'var(--text3)' };
    patEl.textContent = wp.pattern + (wp.spoof_pct > 0 ? `  ${wp.spoof_pct}%` : '');
    patEl.style.color = _patColor[wp.pattern] || 'var(--text3)';
  }
}


// ── RENDER: Tactical Section ─────────────────────────────────────────────────
function renderTactical(d, sym, mode) {
  const tlabel = (d.target_label || 'Target').replace(/_/g, ' ');
  const isWeakTP = tlabel.startsWith('PROJ') || tlabel === 'MINIMAL' || tlabel.startsWith('FORCED');

  // Source badge — shows which engine owns the target
  const srcBadge = $('tac-source-badge');
  if (srcBadge) {
    srcBadge.textContent = tlabel;
    if (tlabel.includes('CAPPED')) {
      srcBadge.style.color = '#ef4444'; srcBadge.style.background = 'rgba(239,68,68,0.12)';
    } else if (tlabel.includes('FUSION') || tlabel.includes('INSTITUTIONAL')) {
      srcBadge.style.color = '#fbbf24'; srcBadge.style.background = 'rgba(251,191,36,0.12)';

    } else if (tlabel.includes('REVERSION')) {
      srcBadge.style.color = '#a855f7'; srcBadge.style.background = 'rgba(168,85,247,0.12)';
    } else if (tlabel.includes('SQUEEZE') || tlabel.includes('DUMP')) {
      srcBadge.style.color = '#f97316'; srcBadge.style.background = 'rgba(249,115,22,0.12)';
    } else {
      srcBadge.style.color = '#a1a1aa'; srcBadge.style.background = 'rgba(255,255,255,0.05)';
    }
    if (isWeakTP) { srcBadge.style.color = '#f59e0b'; srcBadge.style.fontStyle = 'italic'; }
    else { srcBadge.style.fontStyle = 'normal'; }
  }

  $('tac-tp-lbl').textContent = '🏁 TARGET';

  const levEl = $('tac-leverage');
  const lev = levEl ? (parseFloat(levEl.value) || 1) : 1;
  const isRoe = lev > 1;

  const isShort = mode === 'SHORT';
  const pctDist = _pctDist, fmtPct = _fmtPct;
  const calcDist = (p1, p2) => {
    const raw = pctDist(p1, p2);
    return isShort ? -raw * lev : raw * lev;
  };
  const fmtDist = (val) => {
    const prefix = val > 0 ? '+' : '';
    return isRoe ? `ROE ${prefix}${val.toFixed(2)}%` : `${prefix}${val.toFixed(2)}%`;
  };
  const curP = d.price;
  let entP = 0, entText = '—', entWidthStr = '';
  if (d.retest_zone && d.retest_zone.length > 0) {
    if (d.retest_zone.length > 1) {
      entText = `$${fmtPrice(d.retest_zone[0], sym)} - $${fmtPrice(d.retest_zone[1], sym)}`;
      entP = (d.retest_zone[0] + d.retest_zone[1]) / 2;
      const w = Math.abs(d.retest_zone[1] - d.retest_zone[0]) / Math.min(d.retest_zone[0], d.retest_zone[1]) * 100;
      entWidthStr = ` | width ${w.toFixed(2)}%`;
    } else {
      entText = `$${fmtPrice(d.retest_zone[0], sym)}`;
      entP = d.retest_zone[0];
    }
  }
  const tpP = d.target_mean, slP = d.retest_sl;

  if ($('tac-entry-dist')) {
    const rawDist = pctDist(entP, curP);
    $('tac-entry-dist').textContent = rawDist === 0 ? '—' : fmtPct(rawDist); // Entry distance is always raw price distance, not leveraged
  }
  if ($('tac-entry-lbl')) {
    $('tac-entry-lbl').textContent = isShort ? 'SHORT ENTRY' : 'LONG ENTRY';
    $('tac-entry-lbl').style.color = isShort ? 'var(--red)' : 'var(--green)';
  }
  if ($('tac-entry-sub')) $('tac-entry-sub').innerHTML = `<span>HFT Optimum</span><span>${entWidthStr.replace('| width', 'w:')}</span>`;
  $('tac-entry').innerHTML = entText;

  // R:R with color grading
  const tpDist = pctDist(tpP, entP); // raw for R:R
  const slDist = pctDist(slP, entP); // raw for R:R
  let rrHtml = '';
  if (tpDist && slDist && slDist !== 0) {
    const rr = Math.abs(tpDist / slDist);
    if (rr > 0 && rr < 100) {
      const rrCls = rr >= 3.0 ? 'tac-rr-emerald' : rr >= 1.5 ? 'tac-rr-amber' : 'tac-rr-red';
      rrHtml = `<span class="tac-rr ${rrCls}">R:R ${rr.toFixed(1)}x</span>`;
    }
  }
  
  if ($('tac-tp-dist')) $('tac-tp-dist').textContent = fmtDist(calcDist(tpP, curP));
  if ($('tac-tp-sub')) $('tac-tp-sub').innerHTML = `<span>From Entry: ${fmtDist(calcDist(tpP, entP))}</span>${rrHtml}`;
  $('tac-tp').innerHTML = `$${fmtPrice(tpP, sym)}`;
  $('tac-tp').style.opacity = isWeakTP ? '0.7' : '1';

  // SL with adaptive badge
  if ($('tac-sl-dist')) $('tac-sl-dist').textContent = fmtDist(calcDist(slP, curP));
  $('tac-sl').innerHTML = `$${fmtPrice(slP, sym)}`;
  
  let slSubHtml = `<span>From Entry: ${fmtDist(calcDist(slP, entP))}</span>`;
  if (d.sl_multiplier && d.sl_multiplier > 1.2) {
    slSubHtml += ` <span class="sl-adapt-badge" style="background:#ff880030;color:#ff8800">⚡${d.sl_multiplier.toFixed(1)}x</span>`;
  } else if (d.sl_multiplier && d.sl_multiplier < 0.8) {
    slSubHtml += ` <span class="sl-adapt-badge" style="background:#00ccff30;color:#00ccff">🎯TIGHT</span>`;
  }
  if ($('tac-sl-sub')) $('tac-sl-sub').innerHTML = slSubHtml;

  // SL proximity meter — how close is current price to SL
  const slProxFill = $('tac-sl-prox-fill');
  if (slProxFill && entP && slP && curP) {
    const totalDist = Math.abs(entP - slP);
    const priceDist = Math.abs(curP - slP);
    const proxPct = totalDist > 0 ? Math.min(100, Math.max(0, (1 - priceDist / totalDist) * 100)) : 0;
    slProxFill.style.width = proxPct + '%';
    if (proxPct > 80) {
      slProxFill.style.background = '#f43f5e';
      slProxFill.style.animation = 'pulse 0.6s infinite';
    } else if (proxPct > 50) {
      slProxFill.style.background = '#f59e0b';
      slProxFill.style.animation = 'none';
    } else {
      slProxFill.style.background = '#10b981';
      slProxFill.style.animation = 'none';
    }
  }

  // Confidence gating — dim panel if conflict_score is high (low confidence)
  const confWrap = $('tac-confidence-wrap');
  if (confWrap) {
    const conflict = d.conflict_score || 0;
    confWrap.style.opacity = conflict > 60 ? '0.5' : conflict > 40 ? '0.7' : '1';
  }
}


// ── RENDER: SRSI Matrix + Flow Divergence Glow (C3) ──────────────────────────
function renderSRSI(d) {
  if (!d.srsi_info) return;
  const fdiv = d.flow_divergence || 'NONE';
  const microTFs = ['1m','3m','5'];
  ['1m','3m','5','15','1','4'].forEach(tf => {
    let key = tf==='1'||tf==='4' ? tf+'h' : (tf==='1m'||tf==='3m' ? tf : tf+'m');
    let info = d.srsi_info[key];
    let el = $('srsi-'+tf);
    if (el && info) {
      let val = Math.round(info.k);
      let arr = '';
      
      // Determine direction of %K instead of just value difference
      if (info.k > info.k_prev) {
        arr += '<em class="srsi-arr" style="color:#22c55e">↑</em>';
      } else if (info.k < info.k_prev) {
        arr += '<em class="srsi-arr" style="color:#ef4444">↓</em>';
      }

      // Add crossover indicator (green/red ✕)
      if (info.cross === 'UP') {
        arr += '<em class="srsi-arr" style="color:#22c55e;font-weight:bold;margin-left:4px;font-size:12px">✕</em>';
      } else if (info.cross === 'DOWN') {
        arr += '<em class="srsi-arr" style="color:#ef4444;font-weight:bold;margin-left:4px;font-size:12px">✕</em>';
      }

      el.innerHTML = val + arr;
      let cls = `srsi-val ${val<=20?'c-green':val>=80?'c-red':''}`;
      if (microTFs.includes(tf) && fdiv === 'DISTRIBUTION_DIVERGENCE') cls += ' div-bear';
      if (microTFs.includes(tf) && fdiv === 'ACCUMULATION_DIVERGENCE') cls += ' div-bull';
      el.className = cls;
      
      let titleTxt = `%K: ${info.k} | %D: ${info.d}`;
      if (microTFs.includes(tf) && fdiv !== 'NONE') {
        const vel = d.cvd_velocity ? d.cvd_velocity.velocity : 0;
        titleTxt = `⚠️ ${fdiv.replace('_',' ')}: CVD ${vel>0?'+':''}${(vel/1000).toFixed(1)}K/m\n` + titleTxt;
      }
      el.title = titleTxt;
    }
  });
}

// ── RENDER: RSI-CVD Confluence Badge ─────────────────────────────────────────
function renderRsiCvdBadge(d) {
  const badge = $('rsi-cvd-confluence-badge');
  if (!badge) return;
  
  if (d.rsi_cvd_score > 0 && d.rsi_cvd_label !== "NONE") {
    badge.style.display = 'block';
    badge.textContent = d.rsi_cvd_label;
    
    if (d.rsi_cvd_label.includes('BULLISH')) {
      badge.style.color = '#10b981';
      badge.style.background = 'rgba(16,185,129,0.1)';
      badge.style.border = '1px solid rgba(16,185,129,0.3)';
    } else {
      badge.style.color = '#f43f5e';
      badge.style.background = 'rgba(244,63,94,0.1)';
      badge.style.border = '1px solid rgba(244,63,94,0.3)';
    }
  } else {
    badge.style.display = 'none';
  }
}


// ── RENDER: Stronghold ───────────────────────────────────────────────────────
function renderStronghold(d, sym) {
  const sh = d.stronghold;
  if (!sh) return;
  const pctDist = _pctDist, fmtPct = _fmtPct;
  const curP = d.price;
  let entP = null;
  if (d.retest_zone && d.retest_zone.length > 0) {
    entP = d.retest_zone.length > 1 ? (d.retest_zone[0] + d.retest_zone[1]) / 2 : d.retest_zone[0];
  }

  const shEl = $('sh-price'), shLbl = $('sh-lbl'), shSub = $('sh-sub');
  const dsEl = $('ds-price'), dsLbl = $('ds-lbl'), dsSub = $('ds-sub');
  if (sh.status === 'WARMING_UP') {
    if (shEl) { shEl.textContent = 'WARMING...'; shEl.style.opacity = '0.4'; }
    if (dsEl) dsEl.textContent = '—';
  } else if (sh.stronghold) {
    const s = sh.stronghold;
    if (shEl) { shEl.textContent = `$${fmtPrice(s.ema_price, sym)}`; shEl.style.opacity = '1'; }
    if (shLbl) shLbl.textContent = `🏰 ESS${s.period} ${s.tf.toUpperCase()}`;
    if (shSub) {
      let subStr = `${s.bounce_rate}% bounce | ${fmtPct(pctDist(s.ema_price, curP))}`;
      if (entP) subStr += ` | ${fmtPct(pctDist(s.ema_price, entP))}`;
      shSub.textContent = subStr;
    }
    if (sh.deep_support) {
      const ds = sh.deep_support;
      if (dsEl) dsEl.textContent = `$${fmtPrice(ds.ema_price, sym)}`;
      if (dsLbl) dsLbl.textContent = `🛡️ ESS${ds.period} ${ds.tf.toUpperCase()}`;
      if (dsSub) {
        let subStr = `${ds.bounce_rate}% bounce | ${fmtPct(pctDist(ds.ema_price, curP))}`;
        if (entP) subStr += ` | ${fmtPct(pctDist(ds.ema_price, entP))}`;
        dsSub.textContent = subStr;
      }
    } else { if (dsEl) dsEl.textContent = '—'; if (dsSub) dsSub.textContent = 'no 2nd level'; }
  }
}


// ── RENDER: RVOL ─────────────────────────────────────────────────────────────
function renderRVOL(d) {
  if (!d.rvol) return;
  ['5m','15m','1d'].forEach(tf => {
    const rv = d.rvol[tf], uEl = $(`vol-${tf}-usdt`), rEl = $(`vol-${tf}-ratio`);
    if (!rv || !uEl || !rEl) return;
    uEl.textContent = rv.vol_str;
    const cls = rv.label === 'CLIMAX' ? 'vr-climax' : rv.label === 'ELEVATED' ? 'vr-elevated' : rv.label === 'THIN' ? 'vr-thin' : 'vr-normal';
    rEl.textContent = rv.ratio.toFixed(1) + 'x';
    rEl.className = 'vol-ratio ' + cls;
    if (rv.label === 'CLIMAX')   rEl.textContent = '⚡' + rv.ratio.toFixed(1) + 'x';
    if (rv.label === 'ELEVATED') rEl.textContent = '↑' + rv.ratio.toFixed(1) + 'x';
    if (rv.label === 'THIN')     rEl.textContent = '~' + rv.ratio.toFixed(1) + 'x';
  });
}


// ── RENDER: Signal Badge ─────────────────────────────────────────────────────
function renderSignalBadge(d, mode) {
  const badge = $('signal-badge'), cmdCard = $('cmd-card');
  cmdCard.classList.remove('fire-pulse-green','fire-pulse-red','fusion-pulse');
  if (d.is_tembak) {
    if (d.is_fusion_strike) {
        if (mode === 'SHORT') { badge.innerHTML = `💥 FUSION STRIKE: SHORT 💥`; badge.className = 'danger'; cmdCard.classList.add('fire-pulse-red', 'fusion-pulse'); }
        else { badge.innerHTML = `💥 FUSION STRIKE: LONG 💥`; badge.className = 'safe'; cmdCard.classList.add('fire-pulse-green', 'fusion-pulse'); }
    } else {
        if (mode === 'SHORT') { badge.innerHTML = `✅ VALIDATED SHORT ENTRY`; badge.className = 'danger'; cmdCard.classList.add('fire-pulse-red'); }
        else { badge.innerHTML = `✅ VALIDATED LONG ENTRY`; badge.className = 'safe'; cmdCard.classList.add('fire-pulse-green'); }
    }
  } else if (d.structural_strength && d.srsi_exhausted) {
    badge.innerHTML = `⚠️ STRENGTH (WAIT FOR RETEST) ⚠️`; badge.className = 'warning';
  } else if (d.is_omni_capitulation) {
    badge.innerHTML = `🚨 OMNI: EXHAUSTION! (${(d.max_tension||0).toFixed(1)}x)`; badge.className = 'danger';
  } else if (d.oi && d.oi.signal) {
    badge.innerHTML = `🔍 OI: ${d.oi.signal.replace(/_/g,' ')}`; badge.className = '';
  } else { badge.innerHTML = `⏳ SCANNING...`; badge.className = ''; }
  
  const confBadge = $('engine-confidence-badge');
  if (confBadge) {
      const conf = d.setup_confidence;
      if (conf != null) {
          confBadge.style.display = 'block';
          confBadge.textContent = `🧬 CONF: ${conf.toFixed(0)}%`;
          
          if (!d.has_dna_profile) {
              confBadge.textContent = `🧬 CONF: COLD START`;
              confBadge.style.background = 'rgba(255,255,255,0.05)';
              confBadge.style.color = '#a1a1aa';
          } else if (conf >= 80) {
              confBadge.style.background = 'rgba(16,185,129,0.15)';
              confBadge.style.color = '#10b981';
          } else if (conf >= 50) {
              confBadge.style.background = 'rgba(251,191,36,0.15)';
              confBadge.style.color = '#fbbf24';
          } else {
              confBadge.style.background = 'rgba(244,63,94,0.15)';
              confBadge.style.color = '#f43f5e';
          }
      } else {
          confBadge.style.display = 'none';
      }
  }
}


// ── RENDER: 5-Gate Tracker ───────────────────────────────────────────────────
function renderFiveGate(d) {
  const qSet = (id, st) => {
    const el = $(id);
    if (!el) return;
    const light = el.querySelector('.g-light');
    if (light) light.className = 'g-light ' + (st ? 'on' : 'off');
    el.style.borderColor = st ? 'var(--green)' : 'var(--border)';
  };
  if (d.gates) {
    qSet('g-mode', d.gates.mode);
    qSet('g-srsi', d.gates.srsi);
    qSet('g-flow', d.gates.flow);
    qSet('g-tens', d.gates.tens);
    qSet('g-aix',  d.gates.aix);
  } else {
    ['g-mode','g-srsi','g-flow','g-tens','g-aix'].forEach(id => qSet(id, false));
  }
  
  const dirLbl = $('five-gate-dir-label');
  if (dirLbl) {
    const mode = d.auto_mode || 'WAIT';
    dirLbl.textContent = mode;
    if (mode === 'SHORT') {
      dirLbl.style.color = '#f43f5e';
      dirLbl.style.border = '1px solid rgba(244,63,94,0.3)';
      dirLbl.style.background = 'rgba(244,63,94,0.1)';
    } else if (mode === 'LONG') {
      dirLbl.style.color = '#10b981';
      dirLbl.style.border = '1px solid rgba(16,185,129,0.3)';
      dirLbl.style.background = 'rgba(16,185,129,0.1)';
    } else {
      dirLbl.style.color = '#a1a1aa';
      dirLbl.style.border = '1px solid rgba(255,255,255,0.1)';
      dirLbl.style.background = 'rgba(255,255,255,0.05)';
    }
  }
}


// ── RENDER: Squeeze & Tactical Signals ───────────────────────────────────────
function renderSqueeze(d, mode) {
  const sq = d.squeeze || {};
  const longSqPct = sq.long_score || 0, shortSqPct = sq.short_score || 0;
  const getBadge = s => s >= 70 ? ['sq-danger','DANGER'] : s >= 45 ? ['sq-watch','WATCH'] : ['sq-low','LOW'];
  const [lbCls,lbTxt] = getBadge(longSqPct), [sbCls,sbTxt] = getBadge(shortSqPct);
  $('sq-long-bar').style.width = longSqPct+'%'; $('sq-short-bar').style.width = shortSqPct+'%';
  $('sq-long-pct').textContent = longSqPct+'%'; $('sq-short-pct').textContent = shortSqPct+'%';
  $('sq-long-badge').textContent = lbTxt; $('sq-long-badge').className = 'sq-badge '+lbCls;
  $('sq-short-badge').textContent = sbTxt; $('sq-short-badge').className = 'sq-badge '+sbCls;
  const tension = d.max_tension || 0;
  let tensGrade = '🔴';
  if (tension >= 0.60) tensGrade = '⚠️ MAX';
  else if (tension >= 0.40) tensGrade = '🟢';
  else if (tension >= 0.20) tensGrade = '🟡';
  
  if($('tension-val')) {
    $('tension-val').textContent = `${tension.toFixed(3)}x ${tensGrade}`;
  }
  
  if($('z-score-val')) {
    const zScore = d.reversion_z || 0;
    let zColor = '#fff';
    if (zScore >= 3.0 || zScore <= -3.0) zColor = '#f43f5e';
    else if (zScore >= 2.0 || zScore <= -2.0) zColor = '#f59e0b';
    else if (zScore >= 1.0 || zScore <= -1.0) zColor = '#10b981';
    
    $('z-score-val').textContent = (zScore > 0 ? '+' : '') + zScore.toFixed(2);
    $('z-score-val').style.color = zColor;
  }
  // Tactical signals
  renderTacticalSignals(d, mode, tension);
}


// ── RENDER: Tactical Signals (inside Psychology Forensic card) ────────────────
function renderTacticalSignals(d, mode, tension) {
  const isShort = mode === 'SHORT';
  const signals = [];
  const lte = d.lte || {};
  
  // SFP (Swing Failure Pattern) Integration
  if (lte.lte_state && lte.lte_state.toLowerCase().includes('failed')) {
    const isLteBull = lte.lte_direction === 'Bullish'; // Direction of the sweep
    if (isShort && isLteBull) {
       signals.push(['var(--green)', `🎯 SFP DETECTED: High Liquidity Rejected`]);
    } else if (!isShort && !isLteBull) {
       signals.push(['var(--green)', `🎯 SFP DETECTED: Low Liquidity Rejected`]);
    }
  }
  
  const verdict = d.dna_verdict || 'BALANCED FLOW';
  const isExhausted = verdict.includes('EXHAUSTION') || verdict.includes('EXHAUSTED');
  const isGreed = verdict.includes('GREED');
  const isFear = verdict.includes('FEAR');
  const tkR = _getTaker(d);
  
  if (isShort) {
    if (isExhausted) signals.push(['var(--green)', `✅ CONFIRMATION: Exhaustion Detected (Reversal Prob >80%)`]);
    if (isGreed) signals.push(['var(--red)', `⚠️ RISK: Aggressive Greed (Parabolic Flow Active)`]);
    if (d.funding != null && d.funding > 0.05) signals.push(['var(--green)', `✅ CONFIRMATION: Funding Overload (+${d.funding.toFixed(4)}%)`]);
    if (d.is_omni_capitulation) signals.push(['var(--yellow)', `⚠️ ALERT: Capitulation Tension (${tension.toFixed(2)}x)`]);
    if (d.selling_climax?.is_selling_climax) signals.push(['var(--green)', `✅ CONFIRMATION: Selling Climax (Vol ${d.selling_climax.vol_ratio?.toFixed(1)}x) — Liquidity absorption active`]);

    if (d.funding != null && d.funding < -0.05) signals.push(['var(--red)', `⚠️ RISK: Funding Squeeze (${d.funding.toFixed(4)}%)`]);
    if (tkR < 0.8) signals.push(['var(--green)', `✅ CONFIRMATION: Taker Seller Dominance (${tkR.toFixed(2)}x)`]);
    if (tkR > 1.5) signals.push(['var(--red)', `⚠️ RISK: Taker Buyer Dominance (${tkR.toFixed(2)}x)`]);
  } else {
    if (isExhausted) signals.push(['var(--red)', `⚠️ RISK: Exhaustion Detected (Reversal Prob >80%)`]);
    if (isFear) signals.push(['var(--red)', `⚠️ RISK: Aggressive Fear (Capitulation Flow Active)`]);
    if (d.funding != null && d.funding > 0.05) signals.push(['var(--yellow)', `⚠️ ALERT: Funding Overload (+${d.funding.toFixed(4)}%)`]);
    if (d.is_omni_capitulation) signals.push(['var(--red)', `⚠️ ALERT: Capitulation Tension (${tension.toFixed(2)}x)`]);
    if (d.selling_climax?.is_selling_climax) signals.push(['var(--green)', `✅ CONFIRMATION: Selling Climax (Vol ${d.selling_climax.vol_ratio?.toFixed(1)}x) — Liquidity absorption active`]);

    if (tkR < 0.8) signals.push(['var(--red)', `⚠️ RISK: Taker Seller Dominance (${tkR.toFixed(2)}x)`]);
  }

  // Merge core structural anomalies from backend
  const activeRisks = [];
  
  // ── POC Forensic Signals (v19.5) ──
  if (d.poc_metrics) {
      const m = d.poc_metrics;
      if (d.tri_factor_signal === 'INSTITUTIONAL_TRAP') {
          activeRisks.push(['#f43f5e', `🚨 RISK: Institutional Trap (Price runaway from POC ${(m.div_pct>0?'+':'')+m.div_pct.toFixed(2)}%)`]);
      } else if (Math.abs(m.div_pct) > 0.6) {
          const col = m.div_pct > 0 ? '#fbbf24' : '#22d3ee';
          activeRisks.push([col, `⚖️ ALERT: Value Divergence (${(m.div_pct>0?'+':'')+m.div_pct.toFixed(2)}% from POC)`]);
      }
  }

  if (d.is_toxic) activeRisks.push(['#fb923c', `⚠️ RISK: Extreme High-Frequency Trading Detected`]);
  if (d.spoof_signal && (d.spoof_signal.bid_spoof || d.spoof_signal.ask_spoof)) activeRisks.push(['#cc6600', `🚨 RISK: Orderbook Spoofing (Synthetic Liquidity)`]);
  const spoofPct = (d.wall_pattern && d.wall_pattern.spoof_pct) || 0;
  if (spoofPct > 50) activeRisks.push(['var(--yellow)', `⚠️ RISK: Orderbook Instability (${spoofPct}% Spoofed)`]);

  // Volume Regime alert (if present) - Context aware
  if (d.volume_regime === 'BULL') {
      if (isShort) activeRisks.push(['#f43f5e', `⚠️ RISK: Bullish Institutional Regime vs Short Bias`]);
      else activeRisks.push(['#10b981', `✅ CONFIRMATION: Bullish Institutional Regime`]);
  } else if (d.volume_regime === 'BEAR') {
      if (!isShort) activeRisks.push(['#f43f5e', `⚠️ RISK: Bearish Institutional Regime vs Long Bias`]);
      else activeRisks.push(['#10b981', `✅ CONFIRMATION: Bearish Institutional Regime`]);
  }

  // Combine tactical + structural
  const allSignals = [...activeRisks, ...signals];

  // Render into psy-tactical-container (inside Psychology Forensic card, below tape)
  const tactEl = $('psy-tactical-container');
  if (!tactEl) return;
  
  if (allSignals.length === 0) {
    tactEl.innerHTML = `<div class="dr-ok" style="font-family:'JetBrains Mono';font-size:10px;color:#10b981;opacity:0.6;">✅ No active forensic signals detected</div>`;
  } else {
    const header = `<div style="font-size:9px;font-family:'Outfit';color:#f43f5e;letter-spacing:1px;margin-bottom:4px;text-transform:uppercase;">🚨 [${allSignals.length}] FORENSIC SIGNALS & RISKS</div>`;
    const rows = allSignals.map(([col,txt]) => `<div class="dr-row" style="margin-bottom:2px;"><div class="dr-dot" style="background:${col}"></div><div class="dr-text" style="font-size:11px;">${txt}</div></div>`).join('');
    tactEl.innerHTML = header + rows;
  }
}

// ── RENDER: Grids (Heatmap) ──────────────────────────────────────────────────
function renderGrids(d, mode) {
  let hAct = '', hHist = '';
  d.periods.forEach(p => {
    const a1=(d.grid_actual['1m']||{})[p],a3=(d.grid_actual['3m']||{})[p],a5=(d.grid_actual['5m']||{})[p],a15=(d.grid_actual['15m']||{})[p];
    const h1=(d.grid_hist['1m']||{})[p],h3=(d.grid_hist['3m']||{})[p],h5=(d.grid_hist['5m']||{})[p],h15=(d.grid_hist['15m']||{})[p];
    const goodDir = v => (mode === 'SHORT' ? v > 0 : v < 0);
    hAct += `<tr><td>${p}</td><td class="${heatClass(a1,goodDir)}">${fmtD(a1)}</td><td class="${heatClass(a3,goodDir)}">${fmtD(a3)}</td><td class="${heatClass(a5,goodDir)}">${fmtD(a5)}</td><td class="${heatClass(a15,goodDir)}">${fmtD(a15)}</td></tr>`;
    const hC = (v) => v != null && Math.abs(v)>=5 ? 'heat-hi-red' : v != null && Math.abs(v)>=2 ? 'heat-lo-red' : 'heat-neut';
    hHist += `<tr><td>${p}</td><td class="${hC(h1)}">${fmtD(h1)}</td><td class="${hC(h3)}">${fmtD(h3)}</td><td class="${hC(h5)}">${fmtD(h5)}</td><td class="${hC(h15)}">${fmtD(h15)}</td></tr>`;
  });
  $('grid-actual').innerHTML = hAct;
  $('grid-hist').innerHTML = hHist;
}

function renderVolumeCard(d) {
  const lbl = document.getElementById('volume-state-label');
  const bdg = document.getElementById('volume-state-badge');
  if (!lbl || !bdg) return;

  const regime = d.volume_regime ? d.volume_regime.toUpperCase() : "UNKNOWN";
  const _rCol = { 'BULL': '#10b981', 'SIDEWAYS': '#71717a', 'NEUTRAL': '#71717a', 'BEAR': '#ef4444', 'UNKNOWN': '#71717a' };
  const _rIcon = { 'BULL': '▲', 'SIDEWAYS': '◆', 'NEUTRAL': '◆', 'BEAR': '▼', 'UNKNOWN': '?' };

  lbl.textContent = (_rIcon[regime] || '') + ' ' + regime;
  lbl.style.color = _rCol[regime] || '#71717a';

  if (regime === 'BULL') {
    bdg.textContent = 'MARKUP';
    bdg.style.color = '#10b981';
    bdg.style.background = 'rgba(16,185,129,0.12)';
  } else if (regime === 'BEAR') {
    bdg.textContent = 'MARKDOWN';
    bdg.style.color = '#ef4444';
    bdg.style.background = 'rgba(239,68,68,0.12)';
  } else if (regime === 'SIDEWAYS') {
    bdg.textContent = 'ACCUM / DIST';
    bdg.style.color = '#fbbf24';
    bdg.style.background = 'rgba(251,191,36,0.12)';
  } else {
    bdg.textContent = 'WAITING';
    bdg.style.color = '#71717a';
    bdg.style.background = 'rgba(255,255,255,0.05)';
  }

  const bpEl = document.getElementById('roan-bull-prob');
  if (bpEl) bpEl.textContent = Number(d.roan_bull_prob || 0).toFixed(1) + '%';
  const spEl = document.getElementById('roan-side-prob');
  if (spEl) spEl.textContent = Number(d.roan_side_prob || 0).toFixed(1) + '%';
  const brEl = document.getElementById('roan-bear-prob');
  if (brEl) brEl.textContent = Number(d.roan_bear_prob || 0).toFixed(1) + '%';
}

function renderLTE(d) {
  const lm = d.liquidity_matrix;
  if (!lm) return;

  const fmtP = v => {
      if (v == null || v === 0) return '—';
      return typeof window.fmtPrice === 'function' ? window.fmtPrice(v) : Number(v).toString();
  };
  
  const awEl = $('lm-ask-wall');
  const bwEl = $('lm-bid-wall');
  const ghEl = $('lm-ghost-high');
  const glEl = $('lm-ghost-low');
  const stEl = $('lm-status');
  
  if (!awEl) return;
  
  // Ask Wall
  if (lm.fw_ask_wall && lm.fw_ask_wall.vol > 0) {
      awEl.textContent = `${fmtP(lm.fw_ask_wall.price)} (${fmtP(lm.fw_ask_wall.vol)})`;
  } else {
      awEl.textContent = '—';
  }
  
  // Bid Wall
  if (lm.fw_bid_wall && lm.fw_bid_wall.vol > 0) {
      bwEl.textContent = `${fmtP(lm.fw_bid_wall.price)} (${fmtP(lm.fw_bid_wall.vol)})`;
  } else {
      bwEl.textContent = '—';
  }
  
  // Ghosts
  if (lm.ghosts && lm.ghosts.highs && lm.ghosts.highs.length > 0) {
      const h = lm.ghosts.highs[lm.ghosts.highs.length - 1];
      ghEl.textContent = `${fmtP(h.price)}`;
  } else {
      ghEl.textContent = '—';
  }
  
  if (lm.ghosts && lm.ghosts.lows && lm.ghosts.lows.length > 0) {
      const l = lm.ghosts.lows[lm.ghosts.lows.length - 1];
      glEl.textContent = `${fmtP(l.price)}`;
  } else {
      glEl.textContent = '—';
  }
  
  // Status check (Predator Lock)
  // If Target is blocked, show RED
  if (lm.target_blocked) {
      stEl.textContent = 'LOCKED';
      stEl.style.background = 'rgba(239, 68, 68, 0.2)';
      stEl.style.color = '#ef4444';
      stEl.style.border = '1px solid #ef4444';
  } else {
      stEl.textContent = 'SCANNING';
      stEl.style.background = 'rgba(255,255,255,0.05)';
      stEl.style.color = '#fff';
      stEl.style.border = 'none';
  }
}

// ── RENDER MULTI-TIMEFRAME BIAS MATRIX (v21.0 — Weighted Confluence) ──
window.renderMtfBias = function(d) {
  const tableBody = $('mtf-matrix-body');
  const confBadge = $('mtf-confluence-badge');
  if (!tableBody || !d || !d.mtf_bias) return;

  const tfs = ['1m', '3m', '5m', '15m', '1h', '4h', '1d'];
  let html = '';

  // Roan regime colors
  const _roanColor = { 'Bull': '#10b981', 'Sideways': '#71717a', 'Bear': '#ef4444' };
  const _roanIcon  = { 'Bull': '\u25b2', 'Sideways': '\u25c6', 'Bear': '\u25bc' };
  const _roanLabel = { 'Bull': 'BULL', 'Sideways': 'SIDEWAYS', 'Bear': 'BEAR' };

  tfs.forEach(function(tf) {
    var bias = d.mtf_bias[tf];
    if (!bias) return;

    var is821Long = bias.ema8_21 === 'LONG';
    var is2155Up = bias.ema21_55 === 'UPTREND';

    var ehlersText = '\u2014';
    var ehlersCol = '#7a8faa';
    if (d.srsi_info && d.srsi_info[tf]) {
      var ehl = d.srsi_info[tf];
      var k = ehl.k || 50;
      var k_prev = ehl.k_prev || 50;
      var slope = k - k_prev;

      if (k > 50 && slope < -0.5) { ehlersText = 'TOPPING'; ehlersCol = 'var(--red)'; }
      else if (k < 50 && slope > 0.5) { ehlersText = 'BOTTOMING'; ehlersCol = 'var(--green)'; }
      else if (k > 80) { ehlersText = 'OVERBOUGHT'; ehlersCol = 'var(--red)'; }
      else if (k < 20) { ehlersText = 'OVERSOLD'; ehlersCol = 'var(--green)'; }
      else if (slope > 0) { ehlersText = 'RISING'; ehlersCol = 'var(--green)'; }
      else if (slope < 0) { ehlersText = 'FALLING'; ehlersCol = 'var(--red)'; }
      else { ehlersText = 'NEUTRAL'; ehlersCol = 'var(--text2)'; }

      ehlersText += ' (' + Math.round(k) + ')';
    }

    // ── EMA 8/21 badge ──
    var badge821Class = is821Long ? 'long' : 'short';
    var badge821Icon = is821Long ? '\u25b2' : '\u25bc';
    var gapVal = Number(bias.gap_pct);
    var gapStr = isNaN(gapVal) ? '0.00' : (gapVal > 0 ? '+' : '') + gapVal.toFixed(2);
    var badge821Text = badge821Icon + ' ' + bias.ema8_21 + ' (' + gapStr + '%)';

    // ── EMA 21/55 badge ──
    var badge2155Class = is2155Up ? 'long' : 'short';
    var badge2155Icon = is2155Up ? '\u25b2' : '\u25bc';
    var badge2155Text = badge2155Icon + ' ' + (is2155Up ? 'BULL' : 'BEAR');


    html += '<tr>' +
      '<td>' + tf.toUpperCase() + '</td>' +
      '<td><span class="mtf-bias-badge ' + badge821Class + '">' + badge821Text + '</span></td>' +
      '<td><span class="mtf-bias-badge ' + badge2155Class + '">' + badge2155Text + '</span></td>' +
      '<td style="color:' + ehlersCol + '; font-weight:bold; letter-spacing:0.5px;">' + ehlersText + '</td>' +
      '</tr>';
  });

  tableBody.innerHTML = html;

  // ── Weighted Confluence Badge (SSOT: Backend-computed) ──
  // Score comes from backend `mtf_confluence_pct` field.
  // Frontend only renders the badge — no math here.
  if (confBadge) {
    var pct = (d.mtf_confluence_pct != null) ? d.mtf_confluence_pct : 0;
    var pctStr = (pct > 0 ? '+' : '') + Math.round(pct) + '%';
    confBadge.className = 'mtf-confluence-badge';

    if (pct >= 60) {
      confBadge.textContent = '\ud83d\ude80 BULL ALIGNED (' + pctStr + ')';
      confBadge.classList.add('bull-aligned');
    } else if (pct >= 25) {
      confBadge.textContent = '\u25b2 BULL LEAN (' + pctStr + ')';
      confBadge.classList.add('bull-aligned');
    } else if (pct <= -60) {
      confBadge.textContent = '\ud83d\udd3b BEAR ALIGNED (' + pctStr + ')';
      confBadge.classList.add('bear-aligned');
    } else if (pct <= -25) {
      confBadge.textContent = '\u25bc BEAR LEAN (' + pctStr + ')';
      confBadge.classList.add('bear-aligned');
    } else {
      confBadge.textContent = '\u2696\ufe0f MIXED CHOP (' + pctStr + ')';
      confBadge.classList.add('mixed-chop');
    }
    
    // SSOT: Sync to header
    const headerConfBadge = $('header-mtf-confluence-badge');
    if (headerConfBadge) {
      headerConfBadge.className = confBadge.className;
      headerConfBadge.classList.add('sticky-signal');
      headerConfBadge.textContent = 'FUSION: ' + confBadge.textContent;
    }
  }
};





// ── RENDER: Psychology & DNA ─────────────────────────────────────────────────
function renderPsychologyDNA(d) {
  updateTape(d);
  updatePriceBuffer(d.price);
  // Local aliases for verdict/DNA logic below
  const cvd = d.cvd || 0, taker = _getTaker(d);
  const spoof = (d.wall_pattern && d.wall_pattern.spoof_pct) || 0;
  const range = getPriceRange();
  const rvol = (d.rvol && d.rvol['5m'] ? d.rvol['5m'].ratio : 1.0);

  // Use backend-computed DNA-aware sentiment (no more frontend hardcoded constants)
  let targetSentiment = d.sentiment != null ? d.sentiment : 50;
  
  // Reversal Probability (SSOT: Backend-computed)
  // Backend sends pre-computed `reversal_probability` (0-99).
  let revProb = d.reversal_probability != null ? d.reversal_probability : 0;

  smoothedSentiment = lerp(smoothedSentiment, targetSentiment, EMA_ALPHA);
  smoothedPressure = lerp(smoothedPressure, revProb, EMA_ALPHA);
  const displayPress = Math.round(smoothedPressure);

  // Reversal Probability Bar update
  const pressureVal = $('psy-sentiment-val');
  const pressureBar = $('psy-pressure-bar');
  const globalRevVal = $('global-reversal-val');
  const globalRevBar = $('global-reversal-bar');
  
  if (pressureVal && pressureBar) {
    let gCol = 'var(--green)'; // Default low risk
    if (displayPress > 75) gCol = 'var(--red)'; // High reversal probability
    else if (displayPress > 45) gCol = 'var(--yellow)'; // Warning zone
    
    pressureVal.textContent = displayPress + '%';
    pressureVal.style.color = gCol;
    pressureBar.style.width = displayPress + '%';
    pressureBar.style.background = gCol;
    
    // Update the new Global Header Gauge
    if (globalRevVal && globalRevBar) {
      globalRevVal.textContent = displayPress + '%';
      globalRevVal.style.color = gCol;
      globalRevBar.style.width = displayPress + '%';
      globalRevBar.style.background = gCol;
      globalRevBar.style.boxShadow = `0 0 6px ${gCol}`;
    }
    
    }
    
    // Golden Fingerprint Gauge (Standalone Tension)
    const goldenVal = $('golden-val');
    const goldenBar = $('golden-bar');
    if (goldenVal && goldenBar) {
      if (d.golden_fingerprint) {
        const gf = d.golden_fingerprint;
        const ts = gf.match_pct || 0;
        goldenVal.innerText = ts.toFixed(1) + '%';
        goldenBar.style.width = ts + '%';
        
        let c = '#71717a'; // Default grey
        if (ts >= 85) c = '#fbbf24'; // Golden amber
        else if (ts >= 66) c = 'var(--green)'; // Green (building up)
        else if (ts >= 33) c = 'var(--yellow)'; // Yellow (mild)
        
        goldenVal.style.color = c;
        goldenBar.style.background = c;
        goldenBar.style.boxShadow = `0 0 6px ${c}`;
      } else {
        goldenVal.innerText = '0%';
        goldenBar.style.width = '0%';
        goldenBar.style.boxShadow = 'none';
      }
    }

  // ── Flow Dominance (smoothed, used by directional bias below) ──
  const rawFD = d.flow_dominance != null ? d.flow_dominance : 50;
  smoothedFlowDom = lerp(smoothedFlowDom, rawFD, 0.25);

  // ── Badge Hysteresis Removed (Real-time Verdict) ──────────────────────────
  // Read verdict directly from backend for zero-latency actionable flow
  const incomingVerdict = d.dna_verdict || 'BALANCED FLOW';
  _verdictCurrent = incomingVerdict;

  // ── Verdict Rendering (Backend-authoritative labels) ──────────────────────
  const vEl = $('psy-verdict'), dEl = $('psy-desc'), divEl = $('psy-div-container');
  divEl.innerHTML = '';
  const addPill = (txt, col) => { divEl.innerHTML += `<span class="psy-div-pill" style="background:${col}20;color:${col};border:1px solid ${col}40">${txt}</span>`; };

  const dnaCont = $('psy-dna-container'), dnaSignals = [];
  const isPara = d.is_parabolic || d.is_toxic;
  const aix = d.aix || {};

  // Map backend verdict → display label + color (no raw data re-derivation)
  const VERDICT_MAP = {
    'INSTITUTIONAL BID ABSORPTION': { icon: '🐋', color: 'var(--blue)',   desc: `Institutional volume absorbing sell pressure. EVR: ${(aix.aix||0).toFixed(1)}x`, dna: {icon:'🛡️',txt:isPara?'EXHAUSTION ABSORPTION':'BID ABSORPTION',cls:'dna-accum'} },
    'INSTITUTIONAL ASK ABSORPTION': { icon: '🐋', color: 'var(--yellow)', desc: `Institutional volume unloading to buyers. EVR: ${(aix.aix||0).toFixed(1)}x`, dna: {icon:'🏮',txt:isPara?'PARA DISTRIBUTION':'ASK ABSORPTION',cls:'dna-dist'} },
    'SUPPLY ABSORPTION':            { icon: '🏮', color: 'var(--yellow)', desc: 'Heavy limit selling at stable price. Supply being absorbed.', dna: {icon:'🏮',txt:isPara?'PARA DISTRIBUTION':'SUPPLY ABSORB',cls:'dna-dist'} },
    'DEMAND ABSORPTION':            { icon: '🛡️', color: 'var(--blue)',   desc: 'Aggressive selling quietly absorbed. Accumulation phase.', dna: {icon:'🛡️',txt:isPara?'EXHAUSTION ACCUMULATION':'DEMAND ABSORB',cls:'dna-accum'} },
    'BUY-SIDE IMBALANCE':           { icon: '⚡', color: 'var(--green)',  desc: 'Strong synchronized buying momentum.', dna: {icon:'⚡',txt:'BUY IMBALANCE',cls:'dna-eater'} },
    'SELL-SIDE IMBALANCE':          { icon: '⚠️', color: 'var(--red)',    desc: 'Strong selling pressure detected.', dna: {icon:'⚠️',txt:'SELL IMBALANCE',cls:'dna-dist'} },
    'MOMENTUM EXHAUSTION':          { icon: '🚨', color: 'var(--red)',    desc: 'Buying force spent. Tension high. Reversal imminent.', dna: null },
    'MOMENTUM DECAY':               { icon: '⏳', color: 'var(--yellow)', desc: `${(d.cvd_velocity||{}).direction||''} force decaying. Prepare for reversal.`, dna: {icon:'⏳',txt:'MOMENTUM DECAY',cls:'dna-climax'} },
    'BALANCED FLOW':                { icon: '⚖️', color: 'var(--text2)', desc: 'Market psychology neutral. Calibrating volume DNA.', dna: null },
  };
  const vm = VERDICT_MAP[_verdictCurrent] || VERDICT_MAP['BALANCED FLOW'];
  if (vEl.textContent !== `${vm.icon} ${_verdictCurrent}`) {
    vEl.textContent = `${vm.icon} ${_verdictCurrent}`;
    vEl.style.color = vm.color;



  }
  if (dEl.textContent !== vm.desc) dEl.textContent = vm.desc;
  if (vm.dna) dnaSignals.push(vm.dna);
  
  // ── EVR Intensity Bar (Fuzzy Logic Scale) ──────────────────────────────────
  const evrWrap = $('evr-bar-wrap'), evrBar = $('evr-bar'), evrLbl = $('evr-val-label');
  if (evrWrap && evrBar) {
    const val = aix.aix || 0;
    const isAbsMode = _verdictCurrent.includes('ABSORPTION') || _verdictCurrent.includes('ACCUMULATION') || aix.active || val > 10.0;
    
    if (isAbsMode) {
        evrWrap.style.display = 'block';
        // Use Log10 for bar scale because EVR is exponential (1M / 0.005)
        // Scale: 10^0 (1x) = 0%, 10^8 (100M) = 100%
        let logVal = Math.log10(Math.max(1, val));
        let pct = Math.min(100, Math.max(5, (logVal / 8) * 100));
        
        evrBar.style.width = pct + '%';
        evrBar.style.background = vm.color;
        evrBar.style.boxShadow = `0 0 15px ${vm.color}60`;
        evrLbl.textContent = `${val.toFixed(1)}x`;
        evrLbl.style.color = vm.color;
    } else {
        evrWrap.style.display = 'none';
    }
  }

  // Anomaly detections
  if (!isPara && rvol > 1.2 && taker > 1.15 && d.wall_pattern && d.wall_pattern.pattern !== 'SUSTAINED_SPOOF') dnaSignals.push({icon:'🍴',txt:'LIQUIDITY CONSUMPTION',cls:'dna-eater'});
  if (isPara && range > 0.25 && rvol < 0.70) dnaSignals.push({icon:'🎈',txt:'LIQUIDITY VOID',cls:'dna-pocket'});
  if (rvol > 2.8) dnaSignals.push({icon:'⚡',txt:'VOLUME CLIMAX',cls:'dna-climax'});
  if (Math.abs(cvd) > 80000 && dnaSignals.length === 0) dnaSignals.push({icon:'⬛',txt:'INSTITUTIONAL ORDERFLOW',cls:'dna-accum'});
  if (aix.active) dnaSignals.push({icon:'🛡️',txt:'INTERNAL ABSORPTION',cls:'dna-accum'});
  if (d.cvd_velocity && d.cvd_velocity.trend === 'FADING' && Math.abs(cvd) > 10000) dnaSignals.push({icon:'⏳',txt:'MOMENTUM DECAY',cls:'dna-climax'});

  // Divergence pills
  if (aix.active && aix.phase === 'ACCUMULATION') addPill('INSTITUTIONAL BID', 'var(--blue)');
  if (aix.active && aix.phase === 'DISTRIBUTION') addPill('INSTITUTIONAL ASK', 'var(--yellow)');
  if (d.cvd_velocity && d.cvd_velocity.trend === 'FADING' && Math.abs(cvd) > 10000) addPill('DECAY', 'var(--yellow)');
  if (vEl.textContent.includes('ABSORPTION') && !aix.active) addPill('SUPPLY WALL', 'var(--yellow)');
  if (vEl.textContent.includes('PASSIVE ACCUMULATION')) addPill('ACCUMULATION DIVERGENCE', 'var(--green)');
  if (vEl.textContent.includes('GREED')) addPill('MOMENTUM BUY', 'var(--green)');
  if (vEl.textContent.includes('FEAR')) addPill('MOMENTUM SELL', 'var(--red)');
  if (spoof > 50) addPill('MANIPULATION HIGH', 'var(--yellow)');
  if (d.volatility_alert) addPill('⚡ VOLATILITY', '#f59e0b');
  if (d.is_toxic) addPill('EXHAUSTION PHASE', '#fb923c');
  if (d.is_parabolic) addPill('⚡ PARABOLIC', '#ff6600');
  if (d.spoof_signal && (d.spoof_signal.bid_spoof || d.spoof_signal.ask_spoof)) addPill('⚠ SPOOF WALL', '#cc6600');
  if (d.counter_signal === 'SQUEEZE') addPill('⚡ COUNTER: SQUEEZE', '#0088ff');
  if (d.counter_signal === 'DUMP') addPill('⚡ COUNTER: DUMP', '#cc0000');
  if (d.failed_breakout && d.failed_breakout.detected) {
    const fb = d.failed_breakout;
    const isBull = fb.type === 'DISTRIBUTION_DIVERGENCE';
    const col = isBull ? '#f43f5e' : '#10b981';
    const label = isBull ? '🪤 DISTRIBUTION DIVERGENCE' : '🪤 ACCUMULATION DIVERGENCE';
    addPill(label, col);
    dnaSignals.push({icon:'🪤', txt: fb.type.replace('_', ' '), cls: isBull ? 'dna-dist' : 'dna-acc'});
  }
  const _cz = d.counter_zone;
  if (_cz && _cz.active) {
    const shield = _cz.reinforced ? ' 🛡️' : '';
    addPill(`⚡ BOUNCE R:R ${_cz.rr}x${shield}`, '#00ccff');
  }

  // ── BADGE PRIORITY: Limit to max 3 most important ──────────────────────
  // Trim divergence pills container to avoid noise overload
  if (divEl.children.length > 3) {
    while (divEl.children.length > 3) divEl.removeChild(divEl.lastChild);
  }

  // ── DIRECTIONAL BIAS: The single answer to "naik atau turun?" ──────────
  const biasEl = $('dir-bias-label'), biasDetail = $('dir-bias-detail');
  if (biasEl) {
    let bias = '⚖️ NEUTRAL', bCol = '#a1a1aa', detail = '';
    const fd = smoothedFlowDom || 50;
    const vc = _verdictCurrent || '';

    // Derive directional conclusion from verdict + flow dominance
    if (vc.includes('FEAR') && fd < 35) {
      bias = '↓ SHORT BIAS'; bCol = '#f43f5e'; detail = 'Momentum selling active';
    } else if (vc.includes('GREED') && fd > 65) {
      bias = '↑ LONG BIAS'; bCol = '#10b981'; detail = 'Momentum buying active';
    } else if (vc.includes('PASSIVE ACCUMULATION') || vc.includes('BID ABSORPTION')) {
      bias = '↑ REVERSAL LOADING'; bCol = '#3b82f6'; detail = 'Stealth buying detected';
    } else if (vc.includes('PASSIVE ABSORPTION') || vc.includes('ASK ABSORPTION')) {
      bias = '↓ DISTRIBUTION'; bCol = '#eab308'; detail = 'Smart money unloading';
    } else if (vc.includes('EXHAUSTED')) {
      bias = '↓ TOP FORMING'; bCol = '#f43f5e'; detail = 'Buy force spent';
    } else if (vc.includes('FADING')) {
      const fadeDir = (d.cvd_velocity || {}).direction || '';
      if (fadeDir === 'SELL' || fd < 40) {
        bias = '↓ BEAR FADING'; bCol = '#eab308'; detail = 'Sell momentum dying';
      } else if (fadeDir === 'BUY' || fd > 60) {
        bias = '↑ BULL FADING'; bCol = '#eab308'; detail = 'Buy momentum dying';
      } else {
        bias = '⚠️ MOMENTUM DYING'; bCol = '#eab308'; detail = 'Prepare for reversal';
      }
    } else if (fd > 65) {
      bias = '↑ LEAN LONG'; bCol = '#10b981'; detail = `Flow: ${Math.round(fd)}% bull`;
    } else if (fd < 35) {
      bias = '↓ LEAN SHORT'; bCol = '#f43f5e'; detail = `Flow: ${Math.round(100-fd)}% bear`;
    }

    // ── EHLERS MACRO FILTER OVERRIDE ──
    // When EHL mode active, Ehlers curvature takes priority as directional bias
    const eb = d.ehlers_bias;
    if (eb && d.srsi_mode === 'ehlers') {
      const dir = eb.direction;
      if (dir === 'OVERBOUGHT' || dir === 'BEARISH_CURVE') {
        bias = `↓ ${eb.label}`; bCol = '#f43f5e'; detail = eb.detail;
      } else if (dir === 'OVERSOLD' || dir === 'BULLISH_CURVE') {
        bias = `↑ ${eb.label}`; bCol = '#10b981'; detail = eb.detail;
      } else if (dir === 'RISING') {
        bias = `↑ ${eb.label}`; bCol = '#22c55e'; detail = eb.detail;
      } else if (dir === 'FALLING') {
        bias = `↓ ${eb.label}`; bCol = '#ef4444'; detail = eb.detail;
      } else {
        detail = eb.detail;
      }
      // Permission gate warnings
      if (eb.block_longs) detail += ' ⛔ BLOCK LONGS';
      if (eb.block_shorts) detail += ' ⛔ BLOCK SHORTS';
    }

    biasEl.textContent = bias;
    biasEl.style.color = bCol;
    // Show flow dominance as compact suffix in detail label
    const bullPct = Math.round(smoothedFlowDom);
    if (biasDetail) {
      biasDetail.style.display = 'inline';
      biasDetail.textContent = detail ? `${detail} · ${bullPct}%▲` : `${bullPct}%▲`;
    }

    // ── TRI-FACTOR ABSORPTION BADGE (inline, right of dir-bias) ──
    const triAbsBadge = $('tri-abs-badge');
    if (triAbsBadge) {
      const tfs = d.tri_factor_signal || 'NONE';
      if (tfs === 'ABSORPTION_LONG') {
        triAbsBadge.textContent = '🛡 ABSORBING';
        triAbsBadge.style.cssText = 'display:inline-block;font-size:10px;font-family:\'JetBrains Mono\';padding:3px 8px;border-radius:6px;letter-spacing:0.5px;font-weight:600;background:rgba(245,158,11,0.15);color:#f59e0b;border:1px solid rgba(245,158,11,0.35);';
      } else if (tfs === 'ABSORPTION_SHORT') {
        triAbsBadge.textContent = '🔻 ABSORBING';
        triAbsBadge.style.cssText = 'display:inline-block;font-size:10px;font-family:\'JetBrains Mono\';padding:3px 8px;border-radius:6px;letter-spacing:0.5px;font-weight:600;background:rgba(244,63,94,0.15);color:#f43f5e;border:1px solid rgba(244,63,94,0.35);';
      } else {
        triAbsBadge.style.display = 'none';
      }
    }

    // ── FAILED BREAKOUT TRAP BADGE (inline, right of dir-bias) ──
    const trapBadge = $('trap-badge');
    if (trapBadge) {
      const fb = d.failed_breakout;
      if (fb && fb.detected) {
        const isBull = fb.type === 'DISTRIBUTION_DIVERGENCE';
        const tCol = isBull ? '#f43f5e' : '#10b981';
        const tBg = isBull ? 'rgba(244,63,94,0.15)' : 'rgba(16,185,129,0.15)';
        const tBorder = isBull ? 'rgba(244,63,94,0.4)' : 'rgba(16,185,129,0.4)';
        trapBadge.textContent = `🪤 ${isBull ? 'DISTRIBUTION DIVERGENCE' : 'ACCUMULATION DIVERGENCE'} @ ${fb.trap_level}`;
        trapBadge.style.cssText = `display:inline-block;font-size:10px;font-family:'JetBrains Mono';padding:3px 8px;border-radius:6px;letter-spacing:0.5px;font-weight:600;background:${tBg};color:${tCol};border:1px solid ${tBorder};`;
      } else {
        trapBadge.style.display = 'none';
      }
    }
  }

  // Render DNA pills
  if (dnaSignals.length > 0 && dnaCont) {
    dnaCont.innerHTML = dnaSignals.map(s => `<div class="dna-pill ${s.cls}"><span>${s.icon}</span> ${s.txt}</div>`).join('');
  } else if (dnaCont) {
    dnaCont.innerHTML = `<div class="dna-pill dna-neut"><span>⚡</span> NEUTRAL FLOW</div>`;
  }

  // DNA History buffer (feeds Dual-Lane Tape)
  const primaryDna = dnaSignals.length > 0 ? dnaSignals[0] : {icon:'⚡',txt:'BALANCED',cls:'dna-neut'};
  // Latch the DNA state to history
  let finalDna = { state: primaryDna.txt||'BALANCED', cls: primaryDna.cls||'dna-neut', icon: primaryDna.icon||'⚡' };
  
  // OVERRIDE: Prioritize Tri-Factor Footprint Absorption in history if present
  if (d.tri_factor_signal === 'ABSORPTION_LONG') {
    finalDna = { state: 'FP ABSORPTION (LONG)', cls: 'dna-abs-long', icon: '🛡️' };
  } else if (d.tri_factor_signal === 'ABSORPTION_SHORT') {
    finalDna = { state: 'FP ABSORPTION (SHORT)', cls: 'dna-abs-short', icon: '🏮' };
  }

  dnaHistory.push({ ...finalDna, ts: Date.now() });
  if (dnaHistory.length > TAPE_MAX) dnaHistory.shift();

  // Update Absorption-Only history lane
  let absEntry = { side: 'NONE', ts: Date.now() };
  if (d.tri_factor_signal === 'ABSORPTION_LONG')  absEntry.side = 'LONG';
  if (d.tri_factor_signal === 'ABSORPTION_SHORT') absEntry.side = 'SHORT';
  
  absHistory.push(absEntry);
  if (absHistory.length > TAPE_MAX) absHistory.shift();
}

// ── RENDER: Macro Sentiment (Whales vs Retail) ───────────────────────────────
function renderMacroSentiment(d) {
  const ls = d.ls || {};
  if (!ls.ratio) return;

  const wRatio = ls.whale_ratio || 1.0;
  const wLong = ls.whale_long_pct || 50;
  $('whale-ls-ratio').textContent = wRatio.toFixed(2);
  $('whale-long-pct').textContent = wLong.toFixed(1) + '%';
  $('whale-bar-long').style.width = wLong + '%';
  $('whale-bar-short').style.width = (100 - wLong) + '%';
  
  const wBadge = $('whale-macro-badge');
  const wDot = $('whale-signal-dot');
  if (ls.signal === 'INSTITUTIONAL_ACCUMULATION') {
    wBadge.textContent = 'ACCUMULATION'; wBadge.style.color = 'var(--green)'; wBadge.style.background = 'rgba(0,255,136,0.1)';
    wDot.style.background = 'var(--green)'; wDot.style.boxShadow = '0 0 8px var(--green)';
  } else if (ls.signal === 'INSTITUTIONAL_DISTRIBUTION') {
    wBadge.textContent = 'DISTRIBUTION'; wBadge.style.color = 'var(--red)'; wBadge.style.background = 'rgba(255,68,102,0.1)';
    wDot.style.background = 'var(--red)'; wDot.style.boxShadow = '0 0 8px var(--red)';
  } else {
    wBadge.textContent = ls.signal.replace('_',' '); wBadge.style.color = '#00aaff'; wBadge.style.background = 'rgba(0,170,255,0.1)';
    wDot.style.background = '#00aaff'; wDot.style.boxShadow = 'none';
  }

  const rRatio = ls.ratio || 1.0;
  const rLong = ls.long_pct || 50;
  $('retail-ls-ratio').textContent = rRatio.toFixed(2);
  $('retail-long-pct').textContent = rLong.toFixed(1) + '%';
  $('retail-bar-long').style.width = rLong + '%';
  $('retail-bar-short').style.width = (100 - rLong) + '%';
  
  const rColor = rRatio > 1.2 ? 'var(--red)' : rRatio < 0.8 ? 'var(--green)' : 'var(--text3)';
  $('retail-ls-ratio').style.color = rColor;

  // ── Wyckoff Phase Badge ──────────────────────────────────────────────────
  renderWyckoff(d);

  // ── Cross-Coin Macro Radar ───────────────────────────────────────────────
  if (d.cross_coin_macro) {
    const cm = d.cross_coin_macro;
    const gDist = cm.global_distribution || {};
    const symPhase = cm.symbol_phase || 'UNKNOWN';
    
    if ($('cross-macro-phase')) {
      $('cross-macro-phase').textContent = symPhase;
      if (symPhase.includes('ACCUMULATION')) {
        $('cross-macro-phase').style.color = '#10b981';
      } else if (symPhase.includes('PUMP') || symPhase.includes('WALL UP')) {
        $('cross-macro-phase').style.color = '#3b82f6';
      } else if (symPhase.includes('TRAP')) {
        $('cross-macro-phase').style.color = '#f59e0b';
      } else if (symPhase.includes('BLEED') || symPhase.includes('DISTRIBUTION')) {
        $('cross-macro-phase').style.color = '#f43f5e';
      } else {
        $('cross-macro-phase').style.color = '#a1a1aa';
      }
    }
    
    if ($('cross-macro-bar')) {
      let barHtml = '';
      let msgParts = [];
      
      const phaseData = {};
      for (const [phase, pct] of Object.entries(gDist)) {
        if (pct > 0) {
          const phaseNum = phase.split(' - ')[0];
          if (!phaseData[phaseNum]) phaseData[phaseNum] = 0;
          phaseData[phaseNum] += pct;
        }
      }
      
      const sortedPhases = Object.keys(phaseData).sort();
      for (const phaseNum of sortedPhases) {
        const pct = phaseData[phaseNum];
        let c = '#71717a';
        if (phaseNum === '1') c = '#10b981';
        else if (phaseNum === '2') c = '#3b82f6';
        else if (phaseNum === '3') c = '#0ea5e9';
        else if (phaseNum === '4') c = '#f59e0b';
        else if (phaseNum === '5') c = '#ef4444';
        
        barHtml += `<div style="height:100%; width:${pct}%; background:${c};" title="Phase ${phaseNum}: ${pct.toFixed(1)}%"></div>`;
        msgParts.push(`
          <div style="display:flex; align-items:center; gap:4px; background:rgba(0,0,0,0.2); padding:2px 6px; border-radius:4px; border-left:2px solid ${c}; border-bottom:1px solid rgba(255,255,255,0.05);">
            <span style="color:${c}; font-weight:700; font-size:9px;">P${phaseNum}</span>
            <span style="color:#e4e4e7; font-size:10px;">${pct.toFixed(1)}%</span>
          </div>
        `);
      }
      $('cross-macro-bar').innerHTML = barHtml;
      if ($('cross-macro-msg')) $('cross-macro-msg').innerHTML = msgParts.join('') || 'No Macro Data';
    }
  }
}

// ── RENDER: USDT.D Macro Gates ───────────────────────────────────────────────
function renderMacroUSDT(d) {
  const badge = $('usdt-d-badge');
  const valEl = $('usdt-d-val');
  const trendEl = $('usdt-d-trend');
  const gateBadge = $('macro-risk-gate-badge');

  if (d.usdt_d) {
    if (badge) badge.style.display = 'flex';
    if (valEl) valEl.textContent = d.usdt_d.value.toFixed(2) + '%';
    
    if (trendEl) {
      if (d.usdt_d.trend === 'UP') {
        trendEl.textContent = '▲';
        trendEl.style.color = '#fff';
        if (badge) { badge.style.borderColor = '#f43f5e'; badge.style.background = '#f43f5e'; badge.style.color = '#fff'; }
      } else if (d.usdt_d.trend === 'DOWN') {
        trendEl.textContent = '▼';
        trendEl.style.color = '#fff';
        if (badge) { badge.style.borderColor = '#10b981'; badge.style.background = '#10b981'; badge.style.color = '#fff'; }
      } else {
        trendEl.textContent = '—';
        trendEl.style.color = '#a1a1aa';
        if (badge) { badge.style.borderColor = 'rgba(255,255,255,0.1)'; badge.style.background = 'rgba(255,255,255,0.05)'; badge.style.color = '#a1a1aa'; }
      }
    }
  } else {
    if (badge) badge.style.display = 'none';
  }

  if (gateBadge) {
    if (d.macro_blocked) {
      gateBadge.style.display = 'flex';
      gateBadge.title = d.macro_block_reason || 'USDT.D SPIKE';
    } else {
      gateBadge.style.display = 'none';
    }
  }
}

function renderWyckoff(d) {
  const el = $('wyckoff-badge');
  if (!el) return;
  const w = d.wyckoff;
  if (!w || w.phase === 'UNKNOWN') {
    el.style.display = 'none';
    return;
  }

  const MAP = {
    'A': { label: 'Phase A — SC',     color: '#ff4466', bg: 'rgba(255,68,102,0.12)', icon: '🔴' },
    'B': { label: 'Phase B — Range',  color: '#f59e0b', bg: 'rgba(245,158,11,0.12)', icon: '🟡' },
    'C': { label: 'Phase C — SPRING', color: '#00ff88', bg: 'rgba(0,255,136,0.15)', icon: '🟢' },
    'D': { label: 'Phase D — SOS',    color: '#00d4ff', bg: 'rgba(0,212,255,0.12)', icon: '▲' },
    'E': { label: 'Phase E — MARKUP', color: '#22d3ee', bg: 'rgba(34,211,238,0.12)', icon: '⚡' },
  };
  const cfg = MAP[w.phase] || { label: w.phase, color: '#888', bg: 'transparent', icon: '❓' };
  const conf = Math.round((w.confidence || 0) * 100);
  const spring = w.is_spring ? ' 🌱 SPRING!' : '';

  el.style.display = 'flex';
  el.style.flexDirection = 'column';
  el.style.alignItems = 'flex-start';
  el.style.gap = '4px';
  el.style.padding = '10px 14px';
  el.style.borderRadius = '12px';
  el.style.background = cfg.bg;
  el.style.border = `1px solid ${cfg.color}33`;
  el.style.boxShadow = w.is_spring ? `0 0 15px ${cfg.color}44` : 'none';

  el.innerHTML = `
    <div style="display:flex;align-items:center;gap:6px;width:100%;justify-content:space-between;">
      <span style="font-size:9px;font-family:'Outfit';color:var(--text3);letter-spacing:1px;text-transform:uppercase;">WYCKOFF ANALYTICS</span>
      <span style="font-size:10px;font-family:'JetBrains Mono';color:var(--text3);opacity:0.8;">${conf}% CONFIDENCE</span>
    </div>
    <div style="font-weight:700;color:${cfg.color};font-size:15px;font-family:'Outfit';display:flex;align-items:center;gap:8px;margin-top:4px;">
      <span style="font-size:18px;">${cfg.icon}</span>
      <span>${cfg.label}${spring}</span>
    </div>
  `;
}

function renderCompression(d) {
  const el = $('spring-status-badge');
  if (!el) return;
  const c = d.compression;
  if (!c) return;

  const dot = $('spring-signal-dot');
  const band = $('spring-bandwidth');
  const ratio = $('spring-atr-ratio');
  const msg = $('spring-msg');

  band.textContent = c.bandwidth_pct.toFixed(1) + '%';
  ratio.textContent = c.atr_ratio.toFixed(2);

  if (c.is_compressed) {
    el.textContent = 'SPRING COMPRESSED';
    el.style.background = 'rgba(16,185,129,0.15)';
    el.style.color = '#10b981';
    el.style.boxShadow = '0 0 10px rgba(16,185,129,0.3)';
    dot.style.background = '#10b981';
    dot.style.boxShadow = '0 0 8px #10b981';
    msg.textContent = '⚡ SPRING COMPRESSION: Imminent Volatility Expansion';
    msg.style.color = '#10b981';
  } else {
    el.textContent = 'NORMAL';
    el.style.background = 'rgba(255,255,255,0.05)';
    el.style.color = '#71717a';
    el.style.boxShadow = 'none';
    dot.style.background = '#71717a';
    dot.style.boxShadow = 'none';
    msg.textContent = 'Energy building: NORMAL';
    msg.style.color = 'rgba(255,255,255,0.4)';
  }
}

// ── SMC CARD RENDERER (v2 — Full 6-Component) ──
window.renderSMCCard = function(d) {
    if (!d) return;

    var fmtP = function(v) {
        if (v == null || v === 0) return '—';
        return typeof window.fmtPrice === 'function' ? window.fmtPrice(v) : Number(v).toString();
    };

    // ── Distance badges (backward-compatible IDs) ──
    var cDistH = document.getElementById('smc-dist-sh');
    var cDistL = document.getElementById('smc-dist-sl');

    if (cDistH && d.smc_dist_sh !== undefined) {
        cDistH.textContent = d.smc_dist_sh.toFixed(2) + '%';
        cDistH.style.color = d.smc_dist_sh < 0 ? '#f43f5e' : '#10b981';
    }
    if (cDistL && d.smc_dist_sl !== undefined) {
        cDistL.textContent = d.smc_dist_sl.toFixed(2) + '%';
        cDistL.style.color = d.smc_dist_sl > 0 ? '#10b981' : '#f43f5e';
    }

    // ── Full SMC payload (new v2 data) ──
    var smc = d.smc;
    if (!smc) {
        // Fallback: render legacy DNA-only content
        var cContent = document.getElementById('smc-dna-content');
        if (cContent) _renderDNAFallback(d, cContent);
        return;
    }

    // ── Section 1: Market Structure ──
    var trendBadge = document.getElementById('smc-trend-badge');
    var trendLabel = document.getElementById('smc-trend-label');
    var timeline = document.getElementById('smc-swing-timeline');

    if (trendBadge) {
        var trend = smc.trend || 'RANGING';
        var strength = smc.trend_strength || 0;
        trendBadge.textContent = trend + ' (' + Math.round(strength) + '%)';
        if (trend === 'BULLISH') {
            trendBadge.style.background = 'rgba(16,185,129,0.15)';
            trendBadge.style.color = '#10b981';
            trendBadge.style.border = '1px solid rgba(16,185,129,0.3)';
        } else if (trend === 'BEARISH') {
            trendBadge.style.background = 'rgba(244,63,94,0.15)';
            trendBadge.style.color = '#f43f5e';
            trendBadge.style.border = '1px solid rgba(244,63,94,0.3)';
        } else {
            trendBadge.style.background = 'rgba(251,191,36,0.12)';
            trendBadge.style.color = '#fbbf24';
            trendBadge.style.border = '1px solid rgba(251,191,36,0.25)';
        }
    }

    if (trendLabel) {
        var icons = { 'BULLISH': '▲', 'BEARISH': '▼', 'RANGING': '◆' };
        var colors = { 'BULLISH': '#10b981', 'BEARISH': '#f43f5e', 'RANGING': '#fbbf24' };
        var t = smc.trend || 'RANGING';
        trendLabel.textContent = (icons[t] || '◆') + ' ' + t;
        trendLabel.style.color = colors[t] || '#a1a1aa';
    }

    // Swing timeline (last 8 swings)
    if (timeline && smc.swing_timeline) {
        var html = '';
        var swings = smc.swing_timeline;
        for (var i = 0; i < swings.length; i++) {
            var sw = swings[i];
            var lbl = sw.label || '?';
            var isHigh = sw.type === 'SH';
            var c = (lbl === 'HH' || lbl === 'HL') ? '#10b981' : (lbl === 'LL' || lbl === 'LH') ? '#f43f5e' : '#71717a';
            var icon = isHigh ? '▲' : '▼';
            html += '<span style="color:' + c + ';font-weight:600;">' + icon + lbl + '</span>';
            if (i < swings.length - 1) html += '<span style="color:#3f3f46;"> → </span>';
        }
        timeline.innerHTML = html || '<span style="color:#71717a;">NO SWINGS</span>';
    }

    // ── Section 2: Structural Events (BOS / CHoCH) ──
    var bosBadge = document.getElementById('smc-bos-badge');
    var chochBadge = document.getElementById('smc-choch-badge');
    var bosLabel = document.getElementById('smc-bos-label');
    var chochLabel = document.getElementById('smc-choch-label');
    var bc = smc.bos_choch || {};

    if (bc.type === 'BOS' && bosBadge && bosLabel) {
        bosBadge.style.display = 'block';
        var isBull = bc.direction === 'BULL';
        bosLabel.textContent = (isBull ? '▲ ' : '▼ ') + 'BOS ' + (isBull ? '↑' : '↓') + ' @ ' + fmtP(bc.level);
        bosLabel.style.color = isBull ? '#10b981' : '#f43f5e';
        bosBadge.style.borderColor = isBull ? 'rgba(16,185,129,0.3)' : 'rgba(244,63,94,0.3)';
        if (chochBadge) chochBadge.style.display = 'none';
    } else if (bc.type === 'CHOCH' && chochBadge && chochLabel) {
        chochBadge.style.display = 'block';
        var isBull2 = bc.direction === 'BULL';
        chochLabel.textContent = (isBull2 ? '▲ ' : '▼ ') + 'CHoCH ' + (isBull2 ? '↑' : '↓') + ' @ ' + fmtP(bc.level);
        chochLabel.style.color = isBull2 ? '#10b981' : '#f43f5e';
        chochBadge.style.borderColor = isBull2 ? 'rgba(16,185,129,0.3)' : 'rgba(244,63,94,0.3)';
        chochBadge.style.background = isBull2 ? 'rgba(16,185,129,0.08)' : 'rgba(244,63,94,0.08)';
        if (bosBadge) bosBadge.style.display = 'none';
    } else {
        if (bosBadge) bosBadge.style.display = 'none';
        if (chochBadge) chochBadge.style.display = 'none';
    }

    // ── Section 3: Order Blocks & FVG ──
    var obfvgEl = document.getElementById('smc-ob-fvg-container');
    if (obfvgEl) {
        var items = [];

        // Order Blocks (closest bull + bear)
        if (smc.closest_bull_ob) {
            var ob = smc.closest_bull_ob;
            items.push('<div style="display:flex;align-items:center;gap:6px;">' +
                '<span style="color:#10b981;font-weight:700;">🟢 BULL OB</span>' +
                '<span>' + fmtP(ob.low) + ' - ' + fmtP(ob.high) + '</span>' +
                '<span style="color:#71717a;">(' + ob.distance_pct + '%)</span>' +
                '</div>');
        }
        if (smc.closest_bear_ob) {
            var ob2 = smc.closest_bear_ob;
            items.push('<div style="display:flex;align-items:center;gap:6px;">' +
                '<span style="color:#f43f5e;font-weight:700;">🔴 BEAR OB</span>' +
                '<span>' + fmtP(ob2.low) + ' - ' + fmtP(ob2.high) + '</span>' +
                '<span style="color:#71717a;">(' + ob2.distance_pct + '%)</span>' +
                '</div>');
        }

        // Fair Value Gaps (closest bull + bear)
        if (smc.closest_bull_fvg) {
            var fg = smc.closest_bull_fvg;
            items.push('<div style="display:flex;align-items:center;gap:6px;">' +
                '<span style="color:#3b82f6;font-weight:700;">📊 BULL FVG</span>' +
                '<span>' + fmtP(fg.low) + ' - ' + fmtP(fg.high) + '</span>' +
                '<span style="color:#71717a;">(' + fg.distance_pct + '%)</span>' +
                '</div>');
        }
        if (smc.closest_bear_fvg) {
            var fg2 = smc.closest_bear_fvg;
            items.push('<div style="display:flex;align-items:center;gap:6px;">' +
                '<span style="color:#f59e0b;font-weight:700;">📊 BEAR FVG</span>' +
                '<span>' + fmtP(fg2.low) + ' - ' + fmtP(fg2.high) + '</span>' +
                '<span style="color:#71717a;">(' + fg2.distance_pct + '%)</span>' +
                '</div>');
        }

        if (items.length === 0) {
            items.push('<span style="color:#3f3f46;">NO ACTIVE OB/FVG</span>');
        }

        // Counters
        var countHtml = '<div style="display:flex;gap:12px;margin-top:6px;font-size:9px;color:#52525b;">' +
            '<span>OB: ' + (smc.ob_count || 0) + '</span>' +
            '<span>FVG: ' + (smc.fvg_count || 0) + '</span>' +
            '</div>';

        obfvgEl.innerHTML = items.join('') + countHtml;
    }

    // ── Section 4: Liquidity Zones ──
    var liqEl = document.getElementById('smc-liquidity-container');
    if (liqEl && smc.liquidity_zones) {
        var liqHtml = '';
        var zones = smc.liquidity_zones;
        for (var j = 0; j < Math.min(zones.length, 4); j++) {
            var z = zones[j];
            var isHigh2 = z.type === 'EQH' || z.type === 'UNSWEPT_HIGH';
            var arrow = isHigh2 ? '⬆' : '⬇';
            var zColor = z.swept ? '#52525b' : (isHigh2 ? '#f43f5e' : '#10b981');
            var statusBadge = z.swept
                ? '<span style="color:#52525b;background:rgba(82,82,91,0.2);padding:1px 6px;border-radius:4px;font-size:8px;">SWEPT</span>'
                : '<span style="color:#10b981;background:rgba(16,185,129,0.1);padding:1px 6px;border-radius:4px;font-size:8px;">UNSWEPT</span>';
            var touchInfo = z.touches > 1 ? ' (' + z.touches + ' touches)' : '';

            liqHtml += '<div style="display:flex;align-items:center;gap:6px;justify-content:space-between;">' +
                '<span style="color:' + zColor + ';">' + arrow + ' ' + z.type + ' @ ' + fmtP(z.level) + touchInfo + '</span>' +
                statusBadge +
                '</div>';
        }
        if (zones.length === 0) {
            liqHtml = '<span style="color:#3f3f46;">NO LIQUIDITY ZONES</span>';
        }
        liqEl.innerHTML = liqHtml;
    }

    // ── DNA Probabilities (Quant Lab historical) ──
    var cContent = document.getElementById('smc-dna-content');
    if (cContent) {
        _renderDNAFallback(d, cContent);
    }
};

// ── DNA Fallback Renderer (shared between v1 and v2) ──
function _renderDNAFallback(d, el) {
    if (!d.smc_dna || Object.keys(d.smc_dna).length === 0) {
        el.innerHTML = '<span style="color:#3f3f46">NO DNA DATA</span>';
        return;
    }

    var stateHtml = '<span style="color:#fff;font-weight:bold;">STATE:</span> ' + (d.smc_state || 'UNKNOWN') + '<br>';
    var pb = d.smc_dna.prob_bos_up ? d.smc_dna.prob_bos_up.toFixed(1) + '%' : '—';
    var ps = d.smc_dna.prob_bos_down ? d.smc_dna.prob_bos_down.toFixed(1) + '%' : '—';
    var wR = d.smc_dna.sweep_win_rate ? d.smc_dna.sweep_win_rate.toFixed(1) + '%' : '—';

    var probHtml = '<div style="margin-top:6px; display:flex; justify-content:space-between; text-align:center;">' +
      '<div style="flex:1;">' +
        '<div style="font-size:8px;color:#71717a;">PROB UP</div>' +
        '<div style="color:#10b981;font-size:12px;">' + pb + '</div>' +
      '</div>' +
      '<div style="flex:1;">' +
        '<div style="font-size:8px;color:#71717a;">WIN RATE</div>' +
        '<div style="color:#f59e0b;font-size:12px;">' + wR + '</div>' +
      '</div>' +
      '<div style="flex:1;">' +
        '<div style="font-size:8px;color:#71717a;">PROB DOWN</div>' +
        '<div style="color:#f43f5e;font-size:12px;">' + ps + '</div>' +
      '</div>' +
    '</div>';
    el.innerHTML = stateHtml + probHtml;
}

// ── EXIT RADAR CARD RENDERER ──
window.renderExitRadar = function(d) {
    if (!d) return;

    // v2 structured payload: d.exit_radar = {long: {state, score, tags}, short: {...}}
    var er = d.exit_radar;
    if (!er) {
        // Backward compat: old string fields
        er = {
            long:  {state: (d.exit_radar_long || 'STANDBY').replace(' LONG',''), score: 0, tags: []},
            short: {state: (d.exit_radar_short || 'STANDBY').replace(' SHORT',''), score: 0, tags: []}
        };
    }

    _renderRadarSide('long', er.long);
    _renderRadarSide('short', er.short);
};

function _renderRadarSide(side, data) {
    var statusEl = document.getElementById('radar-' + side + '-status');
    var tagsEl = document.getElementById('radar-' + side + '-tags');
    if (!statusEl) return;

    var state = data.state || 'STANDBY';
    var tags = data.tags || [];

    statusEl.textContent = state;

    // Colors based on state
    var col;
    if (state === 'HOLD') {
        col = '#10b981';
    } else if (state === 'KILL') {
        col = '#f43f5e';
    } else {
        col = '#a1a1aa';
    }

    statusEl.style.color = col;

    // Leading signal tags
    if (tagsEl) {
        if (tags.length > 0) {
            tagsEl.textContent = '⚡ ' + tags.join(' · ');
            tagsEl.style.color = state === 'KILL' ? '#fb7185' : '#71717a';
        } else {
            tagsEl.textContent = '';
        }
    }
}