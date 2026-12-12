#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/71_fd_reset.py
$PYTHON ops/70_fd_audit3.py 2>&1 | tail -6        # dry preview
