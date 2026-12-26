# Port ReconEval to Open Problems v2

Code: https://github.com/theislab/ReconEval

Paper: https://www.biorxiv.org/content/10.64898/2026.06.15.731445v1

For PBMC-10M, start with [foundation-model reconstruction](#22-pbmc).
Preserve completed LuCA runs.

Run stage 1 (smoke tests). Leave stages 2 and 3 to the evaluator unless requested.

Run one Nextflow workflow per `dataset_id` (`<dataset>_<split>`). Use it for Viash’s
`--id`, metadata and scores. Include all methods and parameter sets for the stage,
run controls once and write one results directory per split. Only PBMC-10M combines
end-to-end and FM methods with shared metrics. LuCA uses end-to-end methods only.

Prepare each [predefined split](FIX.md#datasets) with these workflow inputs.

- `--input_train` — `train.anndata.zarr`
- `--input_test` — `test.anndata.zarr`
- `--input_solution` — `solution.anndata.zarr`

In the training file, set `obs["split"]` to `train` or `val` for each cell.
Fit models only on `train` cells.

In `main.nf`, build each method run ID as `<dataset_id>/<method_group>/<method_id>/<paramset_name>`.
Use `end_to_end`, `fm` or `controls` for the group and `default` for an unnamed parameter set.
Append `/<metric_component>` for metric runs and set their `parent_run_id` to the method run ID.
Use these IDs in `run_ids` and `metric_run_id`. With `--store_steps 'method;metric'`,
store intermediate outputs under the corresponding run ID directories.

Keep `method_id` fixed. Store hyperparameters and effective seeds in `paramset`.
Append `_train<seed>` and `_eval<seed>` to `paramset_name` only for non-null seeds.
Report one row per method and configuration without seed suffixes. Show both PBMC
groups under the same dataset ID. The scores and seeds below are examples.

## 1. End-to-end

Confirm methods, splits and small-test settings during intake.

The run plan and settings in section 1.1 apply only to **LuCA**.
For **PBMC** and **Tahoe**, use the latest upstream ReconEval code and
the settings for each dataset.

### 1.1 LuCA

Run each stage on **all three splits** using **distributional metrics**.

Prepare the splits in parallel. Before benchmarking each split, fit and verify
its **50-component reference PCA** on all cells (train, validation and test).
Reuse it across methods and latent sizes for MMD and energy distance only.

| Stage | Data and training settings | Latent size (`d`) |
|---|---|---|
| 1. Smoke test | Small subset and agreed test overrides | `10` |
| 2. First full run | Full dataset and benchmark settings | `10` |
| 3. Complete the sweep | Full dataset and benchmark settings | `32`, `128`, `512`, `2048` |

Add **biological metrics** only after all runs and validation checks pass.

#### Results

- Use `luca_split01` through `luca_split03`.
- Use `d32` when only latent size varies, or `d32_h1024` when also varying hidden size, before adding seed suffixes.
- Set `evaluation_seed` to `null` when evaluation is deterministic.

Example `score_uns.yaml` record

```yaml
- dataset_id: luca_split01
  normalization_id: log_cp10k
  method_id: ae
  paramset_name: d32_train42
  paramset:
    n_latent: 32
    training_seed: 42
    evaluation_seed: null
  metric_ids: [mmd]
  metric_values: [0.18]
```

#### Data and splits

- Use CELLxGENE Census `2025-01-30` (`core_250130.h5ad`).
- Follow the [LuCA split and row-order instructions](FIX.md#splits-and-row-order).

#### Training

- Use the supplementary repo at commit `7e8ac29`.
- Select hyperparameters by model, split and latent size from
  `inputs/luca/optimal_settings.md`. Apply the [training fixes](FIX.md#end-to-end),
  including the LuCA-specific minibatch order, mlAE library head and minimum epochs.

### 1.2 PBMC

Both PBMC settings use the same
[2024 data](FIX.md#release-and-annotations) and [predefined splits](FIX.md#pbmc-split-checks).

### 1.3 Tahoe

Deferred. Wait for user approval and Tahoe-specific instructions.

## 2. Foundation-model reconstruction

Confirm encoders, splits and small-test settings during intake.

The run plan and settings in section 2.2 apply only to **PBMC-10M**.
Use **MLP decoders only** for now.

### 2.1 LuCA

Deferred.

### 2.2 PBMC

Run each stage on **all three splits** using **distributional metrics**.

Prepare the splits in parallel. Before benchmarking each split, fit and verify
its **50-component reference PCA** on all cells (train, validation and test).
Reuse it across encoders and MLP architectures for MMD and energy distance only.

| Stage | Data and training settings | Encoder and MLP (hidden layers × units per layer) |
|---|---|---|
| 1. Smoke test | Small subset, controls and agreed test overrides | scConcept (`d=512`), `2 × 4096` |
| 2. First full run | Full dataset and benchmark settings | scConcept (`d=512`), `2 × 4096` |
| 3. Complete the sweep | Full dataset and benchmark settings | 7 encoders, `{1, 2, 3, 4} × {1024, 2048, 4096}`. Reuse stage 2. |

Per training seed, run **3 smoke tests** and **252 full-data fits**
(7 encoders × 12 architectures × 3 splits). Stage 2 covers 3 full-data fits
and stage 3 adds the remaining 249.

Add **biological metrics** only after all runs and validation checks pass.

#### Results

- Use `pbmc_split01` through `pbmc_split03`.
- Use `mlp_<layers>x<width>` for the MLP configuration.
- Apply `evaluation_seed` only to [test sampling](FIX.md#pbmc-evaluation-sampling).

Example `score_uns.yaml` record

```yaml
- dataset_id: pbmc_split01
  normalization_id: log_cp10k
  method_id: scgpt
  paramset_name: mlp_2x1024_train42_eval1
  paramset:
    n_layers: 2
    n_hidden: 1024
    training_seed: 42
    evaluation_seed: 1
  metric_ids: [mmd]
  metric_values: [0.23]
```

#### Data and splits

- Use the [2024 PBMC-10M release and annotations](FIX.md#release-and-annotations).
- Verify the [predefined PBMC splits](FIX.md#pbmc-split-checks) before training.

#### Training

- Compute embeddings once per [frozen encoder](FIX.md#frozen-encoders) and reuse them across splits.
- For each encoder and split, select the [MLP architecture and checkpoint](FIX.md#mlp-architecture-search) by validation MSE.

### 2.3 Tahoe

Deferred. Wait for user approval and Tahoe-specific instructions.

## Shared instructions

Keep each dataset release pinned when updating ReconEval. Resolve paths from
the project root.

During intake, ask the user which normalization to use for each dataset’s
reconstruction target (`normalization_id`). Recommend the normalization used
by the original benchmark and explain why. Follow each encoder’s required
input preprocessing independently.

Read CLAUDE.md and the current skills under .claude/skills/.
Use op-port-workflow to coordinate the relevant skills.
During intake, ask the user whether any files are missing from `inputs/`.
Report any conflicts with upstream code before proceeding.
Keep shared skills unchanged.

### Cluster execution

Follow op-platform-reference’s cluster guide. Use Apptainer for builds and
execution through Slurm. Use one shared Core + OP image where compatible.

**Time and resource estimates**

- Estimate runtime and peak RAM ranges from data size, code and settings.
  Exclude past logs and results. If needed, time a small sample in the background.
- Account for dependencies and parallelism when estimating total wall time.
  Count preparation and reference PCA once per split. Report GPU-hours and
  queue time separately.

**Parallel execution**

- Submit independent Slurm jobs per method × split × latent size for end-to-end
  training and per encoder × split × MLP configuration for FM decoding.
  Share each encoder’s embedding job across its dependent runs. Count that job
  once in estimates. Run independent jobs concurrently across available nodes.
- Keep timing checks short and run them in parallel, one Slurm job per run.

Request 100 GB of system RAM per GPU training job. If a job runs out of
system RAM, retry automatically with 200 GB, then 300 GB. Cap requests
at 300 GB and record peak RAM usage for each job.

### Workspace boundaries

- Keep all work and build files inside `task_porting_benchmarks/`, including
  its resolved symlink target.
- Do not search parent or sibling directories or use material from other projects.
- Use the supplied upstream sources; keep downloaded code here.
- Store notes and memory in `$OP_RUN_DIR/notes/`. Follow the user's memory
  symlink preference as described in `CLAUDE.md`.
- When I deny access, skip that action and continue unblocked work.
  Never retry through another route.
- If an external data/scratch path is essential, identify the exact
  path and dependency. Do not treat optional discovery as a blocker.

### Workflow

Inspect existing notes and code first; preserve existing work.
Keep the implementation under code/task_reconeval.
Write clean, well-structured code that is easy to read. Avoid overengineering.
Reuse code from the original repositories (main and additional) where practical and keep adaptations minimal.

Begin with phase 0: read methods and original code, record the source
commit, write notes/SPEC.md, and ask unresolved questions.
Avoid published numerical results during porting.

Build a small pipeline with one method, one metric and controls,
then expand within scope. Run unit tests, component tests and a
small workflow. Save comparisons with original metric implementations
as automated tests. Add regression tests that check split membership,
model initialization and effective hyperparameters against the files in
`inputs/`. Account for the agreed small-test overrides.

Arrange independent review, address findings and rerun affected tests.
Report unavailable review and unrun checks explicitly.

Finish with the phase-4 report. Defer full-data training, large sweeps
and comparison with published results until separately agreed.
