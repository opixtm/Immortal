#!/bin/bash
# ═══════════════════════════════════════════════════════════
#  FULL NODE SSH-STREAMING BACKUP
#  Menarik seluruh konfigurasi STB ke Mac tanpa menyita storage STB.
# ═══════════════════════════════════════════════════════════

SERVER="192.168.1.100"
USER="root"
BACKUP_BASE="/Users/opixtm/Downloads/IMMORTAL_BOT/_BACKUP_FULL"

TIMESTAMP=$(date +%Y%m%d_%H%M)
BACKUP_FILE="$BACKUP_BASE/stb_full_backup_$TIMESTAMP.tar.gz"

echo "═══════════════════════════════════════════════════"
echo "  🚀 FULL NODE BACKUP: Immortal Sniper STB"
echo "═══════════════════════════════════════════════════"
echo "🛡️  Mulai proses penarikan dari $SERVER..."
echo "📦 Menyedot data via SSH Streaming (Zero STB Storage Impact)..."

mkdir -p "$BACKUP_BASE"

# SSH into STB, tar the targets, gzip on STB, pipe to local file on Mac
# Mengambil /mnt/mmcblk2p4 (semua bot) dan /etc/config (konfigurasi router)
ssh "$USER@$SERVER" "tar -czf - /mnt/mmcblk2p4 /etc/config 2>/dev/null" > "$BACKUP_FILE"

if [ $? -eq 0 ]; then
    echo "    ✅ Backup sukses!"
    echo "    💾 Tersimpan aman di Mac: $BACKUP_FILE"
    echo "    ⚠️ Manteb protocol (trading-bot) ikut terbackup tapi biarkan tidur panjang."
else
    echo "    ❌ GAGAL melakukan backup! Pastikan STB hidup dan bisa diakses SSH."
    rm -f "$BACKUP_FILE"
fi
echo "═══════════════════════════════════════════════════"
