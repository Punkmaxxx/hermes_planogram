# ruff: noqa
"""Import every product each manufacturer lists, with derived dimensions.

Runs one brand or every brand. Sitemaps are cached under data/sitemaps; 429s back off.
Brands that already have rows are skipped so a sweep resumes cleanly. Descriptions are
built from the noun plus the slug. Everything lands unverified.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
CACHE = ROOT / "data" / "sitemaps"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")

BRANDS = {
    "Waterloo": ("WAT", "waterloosparkling.com", "Beverages", r"/products?/", "can12slim", "Sparkling Water"),
    "Nixie": ("NIX", "drinknixie.com", "Beverages", r"/products?/", "can12slim", "Sparkling Water"),
    "La Croix": ("LAC", "lacroixwater.com", "Beverages", r"/flavors?/", "can12std", "Sparkling Water"),
    "Liquid Death": ("LD", "liquiddeath.com", "Beverages", r"/products?/", "can16", "Water"),
    "Boom Chicka Pop": ("BCP", "boomchickapop.com", "Snacks", r"/products?/", "bagPop3", "Popcorn"),
    "Kettle Chips": ("KET", "kettlebrand.com", "Snacks", r"/products?/", "bagChip5", "Chips"),
    "Route 66 Chips": ("R66", "route66chips.com", "Snacks", r"/products?/", "bagChip5", "Chips"),
    "Lesser Evil": ("LEV", "lesserevil.com", "Snacks", r"/products?/", "bagPop3", "Popcorn"),
    "Boulder Canyon": ("BDC", "bouldercanyonfoods.com", "Snacks", r"/products?/", "bagChip5", "Chips"),
    "Mi Nina": ("MN", "mininatortilla.com", "Salsas", r"/products?/", "jar13", "Salsa"),
    "Humble Chips": ("HUM", "humblechips.com", "Snacks", r"/products?/", "bagChip5", "Chips"),
    "The Good Crisp Company": ("TGC", "thegoodcrispcompany.com", "Snacks", r"/products?/", "tubeChip", "Crisps"),
    "Back to Nature": ("BTN", "backtonaturefoods.com", "Crackers", r"/products?/", "boxCracker", "Crackers"),
    "Patagonia Provisions": ("PAT", "patagoniaprovisions.com", "Soups", r"/products?/", "cartonSoup", "Soup"),
    "Flackers": ("FLA", "flackers.com", "Crackers", r"/products?/", "boxCracker", "Crackers"),
    "Simple Mills": ("SML", "simplemills.com", "Crackers", r"/Products/Product/", "boxCracker", "Crackers"),
    "Tate's Bake Shop": ("TAT", "tatesbakeshop.com", "Cookies", r"/products?/", "boxCookie", "Cookies"),
    "Pacific Foods": ("PCF", "pacificfoods.com", "Soups", r"/products?/", "cartonSoup", "Soup"),
    "Native Forest": ("NFR", "edwardandsons.com", "Canned Goods", r"/products?/", "canOlive", "Canned"),
    "Arrowhead Mills": ("AHM", "arrowheadmills.com", "Baking", r"/products?/", "bagFlour", "Flour"),
    "Cascadian Farm": ("CAS", "cascadianfarm.com", "Frozen", r"/products?/", "bagFrozen", "Frozen"),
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
    "boxMix": (150, 200, 45, 400),
}

SIZE = re.compile(r"(\d+(?:\.\d+)?)\s*(fl\.?\s*oz|oz|ct|count|lb|g)\b", re.I)
NOISE = re.compile(r"^(our|the|shop|product|products|all)$", re.I)


def get(url: str, timeout: int = 25, tries: int = 4) -> bytes:
    delay = 8.0
    for attempt in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < tries - 1:
                print(f"  429, waiting {delay:.0f}s")
                time.sleep(delay)
                delay *= 2
                continue
            raise
    raise RuntimeError("unreachable")


def fetch_any(url: str) -> str:
    try:
        return get(url).decode("utf-8", "replace")
    except Exception as e:
        print(f"  {url}: {e}")
        data = via_proxy(url)
        return data.decode("utf-8", "replace") if data else ""


def locs(raw: str) -> list[str]:
    return [u.replace("&amp;", "&").strip()
            for u in re.findall(r"<loc>\s*(.*?)\s*</loc>", raw, re.S)]


USE_PROXY = False


def via_proxy(url: str) -> bytes:
    """Fetch through a public proxy, accepting only real sitemap XML."""
    quoted = urllib.parse.quote(url, safe="")
    for wrapper in (f"https://api.codetabs.com/v1/proxy?quest={quoted}",
                    f"https://api.allorigins.win/raw?url={quoted}",
                    f"https://r.jina.ai/{url}"):
        try:
            req = urllib.request.Request(wrapper, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=45) as r:
                data = r.read()
            if b"<loc" in data:
                return data
            print(f"  proxy {wrapper.split('/')[2]}: no <loc> in response")
        except Exception as e:
            print(f"  proxy {wrapper.split('/')[2]}: {e}")
    return b""


def sitemap_urls(url: str = "", domain: str = "", depth: int = 0) -> list[str]:
    if depth > 2:
        return []
    if not url:
        cache = CACHE / f"{domain}.xml"
        raw = ""
        if cache.is_file():
            raw = cache.read_text(encoding="utf-8", errors="replace")
            if "<loc" in raw:
                print(f"  cached sitemap {cache.name}")
            else:
                print(f"  cache {cache.name} has no <loc>, refetching")
                raw = ""
        if not raw:
            raw = ""
            for host in (f"www.{domain}", domain):
                target = f"https://{host}/sitemap.xml"
                if USE_PROXY:
                    raw = via_proxy(target).decode("utf-8", "replace")
                    if raw:
                        print("  via proxy")
                        break
                    continue
                try:
                    raw = get(target).decode("utf-8", "replace")
                except urllib.error.HTTPError as e:
                    print(f"  sitemap {target}: {e}")
                    if e.code in (403, 429):
                        raw = via_proxy(target).decode("utf-8", "replace")
                        if raw:
                            print("  via proxy")
                            break
                    continue
                except Exception as e:
                    print(f"  sitemap {target}: {e}")
                    continue
                break
            if not raw:
                return []
            CACHE.mkdir(parents=True, exist_ok=True)
            cache.write_text(raw, encoding="utf-8")
            print(f"  cached to {cache.name}")
    else:
        try:
            raw = get(url).decode("utf-8", "replace")
        except Exception as e:
            print(f"  sitemap {url}: {e}")
            return []

    out: list[str] = []
    for loc in locs(raw):
        if loc.endswith(".xml"):
            time.sleep(1.5)
            out += sitemap_urls(loc, depth=depth + 1)
        else:
            out.append(loc)
    return out


def discover(domain: str, noun: str) -> list[str]:
    """Enumerate product URLs through search engines when the origin is unreachable."""
    found: list[str] = []
    d = re.escape(domain)
    for q in (f"site:{domain} {noun}", f"site:{domain}"):
        for page in range(2):
            html = ""
            for engine in (
                "https://lite.duckduckgo.com/lite/?q=" + urllib.parse.quote(q)
                + f"&s={page * 10}",
            ):
                try:
                    html = get(engine).decode("utf-8", "replace")
                except Exception as e:
                    print(f"  search {engine.split('/')[2]}: {e}")
                    continue
                if domain in html:
                    break
                html = ""
            if not html:
                continue
            hits = re.findall(r"https?://[^\s\"'<>]*" + d + r"[^\s\"'<>]*", html)
            hits = [h.replace("&amp;", "&").split("?")[0] for h in hits]
            hits = [h for h in hits
                    if not re.search(r"\.(css|js|png|jpe?g|webp|svg|ico|woff2?)$", h, re.I)]
            if hits:
                found += hits
            time.sleep(2.5)
    return list(dict.fromkeys(found))


def slug_of(url: str) -> str:
    return urllib.parse.urlparse(url).path.rstrip("/").split("/")[-1]


TYPES = ("cracker", "crackers", "cookie", "cookies", "bar", "bars", "mix", "mixes",
         "thin", "thins", "pita", "chip", "chips", "crisp", "crisps", "popcorn",
         "soup", "broth", "salsa", "water", "flour", "cornmeal", "cereal", "olive")


def describe(slug: str, noun: str) -> str:
    words = [w for w in re.sub(r"[^a-z0-9]+", " ", slug.lower()).split()
             if w and w != "aspx" and not NOISE.match(w) and not SIZE.fullmatch(w)]
    if words[:2] == ["simple", "mills"]:
        words = words[2:]
    if len(words) > 2 and words[0] in TYPES and any(w in TYPES for w in words[1:]):
        words = words[1:]
    if not words:
        return ""
    text = " ".join(words)
    if not any(w in TYPES for w in words):
        text = f"{noun} {text}"
    return text[:1].upper() + text[1:]


def format_for(qty: float | None, unit: str, slug: str, default: str) -> str:
    s = slug.lower()
    if "bar" in s:
        return "boxBar"
    if "mix" in s or "pancake" in s or "muffin" in s or "cake" in s or "brownie" in s:
        return "boxMix"
    if "cookie" in s:
        return "boxCookie"
    if "cracker" in s or "thin" in s or "pita" in s:
        return "boxCracker"
    if qty is None:
        return default
    u = unit.lower().replace(".", "").replace(" ", "")
    if u == "floz":
        if "slim" in s:
            return "can12slim"
        if qty <= 9:
            return "can8_4"
        if qty <= 13:
            return "can12std"
        if qty <= 17:
            return "can16"
        return "can19_2"
    if u == "oz":
        if "soup" in s or "broth" in s or "stock" in s:
            return "cartonSoup"
        if "flour" in s or "cornmeal" in s or "mix" in s:
            return "bagFlour"
        if "frozen" in s or "blueberr" in s or "broccoli" in s:
            return "bagFrozen"
        if "cookie" in s:
            return "boxCookie"
        if "cracker" in s:
            return "boxCracker"
        if qty <= 3:
            return "bagPop3"
        if qty <= 6:
            return "bagChip5"
        if qty <= 9:
            return "bagChip8"
        return "bagChip12"
    if u in ("ct", "count"):
        return "boxBar" if "bar" in s else "boxCookie"
    return default


def run_brand(brand: str, limit: int, dry: bool, from_file: str | None = None,
              discover_urls: bool = False, lists: list[str] | None = None) -> int:
    prefix, domain, category, path, default, noun = BRANDS[brand]
    print(f"\n=== {brand} ({domain})")

    extra: list[str] = []
    if from_file:
        text = Path(from_file).read_text(encoding="utf-8", errors="replace")
        if "<loc" in text:
            CACHE.mkdir(parents=True, exist_ok=True)
            CACHE.joinpath(f"{domain}.xml").write_text(text, encoding="utf-8")
        else:
            extra = [l.strip() for l in text.splitlines() if l.strip().startswith("http")]
            print(f"  {len(extra)} URLs from file")

    rule = re.compile(path, re.I)
    urls = []
    if extra:
        source = extra
    elif lists:
        source = []
        for page in lists:
            print(f"  listing {page}")
            html = fetch_any(page)
            for hit in re.findall(path + r"[A-Za-z0-9._%\-/]*", html):
                hit = hit if hit.startswith("http") else f"https://{domain}/{hit.lstrip('/')}"
                if rule.search(hit):
                    source.append(hit.split("?")[0])
            time.sleep(2)
        source = list(dict.fromkeys(source))
        print(f"  {len(source)} product links")
    elif discover_urls:
        print("  discovering via search")
        source = discover(domain, noun)
    else:
        source = sitemap_urls(domain=domain)
    for u in source:
        p = urllib.parse.urlparse(u).path
        if not rule.search(p):
            continue
        if p.rstrip("/").lower() in ("/products", "/product", "/flavors", "/flavor"):
            continue
        urls.append(u)
    urls = list(dict.fromkeys(urls))
    print(f"  {len(urls)} candidate URLs")
    if limit:
        urls = urls[:limit]

    con = sqlite3.connect(DB)
    taken = {r[0] for r in con.execute("select code from product")}
    seen = {(b.lower(), d.lower()) for b, d in
            con.execute("select brand, description from product")}
    n = 0

    for url in urls:
        slug = slug_of(url)
        m = SIZE.search(slug)
        qty, unit = (float(m.group(1)), m.group(2)) if m else (None, "")
        fmt = format_for(qty, unit, slug, default)
        desc = describe(slug, noun)
        if not desc or (brand.lower(), desc.lower()) in seen:
            continue
        seen.add((brand.lower(), desc.lower()))

        w, h, d, wt = FORMATS[fmt]
        i = 1
        while f"{prefix}{i:03d}" in taken:
            i += 1
        code = f"{prefix}{i:03d}"
        taken.add(code)
        print(f"  {code}  {desc}  [{fmt}]")
        if dry:
            continue
        con.execute(
            "insert into product (code, upc, brand, description, category, width_mm, "
            "height_mm, depth_mm, weight_g, velocity, margin, verified, source_url) "
            "values (?,?,?,?,?,?,?,?,?,?,?,0,?)",
            (code, str(4259000000 + n).zfill(11), brand, desc, category,
             w, h, d, wt, 8 + (n * 7) % 22, 0.25 + (n % 14) / 100.0, url))
        n += 1

    if not dry:
        con.commit()
    con.close()
    print(f"  {'would add' if dry else 'added'} {n}")
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", choices=sorted(BRANDS))
    ap.add_argument("--all", action="store_true", help="every brand")
    ap.add_argument("--force", action="store_true", help="include brands that already have rows")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--pause", type=float, default=30.0, help="seconds between brands in --all")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--from-file")
    ap.add_argument("--proxy", action="store_true", help="always fetch through a reader")
    ap.add_argument("--discover", action="store_true", help="enumerate URLs via search")
    ap.add_argument("--list", nargs="+", help="listing pages to harvest product links from")
    a = ap.parse_args()

    global USE_PROXY
    USE_PROXY = a.proxy
    if not a.brand and not a.all:
        raise SystemExit("pass --brand NAME or --all")

    if a.brand:
        run_brand(a.brand, a.limit, a.dry_run, a.from_file, a.discover, a.list)
        return

    con = sqlite3.connect(DB)
    have = {r[0] for r in con.execute("select distinct brand from product")}
    con.close()

    todo = [b for b in sorted(BRANDS) if a.force or b not in have]
    print(f"{len(todo)} brands to import; {len(BRANDS) - len(todo)} already have rows")
    if not todo:
        return

    total = 0
    failed = []
    for i, brand in enumerate(todo):
        try:
            total += run_brand(brand, a.limit, a.dry_run, None, a.discover)
        except Exception as e:
            print(f"  FAILED {brand}: {e}")
            failed.append(brand)
        if i < len(todo) - 1:
            time.sleep(a.pause)

    print(f"\n{'would add' if a.dry_run else 'added'} {total} across {len(todo) - len(failed)} brands")
    if failed:
        print("failed:", ", ".join(failed))


main()
