#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 ops/94_edge_lint.py
