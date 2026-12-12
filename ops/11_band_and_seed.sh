#!/usr/bin/env bash
# A8 (band re-check on apply) + seed header validation + barcode flag tool.
source "$(dirname "$0")/lib.sh"

$PYTHON ops/11_band_and_seed.py

$PYTHON -m pytest -q || { echo ">> pytest failed — bash ops/07_report.sh" >&2; exit 1; }
$PYTHON tools/flag_upc_ranges.py data/catalogue.csv > "$AUDIT_DIR/flag_upc_ranges.txt" || true
echo ">> barcode flags: $(wc -l < "$AUDIT_DIR/flag_upc_ranges.txt") lines in $AUDIT_DIR/flag_upc_ranges.txt"

bash ops/05_gates.sh && \
  bash ops/06_commit_push.sh "Apply re-checks stack band; seed validates header; add flag_upc_ranges tool"
