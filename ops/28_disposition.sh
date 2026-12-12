#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/28_disposition.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/28_disposition.py --go
$PYTHON tools/sync_catalogue.py --go --prune-orphans
bash ops/06_commit_push.sh \
  "Disposition pass: rebrand mis-filed imports (Everyone, Every Man Jack, Emerald Cove, Humble Brands); PCF002 UPC verified and filled" \
  --push
