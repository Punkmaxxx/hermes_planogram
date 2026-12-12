# ruff: noqa
#!/usr/bin/env python3
"""Match barcodeless rows against a brand's UPC index on upcitemdb.

The per-item search endpoint rate-limits hard; the brand index pages enumerate
every known code with a title in one fetch, so matching happens locally. Titles
are brand-stripped before scoring and a code only survives if it validates and
the title overlaps ours.

Report only by default; --apply writes where the surviving values agree.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sqlite3
import sys
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

from planogram.upc import parse

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path("/tmp/upc_index")
UA = "Mozilla/5.0 (X11; Linux x86_64) planogram-upc-audit"
PLACEHOLDER = "042599"
FABRICATED = "0425632"
ENTRY = re.compile(r'<a href="/upc/(\d{12,13})"[^>]*>\d+</a><p>([^<]*)</p>')
SUBPAGE = re.compile(r"info-([a-z0-9-]+_[a-z0-9]+)")
PACK = re.compile(r"\bpack of\b|\bcase of\b|\bx\s*\d+\b", re.I)
NOISE = re.compile(r"\b(\d+(\.\d+)?\s*(oz|lb|lbs|fl|ct|pack)|the)\b")


def tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z]+", NOISE.sub(" ", (text or "").lower())) if len(t) > 2}


def similarity(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def get(url: str) -> str:
    CACHE.mkdir(exist_ok=True)
    key = CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".html")
    if key.is_file():
        return key.read_text()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        body = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
        key.write_text(body)
    except Exception as exc:  # noqa: BLE001
        print(f"  fetch failed {url}: {exc}")
        return ""
    return body


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--brand", required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--fabricated", action="store_true",
                    help="also replace the invented 0425632xxxx codes")
    ap.add_argument("--set", action="append", default=[],
                    help="CODE=UPC to force a value")
    args = ap.parse_args()

    base_url = f"https://upcitemdb.com/info-{args.slug}"
    pages = [base_url]
    base = get(base_url)
    extra = set(SUBPAGE.findall(base))
    for suffix in ("cookies", "crackers", "wheat", "cheezy", "cheddar", "granola",
                   "bars", "nuts", "seeds", "pasta", "soup", "candy", "snacks",
                   "chips", "rice", "flatbread", "saltine", "graham", "mixes",
                   "frozen", "vegetables", "fruit", "nuts", "seeds", "butters",
                   "pickles", "water", "beverage", "condiments", "canned"):
        extra.add(f"{args.slug}_{suffix}")
    for name in sorted(extra):
        pages.append(f"https://upcitemdb.com/info-{name}")

    catalogue: dict[str, str] = {}
    for url in pages:
        for raw, title in ENTRY.findall(get(url)):
            parsed = parse(raw)
            if parsed is not None and parsed.valid:
                catalogue.setdefault(parsed.value, title.strip())
    brand_re = re.compile(re.escape(args.brand), re.I)
    catalogue = {v: brand_re.sub(" ", t).strip() for v, t in catalogue.items()}
    print(f"{len(catalogue)} known codes across {len(pages)} page(s) for {args.brand}")
    if not catalogue:
        return 1

    db = sqlite3.connect(ROOT / "planogram.db")
    clause = "upc = '' or upc like ?"
    params = [args.brand, PLACEHOLDER + "%"]
    if args.fabricated:
        clause += " or upc like ?"
        params.append(FABRICATED + "%")
    rows = db.execute(
        f"select id, code, description from product where brand = ? and ({clause}) "
        "order by code", params
    ).fetchall()
    print(f"{len(rows)} rows of that brand without a real barcode")

    forced = dict(pair.split("=", 1) for pair in args.set)
    accepted: list[tuple[int, str, str]] = []
    for pid, code, desc in rows:
        hits = sorted(
            ((similarity(desc, t), v, t) for v, t in catalogue.items()
             if not PACK.search(t) and similarity(desc, t) >= 0.7),
            reverse=True,
        )
        print(f"\n{code}  {desc[:50]}")
        if not hits:
            print("   no candidate")
            continue
        for sim, value, title in hits[:3]:
            print(f"   {sim:.2f}  {value}  {title[:60]}")
        if code in forced:
            accepted.append((pid, forced[code], code))
            continue
        values = Counter(v for _s, v, _t in hits if _s >= 0.85)
        if args.apply and len(values) == 1:
            accepted.append((pid, hits[0][1], code))

    if args.apply:
        for pid, value, code in accepted:
            db.execute("update product set upc=? where id=?", (value, pid))
            print(f"applied {code} -> {value}")
        db.commit()
        print(f"\napplied {len(accepted)} of {len(rows)}")
    else:
        print("\nreport only - rerun with --apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
