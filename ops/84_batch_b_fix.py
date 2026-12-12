#!/usr/bin/env python3
"""Batch B fixes: db.exec pattern for the queue; measured_at on ProductOut."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


def swap(rel: str, old: str, new: str, label: str) -> None:
    text = load(rel)
    if new in text:
        print(f"  skip (already applied): {label}")
        return
    if text.count(old) != 1:
        print(f"  WARN (anchor x{text.count(old)}): {label} — paste {rel}")
        return
    save(rel, text.replace(old, new))
    print(f"  applied: {label}")


swap("src/planogram/api/routes.py",
     "    return list(q.order_by(Product.code))\n",
     "    return list(db.exec(q.order_by(col(Product.code))))\n",
     "B5 queue uses db.exec + col")
swap("src/planogram/schemas.py",
     "class ProductOut(BaseModel):\n",
     "class ProductOut(BaseModel):\n",
     "noop-anchor") if False else None
swap("src/planogram/schemas.py",
     "    verified: bool\n",
     "    verified: bool\n    measured_at: str | None = None\n",
     "B6 ProductOut.measured_at")
print("84_batch_b_fix: OK")
