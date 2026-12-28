# face-analysis

Face detection, recognition (variants K and S) and liveness detection (P and W) as a plain Python package. It has no web framework: [biometric-service](../../services/biometric-service/README.md) wraps it in HTTP, and the experiments import it directly.

| | |
|---|---|
| Technology | Python 3.12, NumPy, OpenCV 4, ONNX Runtime |
| Status | Detection and templates of K and S; liveness detection planned |

| Variant | Detector | Template | Distance |
|---|---|---|---|
| K | Haar cascade | LBP histograms, 2891 values | Hellinger |
| S | YuNet, five landmarks | SFace embedding, 128 values | cosine |

`decoding.py` reads JPEG and PNG with a limit on the dimensions, and `embedding.py` runs all of variant S, from an image to the embedding of its main face.

How well they work: [LFW baseline](../../experiments/lfw-baseline.md). The models are not in the repository: `models.py` pins their source, licence and SHA-256, and a file with another checksum is not loaded. Source, licence and training data of each model, and how to download the weights: [model registry](../../docs/models/README.md).

## Why a separate package

The study measures the recognition and liveness code offline, on datasets, and the system runs it behind HTTP. Both have to run the same code, or the measured numbers describe something else than the system. So the logic lives here, and both import it.

- **No web framework.** The package does not depend on FastAPI, Starlette or uvicorn. ruff rejects such imports here (`banned-api` in the root [`pyproject.toml`](../../pyproject.toml)), and a test imports the package in a fresh interpreter and fails if any of them was loaded.
- **The same library versions.** All Python code is one [uv workspace](https://docs.astral.sh/uv/concepts/projects/workspaces/) with one `uv.lock`, so the service and the experiments get the same versions of numerical and model runtime libraries, which can change model outputs.
- **OpenCV stays below version 5**, which moved the Haar cascade to `opencv_contrib`.
- **No telemetry.** The official Linux builds of ONNX Runtime [send telemetry by default](https://github.com/microsoft/onnxruntime/blob/main/docs/Privacy.md). The package switches it off before the library is loaded, and a test checks it.

Commands: [AGENTS.md](../../AGENTS.md#build-and-test). Tests use synthetic data only.
