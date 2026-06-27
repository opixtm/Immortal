# =============================================================================
# config.py — Immortal Sniper Configuration
# Samakan pola dengan ALLIGATOR/config.py
# Edit nilai di sini, tidak perlu input manual di dashboard.
# =============================================================================

# ──────────────────────────────────────────
# AI
# ──────────────────────────────────────────
GEMINI_API_KEYS = [
    "YOUR_GEMINI_API_KEY_1",
    "YOUR_GEMINI_API_KEY_2",
    "YOUR_GEMINI_API_KEY_3",
    "YOUR_GEMINI_API_KEY_4",
    "YOUR_GEMINI_API_KEY_5",
    "YOUR_GEMINI_API_KEY_6",
    "YOUR_GEMINI_API_KEY_7",
    "YOUR_GEMINI_API_KEY_8"
]
GEMINI_API_KEY = GEMINI_API_KEYS[0]
GEMINI_MODEL   = "gemini-3-flash-preview"

GROQ_KEYS = [
    "YOUR_GROQ_API_KEY_1",
    "YOUR_GROQ_API_KEY_2",
    "YOUR_GROQ_API_KEY_3",
    "YOUR_GROQ_API_KEY_4",
    "YOUR_GROQ_API_KEY_5",
    "YOUR_GROQ_API_KEY_6"
]

OPENROUTER_KEYS = [
    "YOUR_OPENROUTER_API_KEY_1",
    "YOUR_OPENROUTER_API_KEY_2",
    "YOUR_OPENROUTER_API_KEY_3",
    "YOUR_OPENROUTER_API_KEY_4",
    "YOUR_OPENROUTER_API_KEY_5",
    "YOUR_OPENROUTER_API_KEY_6",
    "YOUR_OPENROUTER_API_KEY_7"
]

# ──────────────────────────────────────────
# SERVER
# ──────────────────────────────────────────
HOST = "0.0.0.0"
PORT = 5002

# ──────────────────────────────────────────
# RISK MANAGEMENT (USDT-BASE)
# ──────────────────────────────────────────
INITIAL_BALANCE = 2000.0
RISK_PER_TRADE_PCT = 0.02   # 2% Risk = $40 Max Loss
DEFAULT_LEVERAGE = 20

# ──────────────────────────────────────────
# TELEGRAM (opsional — untuk alert)
# ──────────────────────────────────────────
TELEGRAM_BOT_TOKEN = "YOUR_TELEGRAM_BOT_TOKEN"   # Token Immortal Sniper
TELEGRAM_CHAT_ID   = "@CuanSinyalKong"
