#!/usr/bin/env bash
# Recover FD115 from git history (pre-R14 catalogue), then run the full
# pending chain: fills -> dedupe -> apply -> verify.
source "$(dirname "$0")/lib.sh"

git show eec7979:data/catalogue.csv > .audit/catalogue_pre_r14.csv 2>/dev/null \
  || git show febe01b:data/catalogue.csv > .audit/catalogue_pre_r14.csv \
  || { echo "ABORT: git recovery failed — paste 'git log --oneline -5'"; exit 1; }
grep -c "^FD115," .audit/catalogue_pre_r14.csv || echo "0 (FD115 not in that rev)"

$PYTHON ops/72_fd115_recover.py

echo "== 1. fills (70 --go) =="
GO=1 $PYTHON ops/70_fd_audit3.py 2>&1 | tail -3

echo "== 2. dedupe removes (66 --go) =="
GO=1 $PYTHON ops/66_dedupe_round.py 2>&1 | grep -E "keep|KEEP|skip|WARN" | tail -12

echo "== 3. apply (28 --go) =="
$PYTHON ops/28_disposition.py --go 2>&1 | tail -4
$PYTHON tools/sync_catalogue.py --go --prune-orphans 2>&1 | tail -6

echo "== 4. verify =="
$PYTHON ops/65_verify_dedupe.py 2>&1 | sed -n '1,20p'
bash ops/36_status.sh

bash ops/06_commit_push.sh \
  "R15: FD115 restored from git history; 43 Field Day UPC fills; cross-family dedupes applied" \
  --push
