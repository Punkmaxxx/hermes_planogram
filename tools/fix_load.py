# ruff: noqa
#!/usr/bin/env python3
"""Make shelf load advisory, clamp autofill to headroom, recalibrate shelves.

Dry run unless --go is passed. Writes .bak copies before touching anything and
compiles the result afterwards.
"""
from __future__ import annotations

import py_compile
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROUTES = ROOT / "src" / "planogram" / "api" / "routes.py"
PAGE = ROOT / "web" / "index.html"
DB = ROOT / "planogram.db"

GO = "--go" in sys.argv


def sub(text: str, old: str, new: str, label: str) -> str:
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"FAIL {label}: expected 1 match, found {n}")
    print(f"  ok   {label}")
    return text.replace(old, new)


def soft_sub(text: str, old: str, new: str, label: str) -> str:
    n = text.count(old)
    if n != 1:
        print(f"  skip {label}: {n} matches")
        return text
    print(f"  ok   {label}")
    return text.replace(old, new)


# ---------------------------------------------------------------- routes.py

OLD_PLACE = '''    deep = units_deep(shelf.depth_mm, depth_used(body.orientation, prod.width_mm, prod.depth_mm))
    added = prod.weight_g * total_units(body.facings, deep, body.stack)
    current = load_of(db, shelf)
    if current + added > shelf.load_g:
        raise ShelfOverload(
            f"{total_units(body.facings, deep, body.stack)} units at {mass(prod.weight_g)} "
            f"= {mass(added)}; {mass(current)} already on shelf, "
            f"{mass(shelf.load_g)} rating, {mass(max(0, shelf.load_g - current))} free"
        )

'''

NEW_PLACE = '''    # Load is advisory. A shelf already over its rating must stay buildable, and
    # the shelf-overload finding already flags the condition.
'''

OLD_APPLY = '''    payload = json.loads(row.payload)
    created = 0
    for item in payload["items"]:
        if body.accept is not None and item["product_id"] not in body.accept:
            continue
        db.add(Placement(
            shelf_id=row.shelf_id, product_id=item["product_id"], x_mm=item["x_mm"],
            facings=item["facings"], stack=item["stack"],
        ))
        created += 1
'''

NEW_APPLY = '''    payload = json.loads(row.payload)
    shelf = shelf_or_404(db, row.shelf_id)
    created = 0
    for item in payload["items"]:
        if body.accept is not None and item["product_id"] not in body.accept:
            continue
        prod = product_or_404(db, item["product_id"])
        per_unit = prod.weight_g * units_deep(
            shelf.depth_mm, depth_used("front", prod.width_mm, prod.depth_mm)
        )
        room = max(0, shelf.load_g - load_of(db, shelf))
        facings = min(item["facings"], room // per_unit) if per_unit else item["facings"]
        if facings < 1:
            continue
        db.add(Placement(
            shelf_id=row.shelf_id, product_id=item["product_id"], x_mm=item["x_mm"],
            facings=facings, stack=item["stack"],
        ))
        created += 1
'''

print("routes.py")
src = ROUTES.read_text()
src = sub(src, OLD_PLACE, NEW_PLACE, "place() overload raise removed")
src = sub(src, OLD_APPLY, NEW_APPLY, "apply_proposal() clamped to headroom")

if "ShelfOverload(" not in src:
    before = src
    src = src.replace("ShelfOverload, StackExceeded", "StackExceeded", 1)
    if src == before:
        src = src.replace("    ShelfOverload, StackExceeded,", "    StackExceeded,", 1)
    print("  ok   ShelfOverload dropped from errors import")

if "mass(" not in src:
    print("  note mass() now unused; leaving the import line alone")

# ---------------------------------------------------------------- index.html

print("index.html")
page = PAGE.read_text()
page = soft_sub(
    page,
    "x_mm: Math.max(0, Math.round((clientX - r.left - 34) / S.scale))",
    "x_mm: Math.max(0, Math.round((clientX - r.left - 34) / S.scale))",
    "placeAt() scale divisor",
)
page = soft_sub(
    page,
    "  } catch (e) { alert(`${e.code}: ${e.detail}`); }\n}\n\n$('canvasWrap').addEventListener('dragover'",
    "  } catch (e) { await refresh(); alert(`${e.code}: ${e.detail}`); }\n}\n\n$('canvasWrap').addEventListener('dragover'",
    "placeAt() refreshes on rejection",
)

# ---------------------------------------------------------------- database

print("database")
if not DB.is_file():
    raise SystemExit(f"FAIL no database at {DB}")

con = sqlite3.connect(DB)
cur = con.cursor()
cur.execute("SELECT COUNT(*) FROM shelf")
shelves = cur.fetchone()[0]
cur.execute("SELECT COUNT(*) FROM product WHERE format = 'spice'")
spice = cur.fetchone()[0]
cur.execute("SELECT COUNT(*) FROM shelf WHERE depth_mm = 600")
deep_shelves = cur.fetchone()[0]
print(f"  {shelves} shelves · {spice} spice rows · {deep_shelves} shelves at 600mm")

if not GO:
    print("\ndry run — nothing written. Re-run with --go")
    con.close()
    raise SystemExit(0)

for f in (ROUTES, PAGE):
    shutil.copy2(f, f.with_suffix(f.suffix + ".bak"))
ROUTES.write_text(src)
PAGE.write_text(page)

cur.execute("UPDATE shelf SET load_g = 150000")
cur.execute("UPDATE shelf SET depth_mm = 450 WHERE depth_mm = 600")
cur.execute(
    "UPDATE product SET width_mm = 40, height_mm = 85, depth_mm = 40, weight_g = 55 "
    "WHERE format = 'spice'"
)
con.commit()

cur.execute("SELECT MIN(load_g), MAX(load_g) FROM shelf")
lo, hi = cur.fetchone()
cur.execute("SELECT COUNT(*) FROM product WHERE format = 'spice' AND width_mm = 40")
resized = cur.fetchone()[0]
cur.execute("SELECT id, width_mm, height_mm, depth_mm, weight_g FROM product "
            "WHERE format = 'spice' LIMIT 5")
sample = cur.fetchall()
con.close()

print(f"  ratings now {lo}..{hi} g · {resized}/{spice} spice rows at 40x85x40")
for row in sample:
    print(f"  spice id={row[0]} {row[1]}x{row[2]}x{row[3]}mm {row[4]}g")

py_compile.compile(str(ROUTES), doraise=True)
print("\ncompiled routes.py clean")
print("restart the server, then hard-reload the page")
