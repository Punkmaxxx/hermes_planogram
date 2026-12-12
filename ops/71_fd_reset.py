# ruff: noqa
#!/usr/bin/env python3
"""FD reset: purge all FD dispositions (applied/stale), restore FD115 with the
machine-derived UPC, pin FD113/FD66 corrections, patch 70 with PIN support and
slug-based fill comparison."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

print("== purge all Field Day dispositions (applied or stale) ==")
dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    rows = list(csv.DictReader(fh))
kept = [r for r in rows if not r["code"].startswith("FD")]
with dispo.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(kept)
print(f"  {len(rows)} -> {len(kept)} rows (FD slate cleared)")

print("== restore FD115 with the machine-derived UPC ==")
cat = ROOT / "data/catalogue.csv"
with cat.open(newline="") as fh:
    crows = list(csv.DictReader(fh))
if "FD115" not in {r["code"] for r in crows}:
    backup = ROOT / "data/catalogue.csv.pre-restore"
    saved = {r["code"]: r for r in csv.DictReader(backup.open(newline=""))}
    src = saved.get("FD115")
    if src is None:
        print("  WARN: FD115 not in .pre-restore — paste its old row")
    else:
        row = dict(src)
        p = parse("042563602208")           # crunchy peanut butter, machine-derived
        row["upc"] = p.value if p else "042563602208"
        crows.append(row)
        with cat.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(crows[0].keys()),
                               lineterminator="\n")
            w.writeheader()
            w.writerows(crows)
        print(f"  restored FD115 upc={row['upc']}")
else:
    print("  skip: FD115 present")

print("== patch 70: PIN map + slug-based fill comparison ==")
p70 = ROOT / "ops/70_fd_audit3.py"
t = p70.read_text()
if "PIN = {" in t and "FD113" in t:
    print("  skip: 70 already pinned")
else:
    t = t.replace('REJECT = {"FD221", "FD086"}',
                  'PIN = {"FD113": "042563605704",   # crunchy ALMOND butter unit\n'
                  '       "FD66": "042563600655"}    # mini twist (not skinny stick)\n'
                  'REJECT = {"FD221", "FD086"}')
    OLD = ('    url = by_upc.get(p.value) if p else None\n'
           '    how = "upc-exact"\n')
    NEW = ('    url = by_upc.get(PIN[code], "") if code in PIN else (\n'
           '        by_upc.get(p.value) if p else None)\n'
           '    how = "pinned" if code in PIN else "upc-exact"\n')
    if OLD in t:
        t = t.replace(OLD, NEW, 1)
    else:
        print("  WARN: 70 url-resolution anchor not found")
    OLDF = ("    elif p.value != upc:\n"
            "        fills.append((code, p.value, f\"upc-exact corrected"
            " (was {upc!r})\"))\n")
    NEWF = ("    elif url is not None:\n"
            "        sv = re.search(r\"-(\\d{8,14})\\.html$\", url)\n"
            "        sv = parse(sv.group(1)) if sv else None\n"
            "        if sv and sv.value != upc:\n"
            "            fills.append((code, sv.value,"
            " f\"{how} corrected (was {upc!r})\"))\n")
    if OLDF in t:
        t = t.replace(OLDF, NEWF, 1)
        print("  applied: 70 slug-based fill comparison")
    else:
        print("  WARN: 70 fill-condition anchor not found")
    p70.write_text(t)
print("71_fd_reset: OK")
