# face-analysis: instructions for coding agents

Analysis logic shared by biometric-service and the experiments ([README](README.md)). Commands: [AGENTS.md](../../AGENTS.md#build-and-test).

- Never import FastAPI, Starlette or uvicorn here, and never add a web framework to `dependencies`: ruff and `tests/test_package.py` fail if you do. HTTP code belongs in `services/biometric-service`.
- Tests use synthetic images generated in the test code, never photos of real faces ([AGENTS.md](../../AGENTS.md#research-data)).
