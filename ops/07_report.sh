#!/usr/bin/env bash
# Assemble one paste-able failure report for remote review.
source "$(dirname "$0")/lib.sh"
OUT="$AUDIT_DIR/report.txt"
{
  echo "=== git state ==="; git rev-parse --abbrev-ref HEAD; git log --oneline -10
  git status --porcelain
  echo; echo "=== latest gates ==="; tail -60 "$AUDIT_DIR/gates.txt" 2>/dev/null || true
  echo; echo "=== changed files vs origin/main ==="
  git diff --stat origin/main...HEAD 2>/dev/null || true
} > "$OUT"
echo ">> report at $OUT — paste its contents in the chat"
