#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/89_final_dedupe.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/28_disposition.py --go 2>&1 | tail -8
$PYTHON tools/sync_catalogue.py --go --prune-orphans 2>&1 | tail -6
$PYTHON ops/65_verify_dedupe.py 2>&1 | grep -A3 "duplicate UPCs"
bash ops/36_status.sh 2>&1 | head -8
bash ops/06_commit_push.sh \
  "R18: FD66 mini-twist fix, 6 same-product pairs deduped — catalogue one-row-per-product" \
  --push
