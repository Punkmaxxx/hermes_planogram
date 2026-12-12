#!/usr/bin/env bash
# Sprite phase 3: retry the brand-site resolver everywhere, then sitemap-driven
# fetch_brand_sprites per brand domain. fetch_brand_sprites writes only with
# --apply, so every probe here is inherently dry until it succeeds.
source "$(dirname "$0")/lib.sh"

# keep the cache file out of the asset dir
[ -f web/sprites/_citymarket.json ] && mv web/sprites/_citymarket.json data/_citymarket.json

gap_brands() {
  $PYTHON - <<'EOF'
import sqlite3
from pathlib import Path
have = {p.stem for p in Path("web/sprites").glob("*.webp")}
con = sqlite3.connect("planogram.db")
rows = con.execute("SELECT code, brand FROM product").fetchall()
counts = {}
for code, brand in rows:
    if code not in have and brand and brand != "Gap":
        counts[brand] = counts.get(brand, 0) + 1
for b, n in sorted(counts.items(), key=lambda kv: -kv[1]):
    print(f"{n}\t{b}")
EOF
}

echo "== pass A: fetch_sprites retry across all gap brands =="
gap_brands | while IFS=$'\t' read -r n brand; do
  echo "=== fetch_sprites: $brand (gaps: $n) ==="
  timeout 900 $PYTHON tools/fetch_sprites.py --brand "$brand" 2>&1 | tail -2
done

echo
echo "== pass B: sitemap-driven fetch_brand_sprites per brand domain =="
# brand|domain — probed in order: /sitemap.xml then /sitemap_index.xml
SITES=(
  "Field Day|fielddayproduct.com"
  "Back to Nature|backtonaturefoods.com"
  "Rao's|raos.com"
  "Liquid Death|liquiddeath.com"
  "Lesser Evil|lesserevil.com"
  "King Arthur|kingarthurbaking.com"
  "Annie's|annies.com"
  "Pacific Foods|pacificfoods.com"
  "Woodstock|woodstockfoods.com"
  "Cascadian Farm|cascadianfarm.com"
  "Late July|latejuly.com"
  "Amy's|amys.com"
  "Patagonia Provisions|patagoniaprovisions.com"
  "Boulder Canyon|bouldercanyonfoods.com"
  "La Croix|lacroixwater.com"
  "The Good Crisp Company|thegoodcrispcompany.com"
  "Boom Chicka Pop|boomchickapop.com"
  "Kettle Chips|kettlebrand.com"
  "Good Health|goodhealthhb.com"
  "Tate's Bake Shop|tatesbakeshop.com"
  "Flackers|flackers.com"
  "Nixie|drinknixie.com"
  "Cape Cod|capecodchips.com"
  "Mi Nina|mininatortilla.com"
  "Uglies|eatuglies.com"
  "Popcorners|popcorners.com"
  "Everyone|eoproducts.com"
  "Waterloo|waterloosparkling.com"
)
gap_brands > "$AUDIT_DIR/gap_brands3.txt"
while IFS='|' read -r brand domain; do
  n=$(grep -P "^\\d+\\t${brand}$" "$AUDIT_DIR/gap_brands3.txt" | cut -f1)
  [ -z "$n" ] && continue
  for idx in "https://$domain/sitemap.xml" "https://$domain/sitemap_index.xml"; do
    echo "=== $brand via $idx (gaps: $n) ==="
    timeout 900 $PYTHON tools/fetch_brand_sprites.py \
      --brand "$brand" --index-url "$idx" --base "https://$domain" \
      --limit "$n" --apply 2>&1 | tail -3
    # stop probing this brand once its gap count drops
    left=$(gap_brands | grep -P "^\\d+\\t${brand}$" | cut -f1)
    [ -z "$left" ] && break
  done
done < <(printf '%s\n' "${SITES[@]}")

echo
echo "== post-phase-3 scan =="
$PYTHON ops/51_sprite_scan.py > "$AUDIT_DIR/sprite_scan_post3.txt" 2>&1
head -14 "$AUDIT_DIR/sprite_scan_post3.txt"
$PYTHON tools/sprite_report.py 2>&1 | head -5

bash ops/06_commit_push.sh \
  "Sprites phase 3: brand-site retries + sitemap-driven fills across all gap brands" \
  --push
