from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class FixtureIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    width_mm: int = Field(ge=400, le=3000)
    height_mm: int = Field(ge=900, le=2600)


class FixtureOut(BaseModel):
    id: int
    name: str
    width_mm: int
    height_mm: int
    status: str


class ShelfIn(BaseModel):
    elevation_mm: int = Field(ge=0)
    depth_mm: int = Field(default=600, ge=80, le=900)
    load_g: int = Field(default=150_000, ge=5_000, le=200_000)


class ShelfPatch(BaseModel):
    elevation_mm: int | None = Field(default=None, ge=0)
    depth_mm: int | None = Field(default=None, ge=80, le=900)
    load_g: int | None = Field(default=None, ge=5_000, le=200_000)


class PlacementIn(BaseModel):
    product_id: int
    x_mm: int = Field(default=0, ge=0)
    facings: int = Field(default=1, ge=1, le=6)
    stack: int = Field(default=1, ge=1, le=6)
    orientation: Literal["front", "side", "top_stack"] = "front"


class PlacementPatch(BaseModel):
    x_mm: int | None = Field(default=None, ge=0)
    facings: int | None = Field(default=None, ge=1, le=6)
    stack: int | None = Field(default=None, ge=1, le=6)
    orientation: Literal["front", "side", "top_stack"] | None = None
    locked: bool | None = None


RULE_KIND = Literal[
    "max_facings", "min_facings", "stack_limit",
    "brand_share_cap", "category_share_cap", "eye_level", "brand_block",
]


_PARAM_BOUNDS: dict[str, tuple[int, int]] = {
    "max_facings": (0, 6), "min_facings": (0, 6), "stack_limit": (0, 6),
    "brand_share_cap": (0, 100), "category_share_cap": (0, 100),
    "eye_level": (0, 100_000), "brand_block": (0, 1),
}


class RuleIn(BaseModel):
    kind: RULE_KIND
    severity: Literal["hard", "soft"] = "soft"
    param: int = Field(default=0, ge=0)
    enabled: bool = True

    @model_validator(mode="after")
    def _param_fits_kind(self) -> RuleIn:
        lo, hi = _PARAM_BOUNDS[self.kind]
        if not lo <= self.param <= hi:
            raise ValueError(f"{self.kind} param must be {lo}..{hi}, got {self.param}")
        return self


class RuleOut(RuleIn):
    id: int


class ProductOut(BaseModel):
    id: int
    code: str
    upc: str
    brand: str
    description: str
    category: str
    format: str
    width_mm: int
    height_mm: int
    depth_mm: int
    weight_g: int
    verified: bool
    measured_at: str | None = None


class PlacementOut(BaseModel):
    id: int
    shelf_id: int
    product_id: int
    x_mm: int
    facings: int
    stack: int
    orientation: str
    locked: bool
    extent_mm: int
    units_deep: int
    total_units: int


class ShelfOut(BaseModel):
    id: int
    elevation_mm: int
    depth_mm: int
    load_g: int
    used_mm: int
    load_used_g: int
    placements: list[PlacementOut]


class LayoutOut(BaseModel):
    fixture: FixtureOut
    shelves: list[ShelfOut]


class FindingOut(BaseModel):
    rule_type: str
    severity: str
    message: str
    placement_ids: list[int]


class ProposalOut(BaseModel):
    proposal_id: int
    shelf_id: int
    items: list[dict[str, Any]]
    rejected: list[dict[str, Any]]


class ApplyIn(BaseModel):
    accept: list[int] | None = None
