#!/usr/bin/env python3
"""ops/109 - read-only UPC audit over data/catalogue.csv.

Recomputes the GS1 check digit for every barcode and reports mismatches,
duplicates and non-numeric values to data/upc_audit.csv. Mutates nothing.
The §6 list is a claim; this is the measurement.
"""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAT = ROOT / "data" / "catalogue.csv"
OUT = ROOT / "data" / "upc_audit.csv"


def check_digit(payload: str) -> str:
    """GS1 mod-10 check digit, weights 3/1 alternating from the right."""
    total = 0
    for i, ch in enumerate(reversed(payload)):
        total += int(ch) * (3 if i % 2 == 0 else 1)
    return str((10 - total % 10) % 10)


def main() -> None:
    rows = list(csv.DictReader(CAT.open(newline="")))
    findings: list[dict[str, str]] = []
    seen: Counter[str] = Counter()

    for r in rows:
        upc = (r.get("upc") or "").strip()
        base = {k: r.get(k, "") for k in ("code", "upc", "brand", "description")}
        if not upc:
            findings.append({**base, "kind": "blank", "expected": ""})
            continue
        if not upc.isdigit():
            findings.append({**base, "kind": "nonnumeric", "expected": ""})
            continue
        if len(upc) not in (8, 12, 13, 14):
            findings.append({**base, "kind": "length", "expected": ""})
        else:
            want = check_digit(upc[:-1])
            if upc[-1] != want:
                findings.append({**base, "kind": "bad_check", "expected": upc[:-1] + want})
        seen[upc] += 1

    for upc, n in seen.items():
        if n > 1:
            for r in rows:
                if (r.get("upc") or "").strip() == upc:
                    findings.append({**{k: r.get(k, "") for k in
                                        ("code", "upc", "brand", "description")},
                                     "kind": "duplicate", "expected": ""})

    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["kind", "code", "upc", "expected",
                                           "brand", "description"])
        w.writeheader()
        w.writerows(sorted(findings, key=lambda x: (x["kind"], x["code"])))

    counts = Counter(f["kind"] for f in findings)
    print(f"  rows: {len(rows)}")
    for kind in ("bad_check", "duplicate", "nonnumeric", "length", "blank"):
        print(f"  {kind}: {counts.get(kind, 0)}")
    print(f"  wrote {OUT.relative_to(ROOT)}")
    print("109_upc_audit: OK (read-only)")


if __name__ == "__main__":
    main()
