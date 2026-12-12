#!/usr/bin/env python3
"""ops/108 - bound RuleIn.param per rule kind.

A single le=100 was applied to every kind, but eye_level is a velocity/week
threshold and 100/wk is a busy SKU, not a ceiling. Bounds move to a table
keyed on kind: the count rules share the schema's own 0..6 facings/stack
ceiling, the two share caps are percentages, eye_level gets a velocity range,
and brand_block carries no meaningful param beyond 0/1.

Values arrive as ValidationError -> the existing problem+json 422.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

OLD_IMP = "from pydantic import BaseModel, Field"
NEW_IMP = "from pydantic import BaseModel, Field, model_validator"

OLD = '''class RuleIn(BaseModel):
    kind: RULE_KIND
    severity: Literal["hard", "soft"] = "soft"
    param: int = Field(default=0, ge=0, le=100)
    enabled: bool = True
'''
NEW = '''_PARAM_BOUNDS: dict[str, tuple[int, int]] = {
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
'''


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def main() -> None:
    p = ROOT / "src" / "planogram" / "schemas.py"
    text = p.read_text(encoding="utf-8")
    if "_param_fits_kind" in text:
        print("  rule bounds: already applied (skip)")
    else:
        for old, new, label in ((OLD_IMP, NEW_IMP, "pydantic import"),
                                (OLD, NEW, "RuleIn block")):
            if text.count(old) != 1:
                abort(f"expected 1 {label}, found {text.count(old)}")
            text = text.replace(old, new, 1)
        p.write_text(text, encoding="utf-8", newline="\n")
        print("  rule bounds: OK (per-kind table, le=100 removed)")

    t = ROOT / "tests" / "test_rule_param_bounds.py"
    if t.exists():
        print("  bounds test: already present (skip)")
        return
    t.write_text('''# ruff: noqa: ANN001, ANN201
def test_eye_level_accepts_a_velocity_above_100(client):
    r = client.post("/api/v1/rules",
                    json={"kind": "eye_level", "severity": "soft", "param": 500})
    assert r.status_code == 201, r.text
    assert r.json()["param"] == 500


def test_facings_rule_still_capped_at_six(client):
    r = client.post("/api/v1/rules", json={"kind": "max_facings", "param": 7})
    assert r.status_code == 422
    assert r.json()["code"] == "validation_error"


def test_eye_level_upper_bound_is_enforced(client):
    r = client.post("/api/v1/rules", json={"kind": "eye_level", "param": 100_001})
    assert r.status_code == 422


def test_defaults_are_in_bounds():
    from planogram.rules import DEFAULTS
    from planogram.schemas import _PARAM_BOUNDS

    for kind, value in DEFAULTS.items():
        lo, hi = _PARAM_BOUNDS[kind]
        assert lo <= value <= hi, f"default {kind}={value} outside {lo}..{hi}"
''', encoding="utf-8", newline="\n")
    print("  bounds test: OK (4 tests, incl. defaults-in-bounds)")


if __name__ == "__main__":
    main()
