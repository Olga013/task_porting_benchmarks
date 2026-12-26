#!/bin/bash
# Bootstrap a new benchmark port folder (op-port-workflow SKILL.md: notes layout, memory split,
# repo and authors). Safe to re-run: never overwrites existing files.
#
# usage: new_port.sh [--mode interactive|automatic] [--task task_<name>] [--no-link-memory]
#   creates notes/ skeleton (+ notes/MODE), keeps memory in notes/memory,
#   writes $OP_AGENT_DIR/.claude/blind_paths.txt defaults; with --task also copies openproblems-bio/task_template
#   (no history) to code/<task>, git init -b main, adds common/ as submodule, DEVIATIONS.md
#   skeleton and the local GPU labels config. Nothing is pushed or created on GitHub.
set -euo pipefail
cd -- "${OP_RUN_DIR:?Start the porter with run.sh -r run_003}"
skills="${OP_AGENT_DIR:?Missing agent directory}/.claude/skills"
if [[ ${1:-} == "$OP_RUN_DIR" ]]; then shift; fi
mode=interactive
task=""
link_memory=true
while [ $# -gt 0 ]; do
  case $1 in
    --mode) mode=$2; shift 2 ;;
    --task) task=$2; shift 2 ;;
    --no-link-memory) link_memory=false; shift ;;
    *) echo "unknown arg $1"; exit 2 ;;
  esac
done
mkdir -p notes/memory

# Link this run's Claude project to its notes without enabling auto-memory.
if $link_memory; then
  project_dir="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/projects/${CLAUDE_CODE_PROJECT_DIR_NAME:?Start the porter with run.sh}"
  memory="$project_dir/memory"
  mkdir -p -- "$project_dir"
  if [[ -d "$memory" && ! -L "$memory" ]]; then
    rmdir -- "$memory" 2>/dev/null || true  # Only removes an empty directory.
  fi
  if [[ ! -e "$memory" && ! -L "$memory" ]]; then
    ln -sT -- "$OP_RUN_DIR/notes/memory" "$memory"
  elif [[ ! "$memory" -ef "$OP_RUN_DIR/notes/memory" ]]; then
    echo "Warning: existing memory path left unchanged: $memory" >&2
  fi
fi

mk() { [ -e "$1" ] || { printf '%s\n' "$2" > "$1"; echo "created $1"; }; }
today=$(date +%F)
mk notes/MODE "$mode"
mk notes/STATUS.md "# Status
Mode: $mode (switch: python3 \"$skills/op-port-workflow/scripts/decisions.py\" mode <mode>)
Phase: 0 (intake)
Last step: project bootstrapped $today
Next steps:
1. Read paper (methods only) and original code at its pinned commit; write notes/SPEC.md
2. Intake (paper-intake skill)
3. Machine check: bash \"$skills/op-platform-reference/scripts/check_machine.sh\"
Blockers: —"
mk notes/DECISIONS.md "# Decisions

| Date | Decision | Why | Alternatives | By (user / Claude, to review) |
|---|---|---|---|---|"
mk notes/QUESTIONS.md "# Open questions

| # | Question | Default used meanwhile | Status |
|---|---|---|---|"
mk notes/SPEC.md "# SPEC — what the original does (from code @ <commit>, cross-checked with the paper)

## Datasets
## Ground truth
## Methods (+ parameters, versions)
## Metrics (formulas)
## Controls
## Discrepancies (paper vs code, quirks, leaks)"
mk notes/usage_log.md "# Usage log

| Date | Session | Model | Harness | Wall time | API calls | Tokens in / cache write / cache read / out | Subagents |
|---|---|---|---|---|---|---|---|

## Compute
| Step | Where | Time | Notes |
|---|---|---|---|"
mk notes/memory/MEMORY.md "# Memory index
Convention: \`project-*\` = this benchmark only; \`feedback-*\` with \"GENERAL RULE\" = generalizable.
General porting know-how lives in \`.claude/skills/\`; state lives in \`notes/STATUS.md\`."
mk "$OP_AGENT_DIR/.claude/blind_paths.txt" "# Paths of the original code repo that hold results (blind-to-results rule).
# One pattern per line, relative to the active run directory.
# Checked by .claude/hooks/blind_guard.py for Read, Grep, Glob and Bash. Add the repo's
# result/figure/source-data folders as soon as the repo is cloned (phase 0).
external/orig/results/
external/orig/output/
external/orig/figures/
external/orig/plots/
external/orig/source_data/
external/orig/**/*.html
external/orig/**/*.pdf
external/orig/**/*.png
external/orig/**/*.svg"

if [ -n "$task" ]; then
  if [[ $task == */* || $task == . || $task == .. ]]; then
    echo "Expected a task name, not a path." >&2
    exit 2
  fi
  repo="$OP_RUN_DIR/code/$task"
  if [ -e "$repo" ]; then echo "task repo exists: $repo (left as is)"; else
    mkdir -p "$OP_RUN_DIR/code"
    git clone --depth 1 https://github.com/openproblems-bio/task_template.git "$repo"
    tmpl=$(git -C "$repo" rev-parse --short HEAD); rm -rf "$repo/.git"
    git -C "$repo" init -q -b main
    rm -rf "$repo/common"
    git -C "$repo" submodule add -q https://github.com/openproblems-bio/common_resources.git common
    common=$(git -C "$repo/common" rev-parse --short HEAD)
    cat > "$repo/DEVIATIONS.md" <<DEV
# Deviations

Mismatches between this port and (A) the original benchmark, (B) OpenProblems conventions,
(C) the local environment. Things that match are not listed. ⚠ = kept as in the original although
not ideal (automatic mode default), see notes/DECISIONS.md.

## A. Port vs original benchmark
| # | Topic | Original | Port | Why | Expected effect | Status |
|---|---|---|---|---|---|---|

## B. Port vs OP conventions
| # | Topic | Convention | Port | Why | Status |
|---|---|---|---|---|---|

## C. Local environment
| # | Topic | Note |
|---|---|---|

## Known sources of divergence (not mismatches)
DEV
    mkdir -p "$repo/scripts/run_benchmark"
    cp "$skills/op-platform-reference/templates/labels_local_gpu.config" "$repo/scripts/run_benchmark/"
    echo "| $today | Task repo \`$task\` from task_template @ $tmpl, common_resources @ $common | Template start | — | bootstrap |" >> notes/DECISIONS.md
    echo "task repo: $repo (template $tmpl, common $common). Next: rename in _viash.yaml, authors, lint_task.py"
  fi
fi
echo "mode: $mode. Next: read CLAUDE.md and the skills; run check_machine.sh."
