#!/usr/bin/env bash
set -euo pipefail

benchmark="reconeval"
export OP_RUN_ID=""
usage="Usage: $0 -r run_003 [-b benchmark] (default: reconeval)"

while getopts ":r:b:h" opt; do
    case $opt in
        h) echo "$usage"; exit 0 ;;
        r) OP_RUN_ID="$OPTARG" ;;
        b) benchmark="$OPTARG" ;;
        :) echo "Error: -$OPTARG requires an argument. Use -h for help." >&2; exit 1 ;;
       \?) echo "Error: unknown option -$OPTARG. Use -h for help." >&2; exit 1 ;;
    esac
done

if [[ ! $OP_RUN_ID =~ ^run_[0-9]+$ ]]; then
    echo "Error: expected a run ID like run_003. Use -h for help." >&2
    exit 1
fi

export CLAUDE_CODE_PROJECT_DIR_NAME="porting_benchmarks-$benchmark-extractor-$OP_RUN_ID"
if [[ ! $benchmark =~ ^[A-Za-z0-9_-]+$ || ${#CLAUDE_CODE_PROJECT_DIR_NAME} -gt 64 ]]; then
    echo "Error: use letters, digits, _ or - for the benchmark and keep the full project name within 64 characters." >&2
    exit 1
fi

cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")/agent"
export OP_AGENT_DIR="$PWD"
workspace=$(realpath -m -- "$OP_AGENT_DIR/../workspace")
export OP_RUN_DIR="$workspace/$OP_RUN_ID"

if [[ -L "$OP_RUN_DIR" ]]; then
    echo "Refusing to use a symlink as the run directory: $OP_RUN_DIR" >&2
    exit 1
fi
mkdir -p -- "$OP_RUN_DIR"

export CLAUDE_CODE_DISABLE_AUTO_MEMORY=1
export CLAUDE_CONFIG_DIR="${CLAUDE_CONFIG_DIR:-$HOME/.claude}"

exec claude --add-dir "$OP_RUN_DIR" \
    --append-system-prompt "Use $OP_AGENT_DIR for inputs/ and .claude/. Keep all generated files in $OP_RUN_DIR."
