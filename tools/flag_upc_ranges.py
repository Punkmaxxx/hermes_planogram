#!/usr/bin/env python3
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
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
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
    print("\nsummary:", ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    bad = any(counts.get(k) for k in ("FABRICATED", "CORRUPT", "ODD"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
