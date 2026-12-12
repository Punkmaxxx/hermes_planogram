# ruff: noqa
#!/usr/bin/env python3
"""Read-only audit of the branch WIP. Prints PASS/FAIL/WARN; mutates nothing."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def has(rel: str, needle: str) -> bool:
    p = ROOT / rel
    return p.exists() and needle in p.read_text()


def section(name: str, body: str) -> str:
    m = re.search(rf"def {name}\(.*?(?=\n@router|\ndef |\Z)", body, re.S)
    return m.group(0) if m else ""


def check(label: str, ok: bool, note: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" — {note}" if note else ""))


print("== units (A1 top_stack) ==")
units = (ROOT / "src/planogram/units.py").read_text() if (ROOT / "src/planogram/units.py").exists() else ""
check("depth_used special-cases top_stack", 'if orientation == "top_stack"' in units)
check("units_deep takes orientation", re.search(r"def units_deep\([^)]*orientation", units) is not None)
_i = units.find("def units_deep(")
_j = units.find("\n\ndef ", _i)
if _i != -1:
    print("  [INFO] units_deep body:")
    for _ln in units[_i:_j if _j != -1 else len(units)].splitlines():
        print(f"  | {_ln}")
_body = units[_i:_j if _j != -1 else len(units)] if _i != -1 else ""
_canon = 'if orientation == "top_stack":'
_pos = _body.find(_canon)
_after = _pos != -1 and _body[_pos:].split("\n", 1)[-1].strip().startswith("return 1")
check("units_deep returns 1 for top_stack", _after)


print("== errors / models ==")
errors = (ROOT / "src/planogram/errors.py").read_text()
check("ProposalAlreadyApplied defined once",
      errors.count("class ProposalAlreadyApplied") == 1,
      f"count={errors.count('class ProposalAlreadyApplied')}")
models = (ROOT / "src/planogram/models.py").read_text()
check("applied_at defined once", len(re.findall(r"^\s*applied_at\b", models, re.M)) == 1)
m = re.search(r'status:\s*str\s*=\s*Field\([^)]*?default\s*=\s*"([^"]+)"', models, re.S)
print(f"  [INFO] fixture pre-approval status: {m.group(1) if m else 'NOT FOUND'}")

print("== routes lifecycle ==")
routes = (ROOT / "src/planogram/api/routes.py").read_text()
check("_invalidate defined once", routes.count("def _invalidate") == 1,
      routes.count("def _invalidate") and f"count={routes.count('def _invalidate')}" or "")
sig = re.search(r"def _invalidate\(([^)]*)\)", routes)
print(f"  [INFO] _invalidate signature: ({sig.group(1)})" if sig else "  [INFO] no _invalidate")
calls = re.findall(r"_invalidate\(([^)]*)\)", routes)
odd = [c for c in calls if not c.strip().startswith("db")]
print(f"  [INFO] _invalidate calls: {len(calls)}; non-db-first: {odd or 'none'}")
for fn in ("place", "patch_placement", "delete_placement", "clear_shelf",
           "move_placement", "apply_proposal", "patch_shelf", "delete_shelf"):
    body = section(fn, routes)
    check(f"{fn} calls _invalidate", "_invalidate(" in body)
apply_body = section("apply_proposal", routes)
check("apply consumes proposal (delete row or applied_at)",
      "db.delete(row)" in apply_body or "applied_at" in apply_body)
check("apply re-checks band", "band_of(db, shelf)" in apply_body)
check("apply rejects when already applied",
      "ProposalAlreadyApplied" in apply_body)
check("delete_shelf cleans ProposalRows", "ProposalRow" in section("delete_shelf", routes))

print("== seed / upc ==")
seed = (ROOT / "src/planogram/seed.py").read_text()
check("_clean_upc uses upc.parse", "_upc_parse(" in seed or "parse(" in seed)
check("duplicate UPC detection", "duplicate UPC" in seed)
check("header validation", "missing columns" in seed or "fieldnames" in seed)
check("upc.py present", (ROOT / "src/planogram/upc.py").exists())
check("upc tests present", (ROOT / "tests/test_upc.py").exists())

print("== schemas / export ==")
schemas = (ROOT / "src/planogram/schemas.py").read_text()
m = re.search(r"depth_mm: int = Field\(default=(\d+)", schemas)
check("ShelfIn depth default is 450", bool(m) and m.group(1) == "450",
      m.group(1) if m else "")
export = (ROOT / "src/planogram/export.py").read_text()
check("pack template autoescape", "autoescape=True" in export)

print("== done (no files were modified) ==")
