# Evaluation TODO

Use the existing `eval_result.json` and `eval_summary.md` for these results.

## Proposed fixes

- [ ] **Require publication parity for scientific fidelity.**
  Require a completed comparison with at least one matched experiment. A parity score of `0.0` is valid.
  If `reported_results.json` is missing or no comparison is possible, set `scientific_fidelity`,
  `unweighted_quality_mean` and `valid_unweighted_quality_mean` to `null` and `valid_port_pass` to `false`.
  Preserve OP correctness, integrity checks and independent diagnostics. Explain the missing score in `eval_summary.md`.

- [ ] **Nextflow trace verification.** Verify scores against their
  corresponding workflow trace before merging results. Prevent completed
  processes from validating scores from different datasets, splits or
  parameter sets.

- [ ] **Minimum execution requirements.** Set `completed` to `false` if any dataset
  falls below its configured `expected_min_methods` or `expected_min_metrics`.
  Count distinct method and metric IDs. Decide whether controls count as methods.
  Test that one method and one metric fail when five methods and three metrics are required.

- [ ] **Train and test inputs collide.** Stage workflow inputs in separate
  directories by parameter. Test that `train/data.h5ad` and `test/data.h5ad`
  reach Nextflow as distinct files with the correct contents for `input_train` and `input_test`.

- [ ] **Top-1 agreement.** Use `maximize` to identify the published winner before
  filtering out missing reproductions. If the sole published winner is missing,
  Top-1 agreement should be `0.0` instead of `1.0`.

- [ ] **Single-method parity.** Exclude ranking from full parity when no published
  comparison group has at least two methods. A perfect single-method reproduction
  should score `1.0` instead of `0.6667`. Keep ranking when multiple methods were
  published but only one was reproduced.

- [ ] **Missing numerical scores.** Count an experiment as covered only when its
  reproduced score is finite. Two `null` scores for two expected numerical results
  should give 0% coverage instead of 100%.

- [ ] **Blindness audit.** Add `metadata` to the event types skipped in
  `op_eval/telemetry/parsers.py`. A metadata-only transcript should return
  `status: skipped` and `events_scanned: 0`. Keep the existing counter and `name` handling.

## First

- [ ] **Exact experiment coverage.** Test that 3 of 6 expected results give 50% coverage, even when every method and split appears.
- [ ] **Aggregate parity.** Apply the paper’s aggregation rules. Report the mean absolute difference across splits and the split with the largest difference. Test that swapping scores between splits changes split-level parity even when the average stays the same.

## Later

Start with diagnostics and decide separately whether they should affect the final score.

- [ ] **Reproducibility across seeds.**
  - [ ] Flag duplicate seed pairs and missing evaluation seeds where required. Accept `evaluation_seed: null` for deterministic evaluation.
  - [ ] Compare training and evaluation variability with published values when available.
  - [ ] Test that five evaluation seeds for one checkpoint count as one training run.
- [ ] **Seed variance and ranking flips.** Report raw Kendall’s τ with an uncertainty interval and track seed stability separately.
  - Use evaluator-controlled seeds and an independent reference implementation to estimate noise in pairwise score differences. Match the paper’s source of randomness and number of repeats. Freeze thresholds across ports.
  - Skip pairs whose published score gap falls within the noise threshold. For the remaining pairs, count how often the port preserves or reverses the published order.
  - Report noise-adjusted pairwise concordance, flip count, skipped count and pair coverage (retained pairs / all pairs). Keep raw concordance as the primary score until independent calibration is available.

  ```python
  def tau_ignoring_noise(paper, port, seed_runs, paper_runs=1, sigmas=2):
      same = flipped = skipped = 0

      for i, j in combinations(range(len(paper)), 2):
          gap = paper[i] - paper[j]
          diff = seed_runs[:, i] - seed_runs[:, j]
          sigma = np.std(diff, ddof=1) / np.sqrt(paper_runs)

          if abs(gap) <= sigmas * sigma:
              skipped += 1
          elif gap * (port[i] - port[j]) > 0:
              same += 1
          else:
              flipped += 1

      total = same + flipped
      return (same - flipped) / total if total else None, flipped, skipped
  ```

- [ ] **Experimental configuration fidelity.** Verify dataset versions, split membership, preprocessing, normalization, architecture, hyperparameters, model selection and metric implementations. For ReconEval, check that validation MSE determines the MLP architecture and checkpoint for each encoder and split.
