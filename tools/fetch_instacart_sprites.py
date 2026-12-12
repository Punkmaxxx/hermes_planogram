# ruff: noqa
#!/usr/bin/env python3
# Fetch pack shots for a fixed code -> Instacart product-id map.
#
# Instacart product pages embed the full-size pack shot on its cloudfront
# product-image path. Every page is checked for the brand string before its
# image is taken, so a drifted id cannot silently attach the wrong pack.
#
# Report only unless --apply.
from __future__ import annotations

import argparse
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fetch_brand_sprites import download, shrink  # noqa: E402

SPRITES = ROOT / "web" / "sprites"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
IMG = re.compile(r"https://d2lnr5mha7bycj\.cloudfront\.net/product-image/file/[a-z_]+[a-z0-9-]+\.(?:png|jpg|jpeg|webp)")
PLACEHOLDER_BYTES = 3124

MAP = {
    "FD16": ("16375250", "field-day-organic-diced-tomatoes-14-5-oz"),
    "FD17": ("16375249", "field-day-organic-crushed-tomatoes-with-basil-in-tomato-puree-28-oz"),
    "FD19": ("16375257", "field-day-organic-tomato-paste-6-oz"),
    "FD037": ("69398049", "sparkling-soda-cola"),
    "FD039": ("66375733", "root-beer"),
    "FD55": ("2876813", "field-day-organic-black-bean-corn-salsa-16-oz"),
    "FD80": ("2359101", "field-day-cereal-organic-whole-grain-raisin-bran-14-oz"),
    "FD82": ("20849815", "field-day-cereal-corn-flakes-frosted-organic-15-oz"),
    "FD87": ("3146899", "field-day-maple-brown-sugar-instant-oatmeal-1-41-oz"),
    "FD88": ("3146742", "field-day-oatmeal-instant-apple-cinnamon-1-41-oz"),
    "FD99": ("21212713", "field-day-rice-organic-white-long-grain-thai-jasmine-32-oz"),
    "FD100": ("21219375", "field-day-white-rice-organic-indian-basmati-32-oz"),
    "FD137": ("69398049", "sparkling-soda-cola"),
    "FD153": ("106384911", "field-day-yellow-popping-corn"),
    "FD175": ("21426337", "field-day-ginger-organic-ground-1-6-oz"),
    "FD184": ("21430332", "field-day-saigon-cinnamon-organic-1-5-oz"),
    "FD186": ("27102588", "field-day-black-pepper-ground-1-9-oz"),
    "FD235": ("43661036", "field-day-organic-smooth-unsalted-tahini-16-oz"),
    "FD273": ("29494157", "field-day-organic-frozen-cheese-pizza-12-2-oz"),
    "FD300": ("80400", "field-day-organic-traditional-water-crackers-4-4-oz"),
    "FD318": ("187855", "field-day-black-beans-organic-15-oz"),
    "AN003": ("157008", "annie-s-homegrown-organic-bunny-fruit-snacks-variety-pack-0-8-oz"),
    "AN004": ("17095730", "annie-s-cheesy-baked-corn-puffs-certified-organic-4-000-oz"),
    "AN07": ("18394192", "annie-s-star-pasta-chicken-soup-certified-organic-non-gmo-14-000-oz"),
    "AN08": ("24326", "annie-s-shells-white-cheddar-macaroni-and-cheese-family-size-10-500-oz"),
    "AN10": ("17105211", "annie-s-organic-cheddar-bunnies-baked-snack-crackers-11-250-oz"),
    "AN11": ("26890", "annie-s-organic-cinnamon-whole-grain-bunny-graham-snacks-7-500-oz"),
    "AN013": ("2690145", "annie-s-organic-bunny-fruit-snacks-variety-pack-gluten-free-12-count-9-600-oz"),
    "AN018": ("16552", "annie-s-homegrown-bunny-grahams-friends-organic-chocolate-chip-chocolate-honey-7-oz"),
    "AN010": ("28965017", ""),
    "AN23": ("3247237", "annie-s-organic-frosted-oat-flakes-whole-grain-cereal-10-800-oz"),
    "AN24": ("17988184", "annie-s-gluten-free-organic-cinnabunnies-cinnamon-cereal-10-000-oz"),
    "AN25": ("2787895", "annie-s-cookies-chocolate-chip-8-4-oz"),
    "AN26": ("2790213", "annie-s-homegrown-oatmeal-raisin-cookies-8-4-oz"),
    "AN27": ("26804", "annie-s-snickerdoodle-bunny-grahams-gluten-free-6-750-oz"),
    "AN28": ("19519928", "annie-s-homegrown-bunny-grahams-organic-birthday-cake-7-5-oz"),
    "AN29": ("71355", "annie-s-cowgirl-ranch-salad-dressing-non-gmo-8-000-fl-oz"),
    "AN30": ("17691684", "annie-s-cowgirl-ranch-salad-dressing-non-gmo-8-000-fl-oz"),
    "AN31": ("16292575", "annie-s-homegrown-dressing-organic-goddess-8-fl-oz"),
    "AN32": ("79964", "annie-s-homegrown-natural-woodstock-dressing-8-fl-oz"),
    "AN036": ("29807251", "annie-s-fruit-flavored-snacks-organic-variety-pack-0-7-oz"),
    "AN059": ("481644", "annie-s-homegrown-classic-mild-cheddar-macaroni-cheese-micro-cup-mac-cheese-2-01-oz"),
    "AN063": ("2751641", "annie-s-macaroni-cheese-penne-four-cheese-5-5-oz"),
    "W05": ("166460", "woodstock-organic-super-sweet-cut-corn-10-oz"),
    "W019": ("3317644", "woodstock-organic-pistachios-dry-roasted-and-unsalted-7-oz"),
    "W025": ("16665436", "woodstock-organic-kosher-sliced-dill-pickles-24-fl-oz"),
    "W035": ("84006", "woodstock-diced-mangoes-organic-10-oz"),
    "W067": ("260390", "woodstock-organic-unsalted-smooth-peanut-butter-16-oz"),
    "W69": ("260299", "woodstock-unsalted-non-gmo-smooth-dry-roasted-almond-butter-16-oz"),
    "W077": ("284352", "woodstock-unsalted-organic-smooth-lightly-toasted-almond-butter-16-oz"),
    "W078": ("168570", "woodstock-organic-unsweetened-raisins-13-oz"),
    "W081": ("84012", "woodstock-organic-whole-blackberries-10-oz"),
    "W082": ("168551", "woodstock-organic-unsweetened-black-mission-figs-10-oz"),
    "W88": ("17725950", "woodstock-non-gmo-instant-oatmeal-16-oz"),
    "W096": ("260380", "woodstock-organic-whole-cashews-unsalted-7-oz"),
    "W113": ("168568", "woodstock-medjool-dates-organic-unsweetened-12-oz"),
    "W131": ("168542", "woodstock-walnuts-organic-halves-and-pieces-5-5-oz"),
    "W32": ("35919653", "woodstock-organic-vegetable-root-medley-blend-10-oz"),
    "W33": ("36601861", "woodstock-organic-mediterranean-vegetable-blend-10-oz"),
    "AM001": ("48180", "amy-s-kitchen-snacks-nacho-cheese-beans-6-oz"),
    "AM005": ("51830204", "amy-s-kitchen-dal-makhani-creamy-lentil-beans-14-2-oz"),
    "AM006": ("48728469", "amy-s-kitchen-gumbo-soups-14-oz"),
    "AM007": ("48728468", "amy-s-kitchen-pasta-fagioli-classic-italian-organic-soups-13-65-oz"),
    "AM009": ("44171", "amy-s-tamale-verde-black-bean-10-3-oz"),
    "AM018": ("24508", "amy-s-organic-soups-low-fat-black-bean-vegetable-14-5-oz"),
    "AM044": ("56668", "amy-s-kitchen-frozen-vegan-vegetable-lasagna-with-daiya-cheeze-gluten-free-9-0-oz"),
    "AM060": ("2570649", "amy-s-kitchen-bowls-mexican-casserole-9-5-oz"),
    "AM11": ("287297", "amy-s-kitchen-margherita-pizza-13-oz"),
    "AM13": ("16291638", "amy-s-kitchen-spinach-pizza-14-oz"),
    "AM14": ("44306", "amy-s-pizza-mushroom-olive-13-oz"),
    "PCF014": ("40072937", "pacific-foods-organic-chicken-tortilla-soup-16-3-oz"),
    "PCF015": ("44102452", ""),
    "PCF016": ("414521", "pacific-cream-of-celery-condensed-soup-12-oz"),
    "PCF017": ("27471019", "pacific-organic-chicken-and-wild-rice-soup-16-3-oz"),
    "PCF068": ("32112632", "pacific-foods-organic-chicken-bone-broth-with-black-garlic-shiitake-mushroom-32-fl-oz"),
    "PCF087": ("19621595", "pacific-original-oat-plant-based-pacific-foods-barista-series-original-oat-plant-based-beverage-32-fl-oz"),
    "LJ005": ("26162737", ""),
    "LJ007": ("36973074", "late-july-tortilla-chips-hawaiian-habanero-7-8-oz"),
    "LJ009": ("39801297", ""),
    "LJ010": ("39801299", "late-july-mild-salsa-15-5-oz"),
    "LJ011": ("17861616", "late-july-salsa-organic-medium-thick-and-chunky-15-5-oz"),
}


def page(url: str) -> str | None:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read().decode("utf-8", "replace")
    except Exception as e:
        print("   page failed: " + str(e))
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--must", default="field day")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    got = miss = 0
    have = {f.stem for f in SPRITES.glob("*.webp")}
    for code in sorted(MAP):
        if code in have:
            continue
        pid, slug = MAP[code]
        url = "https://www.instacart.com/products/" + pid + ("-" + slug if slug else "")
        html = page(url)
        if not html:
            miss += 1
            continue
        if args.must.lower() not in html.lower():
            print(code + "  brand not on page")
            miss += 1
            continue
        m = IMG.search(html)
        if not m:
            print(code + "  no product image")
            miss += 1
            continue
        img = m.group(0)
        print(code + "  " + img)
        if not args.apply:
            continue
        try:
            blob, ctype = download(img)
        except Exception as e:
            print("   fetch failed: " + str(e))
            miss += 1
            continue
        if not ctype.startswith("image/") or len(blob) < 2000 or len(blob) == PLACEHOLDER_BYTES:
            print("   unusable (%s, %d bytes)" % (ctype, len(blob)))
            miss += 1
            continue
        small = shrink(blob)
        (SPRITES / (code + ".webp")).write_bytes(small)
        print("   %d -> %d bytes webp" % (len(blob), len(small)))
        got += 1

    print("\n%d written, %d failed" % (got, miss))
    if not args.apply:
        print("rerun with --apply")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
