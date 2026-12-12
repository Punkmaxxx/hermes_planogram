#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

echo "== restore dims (DRY-RUN) =="
$PYTHON ops/24_restore_dims.py

echo
echo "== sync dry-run after dims ban (must show updates ~= 0) =="
$PYTHON tools/sync_catalogue.py

if [ "${GO:-0}" = "1" ]; then
  echo
  echo "== APPLY: restore + prune orphan + commit =="
  $PYTHON ops/24_restore_dims.py --go
  $PYTHON tools/sync_catalogue.py --go --prune-orphans
  bash ops/06_commit_push.sh \
    "Restore measured dims from pre-upc backup (sync regression reverted); sync tool permanently barred from writing dims; prune W244 orphan" \
    --push
fi
