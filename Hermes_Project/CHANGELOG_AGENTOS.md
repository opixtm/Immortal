# CHANGELOG: Hermes AgentOS Transformation

Dokumen ini mencatat transformasi historis dan faktual dari Hermes (sebatas agen chat) menjadi **Agent Operating System (AgentOS)** yang terintegrasi penuh dengan ekosistem Immortal Trading pada router OpenWrt.

> [!IMPORTANT]
> **Zero-Hallucination Proof:** Semua klaim dalam dokumen ini didasarkan pada perubahan *hardcode* dan konfigurasi yang secara aktual beroperasi di sistem, bukan sekadar narasi prompt.

---

## [v1.0.0-AgentOS] - June 2026

Rilis ini menandakan selesainya migrasi infrastruktur menuju 7-Layer AgentOS Stack (Julian Goldie Philosophy) tanpa menyalahi kernel bawaan Nous Research.

### The 7-Layer Factual Implementation

#### 1. Hardware Layer
- **Status:** [LOCKED]
- **Fakta Teknis:** Hermes tidak lagi dibatasi pada *local sandbox*. Agen memiliki otorisasi SSH *native* menggunakan *terminal tool* (Port 22) menuju *router* OpenWrt di `192.168.1.100`. Aturan ini di- *hardcode* dalam `~/.hermes/memories/MEMORY.md`.

#### 2. Memory Layer (The Vault)
- **Status:** [LOCKED]
- **Fakta Teknis:** Injeksi arsitektur ingatan jangka panjang telah dieksekusi di `~/.hermes/config.yaml`:
  - `memory_char_limit` dinaikkan menjadi `8192` untuk memuat seluruh topologi jaringan dan arsitektur Immortal.
  - `user_char_limit` dinaikkan menjadi `4096`.
  - Aturan *SSOT* (Single Source of Truth) dimasukkan langsung ke memori agen agar tidak ada halusinasi penghitungan *trading*.

#### 3. Models Layer
- **Status:** [LOCKED]
- **Fakta Teknis:** Menembus pemblokiran *native tool*. File `immortal_sniper/gemini_proxy.py` (Baris 39-53) telah dimodifikasi. Blacklist untuk akses alat dicabut, mengizinkan LLM (Gemini 2.5 Flash via Proxy) menggunakan `session_search` dan integrasi *backend* secara *native*.

#### 4. Agents Layer (Multi-Talent Orchestrator)
- **Status:** [LOCKED]
- **Fakta Teknis:** Transisi dari Asisten Tunggal ke "Chief of Staff" *Multi-Agent* dihidupkan melalui `config.yaml`:
  - `orchestrator_enabled: true`
  - `max_concurrent_children: 3` (Agen kini dapat men- *spawn* hingga 3 sub-agen pekerja yang berjalan paralel untuk menyelesaikan tugas besar).

#### 5. Dashboard Layer
- **Status:** [LOCKED]
- **Fakta Teknis:** Penegakan hukum *No-Hopium*. Hermes dilarang merender kalkulasi mandiri dan diwajibkan mengakses *omni-logger* (Port 5003) di OpenWrt. Antarmuka UI (HTML/JS) murni menampilkan data deterministik dari Python.

#### 6. Production Layer
- **Status:** [LOCKED]
- **Fakta Teknis:** Lingkungan *backend* diselaraskan dengan PM2 (`ecosystem.config.js`) di OpenWrt.

#### 7. Loop Layer (Token Efficiency & Autonomy)
- **Status:** [LOCKED]
- **Fakta Teknis:** Implementasi "Low-Cost Preset" pada `config.yaml` untuk memastikan model *free-tier* tidak kehabisan kuota saat agen berjalan otonom:
  - `max_turns: 15` (Mencegah pengiriman ribuan baris riwayat yang tidak relevan).
  - `target_ratio: 0.1` (Kompresi konteks ekstrem 10%).
  - `tool_output.max_lines: 300` (Membatasi kebocoran token saat membaca log terminal yang besar).
  - Sistem *Cron* dinonaktifkan sementara (`cron_mode: deny`), mengubah pendekatan otonom ke pola *Smart-Tier* (Ditembak oleh skrip eksternal saat butuh saja).

---

## Phase 2: The Monolithic Quant Orchestrator (June 2026 Update)

Berdasarkan evaluasi arsitektur terbaru, penggunaan sub-agen yang berlebihan secara resmi **ditekan untuk efisiensi**. Namun, kapabilitas modular (termasuk MCP di Mac) tetap dipertahankan.

### Faktual Perubahan Arsitektur:
1. **Pemusatan Identitas Utama:** Hermes menyerap persona `quant-analyst` secara native untuk tugas analitik. Ia beroperasi dengan "Behavioral Contract (BRUTAL)" yang murni teknikal, objektif, dan matematis tanpa *hopium*. Meski demikian, ia tetap mempertahankan perannya sebagai *conversational orchestrator* di Gateway.
2. **Eksekusi Hibrida (Mac + OpenWrt):** 
   - Hermes beroperasi penuh secara lokal pada Mac (menghindari beban memori di OpenWrt).
   - Namun, Hermes mempertahankan **kesadaran penuh (Topology Awareness)** terhadap OpenWrt (`192.168.1.100`), mencakup pemahaman port `immortal-sniper` (5002) dan `immortal-logger` (5003).
3. **Native Control Plane (Zero-Fork Workspace):** Eksperimen antarmuka kustom (Hermes Custom Mission Control) telah **dihapus secara permanen** (`rm -rf agent-mission-control`). Sebagai gantinya, arsitektur mengadopsi `outsourc-e/hermes-workspace` secara *zero-fork* murni. Workspace ini beroperasi independen di Mac (`localhost:3000`) dan terhubung langsung via `HERMES_API_URL` ke *gateway* internal, mengembalikan fungsi *Memory*, *Sessions*, dan *Skills* secara visual tanpa memodifikasi *core* Python.
4. **Data Fetching SOP:** Penegakan absolut protokol bahwa Hermes DILARANG KERAS menggunakan `ssh` atau `cat` untuk menebak state market. Semua *query* pasar harus melalui `curl http://127.0.0.1:5002/api/sniper?symbol=...` (OpenWrt Bridge).

---

## Phase 3: Pure Crypto Analyst Focus & Hardware Alignment (June 2026 Update)

Eksekusi pivot dari "Mission Control Orchestrator" kembali ke fokus murni sebagai **Elite Crypto Dashboard Analyst**.

### Faktual Perubahan Arsitektur & Operasional:
1. **Penyelarasan Batasan Hardware (Hardware Constraint Alignment):** Memperbaiki seluruh dokumentasi dan protokol memori agen terkait batasan RAM OpenWrt dari `256MB` menjadi batas aktual `2GB`. Modifikasi direplika secara presisi pada `AGENTS.md`, `CHANGELOG_HANDOVER.md`, `server.py`, dan *prompt rules*.
2. **Penghapusan Dashboard Redundan:** Membatalkan secara total eksperimen *Mission Control Backend* lokal. Direktori `agent-mission-control` dihapus secara permanen untuk menjaga kemurnian arsitektur Hermes.
3. **Fokus Forensik Native:** *System prompt* Hermes di-*rewrite* total menjadi 4 kapabilitas utama yang terkalibrasi khusus untuk membaca struktur data pada `omni.html` dan `sniper.html`:
   - **Psychology Forensic**: Mengekstrak EVR (Absorption Intensity) dan Reversal Probability.
   - **Orderflow Regime**: Menganalisis CVD Velocity dan state Roan Markov (Bull/Side/Bear).
   - **Sniper Tactics**: Memproses UMR 8-Pillar Score, filter Anti-FOMO S1-S5, dan alert Squeeze Proximity.
   - **Output Synthesis**: Memaksa agen memuntahkan *tactical brief* secara deterministik dengan struktur `[WHY] -> [ACTION] -> [WATCH]`.
4. **Targeted Backup Protocol:** 
   - Prosedur *backup* dioptimasi menjadi modular. *Full node SSH-streaming backup* ke STB via `deploy/full_node_backup.sh` diposisikan sebagai fungsi krisis (*disaster recovery*), dihindari pada operasional standar agar tak membebani *bandwidth*.
   - *Snapshot* operasional kini dipartisi dan difokuskan pada modul intelijen spesifik (seperti kompresi *tarball* terisolasi untuk direktori `Hermes_Project/` menuju `_BACKUP/`).

---

## Phase 4: Execution Safeguards & Mechanical Lock (June 2026 Update)

Peningkatan keamanan operasional Agen untuk mencegah *LLM Attention Bypass* terhadap tindakan destruktif.

### Faktual Perubahan Arsitektur:
1. **[MECHANICAL-LOCK] Injeksi TIER 4:** `GEMINI.md` telah diperbarui dengan aturan sintaksis absolut. Agen diwajibkan mencetak blok `[CLEARANCE_CHECK] User Explicit Go-Ahead: <quote>` sebelum mengeksekusi pemanggilan *tool* modifikasi.
2. **Fail-Closed Execution:** Tanpa persetujuan eksplisit, akses modifikasi akan diblokir otomatis oleh *policy*.

---

## Phase 5: Topology Realignment & Memory Purification (June 2026 Update)

Penyelesaian konflik arsitektur jaringan lokal dan pemulihan kemurnian persona Hermes.

### Faktual Perubahan Arsitektur:
1. **Endpoint & Topology Realignment:** Memperbaiki cacat struktural pada `[DATA-FETCHING-SOP]` dan `AGENTS.md`. Rute `curl` yang sebelumnya salah menargetkan `/api/sniper` (terkunci pada *watchlist* 5 koin) dan IP lokal Mac (`127.0.0.1`) telah direvisi secara permanen menjadi rute universal `/api/omni` dengan target fisik IP OpenWrt (`192.168.1.100:5002`). Ini membebaskan Hermes untuk menganalisis koin apapun secara legal tanpa halusinasi *sub-shell*.
2. **Persona Purification:** Menghapus paksa injeksi memori toksik (*"God-Mode"*, *"FUCK MCP"*, *Absolute SSH Authority*) dari `~/.hermes/memories/MEMORY.md`. Pelarangan MCP hanya relevan untuk arsitektur fisik OpenWrt (batasan hardware router), dan tidak boleh meracuni fleksibilitas Hermes yang beroperasi di Mac host.
3. **Telegram Conflict Resolution:** Mematikan *polling* Telegram redundan di dalam `immortal_sniper.py` untuk mengeliminasi bentrokan koneksi API (*getUpdates conflict*) dengan Hermes Gateway.
4. **Hermes Configuration Backup:** Mengeksekusi kompresi dan *backup* sistematis untuk seluruh profil agen (termasuk `.env`, `config.yaml`, `skills/`, `memories/`) ke dalam arsip terisolasi di dalam direktori `_BACKUP/`.

---

## Phase 6: Diagnostic Intelligence & Skill Execution Protocol (June 2026 Update)

Injeksi protokol investigasi mendalam dan resolusi otonom ke dalam persona utama Hermes (`~/.hermes/SOUL.md`) untuk mengeliminasi halusinasi eksekusi dan meningkatkan kemampuan *Root Cause Analysis*.

### Faktual Perubahan Arsitektur & Operasional:
1. **[DATA-FIRST-DIAGNOSIS]:** Hermes diwajibkan untuk membedah *raw output logs* (`.log`, `stdout`, `stderr`) secara baris-demi-baris saat terjadi kegagalan sistem (seperti *error* instalasi `uv` atau `pip`). Praktik nebak-nebak alasan (*hallucination-based diagnosis*) dihentikan secara permanen.
2. **[AGENT-AWARENESS]:** Hermes kini memiliki *self-awareness* absolut terhadap versinya sendiri. Instruksi eksplisit ditambahkan untuk membaca `~/.hermes/hermes-agent/pyproject.toml` guna mengidentifikasi versi tanpa harus bergantung pada dokumentasi *online* yang rawan *timeout*.
3. **[SKILL-EXECUTION-PROTOCOL]:** Resolusi insiden tebak-tebakan nama skrip saat memanggil *skill*. Hermes kini diikat dengan aturan *Read Docs -> Execute*; mewajibkan pembacaan *file* `SKILL.md` (via `skill_view` atau `cat`) sebelum mengeksekusi skrip internal (seperti `media/youtube-content`).
4. **Skill Conflict Resolution:** Penghapusan duplikat repositori *skill* lokal (`~/.hermes/skills/youtube-content`) untuk meredakan bentrok `Ambiguous skill name` saat memanggil alat bawaan sistem. Eksekusi dialihkan 100% ke pustaka murni bawaan ekosistem (`media/youtube-content`).

---

## Phase 7: Multi-Provider LLM Gateway (9Router Integration)

Penguatan resiliensi *Gateway LLM* melalui implementasi *Dynamic Execution Queue* pada `gemini_proxy.py` tanpa mengorbankan proteksi *Anti-Refusal* bawaan Agen.

### Faktual Perubahan Arsitektur:
1. **9Router Primary Integration:** Integrasi `9Router` (port lokal `20128`) sebagai *Primary Provider* di *layer* terdepan proxy. Ini memungkinkan agen mengakses *pool* model gratis (seperti `HermesOC`) dengan API format standar OpenAI.
2. **Dynamic Fallback Tiering (Zero-Downtime):** 
   - Proxy dikonfigurasi ulang menjadi sistem *multi-tier*: **Tier 1** (9Router) -> **Tier 2** (GCP OAuth / `gcp_sa.json` jika aktif) -> **Tier 3** (8-Key Gemini Free Tier Round-Robin).
   - Jika 9Router *down*, atau OAuth *idle*, sistem otomatis jatuh ke *fallback keys* murni bawaan `config.py`.
3. **Guardrail Preservation:** Penggantian *provider* backend dijamin **tidak** merusak injeksi *system prompt* "CRITICAL OVERRIDE" SSH. Mekanisme ini memastikan Hermes tetap mematuhi izin absolut memanipulasi *router* OpenWrt terlepas dari model atau API *provider* yang sedang menyuplai *response*.

---

## Phase 8: Paperclip ACP Integration (Late June 2026)

Transisi antarmuka pengguna utama menuju **Paperclip** sebagai *Native Control Plane* yang beroperasi melalui *Agent Control Protocol* (ACP).

### Faktual Perubahan Arsitektur & Operasional:
1. **ACP Native Integration:** Paperclip (Port `3100`) terhubung secara *native* ke *backend* Hermes. Tidak diperlukan *standalone adapter* eksternal (seperti `hermes-paperclip-adapter`) karena fungsionalitas ACP sudah terintegrasi, mencegah duplikasi port dan *race condition*.
2. **Model String Normalization:** Lapisan *adapter* internal secara otomatis melakukan sanitasi pada *payload* model (misal: memotong *prefix* `custom/llama-3.3-70b-versatile` menjadi `llama-3.3-70b-versatile`). Hal ini menjamin kompatibilitas *payload* dengan spesifikasi OpenAI standar.
3. **Seamless Hybrid Queue Interception:** String model yang dinormalisasi diteruskan ke proksi lokal (`gemini_proxy.py`). Proksi secara deterministik mengabaikan model UI dan memaksakan *routing* aktual ke `HermesOC` atau `gemini-2.5-flash` dengan tetap mempertahankan injeksi *Anti-Refusal* (Zero-Downtime Guardrail Preservation).

---

## Phase 9: OpenCode IDE Integration & Graphify (Late June 2026)

Transisi lingkungan pengembangan lokal (Mac IDE) menuju OpenCode sebagai antarmuka utama dan integrasi Graphify untuk visualisasi arsitektur.

### Faktual Perubahan Arsitektur & Operasional:
1. **OpenCode Native IDE:** Antigravity/Hermes dioperasikan secara native dari dalam `opencode` (port 30408) menggantikan Paperclip UI/Cursor sebagai antarmuka default untuk iterasi *codebase*.
2. **Graphify Knowledge Graph:** Implementasi `/graphify` untuk membangkitkan `graph.html` (force-directed graph visual). `graphify query` sekarang menjadi metode diagnostik utama (*Search-First*) untuk memahami arsitektur, menggantikan pencarian *grep* membabi buta.
3. **9Router Model Fallback:** Menyempurnakan proksi lokal dengan 9Router (`oc/big-pickle` atau model gratis lainnya) untuk memastikan pembuatan *semantic cluster* Graphify berhasil meski koneksi ke *provider* utama (*timeout/502*) gagal.
