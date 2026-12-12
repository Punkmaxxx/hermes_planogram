# ruff: noqa
#!/usr/bin/env python3
"""Tidy: drop applied AHM033-037 remove rows from dispositions; fix 59's
name-match scoring (containment-primary, URL-based case-code exclusion);
wire GO into 59's wrapper."""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

print("== disposition.csv: drop applied removals ==")
dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    rows = list(csv.DictReader(fh))
before = len(rows)
rows = [r for r in rows
        if not (r["code"] in {"AHM033", "AHM034", "AHM035", "AHM036", "AHM037"}
                and r["action"] == "remove")]
with dispo.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print(f"  {before} -> {len(rows)} rows")

print("== 59: containment-primary scoring + URL-based case exclusion ==")
p = ROOT / "ops/59_fd_fix.py"
t = p.read_text()
OLD = '''        scored = []
        for stoks, val, u in by_name:
            if val.startswith("100"):        # prefer unit codes over case codes
                continue
            inter = len(dtoks & stoks)
            score = inter / max(1, len(dtoks)) * 0.7 \\
                + SequenceMatcher(None, " ".join(sorted(dtoks)),
                                  " ".join(sorted(stoks))).ratio() * 0.3
            scored.append((score, val, u, stoks))
        scored.sort(reverse=True)
        top = [s for s in scored if s[0] >= 0.55]'''
NEW = '''        scored = []
        for stoks, val, u in by_name:
            if re.search(r"-100\\d+\\.html$", u):   # case codes: URL-level exclusion
                continue
            inter = len(dtoks & stoks)
            score = (inter / max(1, len(dtoks)),
                     SequenceMatcher(None, " ".join(sorted(dtoks)),
                                     " ".join(sorted(stoks))).ratio())
            scored.append((score, val, u))
        scored.sort(reverse=True)
        best = scored[0][0][0] if scored else 0.0
        top = [s for s in scored
               if s[0][0] >= best - 0.02 and s[0][0] >= 0.6]'''
if NEW in t:
    print("  skip: 59 scoring already fixed")
elif OLD in t:
    p.write_text(t.replace(OLD, NEW, 1))
    print("  applied: 59 scoring")
else:
    print("  WARN: 59 scoring anchor not found — paste ops/59_fd_fix.py")

print("== 59 wrapper: GO wiring ==")
w = ROOT / "ops/59_fd_fix.sh"
wt = w.read_text()
OLDW = '$PYTHON ops/59_fd_fix.py 2>&1 | tee "$AUDIT_DIR/fd_fix.txt"'
NEWW = ('if [ "${GO:-0}" = "1" ]; then\n'
        '  $PYTHON ops/59_fd_fix.py --go 2>&1 | tee "$AUDIT_DIR/fd_fix.txt"\n'
        "else\n"
        '  $PYTHON ops/59_fd_fix.py 2>&1 | tee "$AUDIT_DIR/fd_fix.txt"\n'
        "fi")
if NEWW in wt:
    print("  skip: GO already wired")
elif OLDW in wt:
    w.write_text(wt.replace(OLDW, NEWW, 1))
    print("  applied: 59 wrapper GO")
else:
    print("  WARN: wrapper anchor not found — paste ops/59_fd_fix.sh")
print("60_tidy: OK")
