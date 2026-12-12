#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

echo "== restore the URL prefix the broad sed clobbered =="
sed -i 's|/client/v1/|/api/v1/|g' tests/test_placement_locked.py
grep -n "def test\|/api/v1" tests/test_placement_locked.py | head -4

echo "== batch A tests =="
$PYTHON -m pytest tests/test_placement_locked.py tests/test_move_locked.py tests/test_api.py -q \
  || { echo ">> still failing — bash ops/07_report.sh" >&2; exit 1; }
bash ops/05_gates.sh || exit 1

echo "== PCF069 + phantom dispositions =="
$PYTHON ops/38_phantom_removals.py
$PYTHON ops/28_disposition.py --go 2>&1 | tail -5
$PYTHON tools/sync_catalogue.py --go --prune-orphans 2>&1 | tail -4

echo "== disposition hygiene: archive + clear the applied slate =="
ts=$(date +%s)
cp data/disposition.csv ".audit/disposition_applied_$ts.csv"
printf 'code,action,new_brand,new_category,new_upc,reason,source\n' > data/disposition.csv
echo "  slate archived and cleared"

bash ops/06_commit_push.sh \
  "Batch A: unique partial index on product.upc, PLACEMENT_LOCKED error code + tests, PCF069 verified fill, disposition slate hygiene" \
  --push
