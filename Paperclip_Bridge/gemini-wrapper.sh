#!/bin/bash
# Paperclip thinks it's calling Claude Code.
# It's not. It's calling 9router.

# Ignore ALL Claude-specific args ($@). Read prompt from stdin.
PROMPT=$(cat)

# API Key loaded from environment
if [ -z "$ROUTER_API_KEY" ]; then
  echo "[9router-wrapper] ERROR: ROUTER_API_KEY not set in environment" >&2
  exit 1
fi

# Forward to 9router with native flags
exec 9router --prompt "$PROMPT" --yolo --output-format stream-json
