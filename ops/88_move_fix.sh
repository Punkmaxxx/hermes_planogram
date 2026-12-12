#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/88_move_fix.py
$PYTHON -m pytest tests/test_swap_space.py tests/test_move_locked.py tests/test_placement_locked.py -q \
  || { echo ">> tests failed — bash ops/07_report.sh" >&2; exit 1; }
if run_gates "$AUDIT_DIR/gates.txt"; then
  bash ops/06_commit_push.sh \
    "D2: move preserves gaps — all items keep their x_mm, cascade shift only on overlap" \
    --push
fi
