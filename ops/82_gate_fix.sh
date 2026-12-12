#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/82_gate_fix.py
$PYTHON -m ruff check . --fix || true
if run_gates "$AUDIT_DIR/gates.txt"; then
  $PYTHON -m pytest tests/test_placement_locked.py tests/test_move_locked.py -q
  bash ops/06_commit_push.sh \
    "Batch A fixups: dedupe double-inserted PlacementLocked, noqa sweep, junk-file cleanup" \
    --push
fi
