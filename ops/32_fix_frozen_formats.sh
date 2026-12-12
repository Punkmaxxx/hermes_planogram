#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
if [ "${GO:-0}" = "1" ]; then
  $PYTHON ops/32_fix_frozen_formats.py --go
  $PYTHON tools/sync_catalogue.py --go
  bash ops/06_commit_push.sh \
    "Cascadian frozen rows: remap fveg/fbag to the existing bagFrozen preset; sync" \
    --push
else
  $PYTHON ops/32_fix_frozen_formats.py
fi
