#!/usr/bin/env bash
# Drop the manifest gate from sprite rendering.
# Canvas: always attempt the image; a 404 renders nothing and leaves the rect visible.
# Palette: img with onerror self-removal.
set -euo pipefail
cd "$(dirname "$0")/.."

F=web/index.html
[ -f "$F" ] || { echo "no $F" >&2; exit 1; }

.venv/bin/python - "$F" <<'PY'
import sys, pathlib

p = pathlib.Path(sys.argv[1])
src = p.read_text(encoding="utf-8")
edits = [
    # render(): drop the guard, keep the loop
    ("      if (hasSprite(prod.code)) {\n        for (let f = 0; f < p.facings; f++) {\n",
     "      for (let f = 0; f < p.facings; f++) {\n"),
    # render(): drop the guard's closing brace, anchored on the label line after it
    ("        }\n      }\n      g += `<text x=\"${px + 2}\" y=\"${y - 3}\" font-size=\"7\" fill=\"#fff\">${p.facings}f·${p.units_deep}d</text>`;\n",
     "      }\n      g += `<text x=\"${px + 2}\" y=\"${y - 3}\" font-size=\"7\" fill=\"#fff\">${p.facings}f·${p.units_deep}d</text>`;\n"),
    # filterList(): unconditional thumbnail that hides itself on 404
    ("    .map(p => `<div class=\"p\" draggable=\"true\" data-id=\"${p.id}\">${\n        hasSprite(p.code) ? `<img src=\"/static/sprites/${esc(p.code)}.webp\" alt=\"\">` : ''}\n",
     "    .map(p => `<div class=\"p\" draggable=\"true\" data-id=\"${p.id}\">\n        <img src=\"/static/sprites/${esc(p.code)}.webp\" alt=\"\" onerror=\"this.remove()\">\n"),
]

for old, new in edits:
    n = src.count(old)
    if n == 0:
        if src.count(new):
            print(f"already applied: {new.splitlines()[0][:50]}")
            continue
        sys.exit(f"anchor not found:\n{old}")
    if n > 1:
        sys.exit(f"anchor matched {n} times, refusing to guess:\n{old}")
    src = src.replace(old, new)
    print(f"applied: {new.splitlines()[0].strip()[:60]}")

p.write_text(src, encoding="utf-8")
PY

sed -n '/<script>/,/<\/script>/p' "$F" | sed '1d;$d' > /tmp/ix.js
if command -v node >/dev/null; then
  node --check /tmp/ix.js && echo "js-ok"
else
  echo "node not installed, skipping syntax check"
fi

printf 'remaining guards: '
grep -c 'hasSprite(prod.code)' "$F" || true
printf 'onerror handlers: '
grep -c 'onerror="this.remove()"' "$F" || true
echo "done — reload with Ctrl+Shift+R"
