#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/91_measure_imperial.py
bash ops/06_commit_push.sh \
  "Measure panel: imperial units (inches + lb) with metric conversion at the API boundary" \
  --push
