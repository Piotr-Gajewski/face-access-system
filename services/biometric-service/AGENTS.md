# biometric-service: instructions for coding agents

HTTP layer of the biometric service. It only translates requests into calls to [`face-analysis`](../../libs/face-analysis/README.md) and results into responses; analysis logic belongs there, not here. Workspace commands (sync, tests, mypy, ruff): [AGENTS.md](../../AGENTS.md#build-and-test).

## Commands

Run from the repository root, because the build context of the image is the whole uv workspace:

- `docker build -f services/biometric-service/Dockerfile -t biometric-service:dev .` builds the CPU image.
- `bash services/biometric-service/scripts/smoke-test-image.sh biometric-service:dev` checks that the image starts without a GPU, runs as a non-root user and answers `/health`. CI runs the same script.
- `uv run python -m biometric_service.openapi > services/biometric-service/openapi.json` regenerates the stored API contract.

## Rules

- `openapi.json` is the contract with access-service. A test fails when it differs from the code. Regenerate it only for a deliberate API change, commit it with that change, and say in the pull request what changed for the client.
- Keep `operation_id` on every endpoint: it becomes the method name in generated clients.
- The interactive docs and the live `/openapi.json` endpoint stay off; the service is reachable only from access-service.
- The image runs as user 10001 and must start without a GPU. A GPU image is a separate Dockerfile.
- The build context is allow-listed in `Dockerfile.dockerignore`; add only what the image needs.
