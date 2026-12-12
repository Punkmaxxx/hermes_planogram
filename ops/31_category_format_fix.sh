#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"

echo "== category/format fixes ($( [ "${GO:-0}" = "1" ] && echo APPLY || echo DRY-RUN )) =="
if [ "${GO:-0}" = "1" ]; then
  $PYTHON ops/31_category_format_fix.py --go || { cat .audit/*.txt 2>/dev/null; exit 1; }
else
  $PYTHON ops/31_category_format_fix.py
fi

echo
echo "== placeholder blanks into disposition + queue (corrected rule) =="
$PYTHON - <<'EOF'
import csv, sys
from pathlib import Path
ROOT = Path(".")
cat_rows = list(csv.DictReader(open("data/catalogue.csv", newline="")))
def fabricated(v):
    v = (v or "").strip()
    if not v.isdigit():
        return False
    return 4259000000 <= int(v[:11]) <= 4259999999 \
        or 4259900000 <= int(v[:11]) <= 4259999999
hits = [r for r in cat_rows if fabricated(r["upc"])]
print(f"placeholder rows: {len(hits)}")
dispo = list(csv.DictReader(open("data/disposition.csv", newline="")))
have = {(r["code"], r["action"]) for r in dispo}
new = [{"code": r["code"], "action": "blank_upc", "new_brand": "",
        "new_category": "", "new_upc": "",
        "reason": "fabricated placeholder barcode - unit UPC unknown",
        "source": "placeholder range 4259xxxxxxxx"}
       for r in hits if (r["code"], "blank_upc") not in have]
if new:
    with open("data/disposition.csv", "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dispo[0].keys()), lineterminator="\n")
        w.writerows(new)
    qhave = {r["code"] for r in csv.DictReader(open("data/lookup_queue.csv", newline=""))} \
        if __import__("os").path.exists("data/lookup_queue.csv") else set()
    with open("data/lookup_queue.csv", "a" if __import__("os").path.exists("data/lookup_queue.csv") else "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["code", "removed_upc", "description", "reason"], lineterminator="\n")
        if not qhave:
            w.writeheader()
        for r in hits:
            if r["code"] not in qhave:
                w.writerow({"code": r["code"], "removed_upc": r["upc"],
                            "description": r["description"],
                            "reason": "fabricated placeholder"})
    print(f"  appended {len(new)} dispositions + queue entries")
else:
    print("  skip: none new")
EOF

if [ "${GO:-0}" = "1" ]; then
  echo
  echo "== apply the blanks via the disposition flow =="
  $PYTHON ops/28_disposition.py --go
  $PYTHON tools/sync_catalogue.py --go
  bash ops/06_commit_push.sh \
    "Catalogue: fix Field Day/Cascadian category-format misassignments; blank fabricated placeholder barcodes into lookup queue" \
    --push
fi
