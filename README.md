# Port benchmarks to Open Problems v2

## Quick start

1. Edit the [porter prompt](porter/agent/inputs/PROMPT.md) or [extractor prompt](extractor/agent/inputs/PROMPT.md).
2. From the repository root, run the commands for your chosen agent.
3. When Claude Code opens, enter `Read inputs/PROMPT.md and start the task.`

### Task inputs

You can add extra instructions, links, or files to the agent’s `inputs/` folder. Mention each file in `PROMPT.md` and explain how to use it.

- [`porter/agent/inputs/`](porter/agent/inputs/) — dataset descriptions, split files, and method settings. Keep published results out of this folder.
- [`extractor/agent/inputs/`](extractor/agent/inputs/) — the paper, published tables, and supplementary results.

### Porter

Implement the benchmark in Open Problems v2.

```bash
cd porter
./run.sh -r run_001
```

### Extractor

Extract published results from the paper.

```bash
cd extractor
./run.sh -r run_001
```

## Run options

- `-r run_001` selects the agent’s `workspace/run_001/` directory. Use a new run ID for a fresh workspace.
- `-b reconeval` sets the benchmark label (default `reconeval`). Changing the label keeps the same workspace.

## Evaluation

Follow the [evaluation suite quick start](eval_suite/README.md#quickstart) to grade a port.
