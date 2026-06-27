# PROJECT PLAN: Risk Management Architecture (USDT-Base)

## 1. Context & Objectives
- **Goal**: Implement a deterministic, mathematics-first Risk Management (RM) system integrating `calc.html` parameters into the `omni_engine.py` core.
- **Agent**: `project-planner` + `risk-manager`
- **Constraint 1**: No Hedging. Stop-Loss (SL) is the absolute defense.
- **Constraint 2**: Static Initial Balance of $2000.
- **Constraint 3**: All sizing metrics (Quantity) must be converted to **Size (USDT)** and **Margin (USDT)**. Coin quantities are irrelevant for risk gates.

## 2. Quantitative Parameters (The Absolute Math)
- **Base Balance**: `$2000` (Hardcoded in `config.py` for SSOT).
- **Risk Limit (1R)**: `2%` of Balance = **$40 Max Loss per trade**.
- **Stop-Loss Architecture**: Dynamic, based on **Average True Range (ATR)**. 
  - Standard SL Distance = `1.5 × ATR (15m)`.
- **Position Sizing Formula**: 
  - `Position Size (USDT) = 1R ($40) / SL_Percentage`
  - `Margin (USDT) = Position Size (USDT) / Leverage`

## 3. Task Breakdown & Execution Phases

### Phase 1: Engine RM Integration (`immortal_sniper/config.py` & `engine/omni_engine.py`)
- [ ] Inject RM Constants in `config.py`:
  - `INITIAL_BALANCE = 2000.0`
  - `RISK_PER_TRADE_PCT = 0.02  # 2%`
  - `DEFAULT_LEVERAGE = 20`
- [ ] Build `calculate_position_size()` in `omni_engine.py` (or `indicators.py`).
  - Calculate `sl_pct` dynamically using `1.5 * ATR`.
  - Calculate `position_size_usdt` and `margin_usdt`.
- [ ] Implement **Mechanical Veto**: If `margin_usdt > (INITIAL_BALANCE * 0.1)` (e.g., max 10% margin utilization), trigger `HOLD FIRE (RISK VIOLATION)`.

### Phase 2: SSOT Endpoint Delivery (`immortal_sniper.py`)
- [ ] Ensure the `/api/omni` payload delivers ONLY the pre-calculated `margin_usdt`, `position_size_usdt`, and `sl_distance_pct`. 
- [ ] Remove any logic that calculates coin quantities for risk gating.

### Phase 3: Frontend Refactoring (`omni.html` & `calc.html`)
- [ ] **`omni.html`**: Replace all visual indicators of "Coin Quantity" with `Position Size (USDT)` and `Margin (USDT)`.
- [ ] **`calc.html`**: Align the calculator to solely output Size and Margin in USDT. Lock the Balance field to $2000 (syncing with config).
- [ ] Strip out JS math from both HTML files. UI must purely render the `d.risk_metrics` JSON payload from the backend.

### Phase 4: Pre-flight Verification & Deploy
- [ ] Run `htmlhint` and `python3 -m py_compile`.
- [ ] Execute `./fast_deploy.sh` to OpenWrt.
- [ ] Verify logs to ensure `HOLD FIRE` triggers properly on high-volatility coins.

## 4. Socratic Gate Clearance
- [x] Standard RM logic requested? **YES**.
- [x] No Hedging (Absolute SL)? **YES**.
- [x] $2000 Static Balance? **YES**.
- [x] USDT Size/Margin Focus (No Coin Quantity)? **YES**.

---
*End of Plan.*
