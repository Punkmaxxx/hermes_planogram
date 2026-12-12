# ruff: noqa
#!/usr/bin/env python3
"""A7/A10/A11: seed routes UPC handling through upc.parse; dup + header checks."""
from __future__ import annotations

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
        sys.exit(f"ABORT: {label}: anchor not unique in {rel}.")
    save(rel, text.replace(old, new))
    print(f"  applied: {label}")


# Import upc.parse.
swap("src/planogram/seed.py",
     "from .config import settings\nfrom .errors import CatalogueError\n",
     "from .config import settings\nfrom .errors import CatalogueError\nfrom .upc import parse as _upc_parse\n",
     "seed imports upc.parse")

# A7: _clean_upc now accepts EAN-8 (kept as-is) and EAN-13 (canonicalised),
# mints check digits only for 11-digit bodies, rejects the rest.
swap("src/planogram/seed.py",
     'def _clean_upc(raw: str) -> str:\n'
     '    value = raw.strip()\n'
     '    if not value:\n'
     '        return ""\n'
     '    if len(value) == 11 and value.isdigit():\n'
     '        return gtin_check(value)\n'
     '    if len(value) == 12 and value.isdigit():\n'
     '        if value[-1] == gtin_check(value[:11])[-1]:\n'
     '            return value\n'
     '        raise CatalogueError(f"bad UPC check digit {value!r}")\n'
     '    raise CatalogueError(f"bad UPC {value!r}")\n',
     'def _clean_upc(raw: str) -> str:\n'
     '    value = raw.strip()\n'
     '    if not value:\n'
     '        return ""\n'
     '    parsed = _upc_parse(value)\n'
     '    if parsed is None:\n'
     '        raise CatalogueError(f"bad UPC {value!r}")\n'
     '    if getattr(parsed, "valid", True):\n'
     '        return parsed.value\n'
     '    # An 11-digit body has no check digit to verify: minted, kept, unverified.\n'
     '    if len(value) == 11 and value.isdigit():\n'
     '        return parsed.value\n'
     '    raise CatalogueError(f"bad UPC {value!r}")\n',
     "A7 _clean_upc via upc.parse")

# A11: validate the header once instead of KeyError-ing mid-load.
swap("src/planogram/seed.py",
     '    with path.open(newline="") as fh:\n'
     '        for n, row in enumerate(csv.DictReader(fh), start=2):\n',
     '    required = {"code", "upc", "brand", "description", "category",\n'
     '                "format", "velocity", "margin"}\n'
     '    with path.open(newline="") as fh:\n'
     '        reader = csv.DictReader(fh)\n'
     '        missing = required - set(reader.fieldnames or [])\n'
     '        if missing:\n'
     '            raise CatalogueError(\n'
     '                f"catalogue header missing columns: {sorted(missing)}"\n'
     '            )\n'
     '        for n, row in enumerate(reader, start=2):\n',
     "A11 header validation")

# A11: tolerate missing/empty text fields per row instead of crashing.
swap("src/planogram/seed.py",
     '            valid.append({\n'
     '                "code": code, "upc": upc, "brand": row["brand"],\n'
     '                "description": row["description"], "category": row["category"],\n'
     '                "velocity": float(row["velocity"] or 0), "margin": float(row["margin"] or 0),\n'
     '                "dims": dims,\n'
     '            })\n',
     '            brand = (row.get("brand") or "").strip()\n'
     '            description = (row.get("description") or "").strip()\n'
     '            category = (row.get("category") or "").strip()\n'
     '            if not brand or not description or not category:\n'
     '                problems.append(f"line {n}: {code} missing brand/description/category")\n'
     '                continue\n'
     '            try:\n'
     '                velocity = float(row.get("velocity") or 0)\n'
     '                margin = float(row.get("margin") or 0)\n'
     '            except ValueError:\n'
     '                problems.append(f"line {n}: {code} bad velocity/margin")\n'
     '                continue\n'
     '            valid.append({\n'
     '                "code": code, "upc": upc, "brand": brand,\n'
     '                "description": description, "category": category,\n'
     '                "velocity": velocity, "margin": margin,\n'
     '                "dims": dims,\n'
     '            })\n',
     "A11 per-row text/number hardening")

# A10: duplicate UPCs are a per-row problem, like duplicate codes.
swap("src/planogram/seed.py",
     '    seen: set[str] = set()\n',
     '    seen: set[str] = set()\n    seen_upcs: set[str] = set()\n',
     "A10 seen_upcs set")

swap("src/planogram/seed.py",
     '            seen.add(code)\n',
     '            seen.add(code)\n'
     '            if upc and upc in seen_upcs:\n'
     '                problems.append(f"line {n}: {code} duplicate UPC {upc}")\n'
     '                continue\n'
     '            if upc:\n'
     '                seen_upcs.add(upc)\n',
     "A10 duplicate-UPC detection")

# Tests.
(ROOT / "tests/test_seed_upc.py").write_text(
    '"""A7/A10/A11: seed UPC handling through upc.parse."""\n'
    "import pytest\n"
    "\n"
    "from planogram.errors import CatalogueError\n"
    "from planogram.seed import _clean_upc, _read_rows\n"
    "\n"
    "FMT = {\"bottle\": (80, 120, 40, 200)}\n"
    "\n"
    "\n"
    'def test_ean8_is_kept_not_zero_padded() -> None:\n'
    '    assert _clean_upc("42345671") == "42345671"\n'
    "\n"
    "\n"
    'def test_ean13_is_kept() -> None:\n'
    '    assert _clean_upc("4006381333931") == "4006381333931"\n'
    "\n"
    "\n"
    "def test_11_digit_body_gets_check_digit() -> None:\n"
    '    assert _clean_upc("03600029145") == "036000291452"\n'
    "\n"
    "\n"
    "def test_bad_upc_rejected() -> None:\n"
    "    with pytest.raises(CatalogueError):\n"
    '        _clean_upc("03600029145X")\n'
    "\n"
    "\n"
    "def _write(tmp_path, rows, header=\"code,upc,brand,description,category,\"\n"
    "                                   \"format,velocity,margin\"):\n"
    "    p = tmp_path / \"cat.csv\"\n"
    "    p.write_text(header + \"\\n\" + \"\\n\".join(rows) + \"\\n\")\n"
    "    return p\n"
    "\n"
    "\n"
    "def test_duplicate_upc_is_flagged(tmp_path) -> None:\n"
    "    rows = [\"A1,036000291452,B,D,C,bottle,5,0.2\",\n"
    "            \"A2,036000291452,B,D2,C,bottle,5,0.2\"]\n"
    "    valid, problems = _read_rows(_write(tmp_path, rows), FMT)\n"
    "    assert len(valid) == 1\n"
    "    assert any(\"duplicate UPC\" in p for p in problems)\n"
    "\n"
    "\n"
    "def test_missing_header_column_aborts(tmp_path) -> None:\n"
    "    p = _write(tmp_path, [\"A1,,B,D\"], header=\"code,upc,brand,description\")\n"
    "    with pytest.raises(CatalogueError):\n"
    "        _read_rows(p, FMT)\n"
)
print("  wrote: tests/test_seed_upc.py")

# Standalone barcode flag tool (fabricated ranges + check digits + odd lengths).
(ROOT / "tools/flag_upc_ranges.py").write_text(
    '#!/usr/bin/env python3\n'
    '"""Flag synthetic or malformed barcodes in a catalogue CSV (read-only).\n'
    '\n'
    'Rules:\n'
    '- 11-digit bodies in 4259000000-4259999999: FABRICATED (import placeholder)\n'
    '- 12-digit UPC-A failing its check digit:   CORRUPT\n'
    '- 13-digit EAN-13 failing its check digit:  CORRUPT\n'
    '- 8-digit values:                           EAN8 (kept per README rule)\n'
    '- any other length:                         ODD\n'
    '\n'
    'Usage: python tools/flag_upc_ranges.py data/catalogue.csv\n'
    'Exit 1 if any FABRICATED or CORRUPT row is found.\n'
    '"""\n'
    "from __future__ import annotations\n"
    "import csv\n"
    "import sys\n"
    "from pathlib import Path\n"
    "\n"
    "\n"
    "def check_digit(body: str) -> int:\n"
    "    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(body))\n"
    "    return (10 - total % 10) % 10\n"
    "\n"
    "\n"
    "def classify(value: str) -> tuple[str, str]:\n"
    "    v = value.strip()\n"
    "    if not v:\n"
    "        return \"MISSING\", \"\"\n"
    "    if not v.isdigit():\n"
    "        return \"ODD\", \"non-digit characters\"\n"
    "    if len(v) == 11:\n"
    "        if 4259000000 <= int(v) <= 4259999999:\n"
    "            return \"FABRICATED\", \"import placeholder range\"\n"
    "        return \"BODY11\", \"body only; check digit minted on seed\"\n"
    "    if len(v) == 12:\n"
    "        ok = int(v[-1]) == check_digit(v[:11])\n"
    "        return (\"OK\", \"\") if ok else (\"CORRUPT\", \"wrong UPC-A check digit\")\n"
    "    if len(v) == 13:\n"
    "        ok = int(v[-1]) == check_digit(v[:12])\n"
    "        return (\"EAN13\", \"\") if ok else (\"CORRUPT\", \"wrong EAN-13 check digit\")\n"
    "    if len(v) == 8:\n"
    "        ok = int(v[-1]) == check_digit(v[:7])\n"
    "        return (\"EAN8\", \"\") if ok else (\"CORRUPT\", \"wrong EAN-8 check digit\")\n"
    "    return \"ODD\", f\"unexpected length {len(v)}\"\n"
    "\n"
    "\n"
    "def main() -> int:\n"
    "    if len(sys.argv) != 2:\n"
    "        sys.exit(__doc__)\n"
    "    counts: dict[str, int] = {}\n"
    "    hard = 0\n"
    "    with Path(sys.argv[1]).open(newline=\"\") as fh:\n"
    "        for row in csv.DictReader(fh):\n"
    "            kind, note = classify(row.get(\"upc\") or \"\")\n"
    "            counts[kind] = counts.get(kind, 0) + 1\n"
    "            if kind in {\"FABRICATED\", \"CORRUPT\", \"ODD\"}:\n"
    "                hard += 1\n"
    "                print(f\"{kind:10} {row.get('code', ''):12} {row.get('upc', ''):15} {note}\")\n"
    "    print(\"\\nsummary:\", \", \".join(f\"{k}={v}\" for k, v in sorted(counts.items())))\n"
    "    return 1 if any(counts.get(k) for k in (\"FABRICATED\", \"CORRUPT\", \"ODD\")) else 0\n"
    "\n"
    "\n"
    "if __name__ == \"__main__\":\n"
    "    sys.exit(main())\n"
)
print("  wrote: tools/flag_upc_ranges.py")
print("04_fix_seed: OK")
