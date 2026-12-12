#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
# 15-minute hard cap; line-buffered so progress streams to screen AND file.
timeout 900 stdbuf -oL -eL $PYTHON ops/39_unfi_lookup.py 2>&1 | tee "$AUDIT_DIR/unfi_lookup.txt"
rc=${PIPESTATUS[0]}
if [ "$rc" -eq 124 ]; then
  echo ">> scan hit the 15-minute cap — partial results are in the file above; that's fine"
elif [ "$rc" -ne 0 ]; then
  echo ">> exited $rc — see output above"
fi
echo ">> saved to $AUDIT_DIR/unfi_lookup.txt"
