#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON - <<'EOF'
import sqlite3
con = sqlite3.connect("planogram.db")
con.row_factory = sqlite3.Row

n = con.execute(
    "SELECT COUNT(*) FROM product WHERE upc IS NULL OR upc = ''"
).fetchone()[0]
print(f"blank-UPC products: {n}")

print("\nround-3 verification:")
for code in ("BRM083", "BRM092", "BRM097", "BRM102",
             "PCF001", "PAT002", "PAT010", "PAT013"):
    r = con.execute("SELECT upc FROM product WHERE code = ?",
                    (code,)).fetchone()
    print(f"  {code}: {r['upc'] or '(still blank)'}")

print("\nremaining blanks by brand:")
for r in con.execute(
    "SELECT brand, COUNT(*) AS c FROM product"
    " WHERE upc IS NULL OR upc = '' GROUP BY brand ORDER BY c DESC"
):
    print(f"  {r['c']:4}  {r['brand']!r}")
EOF
