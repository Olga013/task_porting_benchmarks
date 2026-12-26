# Changes since `main`

This compares `dev/task-reconeval`, including local changes, with `main` at `8af08c6`.
See the [quick start](README.md#quick-start) for commands.

## Repository layout

The single Claude Code project on `main` is now two independent agents.
The evaluation suite runs separately.

- The porter's `CLAUDE.md` and `claude/` moved to `porter/agent/CLAUDE.md` and
  `porter/agent/.claude/`. The extractor has its own instructions, skills and settings.
- Each agent reads `agent/inputs/` and writes to its own `workspace/<run_id>/`.
  Both launchers accept `-r run_001` and an optional benchmark label (`-b reconeval`).
  Use a new run ID for a fresh workspace.
- Both launchers disable auto-memory. The porter's `new_port.sh` links project
  memory to `notes/memory/` by default. Pass `--no-link-memory` to skip it.

## Porter

- The [ReconEval instructions](porter/agent/inputs/PROMPT.md) specify one Nextflow
  workflow per split-specific dataset ID, such as `pbmc_split01`. LuCA uses end-to-end
  methods. PBMC-10M combines end-to-end and foundation-model methods with shared controls.
- The porter runs smoke tests unless asked otherwise. The evaluator handles full runs.
  The platform guide covers local Docker builds and Apptainer jobs on Slurm.
- Score records keep the method ID stable and store the configuration in `paramset_name`.
  The `paramset` records hyperparameters, `training_seed` and `evaluation_seed`.
- Validation checks configured controls and conflicting duplicate scores. When
  `runs.yaml` is present, the porter and evaluator compare it with `score_uns.yaml`
  and check run IDs, parent methods and training seeds.

## Extractor

The new [extraction workflow](extractor/agent/.claude/skills/extract-results/SKILL.md)
traces published values through papers, repositories, archives and other sources.
It writes reported and derived values to `output/reported_results.json`, keeps
recomputed scores separate and records gaps in `output/limitations.md`.
Validation checks source hashes, table cells, cited standard deviations and duplicates.

## Evaluation and reporting

- `--results-path` replaces `--smoke-results-dir` and `--full-scores-csv`.
  Choose either saved results or a fresh `--run-viash` execution.
  `--execution-tier` selects `smoke` (default) or `full` independently of the backend.
- Evaluation packs can specify full-run inputs and split columns per dataset.
  Score comparisons distinguish dataset IDs, normalizations, methods, configurations and metrics.
- The grader averages evaluation seeds within each training run, then weights
  training runs equally. `--aggregate-scores` adds a summary with both standard deviations.
- The porter's blind guard checks access to restricted results, other runs,
  the extractor and the evaluation suite. It logs denials in `notes/blind_guard.jsonl`.
  The grader audits all sessions and subagents in a supplied Claude project directory.
  Missing telemetry fails the integrity check.
- Reports default to `eval_suite/reports/<run_id>/<tier>/<timestamp>/`.
  [Aggregation](eval_suite/README.md#3-aggregate-multiple-graded-runs) selects the
  latest evaluation per task, run and tier. JSONL aggregation defaults to `full`.

See the [evaluation TODO](eval_suite/TODO.md) for open issues, including missing
published results, trace verification and minimum execution requirements.
