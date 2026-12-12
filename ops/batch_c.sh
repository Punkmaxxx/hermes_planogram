#!/usr/bin/env bash
# Batch C: move-edge scoping, schema/config/error tidy, catalogue pagination.
# Commits per step; gates once at the end. Nothing pushes.
set -euo pipefail
source "$(dirname "$0")/lib.sh"
ensure_branch

step() {
  local script="$1" msg="$2"
  echo; echo "================ $script ================"
  guard_clean
  bash "ops/$script.sh"
  commit "$msg"
}

step 97_move_edge_scope   "Move edge check scoped to the moved run; off-edge rows no longer block moves"
step 98_shelf_depth_default "ShelfIn depth default 450 -> 600 to match the model and every live shelf"
step 99_findings_response_model "Findings endpoint typed against FindingOut with a response_model"
step 100_catalogue_pagination "Paginate /catalogue with limit/offset; palette pages until exhausted"
step 101_drop_junk_copies "Delete *.bak/*.pre copies under src with a guard test"
step 102_drop_default_load_g "Drop dead config.default_load_g"
step 103_drop_unraised_codes "Delete two never-raised error codes with a registry guard test"
step 104_preflight_snapshot_path "Preflight: snapshot api/routes.py and api/errors.py, not the missing routes.py"

echo; echo "================ gates ================"
run_gates "$AUDIT_DIR/batch_c_gates.txt"
