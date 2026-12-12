#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/44_campaign_close.py 2>&1 | tee "$AUDIT_DIR/campaign_close.txt"
echo ">> saved to $AUDIT_DIR/campaign_close.txt — paste it"
