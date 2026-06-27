# PLAN: Omni UI SSOT & Scalping Refactor

## 🔴 CORE OBJECTIVE
Menyelaraskan antarmuka `omni.html` dengan prinsip **Single Source of Truth (SSOT)** dan metrik **Precision Scalping**. Menghilangkan bias kognitif di header dan merombak visual Tactical Targets agar se-dominan `sniper.html` tanpa mengorbankan kepadatan data (density).

## 1. HEADER DIRECTIONAL BIAS (SSOT ALIGNMENT)

### ❌ BEFORE (Current State)
- **Komponen:** `<div id="mode-badge">`
- **Lokasi:** Sticky Header
- **Masalah:** Menggunakan logika biner 1D (`LONG` / `SHORT`) berdasarkan EMA 15m. Sering kontradiksi dengan MTF Bias Matrix di panel bawah, menyebabkan *analysis paralysis*.

### ✅ AFTER (Target State)
- **Komponen:** MTF Confluence Badge dipromosikan menjadi jangkar utama.
- **Lokasi:** Sticky Header
- **Perubahan:**
  1. Hapus `#mode-badge` murni dari header.
  2. Pindahkan desain/logika `#mtf-confluence-badge` (`🚀 BULL ALIGNED`, `⚖️ MIXED CHOP`, `🔻 BEAR ALIGNED`) ke posisi eks `#mode-badge` di header.
  3. Header tidak lagi menebak arah statis, melainkan menampilkan konfluensi 3-layer (Trend, Momentum, Regime) murni dari perhitungan SSOT backend yang diproses di `omni-render.js`.

## 2. TACTICAL TARGETS (DUAL-PILLAR COMPACT GRID)

### ❌ BEFORE (Current State)
- **Komponen:** `<div id="entry-setup-top">` -> `div.tactical-box`
- **Tampilan:** Menggunakan desain baris vertikal sederhana (`border-left` tipis dengan warna).
- **Masalah:** Terlalu tipis dan kurang memberikan *punch* visual di lingkungan volatilitas tinggi. Mata *scalper* susah menangkap target dalam sekilas.

### ✅ AFTER (Target State)
- **Visual Style:** Mengadopsi visual CSS dari `sniper.html` (mirip kelas `.entry-zone` dan `.exit-target`), menggunakan *background glass* solid dan tipografi tegas.
- **Layout Model:** **Dual-Pillar Compact Grid** (2 Kolom).
  - **Kiri Atas (Amber Solid):** ENTRY ZONE (`#tac-entry`). Disertai estimasi metrik jarak persentase dari harga saat ini.
  - **Kanan Atas (Green Solid):** EXIT TARGET (`#tac-tp`). Ditampilkan dengan badge konfluensi pendukung (misal: FUSION).
  - **Kiri Bawah (Red Solid):** STOP LOSS (`#tac-sl`). Bar `SL Proximity Meter` (fitur unik Omni) disematkan utuh di dalam blok ini.
  - **Kanan Bawah (Blue Solid):** STRUCTURAL DEFENSE (`#sh-price` & `#ds-price`). 
- **Aturan Kuantitatif:** Menggunakan **100% Raw Data SSOT** dari `omni_engine.py`. DILARANG memalsukan atau mengekstrapolasi target fiktif (Tidak ada T1/T2/T3). Tetap berpegang teguh pada prinsip presisi 1-Target.

## 📋 VERIFICATION CHECKLIST

- [ ] **PHASE 1: CSS Preparation**
  - [ ] Ekstrak/Adaptasi komponen CSS `.entry-zone` dan elemen estetik S/R dari `sniper.html`.
  - [ ] Inject kelas-kelas tersebut ke dalam `static/omni.css` dengan penamaan yang menghindari konflik.

- [ ] **PHASE 2: HTML Restructuring (`omni.html`)**
  - [ ] Hapus elemen `<div id="mode-badge">` dari area `#omni-top-sticky`.
  - [ ] Tambahkan elemen *placeholder* baru `<div id="header-mtf-confluence-badge">` di area header.
  - [ ] Rombak struktur grid pada area `<div id="entry-setup-top">` menjadi format blok tebal (Dual-Pillar / Masonry-ready) menggunakan CSS baru. Tambahkan elemen *span* kecil untuk jarak `%`.

- [ ] **PHASE 3: JS Wiring (`static/omni-render.js`)**
  - [ ] Modifikasi logika *renderMtfBias* (atau fungsi terkait) agar hasil akhirnya ikut merender ke DOM `#header-mtf-confluence-badge`.
  - [ ] Modifikasi *renderTacticalSignals()* untuk secara dinamis menghitung jarak persentase `((Target/Entry - Harga_Berjalan) / Harga_Berjalan) * 100` dan menampilkannya di dalam blok UI Tactical Targets yang baru.
  - [ ] Pastikan animasi/warna blok merespons dengan benar sesuai kondisi (Contoh: `conflict_score`).

- [ ] **PHASE 4: Visual QA**
  - [ ] Uji responsivitas (*mobile/desktop*).
  - [ ] Pastikan blok SL merender *Proximity Meter* tanpa bentrok CSS.
  - [ ] Verifikasi tidak ada "*Hopium Data*" yang ter-generate secara tidak sengaja.
