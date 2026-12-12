#!/usr/bin/env bash
# Supersedes ops/02b: A1 with drift-tolerant anchors, two-line threading,
# mypy self-heal, ops header fixes. Runs gates and commits on success.
source "$(dirname "$0")/lib.sh"

$PYTHON ops/12_top_stack_retry.py

$PYTHON -m pytest tests/test_units.py tests/test_top_stack_units.py tests/test_api.py -q \
  || { echo ">> top_stack tests failed — bash ops/07_report.sh" >&2; exit 1; }

bash ops/05_gates.sh && \
  bash ops/06_commit_push.sh "Fix top_stack unit math: one deep by definition, orientation threaded to every units_deep call" --push
