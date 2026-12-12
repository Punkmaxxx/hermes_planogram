#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/37_source_url_lookup.py > "$AUDIT_DIR/source_url_lookup.txt" 2>&1 || {
  echo ">> exited $? — output was:"; cat "$AUDIT_DIR/source_url_lookup.txt"; exit 1; }
cat "$AUDIT_DIR/source_url_lookup.txt"
echo ">> saved to $AUDIT_DIR/source_url_lookup.txt"
