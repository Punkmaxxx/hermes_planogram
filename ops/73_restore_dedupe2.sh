#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/73_restore_dedupe2.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/73_restore_dedupe2.py --go
$PYTHON ops/28_disposition.py --go
$PYTHON tools/sync_catalogue.py --go --prune-orphans
$PYTHON ops/65_verify_dedupe.py 2>&1 | sed -n '/duplicate UPCs/,+12p'
bash ops/36_status.sh
bash ops/06_commit_push.sh \
  "R16: FD65/FD32 restored (insert-dims fix), 7 verified same-product pairs deduped — expect zero UPC collisions" \
  --push
