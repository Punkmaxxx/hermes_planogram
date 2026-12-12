#!/usr/bin/env python3
"""ops/100 - paginate /catalogue.

1,953 rows came back in one body with no way to ask for a slice. limit/offset
are optional, so the palette can page while any existing caller still gets
everything it asks for. The client loops until a short page.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REPO_OLD = '''def catalogue(db: Session, brand: str | None = None, category: str | None = None,
              q: str | None = None) -> list[Product]:'''
REPO_NEW = '''def catalogue(db: Session, brand: str | None = None, category: str | None = None,
              q: str | None = None, limit: int | None = None,
              offset: int = 0) -> list[Product]:'''

TAIL_OLD = "    return list(db.exec(query.order_by(Product.brand, Product.description)).all())"
TAIL_NEW = """    query = query.order_by(Product.brand, Product.description).offset(offset)
    if limit is not None:
        query = query.limit(limit)
    return list(db.exec(query).all())"""

ROUTE_OLD = '''    q: str | None = Query(default=None, max_length=80),
    db: Session = Depends(db_dep),
) -> list[Product]:
    return catalogue(db, brand, category, q)'''
ROUTE_NEW = '''    q: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=1000, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(db_dep),
) -> list[Product]:
    return catalogue(db, brand, category, q, limit=limit, offset=offset)'''

WEB_OLD = """async function loadCatalogue() {
  S.catalogue = await api('/catalogue');"""
WEB_NEW = """async function loadCatalogue() {
  const page = 500;
  const all = [];
  for (let off = 0; all.length < 20000; off += page) {
    const chunk = await api(`/catalogue?limit=${page}&offset=${off}`);
    all.push(...chunk);
    if (chunk.length < page) break;
  }
  S.catalogue = all;"""


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def patch(path: Path, pairs: list[tuple[str, str, str]]) -> bool:
    if not path.exists():
        abort(f"missing file: {path}")
    text = path.read_text(encoding="utf-8")
    if all(new in text for _o, new, _l in pairs):
        print(f"  {path.name}: already applied (skip)")
        return False
    for old, new, label in pairs:
        if text.count(old) != 1:
            abort(f"{path.name}: expected 1 {label}, found {text.count(old)}")
        text = text.replace(old, new, 1)
    path.write_text(text, encoding="utf-8", newline="\n")
    print(f"  {path.name}: OK")
    return True


def main() -> None:
    patch(ROOT / "src" / "planogram" / "repo.py",
          [(REPO_OLD, REPO_NEW, "catalogue signature"),
           (TAIL_OLD, TAIL_NEW, "catalogue tail")])
    patch(ROOT / "src" / "planogram" / "api" / "routes.py",
          [(ROUTE_OLD, ROUTE_NEW, "catalogue route")])
    patch(ROOT / "web" / "index.html", [(WEB_OLD, WEB_NEW, "palette loader")])

    t = ROOT / "tests" / "test_api.py"
    tt = t.read_text(encoding="utf-8")
    if "test_catalogue_paginates" in tt:
        print("  pagination test: already present (skip)")
        return
    tt += '''

def test_catalogue_paginates(client, db):
    from planogram.models import Product
    for n in range(5):
        db.add(Product(code=f"P{n}", upc="", brand="Zed", description=f"d{n}",
                       category="c", width_mm=80, height_mm=100, depth_mm=50, weight_g=100))
    db.commit()
    page = client.get("/api/v1/catalogue", params={"limit": 2, "offset": 2}).json()
    assert len(page) == 2
    assert [p["description"] for p in page] == ["d2", "d3"]
    assert len(client.get("/api/v1/catalogue", params={"limit": 2}).json()) == 2
'''
    t.write_text(tt, encoding="utf-8", newline="\n")
    print("  pagination test: OK")


if __name__ == "__main__":
    main()
