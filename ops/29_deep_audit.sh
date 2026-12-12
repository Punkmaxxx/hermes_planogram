#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/29_deep_audit.py 2>&1 | tee "$AUDIT_DIR/deep_audit.txt"
echo
echo ">> saved to $AUDIT_DIR/deep_audit.txt — paste it"
