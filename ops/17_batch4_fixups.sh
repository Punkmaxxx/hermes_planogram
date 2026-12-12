#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

$PYTHON ops/17_batch4_fixups.py

$PYTHON -m pytest -q || { echo ">> pytest failed — bash ops/07_report.sh" >&2; exit 1; }

bash ops/05_gates.sh && \
  bash ops/06_commit_push.sh "Batch 4 fixups: canonical patch_shelf with revalidation warnings; test aligned to 422 mapping" --push
