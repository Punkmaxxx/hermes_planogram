# ruff: noqa
"""Import a brand's line from CityMarket's UNFI-syndicated storefront.

Titles carry the pack size ("12/32 Fz"), vendor carries the brand, and product_type
carries the department, so dimensions derive from the pack rather than a guess.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
DIR = next((p for p in (ROOT / "web" / "sprites", ROOT / "data" / "sprites") if p.is_dir()),
           ROOT / "web" / "sprites")
MANIFEST = DIR / "_manifest.json"
BASE = "https://citymarket.provisions.coop/products.json"
CACHE = ROOT / "data" / "citymarket"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"

BRANDS = {
    "Waterloo": ("WAT", "Beverages", "can12std", ["WATERLOO"]),
    "Nixie": ("NIX", "Beverages", "can12slim", ["NIXIE"]),
    "La Croix": ("LAC", "Beverages", "can12std", ["LA CROIX"]),
    "Liquid Death": ("LD", "Beverages", "can16", ["LIQUID DEATH"]),
    "Boom Chicka Pop": ("BCP", "Snacks", "bagPop3", ["BOOM CHICKA"]),
    "Kettle Chips": ("KET", "Snacks", "bagChip5", ["KETTLE"]),
    "Route 66 Chips": ("R66", "Snacks", "bagChip5", ["ROUTE 66"]),
    "Lesser Evil": ("LEV", "Snacks", "bagPop3", ["LESSER EVIL"]),
    "Boulder Canyon": ("BDC", "Snacks", "bagChip5", ["BOULDER CANYON"]),
    "Mi Nina": ("MN", "Salsas", "jar13", ["MI NINA", "MINA"]),
    "Humble Chips": ("HUM", "Snacks", "bagChip5", ["HUMBLE"]),
    "The Good Crisp Company": ("TGC", "Snacks", "tubeChip", ["GOOD CRISP"]),
    "Back to Nature": ("BTN", "Crackers", "boxCracker", ["BACK TO NATURE"]),
    "Patagonia Provisions": ("PAT", "Soups", "cartonSoup", ["PATAGONIA"]),
    "Flackers": ("FLA", "Crackers", "boxCracker", ["FLACKERS"]),
    "Simple Mills": ("SML", "Crackers", "boxCracker", ["SIMPLE MILLS"]),
    "Tate's Bake Shop": ("TAT", "Cookies", "boxCookie", ["TATE'S", "TATES"]),
    "Pacific Foods": ("PCF", "Soups", "cartonSoup", ["PACIFIC"]),
    "Native Forest": ("NFR", "Canned Goods", "canOlive", ["NATIVE FOREST"]),
    "Arrowhead Mills": ("AHM", "Baking", "bagFlour", ["ARROWHEAD"]),
    "Cascadian Farm": ("CAS", "Frozen", "bagFrozen", ["CASCADIAN"]),
    "Woodstock": ("W", "Grocery", "can15", ["WOODSTOCK"]),
    "Field Day": ("FD", "Canned Goods", "can15", ["FIELD DAY"]),
    "Amy's": ("AM", "Frozen Meals", "boxFrozen", ["AMY'S", "AMYS"]),
    "Annie's": ("AN", "Grocery", "boxMix", ["ANNIE'S", "ANNIES"]),
    "Rao's": ("RA", "Sauces", "jar24", ["RAO'S", "RAOS"]),
    "King Arthur": ("KA", "Baking", "bagFlour", ["KING ARTHUR"]),
    "Bob's Red Mill": ("BRM", "Baking", "bagFlour", ["BOB'S RED MILL", "BOBS RED MILL"]),
    "Late July": ("LJ", "Snacks", "bagChip8", ["LATE JULY"]),
}

FORMATS = {
    "can12slim": (58, 123, 58, 355), "can12std": (66, 115, 66, 355),
    "can16": (66, 123, 66, 473), "tubeChip": (75, 230, 75, 100),
    "bagPop3": (160, 220, 55, 85), "bagChip5": (170, 220, 55, 142),
    "bagChip8": (200, 260, 70, 227), "bagChip12": (230, 300, 80, 340),
    "boxCracker": (140, 200, 55, 170), "boxCookie": (160, 200, 55, 200),
    "boxBar": (130, 160, 40, 170), "boxCereal": (190, 280, 65, 340),
    "boxMix": (150, 200, 45, 400), "cartonSoup": (95, 160, 95, 900),
    "cartonBev": (85, 210, 85, 950), "canOlive": (66, 115, 66, 200),
    "bagFlour": (130, 200, 70, 900), "bagFrozen": (150, 200, 45, 280),
    "jar13": (60, 90, 60, 370),
    "jar24": (92, 145, 92, 780),
    "fbox12": (185, 230, 50, 380),
    "can15": (75, 110, 75, 460),
    "spice": (45, 95, 45, 75),
}

EXCLUDE = {
    "Humble Chips": ("TOOTHPASTE", "MOUTHWASH", "FLOSS", "BRUSH", "SOAP",
                    "DEODORANT", "TABLETS", "CO "),
    "Mi Nina": ("CITRUS MAGIC", "SHEA MOISTURE", "MYCHELLE", "ANDALOU",
                "EARTH FRIENDLY"),
    "Woodstock": ("FESTIVAL", "WOODSTOCK FARMS"),
    "Amy's": ("AMY'S KITCHEN ORG",),
    "Rao's": ("RAOS HOMEMADE",),
}

PACK = re.compile(r"(\d+)\s*/\s*(\d+(?:\.\d+)?)\s*(OZ|FZ|LB|CT|G)\b", re.I)
SKU = re.compile(r"\[UNFI #(\d+)\]")
G = {"OZ": 28.3495, "FZ": 29.5735, "LB": 453.592, "G": 1.0, "CT": 1.0}


def get(url: str, timeout: int = 30, tries: int = 5) -> bytes:
    """Serve sitemaps from the local cache; retry rate limits and transient 5xx."""
    if url.startswith("https://citymarket.provisions.coop/"):
        tail = url.rsplit("/", 1)[-1]
        local = CACHE / ("index.xml" if tail == "sitemap.xml" else tail)
        if local.is_file():
            return local.read_bytes()
    delay = 5.0
    for attempt in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": UA,
                                                  "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == tries - 1:
                raise
            ra = e.headers.get("Retry-After")
            wait = float(ra) if ra and ra.isdigit() else delay
            print(f"    {e.code}, waiting {wait:.0f}s")
            time.sleep(wait)
            delay *= 2
    raise RuntimeError("unreachable")


def fmt_for(size: float, unit: str, cat: str, default: str, desc: str) -> str:
    d = desc.lower()
    if "bar" in d:
        return "boxBar"
    if "cookie" in d:
        return "boxCookie"
    if "cracker" in d:
        return "boxCracker"
    if "cereal" in d or "granola" in d:
        return "boxCereal"
    if "mix" in d:
        return "boxMix"
    if "soup" in d or "broth" in d or "stock" in d:
        return "cartonSoup"
    if "milk" in d or "beverage" in d:
        return "cartonBev"
    if cat == "Spices":
        return "spice"
    if cat in ("Cookies", "Crackers", "Salsas", "Frozen Meals", "Sauces"):
        return "fbox12" if cat == "Frozen Meals" else \
               "jar24" if cat == "Sauces" else default
    u = unit.upper()
    if u == "FZ":
        return "can12std" if size <= 13 else "can16" if size <= 20 else "can12std"
    if u == "OZ":
        if size <= 3:
            return "bagPop3"
        if size <= 6:
            return "bagChip5"
        if size <= 9:
            return "bagChip8"
        if size <= 16:
            return "bagChip12"
        return "bagFlour"
    return default


def sync() -> int:
    files = {p.stem for p in DIR.glob("*.webp")}
    MANIFEST.write_text(json.dumps(sorted(files)))
    return len(files)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", required=True, choices=sorted(BRANDS))
    ap.add_argument("--pages", type=int, default=40)
    ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    prefix, cat, default, needles = BRANDS[a.brand]
    print(f"{a.brand} — needles {needles}")

    rows = []
    smap = "https://citymarket.provisions.coop/sitemap.xml"
    try:
        index = get(smap).decode("utf-8", "replace")
    except Exception as e:
        print(f"  sitemap index: {e}")
        index = ""
    maps = [u for u in re.findall(r"<loc>\s*(.*?)\s*</loc>", index, re.S)
            if "products" in u]
    print(f"  {len(maps)} product sitemaps")
    for sm in maps[:a.pages]:
        try:
            raw = get(sm).decode("utf-8", "replace")
        except Exception as e:
            print(f"  {sm.split('/')[-1]}: {e}")
            continue
        for block in re.findall(r"<url>(.*?)</url>", raw, re.S):
            t = re.search(r"<image:title>(.*?)</image:title>", block, re.S)
            if not t:
                continue
            title = t.group(1).replace("&amp;", "&").strip()
            if not any(n in title.upper() for n in needles):
                continue
            if any(x in title.upper() for x in EXCLUDE.get(a.brand, ())):
                continue
            img = re.search(r"<image:loc>(.*?)</image:loc>", block, re.S)
            loc = re.search(r"<loc>(.*?)</loc>", block, re.S)
            rows.append({"title": title,
                         "image": (img.group(1).replace("&amp;", "&") if img else ""),
                         "url": (loc.group(1) if loc else "")})
        print(f"  {sm.split('/')[-1]}: {len(rows)} matched so far")
        time.sleep(1.5)

    con = sqlite3.connect(DB)
    taken = {r[0] for r in con.execute("select code from product")}
    seen = {(b.lower(), d.lower()) for b, d in con.execute("select brand, description from product")}
    n = 0

    for r in rows:
        title = r["title"]
        m = PACK.search(title)
        if not m:
            continue
        size, unit = float(m.group(2)), m.group(3)
        desc = SKU.sub("", title)
        desc = PACK.sub("", desc).strip(" -")
        words = a.brand.replace("'", "").upper().split()
        parts = desc.split()
        while parts and parts[0].upper().strip("'") in words:
            parts.pop(0)
        desc = " ".join(parts).strip(" -")
        if not desc or (a.brand.lower(), desc.lower()) in seen:
            continue
        seen.add((a.brand.lower(), desc.lower()))

        fmt = fmt_for(size, unit, cat, default, desc)
        w, h, d, wt = FORMATS[fmt]
        grams = int(size * G[unit.upper()])
        sku = (SKU.search(title).group(1) if SKU.search(title) else "")
        img = r["image"]
        if img and "Image_Coming_Soon" in img:
            img = ""

        i = 1
        while f"{prefix}{i:03d}" in taken:
            i += 1
        code = f"{prefix}{i:03d}"
        taken.add(code)
        print(f"  {code}  {desc}  [{fmt}] {grams}g")
        if a.dry_run:
            continue

        con.execute(
            "insert into product (code, upc, brand, description, category, format, "
            "width_mm, height_mm, depth_mm, weight_g, velocity, margin, verified, source_url) "
            "values (?,?,?,?,?,?,?,?,?,?,?,?,0,?)",
            (code, sku.zfill(11)[-11:], a.brand, desc, cat, fmt, w, h, d, grams,
             8 + (n * 7) % 22, 0.25 + (n % 14) / 100.0, r["url"]))
        n += 1
        if img and not a.no_images:
            try:
                im = Image.open(io.BytesIO(get(img))).convert("RGBA")
                im.thumbnail((960, 480))
                im.save(DIR / f"{code}.webp", "WEBP", quality=88, method=6)
            except Exception as e:
                print(f"    image: {e}")

    con.commit()
    con.close()
    if not a.dry_run:
        print(f"\nadded {n}; manifest now {sync()}")


main()