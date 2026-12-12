# ruff: noqa
#!/usr/bin/env python3
"""Stackability as data: stack_max column in formats.csv, clamped in autofill
and at the place/patch edge. --fix also clamps violating DB placements."""
from __future__ import annotations

import csv
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--fix" in sys.argv


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


def swap(rel: str, old: str, new: str, label: str) -> None:
    text = load(rel)
    if new in text:
        print(f"  skip (already applied): {label}")
        return
    if text.count(old) != 1:
        print(f"  WARN (anchor x{text.count(old)}): {label} — paste {rel}")
        return
    save(rel, text.replace(old, new))
    print(f"  applied: {label}")


def cap_for(code: str) -> int:
    c = code.strip().lower()
    if c in {"can5", "can10", "can12slim", "can12std", "can15", "can16",
             "canolive"}:
        return 2
    if c in {"jar4", "jar8", "jar12", "jar13", "jar14"}:
        return 2
    return 1


print("== formats.csv: stack_max column ==")
fmtp = ROOT / "data/formats.csv"
rows = list(csv.DictReader(fmtp.open(newline="")))
if rows and "stack_max" in rows[0]:
    print("  skip: column exists")
else:
    fields = list(rows[0].keys()) + ["stack_max"]
    shutil.copy(fmtp, fmtp.with_suffix(".csv.pre-stack"))
    with fmtp.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        for r in rows:
            r["stack_max"] = str(cap_for(r["code"]))
            w.writerow(r)
    caps = {r["code"]: cap_for(r["code"]) for r in rows}
    print(f"  applied: column added; stackable-2 formats: "
          f"{sorted(k for k, v in caps.items() if v == 2)}")

print("== new module: src/planogram/formats.py ==")
fp = ROOT / "src/planogram/formats.py"
if not fp.exists():
    fp.write_text(
        '"""Format preset helpers. stack_max lives in formats.csv (data)."""\n'
        "from __future__ import annotations\n\n"
        "import csv\n"
        "from functools import lru_cache\n"
        "from pathlib import Path\n\n"
        "from .config import settings\n\n\n"
        "@lru_cache\n"
        "def stack_caps() -> dict[str, int]:\n"
        '    """code -> maximum stackable facings-tall; unknown/blank = 1."""\n'
        "    out: dict[str, int] = {}\n"
        "    with Path(settings().formats).open(newline=\"\") as fh:\n"
        "        for row in csv.DictReader(fh):\n"
        '            raw = (row.get("stack_max") or "1").strip()\n'
        "            out[row[\"code\"]] = int(raw) if raw.isdigit() else 1\n"
        "    return out\n"
    )
    print("  wrote: src/planogram/formats.py")
else:
    print("  skip: formats.py exists")

print("== autofill: Candidate.stack_max + clamp ==")
swap("src/planogram/autofill.py",
     "    weight_g: int\n    velocity: float\n    margin: float\n",
     "    weight_g: int\n    velocity: float\n    margin: float\n"
     "    stack_max: int = 1\n",
     "S1 Candidate.stack_max")
swap("src/planogram/autofill.py",
     "        stack = min(stack_cap, max(1, band_mm // c.height_mm))\n",
     "        stack = min(stack_cap, max(1, c.stack_max),\n"
     "                    max(1, band_mm // c.height_mm))\n",
     "S2 propose clamps stack by format")

print("== routes: place/patch edge + autofill wiring ==")
_rt = load("src/planogram/api/routes.py")
if "from ..formats import stack_caps" in _rt:
    print("  skip (already applied): S3 routes import")
else:
    save("src/planogram/api/routes.py",
         _rt.replace("from .. import autofill\n",
                     "from .. import autofill\nfrom ..formats import stack_caps\n", 1))
    print("  applied: S3 routes import")
swap("src/planogram/api/routes.py",
     "    band = band_of(db, shelf)\n"
     "    if prod.height_mm * body.stack > band:\n",
     "    cap = stack_caps().get(prod.format or \"\", 1)\n"
     "    if body.stack > cap:\n"
     "        raise StackExceeded(\n"
     "            f\"{prod.code} format {prod.format!r} stacks at most {cap} high\"\n"
     "        )\n"
     "    band = band_of(db, shelf)\n"
     "    if prod.height_mm * body.stack > band:\n",
     "S4 place() format cap")
swap("src/planogram/api/routes.py",
     "    band = band_of(db, shelf)\n"
     "    if prod.height_mm * stack > band:\n",
     "    cap = stack_caps().get(prod.format or \"\", 1)\n"
     "    if stack > cap:\n"
     "        raise StackExceeded(\n"
     "            f\"{prod.code} format {prod.format!r} stacks at most {cap} high\"\n"
     "        )\n"
     "    band = band_of(db, shelf)\n"
     "    if prod.height_mm * stack > band:\n",
     "S5 patch_placement format cap")
swap("src/planogram/api/routes.py",
     "        autofill.Candidate(p.id or 0, p.brand, p.width_mm, p.height_mm,"
     " p.depth_mm,\n"
     "                           p.weight_g, p.velocity, p.margin)\n",
     "        autofill.Candidate(p.id or 0, p.brand, p.width_mm, p.height_mm,"
     " p.depth_mm,\n"
     "                           p.weight_g, p.velocity, p.margin,\n"
     "                           stack_caps().get(p.format or \"\", 1))\n",
     "S6 autofill_shelf passes stack_max")

print("== DB audit: existing placements over their format cap ==")
con = sqlite3.connect(ROOT / "planogram.db")
caps = {r["code"]: cap_for(r["code"]) for r in rows}
viol = con.execute(
    "SELECT pl.id, p.code, p.format, pl.stack FROM placement pl"
    " JOIN product p ON p.id = pl.product_id").fetchall()
bad = [(i, c, f, s) for i, c, f, s in viol if s > caps.get(f or "", 1)]
print(f"  {len(bad)} placements exceed their format's stack cap")
for i, c, f, s in bad[:25]:
    print(f"    placement {i}: {c} ({f!r}) stack={s} cap={caps.get(f or '', 1)}")
if bad and GO:
    for i, _c, _f, _s in bad:
        con.execute("UPDATE placement SET stack = ? WHERE id = ?",
                    (caps.get(f or "", 1), i))
    con.commit()
    print(f"  --fix: clamped {len(bad)} placements down")
elif bad:
    print("  re-run with --fix to clamp them down (never up)")
con.close()
print("50_stack_rules: OK")
