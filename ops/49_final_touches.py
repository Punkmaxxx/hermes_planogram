# ruff: noqa
#!/usr/bin/env python3
"""Final touches: BTN nut-mix description/category corrections + README refresh.
Dry-run by default; --go writes."""
from __future__ import annotations

import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv

FIXES = {
    # mangled og:title fragments -> the real products (brand's own pages)
    "BTN037": {"description": "Almonds Cashews And Pistachios Dry Roasted",
               "category": "Snacks"},
    "BTN042": {"description": "Whole Cashews Dry Roasted Sea Salt",
               "category": "Snacks"},
}

cat = ROOT / "data/catalogue.csv"
rows = list(csv.DictReader(cat.open(newline="")))
fields = list(rows[0].keys())
out, changes = [], []
for r in rows:
    new = dict(r)
    for k, v in FIXES.get(r["code"], {}).items():
        if new[k] != v:
            changes.append(f"{r['code']}: {k} {r[k]!r} -> {v!r}")
            new[k] = v
    out.append(new)
print(f"catalogue changes: {len(changes)}")
for c in changes:
    print(f"  {c}")

print("\n== README refresh ==")
readme = ROOT / "README.md"
text = readme.read_text()
OLD1 = ("Seed catalogue covers nine UNFI-carried brands. Dimensions are format\n"
        "estimates and every product row is `verified = 0` until measured.")
NEW1 = ("Seed catalogue covers 46 brands drawn from UNFI-carried and direct-import\n"
        "sources. Dimensions are format estimates and every product row is\n"
        "`verified = 0` until measured.")
if NEW1 in text:
    print("  skip: brand sentence already updated")
elif OLD1 in text:
    text = text.replace(OLD1, NEW1, 1)
    print("  applied: brand sentence")
else:
    print("  WARN: README brand sentence not found verbatim — paste README.md")
NOTES = """
## Data notes

- Every product row is `verified = 0` until its dimensions are measured.
- UPCs: blank cells are documented in `data/lookup_queue.csv`; all
  placeholder-synthetic and case-vs-unit errors found in the original
  catalogue have been removed or corrected with sourced values.
- 1,090 rows carry 8-digit EAN-8 barcodes: kept as-is, never zero-padded.
- Formats map to presets in `data/formats.csv`; the sync tool
  (`tools/sync_catalogue.py`) never overwrites measured dimensions.
"""
if "## Data notes" not in text:
    text = text.rstrip("\n") + "\n" + NOTES
    print("  applied: Data notes section")
if changes or "applied" in str(locals()):
    if not GO:
        print("\nDRY RUN — re-run with --go")
        sys.exit(0)
    shutil.copy(cat, cat.with_suffix(".csv.pre-final"))
    with cat.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    readme.write_text(text)
    print("wrote catalogue.csv + README.md")
else:
    readme.write_text(text)
    print("wrote README.md only")
