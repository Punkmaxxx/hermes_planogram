#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/41_unfi_fills.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/28_disposition.py --go
$PYTHON tools/sync_catalogue.py --go
bash ops/06_commit_push.sh \
  "R5: 28 UNFI barcodes filled from provisions.coop wholesaler records (SKU-verified)" \
  --push
