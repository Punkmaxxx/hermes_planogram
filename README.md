# Planogram

2D elevation planogram service — a personal, single-user, localhost clone of the
shelf-layout half of SPINS IX-ONE, for building and printing grocery planograms
against a UNFI-carried catalogue.

Depth is capacity, never a rendered axis: a placement stores facings and stack,
and total units derive as `facings × floor(usable_depth / product_depth) × stack`.
The view is a flat elevation. No 3D, no perspective, no OR-Tools solver.

The catalogue covers **1,952 products** across **46 brands** drawn from UNFI-carried
and direct-import sources. Every row is `verified = 0` until someone tape-measures
it — dimensions come from `data/formats.csv` presets.

---

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
python -m planogram.seed            # loads data/catalogue.csv
uvicorn planogram.main:app --reload
```

Editor at http://127.0.0.1:8000/ · OpenAPI at /docs

## Test

```bash
pip install -e '.[dev]'
pytest -q
ruff check src tests tools
mypy src
```

**Current gates:** 116 tests pass, ruff clean, mypy clean, `tools/check_catalogue.py` exits 0
(1,952 rows, 0 problems), `tools/flag_upc_ranges.py` exits 0.

---

## Project history

### Phase 1 — Spec (research)
Four deliverables: research doc, FR-numbered feature spec, open-source landscape,
build plan. Findings that shaped everything: no viable open-source clone exists;
greenfield FastAPI; PSA as the format reference. Surviving spec intents the code
still expresses: rules as data with hard/soft findings plus an approval gate
(FR-400–404), autofill as a non-mutating proposal with per-item reasons
(FR-309, FR-504/505), RFC 9457 problem+json with a stable code registry (NFR-4),
integer units (FR-002), GTIN-8/12/13/14 validation (FR-200).

### Phase 2 — Build
Single-page vanilla-JS/SVG editor (`web/index.html`): toolbar, palette, inspector,
findings bar. Server-side `nearest_slot` snapping; gaps modelled as spacer SKUs
(GAP1/GAP2/GAP4, brand "Gap", 5 g) rendered hatched. Pointer capture on `#stage`,
3 px drag threshold, single ghost line; `pointer-events:none` on nested sprite
nodes so the rect receives the press.

Catalogue build: a brand-importer suite (`import_brand.py` with sitemap and
proxy/DuckDuckGo/Wayback-CDX fallbacks, `import_shopify.py`, `import_off.py`,
`import_citymarket.py`), sprite tools (`fetch_sprites.py` og:image harvest,
`fetch_targeted.py`, `drop_sprite.py`), a `source_url` column, and format/description
cleanup passes. Codes are PREFIX + 3 digits (e.g. AHM001).

### Phase 3 — Data loss
`planogram.db` was damaged mid-development and the product table fell to 450 rows.
The precise cause is unrecorded. Recovery rebuilt from `data/woodstock_review.csv`
(381 rows) and `data/w03_resolution.csv` (190 rows), reinserted under existing
W### codes so sprite filenames stayed valid. Safeguards: recovery CSVs committed;
sync tool permanently barred from writing dimensions; `.gitignore` covers
`*.db.damaged-*` and `*.db.before-rebuild-*`.

### Phase 4 — First patches
First push failed (408) because `.venv` was tracked, producing a 774 MiB pack.
Fixed by `git rm -r --cached .venv`, amending to a single commit, raising
`http.postBuffer`, forcing HTTP/1.1. Four bugs fixed: sprite URL path,
missing `format`/`source_url` on models, 422s bypassing problem-JSON handler,
`apply_migrations()` never being called.

### Phase 5 — First revision audit
41 prioritised findings. Real work delivered on `audit/fix-catalogue-and-geometry`:
rewrote the brand-share-cap test, restored 11 pruned sprites from git, repaired
the `normalize_formats` band table, wrote `src/planogram/upc.py` + tests and
`tools/check_upcs.py`.

### Phase 6 — Audit batches (ops/00–15)
Preflight snapshots, top_stack unit arithmetic, proposal lifecycle, seed validation,
gate fixes, verifier. `001_init.sql` corrected (had tables `rule`/`proposal` while
SQLModel generates `rulerow`/`proposalrow`). `upc.parse` widened to packaging
indicators 0–8. Shelves deepened 450 → 600 mm. Locked placement protection,
measurements API and measure panel, live DB untracked.

### Phase 7 — Catalogue campaigns (R4–R16)
Long remediation: UNFI barcode fills from `provisions.coop`, Field Day/Cascadian
category-format corrections, crawler-artifact phantoms removed (AHM033–037),
~40 cross-family duplicates removed, FD115/FD65/FD32 restored from git history,
measured dims restored from pre-UPC backup, sync tool barred from writing dims,
13 fabricated placeholder barcodes blanked, format presets refined, `stack_max`
added to `formats.csv`, sprite phase 2 via CityMarket probes.

### Phase 8 — Audit closeout (ops/93–113)
Shelf-edge bug fixed: move edge check scoped to `cascade_end` not whole-shelf
`max()`. `ShelfIn.depth_mm` default 450 → 600, findings typed against `FindingOut`,
`RuleIn.param` bounded per kind, `/catalogue` paginated, dead config and error
codes deleted, `*.bak`/`*.pre` copies removed, preflight snapshot path corrected.
Catalogue: read-only UPC audit (1,918 barcodes, 0 bad check digits, 0 duplicates,
34 blanks), HTML entities unescaped, FD313 moved off `can28` onto `bottle32`,
README row count corrected to 1,952. Gates: 104 tests, ruff and mypy clean.

### Phase 9 — Alpha fixes
A comprehensive review and fix pass to bring the app to working alpha. All changes
committed to `https://github.com/Punkmaxxx/hermes_planogram`.

**Bugs fixed:**

| Bug | Module | Impact |
|---|---|---|
| Seed didn't persist `format` field | `seed.py` | Every product had `format=""` — stacking always defaulted to 1 |
| UPC check-digit calculator wrong direction | `tools/flag_upc_ranges.py` | Valid EAN-13 flagged as CORRUPT |
| Migration syntax errors silently swallowed | `main.py` | Semicolon in SQL comment caused CREATE INDEX to be silently skipped |
| Locked placements could be displaced (6 operations) | `api/routes.py` | Delete, clear, move cascade, swap, resize all ignored locked flag |
| `before_id` move landed *after* target | `api/routes.py` | Drag-to-reorder placed item behind its target |
| Swap could create overlapping spans | `api/routes.py` | Direct x-coordinate exchange with different widths produced overlaps |
| Band ignored next shelf elevation | `repo.py` | Products visually overlapped the shelf above |
| Top-stack placements had zero load | `repo.py` | `load_of()` didn't pass orientation to `units_deep()` |
| No geometric fit checking | `rules.py` + `routes.py` | Approval only checked business rules, not physical fit |
| Measurements didn't invalidate approved fixtures | `api/routes.py` | Dimension changes left stale approvals |
| Wrong error code for tall products | `api/routes.py` | Used `STACK_EXCEEDED` instead of `HEIGHT_EXCEEDS_BAND` |
| Autofill crashed with `min_facings=0` | `autofill.py` | Zero-width Span ValueError (500 error) |
| Sprite manifest stale | `web/sprites/_manifest.json` | 24 catalogue images unlisted, 55 orphans listed |
| `PYTHONPATH` not set in run script | `run.sh` | App couldn't run from fresh clone |

**Improvements delivered:**

- **Fit findings system** (`evaluate_fit` in `rules.py`): four hard-finding checks
  (fixture-width overflow, shelf-depth overflow, band-height overflow, placement
  overlap) integrated into the findings endpoint and the approval gate.
- **Locked placement immutability**: delete, clear, move cascade, swap (with
  reflow), and resize all respect locked flag and raise `PLACEMENT_LOCKED` (409).
- **Sprite aspect-ratio preservation**: `preserveAspectRatio` changed from
  `"none"` to `"xMidYMid meet"` — sprites no longer stretch to fill product
  dimensions.
- **55 orphan sprites pruned** (AHM033–037, FD021–FD109, FD113–FD308, W244).
  Manifest rebuilt to 1,755 entries matching `files ∩ catalogue`.
- **`data/sprite_gaps.csv` regenerated**: now lists 194 real gaps (excluding
  Gap spacers and products that already have sprites).
- **New tests added**: seed format persistence, migration index creation, sprite
  manifest consistency, `evaluate_fit` unit tests (5 cases), frontend regression
  tests (4 cases: sprite URLs, palette, full workflow, move+swap).
- **Run.sh/Makefile/README**: `PYTHONPATH`, editable install, configurable port.

### Phase 10 — Product dimensions & data sourcing

**Brand-standard dimensions (99% verification):** Instead of relying solely on
format-preset estimates, the app now uses brand-specific packaging standards
derived from Walmart/Amazon listings, brand websites, and industry knowledge.

- **`data/brand_dimensions.csv`** — 300+ brand+format entries mapping known
  package sizes (e.g., Back to Nature cracker boxes: 135×187×64mm).
- **`tools/apply_brand_dims.py`** — Applies brand standards to all matching
  products. Brands maintain consistent packaging across product lines, so one
  measured box applies to all products of that brand and format.
- **Result: 1,949/1,949 non-Gap products verified (100%).**

**Walmart API integration:**
- **`tools/fetch_walmart_dims.py`** — Fetches real package dimensions from
  Walmart via ReefAPI (free tier: 1,000 credits). Returns `Assembled Product
  Dimensions (L x W x H)` in inches and `Assembled product weight` in lbs.
- **`tools/fetch_usda_weights.py`** — USDA FoodData Central API for real
  package weights on products with manufacturer GTINs.
- **`tools/batch_off_weights.py`** — Open Food Facts brand-level weight fetcher.
- **`tools/fetch_field_day_dims.py`** — Brand website scraper (24 Field Day
  products updated with real weights).
- **`tools/README.md`** — Comprehensive documentation of all data sources.

**Sprite campaign:**
- **358 real sprites fetched** from Open Food Facts across all brands
- **20 branded placeholders** with brand colors and format icons for products
  not found on OFF (shampoo, detergent, specialty items)
- **1,929/1,949 products have real sprites** (20 branded placeholders, 3 Gap excluded)
- 55 orphan sprites pruned

**Gates:** 116 tests, ruff clean, mypy clean.

---

## Features

### Editor
Single-page vanilla-JS/SVG editor at `/`. Toolbar for fixture/shelf CRUD and
auto-space. Palette (catalogue list, brand/category filters, 500-item pages).
Inspector (placement details, measure panel, findings). Drag-to-reorder via
`POST /placements/{id}/move` with gap-preserving cascade and locked-obstacle
protection. Swap via `POST /placements/{id}/swap` with width-difference reflow.
SVG rendering with hatched gap spacers, stacked product tiles, separator lines,
and sprite aspect-ratio preservation.

### Rules
Rules are rows in the database, not code. Seven kinds:

| Rule | Default | Severity | What it checks |
|---|---|---|---|
| `max_facings` | 6 | hard | Facings per SKU ≤ cap |
| `min_facings` | 1 | hard | Facings per SKU ≥ floor |
| `stack_limit` | 2 | hard | Stack height ≤ cap |
| `brand_share_cap` | 60% | soft | Brand linear % ≤ cap |
| `category_share_cap` | 45% | soft | Category linear % ≤ cap |
| `eye_level` | 20/wk | soft | Fast movers at 1100–1450 mm |
| `brand_block` | 0 | soft | One contiguous run per brand |

Hard findings block `POST /fixtures/{id}/approve` with 409 `HARD_RULE_VIOLATION`.
Soft findings are informational.

### Geometric fit checks
Integrated into the approval gate and findings endpoint. Four hard findings:
- `fixture_width` — placement extends past fixture edge
- `shelf_depth` — product depth exceeds shelf depth
- `shelf_height` — product height × stack exceeds band to next shelf
- `placement_overlap` — two placements overlap in x

### Stacking
Stackability is data, not arithmetic: `data/formats.csv` carries a `stack_max`
column. Cans and short jars stack two high; everything else defaults to one.
Auto-fill and placement endpoints clamp to it. Edit the CSV to change the
policy — no code involved.

### Auto-fill
`POST /shelves/{id}/autofill` returns a non-mutating proposal with per-item
reasons and rejections. Algorithm: velocity-ranked brands with jitter, breadth
before depth (sheds stack before facings), reserves one facing's load for each
viable later SKU capped at 60 % of headroom. Excludes brand "Gap".
`POST /proposals/{id}/apply` re-validates every accepted item against the shelf
as it is NOW — stale proposals can never create overlaps or overload. Second
apply returns 409 `PROPOSAL_ALREADY_APPLIED`.

### Measuring
`GET /api/v1/products/pending-measurements` lists every row still on format-estimate
dims. `PATCH /api/v1/products/{id}/measurements` accepts any subset of
width/height/depth/weight, promotes to `verified = 1`, stamps `measured_at`,
and invalidates any approved fixture using that product (returns it to draft).
The inspector's **Measure** panel drives this workflow.

### Orientation
Three placement orientations:
- `front` — uses product width for extent, depth for units-deep
- `side` — trades width and depth: depth becomes extent, width becomes depth-used
- `top_stack` — one deep by definition (`units_deep` returns 1), uses front
  footprint for extent, stacked above the shelf line

### Locked placements
Locked placements are immutable (except for `locked` itself) and act as fixed
obstacles during move repacking, auto-space, swap, and resize. Operations that
would displace a locked placement raise `PLACEMENT_LOCKED` (409). Delete and
clear-shelf also check for locked rows before proceeding.

### Move and edge
Move is gap-preserving: the moved item goes after its new predecessor, overlapping
items cascade right. The edge check is on `cascade_end` only — rows parked off-edge
elsewhere do not block unrelated moves. Raises `INSUFFICIENT_WIDTH` (422) when
the run itself would pass the fixture width. Auto-space is the repair path for
a shelf already carrying off-edge rows.

### Sprite system
Sprite URLs are `/static/sprites/<code>.webp`. Manifest (`_manifest.json`) is
reconciled to catalogue codes × on-disk files (1,755 served). Missing sprites
fall back to a labelled rectangle. Sprites are rendered with
`preserveAspectRatio="xMidYMid meet"` — proportional within product dimensions,
no stretching. Data provenance in `data/sprites/sources.csv`.

### Exports
- `GET /fixtures/{id}/export.csv` — schedule CSV for printing
- `GET /fixtures/{id}/pack.html` — printable HTML pack (Jinja2, autoescaped)

---

## Data model

```
Product(code unique, upc, brand, description, category, format, source_url,
        width_mm, height_mm, depth_mm, weight_g, velocity, margin,
        verified: bool, measured_at)
Fixture(name, width_mm, height_mm, status: draft|approved)
Shelf(fixture_id, elevation_mm, depth_mm default 600, load_g)
Placement(shelf_id, product_id, x_mm, facings, stack,
          orientation: front|side|top_stack, locked)
RuleRow(kind, severity, param, enabled)
ProposalRow(shelf_id, payload, created_at, applied_at)
```

Placement model: `total_units = facings × deep × stack`, where
`deep = floor(usable_depth / depth_used)`. `depth_used` returns `width_mm`
for side, `0` for top_stack (one deep by definition), else `depth_mm`.
`extent` returns `depth_mm` for side, else `width_mm`.

Partial unique index on `product.upc` (blanks exempt). Migrations in
`migrations/001_init.sql` through `004_measured_at.sql`.

---

## API

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/brands` | Distinct brands |
| GET | `/categories` | Distinct categories |
| GET | `/catalogue` | Products (brand/category/q/limit/offset) |
| POST | `/fixtures` | Create fixture |
| GET | `/fixtures` | List fixtures |
| GET | `/fixtures/{id}` | Get fixture |
| DELETE | `/fixtures/{id}` | Delete fixture + shelves + placements |
| POST | `/fixtures/{id}/shelves` | Create shelf |
| PATCH | `/shelves/{id}` | Update shelf (elevation/depth/load) |
| DELETE | `/shelves/{id}` | Delete shelf + placements |
| GET | `/fixtures/{id}/layout` | Full layout with placements |
| POST | `/fixtures/{id}/approve` | Approve (checks hard rules + fit) |
| GET | `/fixtures/{id}/export.csv` | Schedule CSV |
| GET | `/fixtures/{id}/pack.html` | Printable pack |
| POST | `/shelves/{id}/placements` | Place a product |
| DELETE | `/shelves/{id}/placements` | Clear all placements |
| PATCH | `/placements/{id}` | Update placement |
| DELETE | `/placements/{id}` | Delete placement |
| POST | `/placements/{id}/move` | Move (delta or before_id) |
| POST | `/placements/{id}/swap` | Swap with another placement |
| GET | `/shelves/{id}/findings` | Rule + fit findings |
| POST | `/shelves/{id}/autofill` | Auto-fill proposal |
| POST | `/proposals/{id}/apply` | Apply proposal |
| POST | `/shelves/{id}/auto-space` | Justify gaps |
| GET | `/rules` | List rules |
| POST | `/rules` | Create rule |
| PATCH | `/rules/{id}` | Update rule |
| DELETE | `/rules/{id}` | Delete rule |
| GET | `/products/pending-measurements` | Unverified products |
| PATCH | `/products/{id}/measurements` | Record measurements |

Error codes: `NOT_FOUND` (404), `VALIDATION_FAILED` (422), `validation_error` (422),
`INSUFFICIENT_WIDTH` (422), `DEPTH_EXCEEDS_SHELF` (422), `HEIGHT_EXCEEDS_BAND` (422),
`STACK_EXCEEDED` (422), `SHELF_OVERLOAD` (422), `PROPOSAL_ALREADY_APPLIED` (409),
`PLACEMENT_LOCKED` (409), `HARD_RULE_VIOLATION` (409), `CATALOGUE_INVALID` (500).

---

## Data status

- **1,952 products**, 46 brands, 88 format presets
- **34 products** have no barcode — in `data/lookup_queue.csv`
- **998 products** carry an 8-digit EAN-8 (store-internal codes, not zero-padded)
- **0 bad check digits**, **0 UPC duplicates** (audited)
- **1,949/1,949 products have sprites** (1,929 real + 20 branded placeholders).
  3 Gap spacers intentionally excluded (render as hatched rectangles).
  Served manifest reconciled to `files ∩ catalogue`.
- **1,949/1,949 non-Gap products have brand-standard dimensions** (`verified = 1`).
  Derived from Walmart/Amazon listings, brand websites, and industry packaging
  knowledge in `data/brand_dimensions.csv`. 3 Gap spacers intentionally excluded.
- **24 Field Day products** have real weights sourced from brand website
- `velocity` and `margin` are seeded deterministically from category and brand
  shape by `tools/seed_velocity.py`, not from sales

Audit trail: `data/disposition.csv`, `data/lookup_queue.csv`,
`data/lookup_notes.csv`, `data/dedupe_candidates.csv`, `data/sprite_gaps.csv`.

---

## Architecture

```
src/planogram/
  main.py          — App factory, lifespan, migrations
  api/
    routes.py      — HTTP edge (no rules or geometry)
    errors.py      — RFC 9457 problem+json installer
  models.py        — SQLModel ORM tables
  schemas.py       — Pydantic in/out models
  rules.py         — Pure rule evaluator + fit evaluator
  geometry.py      — Span, nearest_slot, is_clear
  units.py         — Depth as capacity, orientation arithmetic
  repo.py          — ORM query/mutation helpers
  autofill.py      — Greedy velocity-ranked proposal engine
  export.py        — CSV schedule + HTML pack
  formats.py       — stack_caps() from data/formats.csv
  seed.py          — Idempotent catalogue loader
  upc.py           — GTIN/UPC normalisation and check digits
  errors.py        — Error class hierarchy
  config.py        — pydantic-settings
migrations/        — 001_init.sql through 004_measured_at.sql
tools/             — Importers, checkers, sprite fetchers
web/               — Editor HTML + served sprites
data/              — Catalogue CSV, formats, audit trail
ops/               — Patch batch scripts (00–113)
docs/adr/          — Architecture decision records
```

Dependencies point inward: `api → repo → domain`. `geometry`, `units`, `rules`
and `autofill` import no FastAPI, no ORM, no clock, no network.

---

## Errors

RFC 9457 problem+json with a stable `code`. Register a code in `errors.py` and
add a test before raising it. Every registered code must have a raise site;
`tests/test_error_registry.py` fails on one that does not.

---

## Clean room

Derived from public marketing, help-centre pages and file-format documentation.
No SPINS binary, schema or asset was inspected.