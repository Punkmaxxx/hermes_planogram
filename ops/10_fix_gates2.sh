#!/usr/bin/env bash
# Gates repair round 2: remaining E501s, generic dict args, orientation params
# become str (kills the whole Literal-ignore class), mypy self-healing loop.
source "$(dirname "$0")/lib.sh"

$PYTHON ops/10_fix_gates2.py

echo ">> ruff autofix pass"
$PYTHON -m ruff check . --fix || true

echo ">> gates"
if run_gates "$AUDIT_DIR/gates.txt"; then
  bash ops/06_commit_push.sh "Gate repair 2: line wraps, dict type-args, orientation params to str, mypy ignore hygiene"
else
  echo ">> still red — bash ops/07_report.sh and paste"
fi
