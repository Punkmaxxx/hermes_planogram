# ruff: noqa
#!/usr/bin/env python3
"""Add the tests noqa header to the batch-4 test files (created post-loop)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADER = "# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702\n"

for rel in ("tests/test_move_locked.py", "tests/test_share_cap.py",
            "tests/test_shelf_patch_warnings.py"):
    p = ROOT / rel
    if not p.exists():
        print(f"  WARN: {rel} missing")
        continue
    t = p.read_text()
    if t.startswith("# ruff: noqa"):
        print(f"  skip: {rel} has header")
        continue
    p.write_text(HEADER + t)
    print(f"  applied: {rel} noqa header")

print("18_batch4_lint: OK")
