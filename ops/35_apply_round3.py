# ruff: noqa
#!/usr/bin/env python3
"""Round-3 dispositions: 8 verified UPC fills; rejects recorded to
data/lookup_notes.csv so they are never re-proposed. Idempotent."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

FILLS = [
    ("BRM083", "039978019028", "upcitemdb: Bob's Better Bar PB Jelly & Oats 1.76oz"),
    ("BRM092", "039978179029", "OFF score 1.0: PB Honey & Oats Bob's Bar"),
    ("BRM097", "039978099020", "6 retail listings: 1.76oz single bar"),
    ("BRM102", "039978059024", "3 listings: PB Coconut & Oats 1.76oz"),
    ("PCF001", "5101411120112", "OFF 0.86: Everyone Hand Soap Pacific Eucalyptus (EAN-13)"),
    ("PAT002", "810981022355", "OFF 0.47 name-contains: sardines/beans/corn&salsa"),
    ("PAT010", "810981021891", "OFF 0.71 exact: Lemon Olive Spanish White Anchovies"),
    ("PAT013", "810981021136", "OFF 0.60: Smoked Mussels (moderate)"),
]
REJECTS = [
    ("FD029", "OFF candidate was peanut butter - word-overlap trap"),
    ("FD030", "OFF candidates eggs/mustard - wrong products"),
    ("FD173", "OFF candidate coconut water - wrong product"),
    ("FD175", "OFF candidate ginger ALE - trap; spice unresolved"),
    ("FD184", "OFF candidate cinnamon applesauce - trap"),
    ("FD188", "OFF candidate crackers - wrong product"),
    ("FD199", "OFF candidates crackers/coconut water/rice - wrong"),
    ("PCF032", "offered 5101411120112 = hand-soap code, not 3in1"),
    ("PAT005", "offered lemon-olive anchovy code; flavor mismatch"),
    ("PAT006", "offered smoked/lemon-herb mussel codes; flavor mismatch"),
    ("PAT009", "offered lemon-olive anchovy code; roasted-garlic variant unresolved"),
]

t = (ROOT / "ops/28_disposition.py").read_text()
if 'if d["action"] == "blank_upc":' not in t:
    sys.exit("ABORT: ops/28 lacks blank_upc action - run ops/30 first")

dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    existing = list(csv.DictReader(fh))
have = {(r["code"], r["action"]) for r in existing}

added = []
for code, raw, why in FILLS:
    p = parse(raw)
    upc = p.value if p else ""
    if (code, "upc") in have or (code, "rebrand+upc") in have:
        continue
    if not upc:
        print(f"  WARN: {code} candidate {raw} failed parse - skipped")
        continue
    added.append({"code": code, "action": "upc", "new_brand": "",
                  "new_category": "", "new_upc": upc, "reason": why,
                  "source": f"verified {raw}"})
fields = ["code", "action", "new_brand", "new_category", "new_upc",
          "reason", "source"]
if added:
    with dispo.open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writerows(added)
print(f"  appended {len(added)} UPC fills")

notes = ROOT / "data/lookup_notes.csv"
nfields = ["code", "verdict", "reason"]
notes_new = [{"code": c, "verdict": "reject", "reason": r} for c, r in REJECTS]
have_n = set()
if notes.exists():
    with notes.open(newline="") as fh:
        have_n = {r["code"] for r in csv.DictReader(fh)}
new_n = [n for n in notes_new if n["code"] not in have_n]
mode = "a" if notes.exists() else "w"
with notes.open(mode, newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=nfields, lineterminator="\n")
    if not notes.exists():
        w.writeheader()
    w.writerows(new_n)
print(f"  recorded {len(new_n)} rejects in data/lookup_notes.csv")
