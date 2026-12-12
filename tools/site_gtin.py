# ruff: noqa
#!/usr/bin/env python3
"""Harvest GTINs from a brand storefront and match them to catalogue rows.

Strategy 1: Shopify /products.json - variants carry barcode/SKU directly.
Strategy 2: crawl an index page and read schema.org JSON-LD gtin12/gtin13/sku.

Database, table and columns are discovered, not assumed.
Every harvested code is check-digit validated before it can match anything.
Report only unless --apply.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from planogram.upc import is_valid, with_check  # noqa: E402

UA = "planogram-upc-audit/1.0 (+local research)"
DELAY = 1.5
VOL = re.compile(r"\b(\d+(?:\.\d+)?)\s*(fl oz|oz|lb)\b", re.I)
CNT = re.compile(r"\b(\d+)\s*(?:pack|ct|count|pk)\b", re.I)
PRODUCT = re.compile(r"/product\.([a-z0-9\-]+?)-(\d{8,14})\.html", re.I)
FABRICATED = "0425632"


def fetch(url, tries=3):
    for n in range(tries):
        req = urllib.request.Request(
            url, headers={"User-Agent": UA, "Accept": "application/json,text/html;q=0.9"}
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and n < tries - 1:
                time.sleep(20 * (n + 1))
                continue
            print(f"  fetch failed {url}: HTTP {e.code}")
            return None
        except Exception as e:
            print(f"  fetch failed {url}: {e}")
            return None
    return None


def tables(con):
    return {r[0] for r in con.execute("select name from sqlite_master where type='table'")}


def open_db(explicit):
    if explicit:
        print(f"db given: {explicit}")
        return sqlite3.connect(explicit)
    try:
        from planogram import config as cfg

        url = str(getattr(cfg, "DATABASE_URL", "") or "")
        if url.startswith("sqlite:///"):
            p = Path(url.replace("sqlite:///", "", 1))
            p = p if p.is_absolute() else ROOT / p
            print(f"db from config: {p}")
            return sqlite3.connect(p)
    except Exception:
        pass
    for f in sorted(list(ROOT.glob("data/*.db")) + list(ROOT.glob("data/*.sqlite3")) + list(ROOT.glob("*.db"))):
        try:
            con = sqlite3.connect(f)
            if any("product" in n for n in tables(con)):
                print(f"db discovered: {f}")
                return con
            con.close()
        except sqlite3.Error:
            continue
    raise SystemExit("no database containing a product table; pass --db")


def resolve(con):
    have = tables(con)
    table = next((t for t in sorted(have) if "product" in t), None)
    if table is None:
        raise SystemExit(f"no product table; saw {sorted(have)}")
    cols = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}

    def find(*exact, contains=()):
        for n in exact:
            if n in cols:
                return n
        for c in sorted(cols):
            if any(k in c.lower() for k in contains):
                return c
        return None

    upc = find("upc", "barcode", "gtin", contains=("upc", "barcode", "gtin", "ean"))
    code = find("code", "sku", "ref")
    name = find("name", "title", "description", "label", contains=("name", "title", "desc", "label"))
    brand = find("brand", "brand_name") or ("brand_id" if "brand_id" in cols else None)
    if not (upc and code and name):
        raise SystemExit(f"columns unresolved in {table}: upc={upc} code={code} name={name}")
    print(f"table={table} cols={sorted(cols)}")
    print(f"resolved upc={upc} code={code} name={name} brand={brand}")
    return table, cols, upc, code, name, brand


def brand_filter(con, table, brand):
    if brand and brand != "brand_id":
        return f"p.{brand} LIKE ?", 1
    if brand == "brand_id":
        bt = next((t for t in sorted(tables(con)) if "brand" in t), None)
        bname = None
        if bt:
            bname = next(
                (r[1] for r in con.execute(f"PRAGMA table_info({bt})") if "name" in r[1].lower()),
                None,
            )
        if bname:
            return f"p.brand_id IN (SELECT id FROM {bt} WHERE {bname} LIKE ?)", 1
    return "p.name LIKE ?", 0


def norm(s):
    s = (s or "").lower().replace("&", " and ")
    return " ".join(re.sub(r"[^a-z0-9. ]+", " ", s).split())


def size(s):
    m = VOL.search(s or "")
    return f"{float(m.group(1)):g}{m.group(2).lower().replace(' ', '')}" if m else ""


def count(s):
    m = CNT.search(s or "")
    return m.group(1) if m else ""


def shopify(base):
    out, page = [], 1
    while page <= 8:
        raw = fetch(f"{base}/products.json?limit=250&page={page}")
        if not raw:
            break
        try:
            products = json.loads(raw).get("products", [])
        except json.JSONDecodeError:
            break
        if not products:
            break
        for p in products:
            for v in p.get("variants", []):
                code = (v.get("barcode") or v.get("sku") or "").strip()
                if not code:
                    continue
                extra = v.get("title") if v.get("title") != "Default Title" else ""
                out.append(
                    {
                        "name": " ".join(filter(None, [p.get("title"), extra])),
                        "gtin": code,
                        "url": f"{base}/products/{p.get('handle', '')}",
                    }
                )
        print(f"  products.json page {page}: {len(products)} product(s)")
        page += 1
        time.sleep(DELAY)
    return out


def product_links(index_url):
    raw = fetch(index_url)
    if not raw:
        return []
    host = urllib.parse.urlsplit(index_url).netloc
    base_path = urllib.parse.urlsplit(index_url).path.rstrip("/")
    seen, links = set(), []
    for href in re.findall(r'href="([^"#]+)"', raw):
        u = urllib.parse.urljoin(index_url, href)
        parts = urllib.parse.urlsplit(u)
        if parts.netloc != host or not parts.path:
            continue
        if parts.path.rstrip("/") == base_path:
            continue
        if len([p for p in parts.path.split("/") if p]) < 2:
            continue
        if u not in seen:
            seen.add(u)
            links.append(u)
    return links


def url_candidates(index_url):
    raw = fetch(index_url)
    if not raw:
        return []
    host = urllib.parse.urlsplit(index_url).netloc
    out, seen = [], set()
    for href in re.findall(r'href="([^"#]+)"', raw):
        u = urllib.parse.urljoin(index_url, href)
        m = PRODUCT.search(urllib.parse.urlsplit(u).path)
        if not m or urllib.parse.urlsplit(u).netloc != host:
            continue
        slug, code = m.group(1), m.group(2)
        if code in seen:
            continue
        seen.add(code)
        out.append({"name": slug.replace("-", " "), "gtin": code, "url": u})
    return out


def jsonld_gtins(url):
    raw = fetch(url)
    if not raw:
        return []
    found = []
    for block in re.findall(
        r"<script[^>]+application/ld\+json[^>]*>(.*?)</script>", raw, re.S | re.I
    ):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack.extend(node)
                continue
            if not isinstance(node, dict):
                continue
            for key in ("gtin12", "gtin13", "gtin14", "gtin", "sku"):
                code = str(node.get(key) or "").strip()
                if code.isdigit():
                    found.append({"name": node.get("name") or "", "gtin": code, "url": url})
                    break
            stack.extend(v for v in node.values() if isinstance(v, (dict, list)))
    return found


def validated(cands):
    good, bad = [], 0
    for c in cands:
        code = re.sub(r"\D", "", c["gtin"])
        if len(code) == 11:
            code = with_check(code)
        if len(code) in (8, 12, 13, 14) and is_valid(code):
            c["gtin"] = code
            good.append(c)
        else:
            bad += 1
    return good, bad


def score(row_name, cand_name):
    a, b = norm(row_name), norm(cand_name)
    if not a or not b:
        return 0.0
    ta, tb = set(a.split()), set(b.split())
    jac = len(ta & tb) / len(ta | tb) if (ta | tb) else 0.0
    s = 0.5 * SequenceMatcher(None, a, b).ratio() + 0.5 * jac
    va, vb = size(row_name), size(cand_name)
    if va and vb:
        s = s * 1.15 if va == vb else s * 0.75
    ca, cb = count(row_name), count(cand_name)
    if ca and cb:
        s = s * 1.05 if ca == cb else s * 0.90
    return min(s, 1.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    ap.add_argument("--brand", required=True)
    ap.add_argument("--base", required=True, help="storefront root, e.g. https://woodstock-foods.com")
    ap.add_argument("--index-url", help="fallback HTML index page to crawl")
    ap.add_argument("--min", type=float, default=0.62)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--probe", help="regex: dump matching candidates and rejects")
    ap.add_argument("--skip", help="regex of row codes to leave alone")
    args = ap.parse_args()

    con = open_db(args.db)
    table, cols, upc_c, code_c, name_c, brand_c = resolve(con)
    clause, wants_brand = brand_filter(con, table, brand_c)
    pattern = args.brand + "%" if wants_brand else f"%{args.brand}%"
    rows = con.execute(
        f"SELECT p.id, p.{code_c}, p.{name_c}, p.{upc_c} FROM {table} p "
        f"WHERE {clause} AND (COALESCE(p.{upc_c}, '') = '' OR p.{upc_c} LIKE ?)",
        (pattern, FABRICATED + "%"),
    ).fetchall()
    if args.skip:
        rx = re.compile(f"^(?:{args.skip})$", re.I)
        rows = [r for r in rows if not rx.match(r[1])]
    print(f"{len(rows)} row(s) of {args.brand} without a real barcode")
    if not rows:
        return

    print("harvesting product URLs")
    cands = url_candidates(args.index_url or args.base)
    print(f"  {len(cands)} barcoded product URL(s)")
    if not cands:
        print("  nothing in URL slugs, falling back to JSON-LD crawl")
        for u in product_links(args.index_url or args.base):
            cands.extend(jsonld_gtins(u))
            time.sleep(DELAY)
    raw = cands
    good, bad = validated(cands)
    print(f"{len(good)} check-digit-valid candidate(s), {bad} rejected")
    if args.probe:
        rx = re.compile(args.probe, re.I)
        hits = [c for c in good if rx.search(c["name"])]
        print(f"\n{len(hits)} candidate(s) matching /{args.probe}/")
        for c in hits:
            print(f"  {c['gtin']}  {c['name']}\n    {c['url']}")
        okd = {g["gtin"] for g in good}
        rej = [c for c in raw if c["gtin"] not in okd][:6]
        print(f"\nsample rejected ({bad} total):")
        for c in rej:
            print(f"  {c['gtin']}  {c['name']}")
        return
    if not good:
        return

    used, picks = set(), []
    for rid, code, name, upc in rows:
        scored = sorted(
            ((score(name, c["name"]), c) for c in good if c["gtin"] not in used),
            key=lambda t: -t[0],
        )
        if scored and scored[0][0] >= args.min:
            s, c = scored[0]
            used.add(c["gtin"])
            picks.append((rid, code, name, c["gtin"], s, c["url"], c["name"]))
            print(f"{code}  {name}\n  {s:.2f}  {c['gtin']}  {c['name']}\n  {c['url']}")
        else:
            print(f"{code}  {name}\n   no candidate")

    if not args.apply:
        print(f"\nreport only - {len(picks)} ready; rerun with --apply")
        return
    src = ", source_url = ?" if "source_url" in cols else ""
    for rid, code, _, gtin, _, url, _ in picks:
        if src:
            con.execute(f"UPDATE {table} SET {upc_c} = ?{src} WHERE id = ?", (gtin, url, rid))
        else:
            con.execute(f"UPDATE {table} SET {upc_c} = ? WHERE id = ?", (gtin, rid))
    con.commit()
    print(f"\napplied {len(picks)} barcode(s) - now run tools/export_catalogue.py")


if __name__ == "__main__":
    main()
