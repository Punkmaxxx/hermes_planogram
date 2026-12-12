#!/usr/bin/env bash
source "$(dirname "$0")/lib.sh"
$PYTHON ops/51_sprite_scan.py 2>&1 | tee "$AUDIT_DIR/sprite_scan.txt"
echo
echo "== sprite tool interfaces (help) =="
for t in sprite_report sprite_adopt fetch_sprites fetch_targeted \
         fetch_algolia_sprites fetch_aem_sprites fetch_brand_sprites \
         fill_cans fill_sprites_citymarket; do
  echo "--- tools/$t.py --help ---"
  $PYTHON "tools/$t.py" --help 2>&1 | head -12 || true
  echo
done
echo ">> paste the scan + helps"
