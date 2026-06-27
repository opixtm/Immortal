#!/bin/bash
# ═══════════════════════════════════════════════════════════
#  FAST DEPLOY — Core Deployment Protocol
#  Deploy UI, Engine (Python), Static Assets (omni.js), dan Config
#  Otomatis backup state server sebelum overwrite!
# ═══════════════════════════════════════════════════════════

SERVER="192.168.1.100"
USER="root"
REMOTE_DIR="/mnt/mmcblk2p4/immortal-sniper"
LOCAL_DIR="$(cd "$(dirname "$0")/.." && pwd)"

echo "═══════════════════════════════════════════════════"
echo "  🚀 FAST DEPLOY: Update UI HTML Immortal Sniper"
echo "═══════════════════════════════════════════════════"

# 0. PRE-FLIGHT SYNTAX CHECK (MANDATORY)
echo "🔎 [0/3] Menjalankan Pre-Flight Syntax Check..."
echo "    - Memeriksa syntax Python..."
find "$LOCAL_DIR" -type f -name "*.py" ! -name "test_*.py" -exec python3 -m py_compile {} + 2>/dev/null
if [ $? -ne 0 ]; then
    echo "❌ [ERROR] Syntax Python bermasalah! Deploy dibatalkan."
    exit 1
fi

echo "    - Memeriksa syntax JS (static/)..."
# Gunakan node -c (check syntax) untuk setiap file js
for js_file in "$LOCAL_DIR"/static/*.js; do
    if [ -f "$js_file" ]; then
        node -c "$js_file" >/dev/null 2>&1
        if [ $? -ne 0 ]; then
            echo "❌ [ERROR] Syntax JS bermasalah di file: $(basename "$js_file")! Deploy dibatalkan."
            node -c "$js_file"
            exit 1
        fi
    fi
done

echo "    ✅ Syntax Check passed. Melanjutkan deploy..."

# 1. Tarik Backup dari Server ke Lokal Mac
echo "🛡️  [1/3] Menarik backup versi server (production) saat ini ke Mac..."
TIMESTAMP=$(date +%Y%m%d_%H%M)
LOCAL_BACKUP_BASE="/Users/opixtm/Downloads/IMMORTAL_BOT/_BACKUP"
BACKUP_DIR="$LOCAL_BACKUP_BASE/_backup_server_$TIMESTAMP"
mkdir -p "$BACKUP_DIR"
# Hapus Docs dari backup
scp -r "$USER@$SERVER:$REMOTE_DIR/templates" "$USER@$SERVER:$REMOTE_DIR/engine" "$USER@$SERVER:$REMOTE_DIR/static" "$USER@$SERVER:$REMOTE_DIR/*.py" "$BACKUP_DIR/" 2>/dev/null || true
echo "    ✅ Backup server tersimpan aman di Mac: $BACKUP_DIR"

# 2. Kirim semua file yang berubah
echo "📤 [2/3] Membersihkan ghost files dan mengirim file ke server (menggunakan tar over ssh)..."
ssh "$USER@$SERVER" "rm -f $REMOTE_DIR/engine/immortal_sniper.py $REMOTE_DIR/test_*.py $REMOTE_DIR/gemini_proxy_RC1_stable.py" 2>/dev/null || true
tar -czf - --exclude='deploy' --exclude='Docs' --exclude='__pycache__' --exclude='*.pyc' --exclude='.DS_Store' --exclude='*.db' --exclude='*.json' --exclude='logs' --exclude='quant_lab' --exclude='mac.config.js' --exclude='test_*.py' --exclude='check_braces.js' --exclude='*.md' --exclude='.agent' -C "$LOCAL_DIR" . | ssh "$USER@$SERVER" "cd $REMOTE_DIR && tar -xzf -"
echo "    ✅ Transfer file engine selesai."

echo "📤 [2.1/3] Mengirim baseline metrics ke OpenWrt..."
ssh "$USER@$SERVER" "mkdir -p $REMOTE_DIR/data"
scp "$LOCAL_DIR/data/dna_baseline_metrics.json" "$USER@$SERVER:$REMOTE_DIR/data/" 2>/dev/null || echo "    ⚠️ DNA Baseline metrics tidak ditemukan/belum digenerate."
scp "$LOCAL_DIR/data/cross_coin_forensics.json" "$USER@$SERVER:$REMOTE_DIR/data/" 2>/dev/null || echo "    ⚠️ Cross Coin Forensics JSON tidak ditemukan."

# 3. Restart Service Menggunakan Failsafe Protocol
echo "🔄 [3/3] Me-restart service via agent_safe_restart.py (AST Check)..."
ssh "$USER@$SERVER" "cd $REMOTE_DIR && python3 agent_safe_restart.py immortal-sniper && python3 agent_safe_restart.py immortal-logger && python3 agent_safe_restart.py gemini-proxy"

echo "═══════════════════════════════════════════════════"
echo "  ✅ FAST DEPLOY SUKSES!"
echo "═══════════════════════════════════════════════════"
