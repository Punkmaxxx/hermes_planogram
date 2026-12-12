# ruff: noqa
"""Add the new brand block to the catalogue.

Dimensions and weights come from package formats, not per-item guesses. Inserts
straight into the database so existing fixtures and placements survive; re-seeding
would wipe layouts. All rows land unverified.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"

FORMATS = [
    # code, width, height, depth, weight_g
    ("can12slim", 58, 123, 58, 355),
    ("can12std", 66, 115, 66, 355),
    ("can16", 66, 123, 66, 473),
    ("tubeChip", 75, 230, 75, 100),
    ("bagPop3", 160, 220, 55, 85),
    ("bagChip5", 170, 220, 55, 142),
    ("boxCracker", 140, 200, 55, 170),
    ("boxCookie", 160, 200, 55, 200),
    ("cartonSoup", 95, 160, 95, 900),
    ("canOlive", 66, 115, 66, 200),
    ("bagFlour", 130, 200, 70, 900),
    ("bagFrozen", 150, 200, 45, 280),
]

BRANDS = [
    ("WAT", "Waterloo", "Beverages", "can12slim", 26, 0.34, [
        "Sparkling Water Grape", "Sparkling Water Peach", "Sparkling Water Black Cherry",
        "Sparkling Water Lemon", "Sparkling Water Lime"]),
    ("NIX", "Nixie", "Beverages", "can12slim", 18, 0.36, [
        "Sparkling Water Lime", "Sparkling Water Lemon", "Sparkling Water Grapefruit"]),
    ("LAC", "La Croix", "Beverages", "can12std", 31, 0.30, [
        "Sparkling Water Lime", "Sparkling Water Pamplemousse", "Sparkling Water Lemon",
        "Sparkling Water Orange"]),
    ("LD", "Liquid Death", "Beverages", "can16", 24, 0.38, [
        "Mountain Water Still", "Sparkling Water Lime", "Sparkling Water Severed Lime"]),
    ("BCP", "Boom Chicka Pop", "Snacks", "bagPop3", 22, 0.32, [
        "Sea Salt Popcorn", "Sweet and Salty Kettle Corn", "White Cheddar Popcorn"]),
    ("KET", "Kettle Chips", "Snacks", "bagChip5", 28, 0.31, [
        "Sea Salt Chips", "Salt and Vinegar Chips", "Jalapeno Chips", "Honey Dijon Chips"]),
    ("R66", "Route 66 Chips", "Snacks", "bagChip5", 14, 0.33, [
        "Original Chips", "BBQ Chips", "Salt and Vinegar Chips"]),
    ("LEV", "Lesser Evil", "Snacks", "bagPop3", 19, 0.35, [
        "Himalayan Pink Salt Popcorn", "No Cheese Cheesiness Popcorn", "Space Balls"]),
    ("BDC", "Boulder Canyon", "Snacks", "bagChip5", 16, 0.32, [
        "Sea Salt Chips", "Malt Vinegar Chips", "Hickory BBQ Chips"]),
    ("MN", "Mi Nina", "Salsas", "jar13", 21, 0.34, [
        "Salsa Verde", "Red Salsa", "Chipotle Salsa"]),
    ("HUM", "Humble Chips", "Snacks", "bagChip5", 12, 0.33, [
        "Sea Salt Chips", "Mesquite BBQ Chips"]),
    ("TGC", "The Good Crisp Company", "Snacks", "tubeChip", 15, 0.36, [
        "Original Crisps", "Sour Cream and Onion Crisps", "Aged White Cheddar Crisps"]),
    ("BTN", "Back to Nature", "Crackers", "boxCracker", 17, 0.30, [
        "Classic Round Crackers", "Wheat Crackers", "Granola Cookies"]),
    ("PAT", "Patagonia Provisions", "Soups", "cartonSoup", 9, 0.40, [
        "Roasted Garlic Soup", "Black Bean Soup", "Lentil Soup"]),
    ("FLA", "Flackers", "Crackers", "boxCracker", 8, 0.38, [
        "Flax Seed Crackers Rosemary", "Flax Seed Crackers Sea Salt"]),
    ("SML", "Simple Mills", "Crackers", "boxCracker", 20, 0.35, [
        "Almond Flour Crackers Original", "Almond Flour Crackers Farmhouse Cheddar",
        "Seed Flour Crackers Everything"]),
    ("TAT", "Tate's Bake Shop", "Cookies", "boxCookie", 23, 0.37, [
        "Chocolate Chip Cookies", "Oatmeal Raisin Cookies", "Lemon Cookies"]),
    ("PCF", "Pacific Foods", "Soups", "cartonSoup", 25, 0.29, [
        "Organic Tomato Soup", "Organic Butternut Squash Soup", "Organic Chicken Broth"]),
    ("NFR", "Native Forest", "Canned Goods", "canOlive", 11, 0.33, [
        "Organic Coconut Milk", "Quartered Artichoke Hearts", "Sliced Black Olives"]),
    ("AHM", "Arrowhead Mills", "Baking", "bagFlour", 13, 0.27, [
        "Organic Unbleached Flour", "Organic Yellow Cornmeal", "Organic Pancake Mix"]),
    ("CAS", "Cascadian Farm", "Frozen", "bagFrozen", 18, 0.31, [
        "Organic Frozen Blueberries", "Organic Frozen Broccoli Florets",
        "Organic Frozen Mixed Vegetables"]),
]


def main() -> None:
    con = sqlite3.connect(DB)
    dims = {c: (w, h, d, wt) for c, w, h, d, wt in FORMATS}
    dims["jar13"] = (60, 90, 60, 370)
    existing = {r[0] for r in con.execute("select code from product")}
    n = 0
    upc = 4256360000
    for prefix, brand, cat, fmt, vel, margin, items in BRANDS:
        w, h, d, wt = dims[fmt]
        for i, desc in enumerate(items, start=1):
            code = f"{prefix}{i:02d}"
            if code in existing:
                continue
            upc += 1
            con.execute(
                "insert into product (code, upc, brand, description, category, width_mm, "
                "height_mm, depth_mm, weight_g, velocity, margin, verified) "
                "values (?,?,?,?,?,?,?,?,?,?,?,0)",
                (code, str(upc).zfill(11), brand, desc, cat, w, h, d, wt, vel, margin))
            n += 1
    con.commit()
    total = con.execute("select count(*) from product").fetchone()[0]
    print(f"added {n} products across {len(BRANDS)} brands; catalogue now {total}")


main()