#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
timeout 900 stdbuf -oL -eL $PYTHON ops/42_name_search.py 2>&1 \
  | tee "$AUDIT_DIR/name_search.txt"
[ "${PIPESTATUS[0]}" -eq 124 ] && echo ">> cap hit — partial results stand"
echo ">> saved to $AUDIT_DIR/name_search.txt"
