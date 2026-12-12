#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
if [ "${GO:-0}" = "1" ]; then
  $PYTHON ops/59_fd_fix.py --go 2>&1 | tee "$AUDIT_DIR/fd_fix.txt"
else
  $PYTHON ops/59_fd_fix.py 2>&1 | tee "$AUDIT_DIR/fd_fix.txt"
fi
echo ">> paste the output — especially the proposed-UPC-corrections table"
