#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/27_off_lookup.py > "$AUDIT_DIR/off_lookup.txt" 2>&1 || {
  echo ">> lookup exited $? — output was:"
  cat "$AUDIT_DIR/off_lookup.txt"
  exit 1
}
cat "$AUDIT_DIR/off_lookup.txt"
echo
echo ">> saved to $AUDIT_DIR/off_lookup.txt"
