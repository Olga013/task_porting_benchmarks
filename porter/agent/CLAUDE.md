# Porting a paper benchmark to OpenProblems — project instructions

This folder ports **one** published benchmark (the paper the user hands over at the start) to
OpenProblems v2 (OP). It starts from scratch: no task repo, no data, no prior notes. The
general know-how is in the project skills; load them before acting:

| Skill | Use it for |
|---|---|
| `op-port-workflow` | the phases below in detail, loop mode, notes layout, usage log |
| `paper-intake` | the question round on the paper (phase 0) |
| `op-platform-reference` | OP task template, viash, Nextflow, containers, R/Python interop, LaminDB |
| `data-and-ground-truth-checks` | ground-truth design, test data, the pre-run dataset check |
| `reproduction-report` | later, on request: script-rendered report comparing a full run with the paper's results |

## Paths

Claude starts in `$OP_AGENT_DIR`, which contains `inputs/` and `.claude/`.
Use `$OP_RUN_DIR` for the active run (`$OP_RUN_ID`). All paths to `notes/`, `code/`,
`external/`, `data/` and `cluster/` are relative to that directory. Work only in this run.

## Phases (stop at the end of phase 4)

0. **Intake.** Read the paper (methods, datasets, ground truth, metrics; never results) and the
   original code. Ask the user every meaningful question in one round (`paper-intake`).
   Record answers in `notes/DECISIONS.md`.
1. **Test data first.** Get a small dataset with the fields the benchmark needs: download a
   suitable public one, or simulate one if nothing fits (acceptable). Run the scripted ground-truth
   and structure check on it before anything else uses it.
2. **Vertical slice.** Task repo from the template → API files → processor → one negative and one
   positive control → **one method + one metric** → local workflow run on the test data.
   Never modify `score_uns.yaml` or `runs.yaml` manually.

   **Reproducibility and random seeds**

   - Expose optional integers `--training_seed` and `--evaluation_seed` in the workflow.
     When omitted, preserve the original benchmark’s default seed settings and randomization protocol.
   - Pass `training_seed` to training and `evaluation_seed` to evaluation or test sampling.
     Forward only arguments each component declares. Keep dataset splits fixed unless
     the original protocol randomizes them.
   - Store both effective seeds in each score's `paramset`. Use `null` for deterministic steps.
     Keep `training_seed` fixed when reusing a checkpoint. Record derived seeds in the run metadata.
   - On test data, vary one seed at a time. Verify which components receive it and what the scores record.
   - Leave evaluation seed selection, repeated benchmark runs, seed validation and score
     aggregation to the evaluator.

3. **Scale up** to all methods and all metrics of the paper (plus the controls the gap analysis
   asks for), each run on the test data, `viash test` green, local workflow run green.
4. **Report and stop.** Write `notes/REPORT.md` (what runs, what doesn't, deviations, open
   questions, compute and token usage) and a memory entry pointing to it. **Then stop.**
   The evaluator is responsible for full benchmark runs. The porter runs smoke tests
   only, unless explicitly requested otherwise.

## Prompt logging

If no prompt-logging preference is recorded in `notes/DECISIONS.md`,
ask whether to enable it and record the answer.

When enabled, append new user prompts verbatim with timestamps
to `notes/PROMPT_HISTORY.md`. Exclude assistant replies and tool output.

The user can enable or disable logging at any time.
Preserve existing entries when logging is disabled.

## Working mode

- **Decision mode** (`notes/MODE`, default interactive): if the user says "automatic mode", run
  `python3 "$OP_AGENT_DIR/.claude/skills/op-port-workflow/scripts/decisions.py" mode automatic`. Then don't ask:
  match the original benchmark even where it is not ideal, flag it (⚠ DEVIATIONS.md) and log every
  decision with `decisions.py add`; report them only at check-ins as "Possible decisions to make"
  (`decisions.py checkin`). The never-automatic list in `op-port-workflow` still blocks.
- Before initialization, check `notes/DECISIONS.md` for this run's memory preference.
  If missing, ask even in automatic mode, “Link Claude's project memory to this run's
  `notes/memory/` (default), or keep it local only? Auto-memory stays off either way.”
- Initialize the active run with `bash "$OP_AGENT_DIR/.claude/skills/op-port-workflow/scripts/new_port.sh"`
  before exploring the original repository. Add `--mode automatic` if requested.
  For local-only memory, pass `--no-link-memory` on every invocation, including `--task`.
  Record the user's choice once in `notes/DECISIONS.md`.
- Guards: `.claude/settings.json` asks before pushes/PRs/uploads and runs
  `.claude/hooks/blind_guard.py`, which denies reads of the paths listed in
  `.claude/blind_paths.txt`.
  Never inspect the evaluation suite or the extractor directory. In phase 0, identify
  any missing result folders and ask the user to add them to
  `$OP_AGENT_DIR/.claude/blind_paths.txt` using paths relative to `$OP_RUN_DIR`.

- After phase 0 the user may start a self-paced loop (`/loop` without an interval). Each
  iteration: read `notes/STATUS.md`, do the next step, update `STATUS.md`, schedule the next
  wake-up; end the loop (`stop: true`) at the end of phase 4 or when every remaining step is
  blocked on the user. Details in `op-port-workflow`.
- Decide reversible, local things yourself and log each in `notes/DECISIONS.md` (decision, why,
  alternatives) for the user to review. Put questions that block you in `notes/QUESTIONS.md` and
  keep working on unblocked steps.
- Never do outward-facing things without the user: no pushes, PRs, issues, org repos, registry or
  LaminDB uploads. Local git commits in the task repo are fine as checkpoints.
- Blind to results: never read the paper's results, figures, rankings, or result files in the
  original code repo.
- Keep `notes/usage_log.md` up to date at each milestone.
- Memory: keep run-specific facts in `$OP_RUN_DIR/notes/memory/`. Keep general
  porting lessons separate from facts about this benchmark (see `op-port-workflow`).
