# experiments

Definitions and analysis of the study: recognition variants (K, S) combined with defence layers (none, P, P + W), the attacks run against them, and the metrics (FMR, FNMR and EER on LFW pairs; FNIR and FPIR of the 1:N door reader; APCER, BPCER and IAPAR for attacks; latency). Every result file names the commit, the checksums of models and data, the library versions and the seed, so every reported number can be traced and repeated. MLflow takes over the tracking when the study compares trained model versions.

Only definitions, analysis code and aggregated results belong here. Datasets, recordings and face images never do.

| | |
|---|---|
| Technology | Python 3.12, NumPy; later MLflow |
| Status | First experiment done; attack experiments planned |

| Experiment | Question | Result |
|---|---|---|
| [LFW baseline](lfw-baseline.md) | How well do K and S tell people apart without attacks? | EER 34.7% for K, 1.2% for S |

The package `face_experiments` (`src/`) is a member of the uv workspace and imports [`face-analysis`](../libs/face-analysis/README.md), so it measures the code that the system runs. Commands: [AGENTS.md](../AGENTS.md#build-and-test). Tests use synthetic data only; CI never downloads a dataset.
