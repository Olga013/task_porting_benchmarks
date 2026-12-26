# Port benchmarks to Open Problems v2

## Quick start

Porting and extraction use two independent Claude Code agents. Evaluation runs without an agent.

Start each step from the repository root.

### 1. Port

Implement the benchmark in Open Problems v2.

**Task inputs**

- [PROMPT.md](porter/agent/inputs/PROMPT.md) — update task-specific instructions.
- [inputs/](porter/agent/inputs/) — add dataset descriptions, split files, method settings and additional instructions. Reference them in `PROMPT.md`.

Keep published results out of the porter's inputs.

**Run the agent**

```bash
cd porter
./run.sh -b reconeval -r run_001
```

When Claude Code opens, enter the following prompt.

```text
Read inputs/PROMPT.md and start the task.
```

**Blindness configuration**

`porter/agent/.claude/blind_paths.txt` is automatically created during initialization. The agent identifies additional restricted paths and asks you to update the file. Paths are relative to the active run directory.

**Outputs**

```text
porter/workspace/run_001/
├── code/task_reconeval/
├── external/
├── data/
├── cluster/
└── notes/
    └── REPORT.md
```

### 2. Extract

Extract published benchmark results and their provenance.

**Task inputs**

- [PROMPT.md](extractor/agent/inputs/PROMPT.md) — specify which experiments, methods and metrics to extract.
- [inputs/](extractor/agent/inputs/) — add papers, supplementary materials, source files and relevant links.
- `inputs/FEEDBACK.md` — optionally provide feedback for a correction round.

**Run the agent**

```bash
cd extractor
./run.sh -b reconeval -r run_001
```

When Claude Code opens, enter the following prompt.

```text
Read inputs/PROMPT.md and start the task.
```

**Outputs**

```text
extractor/workspace/run_001/
├── extract.py
└── output/
    ├── reported_results.json
    ├── limitations.md
    └── sources/
```

### 3. Evaluate

Prepare the benchmark-specific [evaluation pack](eval_suite/tasks/template/eval_pack.example.yaml).

Follow the [evaluation suite quick start](eval_suite/README.md#quickstart) to grade a port.

**Outputs**

```text
eval_suite/reports/run_001/
├── smoke/<timestamp>/
└── full/<timestamp>/
```

Each timestamped folder contains `eval_result.json`, `eval_summary.md` and `discrepancies.json`.

## Run options

- `-r run_001` selects the agent’s workspace. Use a new run ID for a fresh workspace.
- `-b reconeval` sets the benchmark label (default `reconeval`). Changing the label keeps the same workspace.
