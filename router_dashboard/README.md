# 🛡️ IMMORTAL CONTROL SUITE — Router C2 & Diagnostics

Ultimate premium glassmorphic control center designed exclusively for your **Huawei EchoLife EG8041V5** main router ONT at `192.168.1.1`.

---

## 🚀 Fitur Utama
1. **Automated SSH Bridge (`Eproot@192.168.1.1`):** Menghubungkan dashboard browser secara interaktif ke CLI `WAP>` di Port 22 secara aman.
2. **Scraper Backup & Restore Otomatis:** Mengotomasikan otentikasi login `Epadmin`/`adminEp` pada Web GUI untuk mengunduh master file `.bin` konfigurasi secara aman ke direktori local Mac Anda (`_BACKUP/router_backups/`).
3. **Hardware Telemetry Meter:** Sinkronisasi real-time metrik alokasi RAM, kapasitas conntrack, dan data packet retransmission Wi-Fi.
4. **Retro Interactive WAP Console:** Terminal emulator langsung untuk mengeksekusi command tingkat lanjut tanpa membuka terminal manual.
5. **Quick-Action Optimizations:** Satu klik untuk Flush DNS Cache, Audit Jitter Wi-Fi, dan penyimpanan setelan aktif (`save data`).

---

## 🏃 Cara Menjalankan

Layanan ini berjalan di port lokal **`5055`** pada iMac Anda untuk keamanan sandbox penuh:

1. **Jalankan Daemon Backend Lokal:**
   Buka terminal baru di Mac Anda, navigasikan ke direktori ini, dan eksekusi:
   ```bash
   python3 /Users/opixtm/Downloads/IMMORTAL_BOT/router_dashboard/app.py
   ```

2. **Akses Dashboard Interaktif:**
   Buka browser (Safari / Chrome) dan akses URL berikut:
   ```text
   http://127.0.0.1:5055
   ```

---

## 🔒 Prosedur Backup & Recovery (Safety Vault)

### 📥 Melakukan Full Backup:
1. Klik tombol **`Create System Backup (.bin)`** di panel kanan atas.
2. Daemon akan mensimulasikan login Web GUI `Epadmin` ke ONT, mendownload file biner konfigurasi utuh (`hw_ctree.xml` / `config.bin`), dan menyimpannya di:
   `/Users/opixtm/Downloads/IMMORTAL_BOT/_BACKUP/router_backups/` dengan nama timestamp unik.
3. Daftar backup akan langsung ter-render interaktif di dashboard.

### 🔄 Melakukan Emergency Restore:
1. Jika terjadi kesalahan konfigurasi atau jaringan tidak stabil, cari file backup Anda pada daftar **Secure Config Vault** di dashboard.
2. Klik tombol **`Restore`** di samping nama file backup tersebut.
3. Konfigurasi utuh akan diunggah kembali ke router, diikuti dengan command **reboot** otomatis. Sinyal jaringan Anda akan kembali normal dan terkonfigurasi utuh dalam waktu **1-2 menit** tanpa perlu memanggil teknisi Biznet.
