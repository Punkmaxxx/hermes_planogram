# ruff: noqa
#!/usr/bin/env python3
"""Restore FD115/FD65/FD32 (wrongly deduped), re-point FD63's placements to
FD74 and drop FD63, then audit every Field Day row against the sitemap."""
from __future__ import annotations

import csv
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

GO = "--go" in sys.argv
CAT = ROOT / "data/catalogue.csv"
RESTORE = {  # code -> corrected UPC (sources documented in reasons above)
    "FD115": "042563602205",   # crunchy peanut butter, case-derived
    "FD65": "042563606039",    # almond-butter-filled pretzels, case-derived
    "FD32": "042563607166",    # organic tomato basil soup
}

print("== 1. restore the three wrongly-removed rows ==")
backup = ROOT / "data/catalogue.csv.pre-dispo"
saved = {r["code"]: r for r in csv.DictReader(backup.open(newline=""))}
rows = list(csv.DictReader(CAT.open(newline="")))
have = {r["code"] for r in rows}
fields = list(rows[0].keys())
restored = []
for code, upc in RESTORE.items():
    if code in have:
        print(f"  skip: {code} already present")
        continue
    src = saved.get(code)
    if src is None:
        print(f"  WARN: {code} not in the backup — paste its old row")
        continue
    row = dict(src)
    row["upc"] = upc
    rows.append(row)
    restored.append(code)
    print(f"  restored {code}: {row['description'][:40]!r} upc={upc}")
if restored and GO:
    shutil_backup = CAT.with_suffix(".csv.pre-restore")
    if not shutil_backup.exists():
        shutil_backup.write_bytes(CAT.read_bytes())
    with CAT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"  wrote catalogue.csv (+{len(restored)} rows; backup .pre-restore)")

print("\n== 2. FD63 placements -> FD74, then drop FD63 ==")
con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
fd63 = con.execute("SELECT id FROM product WHERE code = 'FD63'").fetchone()
fd74 = con.execute("SELECT id FROM product WHERE code = 'FD74'").fetchone()
if fd63 and fd74:
    n = con.execute("SELECT COUNT(*) FROM placement WHERE product_id = ?",
                    (fd63["id"],)).fetchone()[0]
    print(f"  FD63 placements: {n} -> re-point to FD74")
    if GO and n:
        con.execute("UPDATE placement SET product_id = ? WHERE product_id = ?",
                    (fd74["id"], fd63["id"]))
        con.execute("DELETE FROM product WHERE id = ?", (fd63["id"],))
        con.commit()
        print("  applied: placements re-pointed, FD63 dropped")
elif not GO:
    print("  (dry-run: FD63/FD74 lookup shown above)")
if not GO:
    con.close()
    sys.exit(0)
con.commit()
con.close()

print("\n== 3. Field Day full audit vs sitemap (report) ==")
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse as parse_upc  # noqa: E402

BASE = "https://www.fielddayproducts.com"
CACHE = ROOT / ".audit/fd_sitemap.txt"
TOK = re.compile(r"[a-z0-9]+")
sitemap = CACHE.read_text(errors="replace")
urls = [u if u.startswith("http") else BASE + u
        for u in re.findall(r"/our-products/product\.[^<\s]+\.html", sitemap)]
by_upc, by_name = {}, []
for u in urls:
    m = re.search(r"([a-z0-9-]+)-(\d{8,14})\.html$", u)
    if not m:
        continue
    p = parse_upc(m.group(2))
    if not p:
        continue
    by_upc.setdefault(p.value, u)
    by_name.append((set(TOK.findall(m.group(1))), p.value, u))

con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
mismatch = 0
for r in con.execute("SELECT code, upc, description FROM product"
                     " WHERE brand = 'Field Day' ORDER BY code"):
    desc = (r["description"] or "").strip()
    dtoks = set(TOK.findall(desc.lower()))
    upc = (r["upc"] or "").strip()
    p = parse_upc(upc) if upc.isdigit() else None
    url = by_upc.get(p.value) if p else None
    ok = False
    if url:
        sm = re.search(r"product\.([a-z0-9-]+)-\d{8,14}\.html$", url)
        stoks = set(TOK.findall(sm.group(1))) if sm else set()
        contain = len(dtoks & stoks) / max(1, len(dtoks))
        ok = contain >= 0.5
    if not ok:
        scored = []
        for stoks, val, u in by_name:
            inter = len(dtoks & stoks)
            c = inter / max(1, len(dtoks))
            pr = inter / max(1, len(stoks))
            scored.append((0 if c == 0 else 2 * c * pr / (c + pr), val, u))
        scored.sort(reverse=True)
        top = [x for x in scored if x[0] >= 0.6]
        cand = f"{top[0][1]} ({top[0][2].rsplit('/',1)[-1][:40]})" if top else "none"
        print(f"  MISMATCH {r['code']} upc={upc!r} {desc[:40]!r}"
              f" -> best: {cand}")
        mismatch += 1
print(f"  rows failing verification: {mismatch}")
print("67_restore_and_audit: OK")
