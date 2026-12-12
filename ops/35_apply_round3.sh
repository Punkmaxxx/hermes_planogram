#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/35_apply_round3.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/28_disposition.py --go
$PYTHON tools/sync_catalogue.py --go
bash ops/06_commit_push.sh \
  "Round-3 UPC fills: Bob's bar family complete (0397...), Everyone/Patagonia verified; word-overlap traps recorded as rejects" \
  --push
