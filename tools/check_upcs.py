# ruff: noqa
#!/usr/bin/env python3
"""Report UPC problems across the catalogue and the recovery CSVs.

Read-only. A barcode shared inside one file is a data fault; a barcode shared
between the review file and the catalogue is an import skip. They are counted
and listed separately so neither hides the other.
"""

from __future__ import annotations

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

from planogram.upc import parse

ROOT = Path(__file__).resolve().parent.parent
FILES = ("data/catalogue.csv", "data/woodstock_review.csv", "data/w03_resolution.csv")


def label_of(row: dict[str, str]) -> str:
    return (row.get("code") or row.get("name") or row.get("description") or "?").strip()


def upc_of(name: str, row: dict[str, str]) -> str:
    if name.endswith("w03_resolution.csv"):
        return (row.get("detail") or "").split("/")[0].strip()
    return (row.get("upc") or "").strip()


def main() -> int:
    holders: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for name in FILES:
        path = ROOT / name
        if not path.is_file():
            print(f"{name}: missing")
            continue
        counts: Counter[str] = Counter()
        examples: dict[str, list[str]] = defaultdict(list)
        for row in csv.DictReader(path.open(newline="")):
            raw = upc_of(name, row)
            label = label_of(row)
            if not raw:
                counts["blank"] += 1
                continue
            parsed = parse(raw)
            if parsed is None:
                counts["unusable"] += 1
                examples["unusable"].append(f"{label}  {raw!r}")
                continue
            kind = "ok" if parsed.valid else ("corrected" if parsed.corrected else "no_check")
            counts[kind] += 1
            if not parsed.valid:
                examples[kind].append(f"{label}  {raw} -> {parsed.value}")
            holders[parsed.value][path.name].add(label)
        print(f"\n{name}: " + "  ".join(f"{k}={v}" for k, v in sorted(counts.items())))
        for kind in ("corrected", "no_check", "unusable"):
            for line in examples[kind][:5]:
                print(f"  {kind}: {line}")

    inside: list[tuple[str, str, list[str]]] = []
    across: list[tuple[str, list[str]]] = []
    for value, by_file in holders.items():
        codes = {c for group in by_file.values() for c in group}
        if len(codes) < 2:
            continue
        for file, group in by_file.items():
            if len(group) > 1:
                inside.append((value, file, sorted(group)))
        if len(by_file) > 1:
            across.append((value, sorted(codes)))

    print(f"\ncollisions inside one file: {len(inside)}")
    for value, file, group in inside[:25]:
        print(f"  {value}  {file}  {group}")
    print(f"collisions between files: {len(across)}")
    for value, codes in across[:25]:
        print(f"  {value}  {codes}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
