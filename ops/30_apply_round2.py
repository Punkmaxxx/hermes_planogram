# ruff: noqa
#!/usr/bin/env python3
"""Round-2 dispositions: rebrands, UPC fills, placeholder blanks + queue."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

NEW = [
    {"code": "PCF056", "action": "rebrand+upc", "new_brand": "Talenti",
     "new_category": "Frozen Desserts", "new_upc": "00186852000372",
     "reason": "Talenti Pacific Coast Pistachio pint; UPC in Talenti's own URL",
     "source": "https://www.talentigelato.com/us/en/p/pacific-coast-pistachio-gelato.html"},
    {"code": "PCF019", "action": "rebrand", "new_brand": "Ocean's Halo",
     "new_category": "Grocery", "new_upc": "",
     "reason": "Ocean's Halo Organic Pacific Wakame is its own brand",
     "source": "https://shop.oceanshalo.com/products/organic-pacific-wakame-2-pack"},
    {"code": "PCF022", "action": "rebrand", "new_brand": "Ocean's Halo",
     "new_category": "Grocery", "new_upc": "",
     "reason": "Ocean's Halo Organic Pacific Kombu is its own brand",
     "source": "https://shop.oceanshalo.com/products/organic-pacific-kombu-2-pack"},
    {"code": "TGC006", "action": "rebrand", "new_brand": "MadeGood",
     "new_category": "Snacks", "new_upc": "",
     "reason": "MadeGood Vanilla Crispy Squares is MadeGood's product",
     "source": "https://www.madegoodfoods.com/products/vanilla-crispy-squares"},
    {"code": "NFR002", "action": "upc", "new_brand": "", "new_category": "",
     "new_upc": "043182008549", "reason": "OFF exact match",
     "source": "OFF 043182008549"},
    {"code": "NFR005", "action": "upc", "new_brand": "", "new_category": "",
     "new_upc": "713556000232", "reason": "OFF exact match (creamer decoy rejected)",
     "source": "OFF 713556000232"},
    {"code": "NFR008", "action": "upc", "new_brand": "", "new_category": "",
     "new_upc": "043182008341", "reason": "OFF brand+name match",
     "source": "OFF 043182008341"},
    {"code": "NFR009", "action": "upc", "new_brand": "", "new_category": "",
     "new_upc": "043182008525", "reason": "OFF strong match",
     "source": "OFF 043182008525"},
    {"code": "NFR016", "action": "upc", "new_brand": "", "new_category": "",
     "new_upc": "043182008365", "reason": "OFF name-explicit match",
     "source": "OFF 043182008365"},
    {"code": "FD243", "action": "upc", "new_brand": "", "new_category": "",
     "new_upc": "042563604844", "reason": "OFF score 1.0, Field Day prefix",
     "source": "OFF 042563604844"},
    {"code": "FD194", "action": "upc", "new_brand": "", "new_category": "",
     "new_upc": "042563604936", "reason": "OFF strong, Field Day prefix",
     "source": "OFF 042563604936"},
    {"code": "FD190", "action": "upc", "new_brand": "", "new_category": "",
     "new_upc": "042563604837",
     "reason": "OFF moderate: name-explicit, brand field empty — review",
     "source": "OFF 042563604837"},
    {"code": "FD176", "action": "upc", "new_brand": "", "new_category": "",
     "new_upc": "042563604899",
     "reason": "OFF moderate: name-explicit, brand field empty — review",
     "source": "OFF 042563604899"},
    {"code": "PCF025", "action": "upc", "new_brand": "", "new_category": "",
     "new_upc": "023547916313", "reason": "OFF: brand Emerald Cove + 'Pacific arame'",
     "source": "OFF 023547916313"},
]

# teach ops/28 the blank_upc action
t = (ROOT / "ops/28_disposition.py").read_text()
if 'if d["action"] == "blank_upc":' not in t:
    t = t.replace(
        '    if d["new_upc"]:\n        new["upc"] = d["new_upc"]\n',
        '    if d["new_upc"]:\n        new["upc"] = d["new_upc"]\n'
        '    if d["action"] == "blank_upc":\n        new["upc"] = ""\n', 1)
    (ROOT / "ops/28_disposition.py").write_text(t)
    print("  applied: ops/28 blank_upc action")

for e in NEW:
    if e["new_upc"]:
        p = parse(e["new_upc"])
        e["new_upc"] = p.value if p else ""

dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    existing = list(csv.DictReader(fh))
have = {(r["code"], r["action"]) for r in existing}

added = [e for e in NEW if (e["code"], e["action"]) not in have]
placeholders = []
for r in csv.DictReader((ROOT / "data/catalogue.csv").open(newline="")):
    v = (r["upc"] or "").strip()
    n = int(v) if v.isdigit() else 0
    if (4259000000 <= n <= 4259999999 or 4259900000 <= n <= 4259999999) \
            and (r["code"], "blank_upc") not in have:
        added.append({"code": r["code"], "action": "blank_upc", "new_brand": "",
                      "new_category": "", "new_upc": "",
                      "reason": "fabricated placeholder barcode - unit UPC unknown",
                      "source": "placeholder range 4259xxxxxxxx"})
        placeholders.append(r)

if not added:
    print("  skip: no new dispositions")
    sys.exit(0)
fields = ["code", "action", "new_brand", "new_category", "new_upc",
          "reason", "source"]
with dispo.open("a", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
    w.writerows(added)
print(f"  appended {len(added)} dispositions "
      f"({len(placeholders)} placeholder blanks)")

queue = ROOT / "data/lookup_queue.csv"
qfields = ["code", "removed_upc", "description", "reason"]
qhave: set[str] = set()
if queue.exists():
    with queue.open(newline="") as fh:
        qhave = {r["code"] for r in csv.DictReader(fh)}
rows = [(r["code"], r["upc"], r["description"]) for r in placeholders]
rows += [("W427", "042563019419",
          "Organic Dark Chocolate Peanut Butter Cups_3.68 oz")]
new_q = [(c, u, d) for c, u, d in rows if c not in qhave]
if new_q:
    with queue.open("a" if queue.exists() else "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=qfields, lineterminator="\n")
        if not queue.exists():
            w.writeheader()
        for c, u, d in new_q:
            w.writerow({"code": c, "removed_upc": u, "description": d,
                        "reason": "fabricated placeholder / case UPC"})
    print(f"  queued {len(new_q)} codes for lookup")
