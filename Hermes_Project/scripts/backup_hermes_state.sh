#!/bin/bash
set -e

BACKUP_DIR="/Users/opixtm/Downloads/IMMORTAL_BOT/_BACKUP/hermes_state_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

echo "Backing up Hermes configs..."

# Backup python backend configs (excluding the heavy python env and git repo)
if [ -d "$HOME/.hermes" ]; then
    tar -czvf "$BACKUP_DIR/backend_config.tar.gz" \
        -C "$HOME" \
        --exclude=".hermes/hermes-agent" \
        --exclude=".hermes/logs" \
        .hermes
else
    echo "No ~/.hermes found."
fi

# Backup frontend workspace configs
if [ -d "$HOME/hermes-workspace" ]; then
    tar -czvf "$BACKUP_DIR/frontend_config.tar.gz" \
        -C "$HOME/hermes-workspace" \
        .env
else
    echo "No workspace .env found."
fi

echo "Backup completed successfully at $BACKUP_DIR"
