#!/usr/bin/env bash
# F1-F5: trivial audit fixes. Exact-match patches; aborts if any anchor drifted.
source "$(dirname "$0")/lib.sh"
guard_clean

$PYTHON ops/01_fix_trivial.py

$PYTHON -m pytest tests/test_upc.py tests/test_fixes_trivial.py -q \
  || { echo ">> targeted tests failed — run: bash ops/07_report.sh" >&2; exit 1; }

commit "Fix audit P0/P2 trivia: shelf depth default 450, delete_shelf proposal leak, autoescape pack, seed check-digit clarity, upc bad-indicator test vector"
