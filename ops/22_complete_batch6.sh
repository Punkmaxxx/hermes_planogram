#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

echo "== batch 6 completion ($( [ "${GO:-0}" = "1" ] && echo APPLY || echo DRY-RUN )) =="
if [ "${GO:-0}" = "1" ]; then
  $PYTHON ops/22_complete_batch6.py --go
  echo
  echo "== DB sync APPLY =="
  $PYTHON tools/sync_catalogue.py --go
  echo
  echo "== orphan report (review before pruning) =="
  $PYTHON tools/sync_catalogue.py --prune-orphans
else
  $PYTHON ops/22_complete_batch6.py
  echo
  echo "== DB sync DRY-RUN =="
  $PYTHON tools/sync_catalogue.py
fi
