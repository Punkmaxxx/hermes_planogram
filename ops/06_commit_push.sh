#!/usr/bin/env bash
# Usage: bash ops/06_commit_push.sh "commit message" [--push]
source "$(dirname "$0")/lib.sh"
MSG="${1:?usage: ops/06_commit_push.sh <message> [--push]}"
commit "$MSG"
if [ "${2:-}" = "--push" ]; then
  git push -u origin HEAD
  echo ">> pushed $(git rev-parse --abbrev-ref HEAD)"
fi
