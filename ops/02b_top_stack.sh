#!/usr/bin/env bash
# A1 (P0): top_stack is one deep. Regex-threaded call sites so WIP drift
# cannot silently strand a call. Replaces the legacy ops/02 scripts.
source "$(dirname "$0")/lib.sh"

$PYTHON ops/02b_top_stack.py

$PYTHON -m pytest tests/test_units.py tests/test_top_stack_units.py tests/test_api.py -q \
  || { echo ">> top_stack tests failed — run: bash ops/07_report.sh" >&2; exit 1; }

bash ops/05_gates.sh && \
  bash ops/06_commit_push.sh "Fix top_stack unit math: one deep by definition, orientation threaded to every units_deep call"
