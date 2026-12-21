# LuCA optimal model settings

All 90 configurations use a training budget of **400 epochs**. Each cell shows **hidden width × depth**. For example, `2048 × 3` means three hidden layers of 2048 units each. The scVI models also list the KL weight.

The model names, split labels and parameters come from the run names in `Optimal setting (1).md`.

## AE

| Latent size | split01 | split02 | split03 |
| ---: | --- | --- | --- |
| 10 | 2048 × 4 | 1024 × 4 | 1024 × 4 |
| 32 | 2048 × 4 | 1024 × 4 | 2048 × 3 |
| 128 | 2048 × 2 | 1024 × 4 | 2048 × 3 |
| 512 | 4096 × 3 | 4096 × 3 | 4096 × 3 |
| 2048 | 4096 × 1 | 4096 × 1 | 4096 × 1 |

## mlAE

| Latent size | split01 | split02 | split03 |
| ---: | --- | --- | --- |
| 10 | 2048 × 4 | 2048 × 3 | 1024 × 4 |
| 32 | 4096 × 3 | 1024 × 2 | 2048 × 2 |
| 128 | 1024 × 2 | 1024 × 1 | 1024 × 1 |
| 512 | 4096 × 2 | 2048 × 1 | 2048 × 1 |
| 2048 | 4096 × 1 | 4096 × 1 | 4096 × 2 |

## olAE

| Latent size | split01 | split02 | split03 |
| ---: | --- | --- | --- |
| 10 | 2048 × 3 | 1024 × 4 | 1024 × 4 |
| 32 | 1024 × 4 | 1024 × 4 | 2048 × 3 |
| 128 | 2048 × 2 | 1024 × 2 | 2048 × 2 |
| 512 | 4096 × 2 | 4096 × 2 | 4096 × 1 |
| 2048 | 4096 × 1 | 4096 × 1 | 4096 × 1 |

## scVI

| Latent size | split01 | split02 | split03 |
| ---: | --- | --- | --- |
| 10 | 2048 × 4, KL 0.1 | 1024 × 4, KL 1.0 | 1024 × 4, KL 1.0 |
| 32 | 1024 × 3, KL 0.1 | 1024 × 4, KL 0.1 | 1024 × 4, KL 0.1 |
| 128 | 1024 × 1, KL 1.0 | 2048 × 2, KL 1.0 | 2048 × 2, KL 1.0 |
| 512 | 2048 × 1, KL 0.1 | 2048 × 1, KL 0.1 | 2048 × 1, KL 0.1 |
| 2048 | 2048 × 1, KL 0.1 | 4096 × 1, KL 0.1 | 4096 × 1, KL 0.1 |

## nlscVI

| Latent size | split01 | split02 | split03 |
| ---: | --- | --- | --- |
| 10 | 4096 × 3, KL 1.0 | 1024 × 3, KL 0.1 | 2048 × 3, KL 1.0 |
| 32 | 4096 × 3, KL 1.0 | 4096 × 2, KL 1.0 | 4096 × 2, KL 0.1 |
| 128 | 4096 × 3, KL 0.1 | 4096 × 2, KL 1.0 | 4096 × 2, KL 1.0 |
| 512 | 4096 × 2, KL 0.1 | 4096 × 2, KL 0.1 | 4096 × 2, KL 0.1 |
| 2048 | 4096 × 1, KL 0.1 | 4096 × 1, KL 0.1 | 4096 × 1, KL 0.1 |

## mlscVI

| Latent size | split01 | split02 | split03 |
| ---: | --- | --- | --- |
| 10 | 4096 × 4, KL 1.0 | 4096 × 4, KL 1.0 | 4096 × 3, KL 0.1 |
| 32 | 4096 × 2, KL 0.1 | 1024 × 1, KL 0.1 | 1024 × 1, KL 1.0 |
| 128 | 2048 × 2, KL 0.1 | 1024 × 2, KL 0.1 | 2048 × 4, KL 0.1 |
| 512 | 2048 × 2, KL 1.0 | 2048 × 1, KL 0.1 | 2048 × 2, KL 0.1 |
| 2048 | 2048 × 1, KL 0.1 | 1024 × 1, KL 0.1 | 2048 × 1, KL 0.1 |
