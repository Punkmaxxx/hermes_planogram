# ruff: noqa
#!/usr/bin/env python3
"""Prefer real slugs over null placeholders; match duplicates by GTIN or name."""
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

src = sub(src, 'def parse_index(html: str) -> list[tuple[str, str, str]]:\n'
              '    out, seen = [], set()\n'
              '    for m in LINK.finditer(html):\n'
              '        slug, gtin = m.group(1), m.group(2)\n'
              '        if gtin in seen:\n'
              '            continue\n'
              '        seen.add(gtin)\n'
              '        nm = NAME.search(html[m.end(): m.end() + 300])\n'
              '        name = nm.group(1).strip() if nm else ""\n'
              '        if not name or name.lower() == "null":\n'
              '            name = slug.replace("-", " ").title()\n'
              '        out.append((slug, gtin, name))\n'
              '    return out',
         'def norm(text: str) -> str:\n'
         '    return re.sub(r"[^a-z0-9]", "", text.lower())\n'
         '\n'
         '\n'
         'def parse_index(html: str) -> list[tuple[str, str, str]]:\n'
         '    best: dict[str, tuple[str, str]] = {}\n'
         '    for m in LINK.finditer(html):\n'
         '        slug, gtin = m.group(1), m.group(2)\n'
         '        nm = NAME.search(html[m.end(): m.end() + 300])\n'
         '        name = nm.group(1).strip() if nm else ""\n'
         '        if not name or name.lower() == "null":\n'
         '            name = slug.replace("-", " ").title()\n'
         '        prev = best.get(gtin)\n'
         '        if prev is None or (prev[0] == "null" and slug != "null"):\n'
         '            best[gtin] = (slug, name)\n'
         '    return [(slug, gtin, name) for gtin, (slug, name) in best.items()]',
         "parse_index rewritten")

src = sub(src,
         '    known = {key(r[0]) for r in con.execute("SELECT upc FROM product")}',
         '    known_upc = {key(r[0]) for r in con.execute("SELECT upc FROM product") if r[0]}\n'
         '    known_desc = {norm(r[0]) for r in con.execute("SELECT description FROM product")}',
         "two-key known set")
src = sub(src,
         '        if upc in known:\n            skipped += 1\n            continue',
         '        if upc in known_upc or norm(name) in known_desc:\n'
         '            skipped += 1\n            continue',
         "two-key dedupe")

src = sub(src,
         '        (code, key(upc))\n        for code, upc in con.execute("SELECT code, upc FROM product WHERE brand=\'Woodstock\'")',
         '        (code, key(upc or ""), norm(desc or ""))\n'
         '        for code, upc, desc in con.execute(\n'
         '            "SELECT code, upc, description FROM product WHERE brand=\'Woodstock\'")',
         "sprite targets carry description")
src = sub(src,
         '    for code, upc in targets:\n'
         '        hit = pages.get(upc)\n',
         '    by_desc = {norm(n): g for g, (_, n) in pages.items()}\n'
         '    for code, upc, desc in targets:\n'
         '        hit = pages.get(upc) or pages.get(by_desc.get(desc, ""))\n',
         "sprite lookup by description")

if not GO:
    print("\ndry run — re-run with --go")
    raise SystemExit(0)

shutil.copy2(T, T.with_suffix(".py.bak"))
T.write_text(src)
py_compile.compile(str(T), doraise=True)
print("compiled clean")
