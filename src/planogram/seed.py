"""Idempotent catalogue loader with a per-row validation report.

UPC is optional: an empty cell stores an empty string; a present value is
normalised through upc.parse() to UPC-A or EAN-13, so a missing check digit is
added and a wrong one corrected with a note. Unknown formats, duplicate codes,
duplicate UPCs and unusable values are reported per row instead of aborting
the whole load.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Any

from sqlmodel import Session, SQLModel, create_engine, select

from .config import settings
from .errors import CatalogueError
from .models import Product, RuleRow
from .rules import DEFAULT_SEVERITY, DEFAULTS, RULE_TYPES
from .upc import parse

Dims = tuple[int, int, int, int]


def load_formats() -> dict[str, Dims]:
    out: dict[str, Dims] = {}
    with Path(settings().formats).open(newline="") as fh:
        for row in csv.DictReader(fh):
            dims: Dims = (
                int(row["width_mm"]), int(row["height_mm"]),
                int(row["depth_mm"]), int(row["weight_g"]),
            )
            if any(d <= 0 for d in dims):
                raise CatalogueError(f"format {row['code']!r} has non-positive dimensions {dims}")
            out[row["code"]] = dims
    return out


def _clean_upc(raw: str) -> tuple[str, str]:
    """Canonical UPC-A/EAN-13, or "" for an empty cell, plus a note if repaired."""
    value = raw.strip()
    if not value:
        return "", ""
    parsed = parse(value)
    if parsed is None:
        raise CatalogueError(f"unusable UPC {value!r}")
    if parsed.corrected:
        return parsed.value, f"check digit corrected {value} -> {parsed.value}"
    if parsed.indicator:
        return parsed.value, f"case indicator stripped {value} -> {parsed.value}"
    return parsed.value, ""


def _read_rows(
    path: Path, formats: dict[str, Dims]
) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    valid: list[dict[str, Any]] = []
    problems: list[str] = []
    notes: list[str] = []
    seen: set[str] = set()
    seen_upc: dict[str, str] = {}
    with path.open(newline="") as fh:
        reader = csv.DictReader(fh)
        required = {"code", "upc", "brand", "description", "category",
                    "format", "velocity", "margin"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise CatalogueError(
                f"catalogue header missing columns: {sorted(missing)}"
            )
        for n, row in enumerate(reader, start=2):
            code = (row.get("code") or "").strip()
            if not code:
                problems.append(f"line {n}: empty code")
                continue
            if code in seen:
                problems.append(f"line {n}: duplicate code {code}")
                continue
            seen.add(code)
            fmt_code = (row.get("format") or "").strip()
            dims = formats.get(fmt_code)
            if dims is None:
                problems.append(f"line {n}: {code} unknown format {fmt_code!r}")
                continue
            try:
                upc, note = _clean_upc(row.get("upc") or "")
            except CatalogueError as exc:
                problems.append(f"line {n}: {code} {exc}")
                continue
            if note:
                notes.append(f"line {n}: {code} {note}")
            if upc:
                owner = seen_upc.get(upc)
                if owner is not None:
                    problems.append(f"line {n}: {code} duplicate UPC {upc} (also {owner})")
                    continue
                seen_upc[upc] = code
            valid.append({
                "code": code, "upc": upc, "brand": row["brand"],
                "description": row["description"], "category": row["category"],
                "format": fmt_code,
                "velocity": float(row["velocity"] or 0), "margin": float(row["margin"] or 0),
                "dims": dims,
            })
    return valid, problems, notes


def run() -> tuple[int, int, list[str], list[str]]:
    engine = create_engine(
        settings().db,
        connect_args={"check_same_thread": False} if settings().db.startswith("sqlite") else {},
    )
    SQLModel.metadata.create_all(engine)

    formats = load_formats()
    valid, problems, notes = _read_rows(Path(settings().seed), formats)

    added, skipped = 0, 0
    with Session(engine) as db:
        existing = {p.code for p in db.exec(select(Product)).all()}
        for row in valid:
            if row["code"] in existing:
                skipped += 1
                continue
            w, h, d, wt = row["dims"]
            db.add(Product(
                code=row["code"], upc=row["upc"], brand=row["brand"],
                description=row["description"], category=row["category"], format=row["format"],
                width_mm=w, height_mm=h, depth_mm=d, weight_g=wt,
                velocity=row["velocity"], margin=row["margin"],
            ))
            added += 1
        if not db.exec(select(RuleRow)).first():
            for kind in RULE_TYPES:
                db.add(RuleRow(kind=kind, severity=DEFAULT_SEVERITY[kind], param=DEFAULTS[kind]))
        db.commit()
    return added, skipped, problems, notes


if __name__ == "__main__":
    added, skipped, problems, notes = run()
    print(f"seeded {added} products, {skipped} already present")
    for note in notes:
        print(f"NOTE: {note}")
    for problem in problems:
        print(f"PROBLEM: {problem}")
    if problems:
        sys.exit(1)
