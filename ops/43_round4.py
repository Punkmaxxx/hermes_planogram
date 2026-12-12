# ruff: noqa
#!/usr/bin/env python3
"""Round 4 fills (idempotent) + defensive reject-log handling."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

FILLS = [
    ("BTN028", "819898015252",
     "provisions.coop vendor+title match: Garlic And Herb Mini Crackers"),
    ("BTN041", "819898015269",
     "provisions.coop vendor+title match: Sour Cream Onion Mini Crackers"),
    ("FD099", "042563604486",
     "provisions.coop: Shampoo Fragrance Free 6/16 Oz (two listings, same barcode)"),
]
REJECTS = [
    ("AHM020", "offered 074333501237 = pancake/waffle mix; row is bread flour"),
    ("W342", "offered 042563018771 = 12-pack case barcode; row is individual; "
             "W152 also carries this code and is suspect"),
]

t = (ROOT / "ops/28_disposition.py").read_text()
if 'if d["action"] == "blank_upc":' not in t:
    sys.exit("ABORT: ops/28 lacks blank_upc action — run ops/30 first")

dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    existing = list(csv.DictReader(fh))
have = {(r["code"], r["action"]) for r in existing}
added = 0
for code, raw, why in FILLS:
    if (code, "upc") in have:
        print(f"  skip: {code} already in dispositions")
        continue
    p = parse(raw)
    if not p:
        print(f"  WARN: {code} {raw} failed parse — skipped")
        continue
    existing.append({"code": code, "action": "upc", "new_brand": "",
                     "new_category": "", "new_upc": p.value, "reason": why,
                     "source": f"citymarket.provisions.coop {raw}"})
    added += 1
if added:
    with dispo.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(existing[0].keys()),
                           lineterminator="\n")
        w.writeheader()
        w.writerows(existing)
print(f"  dispositions: {added} appended, {len(existing)} total")

# Reject log — defensive: never trust an unknown header.
notes = ROOT / "data/lookup_notes.csv"
expected = ["code", "verdict", "reason"]
if notes.exists():
    first = notes.open(newline="").readline().strip()
    print(f"  existing notes header: {first!r}")
    if first.split(",") != expected:
        notes.replace(notes.with_name("lookup_notes.csv.bak"))
        print("  header mismatch — moved to lookup_notes.csv.bak, recreating")
have_n: set[str] = set()
if notes.exists():
    with notes.open(newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames and "code" in reader.fieldnames:
            have_n = {r["code"] for r in reader}
mode = "a" if notes.exists() else "w"
with notes.open(mode, newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=expected, lineterminator="\n")
    if mode == "w":
        w.writeheader()
    w.writerows([{"code": c, "verdict": "reject", "reason": r}
                 for c, r in REJECTS if c not in have_n])
print("  reject log updated")
print("43_round4: OK")
