#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

$PYTHON -m ruff check . --fix || true
head -1 tests/test_measurements.py | grep -q "# ruff: noqa" || \
  sed -i '1i # ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702' tests/test_measurements.py

if run_gates "$AUDIT_DIR/gates.txt"; then
  bash ops/06_commit_push.sh \
    "Batch B close: import order, test-file noqa header — measurements API live" \
    --push
fi
