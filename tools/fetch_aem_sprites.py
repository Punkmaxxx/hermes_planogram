# ruff: noqa
#!/usr/bin/env python3
# Fetch pack shots from an AEM brand catalogue whose detail image is marked
# only by its render size.
#
# The product's own shot is an edgenet img with width="350" height="450" and no
# class; related-item thumbs carry class="full-width". Pages that never got art
# put image-unavailable.jpg in that slot and are skipped.
#
# Catalogue URLs come from the index page and carry the name in the slug; rows
# are matched on token overlap with title containment and an organic-mismatch
# penalty. Report only unless --apply.
from __future__ import annotations

import argparse
import difflib
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fetch_brand_sprites import download, fetch, shrink  # noqa: E402
from site_gtin import open_db  # noqa: E402

SPRITES = ROOT / "web" / "sprites"
DETAIL = re.compile(r'img src="(https://assets\.edgenet\.com/[^"]+)" width="350"', re.I)
LINK = re.compile(r"product\.([a-z0-9-]+?)\.html", re.I)
STOP = {"the", "and", "of", "a", "an", "with", "oz", "lb", "lbs", "g", "pack", "pk"}
PLACEHOLDER_BYTES = 3124


def norm(s: str) -> str:
    s = s.lower().replace("&", " and ").replace("'", "").replace(chr(8217), "")
    s = re.sub(r"\\bgf\\b", "gluten free", s)
    s = re.sub(r"(?<=\\d)(?=[a-z])|(?<=[a-z])(?=\\d)", " ", s)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def toks(s: str) -> set[str]:
    return {t for t in norm(s).split() if t not in STOP}


def score(desc: str, title: str) -> float:
    d, t = toks(desc), toks(title)
    if not d or not t:
        return 0.0
    pen = 0.9 if (("organic" in d) != ("organic" in t)) else 1.0
    if t <= d:
        return pen
    return pen * max(len(d & t) / len(d),
                     difflib.SequenceMatcher(None, norm(desc), norm(title)).ratio() * 0.95)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    ap.add_argument("--brand", required=True)
    ap.add_argument("--index-url", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--min-score", type=float, default=0.6)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    con = open_db(args.db)
    cols = {r[1] for r in con.execute("pragma table_info(product)")}
    for c in ("code", "description"):
        assert c in cols, "missing column " + c
    have = {p.stem for p in SPRITES.glob("*.webp")}
    rows = [(c, d) for c, d in con.execute(
        "select code, description from product where brand = ? order by code", (args.brand,))
        if c not in have]
    print("brand=" + args.brand + "  rows without art: " + str(len(rows)))

    index = fetch(args.index_url)
    if not index:
        print("index fetch failed")
        return 1
    slugs = sorted(set(LINK.findall(index)))
    print("  catalogue slugs: " + str(len(slugs)))

    pairs = []
    for code, desc in rows:
        for slug in slugs:
            s = score(desc, slug.replace("-", " "))
            if s >= args.min_score:
                pairs.append((s, code, desc, slug))
    pairs.sort(reverse=True)

    taken_rows, taken_slugs, chosen = set(), set(), []
    for s, code, desc, slug in pairs:
        if code in taken_rows or slug in taken_slugs:
            continue
        taken_rows.add(code)
        taken_slugs.add(slug)
        chosen.append((s, code, desc, slug))
    chosen.sort(key=lambda x: x[1])
    if args.limit:
        chosen = chosen[: args.limit]

    got = miss = 0
    for s, code, desc, slug in chosen:
        url = args.base.rstrip("/") + "/product." + slug + ".html"
        print("\n" + code + "  " + desc + "\n   %.2f  %s" % (s, slug))
        page = fetch(url)
        if not page:
            print("   page failed")
            miss += 1
            continue
        m = DETAIL.search(page)
        if not m:
            print("   no detail image")
            miss += 1
            continue
        img = urllib.parse.urljoin(url, m.group(1))
        print("   " + img)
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

    for code, desc in rows:
        if code not in taken_rows:
            print("  unmatched: " + code + "  " + desc)
    print("\n%d matched, %d written, %d failed, %d unmatched"
          % (len(chosen), got, miss, len(rows) - len(taken_rows)))
    if not args.apply:
        print("rerun with --apply")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
