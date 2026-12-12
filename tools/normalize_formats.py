# ruff: noqa
"""Snap every product onto a canonical preset by container family and ounce band.

Dimensions come from formats.csv; product weight (contents) is left alone.
Dry run by default, --go to write.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv

BANDS: dict[str, list[tuple[float, float, str]]] = {
    "can":      [(0, 7, "can5"), (7, 13, "can12std"), (13, 20, "can15"),
                 (20, 35, "can28"), (35, 45, "water33"), (60, 80, "can66"), (95, 130, "can110")],
    "bevcan":   [(0, 7, "can5"), (7, 14, "can12std"), (14, 15.5, "can12slim"), (15.5, 22, "can16"),
                 (22, 40, "bottle32")],
    "jar":      [(0, 5, "jar4"), (5, 11, "jar8"), (11, 14, "jar13"),
                 (14, 18.5, "jar16"), (18.5, 26, "jar24"), (26, 40, "jar32")],
    "bottle":   [(0, 7, "bottle5"), (7, 11, "bottle8"), (11, 15, "bottle12"),
                 (15, 20, "bottle17"), (20, 28, "bottle24"), (28, 40, "bottle32"),
                 (55, 75, "bottle64"), (75, 140, "bottle64")],
    "box":      [(0, 7.5, "box6"), (7.5, 9.6, "box8"), (9.6, 11, "box10"),
                 (11, 13, "box12"), (13, 15, "box14"), (15, 18, "box16"),
                 (18, 25, "box20"), (25, 40, "box24")],
    "fbox":     [(0, 8.5, "fbox8"), (8.5, 11.5, "fbox10"), (11.5, 14.5, "fbox12"),
                 (14.5, 18, "fbox16"), (18, 30, "fbox16")],
    "fbag":     [(0, 10.5, "fbag8"), (10.5, 12.5, "fbag12"), (12.5, 18, "fbag16"),
                 (18, 26, "fbag24"), (26, 40, "fbag32"), (40, 120, "fbag32")],
    "fveg":     [(0, 12.5, "fveg10"), (12.5, 14.5, "fveg12"), (14.5, 18.5, "fveg16"),
                 (18.5, 26, "fveg24"), (26, 40, "fbag32"), (40, 120, "fbag32")],
    "bagChip":  [(0, 2.6, "bagPop3"), (2.6, 7, "bagChip5"), (7, 9.5, "bagChip8"),
                 (9.5, 16, "bagChip12"), (16, 26, "bag20"), (26, 40, "bag32")],
    "bag":      [(0, 6.5, "bagPop3"), (6.5, 8, "bag7"), (8, 9, "bag8"), (9, 10, "bag9"), (10, 11, "bag10"),
                 (11, 15, "bag12"), (15, 19, "bag16"), (19, 23, "bag20"),
                 (23, 30, "bag24"), (30, 35, "bag32"), (35, 60, "bagFlour"), (60, 95, "flour2"),
                 (95, 200, "flour5")],
    "pouch":    [(0, 5, "pouch4"), (5, 7, "pouch6"), (7, 10, "pouch8"),
                 (10, 12, "pouch10"), (12, 15, "pouch12"), (15, 20, "bag16"), (20, 45, "bag32")],
    "bagFlour": [(0, 5, "bagPop3"), (5, 15, "bagChip8"), (15, 21, "bag16"), (21, 30, "bag24"), (30, 40, "bag32"),
                 (40, 70, "flour2"), (70, 95, "flour5"), (95, 145, "bagBulk7"), (145, 200, "flour10")],
    "cereal":   [(0, 12, "cereal10"), (12, 14, "cereal12"), (14, 15.2, "cereal14"),
                 (15.2, 17, "cereal15"), (17, 26, "bag24"), (26, 40, "bag32")],
    "carton":   [(0, 60, "cartonSoup")],
    "boxCracker": [(0, 15, "boxCracker"), (15, 26, "box16"), (26, 40, "box24")],
    "boxCookie":  [(0, 15, "boxCookie"), (15, 26, "box16")],
    "fixed":    [(0, 999, "")],
    "jug":      [(0, 999, "jug100")],
    "wipeStack": [(0, 999, "wipeStack")],
    "bottle2":  [(0, 999, "bottle2")],
    "cup":      [(0, 999, "cup4")],
    "charcoal": [(0, 999, "charcoal")],
}

FIXED = {"spice": "spice", "jug": "jug100",
         "wipeStack": "wipeStack", "bottle2": "bottle2", "cup": "cup4", "charcoal": "charcoal", "napkin": "napkin", "foil": "foil", "pt": "pt1",
         "tp": "tp4", "tube": "tubeChip"}

FROZEN_MEAL = ("pizza", "burrito", "enchilada", "lasagna", "ravioli", "tortelloni",
               "tortellini", "bowl", "pot pie", "wrap", "samosa", "nugget", "tender",
               "burger", "risotto", "macaroni", "penne", "casserole", "jambalaya",
               "curry", "gumbo", "tamale", "stir fry")
FROZEN_VEG = ("broccoli", "cauliflower", "pea", "corn", "bean", "spinach", "kale",
              "carrot", "blend", "vegetable", "fries", "hash", "edamame", "asparagus",
              "mushroom", "squash", "okra", "brussels", "romanesco", "stirfry",
              "mirepoix", "medley", "pepper", "potato", "yam")
SPICE = ("oregano", "cinnamon", "paprika", "cumin", "coriander", "cayenne",
         "nutmeg", "turmeric", "chili powder", "black pepper", "garlic powder",
         "onion powder", "ginger ground", "curry powder", "red pepper", "pepper black")
POURABLE = ("dressing", "ketchup", "oil", "vinegar", "syrup", "sauce", "mayonnaise",
            "mayo", "mustard", "squeeze", "spray")
NUTS = ("almond", "cashew", "walnut", "pecan", "pistachio", "pinenut", "peanut",
        "brazil nut", "seed", "chia", "hemp", "flax", "tahini", "sunflower")
FLOUR = ("flour", "meal", "oats", "oat", "grain", "rice", "lentil", "barley", "quinoa",
         "cornmeal", "polenta", "grits", "semolina", "starch", "millet", "teff",
         "sorghum", "buckwheat", "spelt", "rye", "bulgur", "farro", "couscous",
         "cacao", "sugar", "salt", "baking", "soda", "yeast", "gelatin")
CHIP = ("chip", "crisp", "pretzel", "popcorn", "puff", "cracker", "tortilla", "straw")


def oz_hint(desc: str) -> float:
    import re
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:oz|fl oz)", desc.lower())
    return float(m.group(1)) if m else 0.0


def family(cat: str, desc: str, brand: str, fmt: str, oz: float) -> str | None:
    c, d = cat.lower(), desc.lower()
    if brand == "Gap" or fmt.startswith("gap"):
        return None
    if "charcoal" in d: return "charcoal"
    if "fruit cup" in c: return "cup"
    if "wipes" in d: return "wipeStack"
    if "detergent" in d or "cleaner" in d:
        if oz >= 50: return "jug"
        if "pods" in d or "sngl" in d or "single" in d or "tabs" in d: return "pouch"
        return "bottle"
    if "trash" in d or "kitchen bags" in d: return "tp"
    if "extract" in d: return "bottle2"
    if "household" in c:
        if "foil" in d: return "foil"
        if "napkin" in d: return "napkin"
        if "trash" in d: return "tp"
        return "pt"
    if "spice" in c or c == "spices": return "spice"
    if "frozen" in c or "frozen" in d or "iqf" in d:
        # cans get filed under frozen categories by some importers; a can is a can
        if "bowl" not in d and any(
            w in d for w in ("chili", "baked beans", "refried", "chili beans")
        ):
            return "can"
        if "frozen meal" in c or "frozen entree" in c: return "fbox"
        if any(w in d for w in FROZEN_MEAL): return "fbox"
        if any(w in d for w in FROZEN_VEG): return "fveg"
        return "fbag"
    if oz < 5 and any(w in d for w in SPICE): return "spice"
    if "soup" in c or "soup" in d or "broth" in d or "stock" in d: return "carton"
    if "beverage" in c:
        if "juice" in d or "water" in d: return "bottle"
        if "broth" in d: return "carton"
        if "tofu" in d: return "jar"
        if any(w in d for w in ("granola", "lentil", "flour", "oat", "cereal", "seed")):
            return "bagFlour"
        return "bevcan"
    if "cereal" in c: return "cereal"
    if "popcorn" in d: return "bagChip"
    if "cookie" in c or "cookie" in d: return "boxCookie"
    if "cracker" in c or "cracker" in d: return "boxCracker"
    if "rice" in c or "grain" in c: return "bag"
    if "pasta" in c and "sauce" not in c: return "box"
    if "salsa" in c or "preserve" in c or "sauce" in c or "nut butter" in c:
        return "bottle" if any(w in d for w in POURABLE) else "jar"
    if "condiment" in c:
        return "bottle" if any(w in d for w in POURABLE) else "jar"
    if "confection" in c: return "bagChip"
    if "dried fruit" in c: return "bag"
    if "butter" in d and "peanut" in d or "almond butter" in d or "cashew butter" in d:
        return "jar"
    if "flour" in d: return "bagFlour"
    if "nut" in c or any(w in d for w in NUTS): return "pouch"
    if "snack" in c:
        if "pretzel" in d: return "bag"
        if "tube" in d or "crisps" in d and "tube" in fmt: return "tube"
        return "bagChip"
    if "baking" in c:
        if "flour" in d: return "bagFlour"
        if any(w in d for w in ("mix", "brownie", "cake", "scone", "cornbread")):
            return "box"
        return "bagFlour"
    if "canned" in c or "canned" in d:
        if "tuna" in d or "salmon" in d: return "can"
        if "apple sauce" in d: return "jar"
        if any(w in d for w in POURABLE): return "bottle"
        if any(w in d for w in ("pickle", "salsa", "sauce", "olive")): return "jar"
        if any(w in d for w in FLOUR): return "bagFlour"
        return "can"
    if "grocery" in c:
        if any(w in d for w in CHIP): return "bagChip"
        if any(w in d for w in POURABLE): return "bottle"
        if "bean" in d and oz >= 60: return "bagFlour"
        if any(w in d for w in FLOUR): return "bagFlour"
        if any(w in d for w in ("pickle", "relish", "sauerkraut")): return "jar"
        return "bag"
    return None


def preset(fam: str, oz: float) -> str | None:
    if fam in FIXED:
        return FIXED[fam]
    for lo, hi, key in BANDS.get(fam, []):
        if lo <= oz < hi:
            return key
    return None


def main() -> int:
    presets = {}
    for r in list(csv.reader(open(ROOT / "data" / "formats.csv")))[1:]:
        presets[r[0]] = (int(r[1]), int(r[2]), int(r[3]))

    import sqlite3
    db = sqlite3.connect(ROOT / "planogram.db")
    db.row_factory = sqlite3.Row
    rows = db.execute("select id, code, brand, category, description, format, weight_g, "
                      "width_mm, height_mm, depth_mm "
                      "from product").fetchall()

    moves: list[tuple[int, str, int, int, int, str, str]] = []
    unresolved: list[str] = []
    for r in rows:
        oz = r["weight_g"] / 28.35
        fam = family(r["category"] or "", r["description"] or "", r["brand"], r["format"] or "", oz)
        if fam is None:
            unresolved.append(f"{r['code']:8} {r['category'][:14]:14} {oz:6.1f}oz  "
                              f"no container family (was {r['format']})")
            continue
        key = preset(fam, oz)
        if key is None:
            unresolved.append(f"{r['code']:8} {r['category'][:14]:14} {oz:6.1f}oz  "
                              f"fam={fam} out of band (was {r['format']})")
            continue
        if r["format"] == key and (r["width_mm"], r["height_mm"], r["depth_mm"]) == presets[key]:
            continue
        moves.append((r["id"], r["code"], r["weight_g"], *presets[key], key, r["format"] or "-"))

    print(f"changes: {len(moves)}   unresolved: {len(unresolved)}")
    from collections import Counter
    print("\nby target preset:", Counter(m[6] for m in moves).most_common(30))
    print("\nsample:")
    for m in moves[:60]:
        print(f"  {m[1]:8} {m[2]/28.35:6.1f}oz  {m[7]:12} -> {m[6]}")
    print("\nunresolved (left untouched):")
    for u in unresolved[:25]:
        print("  ", u)

    if GO:
        for pid, _c, _w, w, h, d, key, _old in moves:
            db.execute("update product set format=?, width_mm=?, height_mm=?, depth_mm=? "
                       "where id=?", (key, w, h, d, pid))
        db.commit()
        print("\napplied", len(moves))
    else:
        print("\ndry run - rerun with --go")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
