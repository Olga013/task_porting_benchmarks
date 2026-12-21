# Port ReconEval to Open Problems v2

Code: https://github.com/theislab/ReconEval

Paper: https://www.biorxiv.org/content/10.64898/2026.06.15.731445v1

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
- Use the exact assignments in `supplementary/splits/luca/`. Hold out cell
  types for `split01`, datasets for `split02` and combinations for `split03`.
- Follow the [LuCA-specific corrections in FIX.md](FIX.md#luca-specific-corrections)
  for training row order and shuffling.

#### Training

- Use the supplementary repo at commit `7e8ac29`.
- Select hyperparameters by model, split and latent size from
  `supplementary/optimal_settings.md`. Apply the [training fixes](FIX.md),
  including the LuCA-specific minibatch order, mlAE library head and minimum epochs.

### 1.2 PBMC

Deferred. Wait for user approval and PBMC-specific instructions.

### 1.3 Tahoe

Deferred. Wait for user approval and Tahoe-specific instructions.

## Shared instructions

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

- Submit each run (method × split × latent size) as a separate Slurm job.
  Run independent jobs concurrently across available nodes, even within a split.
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
