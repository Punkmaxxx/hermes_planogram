#!/usr/bin/env bash
# Pass 1 (no flag): dry-run report. Pass 2 (GO=1): apply + sync DB.
source "$(dirname "$0")/lib.sh"

echo "== catalogue fixes ($( [ "${GO:-0}" = "1" ] && echo APPLY || echo DRY-RUN )) =="
if [ "${GO:-0}" = "1" ]; then
  $PYTHON ops/21_catalogue_fix.py --go
else
  $PYTHON ops/21_catalogue_fix.py
fi

echo
echo "== DB sync ($( [ "${GO:-0}" = "1" ] && echo APPLY || echo DRY-RUN )) =="
if [ "${GO:-0}" = "1" ]; then
  $PYTHON tools/sync_catalogue.py --go
  echo
  echo "== orphan pruning preview =="
  $PYTHON tools/sync_catalogue.py --prune-orphans
else
  $PYTHON tools/sync_catalogue.py
fi
