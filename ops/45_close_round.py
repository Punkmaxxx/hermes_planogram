# ruff: noqa
#!/usr/bin/env python3
"""Close-out round: FD186 retry (+diagnostics), BTN042 fill, 5 phantom removals."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

t = (ROOT / "ops/28_disposition.py").read_text()
if 'if d["action"] == "blank_upc":' not in t:
    sys.exit("ABORT: ops/28 lacks blank_upc action")

dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    existing = list(csv.DictReader(fh))

print("== FD186 diagnostics: every existing disposition row for it ==")
for r in existing:
    if r["code"] == "FD186":
        print(f"  {r}")

have = {(r["code"], r["action"]) for r in existing}

def add(code: str, action: str, brand: str, cat: str, upc: str,
        reason: str, source: str) -> None:
    if (code, action) in have:
        print(f"  skip: {code}/{action} already present")
        return
    existing.append({"code": code, "action": action, "new_brand": brand,
                     "new_category": cat, "new_upc": upc,
                     "reason": reason, "source": source})

# FD186 retry (verified twice: UNFI record + name-scan confirm)
add("FD186", "upc", "", "", "042563605896",
    "retry: Field Day Ground Black Pepper; UNFI record + name-scan confirm",
    "citymarket.provisions.coop 042563605896")

# BTN042: whole cashews (Kroger family listings agree)
p = parse("0081989801315")
if p:
    add("BTN042", "upc", "", "", p.value,
        "Back to Nature Whole Cashews 9oz; Kroger-family listings",
        "kroger.com 0081989801315")
else:
    print("  WARN: BTN042 candidate 0081989801315 failed parse — left blank")

# The five phantoms (category-page titles, not products)
for code in ("AHM033", "AHM034", "AHM035", "AHM036", "AHM037"):
    add(code, "remove", "", "", "",
        "crawler artifact: description is a navigation title "
        "('Flour flours' et al.), not a product",
        "campaign_close audit")

fields = list(existing[0].keys())
with dispo.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(existing)
print("  disposition.csv updated")
print("45_close_round: OK")
