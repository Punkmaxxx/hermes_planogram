# ruff: noqa
#!/usr/bin/env python3
"""Batch A: unique partial index on product.upc, PLACEMENT_LOCKED error code
(routes + tests), models.py applied_at sanity, duplicate-UPC precheck."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


def swap(rel: str, old: str, new: str, label: str) -> None:
    text = load(rel)
    if old not in text and new in text:
        print(f"  skip (already applied): {label}")
        return
    if text.count(old) != 1:
        print(f"  WARN (anchor x{text.count(old)}): {label} — paste {rel}")
        return
    save(rel, text.replace(old, new))
    print(f"  applied: {label}")


print("== precheck: no duplicate UPCs in the DB ==")
con = sqlite3.connect(ROOT / "planogram.db")
dupes = con.execute(
    "SELECT upc, COUNT(*) c FROM product WHERE upc != ''"
    " GROUP BY upc HAVING c > 1").fetchall()
if dupes:
    sys.exit(f"ABORT: {len(dupes)} duplicate UPCs remain — run the dedupe first")
print("  clean: unique index will build")

print("== migration 003 ==")
mig = ROOT / "migrations/003_unique_upc.sql"
if not mig.exists():
    mig.write_text(
        "-- unique item barcodes; blanks exempt (34 documented queued rows)\n"
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_product_upc\n"
        "  ON product(upc) WHERE upc IS NOT NULL AND upc != '';\n"
    )
    print("  wrote: migrations/003_unique_upc.sql")

print("== errors.py: PLACEMENT_LOCKED ==")
swap("src/planogram/errors.py",
     'class HardRuleViolation(PlanogramError):\n'
     '    code, status = "HARD_RULE_VIOLATION", 409\n',
     'class PlacementLocked(PlanogramError):\n'
     '    code, status = "PLACEMENT_LOCKED", 409\n\n\n'
     'class HardRuleViolation(PlanogramError):\n'
     '    code, status = "HARD_RULE_VIOLATION", 409\n',
     "A12 PlacementLocked error")

print("== routes.py: raise it in patch/move ==")
swap("src/planogram/api/routes.py",
     "    PlacementLocked,\n    ProposalAlreadyApplied,\n",
     "    ProposalAlreadyApplied,\n",
     "noop-guard") if False else None
swap("src/planogram/api/routes.py",
     "    ProposalAlreadyApplied,\n",
     "    PlacementLocked,\n    ProposalAlreadyApplied,\n",
     "A12 routes import")
swap("src/planogram/api/routes.py",
     '        raise FacingsOutOfRange("placement is locked; unlock before editing")\n',
     '        raise PlacementLocked("placement is locked; unlock before editing")\n',
     "A12 patch_placement raises PlacementLocked")
swap("src/planogram/api/routes.py",
     '        raise FacingsOutOfRange("placement is locked; unlock before moving")\n',
     '        raise PlacementLocked("placement is locked; unlock before moving")\n',
     "A12 move_placement raises PlacementLocked")

print("== models.py: applied_at sanity ==")
models = load("src/planogram/models.py")
n = models.count("applied_at")
print(f"  applied_at occurrences: {n} ({'clean' if n == 1 else 'DUPLICATE — paste models.py'})")

print("== tests: align the locked-move assertion to the new code ==")
swap("tests/test_move_locked.py",
     '    assert r.status_code == 422, r.text\n'
     '    assert r.json()["code"] == "FACINGS_OUT_OF_RANGE"\n',
     '    assert r.status_code == 409, r.text\n'
     '    assert r.json()["code"] == "PLACEMENT_LOCKED"\n',
     "test aligned to PLACEMENT_LOCKED")

(ROOT / "tests/test_placement_locked.py").exists() or (ROOT / "tests/test_placement_locked.py").write_text(
    '"""A12: locked placements refuse edits and moves with PLACEMENT_LOCKED."""\n'
    "\n"
    "\n"
    "def test_patch_locked_refuses(api, product, shelf):\n"
    "    _, sh = shelf\n"
    "    r = api.post(f\"/api/v1/shelves/{sh['id']}/placements\",\n"
    "                 json={\"product_id\": product.id, \"x_mm\": 0})\n"
    "    assert r.status_code == 201, r.text\n"
    "    api.patch(\"/api/v1/placements/1\", json={\"locked\": True})\n"
    "    r = api.patch(\"/api/v1/placements/1\", json={\"facings\": 2})\n"
    "    assert r.status_code == 409, r.text\n"
    "    assert r.json()[\"code\"] == \"PLACEMENT_LOCKED\"\n"
    "\n"
    "\n"
    "def test_move_locked_refuses(api, product, shelf):\n"
    "    _, sh = shelf\n"
    "    api.post(f\"/api/v1/shelves/{sh['id']}/placements\",\n"
    "             json={\"product_id\": product.id, \"x_mm\": 0})\n"
    "    api.patch(\"/api/v1/placements/1\", json={\"locked\": True})\n"
    "    r = api.post(\"/api/v1/placements/1/move\", json={\"delta\": 1})\n"
    "    assert r.status_code == 409, r.text\n"
    "    assert r.json()[\"code\"] == \"PLACEMENT_LOCKED\"\n"
)
print("  wrote: tests/test_placement_locked.py")
print("80_batch_a: OK")
