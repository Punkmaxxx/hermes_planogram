#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/45_close_round.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/28_disposition.py --go
$PYTHON tools/sync_catalogue.py --go --prune-orphans
bash ops/36_status.sh
bash ops/06_commit_push.sh \
  "R7 close-out: remove 5 crawler-artifact phantoms (AHM033-037); fill FD186 retry + BTN042 whole cashews" \
  --push
