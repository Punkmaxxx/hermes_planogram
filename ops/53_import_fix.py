# ruff: noqa
#!/usr/bin/env python3
"""Make ops/50's S3 import patch presence-based (sort-proof); ruff cleanup."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

p = ROOT / "ops/50_stack_rules.py"
t = p.read_text()
OLD_S3 = ('swap("src/planogram/api/routes.py",\n'
          '     "from .. import autofill\\n",\n'
          '     "from .. import autofill\\nfrom ..formats import stack_caps\\n",\n'
          '     "S3 routes import")\n')
NEW_S3 = ('_rt = load("src/planogram/api/routes.py")\n'
          'if "from ..formats import stack_caps" in _rt:\n'
          '    print("  skip (already applied): S3 routes import")\n'
          'else:\n'
          '    save("src/planogram/api/routes.py",\n'
          '         _rt.replace("from .. import autofill\\n",\n'
          '                     "from .. import autofill\\n'
          'from ..formats import stack_caps\\n", 1))\n'
          '    print("  applied: S3 routes import")\n')
if NEW_S3 in t:
    print("  skip: S3 already presence-based")
elif OLD_S3 in t:
    p.write_text(t.replace(OLD_S3, NEW_S3, 1))
    print("  applied: S3 presence-based")
else:
    print("  WARN: S3 anchor not found — paste ops/50_stack_rules.py")
print("53_import_fix: OK")
