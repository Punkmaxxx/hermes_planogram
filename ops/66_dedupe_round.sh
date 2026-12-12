#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/66_dedupe_round.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/28_disposition.py --go
$PYTHON tools/sync_catalogue.py --go --prune-orphans
bash ops/36_status.sh
bash ops/06_commit_push.sh \
  "R14 dedupe: fix 11 mismatched UPCs (FD65 almond-butter restored), remove ~40 cross-family duplicate rows" \
  --push
