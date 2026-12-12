#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
if [ "${GO:-0}" = "1" ]; then
  $PYTHON ops/62_fd_v3.py --go 2>&1 | tee "$AUDIT_DIR/fd_v3.txt"
else
  $PYTHON ops/62_fd_v3.py 2>&1 | tee "$AUDIT_DIR/fd_v3.txt"
fi
echo ">> paste the output"
