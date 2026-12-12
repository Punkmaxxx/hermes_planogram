#!/usr/bin/env python3
"""Batch B API: PATCH /products/{id}/measurements (dims+weight, verified=1,
measured_at) and GET /products/pending-measurements (the measure queue)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


def swap(rel: str, old: str, new: str, label: str) -> None:
    text = load(rel)
    if new in text:
        print(f"  skip (already applied): {label}")
        return
    if text.count(old) != 1:
        print(f"  WARN (anchor x{text.count(old)}): {label} — paste {rel}")
        return
    save(rel, text.replace(old, new))
    print(f"  applied: {label}")


print("== migration 004: measured_at ==")
mig = ROOT / "migrations/004_measured_at.sql"
if not mig.exists():
    mig.write_text("ALTER TABLE product ADD COLUMN measured_at TEXT;\n")
    print("  wrote: migrations/004_measured_at.sql")

print("== models: Product.measured_at ==")
swap("src/planogram/models.py",
     "    verified: bool = False\n",
     "    verified: bool = False\n    measured_at: str | None = None\n",
     "B1 Product.measured_at")

print("== routes: pydantic Field import ==")
swap("src/planogram/api/routes.py",
     "from pydantic import BaseModel\n",
     "from pydantic import BaseModel, Field\n",
     "B2 routes Field import")

print("== routes: ValidationFailure import ==")
swap("src/planogram/api/routes.py",
     "    ProposalAlreadyApplied,\n    ShelfOverload,\n",
     "    ProposalAlreadyApplied,\n    ShelfOverload,\n    StackExceeded,\n"
     "    TooDeep,\n    TooTall,\n    ValidationFailure,\n",
     "B3 routes ValidationFailure") if False else None
swap("src/planogram/api/routes.py",
     "    ProposalAlreadyApplied,\n",
     "    ProposalAlreadyApplied,\n    ValidationFailure,\n",
     "B3 routes ValidationFailure")

print("== routes: the two endpoints (anchored after the rules CRUD) ==")
ENDPOINTS = '''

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
    return list(q.order_by(Product.code))


@router.patch("/products/{product_id}/measurements", response_model=ProductOut)
def record_measurements(
    product_id: int, body: MeasurementsIn, db: Session = Depends(db_dep)
) -> Product:
    """Tape-measure entry: real dims promote the row to verified=1."""
    prod = product_or_404(db, product_id)
    data = body.model_dump(exclude_none=True)
    if not data:
        raise ValidationFailure("no measurements supplied")
    for key, value in data.items():
        setattr(prod, key, value)
    prod.verified = True
    prod.measured_at = datetime.now(UTC).isoformat()
    db.add(prod)
    db.commit()
    db.refresh(prod)
    return prod
'''
swap("src/planogram/api/routes.py",
     '\n@router.delete("/rules/{rule_id}"',
     ENDPOINTS + '\n@router.delete("/rules/{rule_id}"',
     "B4 measurement endpoints")

(ROOT / "tests/test_measurements.py").write_text(
    '"""Batch B: the measure queue and the verified promotion."""\n'
    "\n"
    "\n"
    "def test_pending_queue_lists_unverified(client, product):\n"
    "    r = client.get(\"/api/v1/products/pending-measurements\")\n"
    "    assert r.status_code == 200, r.text\n"
    "    codes = [p[\"code\"] for p in r.json()]\n"
    "    assert product.code in codes\n"
    "    assert all(p[\"verified\"] is False for p in r.json())\n"
    "\n"
    "\n"
    "def test_measurements_promote_to_verified(client, product):\n"
    "    r = client.patch(f\"/api/v1/products/{product.id}/measurements\",\n"
    "                     json={\"width_mm\": 150, \"height_mm\": 200,\n"
    "                           \"depth_mm\": 55, \"weight_g\": 380})\n"
    "    assert r.status_code == 200, r.text\n"
    "    body = r.json()\n"
    "    assert body[\"verified\"] is True\n"
    "    assert body[\"width_mm\"] == 150\n"
    "    assert body[\"measured_at\"]\n"
    "    codes = [p[\"code\"] for p in client.get(\n"
    "        \"/api/v1/products/pending-measurements\").json()]\n"
    "    assert product.code not in codes\n"
    "\n"
    "\n"
    "def test_empty_measurements_rejected(client, product):\n"
    "    r = client.patch(f\"/api/v1/products/{product.id}/measurements\", json={})\n"
    "    assert r.status_code == 422, r.text\n"
    "    assert r.json()[\"code\"] == \"VALIDATION_FAILED\"\n"
)
print("  wrote: tests/test_measurements.py")
print("83_batch_b: OK")
