#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
if [ "${GO:-0}" = "1" ]; then
  $PYTHON ops/50_stack_rules.py --fix
else
  $PYTHON ops/50_stack_rules.py
fi
$PYTHON -m pytest tests/test_stack_caps.py tests/test_autofill.py tests/test_api.py -q \
  || { echo ">> stack tests failed — bash ops/07_report.sh" >&2; exit 1; }
bash ops/05_gates.sh && \
  bash ops/06_commit_push.sh \
  "Stackability as data: stack_max per format, enforced in autofill and place/patch" \
  --push
