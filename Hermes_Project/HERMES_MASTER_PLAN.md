# 🦅 HERMES AGENT INTEGRATION: MASTER PLAN

> **STATUS:** INITIATION
> **LOCATION:** `/Users/opixtm/Downloads/IMMORTAL_BOT/Hermes_Project/`
> **GOAL:** Mengintegrasikan Hermes Agent (Mac) ke dalam ekosistem Immortal Sniper (OpenWrt) secara deterministik tanpa duplikasi beban pada *Free API Keys* (OpenRouter).

---

## 🔴 1. ARCHITECTURAL INVARIANTS (HARGA MATI)
Berdasarkan protokol `GEMINI.md` dan `SSOT_PROTOCOL.md`:
1. **[NO-CIRCULAR-LIMITS]:** Hermes Agent DILARANG menggunakan *resource* API (Groq/OpenRouter) yang sama dengan jalur utama Immortal Sniper secara bersamaan jika berpotensi *Rate Limit 429*. Harus ada *Traffic Controller*.
2. **[ZERO-SIMULATION]:** Semua *endpoint* (Mac ↔ OpenWrt) harus menggunakan IP statis (misal `192.168.1.x`) dan diuji secara riil. Tidak ada fungsi *mock/dummy*.
3. **[LOGICAL-SEPARATION]:** Pemisahan tegas antara logika deterministik dan kognitif. Immortal Sniper bertugas memproduksi data deterministik (JSON, indikator), sedangkan Hermes bertugas menganalisis data tersebut secara kognitif dan melaporkannya dalam *Natural Language* kepada pengguna via antarmuka obrolan.

---

## 🛠️ 2. PHASED IMPLEMENTATION STRATEGY

### PHASE 1: RECONNAISSANCE & BINDING (TAHAP SAAT INI)
- [x] Validasi *Local IP Address* dari iMac (Mac host) di jaringan lokal.
- [x] Verifikasi *Port Gateway* dari Hermes Agent yang berjalan (PID 92139) - *Apakah port 11434, 3000, atau 8080?*
- [x] Tes `curl` dari OpenWrt (192.168.1.100) ke Mac untuk memastikan tidak ada *Firewall* yang memblokir.

### PHASE 2: PROXY INTERCEPTION
- [x] Modifikasi `gemini_proxy.py` di OpenWrt untuk mengenali instruksi khusus yang harus di-*route* ke Hermes Agent (Mac) vs yang di-*route* ke OpenRouter/Groq.
- [x] Setup *Payload Translator* agar format yang dikirim ke Hermes sesuai dengan standar OpenAI/Anthropic yang dianut oleh *gateway* Hermes.

### PHASE 3: EXECUTION VALIDATION
- [x] Eksekusi perintah simulasi jaringan (Bukan simulasi AI, tapi *dry-run* paket jaringan).
- [x] Validasi log di PM2 dan *Gateway Logs* Hermes Agent.

---

## ⚠️ 3. RISK FACTORS (RISK ANALYST SHIELD)
- **Bottleneck API Gratis:** Jika Hermes dikonfigurasi menggunakan OpenRouter gratisan, sistem bisa lumpuh jika *Immortal Sniper* dan *Hermes* melakukan tembakan secara paralel. Solusi: Alokasi *key* secara terpisah (Key Pool A untuk Immortal, Key Pool B untuk Hermes).
- **Network Latency:** Perpindahan dari OpenWrt -> Mac -> OpenRouter akan menambah ~150ms. Harus dipastikan *timeout limit* di `awacs_engine.py` cukup toleran.

---

*Prepared by: Antigravity (@backend-specialist)*
*Enforced by: GEMINI.md Protocols*

---

## 🚀 4. LATEST UPDATE (12 JUNE 2026): STABILIZATION RC1 (SESSION CLOSED)
- **Proxy Evolution:** `gemini_proxy.py` telah direfactor secara drastis menjadi *Release Candidate 1* (RC1) yang stabil. Fallback ke Groq/OpenRouter di-*eradicated* total. Trafik sekarang murni diarahkan ke 7 rotasi API Keys Google Gemini 2.5 Flash, memastikan *zero-budget operation* tanpa 429/413 errors.
- **Skill Unblocking:** Pemblokiran *tool* ber-prefix `skill_` telah dicabut dari proxy. Hermes kini memiliki *full visibility* dan hak eksekusi atas draf *skill quant* lokal yang ada (`omni-quant-mechanics`, dll.).
- **System Integrity Proven:** Uji coba *jailbreak* kepribadian membuktikan bahwa injeksi *System Prompt* via `SOUL.md` (OmniOracle) bekerja absolut dan tidak bisa ditembus oleh manipulasi percakapan. Hermes secara sadar mempertahankan jati dirinya sebagai mesin analitik tanpa jiwa.
- **State Locked:** Konfigurasi proxy dan routing Hermes telah di-backup *hard-copy* sebagai `gemini_proxy_RC1_stable.py` dan `config_RC1_stable.yaml`.
- **[❌ PENDING] Next Horizon:** Automasi logika *skill* `immortal-logger-analysis` yang diajukan secara otonom oleh Hermes.

