#!/usr/bin/env bash
# A1 (P0): top_stack must be one-deep; today it is counted as a full depth row
# AND multiplied by stack again. Behavior change, deliberately scripted.
source "$(dirname "$0")/lib.sh"
guard_clean

$PYTHON ops/02_fix_top_stack.py

$PYTHON -m pytest tests/test_top_stack_units.py -q \
  || { echo ">> top_stack tests failed — run: bash ops/07_report.sh" >&2; exit 1; }

commit "Fix top_stack unit math: one deep by definition, no double count (units.py + call sites)"
