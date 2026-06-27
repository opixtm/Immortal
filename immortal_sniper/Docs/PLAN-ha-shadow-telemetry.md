# PLAN: Heikin Ashi Shadow Telemetry (Option B)

## Goal
Mengimplementasikan kalkulasi Heikin Ashi (HA) dan velositas derivatifnya (*HA Body Spread*) secara terisolasi di backend, lalu memvisualisasikannya sebagai *progress bar/badge* di frontend UI tanpa menyentuh *core decision engine* (SSOT-ENFORCEMENT).

## Tasks

- [ ] **Task 1: Identifikasi Data Pipeline di Backend** 
  - Cari lokasi pengambilan data *candle* (15m atau 1H) di `immortal_sniper/engine/omni_engine.py` (atau file *engine* yang relevan).
  - Verify: Pastikan ada titik injeksi yang aman sebelum data dikirim via WebSocket, di luar blok kalkulasi *Ehlers* atau *Tri-Factor*.

- [ ] **Task 2: Buat Helper Kalkulasi HA (Math Logic)**
  - Implementasikan fungsi murni Python untuk menghitung deret HA rekursif (`HA_Open` dan `HA_Close`) berdasarkan *raw candles* terakhir.
  - Kalkulasi `HA_Spread = HA_Close - HA_Open` dan normalisasi menjadi persentase velositas.
  - Verify: Fungsi dieksekusi secara lokal dan mengembalikan `dict` berisi `{ "trend": "BULL"/"BEAR", "velocity": float }`.

- [ ] **Task 3: Injeksi Payload Shadow Telemetry (SSOT Compliance)**
  - Masukkan *return value* kalkulasi HA ke dalam `result` *dictionary* utama milik *engine* dengan key `_shadow_ha`.
  - Pastikan blok kode ini dibungkus dalam `try-except` agar jika terjadi error, tidak menghentikan *main loop* sistem HFT.
  - Verify: Cek log JSON atau jalankan *debugger* untuk memastikan `_shadow_ha` terkirim di payload WebSocket.

- [ ] **Task 4: Integrasi Frontend State Management**
  - Update `immortal_sniper/static/omni-state.js` dan/atau `omni-ws.js` agar state management bisa mengenali objek `_shadow_ha` dari incoming payload.
  - Verify: `console.log(state._shadow_ha)` di browser menampilkan data yang valid tanpa *undefined error*.

- [ ] **Task 5: Render Visual Aid (DOM Update)**
  - Modifikasi `immortal_sniper/static/omni-render.js` untuk membuat elemen *Progress Bar* atau *Velocity Badge* berdasar persentase velositas HA.
  - Terapkan CSS dinamis (hijau memanjang jika trend menguat, menyusut jika divergen).
  - Verify: UI merender bar secara *real-time* sejalan dengan pergerakan harga, tanpa menggeser elemen *Macro/Ehlers* lain.

## Done When
- [ ] Data JSON backend memiliki properti `_shadow_ha`.
- [ ] UI frontend menampilkan *progress bar* velositas HA yang merespons perubahan data secara mulus tanpa *frame drop*.
- [ ] Tidak ada log error terkait memori atau *latency* di OpenWrt node (Performa *engine* stabil).
- [ ] Omnipotence dan VETO *gate* sama sekali tidak membaca atau terpengaruh oleh `_shadow_ha`.
