#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 ops/95_lint_closeout.py
