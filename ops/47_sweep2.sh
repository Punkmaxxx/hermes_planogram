#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/47_sweep2.py 2>&1 | tee "$AUDIT_DIR/brand_sweep2.txt"
echo ">> paste the full output"
