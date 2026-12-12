# ruff: noqa
#!/usr/bin/env python3
"""Catalogue fixes. Dry-run by default; --go writes data/catalogue.csv.

Changes: W14 UPC corrected to its check-digit-valid value, W244 removed
(duplicate of W14), HTML entities decoded in every field.
"""
from __future__ import annotations

import csv
import html
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "data/catalogue.csv"
GO = "--go" in sys.argv

rows = list(csv.DictReader(CAT.open(newline="")))
fields = list(rows[0].keys())

changes: list[tuple[str, str, str]] = []
out: list[dict] = []
for r in rows:
    if r["code"] == "W14" and r["upc"] == "042563015968":
        changes.append((r["code"], f"upc {r['upc']} -> 042563015961", ""))
        r = {**r, "upc": "042563015961"}
    if r["code"] == "W244":
        changes.append((r["code"], "ROW REMOVED (duplicate of W14)", ""))
        continue
    fixed = {k: html.unescape(v) if v else v for k, v in r.items()}
    diffs = [k for k in fields if fixed[k] != r[k]]
    for k in diffs:
        changes.append((r["code"], f"{k}: {r[k]!r} -> {fixed[k]!r}", ""))
    out.append(fixed)

print(f"catalogue rows: {len(rows)} -> {len(out)}")
print(f"changes: {len(changes)}")
for code, what, _ in changes:
    print(f"  {code:8} {what}")

if not changes:
    print("nothing to do")
    sys.exit(0)
if not GO:
    print("\nDRY RUN — re-run with --go to write (a .pre-batch6 backup is made)")
    sys.exit(0)

shutil.copy(CAT, CAT.with_suffix(".csv.pre-batch6"))
with CAT.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(out)
print(f"wrote {CAT.name} (backup: {CAT.stem}.pre-batch6.csv)")
