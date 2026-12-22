# biometric-service

Stateless face analysis service, reachable only from `access-service` and without database access. Modules:

- **K** – classical recognition: Haar cascade detection, LBP histogram as the feature vector
- **S** – neural recognition: network detector, quality check, face embedding
- **P** – passive liveness on single frames
- **W** – active challenge: face landmarks and head pose, checking that the sequence follows the command

The variant is chosen per request. Every response names the model and its version, so `access-service` can record them in the audit log. Model weights are not stored in this repository; each model is listed in the [model registry](../../docs/models/README.md) with its source and licence.

| | |
|---|---|
| Technology | Python 3.12, FastAPI, ONNX Runtime (GPU and CPU images), MediaPipe for the challenge |
| Status | Skeleton: `GET /health`, CPU image, quality checks in CI; no analysis endpoints yet |

## Structure

The service is an HTTP layer only. The analysis code is the [`face-analysis`](../../libs/face-analysis/README.md) package, which the experiments import too, so they measure the code the system runs.

| Path | Content |
|---|---|
| `src/biometric_service/app.py` | FastAPI application (`create_app`) |
| `openapi.json` | API contract with access-service; a test fails when it differs from the code |
| `Dockerfile` | CPU image: two stages, base images pinned by digest, runs as user 10001 |
| `scripts/smoke-test-image.sh` | Starts the image without a GPU and checks the user and `/health` |

## Run

From the repository root:

```sh
uv sync --locked --all-packages
uv run uvicorn biometric_service.app:create_app --factory --port 8000
curl http://127.0.0.1:8000/health   # {"status":"ok"}
```

In a container:

```sh
docker build -f services/biometric-service/Dockerfile -t biometric-service:dev .
docker run --rm -p 127.0.0.1:8000:8000 biometric-service:dev
```

Tests, type checks and the other commands: [AGENTS.md](AGENTS.md) and [the root AGENTS.md](../../AGENTS.md#build-and-test).
