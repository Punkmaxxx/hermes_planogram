"""Format preset helpers. stack_max lives in formats.csv (data)."""
from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path

from .config import settings


@lru_cache
def stack_caps() -> dict[str, int]:
    """code -> maximum stackable facings-tall; unknown/blank = 1."""
    out: dict[str, int] = {}
    with Path(settings().formats).open(newline="") as fh:
        for row in csv.DictReader(fh):
            raw = (row.get("stack_max") or "1").strip()
            out[row["code"]] = int(raw) if raw.isdigit() else 1
    return out
