#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/38_phantom_removals.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/28_disposition.py --go          # removes stubs, fixes PCF069 in CSV
$PYTHON tools/sync_catalogue.py --go --prune-orphans   # syncs, prunes stubs from DB
bash ops/06_commit_push.sh \
  "R38: remove 5 sitemap-stub phantoms (AHM033-037); fix PCF069 asparagus (real produce, UPC 855139005194, unbranded)" \
  --push
