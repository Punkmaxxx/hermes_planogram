# ruff: noqa
"""Import a brand's products from Open Food Facts, with images.

OFF supplies net weight, a category and a front image, so rows land with a real weight
and a sprite in the same pass. Coverage is uneven by brand; anything missing falls back
to the listing scrapers.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sqlite3
import time
import urllib.parse
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
DIR = next((p for p in (ROOT / "web" / "sprites", ROOT / "data" / "sprites") if p.is_dir()),
           ROOT / "web" / "sprites")
MANIFEST = DIR / "_manifest.json"
UA = "PlanogramPrototype/1.0 (personal use)"
HOSTS = ("https://world.openfoodfacts.org", "https://us.openfoodfacts.org",
         "https://world.openfoodfacts.net")

BRANDS = {
    "Waterloo": ("WAT", "Beverages", "can12slim"),
    "Nixie": ("NIX", "Beverages", "can12slim"),
    "La Croix": ("LAC", "Beverages", "can12std"),
    "Liquid Death": ("LD", "Beverages", "can16"),
    "Boom Chicka Pop": ("BCP", "Snacks", "bagPop3"),
    "Kettle Chips": ("KET", "Snacks", "bagChip5"),
    "Route 66 Chips": ("R66", "Snacks", "bagChip5"),
    "Lesser Evil": ("LEV", "Snacks", "bagPop3"),
    "Boulder Canyon": ("BDC", "Snacks", "bagChip5"),
    "Mi Nina": ("MN", "Salsas", "jar13"),
    "Humble Chips": ("HUM", "Snacks", "bagChip5"),
    "The Good Crisp Company": ("TGC", "Snacks", "tubeChip"),
    "Back to Nature": ("BTN", "Crackers", "boxCracker"),
    "Patagonia Provisions": ("PAT", "Soups", "cartonSoup"),
    "Flackers": ("FLA", "Crackers", "boxCracker"),
    "Simple Mills": ("SML", "Crackers", "boxCracker"),
    "Tate's Bake Shop": ("TAT", "Cookies", "boxCookie"),
    "Pacific Foods": ("PCF", "Soups", "cartonSoup"),
    "Native Forest": ("NFR", "Canned Goods", "canOlive"),
    "Arrowhead Mills": ("AHM", "Baking", "bagFlour"),
    "Cascadian Farm": ("CAS", "Frozen", "bagFrozen"),
}

FORMATS = {
    "can8_4": (53, 115, 53, 250),
    "can12slim": (58, 123, 58, 355),
    "can12std": (66, 115, 66, 355),
    "can16": (66, 123, 66, 473),
    "tubeChip": (75, 230, 75, 100),
    "bagPop3": (160, 220, 55, 85),
    "bagChip5": (170, 220, 55, 142),
    "bagChip8": (200, 260, 70, 227),
    "bagChip12": (230, 300, 80, 340),
    "boxCracker": (140, 200, 55, 170),
    "boxCookie": (160, 200, 55, 200),
    "boxBar": (130, 160, 40, 170),
    "cartonSoup": (95, 160, 95, 900),
    "canOlive": (66, 115, 66, 200),
    "bagFlour": (130, 200, 70, 900),
    "bagFrozen": (150, 200, 45, 280),
    "jar13": (60, 90, 60, 370),
    "boxMix": (150, 200, 45, 400),
}

FIELDS = ("code,product_name,brands,quantity,product_quantity,categories_tags,"
          "image_front_url,image_url")


def get(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def category(tags: list[str], default: str) -> str:
    t = " ".join(tags).lower()
    for key, cat in (("crisp", "Snacks"), ("chip", "Snacks"), ("popcorn", "Snacks"),
                     ("snack", "Snacks"), ("water", "Beverages"), ("beverage", "Beverages"),
                     ("soup", "Soups"), ("broth", "Soups"), ("cookie", "Cookies"),
                     ("cracker", "Crackers"), ("frozen", "Frozen"), ("flour", "Baking"),
                     ("salsa", "Salsas"), ("canned", "Canned Goods")):
        if key in t:
            return cat
    return default


def format_for(grams: float, cat: str, default: str) -> str:
    if not grams:
        return default
    if cat == "Beverages":
        return "can12std" if grams < 420 else "can16"
    if cat == "Snacks":
        return "bagPop3" if grams < 120 else "bagChip5" if grams < 220 else "bagChip8"
    if cat == "Frozen":
        return "bagFrozen"
    if cat == "Baking":
        return "bagFlour"
    if cat == "Soups":
        return "cartonSoup"
    if cat == "Cookies":
        return "boxCookie"
    if cat == "Crackers":
        return "boxCracker"
    if cat == "Canned Goods":
        return "canOlive"
    return default


def sync() -> int:
    files = {p.stem for p in DIR.glob("*.webp")}
    MANIFEST.write_text(json.dumps(sorted(files)))
    return len(files)


def run_brand(brand: str, pages: int, no_images: bool, dry: bool) -> int:
    prefix, default_cat, default_fmt = BRANDS[brand]
    print(f"\n=== {brand}")

    tag = brand.lower().replace(" ", "-").replace("'", "")
    rows: list[dict] = []
    for page in range(1, pages + 1):
        q = urllib.parse.urlencode({"brands_tags": tag, "fields": FIELDS,
                                    "page_size": 100, "page": page})
        data = None
        for host in HOSTS:
            try:
                data = json.loads(get(f"{host}/api/v2/search?{q}"))
                break
            except urllib.error.HTTPError as e:
                print(f"  page {page} {host.split('/')[2]}: {e}")
                if e.code in (429, 500, 502, 503, 504):
                    time.sleep(4)
                    continue
                break
            except Exception as e:
                print(f"  page {page} {host.split('/')[2]}: {e}")
                continue
        if data is None:
            legacy = ("https://world.openfoodfacts.org/cgi/search.pl?search_simple=1"
                      "&action=process&json=1&page_size=100&page=" + str(page)
                      + "&tagtype_0=brands&tag_contains_0=contains&tag_0="
                      + urllib.parse.quote(brand))
            try:
                data = json.loads(get(legacy))
                print("  legacy endpoint")
            except Exception as e:
                print(f"  legacy: {e}")
                break
        got = data.get("products") or []
        if not got:
            break
        rows += got
        time.sleep(2)

    print(f"  {len(rows)} products returned")

    con = sqlite3.connect(DB)
    taken = {r[0] for r in con.execute("select code from product")}
    seen = {(b.lower(), d.lower()) for b, d in
            con.execute("select brand, description from product")}
    n = 0

    for p in rows:
        name = (p.get("product_name") or "").strip()
        if not name:
            continue
        key = (brand.lower(), name.lower())
        if key in seen:
            continue
        seen.add(key)

        grams = float(p.get("product_quantity") or 0)
        cat = category(p.get("categories_tags") or [], default_cat)
        fmt = format_for(grams, cat, default_fmt)
        w, h, d, wt = FORMATS[fmt]
        weight = int(grams) if grams else wt
        image = p.get("image_front_url") or p.get("image_url") or ""

        i = 1
        while f"{prefix}{i:03d}" in taken:
            i += 1
        code = f"{prefix}{i:03d}"
        taken.add(code)
        print(f"  {code}  {name}  [{fmt}] {weight}g")
        if dry:
            continue

        con.execute(
            "insert into product (code, upc, brand, description, category, width_mm, "
            "height_mm, depth_mm, weight_g, velocity, margin, verified, source_url) "
            "values (?,?,?,?,?,?,?,?,?,?,?,0,?)",
            (code, str(p.get("code") or "").zfill(11)[-11:], brand, name, cat,
             w, h, d, weight, 8 + (n * 7) % 22, 0.25 + (n % 14) / 100.0, image))
        n += 1

        if image and not no_images:
            try:
                im = Image.open(io.BytesIO(get(image))).convert("RGBA")
                im.thumbnail((960, 480))
                im.save(DIR / f"{code}.webp", "WEBP", quality=88, method=6)
            except Exception as e:
                print(f"    image: {e}")

    con.commit()
    con.close()
    if not dry:
        print(f"\nadded {n}; manifest now {sync()}")
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", choices=sorted(BRANDS))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--pages", type=int, default=3)
    ap.add_argument("--pause", type=float, default=12.0)
    ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if a.brand:
        run_brand(a.brand, a.pages, a.no_images, a.dry_run)
        return
    if not a.all:
        raise SystemExit("pass --brand NAME or --all")

    con = sqlite3.connect(DB)
    have = {r[0] for r in con.execute("select distinct brand from product")}
    con.close()
    todo = [b for b in sorted(BRANDS) if a.force or b not in have]
    print(f"{len(todo)} brands to try")

    total = 0
    thin = []
    for i, brand in enumerate(todo):
        try:
            got = run_brand(brand, a.pages, a.no_images, a.dry_run)
        except Exception as e:
            print(f"  FAILED {brand}: {e}")
            got = 0
        total += got
        if got < 5:
            thin.append(brand)
        if i < len(todo) - 1:
            time.sleep(a.pause)

    print(f"\n{'would add' if a.dry_run else 'added'} {total}")
    if thin:
        print("thin or empty (use the listing route):", ", ".join(thin))


main()
