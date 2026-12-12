#!/usr/bin/env bash
# Sprite phase 2: verify the citymarket apply path on a small brand, then
# sweep all remaining gap brands with it if proven. Self-measuring throughout.
source "$(dirname "$0")/lib.sh"

echo "== fresh scan =="
$PYTHON ops/51_sprite_scan.py > "$AUDIT_DIR/sprite_scan_pre2.txt" 2>&1
head -4 "$AUDIT_DIR/sprite_scan_pre2.txt"

before=$(ls web/sprites 2>/dev/null | wc -l)
echo
echo "== citymarket verification probe: Nixie =="
timeout 600 $PYTHON tools/fill_sprites_citymarket.py --brand "Nixie" 2>&1 | tail -3
after=$(ls web/sprites 2>/dev/null | wc -l)
echo "sprites on disk: $before -> $after"

if [ "$after" -le "$before" ]; then
  echo ">> citymarket apply path NOT verified (nothing landed) — skipping the sweep."
  echo ">> Paste this output; phase 2b will route the gaps to targeted/algolia instead."
  bash ops/06_commit_push.sh "Sprites phase 2 probe: citymarket apply path failed verification" --push
  exit 0
fi

echo
echo "== probe verified — sweeping remaining gap brands via citymarket =="
cut -d, -f2 data/sprite_gaps.csv | tail -n +2 | sort | uniq -c | sort -rn \
  > "$AUDIT_DIR/gap_brands2.txt"
while read -r n brand; do
  [ -z "$brand" ] && continue
  [ "$brand" = "Gap" ] && continue   # spacer rows carry no art by design
  limit=$(( n < 80 ? n : 80 ))
  echo "=== citymarket APPLY: $brand (gaps: $n) ==="
  timeout 1200 $PYTHON tools/fill_sprites_citymarket.py \
    --brand "$brand" --limit "$limit" 2>&1 | tail -2
done < "$AUDIT_DIR/gap_brands2.txt"

echo
echo "== post-sweep scan =="
$PYTHON ops/51_sprite_scan.py > "$AUDIT_DIR/sprite_scan_post2.txt" 2>&1
head -12 "$AUDIT_DIR/sprite_scan_post2.txt"

$PYTHON tools/sprite_report.py 2>&1 | head -6

bash ops/06_commit_push.sh \
  "Sprites phase 2: citymarket fills across remaining gap brands (probe-verified)" \
  --push
