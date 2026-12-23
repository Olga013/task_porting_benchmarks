# Running locally with Docker

Build and run images with a working Docker daemon. Use the skill helpers linked below;
run task commands from the task repository.

1. **Check the setup.** Run [check_machine.sh](../scripts/check_machine.sh) with the task
   path; add `--gpu` when needed. Check Docker access and resources, the pinned Viash and
   Nextflow versions, Java, Git and the task's `common/` submodule. Report failures.
   For an ARM host targeting AMD64, set `DOCKER_DEFAULT_PLATFORM=linux/amd64` in the shell.

2. **Build the images.** Run [build_components.sh](../scripts/build_components.sh) with
   the task path. It runs `viash ns build --parallel --setup cachedbuild` and catches Docker
   errors that Viash may hide behind exit code 0. Check the build log before proceeding.

3. **Configure GPUs.** GPU components need the `gpu` label and executable runner
   `docker_run_args: ["--gpus all"]`. Pass [labels_local_gpu.config](../templates/labels_local_gpu.config)
   with Nextflow's `-c` option for local GPU workflows. Verify GPU access inside the image.

4. **Test components.** Run `viash test <config>` for each component, or
   `viash ns test --parallel` within available resources. Use the task's test fixtures.

5. **Run a small workflow.** Use `scripts/run_benchmark/run_test_local.sh` from the task
   repository and check control scores. Build the workflow's `:dev` images first:
   component-test images may have different tags, causing Nextflow to attempt a registry pull.
   Keep local resource overrides in a separate `-c` configuration, outside component code.

6. **Rebuild after dependency changes.** Changing `setup` does not replace an existing image.
   Rebuild through the helper or `viash run <config> -- ---setup cachedbuild`, then rerun the
   affected tests. That setup command builds the image; it does not execute the component.
