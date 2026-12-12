#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/58_fd_sprites.py 2>&1 | tee "$AUDIT_DIR/fd_sprites.txt"
echo ">> saved to $AUDIT_DIR/fd_sprites.txt — paste it, plus: head -1 data/sprites/sources.csv"
