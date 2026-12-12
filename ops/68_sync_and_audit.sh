#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/68_sync_fix.py
echo "== sync: land the three restored rows =="
$PYTHON tools/sync_catalogue.py --go
echo
echo "== FD audit v2 =="
$PYTHON ops/69_fd_audit2.py 2>&1 | tee "$AUDIT_DIR/fd_audit2.txt"
echo ">> paste the full audit output"
