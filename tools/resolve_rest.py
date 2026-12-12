# ruff: noqa
#!/usr/bin/env python3
"""Repoint remaining fabricated/mangled UPCs by description. Dry unless --go."""
from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GO = "--go" in sys.argv
spec = importlib.util.spec_from_file_location("w", ROOT / "tools" / "woodstock.py")
w = importlib.util.module_from_spec(spec)
sys.argv = ["w"]
spec.loader.exec_module(w)

index = {w.base(n): w.key(g) for _, g, n in w.parse_index(w.load_index())}

con = sqlite3.connect(ROOT / "planogram.db")
rows = con.execute(
    "SELECT id, code, upc, description FROM product WHERE brand='Woodstock'"
).fetchall()
owner = {}
for pid, code, upc, _ in rows:
    owner.setdefault(w.key(upc or ""), pid)

repoint, merge, leave = [], [], []
for pid, code, upc, desc in rows:
    want = index.get(w.base(desc or ""))
    if not want or w.key(upc or "") == want:
        continue
    holder = owner.get(want)
    if holder and holder != pid:
        merge.append((pid, code, holder, want))
    else:
        repoint.append((pid, code, want))

print(f"{len(repoint)} to repoint, {len(merge)} duplicates to merge, "
      f"{len(rows) - len(repoint) - len(merge)} left alone")

if not GO:
    print("dry run — re-run with --go")
    raise SystemExit(0)

for pid, code, want in repoint:
    con.execute("UPDATE product SET upc=? WHERE id=?", (want, pid))
    print(f"  {code} -> {want}")
for pid, code, holder, want in merge:
    con.execute("UPDATE placement SET product_id=? WHERE product_id=?", (holder, pid))
    con.execute("DELETE FROM product WHERE id=?", (pid,))
    print(f"  {code} merged into id {holder} ({want})")
con.commit()
print(f"done: {len(repoint)} repointed, {len(merge)} merged")