# ruff: noqa
#!/usr/bin/env python3
"""Normalise GTIN matching and fix the Null name fallback."""
from __future__ import annotations

import py_compile
import shutil
import sys
from pathlib import Path

T = Path(__file__).resolve().parents[1] / "tools" / "woodstock.py"
GO = "--go" in sys.argv


def sub(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"FAIL {label}: {n} matches")
    print(f"  ok   {label}")
    return text.replace(old, new)


src = T.read_text()

src = sub(src, "def parse_index(html: str)", '''def key(gtin: str) -> str:
    """11-digit body: drop the case-indicator and the check digit."""
    g = gtin.strip()
    if len(g) == 14 and g[0] == "1":
        g = g[1:]
    return g[:11]


def parse_index(html: str)''', "key() helper")

src = sub(
    src,
    '        name = nm.group(1).strip() if nm else slug.replace("-", " ").title()',
    '        name = nm.group(1).strip() if nm else ""\n'
    '        if not name or name.lower() == "null":\n'
    '            name = slug.replace("-", " ").title()',
    "Null name fallback",
)
src = sub(
    src,
    '    known = {r[0][-12:] for r in con.execute("SELECT upc FROM product")}',
    '    known = {key(r[0]) for r in con.execute("SELECT upc FROM product")}',
    "known set normalised",
)
src = sub(
    src,
    '        upc = gtin[-12:]\n        if upc in known:',
    '        upc = key(gtin)\n        if upc in known:',
    "catalogue dedupe normalised",
)
src = sub(
    src,
    "    pages = {gtin[-12:]: slug for slug, gtin, _ in parse_index(load_index())}",
    "    pages = {key(gtin): (slug, gtin) for slug, gtin, _ in parse_index(load_index())}",
    "sprite page map normalised",
)
src = sub(
    src,
    "        (code, upc[-12:])\n",
    "        (code, key(upc))\n",
    "sprite targets normalised",
)
src = sub(
    src,
    '''        slug = pages.get(upc)
        if not slug:
            print(f"  {code}: no page for {upc}")
            continue
        try:
            page = fetch(
                f"https://woodstock-foods.com/the-goods/product.{slug}-{upc}.html",
                f"p_{upc}.html",
            ).decode("utf-8", "replace")''',
    '''        hit = pages.get(upc)
        if not hit:
            print(f"  {code}: no page for {upc}")
            continue
        slug, gtin = hit
        try:
            page = fetch(
                f"https://woodstock-foods.com/the-goods/product.{slug}-{gtin}.html",
                f"p_{gtin}.html",
            ).decode("utf-8", "replace")''',
    "sprite URL uses full GTIN",
)

if not GO:
    print("\ndry run — re-run with --go")
    raise SystemExit(0)

shutil.copy2(T, T.with_suffix(".py.bak"))
T.write_text(src)
py_compile.compile(str(T), doraise=True)
print("compiled clean")
