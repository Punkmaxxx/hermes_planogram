#!/usr/bin/env bash
# A7/A10/A11: seed validates through upc.py (EAN-8 kept, EAN-13 accepted),
# flags duplicate UPCs, validates the header, and a standalone barcode flag tool.
source "$(dirname "$0")/lib.sh"
guard_clean

if [ ! -f src/planogram/upc.py ]; then
  echo "ABORT: src/planogram/upc.py not found. It is untracked work from the" >&2
  echo "audit branch — commit it first (bash ops/06_commit_push.sh 'wip: upc module')." >&2
  exit 1
fi

$PYTHON ops/04_fix_seed.py

$PYTHON -m pytest tests/test_seed_upc.py -q \
  || { echo ">> seed tests failed — run: bash ops/07_report.sh" >&2; exit 1; }

$PYTHON tools/flag_upc_ranges.py data/catalogue.csv > "$AUDIT_DIR/flag_upc_ranges.txt" || true
echo ">> barcode flags written to $AUDIT_DIR/flag_upc_ranges.txt"

commit "Seed: validate UPCs through upc.parse (EAN-8/13), flag duplicate UPCs, validate header; add flag_upc_ranges tool"
