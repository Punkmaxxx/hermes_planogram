#!/usr/bin/env bash
# Repair batch: dedupe WIP leftovers, fix src lint/mypy debt, scope lint for
# tests/tools/ops, then re-run the gates. Commits at the end.
source "$(dirname "$0")/lib.sh"

$PYTHON ops/08_fix_gates.py

echo ">> ruff safe autofix pass"
$PYTHON -m ruff check . --fix || true

echo ">> gates after repair"
if run_gates "$AUDIT_DIR/gates.txt"; then
  bash ops/06_commit_push.sh "Repair batch: dedupe WIP duplicates, clear lint/mypy debt, gates green"
else
  echo ">> gates still red — run: bash ops/07_report.sh and paste, plus: bash ops/09_verify_wip.sh"
fi
