#!/usr/bin/env bash
# A1 final attempt: whole-function replacement, no body-text guessing.
source "$(dirname "$0")/lib.sh"

$PYTHON ops/13_top_stack_final.py

$PYTHON -m pytest tests/test_units.py tests/test_top_stack_units.py tests/test_api.py -q \
  || { echo ">> top_stack tests failed — bash ops/07_report.sh" >&2; exit 1; }

bash ops/05_gates.sh && \
  bash ops/06_commit_push.sh "Fix top_stack unit math: one deep by definition, orientation threaded to every units_deep call" --push
