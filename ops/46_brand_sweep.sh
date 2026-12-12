#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/46_brand_sweep.py > "$AUDIT_DIR/brand_sweep.txt" 2>&1 || {
  echo ">> exited $? — output was:"; cat "$AUDIT_DIR/brand_sweep.txt"; exit 1; }
head -60 "$AUDIT_DIR/brand_sweep.txt"
echo "..."
echo ">> full report: $AUDIT_DIR/brand_sweep.txt — paste sections 1, 2, and 4"
echo ">> (section 3 is long; I only need it if you want me to eyeball specific brands)"
