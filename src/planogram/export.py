"""CSV schedule and printable HTML pack."""
# ruff: noqa: E501  # jinja template lines are data, not code

from __future__ import annotations

import csv
import io
from datetime import UTC, datetime

from jinja2 import Template
from sqlmodel import Session

from .models import Fixture
from .repo import load_of, placements_of, product_or_404, shelves_of
from .units import depth_used, extent, total_units, units_deep

PACK = Template("""<!doctype html><meta charset="utf-8">
<title>{{ fixture.name }} — elevation pack</title>
<style>
 @page{size:landscape;margin:12mm}
 *{box-sizing:border-box}
 body{font:10px/1.4 ui-sans-serif,system-ui,sans-serif;color:#111;margin:12px}
 h1{font-size:14px;margin:0 0 2px} .meta{color:#555;font-size:9px;margin-bottom:6px}
 .fixture{display:flex;gap:6px;flex-wrap:wrap}
 .elev{break-inside:avoid;margin-bottom:10px;width:100%}
 .elev-header{display:flex;justify-content:space-between;font-size:9px;color:#444;margin-bottom:1px}
 .band{position:relative;height:30px;border-bottom:2px solid #333;background:#fafafa}
 .tile{position:absolute;bottom:0;border:1px solid #555;font-size:6px;overflow:hidden;display:flex;align-items:center;justify-content:center;color:#fff;text-shadow:0 0 2px rgba(0,0,0,.6);white-space:nowrap;padding:0 2px}
 table{width:100%;border-collapse:collapse;font-size:8px;margin-top:8px}
 th,td{border:1px solid #999;padding:2px 3px;text-align:left} th{background:#eee}
 .scale{display:flex;font-size:7px;color:#888;margin-top:2px;gap:0}
 .scale div{flex:1;text-align:center;border-left:1px solid #ccc}
 .scale div:first-child{border-left:none}
 @media print{body{margin:0}.elev{break-inside:avoid}.meta{color:#666}}
</style>
<h1>{{ fixture.name }} — elevation pack</h1>
<div class="meta">{{ fixture.width_mm }}×{{ fixture.height_mm }}mm fixture · {{ generated }} · {{ placements }} placements · {{ units }} units · {{ shelves|length }} shelves</div>
<div class="fixture">{% for shelf in shelves %}
<div class="elev"><div class="elev-header"><strong>Shelf {{ shelf.elevation_mm }} mm</strong>
<span>depth {{ shelf.depth_mm }} mm · load {{ (shelf.load_used_g/1000)|round(1) }}/{{ (shelf.load_g/1000)|round(0) }} kg</span></div>
<div class="band">{% for p in shelf.rows %}<div class="tile" style="left:{{ p.left }}%;width:{{ p.width }}%;height:{{ p.height }}px;background:{{ p.colour }}">{{ p.label }}</div>{% endfor %}</div>
<div class="scale">{% for i in range(0, 13) %}<div>{{ (fixture.width_mm * i // 12)|round|int }}mm</div>{% endfor %}</div></div>
{% endfor %}</div>
<table><thead><tr><th>Elev</th><th>X</th><th>Code</th><th>UPC</th><th>Brand</th><th>Item</th><th>W×H×D</th><th>F</th><th>St</th><th>Deep</th><th>Units</th></tr></thead><tbody>
{% for r in rows %}<tr><td>{{ r.elevation }}</td><td>{{ r.x }}</td><td>{{ r.code }}</td><td>{{ r.upc }}</td><td>{{ r.brand }}</td><td>{{ r.description }}</td><td>{{ r.dims }}</td><td>{{ r.facings }}</td><td>{{ r.stack }}</td><td>{{ r.deep }}</td><td>{{ r.units }}</td></tr>{% endfor %}
</tbody></table>""", autoescape=True)

PALETTE = ["#a63b2f", "#4a5c66", "#8a6a3a", "#b5762a", "#7a4a2e", "#2f6b7a", "#3f7a8a",
           "#4a6b5a", "#6a4a7a", "#7a6a2a"]


def _colour(brand: str) -> str:
    return PALETTE[sum(map(ord, brand)) % len(PALETTE)]


def schedule_csv(db: Session, fixture: Fixture) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["elevation_mm", "x_mm", "code", "upc", "brand", "item",
                     "width_mm", "height_mm", "depth_mm", "facings", "stack",
                     "units_deep", "total_units", "verified"])
    for shelf in shelves_of(db, fixture.id or 0):
        for p in placements_of(db, shelf.id or 0):
            prod = product_or_404(db, p.product_id)
            used = depth_used(p.orientation, prod.width_mm, prod.depth_mm)
            deep = units_deep(shelf.depth_mm, used, p.orientation)
            writer.writerow([shelf.elevation_mm, p.x_mm, prod.code, prod.upc, prod.brand,
                             prod.description, prod.width_mm, prod.height_mm, prod.depth_mm,
                             p.facings, p.stack, deep, total_units(p.facings, deep, p.stack),
                             int(prod.verified)])
    return buf.getvalue()


def pack_html(db: Session, fixture: Fixture) -> str:
    shelves, rows, units = [], [], 0
    for shelf in shelves_of(db, fixture.id or 0):
        tiles = []
        for p in placements_of(db, shelf.id or 0):
            prod = product_or_404(db, p.product_id)
            w = extent(p.orientation, prod.width_mm, prod.depth_mm) * p.facings
            used = depth_used(p.orientation, prod.width_mm, prod.depth_mm)
            deep = units_deep(shelf.depth_mm, used, p.orientation)
            total = total_units(p.facings, deep, p.stack)
            units += total
            tiles.append({
                "left": p.x_mm / fixture.width_mm * 100,
                "width": w / fixture.width_mm * 100,
                "height": max(6, min(24, prod.height_mm / 12)),
                "colour": _colour(prod.brand),
                "label": f"{prod.brand[:10]} {p.facings}f",
            })
            rows.append({
                "elevation": shelf.elevation_mm, "x": p.x_mm, "code": prod.code,
                "upc": prod.upc, "brand": prod.brand, "description": prod.description,
                "dims": f"{prod.width_mm}×{prod.height_mm}×{prod.depth_mm}",
                "facings": p.facings, "stack": p.stack, "deep": deep, "units": total,
            })
        shelves.append({
            "elevation_mm": shelf.elevation_mm, "depth_mm": shelf.depth_mm,
            "load_g": shelf.load_g, "load_used_g": load_of(db, shelf), "rows": tiles,
        })
    return str(PACK.render(
        fixture=fixture, shelves=shelves, rows=rows, units=units,
        placements=len(rows), generated=datetime.now(UTC).strftime("%Y-%m-%d %H:%M"),
    ))
