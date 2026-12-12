#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/83_batch_b.py
$PYTHON -m pytest tests/test_measurements.py tests/test_api.py -q \
  || { echo ">> batch B tests failed — bash ops/07_report.sh" >&2; exit 1; }
if run_gates "$AUDIT_DIR/gates.txt"; then
  bash ops/06_commit_push.sh \
    "Batch B: measurements API — PATCH promotes to verified=1 with measured_at, pending-measurements queue" \
    --push
fi
