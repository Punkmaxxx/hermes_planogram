# ruff: noqa
#!/usr/bin/env python3
"""A8 band re-check, seed header validation, standalone barcode flag tool."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


BAND = (
    '        if prod.height_mm * item["stack"] > band_of(db, shelf):\n'
    '            skipped.append({"product_id": prod.id, "reason": "stack exceeds band"})\n'
    "            continue\n"
)

print("== A8: apply_proposal re-checks the stack band ==")
routes = load("src/planogram/api/routes.py")
m = re.search(r"def apply_proposal\(.*?(?=\n@router|\ndef |\Z)", routes, re.S)
if not m:
    sys.exit("ABORT: apply_proposal not found — paste routes.py")
body = m.group(0)
anchor = '        deep = units_deep(shelf.depth_mm, depth_used("front", prod.width_mm, prod.depth_mm))'
if "band_of(db, shelf)" in body:
    print("  skip (already applied): A8 band re-check")
elif anchor in body:
    save("src/planogram/api/routes.py",
         routes[: m.start()] + body.replace(anchor, BAND + anchor, 1) + routes[m.end():])
    print("  applied: A8 band re-check inserted before depth check")
else:
    print("  WARN: apply body anchor drifted — paste the apply_proposal function")

print("== A11: seed header validation ==")
seed = load("src/planogram/seed.py")
OLD = "        for n, row in enumerate(csv.DictReader(fh), start=2):\n"
NEW = (
    '        required = {"code", "upc", "brand", "description", "category",\n'
    '                    "format", "velocity", "margin"}\n'
    "        missing = required - set(reader.fieldnames or [])\n"
    "        if missing:\n"
    '            raise CatalogueError(\n'
    '                f"catalogue header missing columns: {sorted(missing)}"\n'
    "            )\n"
    "        for n, row in enumerate(reader, start=2):\n"
)
if "fieldnames" in seed:
    print("  skip (already applied): seed header validation")
elif OLD in seed and "reader = csv.DictReader(fh)" not in seed:
    seed = seed.replace(
        "    with path.open(newline=\"\") as fh:\n" + OLD,
        "    with path.open(newline=\"\") as fh:\n"
        "        reader = csv.DictReader(fh)\n" + NEW, 1)
    save("src/planogram/seed.py", seed)
    print("  applied: seed header validation")
else:
    print("  WARN: seed reader anchor drifted — paste seed.py")

print("== flag tool ==")
tool = ROOT / "tools/flag_upc_ranges.py"
if not tool.exists():
    tool.write_text('''#!/usr/bin/env python3
"""Flag synthetic or malformed barcodes in a catalogue CSV (read-only).

FABRICATED  11-digit body in 4259000000-4259999999 (import placeholder range)
CORRUPT     check digit wrong (UPC-A / EAN-13 / EAN-8)
EAN8        8-digit, valid - kept as-is per README rule
BODY11      11-digit body, check digit minted on seed
MISSING/ODD as labelled. Exit 1 on any FABRICATED/CORRUPT/ODD.

Usage: python tools/flag_upc_ranges.py data/catalogue.csv
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path


def check_digit(body: str) -> int:
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(body))
    return (10 - total % 10) % 10


def classify(value: str) -> tuple[str, str]:
    v = value.strip()
    if not v:
        return "MISSING", ""
    if not v.isdigit():
        return "ODD", "non-digit characters"
    if len(v) == 11:
        if 4259000000 <= int(v) <= 4259999999:
            return "FABRICATED", "import placeholder range"
        return "BODY11", "body only; check digit minted on seed"
    if len(v) == 12:
        ok = int(v[-1]) == check_digit(v[:11])
        return ("OK", "") if ok else ("CORRUPT", "wrong UPC-A check digit")
    if len(v) == 13:
        ok = int(v[-1]) == check_digit(v[:12])
        return ("EAN13", "") if ok else ("CORRUPT", "wrong EAN-13 check digit")
    if len(v) == 8:
        ok = int(v[-1]) == check_digit(v[:7])
        return ("EAN8", "") if ok else ("CORRUPT", "wrong EAN-8 check digit")
    return "ODD", f"unexpected length {len(v)}"


def main() -> int:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    counts: dict[str, int] = {}
    with Path(sys.argv[1]).open(newline="") as fh:
        for row in csv.DictReader(fh):
            kind, note = classify(row.get("upc") or "")
            counts[kind] = counts.get(kind, 0) + 1
            if kind in {"FABRICATED", "CORRUPT", "ODD"}:
                code = row.get("code", "")
                print(f"{kind:10} {code:12} {(row.get('upc') or ''):15} {note}")
    print("\\nsummary:", ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    bad = any(counts.get(k) for k in ("FABRICATED", "CORRUPT", "ODD"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
''')
    print("  wrote: tools/flag_upc_ranges.py")
else:
    print("  skip: flag tool exists")

print("11_band_and_seed: OK")
