#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/20_catalogue_audit.py 2>&1 | tee "$AUDIT_DIR/catalogue_audit.txt"
echo
echo ">> full report saved to $AUDIT_DIR/catalogue_audit.txt — paste it in the chat"
