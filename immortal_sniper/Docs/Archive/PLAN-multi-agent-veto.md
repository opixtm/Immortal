# Multi-Agent Debate Integration (Option A & C)

## Goal
Implement a LangGraph-style Multi-Agent Debate pipeline using the existing 7-key Gemini proxy, first for On-Demand UI analysis (Phase 1), then as an autonomous VETO gatekeeper for Telegram alerts (Phase 2).

## Tasks

### Phase 1: On-Demand Deep Dive (Option A)
- [x] Task 1: Create 3 distinct system prompts (Technical Analyst, Risk/Macro Analyst, Head Trader/Manager) in `narrative.py`. -> Verify: Prompts are isolated and context-specific.
- [x] Task 2: Refactor the `gemini_analysis` function to execute 2 async API calls (Technical & Risk) in parallel via the `192.168.1.100:5004` proxy. -> Verify: Both calls resolve without rate limits.
- [x] Task 3: Chain the responses from Task 2 into a 3rd sequential API call (Head Trader/Manager) to generate the final decision. -> Verify: Manager correctly references the sub-agents' logic.
- [x] Task 4: Format the output JSON and update `sniper.html` / `omni.html` to render the debate clearly when the "Analisis Deep AI" button is clicked. -> Verify: UI shows the debate log and final verdict.

### Phase 2: Autonomous Gatekeeper (Option C)
- [x] Task 5: Inject a stripped-down version of the Multi-Agent pipeline into the main event loop of `immortal_sniper.py` before the `send_telegram_alert` function. -> Verify: Code placed correctly in the alert pipeline.
- [x] Task 6: Implement VETO logic: If the Manager Agent outputs "REJECT", silently drop the Telegram notification. If "APPROVE", append the Manager's reasoning to the Telegram message. -> Verify: False positive signals are blocked, valid signals pass through.

## Done When
- [x] Clicking "Analisis Deep AI" in the dashboard shows a 3-way agent debate.
- [x] Telegram alerts are strictly gated by the Manager Agent's approval, significantly reducing noise.

---

## 🏗️ System Prompts & JSON Schemas Architecture

### 1. Technical Analyst Agent (The Sniper)
**Role:** Pure price-action, momentum, and orderflow specialist. Ignores macro news.
**System Prompt Focus:**
- Evaluate Ehlers SuperSmoother EMA array (8/21/55).
- Detect Structural Divergences (SRSI vs Price).
- Identify liquidity sweeps, failed breakouts (Traps), and squeeze conditions.
- Strict adherence to Quant Lab `win-rate` baseline (if <50%, must flag low strength).
**JSON Output Schema:**
```json
{
  "directional_bias": "LONG | SHORT | NEUTRAL",
  "tactical_strength": "Int (0-100)",
  "key_levels_detected": ["List of strings (e.g., 'PDH Sweep', 'VAH Reject')"],
  "tech_rationale": "String (Cold, mathematical justification. Max 3 sentences)"
}
```

### 2. Risk / Macro Analyst Agent (The Shield)
**Role:** Capital preservation. Focuses on USDT.D, Funding Rates, Liquidity density, and Whale positioning.
**System Prompt Focus:**
- If USDT.D is spiking, flag `CRITICAL` risk for LONGs.
- Evaluate Asset Class (`MAJOR`, `MID-CAP`, `SHITCOIN`). If `SHITCOIN` with highly negative funding (< -0.005), flag `SQUEEZE RISK`.
- Cross-reference Roan Markov Regime. If attempting LONG in BEAR regime, flag `TOXIC`.
**JSON Output Schema:**
```json
{
  "macro_threat_level": "LOW | MEDIUM | CRITICAL",
  "liquidity_risk_flag": "SAFE | TOXIC_SQUEEZE | LOW_DENSITY",
  "veto_recommendation": "PASS | BLOCK",
  "risk_rationale": "String (Paranoid, defensive justification. Max 3 sentences)"
}
```

### 3. Head Trader / Manager Agent (The Executioner)
**Role:** Final decision maker. Synthesizes Tech & Risk reports. Enforces the Immortal System's Zero-Hopium policy.
**System Prompt Focus:**
- Input = `Technical JSON` + `Risk JSON` + `Live PnL/Tilt State`.
- **Absolute Rule:** If `Risk Analyst` flags `CRITICAL` threat OR `Technical Analyst` strength < 50, output MUST BE `REJECT`.
- If `APPROVE`, set exact execution bias.
**JSON Output Schema:**
```json
{
  "final_verdict": "APPROVE | REJECT",
  "execution_bias": "LONG | SHORT | NONE",
  "confidence_score": "Int (0-100)",
  "manager_summary": "String (Brutal, institutional verdict. Max 2 sentences. No hopium.)"
}
```
