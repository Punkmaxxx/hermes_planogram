# ruff: noqa
#!/usr/bin/env python3
"""Woodstock catalogue + sprite harvest.

  python tools/woodstock.py --catalogue        # review CSV, no writes
  python tools/woodstock.py --catalogue --go   # insert rows
  python tools/woodstock.py --sprites           # dry run
  python tools/woodstock.py --sprites --go      # download sprites
"""
from __future__ import annotations

import io
import re
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "planogram.db"
CACHE = ROOT / "data" / "woodstock"
SPRITES = ROOT / "web" / "sprites"
INDEX = "https://woodstock-foods.com/the-goods.html"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) planogram/0.5"}
GO = "--go" in sys.argv

CACHE.mkdir(parents=True, exist_ok=True)

# name keyword -> (category, format)
RULES = [
    (r"frozen|ravioli|tortelloni|gnocchi|spiral|riced", "Frozen", "fbox12"),
    (r"charcoal", "Grills", "bag10"),
    (r"tuna|sardine", "Canned Goods", "can5"),
    (r"canned|beans|garbanzo|kidney", "Canned Goods", "can15"),
    (r"pickle|olive|caper|relish|sauerkraut", "Condiments", "jar24"),
    (r"ketchup|mustard|mayo|mayonnaise|sauce|aioli|bbq|marinade", "Condiments", "btl20"),
    (r"peanut butter|almond butter|cashew butter|tahini", "Nut Butters", "jar16"),
    (r"dried|raisin|date|fig|apricot|cranberr|ginger", "Dried Fruit", "bag8"),
    (r"nuts|almond|cashew|walnut|pecan|pistachio|brazil|pinenut|peanut|seed|chia|flax",
     "Nuts & Seeds", "bag8"),
    (r"oats|cereal|granola", "Cereal", "boxCereal"),
    (r"chocolate|cluster|cup|bite", "Confectionery", "bag8"),
    (r"sugar", "Baking", "bag2"),
    (r"oil", "Fats & Oils", "btl32"),
    (r"water|drink", "Beverages", "btl16"),
    (r"tofu|tempeh", "Refrigerated", "tub16"),
]

SIZE = re.compile(r"(\d+(?:\.\d+)?)\s*(fl\s*oz|oz|lbs?|lb)\b", re.I)
LINK = re.compile(r"product\.([a-z0-9\-]+?)-(\d{12,14})\.html")
NAME = re.compile(r"<p[^>]*>([^<]+)</p>")
IMG = re.compile(r"https://assets\.edgenet\.com/[a-f0-9\-]{20,}")


def fetch(url: str, name: str) -> bytes:
    path = CACHE / name
    if path.is_file():
        return path.read_bytes()
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    path.write_bytes(data)
    time.sleep(0.4)
    return data


def load_index() -> str:
    if "--html" in sys.argv:
        return Path(sys.argv[sys.argv.index("--html") + 1]).read_text()
    return fetch(INDEX, "index.html").decode("utf-8", "replace")


def key(gtin: str) -> str:
    """Reduce GTIN-14/13/12 to the 11-digit UPC-A body.

    GTIN-14 carries an indicator digit and EAN-13 may carry a leading zero pad;
    neither is part of product identity. Only the check digit is computed.
    """
    g = re.sub(r"\D", "", gtin)
    if len(g) == 14:
        g = g[1:]
    if len(g) == 13 and g[0] == "0":
        g = g[1:]
    if len(g) == 12:
        g = g[:-1]
    return g


SIZE_TAIL = re.compile(
    r"[\s_\-]*\d+(?:\.\d+)?\s*(?:fl\s*oz|oz|lbs?|lb|ct|pk|pack)\b.*$", re.I
)


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def base(text: str) -> str:
    """Name without brand, pack size or word order, for comparing across sources."""
    t = SIZE_TAIL.sub("", text or "")
    t = re.sub(r"^woodstock\s+", "", t.strip(), flags=re.I)
    t = re.sub(r"[^a-z0-9 ]", " ", t.lower())
    return " ".join(sorted(t.split()))


def parse_index(html: str) -> list[tuple[str, str, str]]:
    best: dict[str, tuple[str, str]] = {}
    for m in LINK.finditer(html):
        slug, gtin = m.group(1), m.group(2)
        nm = NAME.search(html[m.end(): m.end() + 300])
        name = nm.group(1).strip() if nm else ""
        if not name or name.lower() == "null":
            name = slug.replace("-", " ").title()
        prev = best.get(gtin)
        if prev is None or (prev[0] == "null" and slug != "null"):
            best[gtin] = (slug, name)
    return [(slug, gtin, name) for gtin, (slug, name) in best.items()]


def grams(text: str) -> int:
    m = SIZE.search(text)
    if not m:
        return 0
    n = float(m.group(1))
    unit = m.group(2).lower().replace(" ", "")
    return int(n * 453.6) if unit.startswith("lb") else int(n * 28.35)


def classify(name: str) -> tuple[str, str]:
    low = name.lower()
    for pattern, cat, fmt in RULES:
        if re.search(pattern, low):
            return cat, fmt
    return "Grocery", "jar16"


def formats() -> dict[str, tuple[int, int, int, int]]:
    out = {}
    for line in (ROOT / "data" / "formats.csv").read_text().splitlines()[1:]:
        f = line.split(",")
        if len(f) >= 5:
            out[f[0]] = (int(f[1]), int(f[2]), int(f[3]), int(f[4]))
    return out


def catalogue() -> None:
    html = load_index()
    rows = parse_index(html)
    print(f"{len(html)} bytes, {len(rows)} unique products")
    if not rows:
        raise SystemExit("parse failed")
    for slug, gtin, name in rows[:5]:
        print(f"  {gtin}  {name}")

    dims = formats()
    con = sqlite3.connect(DB)
    known_upc = {key(r[0]) for r in con.execute("SELECT upc FROM product") if r[0]}
    known_desc = {base(r[0]) for r in con.execute("SELECT description FROM product")}

    out, skipped = [], 0
    for slug, gtin, name in rows:
        upc = key(gtin)
        if upc in known_upc or base(name) in known_desc:
            skipped += 1
            continue
        cat, fmt = classify(name)
        if fmt not in dims:
            fmt = "jar16"
        w, h, d, g = dims.get(fmt, (60, 120, 60, 400))
        out.append((upc, name, cat, fmt, w, h, d, grams(name) or g))
    con.close()

    print(f"{skipped} already in catalogue, {len(out)} new")
    review = ROOT / "data" / "woodstock_review.csv"
    review.write_text(
        "upc,name,category,format,w,h,d,weight_g\n"
        + "\n".join(",".join(str(v) for v in r) for r in out)
    )
    print(f"review written to {review}")
    if not GO:
        print("dry run — re-run with --go")
        return

    con = sqlite3.connect(DB)
    used = [int(c[1:]) for (c,) in con.execute(
        "SELECT code FROM product WHERE code GLOB 'W[0-9]*'") if c[1:].isdigit()]
    nxt = max(used, default=0)
    for i, (upc, name, cat, fmt, w, h, d, g) in enumerate(out, start=nxt + 1):
        con.execute(
            "INSERT INTO product (code, upc, brand, description, category, format,"
            " width_mm, height_mm, depth_mm, weight_g, velocity, margin, verified)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,0,0,0)",
            (f"W{i:03d}", upc, "Woodstock", name, cat, fmt, w, h, d, g),
        )
    con.commit()
    con.close()
    print(f"inserted {len(out)} rows")


def sprites() -> None:
    pages = {key(gtin): (slug, gtin) for slug, gtin, _ in parse_index(load_index())}
    print(f"{len(pages)} product pages indexed")

    con = sqlite3.connect(DB)
    targets = [
        (code, key(upc or ""), base(desc or ""))
        for code, upc, desc in con.execute(
            "SELECT code, upc, description FROM product WHERE brand='Woodstock'")
        if not (SPRITES / f"{code}.webp").is_file()
    ]
    con.close()
    print(f"{len(targets)} Woodstock rows without a sprite")

    from PIL import Image

    got = 0
    by_desc = {base(n): g for g, (_, n) in pages.items()}
    for code, upc, desc in targets:
        hit = pages.get(upc) or pages.get(by_desc.get(desc, ""))
        if not hit:
            print(f"  {code}: no page for {upc}")
            continue
        slug, gtin = hit
        try:
            page = fetch(
                f"https://woodstock-foods.com/the-goods/product.{slug}-{gtin}.html",
                f"p_{gtin}.html",
            ).decode("utf-8", "replace")
            m = IMG.search(page)
            if not m:
                print(f"  {code}: no image")
                continue
            raw = fetch(m.group(0) + "?originalFileName=true", f"{upc}.img")
            im = Image.open(io.BytesIO(raw)).convert("RGBA")
            im.thumbnail((400, 400))
            bg = Image.new("RGB", im.size, "white")
            bg.paste(im, mask=im.split()[-1])
            if GO:
                bg.save(SPRITES / f"{code}.webp", "WEBP", quality=88, method=6)
            got += 1
            print(f"  {code} <- {upc}")
        except Exception as exc:  # noqa: BLE001
            print(f"  {code}: {exc}")
    print(f"{got} sprites {'written' if GO else 'available'}")


if "--catalogue" in sys.argv:
    catalogue()
elif "--sprites" in sys.argv:
    sprites()
else:
    print(__doc__)
