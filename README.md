# Planogram

2D elevation planogram service. Depth is capacity, never a rendered axis: a
placement stores facings and stack, and total units derive as
`facings × floor(usable_depth / product_depth) × stack`.

The catalogue covers 1,952 products across 46 brands drawn from UNFI-carried
and direct-import sources. Every row is `verified = 0` until someone measures
it — see "Measuring" below.

## Run

    python -m venv .venv && source .venv/bin/activate
    pip install -e '.[dev]'
    export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
    python -m planogram.seed            # loads data/catalogue.csv
    uvicorn planogram.main:app --reload

Editor at http://127.0.0.1:8000/ · OpenAPI at /docs

## Test

    pip install -r requirements-dev.txt
    pytest -q
    ruff check . && mypy src

## Rules

Rules are rows, not code: `max_facings`, `min_facings`, `stack_limit`,
`brand_share_cap`, `eye_level`, `brand_block`. Each is `hard` or `soft` and can
be disabled. Hard findings block `POST /fixtures/{id}/approve`.

Auto-fill never mutates. `POST /shelves/{id}/autofill` returns a proposal with
per-item reasons and rejections; `POST /proposals/{id}/apply` commits the
accepted subset, consumes the proposal, and re-validates everything against
the shelf as it is now. Any edit to an approved fixture returns it to draft.

## Stacking

Stackability is data, not arithmetic: `data/formats.csv` carries a `stack_max`
column. Cans and short jars stack two high; everything else defaults to one.
Auto-fill and the placement endpoints both clamp to it. Edit the column to
change the policy — no code involved.

## Measuring

Format presets are estimates. The workflow that replaces them:

- `GET /api/v1/products/pending-measurements` lists every row still on
  estimate dims (brand-filterable).
- `PATCH /api/v1/products/{id}/measurements` takes real width/height/depth/
  weight in mm and g, promotes the row to `verified = 1`, and stamps
  `measured_at`.
- The editor's inspector has a **Measure** panel: load the queue, pick a row
  (prefilled with the current estimates), tape-measure, save. The elevation
  re-renders with the real dimensions immediately.

## Data status

The catalogue has been through a full audit; what follows is its state, not
aspiration.

- 34 products have no barcode. Each is a real product whose barcode could not
  be sourced from any available record; the trail (what was tried, what was
  rejected, and why) is in `data/lookup_queue.csv` and `data/lookup_notes.csv`.
- Every placeholder-synthetic barcode found in the original catalogue (43 in
  the `4259x` ranges) has been blanked and queued. `W46`'s historically
  documented `0425632xxxxx` placeholder is queued for the same treatment.
- Case-level GTINs found riding on unit rows (W427, W152) were corrected or
  flagged; corrections cite their source in the disposition history.
- 1,090 products carry an 8-digit EAN-8. Treat these as store-internal item
  codes rather than EAN-8 GTINs — the brands behind them publish only
  `0425636...`-family barcodes — and do not zero-pad them.
- Field Day, Back to Nature and other cross-imported brands arrived twice
  (once per source tool). The duplicate families have been merged: one row per
  product, UPCs taken from the manufacturer's own site slugs and
  `citymarket.provisions.coop` records, both cited per row in the disposition
  history (archived under `.audit/`).
- Dimensions: the sync tool (`tools/sync_catalogue.py`) never overwrites
  measured dimensions, and format presets are used only to classify new rows.
  A partial unique index on `product.upc` (blanks exempt) makes duplicate
  barcodes a database error, not a process hope.
- Art: ~1,800 products have sprites sourced from current brand sites and the
  CityMarket catalogue; the remainder is listed in `data/sprite_gaps.csv`.
  A missing sprite falls back to a labelled rectangle by design.
  `data/sprites/sources.csv` is the provenance manifest; the served art is
  `web/sprites/`.
- `velocity` and `margin` are seeded deterministically from category and brand
  shape by `tools/seed_velocity.py`, not from sales.

Audit trail files: `data/disposition.csv` (cleared after each apply; archived
runs under `.audit/`), `data/lookup_queue.csv`, `data/lookup_notes.csv`,
`data/dedupe_candidates.csv`, `data/sprite_gaps.csv`.

`tools/check_upcs.py` reports barcode problems, `tools/flag_upc_ranges.py`
flags synthetic or malformed ones, and `tools/export_catalogue.py` refuses to
export a catalogue that would not reseed.

## Errors

RFC 9457 problem+json with a stable `code`. Register a code in `errors.py` and
add a test before raising it. Registered codes include `PLACEMENT_LOCKED`
(409, edits and moves against a locked placement) and
`PROPOSAL_ALREADY_APPLIED` (409).

## Clean room

Derived from public marketing, help-centre pages and file-format documentation.
No SPINS binary, schema or asset was inspected.
