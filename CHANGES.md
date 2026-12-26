# Changes since `main`

Two Claude Code agents now work independently. The porter builds the benchmark
without seeing published scores. The extractor finds those scores. The evaluation
suite compares the results without an agent.

This summary compares `dev/task-reconeval` and local changes with `main` (`8af08c6`).
See the [quick start](README.md#quick-start) for commands.

## Where files live

The root `CLAUDE.md` and `claude/` moved to `porter/agent/CLAUDE.md` and
`porter/agent/.claude/`. The extractor has its own instructions, skills and settings.

```text
porter/
├── agent/inputs/          Benchmark instructions and split files
└── workspace/run_001/     Ported code, data and notes
extractor/
├── agent/inputs/          Papers, source files and links
└── workspace/run_001/     Extraction script and published results
eval_suite/
└── reports/run_001/       Evaluation history
```

**Use a new run ID for a fresh workspace.** Both launchers accept `-r run_001`.
Changing the benchmark label with `-b reconeval` keeps the same workspace.

## 1. Port the benchmark

The porter runs smoke tests unless you request otherwise. The evaluator handles
full runs. The [platform guide](porter/agent/.claude/skills/op-platform-reference/SKILL.md)
covers local Docker builds and Apptainer jobs on Slurm.

### ReconEval workflows

The [porter prompt](porter/agent/inputs/PROMPT.md) specifies one Nextflow workflow
per dataset split. The dataset ID also serves as the workflow ID.

- `luca_split01` runs end-to-end methods.
- `pbmc_split01` combines end-to-end and foundation-model methods with shared controls.

The same `method_id` (e.g. `ae`) can have several configurations. A `paramset_name`
such as `d32_train42` identifies one. The `paramset` stores hyperparameters,
`training_seed` and `evaluation_seed`.

### Run isolation

The porter’s guard checks access to restricted results, other runs, the extractor
and the evaluation suite. It logs denials in `notes/blind_guard.jsonl`.

Both launchers disable auto-memory. The porter’s `new_port.sh` links project memory
to the run’s `notes/memory/` by default. Use `--no-link-memory` to skip the link.

## 2. Extract published results

The [extractor](extractor/agent/.claude/skills/extract-results/SKILL.md) traces
figures and tables back to papers, repositories and archives. It checks file
hashes, source cells, cited standard deviations and duplicate entries.

- `output/reported_results.json` contains published values and values derived
  using the authors’ calculations. Scores from new runs stay separate.
- `output/sources/` holds the supporting files.
- `output/limitations.md` records missing values and unresolved discrepancies.

## 3. Evaluate the port

### Update existing commands

Choose one score source when [grading a port](eval_suite/README.md#2-grade-a-ported-repository).

- **Saved results** — `--results-path` replaces `--smoke-results-dir` and `--full-scores-csv`.
- **Fresh run** — `--run-viash` builds and runs the benchmark.

Both modes default to `smoke`. Add `--execution-tier full` for a full evaluation.

### Validation

- The [evaluation pack](eval_suite/tasks/template/eval_pack.example.yaml) lets you set
  full-run inputs and the column used to check train/test overlap for each dataset.
- The porter and grader check configured controls and conflicting duplicate scores.
  When `runs.yaml` exists, they compare it with `score_uns.yaml` and verify run IDs,
  parent methods and training seeds.
- Pass the Claude project directory to `--telemetry-log` to audit all sessions and
  subagents. Missing telemetry fails the integrity check.

### Scores and reports

The grader matches scores by dataset, normalization, metric, method and configuration.
It averages evaluation seeds within each training run, then gives each training run
equal weight. `--aggregate-scores` adds a summary with both standard deviations.

Regrading preserves previous reports by default.

```text
eval_suite/reports/run_001/
├── smoke/<timestamp>/
└── full/<timestamp>/
```

[Aggregation](eval_suite/README.md#3-aggregate-multiple-graded-runs) uses the latest
evaluation for each task, run and tier. JSONL aggregation defaults to `full`.

See the [evaluation TODO](eval_suite/TODO.md) for open issues with published
results, execution traces and minimum execution requirements.
