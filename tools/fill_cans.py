# ruff: noqa
"""Copy a donor can image onto products matching a description, dimensions or brand."""
import argparse, json, shutil, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
DIR = next((p for p in (ROOT / "web" / "sprites", ROOT / "data" / "sprites") if p.is_dir()),
           ROOT / "web" / "sprites")
MANIFEST, PROV = DIR / "_manifest.json", DIR / "_generic.json"
TOL = 2


def sync() -> int:
    files = {p.stem for p in DIR.glob("*.webp")}
    MANIFEST.write_text(json.dumps(sorted(files)))
    return len(files)


def load():
    con = sqlite3.connect(DB)
    sql = ("select code, description, width_mm, height_mm, depth_mm, brand, category "
           "from product order by code")
    return con.execute(sql).fetchall()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--match", default="", help="case-insensitive substring of the description")
    ap.add_argument("--w", type=int)
    ap.add_argument("--h", type=int)
    ap.add_argument("--d", type=int)
    ap.add_argument("--brand")
    ap.add_argument("--category", default="")
    ap.add_argument("--donor")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--sync", action="store_true")
    a = ap.parse_args()

    print(f"sprites dir: {DIR}")
    if not DIR.is_dir():
        raise SystemExit(f"no sprite directory at {DIR}")
    if a.sync:
        print(f"manifest rebuilt with {sync()} entries")
        return
    if not a.donor:
        raise SystemExit("--donor is required unless --sync is used")
    if not (DIR / f"{a.donor}.webp").is_file():
        raise SystemExit(f"donor {a.donor} has no sprite on disk in {DIR}")

    needle = " ".join(a.match.lower().split())

    def hit(desc, w, h, d, brand, cat):
        if needle and needle not in " ".join(desc.lower().split()):
            return False
        if a.w and abs(w - a.w) > TOL:
            return False
        if a.h and abs(h - a.h) > TOL:
            return False
        if a.d and abs(d - a.d) > TOL:
            return False
        if a.brand and brand != a.brand:
            return False
        if a.category and cat != a.category:
            return False
        return True

    rows = load()
    pool = [(c, d, b) for c, d, w, h, dp, b, cat in rows if hit(d, w, h, dp, b, cat)]
    hits = [(c, d, b) for c, d, b in pool if not (DIR / f"{c}.webp").is_file()]

    print(f"{len(hits)} unspruned of {len(pool)} matched")
    for c, d, b in hits:
        print(f"  {c}  {b} — {d}")
    if not hits or not a.go:
        return

    src = DIR / f"{a.donor}.webp"
    for c, _, _ in hits:
        shutil.copyfile(src, DIR / f"{c}.webp")

    prov = json.loads(PROV.read_text()) if PROV.is_file() else {}
    prov |= {c: a.donor for c, _, _ in hits}
    PROV.write_text(json.dumps(prov, indent=1, sort_keys=True))
    print(f"wrote {len(hits)} sprites; manifest now {sync()}")



main()
