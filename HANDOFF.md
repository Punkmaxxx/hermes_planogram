# Planogram — Next Engineer Handoff

You are taking over a 2D grocery shelf-planogram editor (FastAPI + SQLite + vanilla
JS/SVG). The app is at **alpha** — all core features work, 116 tests pass, ruff
and mypy are clean. Below is everything you need to continue.

---

## Quick start

```bash
cd ~/Public/sandbox/planogram
source .venv/bin/activate
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
python -m planogram.seed
uvicorn planogram.main:app --reload --port 8000
```

Editor at http://127.0.0.1:8000/ · Tests: `pytest -q` · Lint: `ruff check src tests tools`

---

## Where everything is

| Path | Purpose |
|---|---|
| `src/planogram/` | Python backend |
| `src/planogram/api/routes.py` | All HTTP endpoints (~800 lines) |
| `src/planogram/rules.py` | Pure rule evaluator + `evaluate_fit()` |
| `src/planogram/repo.py` | ORM query/mutation helpers |
| `src/planogram/seed.py` | Catalogue loader (idempotent) |
| `src/planogram/main.py` | App factory, lifespan, migrations |
| `src/planogram/autofill.py` | Greedy velocity-ranked proposal engine |
| `src/planogram/units.py` | Orientation arithmetic (depth as capacity) |
| `src/planogram/geometry.py` | Span, nearest_slot, is_clear |
| `src/planogram/errors.py` | Error hierarchy (RFC 9457) |
| `web/index.html` | Single-page editor (751 lines, no framework) |
| `web/sprites/` | Product sprite images (1,755 .webp files) |
| `data/catalogue.csv` | The master product catalogue (1,952 rows) |
| `data/formats.csv` | Format dimension presets + stack_max |
| `data/sprite_gaps.csv` | 194 products without sprites |
| `migrations/` | SQL migration files (001–004) |
| `tests/` | 116 pytest files |
| `tools/` | Importers, checkers, sprite fetchers |
| `ops/` | Historical patch batch scripts (00–113) |

---

## Source of truth

**`README.md`** has the complete project history (9 phases), all features, API
reference, data model, architecture diagram, and data status. Read it first.

**`Downloads/Original Deepseek Planogram Chat/Full Context Distll/full_context2.txt`**
is the 5,000+ line development history document — design decisions, ADRs, settled
context. When the code and that document disagree, the code wins, but the decisions
there are deliberate and should not be silently reversed.

---

## What was fixed in the alpha pass (Phase 9)

| Bug | Module | Impact |
|---|---|---|
| Seed didn't persist `format` | `seed.py` | All products had `format=""` |
| UPC check-digit wrong direction | `tools/flag_upc_ranges.py` | Valid EAN-13 flagged CORRUPT |
| Migration syntax errors swallowed | `main.py` | CREATE INDEX silently skipped |
| Locked placements displaceable | `api/routes.py` | 6 ops ignored locked flag |
| `before_id` move landed after target | `api/routes.py` | Drag-to-reorder broken |
| Swap could create overlaps | `api/routes.py` | Different widths = overlapping spans |
| Band ignored next shelf | `repo.py` | Products overlapped shelf above |
| Top-stack load = 0 | `repo.py` | `load_of()` missed orientation param |
| No geometric fit checks | `rules.py` + `routes.py` | Approval only checked business rules |
| Measurements didn't invalidate | `api/routes.py` | Stale approvals after dimension changes |
| Wrong error code for tall products | `api/routes.py` | Used `STACK_EXCEEDED` not `HEIGHT_EXCEEDS_BAND` |
| Autofill crashed `min_facings=0` | `autofill.py` | Zero-width Span → 500 |
| Sprite manifest stale | `web/sprites/_manifest.json` | 24 missing, 55 orphans listed |
| `PYTHONPATH` not set | `run.sh` | App couldn't run from fresh clone |

---

## Key design decisions to preserve

1. **Depth is capacity, not geometry.** `total_units = facings × deep × stack`,
   `deep = floor(usable_depth / depth_used)`. Never render a 3D axis.

2. **Integer mm and g throughout.** No floats in dimensions.

3. **Rules are data rows, not code.** Seven kinds, hard/soft severity, editable
   via API. `stack_max` from `data/formats.csv` enforced at place/patch/autofill.

4. **Autofill never mutates.** Returns a proposal with per-item reasons.
   `POST /proposals/{id}/apply` re-validates against the current shelf state.
   Second apply → 409.

5. **Locked placements are immutable.** Act as fixed obstacles during move,
   swap, resize, auto-space. Delete and clear-shelf also check for locks.

6. **Fit findings block approval.** `evaluate_fit()` checks fixture_width,
   shelf_depth, band_height, and placement_overlap — all severity "hard".

7. **Any edit to an approved fixture returns it to draft.** Via `_invalidate()`.

8. **Move is gap-preserving.** Cascade pushes overlapping items right; edge
   check is on `cascade_end` only (off-edge rows elsewhere don't block).

9. **Sprite manifest reconciled to files × catalogue.** `sprite_report.py --go`
   rebuilds it. Orphans pruned with `--prune`.

10. **The DB is not the backup.** `data/catalogue.csv` is. `tools/export_catalogue.py`
    refuses to export a catalogue that would not reseed.

---

## What to work on next (post-alpha)

### High priority
- **Deduplicate shelf elevations.** The API allows two shelves at the same
  elevation, which breaks `band_of` and causes visual overlaps. Add a unique
  constraint or check at create/patch time.
- **`patch_shelf` elevation change should revalidate.** Changing a shelf's
  elevation changes the band for shelves below it. Run findings and invalidate
  affected fixtures.
- **`patch_placement` facing increase to fit.** When expanding facings, the
  current code snaps to `nearest_slot` on overflow — but doesn't verify the
  snapped position doesn't overlap with the original placement's neighbours
  on the left. Add a left-side gap check.

### Recently completed (Phase 10)
- **Brand-standard dimensions applied.** `data/brand_dimensions.csv` has 300+
  brand+format entries. 1,949/1,949 non-Gap products verified (100%).
  Run `python tools/apply_brand_dims.py` after adding new standards.
- **Walmart API integration.** `tools/fetch_walmart_dims.py` uses ReefAPI
  (free tier, 800 credits remaining). API key in environment: `REEFAPI_KEY`.
  Returns `Assembled Product Dimensions (L x W x H)` in inches and weights in lbs.
- **Sprite campaign complete.** 1,949/1,949 products have sprites (1,929 real,
  20 branded placeholders). 358 sprites fetched from OFF, 55 orphans pruned.
- **Dimension-fetching tools committed.** See `tools/README.md` for full docs.

### Medium priority
- **Frontend test automation.** The browser DOM tests (`test_frontend_flows.py`)
  verify sprite URLs and API flows, but don't exercise actual SVG rendering or
  drag/drop. A Playwright/Selenium suite would catch visual regressions.
- **`data/sprite_gaps.csv` stale.** The alpha pass regenerated it, but any
  future sprite fetch campaign should update it first.

### Low priority / nice-to-have
- **Paginate the `/api/v1/catalogue` default.** Currently defaults to 1,000
  rows. Anything calling it bare gets a truncated list.
- **Clean up the git history.** The current single commit is large (3,020 files).
  Splitting sprites into a separate commit or using Git LFS would speed up clones.
- **Add `evaluate_fit` unit tests for edge cases.** The current 5 tests cover
  basic cases. Add tests for: negative x_mm, zero-extent placements, multiple
  overlapping items, and a placement exactly at the fixture edge.

---

## Diagnostics

```bash
# Full test suite
pytest -q

# Lint and type check
ruff check src tests tools
mypy src

# Catalogue integrity
python tools/check_catalogue.py          # 1,952 rows, 0 problems → exit 0
python tools/flag_upc_ranges.py data/catalogue.csv  # 0 corrupt → exit 0
python tools/check_upcs.py               # UPC audit

# Sprite manifest
python tools/sprite_report.py            # dry run
python tools/sprite_report.py --go       # rewrite manifest
python tools/sprite_report.py --go --prune  # rewrite + delete orphans

# Preflight (snapshots current state)
bash ops/00_preflight.sh

# The context document
cat "Downloads/Original Deepseek Planogram Chat/Full Context Distll/full_context2.txt"
```

---

## Git

```bash
git remote -v
# hermes  https://github.com/Punkmaxxx/hermes_planogram.git (fetch/push)

# The working branch
git branch  # hermes_planogram (or master in the clean repo)
```

Work on a feature branch, commit per fix, push to `hermes`. The sandbox is at
`~/Public/sandbox/planogram/`. A clean clone is at
`~/Public/sandbox/hermes_planogram_clean/` (pushed to GitHub).

---

## Key files to read before changing anything

1. `README.md` — full project documentation
2. `docs/adr/0001-modular-monolith.md` — architecture decision
3. `docs/adr/0002-depth-is-capacity.md` — depth model decision
4. `src/planogram/errors.py` — error code registry (add test for every new code)
5. `tests/test_error_registry.py` — fails on unregistered error codes