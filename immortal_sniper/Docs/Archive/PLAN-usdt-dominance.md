# PLAN: USDT Dominance Analyzer Integration

## 1. Context & Objective
**Objective:** Institutionalize macro sentiment tracking by integrating a USDT.D (Tether Dominance) analyzer.
**Constraint:** USDT.D correlation is primarily valid for **MAJOR CAP** assets. The gating logic will exclusively target `MAJOR` assets and ignore `MID-CAP` and `SHITCOIN`.
**Decision:** NO standalone dashboard. USDT.D will be integrated directly into both the Omni Dashboard (`omni.html`) and Sniper Dashboard (`sniper.html`) as a Macro Widget, and embedded into the Backend Engine as a Macro Risk Gate for Major Caps.
**Data Source:** CoinGecko API (Calculated: `(USDT Market Cap / Total Crypto Market Cap) * 100`) via background daemon caching.

## 2. Architecture Changes

### Backend (`engine/macro_engine.py` or equivalent)
- **Data Fetcher:** Create a background thread/task to fetch global market data from CoinGecko every 5 minutes.
- **Calculation:** Compute USDT.D percentage. Store a rolling window to determine trend (Slope).
- **Risk Gate Injection:** Pass USDT.D trend into `omni_engine.py` and `immortal_sniper.py`.
- **Constraint Enforcement:** If `asset_class == 'MAJOR'` AND USDT.D is heavily sloping UP (Crypto Bearish), trigger a `BLOCK_LONG` or `TOXIC LONG` override. For `SHITCOIN` and `MID-CAP`, USDT.D is treated as informational only.

### API Bridge (`immortal_sniper.py`)
- Inject `usdt_d_current` and `usdt_d_trend` into the existing JSON payloads for both `/api/omni/stream` and Sniper/Pre-Move API endpoints.

### Frontend (`templates/omni.html`, `templates/sniper.html`)
- **Omni Integration:** Add a compact UI element inside the existing `MACRO POSITIONING` glass panel in `omni.html`.
- **Sniper Integration:** Add a corresponding USDT.D macro badge/widget in the header or macro panel of `sniper.html`.
- **Visuals:** Display the current USDT.D percentage with an arrow indicating trend (e.g., `USDT.D: 4.5% 🔺`).

## 3. Implementation Phases

- [ ] **Phase 1: Backend Data Pipeline**
  - Implement CoinGecko Global API request logic.
  - Calculate USDT.D and trend slope.
  
- [ ] **Phase 2: Payload Integration**
  - Modify Omni payload builder.
  - Modify Sniper payload builder.

- [ ] **Phase 3: Logic Gating (Omni & Sniper Engine)**
  - Implement the Macro Risk Gate based on USDT.D slope strictly for `MAJOR` assets.
  - Bypass gate for `MID-CAP` and `SHITCOIN`.

- [ ] **Phase 4: Frontend UI Rendering**
  - Update DOM in `omni.html` & `static/omni-render.js`.
  - Update DOM in `sniper.html`.

## 4. Verification & Testing
- Validate CoinGecko API rate limits (strict 5m+ caching).
- Forward test the Macro Gate on a `MAJOR` asset vs a `SHITCOIN` to ensure the constraint holds.
