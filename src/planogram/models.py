"""ORM tables."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class Fixture(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    width_mm: int
    height_mm: int
    status: str = "draft"


class Shelf(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    fixture_id: int = Field(foreign_key="fixture.id", index=True)
    elevation_mm: int
    depth_mm: int = 600
    load_g: int = 150_000


class Product(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True)
    upc: str
    brand: str = Field(index=True)
    description: str
    category: str = Field(index=True)
    format: str = ""
    source_url: str | None = None
    width_mm: int
    height_mm: int
    depth_mm: int
    weight_g: int
    velocity: float = 0
    margin: float = 0
    verified: bool = False
    measured_at: str | None = None


class Placement(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    shelf_id: int = Field(foreign_key="shelf.id", index=True)
    product_id: int = Field(foreign_key="product.id")
    x_mm: int
    facings: int = 1
    stack: int = 1
    orientation: str = "front"
    locked: bool = False


class RuleRow(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    kind: str
    severity: str = "soft"
    param: int = 0
    enabled: bool = True


class ProposalRow(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    shelf_id: int = Field(foreign_key="shelf.id")
    payload: str
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    applied_at: str | None = None
