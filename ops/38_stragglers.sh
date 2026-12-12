#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/38_stragglers.py
[ "${GO:-0}" = "1" ] || exit 0
$PYTHON ops/28_disposition.py --go
$PYTHON tools/sync_catalogue.py --go
bash ops/06_commit_push.sh "R4 stragglers: KET050/PCF032/HUM007 retail-verified UPCs" --push
