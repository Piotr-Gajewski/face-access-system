# biometric-service

Stateless face analysis service, reachable only from `access-service` and without database access. It describes the face in an image; it does not know whose face it is. `access-service` stores the embeddings of enrolled people, compares a new one with them and decides about access. Modules:

- **K** – classical recognition: Haar cascade detection, LBP histogram as the feature vector
- **S** – neural recognition: network detector, quality check, face embedding
- **P** – passive liveness on single frames
- **W** – active challenge: face landmarks and head pose, checking that the sequence follows the command

The variant is chosen per request. Every response names the model and its version, so `access-service` can record them in the audit log. Model weights are not stored in this repository; each model is listed in the [model registry](../../docs/models/README.md) with its source and licence.

| | |
|---|---|
| Technology | Python 3.12, FastAPI, ONNX Runtime (GPU and CPU images), MediaPipe for the challenge |
| Status | Variant S: `POST /embeddings`; `GET /health`; CPU image with the weights. K, P and W are planned |

## Structure

The service is an HTTP layer only. The analysis code is the [`face-analysis`](../../libs/face-analysis/README.md) package, which the experiments import too, so they measure the code the system runs.

| Path | Content |
|---|---|
| `src/biometric_service/app.py` | FastAPI application (`create_app`) and its endpoints |
| `src/biometric_service/pool.py` | Pool of models with limits on waiting |
| `src/biometric_service/settings.py` | Settings from environment variables |
| `src/biometric_service/problems.py` | Errors as Problem Details (RFC 9457) |
| `openapi.json` | API contract with access-service; a test fails when it differs from the code |
| `Dockerfile` | CPU image: two stages, base images pinned by digest, YuNet and SFace weights with their licences, runs as user 10001 |
| `scripts/smoke-test-image.sh` | Starts the image without a GPU and checks the user, `/health` and the analysis of two generated images |

## Face embedding

`POST /embeddings?variant=S` takes the bytes of one JPEG or PNG image as the request body and returns the SFace embedding of the main face, the detection confidence, and the name and version of both models. The full contract is [`openapi.json`](openapi.json).

- **Which face.** The main face is the largest one, by the shorter side of its box. Much smaller faces are background and are ignored. Another face of similar size is an error, because choosing one would be a guess.
- **Errors** are Problem Details (RFC 9457). `type` is `urn:face-access-system:biometric-service:` plus `no-face`, `several-faces`, `face-too-small`, `image-dimensions`, `undecodable-image`, `unsupported-image`, `request-too-large`, `overloaded` or `invalid-request`; other errors have `about:blank`. No error repeats anything from the request.
- **Privacy.** The image stays in memory, nothing is written to disk, and logs contain neither image bytes nor embedding values.
- **Several at a time.** A pool holds `BIOMETRIC_MODEL_POOL_SIZE` pairs of YuNet and SFace; a request borrows one pair only for its own computation. Beyond the pool size, `BIOMETRIC_MAX_WAITING_REQUESTS` more requests are accepted and wait. A request above that is answered at once with 503 `overloaded` and `Retry-After`, before its body is read, so waiting images cannot fill the memory. A request that gets no model within `BIOMETRIC_MAX_MODEL_WAIT_SECONDS` gets 503 `overloaded` too. The time of sending the body is not limited here; that is up to access-service, the only client.

## Settings

| Environment variable | Default | Meaning |
|---|---|---|
| `BIOMETRIC_MODEL_DIRECTORY` | required; `/app/models` in the image | directory with the YuNet and SFace weights |
| `BIOMETRIC_MAX_REQUEST_BYTES` | 5242880 (5 MiB) | largest request body |
| `BIOMETRIC_MAX_IMAGE_SIDE` | 1920 | longest side of the image, in pixels |
| `BIOMETRIC_MIN_FACE_SIZE` | 60 | shorter side of the face box, in pixels of the image that was sent |
| `BIOMETRIC_BACKGROUND_FACE_RATIO` | 0.5 | faces smaller than this part of the main face are ignored |
| `BIOMETRIC_MODEL_POOL_SIZE` | 2 | images analysed at once; each place loads its own YuNet and SFace |
| `BIOMETRIC_MAX_WAITING_REQUESTS` | 4 | requests accepted beyond the pool size; 0 means that nobody waits |
| `BIOMETRIC_MAX_MODEL_WAIT_SECONDS` | 2 | longest wait for a free model, after the body was read |

The limits are working values, not results of a measurement. The service does not start when a setting is invalid, or a model is missing or has another checksum.

## Run

From the repository root, after [downloading the weights](../../docs/models/README.md#download-and-verify-the-weights):

```sh
uv sync --locked --all-packages
BIOMETRIC_MODEL_DIRECTORY=~/data/models uv run uvicorn biometric_service.app:create_app --factory --port 8000
curl http://127.0.0.1:8000/health   # {"status":"ok"}
```

In a container:

```sh
docker build -f services/biometric-service/Dockerfile -t biometric-service:dev .
docker run --rm -p 127.0.0.1:8000:8000 biometric-service:dev
```

Tests, type checks and the other commands: [AGENTS.md](AGENTS.md) and [the root AGENTS.md](../../AGENTS.md#build-and-test).
