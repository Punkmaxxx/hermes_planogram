#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/48_sweep_fixes.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/48_sweep_fixes.py --go
$PYTHON tools/sync_catalogue.py --go
bash ops/06_commit_push.sh \
  "R8 sweep fixes: PCF001 personal-care category, soda/baking-soda format corrections, LD032 soda12" \
  --push
