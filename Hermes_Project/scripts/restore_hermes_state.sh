#!/bin/bash
set -e

if [ -z "$1" ]; then
    echo "Usage: ./restore_hermes_state.sh <path_to_backup_directory>"
    exit 1
fi

BACKUP_DIR="$1"

if [ ! -d "$BACKUP_DIR" ]; then
    echo "Error: Directory $BACKUP_DIR does not exist."
    exit 1
fi

echo "Restoring Hermes configs from $BACKUP_DIR..."

if [ -f "$BACKUP_DIR/backend_config.tar.gz" ]; then
    echo "Restoring backend configs to ~/.hermes..."
    tar -xzvf "$BACKUP_DIR/backend_config.tar.gz" -C "$HOME"
fi

if [ -f "$BACKUP_DIR/frontend_config.tar.gz" ]; then
    echo "Restoring frontend config to ~/hermes-workspace/.env..."
    tar -xzvf "$BACKUP_DIR/frontend_config.tar.gz" -C "$HOME/hermes-workspace"
fi

echo "Restore completed successfully."
echo "Please run 'hermes gateway restart' and restart 'pnpm dev' to apply the restored state."
