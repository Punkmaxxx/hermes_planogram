#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/90_fix_cans.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/90_fix_cans.py --go
$PYTHON tools/sync_catalogue.py --go 2>&1 | tail -4
bash ops/06_commit_push.sh \
  "Fix: canned goods misassigned to frozen/carton formats — corrected to can15 with proper dims" \
  --push
