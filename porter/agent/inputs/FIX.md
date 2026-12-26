# ReconEval data and training fixes

See [PROMPT.md](PROMPT.md) for the run plan.

## Models

### End-to-end

#### LuCA training settings

These settings reproduce the supplementary repository at commit `7e8ac29`.
Apply them only to [LuCA](#luca).

- Select hyperparameters by model, split and latent size from the
  [LuCA settings](luca/optimal_settings.md).
- For AE, mlAE, olAE, scVI, nlscVI and mlscVI, keep `dataset.epoch = 0` so
  the loader repeats the same chunk and minibatch order every epoch for a given training seed.
  Keep partial batches. The trainer’s epoch counter still advances normally.
- For scVI, nlscVI and mlscVI, set `trainer.min_epochs=10` explicitly
  (`--min_epochs 10` in Viash) to override the default of 30. Keep
  `max_epochs=400` for benchmark runs. Leave smoke-test settings unchanged.
- For **mlAE**, pass the raw library head output directly to the decoder
  during training, validation and prediction. Do not apply `exp`.

  ```python
  library_size = self.l_encoder(x)
  return self.decoder(self.encoder(x), library_size)
  ```

`luca_history.py` implements the repeated batch order and raw mlAE head.
The initial [training row permutation](#splits-and-row-order) runs in `run_reconeval.py`.

#### mlscVI on all datasets

**Initialization.** In `train.py`, keep the mlscVI branch in
`initialize_model()` that follows the authors’ `train_mlscvi.py`. The generic
initializer can ignore `use_observed_lib_size=false`. Register a placeholder
`AnnData` and pass it to `ReconMLSCVI` with `use_observed_lib_size=false`
and the mean and variance of log library sizes from the **training split only**.
Other models keep their usual initialization.

**Library-size cap.** When `use_observed_lib_size=False`, cap the sampled
log library size just before `exp` to prevent overflow.

```python
px_rate = torch.exp(torch.clamp(library, max=10)) * px_scale
```

Call the task-local `clamp_mlscvi_library` helper outside the LuCA-specific
block for training and validation in `train.py` and prediction in
`run_reconeval.py`.

### FM

#### Frozen encoders

For [PBMC foundation-model reconstruction](PROMPT.md#22-pbmc),
use the [upstream MLP workflow](https://github.com/theislab/ReconEval/blob/53fb6cd531388c87423f335d98ea47b4e1d2203f/docs/custom_datasets/foundation_model/train.rst).
The paper covers SE (STATE), scGPT, scConcept and SCimilarity. ReconEval
`53fb6cd5` also supports Geneformer, UCE and scFoundation. Include all seven.

| Frozen encoder | Embedding width | Gene identifiers |
|---|---:|---|
| SE (STATE) | 2,058 | Gene symbols |
| scGPT | 512 | Gene symbols |
| scConcept | 512 | Ensembl IDs |
| SCimilarity (`scimilarity`) | 128 | Gene symbols |
| Geneformer | 1,152 | Ensembl IDs |
| UCE | 1,280 | Gene symbols |
| scFoundation | 3,072 | Gene symbols |

Use the [PBMC inputs and expression targets](#pbmc-expression-targets).
Override example paths and validation-only defaults in
`experiments/02_foundation_model/configs/`. Cover all required conditions
and record checkpoint, preprocessing, gene identifiers and barcode order.
Compute embeddings once per frozen encoder. Verify one finite embedding
of the expected width per cell before reusing them across splits.
Stream large groups in chunks. Use separate encoder environments as needed.

#### MLP architecture search

Use `decoderonly_hvg_tsfm.py` with `decoder=MLP`. Apply the PBMC
[depth and width grid](https://github.com/theislab/ReconEval/blob/53fb6cd531388c87423f335d98ea47b4e1d2203f/runtime/02_foundation_model/codes/estimate_flops.py#L82-L86)
to all seven encoders. Keep LuCA hyperparameters separate. For each encoder
and split, reuse the frozen embeddings and train a fresh MLP on the training
cells for each of the **12 depth × width combinations** below.

| Parameter | Values |
|---|---|
| Hidden layers (`decoder.model_args.n_layers`) | 1, 2, 3, 4 |
| Units per hidden layer (`decoder.model_args.n_hidden`) | 1,024, 2,048, 4,096 |

Use the encoder’s native embedding width as input. Each hidden layer has
the same width, batch normalization and ReLU. The linear output predicts
the same cell’s 5,412 log-normalized HVGs. Keep the remaining training
settings fixed across candidates.

The full grid gives **7 encoders × 3 splits × 12 architectures = 252 fits**
per training seed. Record each candidate’s depth, width, checkpoint and
validation MSE. For each encoder and split, select the checkpoint with the
lowest validation MSE across all architectures. Evaluate only the 21 selected
models on the test conditions. Evaluation repeats reuse these checkpoints.

#### FM scoring

The pinned `decode_statistical.yaml` points to a missing
evaluator module and uses LuCA fields. Use the port’s distributional
metrics or `sc_reconstruction.metrics.distributional.ProjectionMetricsBatchEvaluator`
in `decode` mode with PBMC keys, the matching embedding store and HVG
targets. Compute MSE and R² in gene space. Fit a shared 50-component
reference PCA on all ground-truth cells for energy distance and the
additional upstream MMD-RBF metric (`gamma=0.5`). Retain per-condition
scores and follow the [PBMC sampling and aggregation rules](#pbmc-evaluation-sampling).

## Datasets

Use the predefined assignments in `inputs/<dataset>/splits/`. Keep
settings and annotations alongside the `splits/` directory. Preserve split
membership and list order across methods, training seeds and evaluation repeats.

### LuCA

#### Splits and row order

For CELLxGENE Census `2025-01-30` (`core_250130.h5ad`), use the files in
`inputs/luca/splits/`.

| Assignment file | Held-out unit |
|---|---|
| [luca_split01.json](luca/splits/luca_split01.json) | Cell type |
| [luca_split02.json](luca/splits/luca_split02.json) | Dataset |
| [luca_split03.json](luca/splits/luca_split03.json) | Cell type × dataset × tissue origin |

Concatenate training cells in `train_combinations` order, preserving the
original order within each condition. Before chunking, shuffle the training
rows globally **once** with `np.random.default_rng(42).permutation(n_train)`.
Leave validation and test rows unshuffled.

#### LuCA evaluation sampling

For full end-to-end runs, evaluate **all test conditions** and exclude
training conditions from test scores (`test_fraction=1.0`, `train_fraction=0`).
This covers 130, 156 and 155 conditions in `split01`, `split02` and `split03`,
respectively. Average conditions equally.

### PBMC

#### Release and annotations

- Use the [original 2024 release](https://parse-wget.s3.us-west-2.amazonaws.com/10m/Parse_10M_PBMC_cytokines.h5ad)
  at `data/pbmc_10m/2024/Parse_10M_PBMC_cytokines.h5ad`. Reuse a verified
  copy if available. Otherwise download it to this path.
  The verified object was last modified on **2024-10-29** and is
  **227,497,986,816 bytes**, with **9,697,974 cells × 40,352 genes**.
  The `20260203` release renames cytokine conditions and is incompatible.
- Preserve the 2024 condition names, including `C3a`, `IL-18` and `TGF-beta1`,
  when reproducing the upstream PBMC preprocessing and splits.
- Use the supplied annotations in
  `inputs/pbmc_10m/new_cell_type_annotations.csv` separately from the H5AD.
  Join its first column (read as `Unnamed: 0` by pandas) to the AnnData cell
  barcodes (`obs_names`). Verify unique barcodes and complete cell coverage.
  Do not assign annotations by row position.
- Read **`cell_type_new_coarse`** from the CSV
  and store it as **`adata.obs["cell_type_new"]`**. This uses **17 cell types**.
  The CSV's own `cell_type_new` column contains **20 refined types** and is
  a different level of annotation. The original H5AD does not contain these
  supplementary refined or coarse labels.

#### PBMC expression targets

Keep all 40,352 genes available for encoder-specific preprocessing. Supply
raw counts to Geneformer and UCE. Keep barcodes and gene order aligned
with the normalized data.

For reconstruction targets, normalize each cell to 10,000 counts across all
genes, apply `log1p` and select highly variable genes (HVGs) with Scanpy
using `min_mean=0.0125`, `max_mean=3`, `min_disp=0.25` on the full dataset.
Verify all 5,412 targets by gene ID and order across encoders, splits and metrics.

#### PBMC split checks

For both PBMC reconstruction settings, use the [2024 data and coarse annotations](#release-and-annotations)
with the saved assignments in `inputs/pbmc_10m/splits/`. A condition
is an observed **coarse cell type × donor × cytokine** combination. Across
17 cell types, 12 donors and 90 cytokines plus the PBS control, there are
**17,030 observed conditions**.

The paper’s 70/15/15 target applies to the held-out units in Table 1.
Read all counts below as **train / validation / test**. Check the full
dataset before subsampling. Each split must cover all 9,697,974 cells.

| Assignment file | Held-out unit | Units | Conditions | Cells |
|---|---|---:|---:|---:|
| [pbmc_split01.json](pbmc_10m/splits/pbmc_split01.json) | Cell type | 11 / 3 / 3 | 10,801 / 3,028 / 3,201 | 6,599,788 / 1,593,653 / 1,504,533 |
| [pbmc_split02.json](pbmc_10m/splits/pbmc_split02.json) | Donor | 8 / 2 / 2 | 11,311 / 2,862 / 2,857 | 6,806,908 / 1,346,132 / 1,544,934 |
| [pbmc_split03.json](pbmc_10m/splits/pbmc_split03.json) | Condition | 11,920 / 2,555 / 2,555 | 11,920 / 2,555 / 2,555 | 6,734,457 / 1,415,009 / 1,548,508 |

Each JSON file preserves the authors’ `split_metadata.zarr` attributes.
Read `train_combinations`, `val_combinations` and `test_combinations` in
their saved order. If a reader requires Zarr, copy the attributes unchanged.

Build each condition key from the barcode-matched annotation and the original
2024 H5AD fields, following `experiments/preprocessing/preprocess_pbmc.py`.

```python
import re

def condition_key(cell_type_new, donor, cytokine):
    fields = (cell_type_new, donor, cytokine)
    return "-".join(re.sub(r"[^\w]", "_", str(x)).strip("_") for x in fields)
```

Check that each observed condition occurs exactly once across the three lists
within a split. Require disjoint cell types in `split01`, disjoint donors in
`split02` and disjoint triples in `split03`.

**Do not regenerate the lists from seeds.** Upstream enumerates directories
with `os.listdir`. In the audit, sorting first changed only list order for
`split01` and `split02`. For `split03` it reassigned 7,961 conditions
(4,569,690 cells) to different partitions.
Preserve cell order within conditions and apply any training permutation
identically to barcodes, embeddings and expression. Leave validation and
test rows in their saved order.

#### PBMC evaluation sampling

For both end-to-end and FM reconstruction, keep the predefined splits fixed.
The paper specifies **5% subsampling with five independent evaluation seeds**.
It leaves the sampling unit implicit. Following `eval_distributional.py` and
`eval_decoder_statistical.py`, sample whole test conditions without replacement
within each repeat.

Set `test_fraction=0.05` and `train_fraction=0` to override the upstream defaults
of 100% test and 10% train. Record the sampling unit, condition IDs and seed.
For now, use one evaluation seed per run and document this deviation from the paper.
Use the same sample across methods within each split. Average scores equally over conditions.
