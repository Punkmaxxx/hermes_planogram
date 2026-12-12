#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"

if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -e .
fi

source .venv/bin/activate

python -m compileall -q src/planogram
if [ ! -f planogram.db ]; then
  python -m planogram.seed
fi

port="${PLANOGRAM_PORT:-8000}"
exec uvicorn planogram.main:app --reload --port "$port"
