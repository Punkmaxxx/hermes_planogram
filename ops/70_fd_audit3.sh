#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/70_fd_audit3.py 2>&1 | tee "$AUDIT_DIR/fd_audit3.txt"
echo ">> paste the output"
