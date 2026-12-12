#!/usr/bin/env bash
# Shared helpers for planogram ops scripts. Source this; never execute directly.
set -euo pipefail

REPO_DIR="${REPO_DIR:-$(cd "$(dirname "${BASH_SOURCE[1]}")/.." && pwd)}"
cd "$REPO_DIR"

PYTHON="${PYTHON:-}"
if [ -z "$PYTHON" ]; then
  if [ -x ".venv/bin/python" ]; then PYTHON=".venv/bin/python"
  elif command -v python3 >/dev/null 2>&1; then PYTHON="python3"
  else PYTHON="python"; fi
fi

AUDIT_DIR=".audit"
mkdir -p "$AUDIT_DIR"

# Abort if tracked source files are dirty. Untracked files (e.g. the branch-only
# upc.py / check_upcs.py work) are allowed and will be committed by the steps.
guard_clean() {
  if git status --porcelain -- src tests tools data pyproject.toml \
     | grep -E '^( M|\?\?[^?]| M|[AM]D|[MARC] )' >/dev/null 2>&1; then
    echo "ABORT: tracked changes present. Commit or stash first." >&2
    git status --porcelain -- src tests tools data pyproject.toml >&2
    exit 1
  fi
}

ensure_branch() {
  local branch
  branch="$(git rev-parse --abbrev-ref HEAD)"
  if [ "$branch" = "main" ] || [ "$branch" = "master" ]; then
    git checkout -b audit/resume
    echo ">> created branch audit/resume"
  else
    echo ">> on branch $branch"
  fi
}

commit() {
  git add -A
  if git diff --cached --quiet; then
    echo ">> nothing to commit"
  else
    git commit -m "$1"
    echo ">> committed: $1"
  fi
}

run_gates() {
  local log="$1" fail=0
  {
    echo "== pytest =="
    $PYTHON -m pytest -q || { echo "pytest: FAIL"; fail=1; }
    echo "== ruff =="
    $PYTHON -m ruff check . || { echo "ruff: FAIL"; fail=1; }
    echo "== mypy =="
    $PYTHON -m mypy src || { echo "mypy: FAIL"; fail=1; }
  } > "$log" 2>&1
  cat "$log"
  if [ "$fail" -ne 0 ]; then
    echo ">> GATES FAILED — run: bash ops/07_report.sh  and paste the output" >&2
  fi
  return $fail
}
