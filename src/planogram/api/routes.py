"""HTTP edge. No rules or geometry live here."""
# ruff: noqa: B008  # Depends() in defaults is the FastAPI idiom

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlmodel import Session, col, select

from .. import autofill
from ..errors import (
    HardRuleViolation,
    InsufficientWidth,
    NotFound,
    PlacementLocked,
    ProposalAlreadyApplied,
    ShelfOverload,
    StackExceeded,
    TooDeep,
    TooTall,
    ValidationFailure,
)
from ..export import pack_html, schedule_csv
from ..formats import stack_caps
from ..geometry import Span, nearest_slot
from ..models import Fixture, Placement, Product, ProposalRow, RuleRow, Shelf
from ..repo import (
    band_of,
    brands,
    catalogue,
    categories,
    fixture_or_404,
    load_of,
    occupied,
    placement_views,
    placements_of,
    product_or_404,
    proposal_or_404,
    rules,
    shelf_or_404,
    shelves_of,
)
from ..rules import Finding, FitView, evaluate, evaluate_fit
from ..schemas import (
    ApplyIn,
    FindingOut,
    FixtureIn,
    FixtureOut,
    LayoutOut,
    PlacementIn,
    PlacementOut,
    PlacementPatch,
    ProductOut,
    ProposalOut,
    RuleIn,
    RuleOut,
    ShelfIn,
    ShelfOut,
    ShelfPatch,
)
from ..units import depth_used, extent, inch, mass, total_units, units_deep

router = APIRouter(prefix="/api/v1")


def db_dep() -> Iterator[Session]:
    from ..main import engine

    with Session(engine) as session:
        yield session


def _fit_findings(db: Session, fixture: Fixture, shelf: Shelf) -> list[Finding]:
    placements: list[FitView] = []
    for row in placements_of(db, shelf.id or 0):
        prod = product_or_404(db, row.product_id)
        placements.append(FitView(
            id=row.id or 0,
            x_mm=row.x_mm,
            extent_mm=extent(row.orientation, prod.width_mm, prod.depth_mm) * row.facings,
            depth_used_mm=depth_used(row.orientation, prod.width_mm, prod.depth_mm),
            height_mm=prod.height_mm,
            stack=row.stack,
        ))
    return evaluate_fit(
        fixture_width_mm=fixture.width_mm,
        shelf_depth_mm=shelf.depth_mm,
        band_mm=band_of(db, shelf),
        placements=placements,
    )


def _invalidate(fixture: Fixture, db: Session) -> None:
    """Any edit invalidates an approval, so the fixture must be re-approved."""
    if fixture.status == "approved":
        fixture.status = "draft"
        db.add(fixture)


def _placement_out(db: Session, p: Placement) -> PlacementOut:
    shelf = shelf_or_404(db, p.shelf_id)
    prod = product_or_404(db, p.product_id)
    deep_used = depth_used(p.orientation, prod.width_mm, prod.depth_mm)
    deep = units_deep(shelf.depth_mm, deep_used, p.orientation)
    return PlacementOut(
        id=p.id or 0, shelf_id=p.shelf_id, product_id=p.product_id, x_mm=p.x_mm,
        facings=p.facings, stack=p.stack, orientation=p.orientation, locked=p.locked,
        extent_mm=extent(p.orientation, prod.width_mm, prod.depth_mm) * p.facings,
        units_deep=deep, total_units=total_units(p.facings, deep, p.stack),
    )


@router.get("/brands", response_model=list[str])
def list_brands(db: Session = Depends(db_dep)) -> list[str]:
    return brands(db)


@router.get("/categories", response_model=list[str])
def list_categories(db: Session = Depends(db_dep)) -> list[str]:
    return categories(db)


@router.get("/catalogue", response_model=list[ProductOut])
def list_catalogue(
    brand: str | None = None,
    category: str | None = None,
    q: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=1000, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(db_dep),
) -> list[Product]:
    return catalogue(db, brand, category, q, limit=limit, offset=offset)


@router.post("/fixtures", response_model=FixtureOut, status_code=201)
def create_fixture(body: FixtureIn, db: Session = Depends(db_dep)) -> Fixture:
    fixture = Fixture(**body.model_dump())
    db.add(fixture)
    db.commit()
    db.refresh(fixture)
    return fixture


@router.get("/fixtures", response_model=list[FixtureOut])
def list_fixtures(db: Session = Depends(db_dep)) -> list[Fixture]:
    return list(db.exec(select(Fixture).order_by(col(Fixture.id))).all())


@router.get("/fixtures/{fixture_id}", response_model=FixtureOut)
def get_fixture(fixture_id: int, db: Session = Depends(db_dep)) -> Fixture:
    return fixture_or_404(db, fixture_id)


@router.post("/fixtures/{fixture_id}/shelves", status_code=201)
def create_shelf(fixture_id: int, body: ShelfIn, db: Session = Depends(db_dep)) -> dict[str, Any]:
    fixture = fixture_or_404(db, fixture_id)
    if body.elevation_mm >= fixture.height_mm:
        raise TooTall(
            f"elevation {inch(body.elevation_mm)} outside height {inch(fixture.height_mm)}"
        )
    for sh in shelves_of(db, fixture_id):
        if sh.elevation_mm == body.elevation_mm:
            raise ValidationFailure(
                f"shelf at {inch(body.elevation_mm)} already exists"
            )
    shelf = Shelf(fixture_id=fixture_id, **body.model_dump())
    db.add(shelf)
    _invalidate(fixture, db)
    db.commit()
    db.refresh(shelf)
    return {"id": shelf.id, "elevation_mm": shelf.elevation_mm,
            "depth_mm": shelf.depth_mm, "load_g": shelf.load_g}


@router.patch("/shelves/{shelf_id}")
def patch_shelf(
    shelf_id: int, body: ShelfPatch, db: Session = Depends(db_dep)
) -> dict[str, Any]:
    shelf = shelf_or_404(db, shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    data = body.model_dump(exclude_none=True)
    if not data:
        return {"id": shelf.id, "elevation_mm": shelf.elevation_mm,
                "depth_mm": shelf.depth_mm, "load_g": shelf.load_g,
                "warnings": []}
    elevation = data.get("elevation_mm", shelf.elevation_mm)
    if elevation >= fixture.height_mm:
        raise TooTall(
            f"elevation {inch(elevation)} outside height {inch(fixture.height_mm)}"
        )
    if elevation != shelf.elevation_mm:
        for sh in shelves_of(db, shelf.fixture_id):
            if sh.id != shelf.id and sh.elevation_mm == elevation:
                raise ValidationFailure(
                    f"shelf at {inch(elevation)} already exists"
                )
    for key, value in data.items():
        setattr(shelf, key, value)
    _invalidate(fixture, db)
    warnings: list[str] = []
    for p in placements_of(db, shelf_id):
        prod = product_or_404(db, p.product_id)
        if depth_used(p.orientation, prod.width_mm, prod.depth_mm) > shelf.depth_mm:
            warnings.append(f"{prod.code} no longer fits depth {shelf.depth_mm}")
        if prod.height_mm * p.stack > band_of(db, shelf):
            warnings.append(f"{prod.code} stack {p.stack} exceeds band")
    if load_of(db, shelf) > shelf.load_g:
        warnings.append("shelf load exceeds new rating")
    db.add(shelf)
    db.commit()
    db.refresh(shelf)
    return {"id": shelf.id, "elevation_mm": shelf.elevation_mm,
            "depth_mm": shelf.depth_mm, "load_g": shelf.load_g,
            "warnings": warnings}


@router.delete("/shelves/{shelf_id}", status_code=204)
def delete_shelf(shelf_id: int, db: Session = Depends(db_dep)) -> Response:
    shelf = shelf_or_404(db, shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    for p in placements_of(db, shelf_id):
        db.delete(p)
    for row in db.exec(select(ProposalRow).where(ProposalRow.shelf_id == shelf_id)).all():
        db.delete(row)
    _invalidate(fixture, db)
    db.delete(shelf)
    db.commit()
    return Response(status_code=204)


@router.delete("/fixtures/{fixture_id}", status_code=204)
def delete_fixture(fixture_id: int, db: Session = Depends(db_dep)) -> Response:
    fixture = fixture_or_404(db, fixture_id)
    shelf_ids = [sh.id for sh in shelves_of(db, fixture_id)]
    if shelf_ids:
        for p in db.exec(select(Placement).where(col(Placement.shelf_id).in_(shelf_ids))).all():
            db.delete(p)
        prow = select(ProposalRow).where(col(ProposalRow.shelf_id).in_(shelf_ids))
        for row in db.exec(prow).all():
            db.delete(row)
    for sh in shelves_of(db, fixture_id):
        db.delete(sh)
    db.delete(fixture)
    db.commit()
    return Response(status_code=204)


@router.get("/fixtures/{fixture_id}/layout", response_model=LayoutOut)
def get_layout(fixture_id: int, db: Session = Depends(db_dep)) -> LayoutOut:
    fixture = fixture_or_404(db, fixture_id)
    shelves = []
    for shelf in shelves_of(db, fixture_id):
        rows = [_placement_out(db, p) for p in placements_of(db, shelf.id or 0)]
        shelves.append(
            ShelfOut(
                id=shelf.id or 0, elevation_mm=shelf.elevation_mm, depth_mm=shelf.depth_mm,
                load_g=shelf.load_g, used_mm=sum(r.extent_mm for r in rows),
                load_used_g=load_of(db, shelf), placements=rows,
            )
        )
    return LayoutOut(
        fixture=FixtureOut(id=fixture.id or 0, name=fixture.name, width_mm=fixture.width_mm,
                           height_mm=fixture.height_mm, status=fixture.status),
        shelves=shelves,
    )


@router.delete("/shelves/{shelf_id}/placements", status_code=204)
def clear_shelf(shelf_id: int, db: Session = Depends(db_dep)) -> Response:
    shelf = shelf_or_404(db, shelf_id)
    placements = placements_of(db, shelf_id)
    if any(p.locked for p in placements):
        raise PlacementLocked("unlock placements before clearing the shelf")
    _invalidate(fixture_or_404(db, shelf.fixture_id), db)
    for p in placements:
        db.delete(p)
    db.commit()
    return Response(status_code=204)


@router.post("/shelves/{shelf_id}/placements", response_model=PlacementOut, status_code=201)
def place(shelf_id: int, body: PlacementIn, db: Session = Depends(db_dep)) -> PlacementOut:
    shelf = shelf_or_404(db, shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    prod = product_or_404(db, body.product_id)
    cap = stack_caps().get(prod.format or "", 1)
    if body.stack > cap:
        raise StackExceeded(
            f"{prod.code} format {prod.format!r} stacks at most {cap} high"
        )
    band = band_of(db, shelf)
    if prod.height_mm * body.stack > band:
        raise TooTall(
            f"{inch(prod.height_mm)} × {body.stack} high needs "
            f"{inch(prod.height_mm * body.stack)}, band is {inch(band)}"
        )
    if depth_used(body.orientation, prod.width_mm, prod.depth_mm) > shelf.depth_mm:
        raise TooDeep(f"{inch(prod.depth_mm)} deeper than shelf {inch(shelf.depth_mm)}")

    width = extent(body.orientation, prod.width_mm, prod.depth_mm) * body.facings
    x = nearest_slot(fixture.width_mm, occupied(db, shelf_id), body.x_mm, width)
    if x is None:
        raise InsufficientWidth(fixture.width_mm, width)

    deep_used = depth_used(body.orientation, prod.width_mm, prod.depth_mm)

    deep = units_deep(shelf.depth_mm, deep_used, body.orientation)
    added = prod.weight_g * total_units(body.facings, deep, body.stack)
    current = load_of(db, shelf)
    if current + added > shelf.load_g:
        raise ShelfOverload(
            f"{total_units(body.facings, deep, body.stack)} units at {mass(prod.weight_g)} "
            f"= {mass(added)}; {mass(current)} already on shelf, "
            f"{mass(shelf.load_g)} rating, {mass(max(0, shelf.load_g - current))} free"
        )

    placement = Placement(shelf_id=shelf_id, x_mm=x, **body.model_dump(exclude={"x_mm"}))
    db.add(placement)
    _invalidate(fixture, db)
    db.commit()
    db.refresh(placement)
    return _placement_out(db, placement)


@router.patch("/placements/{placement_id}", response_model=PlacementOut)
def patch_placement(
    placement_id: int, body: PlacementPatch, db: Session = Depends(db_dep)
) -> PlacementOut:
    p = db.get(Placement, placement_id)
    if p is None:
        raise NotFound(f"placement {placement_id} not found")
    shelf = shelf_or_404(db, p.shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    prod = product_or_404(db, p.product_id)

    data = body.model_dump(exclude_none=True)
    if not data:
        return _placement_out(db, p)
    if p.locked and set(data) - {"locked"}:
        raise PlacementLocked("placement is locked; unlock before editing")

    orientation = data.get("orientation", p.orientation)
    stack = data.get("stack", p.stack)
    facings = data.get("facings", p.facings)
    cap = stack_caps().get(prod.format or "", 1)
    if stack > cap:
        raise StackExceeded(
            f"{prod.code} format {prod.format!r} stacks at most {cap} high"
        )
    band = band_of(db, shelf)
    if prod.height_mm * stack > band:
        raise TooTall(f"{inch(prod.height_mm)} × {stack} high exceeds {inch(band)} band")
    if depth_used(orientation, prod.width_mm, prod.depth_mm) > shelf.depth_mm:
        raise TooDeep(f"{inch(prod.depth_mm)} deeper than shelf {inch(shelf.depth_mm)}")

    unit = extent(orientation, prod.width_mm, prod.depth_mm)
    old_width = extent(p.orientation, prod.width_mm, prod.depth_mm) * p.facings
    new_width = unit * facings
    delta = new_width - old_width

    siblings = sorted(placements_of(db, shelf.id or 0), key=lambda q: q.x_mm)
    tail = [q for q in siblings if q.id != p.id and q.x_mm >= p.x_mm + old_width]

    if "x_mm" in data:
        snapped = nearest_slot(fixture.width_mm, occupied(db, shelf.id or 0, p.id),
                               data["x_mm"], new_width)
        if snapped is None:
            raise InsufficientWidth(fixture.width_mm, new_width)
        p.x_mm = snapped
        delta = 0
    elif delta > 0:
        spans = occupied(db, shelf.id or 0, p.id)
        tail_spans = [s for s in spans if s.start >= p.x_mm + old_width]
        edge = max((s.end for s in tail_spans), default=p.x_mm + old_width)
        locked_tail = any(q.locked for q in tail)
        if locked_tail or edge + delta > fixture.width_mm:
            snapped = nearest_slot(fixture.width_mm, spans, p.x_mm, new_width)
            if snapped is None:
                raise InsufficientWidth(fixture.width_mm, new_width)
            p.x_mm = snapped
            delta = 0
        else:
            for q in tail:
                q.x_mm += delta
                db.add(q)
    elif delta < 0 and not any(q.locked for q in tail):
        for q in tail:
            q.x_mm += delta
            db.add(q)

    old_deep_used = depth_used(p.orientation, prod.width_mm, prod.depth_mm)

    old_deep = units_deep(shelf.depth_mm, old_deep_used, p.orientation)
    new_deep_used = depth_used(orientation, prod.width_mm, prod.depth_mm)
    new_deep = units_deep(shelf.depth_mm, new_deep_used, orientation)
    base = load_of(db, shelf) - prod.weight_g * total_units(p.facings, old_deep, p.stack)
    added = prod.weight_g * total_units(facings, new_deep, stack)
    if base + added > shelf.load_g:
        raise ShelfOverload(
            f"{total_units(facings, new_deep, stack)} units at "
            f"{mass(prod.weight_g)} = {mass(added)}; "
            f"{mass(base)} already on shelf, {mass(shelf.load_g)} rating"
        )

    p.facings, p.stack, p.orientation = facings, stack, orientation
    p.locked = data.get("locked", p.locked)
    db.add(p)
    _invalidate(fixture, db)
    db.commit()
    db.refresh(p)
    return _placement_out(db, p)


@router.delete("/placements/{placement_id}", status_code=204)
def delete_placement(placement_id: int, db: Session = Depends(db_dep)) -> Response:
    p = db.get(Placement, placement_id)
    if p is None:
        raise NotFound(f"placement {placement_id} not found")
    shelf = shelf_or_404(db, p.shelf_id)
    _invalidate(fixture_or_404(db, shelf.fixture_id), db)
    db.delete(p)
    db.commit()
    return Response(status_code=204)


@router.get("/shelves/{shelf_id}/findings", response_model=list[FindingOut])
def shelf_findings(shelf_id: int, db: Session = Depends(db_dep)) -> list[FindingOut]:
    shelf = shelf_or_404(db, shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    found = evaluate(
        shelf_elevation_mm=shelf.elevation_mm,
        shelf_width_mm=fixture.width_mm,
        shelf_load_g=shelf.load_g,
        current_load_g=load_of(db, shelf),
        placements=placement_views(db, shelf_id),
        rules=rules(db),
    )
    found.extend(_fit_findings(db, fixture, shelf))
    return [
        FindingOut(rule_type=f.rule_type, severity=f.severity, message=f.message,
                   placement_ids=list(f.placement_ids))
        for f in found
    ]


@router.post("/shelves/{shelf_id}/autofill", response_model=ProposalOut)
def autofill_shelf(
    shelf_id: int,
    brand: str | None = None,
    category: str | None = None,
    randomness: float = 0.0,
    db: Session = Depends(db_dep),
) -> ProposalOut:
    shelf = shelf_or_404(db, shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    here = {p.product_id for p in placements_of(db, shelf_id)}

    cands = [
        autofill.Candidate(p.id or 0, p.brand, p.width_mm, p.height_mm, p.depth_mm,
                           p.weight_g, p.velocity, p.margin,
                           stack_caps().get(p.format or "", 1))
        for p in catalogue(db, brand, category) if p.id not in here and p.brand != "Gap"
    ]
    brand_widths: dict[str, int] = {}
    for p in placements_of(db, shelf_id):
        prod = product_or_404(db, p.product_id)
        w = extent(p.orientation, prod.width_mm, prod.depth_mm) * p.facings
        brand_widths[prod.brand] = brand_widths.get(prod.brand, 0) + w
    proposal = autofill.propose(
        shelf_width_mm=fixture.width_mm,
        shelf_depth_mm=shelf.depth_mm,
        band_mm=band_of(db, shelf),
        load_headroom_g=max(0, shelf.load_g - load_of(db, shelf)),
        existing=occupied(db, shelf_id),
        candidates=cands,
        randomness=randomness,
        rules=rules(db),
        brand_widths=brand_widths,
    )
    payload = {
        "items": [asdict(i) for i in proposal.items],
        "rejected": [asdict(r) for r in proposal.rejected],
    }
    row = ProposalRow(shelf_id=shelf_id, payload=json.dumps(payload))
    db.add(row)
    db.commit()
    db.refresh(row)
    return ProposalOut(proposal_id=row.id or 0, shelf_id=shelf_id,
                       items=payload["items"], rejected=payload["rejected"])


@router.post("/proposals/{proposal_id}/apply", status_code=201)
def apply_proposal(
    proposal_id: int, body: ApplyIn, db: Session = Depends(db_dep)
) -> dict[str, Any]:
    """Re-validates every accepted item against the shelf as it is NOW,
    so a stale proposal can never create overlaps or overload."""
    row = proposal_or_404(db, proposal_id)
    shelf = shelf_or_404(db, row.shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    payload = json.loads(row.payload)
    if row.applied_at is not None:
        raise ProposalAlreadyApplied(f"proposal {proposal_id} already applied at {row.applied_at}")

    applied, skipped = 0, []
    spans = occupied(db, row.shelf_id)
    headroom = max(0, shelf.load_g - load_of(db, shelf))
    for item in payload["items"]:
        if body.accept is not None and item["product_id"] not in body.accept:
            continue
        prod = product_or_404(db, item["product_id"])
        if prod.height_mm * item["stack"] > band_of(db, shelf):
            skipped.append({"product_id": prod.id, "reason": "stack exceeds band"})
            continue
        deep_used = depth_used("front", prod.width_mm, prod.depth_mm)
        deep = units_deep(shelf.depth_mm, deep_used, "front")
        if deep < 1:
            skipped.append({"product_id": prod.id, "reason": "too deep for shelf"})
            continue
        added = prod.weight_g * total_units(item["facings"], deep, item["stack"])
        if added > headroom:
            skipped.append({"product_id": prod.id,
                            "reason": f"needs {mass(added)}, {mass(headroom)} free"})
            continue
        width = prod.width_mm * item["facings"]
        x = nearest_slot(fixture.width_mm, spans, item["x_mm"], width)
        if x is None:
            skipped.append({"product_id": prod.id, "reason": "no space left"})
            continue
        db.add(Placement(shelf_id=row.shelf_id, product_id=prod.id or 0, x_mm=x,
                         facings=item["facings"], stack=item["stack"]))
        spans.append(Span(x, x + width))
        headroom -= added
        applied += 1
    row.applied_at = datetime.now(UTC).isoformat()
    db.add(row)
    _invalidate(fixture, db)
    db.commit()
    return {"applied": applied, "skipped": skipped}


@router.post("/fixtures/{fixture_id}/approve")
def approve(fixture_id: int, db: Session = Depends(db_dep)) -> dict[str, Any]:
    fixture = fixture_or_404(db, fixture_id)
    blockers: list[dict[str, Any]] = []
    for shelf in shelves_of(db, fixture_id):
        found = evaluate(
            shelf_elevation_mm=shelf.elevation_mm, shelf_width_mm=fixture.width_mm,
            shelf_load_g=shelf.load_g, current_load_g=load_of(db, shelf),
            placements=placement_views(db, shelf.id or 0), rules=rules(db),
        )
        found.extend(_fit_findings(db, fixture, shelf))
        blockers += [asdict(f) for f in found if f.severity == "hard"]
    if blockers:
        raise HardRuleViolation(f"{len(blockers)} hard findings", findings=blockers)
    fixture.status = "approved"
    db.add(fixture)
    db.commit()
    return {"status": "approved", "fixture_id": fixture_id}


@router.get("/rules", response_model=list[RuleOut])
def list_rules(db: Session = Depends(db_dep)) -> list[RuleRow]:
    return list(db.exec(select(RuleRow).order_by(col(RuleRow.id))).all())


@router.post("/rules", response_model=RuleOut, status_code=201)
def create_rule(body: RuleIn, db: Session = Depends(db_dep)) -> RuleRow:
    row = RuleRow(**body.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.patch("/rules/{rule_id}", response_model=RuleOut)
def patch_rule(rule_id: int, body: RuleIn, db: Session = Depends(db_dep)) -> RuleRow:
    row = db.get(RuleRow, rule_id)
    if row is None:
        raise NotFound(f"rule {rule_id} not found")
    for key, value in body.model_dump().items():
        setattr(row, key, value)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row



class MeasurementsIn(BaseModel):
    width_mm: int | None = Field(default=None, ge=1, le=1000)
    height_mm: int | None = Field(default=None, ge=1, le=1000)
    depth_mm: int | None = Field(default=None, ge=1, le=1000)
    weight_g: int | None = Field(default=None, ge=1, le=100_000)


@router.get("/products/pending-measurements", response_model=list[ProductOut])
def pending_measurements(
    brand: str | None = None, db: Session = Depends(db_dep)
) -> list[Product]:
    """The measure queue: every product still on format-estimate dims."""
    q = select(Product).where(col(Product.verified) == False)  # noqa: E712
    if brand:
        q = q.where(Product.brand == brand)
    return list(db.exec(q.order_by(col(Product.code))))


@router.patch("/products/{product_id}/measurements", response_model=ProductOut)
def record_measurements(
    product_id: int, body: MeasurementsIn, db: Session = Depends(db_dep)
) -> Product:
    """Tape-measure entry: real dims promote the row to verified=1."""
    prod = product_or_404(db, product_id)
    data = body.model_dump(exclude_none=True)
    if not data:
        raise ValidationFailure("no measurements supplied")
    changed = any(getattr(prod, key) != value for key, value in data.items())
    for key, value in data.items():
        setattr(prod, key, value)
    prod.verified = True
    prod.measured_at = datetime.now(UTC).isoformat()
    db.add(prod)
    if changed:
        for placement in db.exec(
            select(Placement).where(Placement.product_id == prod.id)
        ).all():
            shelf = shelf_or_404(db, placement.shelf_id)
            fixture = fixture_or_404(db, shelf.fixture_id)
            _invalidate(fixture, db)
    db.commit()
    db.refresh(prod)
    return prod

@router.delete("/rules/{rule_id}", status_code=204)
def delete_rule(rule_id: int, db: Session = Depends(db_dep)) -> Response:
    row = db.get(RuleRow, rule_id)
    if row is None:
        raise NotFound(f"rule {rule_id} not found")
    db.delete(row)
    db.commit()
    return Response(status_code=204)


@router.get("/fixtures/{fixture_id}/export.csv")
def export_csv(fixture_id: int, db: Session = Depends(db_dep)) -> Response:
    fixture = fixture_or_404(db, fixture_id)
    return Response(
        schedule_csv(db, fixture),
        media_type="text/csv",
        headers={"content-disposition": f'attachment; filename="planogram-{fixture_id}.csv"'},
    )


@router.get("/fixtures/{fixture_id}/pack.html")
def export_pack(fixture_id: int, db: Session = Depends(db_dep)) -> Response:
    fixture = fixture_or_404(db, fixture_id)
    return Response(pack_html(db, fixture), media_type="text/html")


class SwapIn(BaseModel):
    other_id: int


class MoveIn(BaseModel):
    delta: int | None = None
    before_id: int | None = None


@router.post("/placements/{placement_id}/move")
def move_placement(
    placement_id: int, body: MoveIn | None = None, db: Session = Depends(db_dep)
) -> dict[str, Any]:
    p = db.get(Placement, placement_id)
    if p is None:
        raise NotFound(f"placement {placement_id} not found")
    shelf = shelf_or_404(db, p.shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    body = body or MoveIn()

    rows = list(db.exec(select(Placement).where(Placement.shelf_id == shelf.id)
                        .order_by(col(Placement.x_mm))).all())
    index = next((i for i, r in enumerate(rows) if r.id == placement_id), None)
    if index is None:
        raise NotFound(f"placement {placement_id} not on shelf {shelf.id}")

    if p.locked:
        raise PlacementLocked("placement is locked; unlock before moving")
    if body.before_id is not None:
        target = next((i for i, r in enumerate(rows) if r.id == body.before_id), None)
        if target is None:
            raise NotFound(f"placement {body.before_id} not on shelf {shelf.id}")
        new_index = target - (1 if index < target else 0)
    else:
        new_index = index + (body.delta or 0)
    new_index = max(0, min(len(rows) - 1, new_index))
    if new_index == index:
        return {"moved": 0}

    widths = {}
    for r in rows:
        prod = product_or_404(db, r.product_id)
        widths[r.id] = extent(r.orientation, prod.width_mm, prod.depth_mm) * r.facings
    if sum(widths.values()) > fixture.width_mm:
        raise InsufficientWidth(fixture.width_mm, sum(widths.values()))

    rows.pop(index)
    rows.insert(new_index, p)

    # gap-preserving: all other items stay at their exact x_mm;
    # the moved item goes after its new predecessor in the order
    prev = rows[new_index - 1] if new_index > 0 else None
    target = (prev.x_mm + widths[prev.id]) if prev is not None else 0
    target = max(0, min(target, fixture.width_mm - widths[p.id]))

    # cascade: push overlapping items right, preserving their relative gaps
    proposed_x = {p.id: target}
    cascade_end = target + widths[p.id]
    for r in sorted([r for r in rows if r.id != p.id],
                    key=lambda x: x.x_mm):
        if r.x_mm < cascade_end and r.x_mm + widths[r.id] > target:
            if r.locked:
                raise PlacementLocked("move would displace a locked placement")
            proposed_x[r.id] = cascade_end
            cascade_end = cascade_end + widths[r.id]

    # reject moves whose cascade pushes the run past the shelf edge; rows
    # that were already off-edge elsewhere do not block unrelated moves
    if cascade_end > fixture.width_mm:
        raise InsufficientWidth(fixture.width_mm, cascade_end)

    for row in rows:
        if row.id in proposed_x:
            row.x_mm = proposed_x[row.id]
            db.add(row)
    _invalidate(fixture, db)
    db.commit()
    return {"moved": 1, "index": new_index}


@router.post("/placements/{placement_id}/swap")
def swap_placements(
    placement_id: int, body: SwapIn, db: Session = Depends(db_dep)
) -> dict[str, Any]:
    """Exchange x positions of two placements on the same shelf."""
    a = db.get(Placement, placement_id)
    if a is None:
        raise NotFound(f"placement {placement_id} not found")
    b = db.get(Placement, body.other_id)
    if b is None:
        raise NotFound(f"placement {body.other_id} not found")
    if a.shelf_id != b.shelf_id:
        raise ValidationFailure("swap requires both placements on the same shelf")
    shelf = shelf_or_404(db, a.shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    if a.locked or b.locked:
        raise PlacementLocked("unlock before swapping")

    rows = placements_of(db, shelf.id or 0)
    widths: dict[int | None, int] = {}
    for row in rows:
        prod = product_or_404(db, row.product_id)
        widths[row.id] = extent(row.orientation, prod.width_mm, prod.depth_mm) * row.facings
    proposed_x: dict[int | None, int] = {a.id: b.x_mm, b.id: a.x_mm}
    ordered = sorted(rows, key=lambda row: proposed_x.get(row.id, row.x_mm))
    overlaps = any(
        proposed_x.get(left.id, left.x_mm) + widths[left.id]
        > proposed_x.get(right.id, right.x_mm)
        for left, right in zip(ordered, ordered[1:], strict=False)
    )
    if overlaps:
        indices = {row.id: i for i, row in enumerate(rows)}
        lo, hi = sorted((indices[a.id], indices[b.id]))
        segment = rows[lo:hi + 1]
        if any(row.locked for row in segment):
            raise PlacementLocked("swap would displace a locked placement")
        order = list(segment)
        a_index = next(i for i, row in enumerate(order) if row.id == a.id)
        b_index = next(i for i, row in enumerate(order) if row.id == b.id)
        order[a_index], order[b_index] = order[b_index], order[a_index]
        start = segment[0].x_mm
        end = segment[-1].x_mm + widths[segment[-1].id]
        free = end - start - sum(widths[row.id] for row in segment)
        gap_count = len(order) - 1
        gap = free // gap_count if gap_count else 0
        x = start
        for row in order:
            proposed_x[row.id] = x
            x += widths[row.id] + gap

    for row in rows:
        if row.id in proposed_x:
            row.x_mm = proposed_x[row.id]
            db.add(row)
    _invalidate(fixture, db)
    db.commit()
    return {"swapped": 1}


@router.post("/shelves/{shelf_id}/auto-space")
def auto_space(shelf_id: int, db: Session = Depends(db_dep)) -> dict[str, Any]:
    """Justify: equal gaps between items and equal margins at the edges.
    Locked placements stay put and act as fixed obstacles."""
    shelf = shelf_or_404(db, shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    placements = sorted(placements_of(db, shelf_id), key=lambda p: p.x_mm)
    if not placements:
        return {"spaced": 0}
    entries = []
    for p in placements:
        prod = product_or_404(db, p.product_id)
        w = extent(p.orientation, prod.width_mm, prod.depth_mm) * p.facings
        entries.append((p, w))
    locked = sorted((p.x_mm, p.x_mm + w) for p, w in entries if p.locked)
    intervals, cur = [], 0
    for s, e in locked:
        if s > cur:
            intervals.append((cur, s))
        cur = max(cur, e)
    if cur < fixture.width_mm:
        intervals.append((cur, fixture.width_mm))
    buckets: dict[int, list[Any]] = {k: [] for k in range(len(intervals))}
    for p, w in entries:
        if p.locked:
            continue
        center = p.x_mm + w / 2
        k = next((i for i, (a, b) in enumerate(intervals) if a <= center < b),
                 len(intervals) - 1)
        buckets[k].append((p, w))
    spaced = 0
    for k, (a, b) in enumerate(intervals):
        items = sorted(buckets[k], key=lambda x: x[0].x_mm)
        total = sum(w for _p, w in items)
        free = (b - a) - total
        gap = free / (len(items) + 1) if free >= 0 and items else 0
        x = a + gap
        for p, w in items:
            p.x_mm = round(x)
            x += w + gap
            db.add(p)
            spaced += 1
    _invalidate(fixture, db)
    db.commit()
    return {"spaced": spaced}

