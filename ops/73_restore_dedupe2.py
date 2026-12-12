# ruff: noqa
#!/usr/bin/env python3
"""Final Field Day round: restore FD65/FD32 from git, force-dedupe the 7
verified same-product pairs, purge stale FD dispositions first."""
from __future__ import annotations

import csv
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

GO = "--go" in sys.argv
WHITELIST = {"042563604844", "042563604936", "042563605704",
             "042563606152", "042563606473", "042563606824",
             "042563606886"}
RESTORE = {"FD65": "042563606039", "FD32": "042563607166"}

# 0. fresh git extract (the authoritative pre-dedupe catalogue)
subprocess.run(["git", "show", "eec7979:data/catalogue.csv",
                ], stdout=open(ROOT / ".audit/catalogue_git.csv", "w"),
               cwd=ROOT, check=False)

# 1. purge stale FD dispositions
dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    rows = list(csv.DictReader(fh))
kept = [r for r in rows if not r["code"].startswith("FD")]
with dispo.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(kept)
print(f"dispositions: {len(rows)} -> {len(kept)} (FD slate cleared)")

# 2. restore FD65 / FD32 (FD115 already restored)
cat = ROOT / "data/catalogue.csv"
with cat.open(newline="") as fh:
    crows = list(csv.DictReader(fh))
have = {r["code"] for r in crows}
old = {r["code"]: r for r in csv.DictReader(
    (ROOT / ".audit/catalogue_git.csv").open(newline=""))}
for code, upc in RESTORE.items():
    if code in have:
        print(f"  skip: {code} present")
        continue
    src = old.get(code)
    if src is None:
        print(f"  WARN: {code} not in git catalogue — paste its row")
        continue
    row = dict(src)
    p = parse(upc)
    row["upc"] = p.value if p else upc
    crows.append(row)
    print(f"  restored {code}: {row['description'][:40]!r} upc={row['upc']}")
if GO:
    with cat.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(crows[0].keys()),
                           lineterminator="\n")
        w.writeheader()
        w.writerows(crows)
    print("  catalogue.csv written")

# 3. force-dedupe the 7 verified pairs
con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
dbrows = [dict(r) for r in con.execute(
    "SELECT code, upc, description FROM product")]
sprites = {p.stem for p in (ROOT / "web/sprites").glob("*.webp")}
by_upc: dict[str, list[dict]] = {}
for r in dbrows + [dict(x) for x in crows if x["code"] not in
                   {d["code"] for d in dbrows}]:
    if (r["upc"] or "").strip():
        by_upc.setdefault(r["upc"].strip(), []).append(r)
drops = []
for u, group in sorted(by_upc.items()):
    if len(group) < 2:
        continue
    if u not in WHITELIST:
        print(f"  KEEP FOR REVIEW: {u} -> "
              + " | ".join(x["code"] for x in group))
        continue
    ranked = sorted(group, key=lambda r: (
        -(r["code"] in sprites),
        int(re.sub(r"\D", "", r["code"]) or 999999)))
    keep, drop = ranked[0], ranked[1:]
    drops += [d["code"] for d in drop]
    print(f"  {u}: keep {keep['code']}  drop {[d['code'] for d in drop]}")
for code in drops:
    if (code, "remove") not in {(r["code"], r["action"]) for r in kept}:
        kept.append({"code": code, "action": "remove", "new_brand": "",
                     "new_category": "", "new_upc": "",
                     "reason": "verified same-product duplicate (dedupe round 2)",
                     "source": "manual review of sitemap pairs"})
with dispo.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(kept[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(kept)
print(f"  {len(drops)} removal dispositions queued")
print("73_restore_dedupe2: OK")
