# Product Requirements Document (PRD): Hermes Agent OS (Full Stack Integration)

## 1. Executive Summary
**Objective:** Transform Hermes into a fully autonomous **Agent OS** based on the "7-Step Full Stack" philosophy (Julian Goldie/TikTok), sementara tetap mematuhi 100% arsitektur asli Hermes (Nous Research).

**The Challenge:** Upaya sebelumnya untuk memaksa sistem *vault* berbasis Markdown eksternal dengan eksekusi `grep` dan injeksi *proxy* telah menyalahi desain *core* Hermes. PRD ini merumuskan ulang arsitektur untuk mencapai kapabilitas Agent OS yang *identik*, namun memanfaatkan subsistem *native* Hermes seperti `SQLite FTS5`, *Native memory tool*, dan *Cron Jobs*.

---

## 2. The 7-Step Agent OS Stack (Hermes Mapping)

Berikut adalah pemetaan *Full Stack Agent OS* ke dalam ekosistem bawaan Hermes:

### 2.1. Hardware
- **Current Concept:** Gateway di Mac + Eksekusi di Router OpenWrt (192.168.1.100).
- **Hermes Mapping:** Hermes mendukung 6 *terminal backends* secara *native*. Alih-alih membuat *script* SSH manual, Hermes dapat dihubungkan langsung ke *SSH Backend* bawaannya untuk mengeksekusi komando di OpenWrt.

### 2.2. Memory (The Vault)
- **Current Concept:** Folder Markdown (`~/.hermes/vault/`).
- **Hermes Mapping (Native):** 
  - **Short-Term/Contextual:** Memanfaatkan `~/.hermes/memories/MEMORY.md` (Catatan Agen) dan `USER.md` (Profil Pengguna). File ini secara otomatis di-*inject* ke *system prompt*.
  - **Long-Term/Forensics:** Menggunakan `session_search` tool bawaan (FTS5 SQLite `state.db`) untuk menarik pola *trading* dari percakapan berbulan-bulan lalu tanpa menghabiskan token.
  - **External Providers:** Integrasi *plugin* Mem0 atau Honcho via `hermes memory setup` untuk *knowledge graph* terstruktur (jika *flat file* dan SQLite tidak memadai).

### 2.3. Models
- **Hermes Mapping:** Memanfaatkan *Provider Resolution* Hermes (mengakses model secara langsung melalui API atau via OpenRouter). Kasus *error* `thought_signature` pada Gemini 3 diatasi dengan menstabilkan versi model ke Gemini 2.5 Flash via *proxy* / konfigurasi *native*.

### 2.4. Agents
- **Hermes Mapping:** Sistem *AIAgent Loop* (`run_agent.py`) bawaan Hermes akan menangani *tool dispatch*, *error recovery*, dan evaluasi logis tanpa perlu *script orchestration* eksternal.

### 2.5. Dashboard
- **Hermes Mapping:** Menggunakan `immortal-logger` UI (Forensics UI / `/omni-logs`) yang saat ini sudah beroperasi di OpenWrt (Port 5003).

### 2.6. Production
- **Hermes Mapping:** OpenWrt dengan PM2 (`ecosystem.config.js`). Eksekusi pembaruan ditangani secara disiplin menggunakan `deploy/fast_deploy.sh` (termasuk *syntax checking* dan *auto-backup*).

### 2.7. Loop (Autonomous Execution)
- **Hermes Mapping:** *Native Cron Jobs* (`~/.hermes/cron/`). Daripada menunggu *trigger* manual di Telegram, tugas-tugas *pre-move scanner* (analisa pada penutupan *candle* 15m/H1) akan dimasukkan ke dalam subsistem Cron Hermes agar agen dapat bangun, mengevaluasi pasar, menulis memori, lalu tidur kembali.

---

## 3. Implementation Plan (Hermes-Native Phase)

### Phase 1: Native Memory Optimization [✅ COMPLETED]
- **Action:** Nonaktifkan *tool overrides* dari *proxy* jika ada. (SELESAI: Lo sudah menonaktifkan *blacklist* di `gemini_proxy.py`).
- **Action:** Pastikan konfigurasi di `~/.hermes/config.yaml` sudah aktif:
  ```yaml
  memory:
    memory_enabled: true
    user_profile_enabled: true
    memory_char_limit: 2200  # (Bisa dinaikkan ke 4000 jika diperlukan)
  ```

### Phase 2: Autonomous Cron Loop [❌ PENDING (cron_mode: deny)]
- **Action:** Jangan membuat script Python/Bash manual. Gunakan *Natural Language Scheduler* bawaan Hermes dengan mengeksekusi perintah ini langsung di chat Telegram/CLI:
  > `/cron add "every 15 minutes" "Jalankan skrip python get_srsi_value_ehlers dan compute_sr_zones untuk SIRENUSDT via SSH di OpenWrt. Evaluasi hasilnya menggunakan data memori. Jika ada indikasi mean-reversion level institusi, segera kirimkan peringatan di chat ini."`

### Phase 3: Long-Term Forensics (External Providers) [❌ PENDING]
- **Action:** Evaluasi penggunaan `Mem0` atau `Honcho` untuk menghubungkan pola data koin yang kompleks apabila `session_search` tidak mencukupi untuk analisa *institutional-grade mean reversion*.

---

## 4. Technical Guardrails [ZERO-HALLUCINATION]
1. **Pemanfaatan Ekosistem Internal:** Segala aktivitas *recall* memori wajib menggunakan subsistem SQLite/Mem0 Hermes. Penulisan *script grep* independen dilarang.
2. **Integritas Tool Dispatch:** Tidak ada manipulasi *tool registry* secara klandestin via proxy eksternal. Semua *tools* menggunakan standar `registry.py` atau koneksi MCP (*Model Context Protocol*).
