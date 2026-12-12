#!/usr/bin/env bash
# Full resume sequence: preflight, fixes 01-04, gates. Push manually via 06.
set -euo pipefail
cd "$(dirname "$0")/.."
for step in 00_preflight 01_fix_trivial 02_fix_top_stack 03_fix_lifecycle 04_fix_seed 05_gates; do
  echo; echo "================ $step ================"
  bash "ops/$step.sh"
done
echo; echo "ALL STEPS COMPLETE — review, then: bash ops/06_commit_push.sh 'final' --push"
