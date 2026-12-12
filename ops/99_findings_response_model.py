#!/usr/bin/env python3
"""ops/99 - type the findings endpoint against FindingOut.

It returned list[dict[str, Any]] with no response_model, so FindingOut was
dead and the shape was unpoliced. Built explicitly rather than via asdict,
because asdict yields a tuple where the schema says list[int].
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

OLD_SIG = '''@router.get("/shelves/{shelf_id}/findings")
def shelf_findings(shelf_id: int, db: Session = Depends(db_dep)) -> list[dict[str, Any]]:'''
NEW_SIG = '''@router.get("/shelves/{shelf_id}/findings", response_model=list[FindingOut])
def shelf_findings(shelf_id: int, db: Session = Depends(db_dep)) -> list[FindingOut]:'''

OLD_RET = "    return [asdict(f) for f in found]"
NEW_RET = """    return [
        FindingOut(rule_type=f.rule_type, severity=f.severity, message=f.message,
                   placement_ids=list(f.placement_ids))
        for f in found
    ]"""

OLD_IMP = "    FixtureOut,\n    LayoutOut,"
NEW_IMP = "    FixtureOut,\n    FindingOut,\n    LayoutOut,"


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def main() -> None:
    p = ROOT / "src" / "planogram" / "api" / "routes.py"
    text = p.read_text(encoding="utf-8")
    if NEW_SIG in text:
        print("  findings endpoint: already typed (skip)")
        return
    for old, new, label in ((OLD_IMP, NEW_IMP, "FindingOut import"),
                            (OLD_SIG, NEW_SIG, "findings signature"),
                            (OLD_RET, NEW_RET, "findings return")):
        if text.count(old) != 1:
            abort(f"expected 1 {label}, found {text.count(old)}")
        text = text.replace(old, new, 1)
    p.write_text(text, encoding="utf-8", newline="\n")
    print("  findings endpoint: OK (response_model=FindingOut, typed return)")

    t = ROOT / "tests" / "test_api.py"
    tt = t.read_text(encoding="utf-8")
    if "test_findings_shape" in tt:
        print("  findings test: already present (skip)")
        return
    tt += '''

def test_findings_shape(client, product, shelf):
    _, sh = shelf
    client.post("/api/v1/rules", json={"kind": "min_facings", "severity": "hard", "param": 3})
    client.post(f"/api/v1/shelves/{sh['id']}/placements",
                json={"product_id": product.id, "x_mm": 0, "facings": 1})
    found = client.get(f"/api/v1/shelves/{sh['id']}/findings").json()
    assert found and set(found[0]) == {"rule_type", "severity", "message", "placement_ids"}
    assert isinstance(found[0]["placement_ids"], list)
'''
    t.write_text(tt, encoding="utf-8", newline="\n")
    print("  findings test: OK")


if __name__ == "__main__":
    main()
