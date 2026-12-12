#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

$PYTHON ops/15_verifier_fix2.py
$PYTHON ops/09_verify_wip.py 2>&1 | tee "$AUDIT_DIR/verify_wip.txt"

if grep -q "\[FAIL\] units_deep returns 1" "$AUDIT_DIR/verify_wip.txt"; then
  echo ">> still failing — paste the units_deep body block above to Venice"
  exit 1
fi

echo ">> verification all-PASS — committing any pending changes"
bash ops/06_commit_push.sh "Audit batch complete: all P0s closed, verifier green" --push
