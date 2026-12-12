#!/usr/bin/env bash
# Catalogue recon: snapshot the UPC tools, run the read-only scanners,
# print the summaries. Nothing here writes to the database or catalogue.
source "$(dirname "$0")/lib.sh"
SNAP="$AUDIT_DIR/snapshot"
mkdir -p "$SNAP"

echo "== snapshotting UPC tooling for remote review =="
for f in tools/check_upcs.py tools/normalise_upcs.py tools/upc_index.py \
         tools/assign_placeholders.py tools/dedupe_products.py \
         tools/triage_unresolved.py tools/lookup_upcs.py tools/resolve_w03.py; do
  if [ -f "$f" ]; then
    cp "$f" "$SNAP/$(echo "$f" | tr '/' '_')"
    echo "  snapshotted: $f"
  fi
done

echo
echo "== flag_upc_ranges (read-only) =="
$PYTHON tools/flag_upc_ranges.py data/catalogue.csv 2>&1 | tail -60 || true

echo
echo "== check_upcs (no write flags passed) =="
if [ -f tools/check_upcs.py ]; then
  $PYTHON tools/check_upcs.py 2>&1 | tail -60 || true
else
  echo "tools/check_upcs.py missing"
fi

echo
echo "== catalogue shape =="
head -3 data/catalogue.csv
wc -l data/catalogue.csv

echo
echo ">> paste this entire output. If I ask for tool sources, they are in:"
ls "$SNAP" 2>/dev/null | grep '^tools_' || true
