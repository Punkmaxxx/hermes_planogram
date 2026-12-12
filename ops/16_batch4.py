# ruff: noqa
#!/usr/bin/env python3
"""Batch 4: share-cap existing width, patch_shelf warnings, locked-move."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPLIED: set[str] = set()


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


def swap(rel: str, old: str, new: str, label: str, expect: int = 1) -> bool:
    text = load(rel)
    if old not in text and new in text:
        print(f"  skip (already applied): {label}")
        APPLIED.add(label.split()[0])
        return True
    n = text.count(old)
    if n != expect:
        print(f"  WARN (anchor x{n}, skipped): {label} — paste {rel}")
        return False
    save(rel, text.replace(old, new))
    print(f"  applied: {label}")
    APPLIED.add(label.split()[0])
    return True


print("== fix 1: share cap counts existing placements ==")
swap("src/planogram/autofill.py",
     "    rules: list[Rule],\n    randomness: float = 0.0,\n",
     "    rules: list[Rule],\n    brand_widths: dict[str, int] | None = None,\n"
     "    randomness: float = 0.0,\n",
     "B1 propose brand_widths param")
swap("src/planogram/autofill.py",
     "    brand_used: dict[str, int] = {}\n",
     "    # a part-full shelf counts toward the cap: seed with existing widths\n"
     "    brand_used: dict[str, int] = dict(brand_widths or {})\n",
     "B1 propose seeds brand_used")

routes = load("src/planogram/api/routes.py")
if "brand_widths" in routes and "brand_widths=brand_widths" in routes:
    print("  skip (already applied): B1 autofill_shelf wiring")
else:
    i = routes.find("def autofill_shelf")
    j = routes.find("    proposal = autofill.propose(", i)
    if i == -1 or j == -1:
        print("  WARN: autofill_shelf anchors drifted — paste routes.py")
    else:
        block = (
            "    brand_widths: dict[str, int] = {}\n"
            "    for p in placements_of(db, shelf_id):\n"
            "        prod = product_or_404(db, p.product_id)\n"
            "        w = extent(p.orientation, prod.width_mm, prod.depth_mm)"
            " * p.facings\n"
            "        brand_widths[prod.brand] = brand_widths.get(prod.brand, 0) + w\n"
        )
        routes = routes[:j] + block + routes[j:]
        k = routes.find("        rules=rules(db),\n", j)
        if k == -1:
            print("  WARN: propose call anchor drifted — paste routes.py")
        else:
            end = k + len("        rules=rules(db),\n")
            routes = routes[:end] + "        brand_widths=brand_widths,\n" + routes[end:]
            save("src/planogram/api/routes.py", routes)
            print("  applied: B1 autofill_shelf wiring")
            APPLIED.add("B1")

if "B1" in APPLIED:
    (ROOT / "tests/test_share_cap.py").write_text(
        '"""B1: existing placements count toward brand_share_cap."""\n'
        "from planogram.autofill import Candidate, propose\n"
        "from planogram.rules import Rule\n"
        "\n"
        "LIMITS = dict(shelf_width_mm=1200, shelf_depth_mm=450, band_mm=300,\n"
        "              load_headroom_g=20_000, existing=[])\n"
        "\n"
        "\n"
        "def cand(i, brand, vel=30.0):\n"
        "    return Candidate(i, brand, 75, 110, 75, 430, vel, 0.2)\n"
        "\n"
        "\n"
        "def test_existing_brand_width_counts_toward_cap():\n"
        "    out = propose(candidates=[cand(1, \"A\"), cand(2, \"B\")],\n"
        "                  rules=[Rule(\"brand_share_cap\", \"soft\", 40)],\n"
        "                  brand_widths={\"A\": 700}, **LIMITS)\n"
        "    caps = [r for r in out.rejected if \"cap\" in r.reason]\n"
        "    assert [r.product_id for r in caps] == [1]\n"
        "    assert [i.product_id for i in out.items] == [2]\n"
        "\n"
        "\n"
        "def test_no_existing_width_keeps_old_behaviour():\n"
        "    out = propose(candidates=[cand(1, \"A\"), cand(2, \"B\")],\n"
        "                  rules=[Rule(\"brand_share_cap\", \"soft\", 40)],\n"
        "                  brand_widths=None, **LIMITS)\n"
        "    assert [i.product_id for i in out.items] == [1, 2]\n"
    )
    print("  wrote: tests/test_share_cap.py")

print("== fix 2: patch_shelf revalidation warnings ==")
swap("src/planogram/api/routes.py",
     "    for key, value in data.items():\n"
     "        setattr(shelf, key, value)\n"
     "    db.add(shelf)\n"
     "    db.commit()\n"
     "    db.refresh(shelf)\n"
     '    return {"id": shelf.id, "elevation_mm": shelf.elevation_mm,\n'
     '            "depth_mm": shelf.depth_mm, "load_g": shelf.load_g}\n',
     "    for key, value in data.items():\n"
     "        setattr(shelf, key, value)\n"
     "    warnings: list[str] = []\n"
     "    for p in placements_of(db, shelf_id):\n"
     "        prod = product_or_404(db, p.product_id)\n"
     "        if depth_used(p.orientation, prod.width_mm, prod.depth_mm)"
     " > shelf.depth_mm:\n"
     '            warnings.append(f"{prod.code} no longer fits depth'
     ' {shelf.depth_mm}")\n'
     "        if prod.height_mm * p.stack > band_of(db, shelf):\n"
     '            warnings.append(f"{prod.code} stack {p.stack} exceeds band")\n'
     "    if load_of(db, shelf) > shelf.load_g:\n"
     '        warnings.append("shelf load exceeds new rating")\n'
     "    db.add(shelf)\n"
     "    db.commit()\n"
     "    db.refresh(shelf)\n"
     '    return {"id": shelf.id, "elevation_mm": shelf.elevation_mm,\n'
     '            "depth_mm": shelf.depth_mm, "load_g": shelf.load_g,\n'
     '            "warnings": warnings}\n',
     "B2 patch_shelf warnings") and APPLIED.add("B2")

if "B2" in APPLIED:
    (ROOT / "tests/test_shelf_patch_warnings.py").write_text(
        '"""B2: lowering depth/load surfaces warnings, not silent invalidation."""\n'
        "\n"
        "\n"
        "def test_patch_shelf_warns_on_invalidated_depth(client, shelf, db):\n"
        "    from planogram.models import Product\n"
        "    _, sh = shelf\n"
        "    deep = Product(code=\"D2\", upc=\"0\", brand=\"X\", description=\"d\",\n"
        "                   category=\"c\", width_mm=80, height_mm=100, depth_mm=100,\n"
        "                   weight_g=100)\n"
        "    db.add(deep)\n"
        "    db.commit()\n"
        "    db.refresh(deep)\n"
        "    r = client.post(f\"/api/v1/shelves/{sh['id']}/placements\",\n"
        "                    json={\"product_id\": deep.id, \"x_mm\": 0})\n"
        "    assert r.status_code == 201, r.text\n"
        "    r = client.patch(f\"/api/v1/shelves/{sh['id']}\", json={\"depth_mm\": 80})\n"
        "    assert r.status_code == 200, r.text\n"
        "    assert any(\"no longer fits\" in w for w in r.json()[\"warnings\"])\n"
        "\n"
        "\n"
        "def test_patch_shelf_warns_when_load_rating_drops(client, product, shelf):\n"
        "    _, sh = shelf\n"
        "    for x in (0, 200, 400):\n"
        "        client.post(f\"/api/v1/shelves/{sh['id']}/placements\",\n"
        "                    json={\"product_id\": product.id, \"x_mm\": x})\n"
        "    r = client.patch(f\"/api/v1/shelves/{sh['id']}\", json={\"load_g\": 5000})\n"
        "    assert r.status_code == 200, r.text\n"
        "    assert any(\"load\" in w for w in r.json()[\"warnings\"])\n"
    )
    print("  wrote: tests/test_shelf_patch_warnings.py")

print("== fix 3: move_placement honours locked rows ==")
swap("src/planogram/api/routes.py",
     "    if body.before_id is not None:\n",
     "    if p.locked:\n"
     '        raise FacingsOutOfRange("placement is locked; unlock before moving")\n'
     "    if body.before_id is not None:\n",
     "B3 refuse to move a locked placement")
swap("src/planogram/api/routes.py",
     "    rows.pop(index)\n"
     "    rows.insert(new_index, p)\n"
     "\n"
     "    cursor = 0\n"
     "    for r in rows:\n"
     "        r.x_mm = cursor\n"
     "        cursor += widths[r.id]\n"
     "        db.add(r)\n",
     "    rows.pop(index)\n"
     "    rows.insert(new_index, p)\n"
     "\n"
     "    # locked rows are fixed obstacles; unlocked rows pack the gaps in order\n"
     "    locked_ids = {r.id for r in rows if r.locked}\n"
     "    locked_spans = sorted((r.x_mm, r.x_mm + widths[r.id])\n"
     "                          for r in rows if r.locked)\n"
     "    free: list[tuple[int, int]] = []\n"
     "    cursor = 0\n"
     "    for start, end in locked_spans:\n"
     "        if start > cursor:\n"
     "            free.append((cursor, start))\n"
     "        cursor = max(cursor, end)\n"
     "    if cursor < fixture.width_mm:\n"
     "        free.append((cursor, fixture.width_mm))\n"
     "    gi = 0\n"
     "    for r in rows:\n"
     "        if r.id in locked_ids:\n"
     "            continue\n"
     "        w = widths[r.id]\n"
     "        while gi < len(free) and free[gi][1] - free[gi][0] < w:\n"
     "            gi += 1\n"
     "        if gi >= len(free):\n"
     "            raise InsufficientWidth(fixture.width_mm, w)\n"
     "        r.x_mm = free[gi][0]\n"
     "        free[gi] = (free[gi][0] + w, free[gi][1])\n"
     "    for r in rows:\n"
     "        db.add(r)\n",
     "B3 locked-aware repack")

(ROOT / "tests/test_move_locked.py").write_text(
    '"""B3: locked rows stay put; unlocked rows pack around them."""\n'
    "\n"
    "\n"
    "def test_move_preserves_locked_rows(client, product, shelf):\n"
    "    _, sh = shelf\n"
    "    for x in (0, 155, 310):\n"
    "        r = client.post(f\"/api/v1/shelves/{sh['id']}/placements\",\n"
    "                        json={\"product_id\": product.id, \"x_mm\": x})\n"
    "        assert r.status_code == 201, r.text\n"
    "    lock = client.patch(\"/api/v1/placements/2\", json={\"locked\": True})\n"
    "    assert lock.status_code == 200, lock.text\n"
    "    moved = client.post(\"/api/v1/placements/1/move\", json={\"delta\": 2})\n"
    "    assert moved.status_code == 200, moved.text\n"
    "    fx_id = shelf[0][\"id\"]\n"
    "    layout = client.get(f\"/api/v1/fixtures/{fx_id}/layout\").json()\n"
    "    xs = {p[\"id\"]: p[\"x_mm\"] for p in layout[\"shelves\"][0][\"placements\"]}\n"
    "    assert xs[2] == 155  # locked row never moved\n"
    "    assert xs[3] == 0    # C packs the left gap\n"
    "    assert xs[1] == 310  # A lands after the locked row\n"
    "\n"
    "\n"
    "def test_move_refuses_locked_placement(client, product, shelf):\n"
    "    client.post(f\"/api/v1/shelves/{shelf[1]['id']}/placements\",\n"
    "                json={\"product_id\": product.id, \"x_mm\": 0})\n"
    "    client.patch(\"/api/v1/placements/1\", json={\"locked\": True})\n"
    "    r = client.post(\"/api/v1/placements/1/move\", json={\"delta\": 1})\n"
    "    assert r.status_code == 409, r.text\n"
    "    assert r.json()[\"code\"] == \"FACINGS_OUT_OF_RANGE\"\n"
)
print("  wrote: tests/test_move_locked.py")
print("16_batch4: OK — applied:", sorted(APPLIED))
