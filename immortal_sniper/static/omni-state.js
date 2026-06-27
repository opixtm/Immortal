/**
 * omni-state.js — Global State & Configuration Manager
 * Architecture Refactor Phase 1: Modularization
 * Separates core variables from UI rendering logic.
 */

// ── CONSTANTS & TUNING PARAMETERS ────────────────────────────────────────────
window.POLLING_MS = 750;
window.STALE_THRESHOLD_MS = 20000;
window.EMA_ALPHA = 0.15;

// ── CONNECTIVITY STATE ───────────────────────────────────────────────────────
window._wsRetryCount = 0;
window._sseRetryCount = 0;
window._MAX_RETRIES = 50;
window._BASE_DELAY = 2000;
window._MAX_DELAY = 30000;
window.ws = null;
window.depthWs = null;
window._wsHeartbeatTimer = null;
window.evtSource = null;
window.wsConnected = false;

// ── RENDERING HASHES (Debounce) ──────────────────────────────────────────────
window._lastDataHash = '';
window._hashes = { core: '', tactical: '', srsi: '', macro: '', vol: '', volumeCard: '', fp: '', wall: '' };

// ── CORE ENGINE STATE ────────────────────────────────────────────────────────
window.isRunning = false;
window.lastSymbol = '';
window.lastWsPrice = 0;
window.lastDataTs = 0;
window.lastAutoMode = 'LONG';
window.gridVisible = false;
window.isFetching = false;

// ── FORENSIC BUFFERS ─────────────────────────────────────────────────────────
window.priceHistory = [];
window.smoothedSentiment = 50;
window.smoothedPressure = 0;
window.smoothedFlowDom = 50;
window._verdictCurrent = 'BALANCED FLOW';
window._verdictCandidate = '';
window._verdictCandidateTicks = 0;
window.VERDICT_HYSTERESIS_TICKS = 3;

// ── ARMING & CONFIG STATE ────────────────────────────────────────────────────
window._armState = {
  srsiMode: 'standard',
  ehlersK: { "1m": 8, "3m": 8, "5m": 8, "15m": 8, "1h": 8, "4h": 8 },
  rsiLen: { "1m": 13, "3m": 13, "5m": 13, "15m": 13, "1h": 13, "4h": 13, "1d": 13 },
  rsiSmaLen: { "1m": 13, "3m": 13, "5m": 13, "15m": 13, "1h": 13, "4h": 13, "1d": 13 }
};

// ── SCALP-GRADE BUFFERS ──────────────────────────────────────────────────────
window._lastAggTrades = [];
window._lastLiquidation = null;
window._depthSnapshot = null;
window._emaSpread = null;
window._emaImbalance = null;
window._latestSrsiInfo = null;
window._lastScalpUiUpdate = 0;
window._activeSrsiTf = '1m';

// ── FRVP CO-OP STATE ─────────────────────────────────────────────────────────
window._frvpData = null;
window._frvpVa = { vah: null, val: null, poc: null };

/**
 * Utility: Backoff Delay Calculator
 */
window._backoffDelay = function (count) {
  return Math.min(window._BASE_DELAY * Math.pow(2, count), window._MAX_DELAY) + Math.random() * 1000;
};

/**
 * Utility: DOM Selector Alias
 */
window.$ = id => document.getElementById(id);

console.log('[OMNI-STATE] Module Initialized ✅');
