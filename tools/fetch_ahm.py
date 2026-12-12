# ruff: noqa
#!/usr/bin/env python3
"""Fetch Arrowhead Mills sprites from the brand's own product grid.

arrowheadmills.com/products/ renders every product as a div.cpt__container
holding one img.product_img. This parses that grid, refuses to run unless it
still returns exactly EXPECTED products, and maps each slug onto the catalogue
code(s) it covers.

One page product can serve two codes (same product listed at two sizes) and the
five category stub rows borrow a sibling's shot. Sprites land in web/sprites as
<code>.webp; the manifest is rebuilt from disk at the end.

    .venv/bin/python3 -m tools.fetch_ahm --dry-run
    .venv/bin/python3 -m tools.fetch_ahm
"""

import argparse
import html
import io
import json
import re
import sys
from pathlib import Path

import httpx
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "sprites"
MANIFEST = OUT / "_manifest.json"
PROV = OUT / "_ahm.json"

PAGE = "https://arrowheadmills.com/products/"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
MAX_BYTES = 8 * 1024 * 1024
SIZE = 128
EXPECTED = 27

BLOCK = re.compile(
    r'<div class="cpt__container[^"]*">\s*'
    r'<a href="(?P<href>[^"]+)">'
    r'<img class="product_img" src="(?P<src>[^"]+)" alt="(?P<alt>[^"]*)">'
)

# slug -> catalogue codes. Several entries cover two sizes of the same product.
MAP: dict[str, tuple[str, ...]] = {
    "arrowhead-mills-organic-bread-flour": ("AHM020",),
    "organic-unbleached-all-purpose-flour": ("AHM022",),
    "organic-gluten-free-oat-pancake-and-waffle-mix": ("AHM014", "AHM001"),
    "organic-puffed-kamut-cereal": ("AHM005", "AHM006"),
    "puffed-rice-cereal": ("AHM003", "AHM029"),
    "puffed-corn-cereal": ("AHM027",),
    "puffed-millet-cereal": ("AHM028",),
    "puffed-wheat-cereal": ("AHM030",),
    "organic-bulgur-wheat": ("AHM009",),
    "multigrain-pancake-waffle-mix": ("AHM011",),
    "buttermilk-pancake-waffle-mix": ("AHM004", "AHM031"),
    "buckwheat-pancake-and-waffle-mix": ("AHM013",),
    "organic-yellow-popcorn": ("AHM002", "AHM008"),
    "organic-red-lentils": ("AHM016",),
    "organic-gluten-free-brown-rice-flour": ("AHM023",),
    "organic-flax-seed": ("AHM021",),
    "organic-gluten-free-all-purpose-flour": ("AHM024",),
    "organic-gluten-free-pancake-and-waffle-mix": ("AHM012",),
    "organic-green-lentils": ("AHM017", "AHM038"),
    "organic-pearled-barley": ("AHM015",),
    "organic-gluten-free-tapioca-flour": ("AHM010",),
    "organic-whole-wheat-flour-stone-ground": ("AHM025",),
    "organic-gluten-free-buckwheat-flour": ("AHM026",),
    "organic-gluten-free-millet-flour": ("AHM019",),
    "organic-spelt-flour": ("AHM018",),
    "organic-rye-flour": ("AHM007",),
    "organic-oat-flour": ("AHM032",),
}

# Category stubs: code -> donor code whose sprite stands in.
STUBS = {
    "AHM033": "AHM021",  # beans grains seeds
    "AHM034": "AHM020",  # flours
    "AHM035": "AHM029",  # cold hot cereals
    "AHM036": "AHM013",  # pancakes waffle mixes
    "AHM037": "AHM024",  # gluten free
}

# On the catalogue but no longer on the site.
KNOWN_UNMATCHED = {"AHM039", "AHM040", "AHM041"}
ALL_CODES = {f"AHM{n:03d}" for n in range(1, 42)}


def trim(im: Image.Image) -> Image.Image:
    """Crop the uniform border so the product fills the frame."""
    im = im.convert("RGBA")
    if im.width < 8 or im.height < 8:
        return im
    bg = Image.new("RGBA", im.size, im.getpixel((0, 0)))
    diff = ImageChops.difference(im.convert("RGB"), bg.convert("RGB")).convert("L")
    box = diff.point(lambda v: 255 if v > 12 else 0).getbbox()
    return im.crop(box) if box else im


def to_icon(raw: bytes) -> bytes:
    im = Image.open(io.BytesIO(raw))
    im.load()
    im = trim(im)
    im.thumbnail((SIZE, SIZE), Image.LANCZOS)
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    canvas.paste(im, ((SIZE - im.width) // 2, (SIZE - im.height) // 2), im)
    buf = io.BytesIO()
    canvas.save(buf, "WEBP", quality=80, method=6)
    return buf.getvalue()


def parse(page: str) -> list[tuple[str, str, str]]:
    found = []
    for m in BLOCK.finditer(page):
        slug = m.group("href").rstrip("/").rsplit("/", 1)[-1]
        found.append((slug, m.group("src"), html.unescape(m.group("alt")).strip()))
    return found


def fetch(client: httpx.Client, url: str) -> bytes | None:
    try:
        r = client.get(url)
        if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
            return None
        if len(r.content) > MAX_BYTES:
            return None
        return r.content
    except httpx.HTTPError:
        return None


def rebuild_manifest() -> int:
    codes = sorted(p.stem for p in OUT.glob("*.webp"))
    MANIFEST.write_text(json.dumps(codes))
    return len(codes)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="resolve and report, write nothing")
    ap.add_argument("--force", action="store_true", help="overwrite existing sprites")
    ap.add_argument("--no-stubs", action="store_true", help="skip the category stub rows")
    args = ap.parse_args()

    with httpx.Client(timeout=20, follow_redirects=True,
                      headers={"User-Agent": UA, "Referer": PAGE}) as client:
        r = client.get(PAGE)
        if r.status_code != 200:
            raise SystemExit(f"listing returned {r.status_code}")
        items = parse(r.text)

        print(f"parsed {len(items)} products from the grid (expecting {EXPECTED})")
        if len(items) != EXPECTED:
            for slug, _, alt in items:
                print(f"  {slug}  {alt}")
            raise SystemExit("count moved — update MAP before running")

        slugs = [s for s, _, _ in items]
        missing = [s for s in slugs if s not in MAP]
        if missing:
            raise SystemExit("unmapped slugs: " + ", ".join(missing))
        absent = [s for s in MAP if s not in slugs]
        if absent:
            raise SystemExit("mapped but gone from the page: " + ", ".join(absent))

        covered: set[str] = set()
        for s in slugs:
            covered.update(MAP[s])
        stray = covered - ALL_CODES
        if stray:
            raise SystemExit("codes not on the catalogue: " + ", ".join(sorted(stray)))

        if not args.no_stubs:
            covered.update(STUBS)
        unaccounted = ALL_CODES - covered - KNOWN_UNMATCHED
        if unaccounted:
            raise SystemExit("unaccounted catalogue rows: " + ", ".join(sorted(unaccounted)))

        OUT.mkdir(parents=True, exist_ok=True)
        prov = json.loads(PROV.read_text()) if PROV.is_file() else {}
        written = kept = failed = 0

        for slug, src, alt in items:
            codes = MAP[slug]
            print(f"\n{alt}")
            print(f"  {src}")
            print(f"  -> {', '.join(codes)}")
            for code in codes:
                dest = OUT / f"{code}.webp"
                if dest.exists() and not args.force:
                    print(f"     {code}  kept")
                    kept += 1
                    continue
                if args.dry_run:
                    print(f"     {code}  would write")
                    continue
                raw = fetch(client, src)
                if not raw:
                    print(f"     {code}  download failed")
                    failed += 1
                    continue
                try:
                    dest.write_bytes(to_icon(raw))
                except (OSError, ValueError) as exc:
                    print(f"     {code}  bad image: {exc}")
                    failed += 1
                    continue
                prov[code] = src
                written += 1
                print(f"     {code}  ok")

        if not args.no_stubs:
            for code, donor in sorted(STUBS.items()):
                dest = OUT / f"{code}.webp"
                src_file = OUT / f"{donor}.webp"
                print(f"\nstub {code} <- {donor}")
                if not src_file.is_file():
                    print(f"  donor {donor} has no sprite yet")
                    failed += 1
                    continue
                if dest.exists() and not args.force:
                    print("  kept")
                    kept += 1
                    continue
                if args.dry_run:
                    print("  would copy")
                    continue
                dest.write_bytes(src_file.read_bytes())
                prov[code] = f"stub:{donor}"
                written += 1
                print("  ok")

    print(f"\nwritten {written}  kept {kept}  failed {failed}")
    print("unmatched (no source on the site): " + ", ".join(sorted(KNOWN_UNMATCHED)))

    if args.dry_run:
        return 0

    PROV.write_text(json.dumps(prov, indent=1, sort_keys=True))
    print(f"manifest now {rebuild_manifest()} entries")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())