#!/usr/bin/env bash
# A3/A5/A8: proposals consumed on apply, approval invalidated by edits,
# apply re-checks the stack band. Behavior changes, deliberately scripted.
source "$(dirname "$0")/lib.sh"
guard_clean

$PYTHON ops/03_fix_lifecycle.py

$PYTHON -m pytest tests/test_lifecycle_api.py -q \
  || { echo ">> lifecycle tests failed — run: bash ops/07_report.sh" >&2; exit 1; }

commit "Lifecycle: consume proposals on apply, invalidate approval on edits, re-check band on apply (+ API tests)"
