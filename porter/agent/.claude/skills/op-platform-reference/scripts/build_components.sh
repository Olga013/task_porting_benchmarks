#!/bin/bash
# Build all component images of a task repo and FAIL if any docker build failed.
# viash exits 0 even when a docker build fails (op-platform-reference SKILL.md, Testing), so
# this greps the log. Builds are tagged :dev, which Nextflow needs for local runs.
#
# usage: build_components.sh <task_repo> [log_file] [extra viash ns build args...]
# exit: 0 all built; 1 build or log check failed
set -uo pipefail
cd -- "${OP_RUN_DIR:-.}" || exit 1
repo=$(realpath -- "${1:?task repo}") || exit 1
shift
log=$(realpath -m -- "${1:-$repo/temp/build_$(date +%Y%m%d_%H%M%S).log}") || exit 1
shift || true
mkdir -p "$(dirname "$log")"
cd -- "$repo" || exit 1
viash ns build --parallel --setup cachedbuild "$@" 2>&1 | tee "$log" >/dev/null
build_exit=$?
# Only grep status 1 means the log was readable and no errors matched.
grep -nE -m 20 "ERROR|failed to solve|Error response from daemon" "$log"
if [[ $? -ne 1 ]]; then
  echo "BUILD FAILED: see $log" >&2; exit 1
fi
[ "$build_exit" -ne 0 ] && { echo "Build pipeline exited $build_exit: see $log" >&2; exit 1; }
echo "BUILD OK ($(grep -c 'Building container' "$log") images built or cached; log $log)"
