#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/52_fixups.py
echo ">> ruff autofix"
$PYTHON -m ruff check . --fix || true
if run_gates "$AUDIT_DIR/gates.txt"; then
  bash ops/06_commit_push.sh \
    "R11: dedupe tripled stack-cap patches, harden ops/50 idempotency, lint sweep" \
    --push
fi
