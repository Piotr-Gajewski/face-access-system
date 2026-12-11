# face-analysis

Face detection, recognition (variants K and S) and liveness detection (P and W) as a plain Python package. It has no web framework: [biometric-service](../../services/biometric-service/README.md) wraps it in HTTP, and the experiments import it directly.

| | |
|---|---|
| Technology | Python 3.12 |
| Status | Skeleton: package and tests, no analysis code yet |

## Why a separate package

The study measures the recognition and liveness code offline, on datasets, and the system runs it behind HTTP. Both have to run the same code, or the measured numbers describe something else than the system. So the logic lives here, and both import it.

- **No web framework.** The package does not depend on FastAPI, Starlette or uvicorn. ruff rejects such imports here (`banned-api` in the root [`pyproject.toml`](../../pyproject.toml)), and a test imports the package in a fresh interpreter and fails if any of them was loaded.
- **The same library versions.** All Python code is one [uv workspace](https://docs.astral.sh/uv/concepts/projects/workspaces/) with one `uv.lock`, so the service and the experiments get the same versions of numerical and model runtime libraries, which can change model outputs.

Commands: [AGENTS.md](../../AGENTS.md#build-and-test). Tests use synthetic data only.
