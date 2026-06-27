#!/bin/bash
# 🚨 EMERGENCY KILL SWITCH - RAM/CPU SAVIOR
# Berhenti mematikan service pendukung untuk menyelamatkan OMNI ENGINE

echo "🛑 Stopping support services to free up resources..."

# Menggunakan nama service agar aman jika ID berubah
pm2 stop long-scaler
pm2 stop eagle-scanner
pm2 stop price-service
pm2 stop alligator

echo "✅ Done. STB now focusing on OMNI ENGINE."
pm2 status
