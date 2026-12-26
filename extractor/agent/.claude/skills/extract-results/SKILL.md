---
name: extract-results
description: Extract traceable published benchmark results from source tables and supplementary files.
---

# Extract published results

Read `$OP_AGENT_DIR/inputs/PROMPT.md`. Use published sources and the active run only.

1. Identify the paper version, source files, experiments, splits, methods, metrics
   and aggregation rules. Record the source version and any filters.
2. Use the authors' machine-readable source data or published tables. Never guess
   values from a plot. Trace plotting, aggregation and evaluation functions to
   original files and URLs. Search beyond the supplied links, including repositories,
   Hugging Face, archives, leaderboards, experiment logs, notebooks and reports.
3. Check dataset, split, hyperparameters, metric direction and implementation,
   seed count and scaling against the publication. Save originals in
   `$OP_RUN_DIR/output/sources/`. Record URLs, revisions and functions in the run notes.
4. Set `origin` to `reported` for published numbers or `derived` for the authors'
   aggregation of published data. Document and verify derived calculations.
   Keep `recomputed` scores from new runs outside the reference results.

## Extract

Check CSV or TSV conversions against the originals. In `$OP_RUN_DIR/extract.py`,
use [extract_lib.py](scripts/extract_lib.py) to record source hashes and cells.
Count rows from 1 before filtering.

```python
import extract_lib as E

rankings = {}
source = "sources/scores.csv"
for i, row in enumerate(E.read_table(source), 1):
    E.add_result(rankings, source, i, "rmse", dataset_id="luca_split01", split="split01",
                 metric_id="rmse", maximize=False, method_id=row["method"], origin="reported")
E.write_results(rankings)
```

## Output format

Pass `paramset_name` for distinct configurations. Include `n_seeds` and the SD
column (e.g. `sd_column="sd"`) when published. For `method,rmse\npca,0.2\n`,
the script writes the following to `output/reported_results.json`.

```json
{
  "schema_version": "op_port.reported_results.v1",
  "rankings": [{
    "dataset_id": "luca_split01", "split": "split01", "metric_id": "rmse", "maximize": false,
    "entries": [{
      "method_id": "pca", "value": 0.2, "origin": "reported",
      "provenance": {
        "file_path": "sources/scores.csv",
        "sha256": "ef6510cc9e49634e174ac2544e1c12864b20decf82e39041302d225c2426fbb6",
        "target_text": "0.2",
        "table_locator": {"row_index": 1, "column_name": "rmse"}
      }
    }]
  }]
}
```

## Validation

```bash
scripts="$OP_AGENT_DIR/.claude/skills/extract-results/scripts"
PYTHONPATH="$scripts" python3 -B "$OP_RUN_DIR/extract.py"
python3 -B "$scripts/validate_results.py"
```

Fix errors in the script and rerun. Check coverage against the request. Record
omissions, unresolved discrepancies and figure-only results in
`$OP_RUN_DIR/output/limitations.md`. Report the output path, command, verified count
and remaining gaps. Stop after delivering the extraction.
