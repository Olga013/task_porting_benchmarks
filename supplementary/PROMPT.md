# Port ReconEval to Open Problems v2

Code: https://github.com/theislab/ReconEval

Paper: https://www.biorxiv.org/content/10.64898/2026.06.15.731445v1

For PBMC-10M, start with [foundation-model reconstruction](#22-pbmc).
Preserve completed LuCA runs.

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

#### Data and splits

- Use CELLxGENE Census `2025-01-30` (`core_250130.h5ad`).
- Follow the [LuCA split and row-order instructions](FIX.md#splits-and-row-order).

#### Training

- Use the supplementary repo at commit `7e8ac29`.
- Select hyperparameters by model, split and latent size from
  `supplementary/luca/optimal_settings.md`. Apply the [training fixes](FIX.md#end-to-end),
  including the LuCA-specific minibatch order, mlAE library head and minimum epochs.

### 1.2 PBMC

End-to-end training remains deferred. Both PBMC settings use the same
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

Read CLAUDE.md and the current skills under claude/skills/.
Use op-port-workflow to coordinate the relevant skills.
During intake, ask the user for any additional supplementary materials.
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
- Store notes and memory locally in notes/. Skip the ~/.claude memory link.
- If the bootstrap helper requires that external link, create only
  the project-local files instead.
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
model initialization and effective hyperparameters against the
supplementary materials. Account for the agreed small-test overrides.

Arrange independent review, address findings and rerun affected tests.
Report unavailable review and unrun checks explicitly.

Finish with the phase-4 report. Defer full-data training, large sweeps
and comparison with published results until separately agreed.
