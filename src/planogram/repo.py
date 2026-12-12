"""Query and mutation helpers. The only place ORM objects are read or written."""

from __future__ import annotations

from collections.abc import Iterable

from sqlmodel import Session, col, select

from .errors import NotFound
from .geometry import Span
from .models import Fixture, Placement, Product, ProposalRow, RuleRow, Shelf
from .rules import PlacementView, Rule
from .units import depth_used, extent, total_units, units_deep


def fixture_or_404(db: Session, fixture_id: int) -> Fixture:
    fixture = db.get(Fixture, fixture_id)
    if fixture is None:
        raise NotFound(f"fixture {fixture_id} not found")
    return fixture


def shelf_or_404(db: Session, shelf_id: int) -> Shelf:
    shelf = db.get(Shelf, shelf_id)
    if shelf is None:
        raise NotFound(f"shelf {shelf_id} not found")
    return shelf


def product_or_404(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise NotFound(f"product {product_id} not found")
    return product


def proposal_or_404(db: Session, proposal_id: int) -> ProposalRow:
    row = db.get(ProposalRow, proposal_id)
    if row is None:
        raise NotFound(f"proposal {proposal_id} not found")
    return row


def shelves_of(db: Session, fixture_id: int) -> list[Shelf]:
    return list(
        db.exec(
            select(Shelf)
            .where(Shelf.fixture_id == fixture_id)
            .order_by(col(Shelf.elevation_mm))
        ).all()
    )


def placements_of(db: Session, shelf_id: int) -> list[Placement]:
    return list(
        db.exec(
            select(Placement)
            .where(Placement.shelf_id == shelf_id)
            .order_by(col(Placement.x_mm))
        ).all()
    )


def occupied(db: Session, shelf_id: int, skip_id: int | None = None) -> list[Span]:
    spans: list[Span] = []
    for p in placements_of(db, shelf_id):
        if p.id == skip_id:
            continue
        prod = product_or_404(db, p.product_id)
        used = extent(p.orientation, prod.width_mm, prod.depth_mm)
        spans.append(Span(p.x_mm, p.x_mm + used * p.facings))
    return spans


def load_of(db: Session, shelf: Shelf) -> int:
    total = 0
    for p in placements_of(db, shelf.id or 0):
        prod = product_or_404(db, p.product_id)
        deep = units_deep(
            shelf.depth_mm,
            depth_used(p.orientation, prod.width_mm, prod.depth_mm),
            p.orientation,
        )
        total += prod.weight_g * total_units(p.facings, deep, p.stack)
    return total


def band_of(db: Session, shelf: Shelf) -> int:
    fixture = fixture_or_404(db, shelf.fixture_id)
    above = db.exec(
        select(Shelf)
        .where(
            Shelf.fixture_id == shelf.fixture_id,
            col(Shelf.elevation_mm) > shelf.elevation_mm,
        )
        .order_by(col(Shelf.elevation_mm))
        .limit(1)
    ).first()
    next_elevation = above.elevation_mm if above is not None else fixture.height_mm
    return next_elevation - shelf.elevation_mm


def rules(db: Session) -> list[Rule]:
    rows = db.exec(select(RuleRow).where(RuleRow.enabled == True)).all()  # noqa: E712
    return [Rule(r.kind, r.severity, r.param, r.enabled) for r in rows]  # type: ignore[arg-type]


def placement_views(db: Session, shelf_id: int) -> list[PlacementView]:
    views: list[PlacementView] = []
    for p in placements_of(db, shelf_id):
        prod = product_or_404(db, p.product_id)
        views.append(
            PlacementView(
                id=p.id or 0,
                brand=prod.brand,
                velocity=prod.velocity,
                facings=p.facings,
                stack=p.stack,
                x_mm=p.x_mm,
                extent_mm=extent(p.orientation, prod.width_mm, prod.depth_mm) * p.facings,
                category=prod.category,
            )
        )
    return views


def catalogue(db: Session, brand: str | None = None, category: str | None = None,
              q: str | None = None, limit: int | None = None,
              offset: int = 0) -> list[Product]:
    query = select(Product)
    if brand:
        query = query.where(Product.brand == brand)
    if category:
        query = query.where(Product.category == category)
    if q:
        like = f"%{q.lower()}%"
        query = query.where(Product.description.ilike(like))  # type: ignore[attr-defined]
    query = query.order_by(Product.brand, Product.description).offset(offset)
    if limit is not None:
        query = query.limit(limit)
    return list(db.exec(query).all())


def brands(db: Session) -> list[str]:
    rows = db.exec(select(Product.brand).distinct().order_by(col(Product.brand))).all()
    return [r for r in rows if r]


def categories(db: Session) -> list[str]:
    rows = db.exec(select(Product.category).distinct().order_by(col(Product.category))).all()
    return [r for r in rows if r]


def add_all(db: Session, items: Iterable[object]) -> None:
    for item in items:
        db.add(item)
    db.commit()
