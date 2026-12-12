#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/33_format_refine.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/33_format_refine.py --go
$PYTHON tools/sync_catalogue.py --go
bash ops/06_commit_push.sh \
  "Format refinements against real presets: crumb8/15, pt1, box8, size-matched frozen bags" \
  --push
