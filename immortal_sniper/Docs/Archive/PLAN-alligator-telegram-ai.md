# Project Plan: Alligator Telegram AI

## Objective
Extend the Alligator Bot (`telegram_bot.py`) to support on-demand Deep AI analysis via Telegram, pulling data from the Immortal Sniper ecosystem, and upgrading existing commands with the 3-Agent VETO logic without destroying their original structures.

## Scope & Constraints
- **Core Principle:** Addition, not replacement. The existing logic of `/buaya`, `/awacs`, and `/ultimate` (SMC, Squeeze Pro, Scoreboard) remains intact.
- **New Commands:** Add `/omniAI [coin]` and `/sniperAI [coin]`.
- **Architecture:** Alligator Bot runs on Port 5001, Immortal Sniper runs on Port 5002. They communicate via local HTTP requests.

---

## Task Breakdown

### Phase 1: Context & Routing
- [ ] **Task 1:** Inspect `ALLIGATOR/telegram_bot.py` to identify the command routing structure (`handle_message`, `getUpdates` polling loop).
- [ ] **Task 2:** Inspect `ALLIGATOR/awacs_engine.py` to understand how the Gemini API is currently called for `/buaya` and `/awacs`.

### Phase 2: Implement `/omniAI` and `/sniperAI` (Cross-Service Bridge)
- [ ] **Task 3:** Create a new handler in `ALLIGATOR/telegram_bot.py` to process `/omniAI [coin]` and `/sniperAI [coin]`.
- [ ] **Task 4:** Write a helper function to fetch `http://127.0.0.1:5002/api/gemini?symbol=BTCUSDT&mode=omni` (or sniper mode).
- [ ] **Task 5:** Format the returned JSON response (which already contains the 3-Agent debate from Immortal Sniper) into a clean, readable Markdown string for Telegram. Send it to the user.

### Phase 3: Upgrade Existing Commands (`/buaya`, `/awacs`, `/ultimate`)
- [ ] **Task 6:** For `/buaya` and `/awacs` in `awacs_engine.py`: Refactor the Gemini call. Instead of a single prompt, wrap the existing AWACS/SMC data payload and send it through the 3-Agent Debate pipeline (Technical Analyst, Risk Manager, Head Trader).
- [ ] **Task 7:** Append the Head Trader's `final_verdict` and `manager_summary` to the bottom of the original AWACS/Buaya markdown response.
- [ ] **Task 8:** For `/ultimate`: Since this is a scoreboard of 12 VIP coins, optionally pass the scoreboard string to the Risk Manager agent to identify the most "Toxic" or "Safe" coin, and append a 1-sentence AI conclusion to the scoreboard.

### Phase 4: Verification & Deployment
- [ ] **Task 9:** Test the commands manually via Telegram to ensure no regressions in original AWACS/SMC data.
- [ ] **Task 10:** Verify rate limits are not exceeded (using parallel async calls like in Immortal Sniper).
- [ ] **Task 11:** Deploy to OpenWrt using `pm2 restart alligator-bot`.

---

## Verification Checklist
- [ ] `/omniAI BTCUSDT` successfully triggers Immortal Sniper's engine and returns the 3-Agent debate.
- [ ] `/awacs BTCUSDT 4h` still returns the SMC/Squeeze Pro metrics, but now ends with a Multi-Agent Verdict block.
- [ ] `/ultimate` scoreboard runs smoothly without delays and includes a brief AI summary.
- [ ] `pm2 logs alligator-bot` shows no errors or HTTP 500 crashes.
