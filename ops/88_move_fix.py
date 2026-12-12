#!/usr/bin/env python3
"""Replace locked-aware packing (which destroys gaps) with gap-preserving
moves: the moved item goes after its new predecessor, everything else stays."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROUTES = ROOT / "src/planogram/api/routes.py"
text = ROUTES.read_text()

OLD = (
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
    "        db.add(r)\n"
    "    _invalidate(fixture, db)\n"
    "    db.commit()\n"
    '    return {"moved": 1, "index": new_index}\n'
)
NEW = (
    "    rows.pop(index)\n"
    "    rows.insert(new_index, p)\n"
    "\n"
    "    # gap-preserving: all other items stay at their exact x_mm;\n"
    "    # the moved item goes after its new predecessor in the order\n"
    "    prev = rows[new_index - 1] if new_index > 0 else None\n"
    "    target = (prev.x_mm + widths[prev.id]) if prev is not None else 0\n"
    "    target = max(0, min(target, fixture.width_mm - widths[p.id]))\n"
    "\n"
    "    # cascade: push overlapping items right, preserving their relative gaps\n"
    "    p.x_mm = target\n"
    "    cascade_end = target + widths[p.id]\n"
    "    for r in sorted([r for r in rows if r.id != p.id],\n"
    "                    key=lambda x: x.x_mm):\n"
    "        if r.x_mm < cascade_end and r.x_mm + widths[r.id] > target:\n"
    "            r.x_mm = cascade_end\n"
    "            cascade_end = r.x_mm + widths[r.id]\n"
    "    _invalidate(fixture, db)\n"
    "    db.commit()\n"
    '    return {"moved": 1, "index": new_index}\n'
)

if NEW in text and OLD not in text:
    print("  skip (already applied): D2 move preserves gaps")
elif text.count(OLD) != 1:
    print(f"  WARN: D2 anchor matched {text.count(OLD)} times")
    sys.exit(1)
else:
    ROUTES.write_text(text.replace(OLD, NEW))
    print("  applied: D2 move preserves gaps")
print("88_move_fix: OK")
