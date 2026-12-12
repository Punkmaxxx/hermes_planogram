#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/87_drag_space.py
$PYTHON -m pytest tests/test_swap_space.py tests/test_move_locked.py tests/test_placement_locked.py -q \
  || { echo ">> drag/space tests failed — bash ops/07_report.sh" >&2; exit 1; }
if run_gates "$AUDIT_DIR/gates.txt"; then
  bash ops/06_commit_push.sh \
    "Drag rework: swap-on-drop, gap-preserving moves, drop highlighting; auto-space endpoint + toolbar button" \
    --push
fi
