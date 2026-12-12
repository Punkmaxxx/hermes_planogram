#!/usr/bin/env bash
# Lookup campaign recon: build the worklist, interrogate the existing tools.
# Read-only: no DB or CSV writes. Network access only via the project's own tools.
source "$(dirname "$0")/lib.sh"

echo "== worklist: blank-UPC products in the DB =="
$PYTHON - <<'EOF'
import sqlite3
con = sqlite3.connect("planogram.db")
con.row_factory = sqlite3.Row
rows = con.execute(
    "SELECT code, brand, description FROM product"
    " WHERE upc IS NULL OR upc = '' ORDER BY code").fetchall()
print(f"{len(rows)} products with blank UPC")
for r in rows:
    print(f"  {r['code']:8} {r['brand'][:18]:18} {r['description'][:52]}")
EOF

echo
echo "== tool interfaces (help output) =="
for t in lookup_upcs triage_unresolved check_catalogue resolve_w03; do
  echo "--- tools/$t.py --help ---"
  $PYTHON "tools/$t.py" --help 2>&1 | head -20 || true
  echo
done

echo "== default-mode runs (read-only presumed; NO --go/--write flags passed) =="
for t in lookup_upcs triage_unresolved; do
  echo "--- tools/$t.py (default run) ---"
  timeout 600 $PYTHON "tools/$t.py" 2>&1 | tail -50 || true
  echo
done

echo ">> paste this entire output"
