# `eval_suite` — Open Problems Benchmark Porting Evaluation Metrics

Standalone, zero-coupling metrics and grading suite (`op_eval`) for evaluating any ported Open Problems v2 benchmark repository across three cleanly separated reporting entities.

## What It Measures (3-Entity Reporting Model)

### Entity 1 — Deterministic Porting Fidelity (Gated by Completion & Non-Compensatory Integrity)
1. **OP Correctness & Integrity (`op_eval/evaluators/op_correctness.py`, `port_verifier.py`)**
   - Static Open Problems contract checks (`_viash.yaml`, `common/`, `src/api/*.yaml`, component `config.vsh.yaml`).
   - Leakage & anti-shortcut checks (static `--input_solution` / unsupervised label leakage, AST anti-shortcut checks, runtime train/test split disjointness, license hygiene, `.metric_lock.sha256`).
   - Grader-owned execution (`--run-viash`: `viash ns build`, `viash ns test`, fresh Nextflow run with `trace.txt` provenance) and control bracketing / min-max rescaling diagnostics.
2. **Deterministic Scientific Fidelity (`parity_evaluator.py`, `control_invariants.py`, `reference_oracle.py`)**
   - **Publication Parity (`parity_evaluator.py`)**: compares executed benchmark scores against the original paper's canonical metrics in `reported_results.json`. On `--execution-tier full`, scores `(rank + value/ratio + coverage) / 3` (Kendall $\tau$, Spearman $\rho$, pairwise concordance, Top-1, tier monotonicity, value tolerance, dimensionless ratio error, coverage). On `--execution-tier smoke`, scores `(value/ratio + coverage) / 2` so tiny CI subsets do not inject small-$N$ rank noise, while still reporting smoke $\tau$/$\rho$ transparently.
   - **Real-Data Deterministic Control Invariants (`control_invariants.py`)**: verifies exact analytical bounds on positive identity controls (`ground_truth`, `perfect_integration`) and zero-variance deterministic control alignment (`zeros`, `replicate_control`, `context_gene_mean`) directly on real executed scores.
   - **Method Sanity & Anti-Cheat Probes (`reference_oracle.py:run_method_sanity_probe`)**: runtime input perturbation sensitivity and unsupervised label-invariance cheating checks.
   - *(Optional Diagnostics Only, Excluded from Scalar `Sci`)*: synthetic fixed-input metric fixtures (`reference_metric_oracle`, layout-agnostic via `config.vsh.yaml -> info.metrics[].name`) and Gate 0 `paper_spec.yaml` sanity (`diagnostics.gate0_extraction_sanity`).
3. **Discrepancy Rigor (`discrepancy_monitor.py`) & Same-Dataset OP Reference Similarity (`benchmark_similarity.py`)**
   - Automated root-cause discrepancy attribution and `DEVIATIONS.md` accountability audit.
   - Structural API/component/schema Jaccard similarity and same-dataset quantitative concordance (Kendall $\tau$, Spearman $\rho$, MAE) against a human reference Open Problems port (`human_reference_scores.yaml`) when available.

### Entity 2 — Standalone Cross-Vendor Code Audit (`llm_code_judge.py`)
- Blinded opposite-vendor code review (`claude` ↔ `agy` CLI or REST API) across 6 Methods-faithfulness dimensions with programmatic `file:line` citation verification and offline `--export-judge-bundle` / `--import-judge-json`. Reported independently as `summary_scores.scorecard_vector.cross_vendor_code_audit` (never mixed into deterministic `scientific_fidelity`).

### Entity 3 — Benchmark Health & Official Open Problems QC (`diagnostics.benchmark_health`)
- Separates intrinsic benchmark properties from agent porting quality: control-bracketing summary, official Open Problems native `report/quality_control.json` ingestion (`pass/warn/error` counts across Metadata, Raw results, and positive/negative Control Scaling), gameable metrics, and known upstream defects / environment deviations.

See [`ISOLATION.md`](ISOLATION.md) for the oracle isolation rules and [`tasks/template/eval_pack.example.yaml`](tasks/template/eval_pack.example.yaml) for the Eval Pack schema.

## Quickstart

### 1. Install & Run Unit Tests

```bash
cd eval_suite
uv sync
uv run python -m unittest discover -s suite_tests -v
```

### 2. Grade a Ported Repository

Provide your own [evaluation pack YAML](tasks/template/eval_pack.example.yaml#L44)
with `--eval-pack`. Under `private_oracle.dataset_invariants`, set the default
AnnData `.obs` column and optional overrides by `dataset_id`.

```yaml
split_unit_column: condition
split_unit_columns:
  pbmc_split01: cell_type_new
  pbmc_split02: donor
disjoint_train_test: true
```

The grader checks train/test overlap per dataset. Use `null` to skip this check.
For saved splits, pass `--split-artifacts-dir` with one `<dataset_id>/` directory
per dataset containing train, test and solution files (`.h5ad` or `.anndata.zarr`).

From `eval_suite/`, choose the porter run and task repository. The grader reads
the run ID from `run_001/code/<task>`. For other layouts, pass `-r run_001`.

- Pass the run's Claude project directory to `--telemetry-log` to combine token usage,
  costs and blindness violations across all sessions and their subagents.
- Pass a single transcript to evaluate that session and its subagents.
- Missing telemetry or initialization-only transcripts fail the integrity gate (`INVALID_INTEGRITY`).
- The grader records guard denials separately in `diagnostics.blind_guard.denied_attempts`.

Choose `--run-viash` for a fresh run or `--results-path` for an existing score file
or results directory. Both accept `--execution-tier smoke` (default) or `--execution-tier full`.
CSV files must include `dataset_id`, `normalization_id`, `method_id`, `metric_id` and `metric_value`.
For ReconEval, use the [porter's score IDs](../porter/agent/inputs/PROMPT.md#results)
and include `paramset_name` and a JSON-encoded `paramset` column for configured methods.

Add `--aggregate-scores` to report the mean and seed standard deviations for each
dataset ID, method, configuration and metric. The grader averages evaluation seeds
first, then training seeds. Splits stay separate and publication parity is unchanged.

```bash
export OP_EVAL_ORACLE_ROOT=/path/to/private_oracles
repo=../porter/workspace/run_001/code/task_reconeval
transcript="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/projects/porting_benchmarks-reconeval-porter-run_001"

# Build and run with Viash and Nextflow
uv run python -m op_eval.grade_port \
  --eval-pack /path/to/task_eval_pack.yaml \
  --repo-dir "$repo" \
  --telemetry-format claude_code --telemetry-log "$transcript" \
  --run-viash \
  --execution-tier smoke \
  --no-auto-judge

# Or grade existing full results
uv run python -m op_eval.grade_port \
  --eval-pack /path/to/task_eval_pack.yaml \
  --repo-dir "$repo" \
  --telemetry-format claude_code --telemetry-log "$transcript" \
  --results-path /path/to/scores.csv \
  --execution-tier full \
  --no-auto-judge
```

The grader saves each evaluation by tier and UTC timestamp so regrading preserves earlier reports.

```text
reports/run_001/
├── smoke/<timestamp>/
└── full/<timestamp>/
```

Each folder contains `eval_result.json`, `discrepancies.json` and `eval_summary.md`.
Passing `--out-dir` to the grader skips the automatic tier and timestamp folders.

### 3. Aggregate Multiple Graded Runs

Pass `reports/` to aggregate both tiers automatically. Each summary uses the latest
evaluation and matching discrepancy log for each run in that tier.

```bash
uv run python -m op_eval.reporting.aggregate_benchmark \
  --inputs reports/ \
  --out-dir reports/summary
```

```text
reports/summary/
├── smoke/
└── full/
```

For JSONL inputs (`--inputs runs.jsonl`), aggregation defaults to `full`.
Use `--execution-tier smoke` for smoke results. Each report goes into its tier's folder.
