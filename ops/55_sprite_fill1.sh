#!/usr/bin/env bash
# Sprite phase 1: apply the brand-site resolver where it proved out, probe
# the citymarket apply path on a small brand, then re-scan.
source "$(dirname "$0")/lib.sh"

echo "== baseline scan (checks whether dry-runs wrote anything) =="
$PYTHON ops/51_sprite_scan.py 2>&1 | head -6 || true
echo

BRANDS=("Back to Nature" "Bob's Red Mill" "Rao's" "Lesser Evil" "Simple Mills"
        "King Arthur" "Liquid Death" "Pacific Foods" "Annie's" "Waterloo"
        "Woodstock" "Cascadian Farm" "The Good Crisp Company" "Boom Chicka Pop")
for b in "${BRANDS[@]}"; do
  echo "=== fetch_sprites APPLY: $b ==="
  timeout 1200 $PYTHON tools/fetch_sprites.py --brand "$b" 2>&1 | tail -3
  echo
done

echo "=== citymarket APPLY probe: Nixie (3 gaps) ==="
timeout 600 $PYTHON tools/fill_sprites_citymarket.py --brand "Nixie" 2>&1 | tail -3

echo
echo "== post-campaign scan =="
$PYTHON ops/51_sprite_scan.py > "$AUDIT_DIR/sprite_scan_post1.txt" 2>&1
head -8 "$AUDIT_DIR/sprite_scan_post1.txt"

bash ops/06_commit_push.sh \
  "Sprites phase 1: brand-site fills across 14 brands; citymarket apply probe (Nixie)" \
  --push
