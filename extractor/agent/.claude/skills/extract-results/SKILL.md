---
name: extract-results
description: Extract traceable published benchmark results from source tables and supplementary files.
---

# Extract published results

1. Identify the paper version, source files, experiments, splits, methods, metrics
   and aggregation rules. Record the source version and any filters.
2. Use the authors' machine-readable source data or published tables. Save the
   extraction scripts under `$OP_RUN_DIR/scripts/`. Never guess values from a plot.
3. Write `$OP_RUN_DIR/output/reported_results.json` with a `rankings` array. Each
   group specifies `dataset_id`, `split`, `metric_id`, `maximize` and `entries`.
   Each entry includes `method_id`, `value`, optional published `sd` and
   `provenance`. Include the source `file_path` and exact `target_text` for the
   value, plus a page number or table locator where applicable. Keep source
   paths relative to the output bundle and preserve distinct configurations.
4. Check every entry against its source and check for duplicate keys. Record
   omissions, unresolved discrepancies and figure-only results in
   `$OP_RUN_DIR/output/limitations.md`. Stop after delivering the extraction.
