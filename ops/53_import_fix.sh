#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/53_import_fix.py
$PYTHON -m ruff check . --fix || true
if run_gates "$AUDIT_DIR/gates.txt"; then
  bash ops/06_commit_push.sh "R12: stack_caps import deduped after ruff resort; 50's S3 sort-proof" --push
fi
