# ruff: noqa
#!/usr/bin/env python3
"""Dedupe round: fix the 5+7 mismatched/ambiguous UPCs, remove one row per
same-product duplicate family. Keep-rule: sprite owner, then 'Organic'-prefix,
then lower code. --go adds dispositions; removals apply via ops/28."""
from __future__ import annotations

import csv
import re
import sqlite3
import sys
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

FIXES = {
    "FD113": "042563605704", "FD115": "042563602205",
    "FD65": "042563606039", "FD86": "042563602888",
    "FD17": "042563603991", "FD068": "042563606435",
    "FD297": "042563600662", "FD305": "042563600655",
    "FD161": "042563606473", "FD162": "042563604844",
    "FD163": "042563604936",
}
GO = "--go" in sys.argv


def norm(s: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (s or "").lower()))


con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(
    "SELECT code, upc, brand, description, format FROM product ORDER BY code")]
sprites = {p.stem for p in (ROOT / "web/sprites").glob("*.webp")}
by_code = {r["code"]: r for r in rows}

dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    existing = list(csv.DictReader(fh))
have = {(r["code"], r["action"]) for r in existing}


def add(code, action, new_upc="", reason="", source=""):
    if (code, action) in have:
        print(f"  skip: {code}/{action} present")
        return
    p = parse(new_upc) if new_upc else None
    if new_upc and not p:
        print(f"  WARN: {code} {new_upc} failed parse — skipped")
        return
    existing.append({"code": code, "action": action, "new_brand": "",
                     "new_category": "",
                     "new_upc": p.value if p else "", "reason": reason,
                     "source": source})
    have.add((code, action))


print("== 1. targeted UPC fixes ==")
for code, raw in FIXES.items():
    add(code, "upc", raw, "dedupe-round mismatch fix", "manual review")

print("\n== 2. same-product duplicate families -> remove one row each ==")
by_upc: dict[str, list[dict]] = {}
for r in rows:
    if (r["upc"] or "").strip():
        by_upc.setdefault(r["upc"].strip(), []).append(r)
drops = []
for u, group in sorted(by_upc.items()):
    if len(group) < 2:
        continue
    sims = [SequenceMatcher(None, norm(a["description"]),
                            norm(b["description"])).ratio()
            for i, a in enumerate(group) for b in group[i + 1:]]
    if min(sims) < 0.55:
        print(f"  KEEP FOR REVIEW (desc spread): {u} -> "
              + " | ".join(x["code"] for x in group))
        continue
    ranked = sorted(group, key=lambda r: (
        -(r["code"] in sprites),                      # sprite owner first
        -int(norm(r["description"]).startswith("organic")),
        int(re.sub(r"\D", "", r["code"]) or 999999)))
    keep, drop = ranked[0], ranked[1:]
    drops += [d["code"] for d in drop]
    print(f"  {u}: keep {keep['code']}  drop {[d['code'] for d in drop]}")

for d in drops:
    add(d, "remove", "", "duplicate row: same product as the kept family row",
        "dedupe round")

with dispo.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(existing[0].keys()),
                       lineterminator="\n")
    w.writeheader()
    w.writerows(existing)
print(f"\ndispositions: {len(existing)} rows "
      f"({len(FIXES) + len(drops)} new this round)")
print("66_dedupe_round: OK")
