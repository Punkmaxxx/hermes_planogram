#!/usr/bin/env bash
# Baseline: branch guard, snapshot key files for remote review, record gate state.
source "$(dirname "$0")/lib.sh"
ensure_branch

echo ">> HEAD: $(git rev-parse --short HEAD) ($(git log -1 --pretty=%s))"
{
  echo "branch: $(git rev-parse --abbrev-ref HEAD)"
  echo "head:   $(git rev-parse HEAD)"
  echo; git log --oneline -15
} > "$AUDIT_DIR/baseline_git.txt"

# Snapshot every file a remote reviewer needs to see (audit ground truth).
SNAP="$AUDIT_DIR/snapshot"
mkdir -p "$SNAP/tests"
for f in src/planogram/models.py src/planogram/errors.py src/planogram/geometry.py \
         src/planogram/rules.py src/planogram/repo.py src/planogram/main.py \
         src/planogram/units.py src/planogram/schemas.py src/planogram/api/routes.py \
         src/planogram/api/errors.py src/planogram/autofill.py src/planogram/export.py \
         src/planogram/seed.py src/planogram/config.py src/planogram/upc.py \
         tests/conftest.py pyproject.toml requirements.txt requirements-dev.txt; do
  [ -f "$f" ] && cp "$f" "$SNAP/$(echo "$f" | tr '/' '_')"
done
ls tests/ > "$SNAP/tests_listing.txt" 2>/dev/null || true
echo ">> snapshots in $SNAP (paste these on request; they are not committed)"

# Keep .audit out of the repo.
grep -qx ".audit/" .gitignore 2>/dev/null || echo ".audit/" >> .gitignore

echo ">> baseline gates (failures here are expected to be zero, but recorded either way)"
run_gates "$AUDIT_DIR/baseline_gates.txt" || true
echo ">> preflight done"
