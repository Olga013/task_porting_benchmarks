# ReconEval training fixes

## LuCA-specific corrections

Use these settings only for LuCA to reproduce the supplementary repository at commit `7e8ac29`. Keep the mlscVI library cap below independent of these settings.

### Data and splits

Use the [LuCA split assignments](splits/luca/) for CELLxGENE Census `2025-01-30` (`core_250130.h5ad`). Concatenate training cells in `train_combinations` order, preserving the original order within each condition. Before chunking, shuffle the training rows globally **once** with `np.random.default_rng(42).permutation(n_train)`. Leave validation and test rows unshuffled.

### Training

- Select hyperparameters by model, split and latent size from [the LuCA settings](optimal_settings.md).
- For all six neural models (AE, mlAE, olAE, scVI, nlscVI and mlscVI), keep `dataset.epoch = 0` so the data loader repeats the same seed-42 chunk and minibatch order every epoch. Keep partial batches. The trainer’s epoch counter still advances normally.
- For **mlAE** during training, validation and prediction, use the historical raw library head. Pass its output directly to the decoder without applying `exp`.

  ```python
  library_size = self.l_encoder(x)
  return self.decoder(self.encoder(x), library_size)
  ```

The runner applies the initial permutation in `run_reconeval.py`. The LuCA-only overrides for the repeated batch order and the raw mlAE head are in `luca_history.py`.

### Minimum epochs for scVI, nlscVI and mlscVI

For all three models, set `trainer.min_epochs=10` explicitly (`--min_epochs 10` in Viash). This overrides the trainer default of 30 and follows the LuCA search commands. Keep `max_epochs=400` for benchmark runs. Leave smoke-test settings unchanged.

## mlscVI initialization in `train.py`

The generic initialization could ignore `use_observed_lib_size=false`, causing mlscVI to use observed library sizes.

Keep the mlscVI branch in `initialize_model()`, which follows the authors’ `train_mlscvi.py`. It registers a placeholder `AnnData` and passes it to `ReconMLSCVI` with `use_observed_lib_size=false` and the mean and variance of log library sizes from the **training split only**. This lets mlscVI model library size. Other models keep their usual initialization.

## Cap the mlscVI log library size on all datasets

For mlscVI with `use_observed_lib_size=False`, cap the sampled log library size just before `exp` to prevent overflow.

```python
px_rate = torch.exp(torch.clamp(library, max=10)) * px_scale
```

Use a task-local `clamp_mlscvi_library` helper for training and validation in `train.py` and prediction in `run_reconeval.py`. Call it outside the LuCA-specific block.
