#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/34_off_facets.py > "$AUDIT_DIR/off_facets.txt" 2>&1 || {
  echo ">> exited $? — output was:"; cat "$AUDIT_DIR/off_facets.txt"; exit 1; }
cat "$AUDIT_DIR/off_facets.txt"
echo ">> saved to $AUDIT_DIR/off_facets.txt"
