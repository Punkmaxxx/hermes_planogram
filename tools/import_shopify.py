# ruff: noqa
"""Import a brand's full catalogue from its Shopify products.json feed.

Variants carry titles and gram weights, so sizes come from the store rather than being
guessed from a slug. Brands not on Shopify fall back to tools/import_brand.py.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")

BRANDS = {
    "Waterloo": ("WAT", "waterloosparkling.com", "Beverages", "Sparkling Water", "can12slim"),
    "Nixie": ("NIX", "drinknixie.com", "Beverages", "Sparkling Water", "can12slim"),
    "Liquid Death": ("LD", "liquiddeath.com", "Beverages", "Water", "can16"),
    "Boom Chicka Pop": ("BCP", "boomchickapop.com", "Snacks", "Popcorn", "bagPop3"),
    "Kettle Chips": ("KET", "kettlebrand.com", "Snacks", "Chips", "bagChip5"),
    "Route 66 Chips": ("R66", "route66chips.com", "Snacks", "Chips", "bagChip5"),
    "Lesser Evil": ("LEV", "lesserevil.com", "Snacks", "Popcorn", "bagPop3"),
    "Boulder Canyon": ("BDC", "bouldercanyonfoods.com", "Snacks", "Chips", "bagChip5"),
    "Mi Nina": ("MN", "mininatortilla.com", "Salsas", "Salsa", "jar13"),
    "Humble Chips": ("HUM", "humblechips.com", "Snacks", "Chips", "bagChip5"),
    "The Good Crisp Company": ("TGC", "thegoodcrispcompany.com", "Snacks", "Crisps", "tubeChip"),
    "Back to Nature": ("BTN", "backtonaturefoods.com", "Crackers", "Crackers", "boxCracker"),
    "Patagonia Provisions": ("PAT", "patagoniaprovisions.com", "Soups", "Soup", "cartonSoup"),
    "Flackers": ("FLA", "flackers.com", "Crackers", "Crackers", "boxCracker"),
    "Simple Mills": ("SML", "simplemills.com", "Crackers", "Crackers", "boxCracker"),
    "Tate's Bake Shop": ("TAT", "tatesbakeshop.com", "Cookies", "Cookies", "boxCookie"),
    "Pacific Foods": ("PCF", "pacificfoods.com", "Soups", "Soup", "cartonSoup"),
    "Native Forest": ("NFR", "edwardandsons.com", "Canned Goods", "Canned", "canOlive"),
    "Arrowhead Mills": ("AHM", "arrowheadmills.com", "Baking", "Flour", "bagFlour"),
    "Cascadian Farm": ("CAS", "cascadianfarm.com", "Frozen", "Frozen", "bagFrozen"),
    "La Croix": ("LAC", "lacroixwater.com", "Beverages", "Sparkling Water", "can12std"),
}

FORMATS = {
    "can8_4": (53, 115, 53, 250),
    "can12slim": (58, 123, 58, 355),
    "can12std": (66, 115, 66, 355),
    "can16": (66, 123, 66, 473),
    "can19_2": (70, 145, 70, 568),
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
}

SIZE = re.compile(r"(\d+(?:\.\d+)?)\s*(fl\.?\s*oz|oz|ct|count|lb|g)\b", re.I)
PACK = re.compile(r"\d+\s*(pack|pk|case|ct)\b", re.I)


def get(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def feed(domain: str) -> list[dict]:
    hosts = [domain] if domain.startswith("www.") else [f"www.{domain}", domain]
    for host in hosts:
        for base in ("/products.json", "/collections/all/products.json"):
            found = _pages(f"https://{host}{base}")
            if found:
                print(f"  feed {host}{base}")
                return found
    return []


def _pages(base_url: str) -> list[dict]:
    out: list[dict] = []
    sep = "&" if "?" in base_url else "?"
    for page in range(1, 21):
        url = f"{base_url}{sep}limit=250&page={page}"
        data = None
        delay = 10.0
        for attempt in range(4):
            try:
                data = json.loads(get(url))
                break
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 3:
                    print(f"    429, waiting {delay:.0f}s")
                    time.sleep(delay)
                    delay *= 2
                    continue
                print(f"  {url}: {e}")
                return out
            except Exception as e:
                print(f"  {url}: {e}")
                return out
        if data is None:
            return out
        products = data.get("products") or []
        if not products:
            break
        out += products
        time.sleep(2.5)
    return out


def format_for(qty: float | None, unit: str, default: str, grams: float, category: str) -> str:
    if qty is not None:
        u = unit.lower().replace(".", "").replace(" ", "")
        if u == "floz":
            if qty <= 9:
                return "can8_4"
            if qty <= 13:
                return "can12std"
            if qty <= 17:
                return "can16"
            return "can19_2"
        if u == "oz":
            if qty <= 3:
                return "bagPop3"
            if qty <= 6:
                return "bagChip5"
            if qty <= 9:
                return "bagChip8"
            return "bagChip12"
        if u in ("ct", "count"):
            return "boxBar" if category == "Cookies" else "boxCookie"
    if grams:
        if category == "Beverages":
            return "can12std" if grams < 420 else "can16"
        if category in ("Snacks",):
            return "bagPop3" if grams < 120 else "bagChip5" if grams < 220 else "bagChip8"
        if category == "Frozen":
            return "bagFrozen"
        if category == "Baking":
            return "bagFlour"
        if category == "Soups":
            return "cartonSoup"
        if category == "Cookies":
            return "boxCookie"
        if category == "Crackers":
            return "boxCracker"
        if category == "Canned Goods":
            return "canOlive"
    return default


def run_brand(brand: str, limit: int, dry: bool) -> int:
    prefix, domain, category, noun, default = BRANDS[brand]
    print(f"\n=== {brand} ({domain})")
    products = feed(domain)
    print(f"  {len(products)} products in feed")
    if not products:
        print("  no feed — falling back to sitemap import")
        cmd = [sys.executable, "-m", "tools.import_brand", "--brand", brand, "--proxy"]
        if limit:
            cmd += ["--limit", str(limit)]
        if dry:
            cmd.append("--dry-run")
        subprocess.run(cmd, cwd=ROOT)
        return 0

    con = sqlite3.connect(DB)
    taken = {r[0] for r in con.execute("select code from product")}
    seen = {(b.lower(), d.lower()) for b, d in
            con.execute("select brand, description from product")}
    n = 0

    for prod in products:
        title = (prod.get("title") or "").strip()
        if not title:
            continue
        ptype = prod.get("product_type") or category
        for var in prod.get("variants") or []:
            vtitle = (var.get("title") or "").strip()
            if PACK.search(vtitle):
                continue
            label = "" if vtitle.lower() in ("", "default title") else vtitle
            desc = f"{title} {label}".strip()
            if (brand.lower(), desc.lower()) in seen:
                continue
            seen.add((brand.lower(), desc.lower()))

            grams = float(var.get("grams") or 0)
            m = SIZE.search(label) or SIZE.search(title)
            qty, unit = (float(m.group(1)), m.group(2)) if m else (None, "")
            fmt = format_for(qty, unit, default, grams, ptype)
            w, h, d, wt = FORMATS[fmt]
            weight = int(grams) if grams else wt

            i = 1
            while f"{prefix}{i:03d}" in taken:
                i += 1
            code = f"{prefix}{i:03d}"
            taken.add(code)

            print(f"  {code}  {desc}  [{fmt}] {weight}g")
            if dry:
                continue
            con.execute(
                "insert into product (code, upc, brand, description, category, width_mm, "
                "height_mm, depth_mm, weight_g, velocity, margin, verified) "
                "values (?,?,?,?,?,?,?,?,?,?,?,0)",
                (code, str(4259900000 + n).zfill(11), brand, desc, ptype,
                 w, h, d, weight, 8 + (n * 7) % 22, 0.25 + (n % 14) / 100.0))
            n += 1
            if limit and n >= limit:
                break
        if limit and n >= limit:
            break

    if not dry:
        con.commit()
    con.close()
    print(f"  {'would add' if dry else 'added'} {n}")
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", choices=sorted(BRANDS))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--pause", type=float, default=8.0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    if a.brand:
        run_brand(a.brand, a.limit, a.dry_run)
        return
    if not a.all:
        raise SystemExit("pass --brand NAME or --all")

    con = sqlite3.connect(DB)
    have = {r[0] for r in con.execute("select distinct brand from product")}
    con.close()
    todo = [b for b in sorted(BRANDS) if a.force or b not in have]

    total = 0
    failed = []
    for i, brand in enumerate(todo):
        try:
            total += run_brand(brand, a.limit, a.dry_run)
        except Exception as e:
            print(f"  FAILED {brand}: {e}")
            failed.append(brand)
        if i < len(todo) - 1:
            time.sleep(a.pause)
    print(f"\n{'would add' if a.dry_run else 'added'} {total} across {len(todo) - len(failed)} brands")
    if failed:
        print("no feed:", ", ".join(failed))


main()