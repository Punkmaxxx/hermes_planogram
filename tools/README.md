# Dimension & Data Fetching Tools

These tools attempt to find real product dimensions and weights from public
online sources. Each targets a different source.

## Quick Reference

| Tool | Source | Data | Coverage | Rate Limit |
|---|---|---|---|---|
| `fetch_usda_weights.py` | USDA FoodData Central | Package weight (grams) | ~296 products with real GTINs | DEMO_KEY: ~10/min |
| `fetch_upcitemdb_dims.py` | UPCItemDB API | Dimensions (inches) + weight | Some products with real GTINs | Free tier: ~5/min |
| `fetch_field_day_dims.py` | fielddayproducts.com | Weight from product pages | 24 Field Day products | None |
| `fetch_dimensions.py` | Open Food Facts API | Weight + dims (rare) | Varies | 1 req/s |
| `fetch_product_dims.py` | Multi-source aggregator | Tries brand site → OFF | All products with source URLs | Depends on source |
| `batch_off_weights.py` | Open Food Facts (brand) | Weight by brand query | Brands in OFF | 2s between brands |

## Data Source Summary

### 1. USDA FoodData Central (Best for weights)
Free API from USDA Global Branded Food Products Database. Returns `packageWeight`
(e.g. "15 oz/425 g") for products with real manufacturer GTINs. ~296 of our
products have real GTINs (not UNFI-assigned 042563... codes).

Usage:
```bash
# Get a free API key at https://fdc.nal.usda.gov/api-key-signup.html
python tools/fetch_usda_weights.py --api-key YOUR_KEY
python tools/fetch_usda_weights.py --api-key YOUR_KEY --brand "Lesser Evil"
```

### 2. UPCItemDB (Some dimensions)
Free tier API returns `dimension` field (e.g. "3 X 6 X 8 inches") for some
products. Quality varies — some are real, some are placeholders (1×1×1).
Heavy rate limiting on free tier.

```bash
python tools/fetch_upcitemdb_dims.py --limit 20
```

### 3. Open Food Facts (Weight data)
Free API with weight data for many products. Currently experiencing 503 errors
but may recover. Brand-level queries are more efficient than UPC lookups.

```bash
python tools/batch_off_weights.py --brand "Field Day"
```

### 4. Brand website scraping
For brands with known product pages (Field Day, Late July, etc.), direct
scraping yields real weights from nutrition labels. The Field Day scraper
successfully updated 24 products.

## Database Coverage

| Category | Count |
|---|---|
| Total products | 1,952 |
| Products with sprites | 1,949 (3 Gap spacers excluded) |
| Real sprites from web | 1,813 |
| Placeholder sprites | 136 |
| Products with real weights | 24 (Field Day) |
| Products with format-estimate weights | 1,928 |
| Products with real GTINs (queryable) | ~296 |
| Products with UNFI-assigned UPCs | 624 |
| Products with 8-digit EAN-8 (store codes) | 998 |
| Products without UPC | 34 |

## Getting More Data

To get real weights for the ~296 products with real GTINs:
1. Sign up for a free USDA API key at https://fdc.nal.usda.gov/api-key-signup.html
2. Run: `python tools/fetch_usda_weights.py --api-key YOUR_KEY`

For dimensions, the only practical source is UPCItemDB's paid tier or
physical tape-measurement of products. No free source reliably provides
physical package dimensions (width × height × depth) for grocery products.