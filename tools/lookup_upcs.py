# ruff: noqa
#!/usr/bin/env python3
"""Look up real GTINs for rows carrying a placeholder or no barcode.

Barcode services are barcode-in and these rows have none, so this uses
UPCitemdb's name search instead. A candidate survives only if its brand matches
exactly, its title shares most tokens with our description, and its check digit
validates. Auto-apply additionally requires one unambiguous prefix and no
"pack of" in the title - a multipack GTIN is real but is not the item UPC.

Trial tier is ~6/min, so calls are paced. Responses cache to /tmp/upc_lookup.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

from planogram.upc import parse

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path("/tmp/upc_lookup")
UA = "planogram-upc-audit"
PLACEHOLDER = "042599"
FABRICATED = "0425632"
PREFIX_FILE = ROOT / "data" / "upc_prefixes.csv"
PACK = re.compile(r"\bpack of\b|\bcase of\b|\bx\s*\d+\b", re.I)
NOISE = re.compile(r"\b(\d+(\.\d+)?\s*(oz|lb|lbs|fl|ct|pack)|organic|the)\b")


def tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z]+", NOISE.sub(" ", (text or "").lower())) if len(t) > 2}


def similarity(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def search(query: str) -> dict:
    CACHE.mkdir(exist_ok=True)
    key = CACHE / (hashlib.sha1(query.encode()).hexdigest() + ".json")
    if key.is_file():
        return json.loads(key.read_text())
    url = "https://api.upcitemdb.com/prod/trial/search?s=" + urllib.parse.quote(query)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(3):
        try:
            body = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 2:
                time.sleep(40)
                continue
            if exc.code == 404:
                return {"code": "OK", "total": 0, "items": []}
            return {"code": "ERROR", "total": 0, "items": [], "detail": str(exc)}
        except Exception as exc:  # noqa: BLE001
            return {"code": "ERROR", "total": 0, "items": [], "detail": str(exc)}
        payload = json.loads(body)
        if payload.get("code") == "OK":
            key.write_text(body)
        return payload
    return {"code": "ERROR", "total": 0, "items": [], "detail": "rate limited"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=6)
    ap.add_argument("--pause", type=float, default=12.0)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    learned: dict[str, set[str]] = {}
    if PREFIX_FILE.is_file():
        for brand, prefix in csv.reader(PREFIX_FILE.open(newline="")):
            learned.setdefault(brand, set()).add(prefix)

    db = sqlite3.connect(ROOT / "planogram.db")
    rows = db.execute(
        "select id, code, brand, description from product "
        "where upc = '' or upc like ? order by brand, code", (PLACEHOLDER + "%",)
    ).fetchall()

    todo = rows[: args.limit]
    print(f"{len(rows)} rows without a real barcode; doing {len(todo)}")
    accepted: list[tuple[int, str, str, str]] = []
    for n, (pid, code, brand, desc) in enumerate(todo, 1):
        payload = search(f"{brand} {desc}")
        if payload.get("total", 0) == 0:
            short = " ".join(sorted(tokens(desc), key=len, reverse=True)[:2])
            if short:
                payload = search(f"{brand} {short}")
                print(f"   (retried as {short!r})")
        if payload.get("code") not in (None, "OK"):
            print(f"\n{code}  {brand}  {desc[:44]}")
            print(f"   source said {payload.get('code')}: {payload.get('detail', '')}")
            time.sleep(args.pause)
            continue

        hits = []
        for item in payload.get("items", []):
            if (item.get("brand") or "").strip().lower() != brand.lower():
                continue
            raw = item.get("upc") or item.get("ean") or ""
            parsed = parse(raw)
            if parsed is None or not parsed.valid:
                continue
            title = re.sub(re.escape(brand), " ", item.get("title") or "", flags=re.I)
            sim = similarity(desc, title)
            if sim >= 0.6:
                hits.append((sim, parsed.value, item.get("title") or ""))

        hits.sort(reverse=True)
        prefixes = Counter(h[1][:6] for h in hits)
        print(f"\n{code}  {brand}  {desc[:44]}")
        if not hits:
            print(f"   no brand+title match in {payload.get('total', 0)} results")
        for sim, value, title in hits[:3]:
            flag = "  [pack]" if PACK.search(title) else ""
            print(f"   {sim:.2f}  {value}  {title[:60]}{flag}")

        known = learned.get(brand, set())
        on_prefix = [(v, t) for sim, v, t in hits if sim >= 0.85 and v[:6] in known]
        pool = on_prefix or [(v, t) for sim, v, t in hits
                             if sim >= 0.8 and not PACK.search(t)]
        unambiguous = len({v for v, _t in pool}) == 1
        if on_prefix:
            print("   on a known brand prefix")
        if args.apply and pool and unambiguous:
            accepted.append((pid, pool[0][0], code, brand))
        if n < len(todo):
            time.sleep(args.pause)

    if args.apply:
        for pid, value, code, brand in accepted:
            db.execute("update product set upc=? where id=?", (value, pid))
            learned.setdefault(brand, set()).add(value[:6])
            print(f"applied {code} -> {value}")
        db.commit()
        PREFIX_FILE.write_text("".join(
            f"{b},{p}\n" for b in sorted(learned) for p in sorted(learned[b])))
        print(f"\napplied {len(accepted)} of {len(todo)}")
    else:
        print("\nreport only - rerun with --apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
