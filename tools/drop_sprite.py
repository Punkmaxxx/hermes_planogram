# ruff: noqa
"""Delete sprites whose provenance URL matches, plus any file with identical bytes."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = next((p for p in (ROOT / "web" / "sprites", ROOT / "data" / "sprites") if p.is_dir()),
           ROOT / "web" / "sprites")
MANIFEST, PROV = DIR / "_manifest.json", DIR / "_targeted.json"


def digest(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url-match", required=True, help="substring of the provenance URL")
    ap.add_argument("--go", action="store_true")
    a = ap.parse_args()

    prov = json.loads(PROV.read_text()) if PROV.is_file() else {}
    matched = {c for c, u in prov.items() if a.url_match.lower() in u.lower()}
    print(f"{len(matched)} codes cite {a.url_match!r}")

    hashes = set()
    for c in matched:
        f = DIR / f"{c}.webp"
        if f.is_file():
            hashes.add(digest(f))
    print(f"{len(hashes)} distinct image hash(es)")

    victims = {p.stem for p in DIR.glob("*.webp") if digest(p) in hashes}
    extra = sorted(victims - matched)
    print(f"{len(victims)} files total")
    for c in sorted(victims):
        tag = "" if c in matched else "  (same bytes)"
        print(f"  {c}{tag}")

    if not a.go:
        print("\ndry run — add --go to delete")
        return

    for c in victims:
        (DIR / f"{c}.webp").unlink(missing_ok=True)
        prov.pop(c, None)
    man = {p.stem for p in DIR.glob("*.webp")}
    MANIFEST.write_text(json.dumps(sorted(man)))
    PROV.write_text(json.dumps(prov, indent=1, sort_keys=True))
    print(f"\ndeleted {len(victims)}; manifest now {len(man)}")


main()
