#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

$PYTHON ops/14_verifier_fix.py
$PYTHON ops/09_verify_wip.py 2>&1 | tee "$AUDIT_DIR/verify_wip.txt"

if grep -q "\[FAIL\] units_deep returns 1" "$AUDIT_DIR/verify_wip.txt"; then
  echo ">> units_deep body is genuinely incomplete — completing it via 13"
  $PYTHON ops/13_top_stack_final.py
  $PYTHON -m pytest tests/test_units.py tests/test_top_stack_units.py tests/test_api.py -q \
    || { echo ">> tests failed — bash ops/07_report.sh" >&2; exit 1; }
  bash ops/05_gates.sh && \
    bash ops/06_commit_push.sh "top_stack: complete canonical units_deep" --push
  $PYTHON ops/09_verify_wip.py 2>&1 | tee "$AUDIT_DIR/verify_wip.txt"
fi

echo ">> paste the verify output above"
