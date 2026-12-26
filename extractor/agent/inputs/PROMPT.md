# Extract published ReconEval results

Use the [paper](https://www.biorxiv.org/content/10.64898/2026.06.15.731445v1)
and the authors' [ReconEval repository](https://github.com/theislab/ReconEval).

Extract published distributional metrics for LuCA end-to-end reconstruction
and for both end-to-end and foundation-model reconstruction on PBMC-10M.
Use only MLP decoders for foundation models. Preserve split,
model, latent dimension or decoder configuration, and aggregation details where
reported. Document which settings lack numerical source data.

Rank methods and configurations for each dataset, split and metric.
Combine end-to-end and foundation-model methods in one ranking only for PBMC-10M.
Use `<dataset>_<split>` as `dataset_id`, e.g. `luca_split01` or `pbmc_split01`.
Keep `split` as a descriptive field.
Use the configuration alone for `paramset_name` (e.g. `d32`, `d32_h1024` or `mlp_2x1024`), without seed suffixes.
