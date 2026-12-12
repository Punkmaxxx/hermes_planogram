# ruff: noqa
#!/usr/bin/env python3
"""Stack rendering: multiply visual height by stack, tile sprites vertically,
add stack separator lines, show stack count in the label."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
p = ROOT / "web/index.html"
t = p.read_text()

if "unitH" in t and "stack_render" in t:
    print("  skip (already applied)")
    raise SystemExit(0)


def swap(old, new, label):
    global t
    if new in t:
        print(f"  skip (already applied): {label}")
        return
    if t.count(old) != 1:
        print(f"  WARN (x{t.count(old)}): {label}")
        return
    t = t.replace(old, new)
    print(f"  applied: {label}")


# 1. height calculation: multiply by stack
swap(
    "      const ph = gap ? Math.min(40, bandH) : Math.min(prod.height_mm * scale, bandH);\n"
    "      const px = p.x_mm * scale, py = y - ph;\n"
    "      const totalW = Math.max(2, p.extent_mm * scale);\n"
    "      const unitW = totalW / p.facings;\n",

    "      const unitH = prod.height_mm * scale;\n"
    "      const ph = gap ? Math.min(40, bandH) : Math.min(unitH * p.stack, bandH);\n"
    "      const px = p.x_mm * scale, py = y - ph;\n"
    "      const totalW = Math.max(2, p.extent_mm * scale);\n"
    "      const unitW = totalW / p.facings;\n",

    "stacked height calculation",
)

# 2. sprite tiling: loop over facings AND stack levels
swap(
    "      if (hasSprite(prod.code)) {\n"
    "        for (let f = 0; f < p.facings; f++) {\n"
    "          const fx = px + f * unitW;\n"
    "          g += `<svg x=\"${fx}\" y=\"${py}\" width=\"${unitW}\" height=\"${ph}\" overflow=\"hidden\"\n"
    "                  preserveAspectRatio=\"none\">\n"
    "                  <image href=\"/static/sprites/${esc(prod.code)}.webp\" width=\"${unitW}\" height=\"${ph}\"\n"
    "                    preserveAspectRatio=\"none\"/></svg>`;\n"
    "          if (f) g += `<line x1=\"${fx}\" x2=\"${fx}\" y1=\"${py}\" y2=\"${y}\"\n"
    "                         stroke=\"#fff\" stroke-opacity=\".45\" stroke-width=\"1\"/>`;\n"
    "        }\n"
    "      }\n",

    "      if (hasSprite(prod.code)) {\n"
    "        for (let f = 0; f < p.facings; f++) {\n"
    "          const fx = px + f * unitW;\n"
    "          for (let s = 0; s < p.stack; s++) {\n"
    "            const sy = y - (s + 1) * unitH;\n"
    "            if (sy < py) continue;\n"
    "            g += `<svg x=\"${fx}\" y=\"${sy}\" width=\"${unitW}\" height=\"${unitH}\" overflow=\"hidden\"\n"
    "                    preserveAspectRatio=\"none\">\n"
    "                    <image href=\"/static/sprites/${esc(prod.code)}.webp\" width=\"${unitW}\" height=\"${unitH}\"\n"
    "                      preserveAspectRatio=\"none\"/></svg>`;\n"
    "          }\n"
    "          if (f) g += `<line x1=\"${fx}\" x2=\"${fx}\" y1=\"${py}\" y2=\"${y}\"\n"
    "                         stroke=\"#fff\" stroke-opacity=\".45\" stroke-width=\"1\"/>`;\n"
    "        }\n"
    "        for (let s = 1; s < p.stack; s++) {\n"
    "          const sy = y - s * unitH;\n"
    "          if (sy > py) g += `<line x1=\"${px}\" x2=\"${px + totalW}\" y1=\"${sy}\" y2=\"${sy}\"\n"
    "                         stroke=\"#fff\" stroke-opacity=\".35\" stroke-width=\"1\"/>`;\n"
    "        }\n"
    "      }\n",

    "sprite stack tiling + separators",
)

# 3. label: show stack count
swap(
    "${p.facings}f·${p.units_deep}d</text>`;",
    "${p.facings}f·${p.units_deep}d${p.stack > 1 ? '·' + p.stack + 's' : ''}</text>`;",
    "stack count in label",
)

p.write_text(t)
print("92_stack_render: OK — hard-reload the editor (Ctrl+Shift+R)")
