#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/86_measure_panel.py
bash ops/05_gates.sh && \
  bash ops/06_commit_push.sh \
  "Measure panel: pending-measurements queue + tape-measure form in the editor inspector" \
  --push
