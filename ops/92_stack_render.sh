#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/92_stack_render.py
bash ops/06_commit_push.sh \
  "Stack rendering: stacked items show full height with tiled sprites and separator lines" \
  --push
