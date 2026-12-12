# ruff: noqa
#!/usr/bin/env python3
"""Drag/swap/auto-space: backend endpoints + move de-compaction + editor UI."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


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


# ---------------- backend ----------------
swap("src/planogram/api/routes.py",
     "class MoveIn(BaseModel):",
     'class SwapIn(BaseModel):\n    other_id: int\n\n\nclass MoveIn(BaseModel):',
     "D1 SwapIn model")

swap("src/planogram/api/routes.py",
     '    db.add(p)\n    db.commit()\n    return {"moved": 1, "index": new_index}\n',
     '    # place the moved item after its new predecessor; never compact the shelf\n'
     '    rows.pop(index)\n'
     "    rows.insert(new_index, p)\n"
     "    prev = rows[new_index - 1] if new_index > 0 else None\n"
     "    target = (prev.x_mm + widths[prev.id]) if prev is not None else 0\n"
     "    target = max(0, min(target, fixture.width_mm - widths[p.id]))\n"
     "    succ = rows[new_index + 1] if new_index + 1 < len(rows) else None\n"
     "    shift = 0\n"
     "    if succ is not None and succ.x_mm < target + widths[p.id]:\n"
     "        shift = target + widths[p.id] - succ.x_mm\n"
     "    p.x_mm = target\n"
     "    if shift:\n"
     "        for r in rows:\n"
     "            if r.id != p.id and r.x_mm >= succ.x_mm:\n"
     "                r.x_mm += shift\n"
     "                db.add(r)\n"
     "    db.add(p)\n"
     "    db.commit()\n"
     '    return {"moved": 1, "index": new_index}\n',
     "D2 move preserves gaps")

ENDPOINTS = '''

@router.post("/placements/{placement_id}/swap")
def swap_placements(
    placement_id: int, body: SwapIn, db: Session = Depends(db_dep)
) -> dict:
    """Exchange x positions of two placements on the same shelf."""
    a = db.get(Placement, placement_id)
    if a is None:
        raise NotFound(f"placement {placement_id} not found")
    b = db.get(Placement, body.other_id)
    if b is None:
        raise NotFound(f"placement {body.other_id} not found")
    if a.shelf_id != b.shelf_id:
        raise ValidationFailure("swap requires both placements on the same shelf")
    shelf = shelf_or_404(db, a.shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    if a.locked or b.locked:
        raise PlacementLocked("unlock before swapping")
    a.x_mm, b.x_mm = b.x_mm, a.x_mm
    _invalidate(fixture, db)
    db.add(a)
    db.add(b)
    db.commit()
    return {"swapped": 1}


@router.post("/shelves/{shelf_id}/auto-space")
def auto_space(shelf_id: int, db: Session = Depends(db_dep)) -> dict:
    """Justify: equal gaps between items and equal margins at the edges.
    Locked placements stay put and act as fixed obstacles."""
    shelf = shelf_or_404(db, shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    placements = sorted(placements_of(db, shelf_id), key=lambda p: p.x_mm)
    if not placements:
        return {"spaced": 0}
    entries = []
    for p in placements:
        prod = product_or_404(db, p.product_id)
        w = extent(p.orientation, prod.width_mm, prod.depth_mm) * p.facings
        entries.append((p, w))
    locked = sorted((p.x_mm, p.x_mm + w) for p, w in entries if p.locked)
    intervals, cur = [], 0
    for s, e in locked:
        if s > cur:
            intervals.append((cur, s))
        cur = max(cur, e)
    if cur < fixture.width_mm:
        intervals.append((cur, fixture.width_mm))
    buckets: dict[int, list] = {k: [] for k in range(len(intervals))}
    for p, w in entries:
        if p.locked:
            continue
        center = p.x_mm + w / 2
        k = next((i for i, (a, b) in enumerate(intervals) if a <= center < b),
                 len(intervals) - 1)
        buckets[k].append((p, w))
    spaced = 0
    for k, (a, b) in enumerate(intervals):
        items = sorted(buckets[k], key=lambda x: x[0].x_mm)
        total = sum(w for _p, w in items)
        free = (b - a) - total
        gap = free / (len(items) + 1) if free >= 0 and items else 0
        x = a + gap
        for p, w in items:
            p.x_mm = round(x)
            x += w + gap
            db.add(p)
            spaced += 1
    _invalidate(fixture, db)
    db.commit()
    return {"spaced": spaced}

'''
swap("src/planogram/api/routes.py",
     '    db.commit()\n    return {"moved": 1, "index": new_index}\n',
     '    db.commit()\n    return {"moved": 1, "index": new_index}\n' + ENDPOINTS,
     "D3 swap + auto-space endpoints")

# ---------------- editor ----------------
swap("web/index.html",
     '<button id="addGap" disabled>Add gap</button>',
     '<button id="addGap" disabled>Add gap</button>\n'
     '  <button id="autoSpace" disabled>Auto space</button>',
     "D4 toolbar button")
swap("web/index.html",
     "  $('autofill').disabled = !S.shelf;\n",
     "  $('autofill').disabled = !S.shelf;\n  $('autoSpace').disabled = !S.shelf;\n",
     "D5 button wiring")

OLD_UP = """  const over = placementAt(e.clientX);
  if (over && over.id !== d.id) {
    try { await api(`/placements/${d.id}/move`, json('POST', {before_id: over.id})); await refresh(); }
    catch (err) { alert(`${err.code}: ${err.detail}`); }
    return;
  }
  try { await api(`/placements/${d.id}`, json('PATCH', {x_mm:x})); await refresh(); }
  catch (err) { /* drop had nowhere to snap */ }
});"""
NEW_UP = """  clearSwapHighlight();
  const sh = S.layout && S.layout.shelves.find(s => s.id === S.shelf);
  const hit = sh ? spanAt(sh, x, d.id) : null;
  try {
    if (hit) {
      await api(`/placements/${d.id}/swap`, json('POST', {other_id: hit.id}));
    } else {
      const next = sh.placements.filter(p => p.id !== d.id && p.x_mm >= x)
        .sort((a, b) => a.x_mm - b.x_mm)[0];
      if (next) await api(`/placements/${d.id}/move`, json('POST', {before_id: next.id}));
      else await api(`/placements/${d.id}/move`, json('POST', {delta: 999}));
    }
    await refresh();
  } catch (err) { alert(`${err.code}: ${err.detail}`); }
});

function spanAt(sh, x, excludeId) {
  for (const p of sh.placements) {
    if (p.id === excludeId) continue;
    if (x >= p.x_mm && x < p.x_mm + p.extent_mm) return p;
  }
  return null;
}

let swapHi = null;
function setSwapHighlight(pid) {
  const svg = $('stage').querySelector('svg');
  if (swapHi !== null && svg) {
    const el = svg.querySelector(`[data-pid="${swapHi}"]`);
    if (el) { el.setAttribute('stroke', ''); el.removeAttribute('stroke-width'); }
    swapHi = null;
  }
  if (pid !== null && svg) {
    const el = svg.querySelector(`[data-pid="${pid}"]`);
    if (el) { el.setAttribute('stroke', '#f59e0b'); el.setAttribute('stroke-width', '3'); }
    swapHi = pid;
  }
}"""
swap("web/index.html", OLD_UP, NEW_UP, "D6 drop semantics: swap / insert / edge")

swap("web/index.html",
     "  if (drag.moved) drawGhost(e.clientX);\n",
     "  if (drag.moved) {\n"
     "    drawGhost(e.clientX);\n"
     "    const sh = S.layout && S.layout.shelves.find(s => s.id === S.shelf);\n"
     "    const hx = stageX(e.clientX);\n"
     "    const hit = sh && hx !== null ? spanAt(sh, hx, drag.id) : null;\n"
     "    setSwapHighlight(hit ? hit.id : null);\n"
     "  }\n",
     "D7 hover highlight")

swap("web/index.html",
     "$('approve').onclick = async () => {",
     "$('autoSpace').onclick = async () => {\n"
     "  if (!S.shelf) return;\n"
     "  try { await api(`/shelves/${S.shelf}/auto-space`, {method:'POST'}); await refresh(); }\n"
     "  catch (e) { alert(`${e.code}: ${e.detail}`); }\n"
     "};\n"
     "$('approve').onclick = async () => {",
     "D8 auto-space handler")

(ROOT / "tests/test_swap_space.py").write_text(
    '"""Drag semantics: swap, gap-preserving move, auto-space with locked obstacles."""\n'
    "\n"
    "\n"
    "def _place(client, sh, pid, x):\n"
    "    r = client.post(f\"/api/v1/shelves/{sh['id']}/placements\",\n"
    "                    json={\"product_id\": pid, \"x_mm\": x})\n"
    "    assert r.status_code == 201, r.text\n"
    "    return r.json()\n"
    "\n"
    "\n"
    "def _xs(client, fid):\n"
    "    layout = client.get(f\"/api/v1/fixtures/{fid}/layout\").json()\n"
    "    return {p[\"id\"]: p[\"x_mm\"] for p in layout[\"shelves\"][0][\"placements\"]}\n"
    "\n"
    "\n"
    "def test_swap_exchanges_positions(client, product, shelf, db):\n"
    "    from planogram.models import Product\n"
    "    b = Product(code=\"T002\", upc=\"0\", brand=\"B2\", description=\"d2\",\n"
    "                category=\"c\", width_mm=100, height_mm=100, depth_mm=50,\n"
    "                weight_g=100)\n"
    "    db.add(b)\n"
    "    db.commit()\n"
    "    db.refresh(b)\n"
    "    _, sh = shelf\n"
    "    a = _place(client, sh, product.id, 0)\n"
    "    c = _place(client, sh, b.id, 300)\n"
    "    r = client.post(f\"/api/v1/placements/{a['id']}/swap\",\n"
    "                    json={\"other_id\": c[\"id\"]})\n"
    "    assert r.status_code == 200, r.text\n"
    "    xs = _xs(client, shelf[0][\"id\"])\n"
    "    assert xs[a[\"id\"]] == 300 and xs[c[\"id\"]] == 0\n"
    "\n"
    "\n"
    "def test_swap_locked_is_409(client, product, shelf, db):\n"
    "    from planogram.models import Product\n"
    "    b = Product(code=\"T003\", upc=\"0\", brand=\"B2\", description=\"d3\",\n"
    "                category=\"c\", width_mm=100, height_mm=100, depth_mm=50,\n"
    "                weight_g=100)\n"
    "    db.add(b)\n"
    "    db.commit()\n"
    "    db.refresh(b)\n"
    "    _, sh = shelf\n"
    "    a = _place(client, sh, product.id, 0)\n"
    "    c = _place(client, sh, b.id, 300)\n"
    "    client.patch(f\"/api/v1/placements/{c['id']}\", json={\"locked\": True})\n"
    "    r = client.post(f\"/api/v1/placements/{a['id']}/swap\",\n"
    "                    json={\"other_id\": c[\"id\"]})\n"
    "    assert r.status_code == 409, r.text\n"
    "    assert r.json()[\"code\"] == \"PLACEMENT_LOCKED\"\n"
    "\n"
    "\n"
    "def test_move_preserves_gaps(client, product, shelf, db):\n"
    "    from planogram.models import Product\n"
    "    b = Product(code=\"T004\", upc=\"0\", brand=\"B2\", description=\"d4\",\n"
    "                category=\"c\", width_mm=100, height_mm=100, depth_mm=50,\n"
    "                weight_g=100)\n"
    "    db.add(b)\n"
    "    db.commit()\n"
    "    db.refresh(b)\n"
    "    _, sh = shelf\n"
    "    a = _place(client, sh, product.id, 0)\n"
    "    c = _place(client, sh, b.id, 400)\n"
    "    r = client.post(f\"/api/v1/placements/{a['id']}/move\",\n"
    "                    json={\"delta\": 999})\n"
    "    assert r.status_code == 200, r.text\n"
    "    xs = _xs(client, shelf[0][\"id\"])\n"
    "    assert xs[c[\"id\"]] == 400          # neighbours never move\n"
    "    assert xs[a[\"id\"]] >= 400 + 100    # landed after c, gap preserved\n"
    "\n"
    "\n"
    "def test_auto_space_justifies(client, product, shelf):\n"
    "    _, sh = shelf\n"
    "    _place(client, sh, product.id, 0)\n"
    "    _place(client, sh, product.id, 30)\n"
    "    r = client.post(f\"/api/v1/shelves/{sh['id']}/auto-space\")\n"
    "    assert r.status_code == 200, r.text\n"
    "    xs = sorted(_xs(client, shelf[0][\"id\"]).values())\n"
    "    gap1 = xs[0]\n"
    "    gap2 = xs[1] - (xs[0] + 155)\n"
    "    gap3 = 1200 - (xs[1] + 155)\n"
    "    assert abs(gap1 - gap2) <= 2 and abs(gap2 - gap3) <= 2\n"
    "\n"
    "\n"
    "def test_auto_space_respects_locked(client, product, shelf):\n"
    "    _, sh = shelf\n"
    "    a = _place(client, sh, product.id, 0)\n"
    "    client.patch(f\"/api/v1/placements/{a['id']}\", json={\"locked\": True})\n"
    "    _place(client, sh, product.id, 900)\n"
    "    r = client.post(f\"/api/v1/shelves/{sh['id']}/auto-space\")\n"
    "    assert r.status_code == 200, r.text\n"
    "    xs = _xs(client, shelf[0][\"id\"])\n"
    "    assert xs[a[\"id\"]] == 0            # locked row never moves\n"
)
print("87_drag_space: OK")
