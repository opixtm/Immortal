#!/bin/bash
# ═══════════════════════════════════════════════════════════
#  DNA SYNC — Lightweight Deployment Protocol
#  Hanya mengirim dna_baseline_metrics.json ke server
#  dan merestart Omni Engine untuk clear memory cache.
# ═══════════════════════════════════════════════════════════

SERVER="192.168.1.100"
USER="root"
REMOTE_DIR="/mnt/mmcblk2p4/immortal-sniper"
LOCAL_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "═══════════════════════════════════════════════════"
echo "  🧬 DNA SYNC: Update Quant Lab Baseline Metrics"
echo "═══════════════════════════════════════════════════"

if [ ! -f "$LOCAL_DIR/data/dna_baseline_metrics.json" ]; then
    echo "❌ [ERROR] File dna_baseline_metrics.json tidak ditemukan di lokal!"
    echo "   Jalankan quant_lab/app.py dan lakukan harvest terlebih dahulu."
    exit 1
fi

echo "📤 [1/2] Mengirim baseline metrics ke OpenWrt..."
ssh "$USER@$SERVER" "mkdir -p $REMOTE_DIR/data"
scp "$LOCAL_DIR/data/dna_baseline_metrics.json" "$USER@$SERVER:$REMOTE_DIR/data/"
scp "$LOCAL_DIR"/data/golden_patterns*.json "$USER@$SERVER:$REMOTE_DIR/data/" 2>/dev/null || true
scp "$LOCAL_DIR/data/cross_coin_forensics.json" "$USER@$SERVER:$REMOTE_DIR/data/" 2>/dev/null || true

if [ $? -ne 0 ]; then
    echo "❌ [ERROR] Gagal mengirim file ke server."
    exit 1
fi
echo "    ✅ Transfer JSON selesai."

echo "🔄 [2/2] Me-restart service immortal-sniper untuk flush cache..."
ssh "$USER@$SERVER" "pm2 restart immortal-sniper 2>/dev/null || echo 'PM2 gagal merestart. Pastikan service sudah running.'"

echo "═══════════════════════════════════════════════════"
echo "  ✅ DNA SYNC SUKSES!"
echo "═══════════════════════════════════════════════════"
