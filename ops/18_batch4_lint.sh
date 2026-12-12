#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

$PYTHON ops/18_batch4_lint.py

echo ">> ruff autofix (unused imports)"
$PYTHON -m ruff check . --fix || true

echo ">> untrack the live database and its backup (files stay on disk)"
git rm --cached --quiet planogram.db 2>/dev/null || true
git rm --cached --quiet planogram.db.pre-upc 2>/dev/null || true
grep -qx "planogram.db*" .gitignore 2>/dev/null || echo "planogram.db*" >> .gitignore

echo ">> gates"
if run_gates "$AUDIT_DIR/gates.txt"; then
  bash ops/06_commit_push.sh \
    "Batch 4: brand cap counts existing width; patch_shelf revalidation warnings; move honours locked rows; untrack live db" \
    --push
else
  echo ">> still red — bash ops/07_report.sh and paste"
fi
