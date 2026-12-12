#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
timeout 900 stdbuf -oL -eL $PYTHON ops/40_unfi_shopify.py 2>&1 \
  | tee "$AUDIT_DIR/unfi_shopify.txt"
rc=${PIPESTATUS[0]}
[ "$rc" -eq 124 ] && echo ">> hit the 15-minute cap — partial results stand"
[ "$rc" -ne 0 ] && [ "$rc" -ne 124 ] && echo ">> exited $rc"
echo ">> saved to $AUDIT_DIR/unfi_shopify.txt"
