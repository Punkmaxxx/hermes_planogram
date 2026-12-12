#!/usr/bin/env bash
# Lookup campaign, report phase: run the tooling in report mode only.
# No --apply anywhere. Long timeouts; everything tee'd for review.
source "$(dirname "$0")/lib.sh"

echo "== lookup_upcs report run (all 50, network-bound) =="
timeout 1800 $PYTHON tools/lookup_upcs.py --limit 60 2>&1 | tee "$AUDIT_DIR/lookup_report.txt" | tail -100

echo
echo "== triage_unresolved report run =="
timeout 600 $PYTHON tools/triage_unresolved.py 2>&1 | tee "$AUDIT_DIR/triage_report.txt" | tail -60

echo
echo ">> paste both reports (or just tell me the file paths if they're huge —"
echo ">> .audit/lookup_report.txt and .audit/triage_report.txt)"
