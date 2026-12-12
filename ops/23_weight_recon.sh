#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/23_weight_recon.py 2>&1 | tee "$AUDIT_DIR/weight_recon.txt"
echo
echo ">> paste this output — it decides whether the 1,687 weight writes"
echo ">> were a fix or a regression, and whether we restore from the backup."
