# experiments

Definitions and analysis of the study: recognition variants (K, S) combined with defence layers (none, P, P + W), the attacks run against them, and the metrics (FMR, FNMR and EER on LFW pairs; FNIR and FPIR of the 1:N door reader; APCER, BPCER and IAPAR for attacks; latency). Every result file names the commit, the checksums of models and data, the library versions and the seed, so every reported number can be traced and repeated. MLflow takes over the tracking when the study compares trained model versions.

Only definitions, analysis code and aggregated results belong here. Datasets, recordings and face images never do.

| | |
|---|---|
| Technology | Python 3.12, NumPy; later MLflow |
| Status | Two experiments done; attack experiments planned |

| Experiment | Question | Result |
|---|---|---|
| [LFW baseline](lfw-baseline.md) | How well do K and S tell people apart without attacks? | EER 34.7% for K, 1.2% for S |
| [YuNet threshold](yunet-threshold.md) | Which score threshold should the detector of S use? | 0.8 instead of 0.9: no LFW image without a face, EER of S 0.80% with missing faces as rejections (2.87% at 0.9) |

The package `face_experiments` (`src/`) is a member of the uv workspace and imports [`face-analysis`](../libs/face-analysis/README.md), so it measures the code that the system runs. Commands: [AGENTS.md](AGENTS.md). Tests use synthetic data only; CI never downloads a dataset.
