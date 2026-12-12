#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/80_batch_a.py

$PYTHON -m pytest tests/test_placement_locked.py tests/test_move_locked.py tests/test_api.py -q \
  || { echo ">> batch A tests failed — bash ops/07_report.sh" >&2; exit 1; }
bash ops/05_gates.sh || exit 1

echo "== PCF069 + phantom dispositions (the second engineer's script, finally run) =="
$PYTHON ops/38_phantom_removals.py
$PYTHON ops/28_disposition.py --go 2>&1 | tail -5
$PYTHON tools/sync_catalogue.py --go --prune-orphans 2>&1 | tail -4

echo "== disposition hygiene: archive + clear applied slate =="
ts=$(date +%s)
cp data/disposition.csv ".audit/disposition_applied_$ts.csv"
printf 'code,action,new_brand,new_category,new_upc,reason,source\n' > data/disposition.csv
echo "  slate archived and cleared"

bash ops/06_commit_push.sh \
  "Batch A: unique partial index on product.upc, PLACEMENT_LOCKED error code + tests, PCF069 verified fill, disposition slate hygiene" \
  --push
