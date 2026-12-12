#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

$PYTHON ops/16_batch4.py

$PYTHON -m pytest -q || { echo ">> pytest failed — bash ops/07_report.sh" >&2; exit 1; }

bash ops/05_gates.sh && \
  bash ops/06_commit_push.sh "Batch 4: brand cap counts existing width; patch_shelf returns revalidation warnings; move honours locked rows" --push
