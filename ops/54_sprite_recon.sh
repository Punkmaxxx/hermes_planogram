#!/usr/bin/env bash
# Sprite campaign recon: for each gap brand, dry-run the two broad sources.
# Nothing is written to web/sprites. Per-brand transcripts in .audit/.
source "$(dirname "$0")/lib.sh"

SUMMARY="$AUDIT_DIR/sprite_recon_summary.txt"
: > "$SUMMARY"

# brand -> gap count from the scan
while IFS=, read -r code brand category format desc; do
  [ "$code" = "code" ] && continue
  echo "$brand"
done < data/sprite_gaps.csv | sort | uniq -c | sort -rn > "$AUDIT_DIR/gap_brands.txt"

while read -r n brand; do
  [ -z "$brand" ] && continue
  limit=$(( n < 40 ? n : 40 ))
  safe=$(printf '%s' "$brand" | tr -c 'A-Za-z0-9' '_')
  echo "=== $brand (gaps: $n, probing $limit) ===" | tee -a "$SUMMARY"

  echo "-- citymarket --" | tee -a "$SUMMARY"
  timeout 420 $PYTHON tools/fill_sprites_citymarket.py \
    --brand "$brand" --limit "$limit" --dry-run \
    > "$AUDIT_DIR/recon_citymarket_$safe.txt" 2>&1 || echo "  (failed/timed out)" | tee -a "$SUMMARY"
  tail -4 "$AUDIT_DIR/recon_citymarket_$safe.txt" | tee -a "$SUMMARY"

  echo "-- fetch_sprites (brand-site resolver) --" | tee -a "$SUMMARY"
  timeout 420 $PYTHON tools/fetch_sprites.py \
    --brand "$brand" --limit "$limit" --dry-run \
    > "$AUDIT_DIR/recon_brand_$safe.txt" 2>&1 || echo "  (failed/timed out)" | tee -a "$SUMMARY"
  tail -4 "$AUDIT_DIR/recon_brand_$safe.txt" | tee -a "$SUMMARY"

  echo | tee -a "$SUMMARY"
done < "$AUDIT_DIR/gap_brands.txt"

echo ">> summary at $SUMMARY — paste it (and any recon file that looks promising)"
