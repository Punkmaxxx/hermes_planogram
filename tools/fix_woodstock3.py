# ruff: noqa
#!/usr/bin/env python3
"""Match on name with brand and size suffix stripped from both sides."""
from __future__ import annotations

import py_compile
import shutil
import sys
from pathlib import Path

T = Path(__file__).resolve().parents[1] / "tools" / "woodstock.py"
GO = "--go" in sys.argv


def sub(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"FAIL {label}: {n} matches")
    print(f"  ok   {label}")
    return text.replace(old, new)


src = T.read_text()

src = sub(src,
          'def norm(text: str) -> str:\n'
          '    return re.sub(r"[^a-z0-9]", "", text.lower())\n',
          'SIZE_TAIL = re.compile(\n'
          '    r"[\\s_\\-]*\\d+(?:\\.\\d+)?\\s*(?:fl\\s*oz|oz|lbs?|lb|ct|pk|pack)\\b.*$", re.I\n'
          ')\n'
          '\n'
          '\n'
          'def norm(text: str) -> str:\n'
          '    return re.sub(r"[^a-z0-9]", "", text.lower())\n'
          '\n'
          '\n'
          'def base(text: str) -> str:\n'
          '    """Name without brand or pack size, for comparing across sources."""\n'
          '    t = SIZE_TAIL.sub("", text or "")\n'
          '    t = re.sub(r"^woodstock\\s+", "", t.strip(), flags=re.I)\n'
          '    return norm(t)\n',
          "base() helper")

src = sub(src,
          '    known_desc = {norm(r[0]) for r in con.execute("SELECT description FROM product")}',
          '    known_desc = {base(r[0]) for r in con.execute("SELECT description FROM product")}',
          "known descriptions use base()")
src = sub(src,
          '        if upc in known_upc or norm(name) in known_desc:',
          '        if upc in known_upc or base(name) in known_desc:',
          "dedupe uses base()")
src = sub(src,
          '        (code, key(upc or ""), norm(desc or ""))\n',
          '        (code, key(upc or ""), base(desc or ""))\n',
          "sprite targets use base()")
src = sub(src,
          '    by_desc = {norm(n): g for g, (_, n) in pages.items()}\n',
          '    by_desc = {base(n): g for g, (_, n) in pages.items()}\n',
          "sprite lookup uses base()")

if not GO:
    print("\ndry run — re-run with --go")
    raise SystemExit(0)

shutil.copy2(T, T.with_suffix(".py.bak"))
T.write_text(src)
py_compile.compile(str(T), doraise=True)
print("compiled clean")