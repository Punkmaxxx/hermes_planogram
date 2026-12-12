# ruff: noqa
#!/usr/bin/env python3
"""Reconcile the sprite manifest with the files on disk and the products in the DB.

The manifest is what the browser fetches, so an entry with no file is a 404 behind
a tile that still claims art. The rebuilt manifest is the intersection of files and
products, which makes hasSprite() trustworthy.

Dry run by default; --go rewrites web/sprites/_manifest.json, --prune also deletes
files no product references.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPRITES = ROOT / "web" / "sprites"
MANIFEST = SPRITES / "_manifest.json"
GO = "--go" in sys.argv
PRUNE = "--prune" in sys.argv


def main() -> int:
    if not SPRITES.is_dir():
        print("no web/sprites")
        return 1

    files = {p.stem for p in SPRITES.glob("*.webp")}
    listed = set(json.loads(MANIFEST.read_text())) if MANIFEST.is_file() else set()
    db = sqlite3.connect(ROOT / "planogram.db")
    products = {r[0] for r in db.execute("select code from product")}

    keep = files & products
    dangling = listed - files
    orphan = files - products
    unlisted = (files & products) - listed
    missing = products - files

    print(f"files {len(files)}  manifest {len(listed)}  products {len(products)}")
    print(f"keep {len(keep)}  dangling {len(dangling)}  orphan {len(orphan)}")
    print(f"present-but-unlisted {len(unlisted)}  no-art-at-all {len(missing)}")

    for title, group in (("DANGLING (listed, no file)", dangling),
                         ("ORPHAN (file, no product)", orphan),
                         ("PRESENT BUT UNLISTED", unlisted)):
        if group:
            print(f"\n{title}:")
            for code in sorted(group)[:20]:
                print(f"  {code}")

    if (ROOT / "data" / "sprites" / "_manifest.json").is_file():
        print("\nnote: data/sprites/_manifest.json exists and is never fetched")

    if not GO:
        print("\ndry run - rerun with --go to rewrite the manifest")
        return 0

    MANIFEST.write_text(json.dumps(sorted(keep)))
    print(f"\nmanifest rewritten with {len(keep)} entries")
    if PRUNE and orphan:
        for code in orphan:
            (SPRITES / f"{code}.webp").unlink()
        print(f"pruned {len(orphan)} orphaned files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
