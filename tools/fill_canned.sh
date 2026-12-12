#!/usr/bin/env bash
# Give every product described as "canned" a brand-appropriate can sprite.
set -euo pipefail
cd "$(dirname "$0")/.."

FALLBACK=FD20
[ -f "web/sprites/$FALLBACK.webp" ] || { echo "missing fallback donor $FALLBACK" >&2; exit 1; }

declare -A DONOR=(
  ["Woodstock"]=WOODSTOCK_CAN
  ["Field Day"]=FIELDDAY_CAN
  ["Amy's"]=AMYS_CAN
)

for b in "Woodstock" "Field Day" "Amy's" "Annie's" "Late July" "King Arthur" "Bob's Red Mill" "Rao's"; do
  d=${DONOR[$b]:-$FALLBACK}
  [ -f "web/sprites/$d.webp" ] || d=$FALLBACK
  printf '\n== %s -> %s\n' "$b" "$d"
  .venv/bin/python -m tools.fill_cans --match canned --brand "$b" --donor "$d" --go
done

.venv/bin/python -m tools.fill_cans --sync
