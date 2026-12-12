#!/usr/bin/env bash
# Full quality gates; log to .audit/gates.txt.
source "$(dirname "$0")/lib.sh"
run_gates "$AUDIT_DIR/gates.txt" || exit 1
echo ">> all gates green"
