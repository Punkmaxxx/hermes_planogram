# ruff: noqa
#!/usr/bin/env python3
"""F1-F5 exact-match patches. Idempotent. Soft on anchors the WIP may own."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MISSING: list[str] = []


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


def swap(rel: str, old: str, new: str, label: str, soft: bool = False) -> None:
    text = load(rel)
    if old not in text and new in text:
        print(f"  skip (already applied): {label}")
        return
    n = text.count(old)
    if n != 1:
        msg = f"ABORT: {label}: anchor matched {n} times in {rel} (expected 1)."
        if soft:
            print(f"  MISSING ANCHOR (needs manual review): {label} [{rel}]")
            MISSING.append(label)
            return
        sys.exit(msg)
    save(rel, text.replace(old, new))
    print(f"  applied: {label}")


# F1: the bad-indicator vector must be 14 digits, not 13.
p = "tests/test_upc.py"
if (ROOT / p).exists():
    t = load(p)
    if "24256301877124" in t:
        print("  skip (already applied): F1 upc test vector")
    elif t.count("2425630187712") == 1:
        save(p, t.replace("2425630187712", "24256301877124"))
        print("  applied: F1 upc test vector -> 14-digit bad indicator")
    else:
        print("  WARN: F1 anchor count unexpected; left untouched")
else:
    print("  WARN: tests/test_upc.py not found")

swap("src/planogram/schemas.py",
     "depth_mm: int = Field(default=600, ge=80, le=900)",
     "depth_mm: int = Field(default=450, ge=80, le=900)",
     "F2 ShelfIn.depth_mm default 600 -> 450")

# Soft: the branch WIP has its own versions of these; apply only if absent.
swap("src/planogram/api/routes.py",
     "    for p in placements_of(db, shelf_id):\n"
     "        db.delete(p)\n"
     "    db.delete(shelf)",
     "    for p in placements_of(db, shelf_id):\n"
     "        db.delete(p)\n"
     "    for row in db.exec(select(ProposalRow).where(ProposalRow.shelf_id == shelf_id)).all():\n"
     "        db.delete(row)\n"
     "    db.delete(shelf)",
     "F3 delete_shelf removes its ProposalRows", soft=True)

swap("src/planogram/export.py",
     '</tbody></table>""")',
     '</tbody></table>""", autoescape=True)',
     "F4 pack_html template autoescape=True", soft=True)

swap("src/planogram/seed.py",
     "    if len(value) == 12 and value.isdigit() and value[-1] == gtin_check(value[:11])[-1]:\n"
     "        return value",
     "    if len(value) == 12 and value.isdigit():\n"
     "        if value[-1] == gtin_check(value[:11])[-1]:\n"
     "            return value\n"
     "        raise CatalogueError(f\"bad UPC check digit {value!r}\")",
     "F5 seed _clean_upc explicit check-digit error", soft=True)

if MISSING:
    print("01_fix_trivial: DONE WITH GAPS -> " + "; ".join(MISSING))
else:
    print("01_fix_trivial: OK")
