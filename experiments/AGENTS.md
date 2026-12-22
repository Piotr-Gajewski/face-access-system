# experiments: instructions for coding agents

Experiments of the study, run offline over `face-analysis` ([README](README.md)). Tests, type checks and other workspace commands: [AGENTS.md](../AGENTS.md#build-and-test).

## Running an experiment

Run an experiment only when the owner asks: it reads `~/data`, takes long and produces numbers for the thesis. From the repository root, on a clean working tree:

```sh
uv run python -m face_experiments.lfw_baseline prepare      # download LFW and the models to ~/data
uv run python -m face_experiments.lfw_baseline development  # choose the distance for K
uv run python -m face_experiments.lfw_baseline ten-folds    # the result

uv run python -m face_experiments.yunet_threshold development  # choose the YuNet threshold
uv run python -m face_experiments.yunet_threshold ten-folds    # only when it is not 0.90
```

What each step does and why: [lfw-baseline.md](lfw-baseline.md#running-it), [yunet-threshold.md](yunet-threshold.md#running-it). `prepare` gets the model weights with the one documented download, which checks their checksums: [model registry](../docs/models/README.md#download-and-verify-the-weights).

## Rules

- A run refuses to start while files outside `results/` are changed or untracked, because the result file names the commit and the hashes of the code. Commit first; never work around the check.
- Never run an experiment in CI or in a test. CI has no data, and tests use synthetic data only.
- Never open, display or upload an image from `~/data`, and never print templates, embeddings or LFW file names, which are names of people ([AGENTS.md](../AGENTS.md#research-data)). To debug, print counts, scores or bounding boxes, or use synthetic images.
- Never edit a result file by hand. Numbers in documentation and in the thesis come from result files; to change one, run the experiment again.
- The protocol of an experiment (`<name>.md`) is merged to `main` in a pull request of its own before its first run; the results come in a later pull request. A squash merge folds all commits of a pull request into one, so a protocol that comes with its results does not show on `main` that it was first. A change after the first run goes under "Deviations" in the protocol, with the reason.
- A new experiment is a module in `src/face_experiments/`, a protocol `<name>.md`, its result files in `results/` and a row in the table of [README.md](README.md).
