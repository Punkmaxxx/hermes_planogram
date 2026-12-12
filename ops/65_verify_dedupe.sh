#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/65_verify_dedupe.py 2>&1 | tee "$AUDIT_DIR/verify_dedupe.txt"
echo ">> saved to $AUDIT_DIR/verify_dedupe.txt — paste it"
