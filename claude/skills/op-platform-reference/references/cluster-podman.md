# Cluster builds and runs

Run SIF images with **Apptainer through Slurm**. Paths are relative to the project root.

## Before the first build

**Build with Apptainer by default.** Use rootless Podman only if the user explicitly
selects it in the prompt or `notes/DECISIONS.md`.

Reuse the user's build location. If unspecified, ask **Where should I build?**
even in automatic mode. Show absolute paths for temporary files and image layers,
such as the project's `cluster/build/<job-id>/` or site-approved scratch.

Check filesystem support, space and inodes before recommending a path.
[Rootless Podman does not support Lustre](https://docs.podman.io/en/latest/markdown/podman.1.html#note-unsupported-file-systems-in-rootless-mode).
[Apptainer advises against build temp files on Lustre](https://apptainer.org/docs/admin/main/installation.html#lustre-gpfs-panfs).

Record the builder and resolved path in `notes/DECISIONS.md`. If the setup is
unsupported, ask before changing builders or paths. Continue unblocked work.
Use external scratch only if the user explicitly selects it.

## Build Core + OP by default

**Run only Job 2 (`core-op.sif`) by default.** If the user has not already decided,
ask **Do you also want Job 1 (`core.sif`)?** Submit Job 1 in parallel with Job 2
only if the user requests it. Job 2 runs independently.

| Job 1 — Core (optional) | Job 2 — Core + OP (default) |
|---|---|
| Create a fresh sandbox from the original archive | Create a separate sandbox from the same archive |
| Keep the original environment unchanged | Install Open Problems dependencies in a separate environment |
| Build and verify `core.sif` | Build and verify `core-op.sif` |
| Remove the Job 1 sandbox | Remove the Job 2 sandbox |

## Build and run

1. **Check the setup.** Verify Viash, Nextflow, Apptainer, Podman if selected,
   partitions, GPU access and resource limits. Skip the Docker daemon check.

2. **Isolate each build.** Under the chosen path, use a per-job directory for
   build contexts, `TMPDIR`, `APPTAINER_TMPDIR` and `XDG_RUNTIME_DIR`. For Podman,
   also set `--root`, `--runroot` and `--tmpdir` there. Check paths before submitting
   jobs. Never edit scripts in active use.

3. **Generate Viash runners and Dockerfiles**, then build with the chosen tool.
   - **Apptainer** — Match the Dockerfile's base image and setup in a definition file.
   - **Podman** — Build the Dockerfile, export an OCI archive and convert it to SIF
     with a supported Apptainer archive transport.

4. **Keep outputs in the project.** Map SIFs in `cluster/images/sif/` to Nextflow
   image references, including helpers. Rebuild stale images. Unpublished `:dev`
   images cannot be pulled. Keep `APPTAINER_CACHEDIR`, `XDG_CACHE_HOME` and
   `NXF_HOME` under `cluster/cache/`. Keep data, logs and Nextflow work in the project.

5. **Use Slurm.** Set partitions, memory, time and GPUs in a Nextflow profile.
   Enable only Apptainer. Verify GPU access with `--nv` inside an allocated task,
   including GPU-based projectors.

6. **Keep the environment clean.** Use `--cleanenv` with explicit variables.
   Bind paths and their symlink targets (on ICB, often both `/lustre` and `/ictstr01`).
   Use writable per-task caches inside the project.

7. **Test before scaling.** Run component tests and a small workflow. Report unrun
   checks. Check job exits and outputs. Retain parameters, logs, traces and work files
   for resume. Isolate concurrent runs and stay within the agreed compute budget.
