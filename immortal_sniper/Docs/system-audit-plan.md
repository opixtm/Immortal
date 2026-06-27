# System Audit Plan — Immortal Sniper / Omni Ghost Dashboard

> Full audit report: see `system-audit-report.md` artifact

## Findings Summary (8 total)

| # | Finding | Severity | Status |
|---|---------|----------|--------|
| 1 | MTF Confluence Score computed in frontend (SSOT violation) | **HIGH** | ✅ FIXED — backend computes `mtf_confluence_pct` |
| 2 | Reversal Probability assembled in frontend | **MEDIUM** | ✅ FIXED — backend sends `reversal_probability` |
| 3 | Multi-Agent Veto advisory-only — is_tembak ungated | **HIGH** | ⚠️ MITIGATED — Pre-Move Hunter already gated; Omni logger is info-only |
| 4 | `_rt_footprint` unbounded — OOM risk on OpenWrt | **MEDIUM** | ✅ FIXED — 5000 bucket hard cap added |
| 5 | `_klines_locks` dict mutated without guard | **LOW** | 📝 Documented — low risk at current scale |
| 6 | Ehlers SRSI diverges from TradingView standard | **LOW** | 📝 Documented — intentional per v17.10 design |
| 7 | LLM veto prompt lacks deterministic enforcement | **MEDIUM** | ✅ FIXED — post-LLM hard override in narrative.py |
| 8 | Legacy HMM Dead Code (`hmm_client.py`, `hmm_regime.py`) | **LOW** | ✅ PURGED — Removed unused legacy files |

## Execution Log
1. ✅ Fix #7 (Deterministic veto override) — `narrative.py:893-915`
2. ✅ Fix #4 (_rt_footprint 5000 bucket cap) — `omni_engine.py:1595-1604`
3. ✅ Fix #1 (MTF Confluence → backend SSOT) — `omni_engine.py:2383-2422`, `omni-render.js:1088-1092`
4. ✅ Fix #2 (RevProb → backend SSOT) — `omni_engine.py:2425-2435`, `omni-render.js:1140-1159`
5. ⚠️ #3 re-evaluated: Pre-Move Hunter already has veto gate; Omni logger is diagnostic
6. 📝 #5, #6 documented as awareness items (no code change needed)
7. ✅ Purged #8 (Legacy HMM Dead Code) — removed `hmm_client.py`, `hmm_regime.py`
