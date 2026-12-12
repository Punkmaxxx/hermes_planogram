#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/49_final_touches.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/49_final_touches.py --go
$PYTHON tools/sync_catalogue.py --go
bash ops/06_commit_push.sh \
  "R9 catalogue close: BTN nut-mix corrections, README brand count + data notes" \
  --push
