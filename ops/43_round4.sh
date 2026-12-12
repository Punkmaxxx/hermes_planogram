#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/43_round4.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/28_disposition.py --go
$PYTHON tools/sync_catalogue.py --go
bash ops/36_status.sh
bash ops/06_commit_push.sh \
  "R6: BTN mini-cracker fills + FD099 shampoo from provisions; AHM020/W342 rejects recorded" \
  --push
