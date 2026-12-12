# ruff: noqa
#!/usr/bin/env python3
"""sync_catalogue: INSERT path carries dims from formats.csv (updates never do)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
p = ROOT / "tools/sync_catalogue.py"
t = p.read_text()
OLD = "    if code not in db_rows:\n        inserts.append((code, want))\n        continue\n"
NEW = ("    if code not in db_rows:\n"
       "        # new rows need dims to satisfy NOT NULL; updates stay dims-free\n"
       "        w, h, d, wt = fmt[r['format']]\n"
       "        inserts.append((code, {**want, 'width_mm': w, 'height_mm': h,\n"
       "                                'depth_mm': d, 'weight_g': wt}))\n"
       "        continue\n")
if "new rows need dims" in t:
    print("  skip: insert dims already present")
elif OLD in t:
    p.write_text(t.replace(OLD, NEW, 1))
    print("  applied: insert-path dims")
else:
    print("  WARN: anchor not found — paste tools/sync_catalogue.py")
