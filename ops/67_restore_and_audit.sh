#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/67_restore_and_audit.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/67_restore_and_audit.py --go
$PYTHON tools/sync_catalogue.py --go --prune-orphans
bash ops/36_status.sh
bash ops/06_commit_push.sh \
  "R15: restore FD115/FD65/FD32 (wrongly deduped), re-point FD63 placements to FD74, Field Day audit" \
  --push
