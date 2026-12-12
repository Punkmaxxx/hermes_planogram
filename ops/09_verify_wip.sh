#!/usr/bin/env bash
# Read-only verification of the branch WIP. Paste the full output back to Venice.
source "$(dirname "$0")/lib.sh"
$PYTHON ops/09_verify_wip.py 2>&1 | tee "$AUDIT_DIR/verify_wip.txt"
echo ">> verify output saved to $AUDIT_DIR/verify_wip.txt — paste it in the chat"
