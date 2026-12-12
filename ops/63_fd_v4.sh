#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
if [ "${GO:-0}" = "1" ]; then
  $PYTHON ops/63_fd_v4.py --go 2>&1 | tee "$AUDIT_DIR/fd_v4.txt"
else
  $PYTHON ops/63_fd_v4.py 2>&1 | tee "$AUDIT_DIR/fd_v4.txt"
fi
echo ">> paste the output"
