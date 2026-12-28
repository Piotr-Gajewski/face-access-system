# CPU image of biometric-service. Build from the repository root, because the lock file of the uv
# workspace is there:
#   docker build -f services/biometric-service/Dockerfile -t biometric-service:dev .
# What may enter the build context: Dockerfile.dockerignore next to this file.
#
# Base images are pinned by digest. Dependabot proposes new Python patch versions and digests,
# but not the uv image: keep it in the uv line of required-version in the root pyproject.toml,
# which the first uv sync below enforces, and update it by hand (CONTRIBUTING.md).

FROM ghcr.io/astral-sh/uv:0.13.12@sha256:9a080616fc96583cc7014041433121eec66b0e00d255a25b4d9ba81397716fbb AS uv

FROM python:3.12.16-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS builder

COPY --from=uv /uv /bin/uv

# Bytecode compiled at build time; cache on a separate mount, so copy instead of link;
# use the image's Python; only the runtime dependencies of the service.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_NO_DEV=1

WORKDIR /app

# Dependencies first, in their own layer, so a code change does not reinstall them. --frozen,
# because uv cannot check the lock without every member's sources; the second step checks it.
# A new workspace member needs its pyproject.toml mounted here.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    --mount=type=bind,source=experiments/pyproject.toml,target=experiments/pyproject.toml \
    --mount=type=bind,source=libs/face-analysis/pyproject.toml,target=libs/face-analysis/pyproject.toml \
    --mount=type=bind,source=services/biometric-service/pyproject.toml,target=services/biometric-service/pyproject.toml \
    uv sync --frozen --no-build --no-install-workspace --no-editable --package biometric-service

COPY pyproject.toml uv.lock ./
# Only its pyproject.toml: uv needs every workspace member to check the lock; it is not installed
COPY experiments/pyproject.toml experiments/
COPY libs/face-analysis libs/face-analysis
COPY services/biometric-service services/biometric-service

# Non-editable: the workspace packages are copied into .venv, so the runtime stage needs no sources.
# --no-build (both steps): third-party packages only from wheels, so no setup code runs at build.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-build --no-editable --package biometric-service

# YuNet and SFace with their licences, from the pinned sources and checked against SHA-256
# (docs/models/README.md). Only weights whose licence allows redistribution may be added here.
RUN /app/.venv/bin/python -m face_analysis.models download /app/models


FROM python:3.12.16-slim-trixie@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 AS runtime

# A fixed, unprivileged user: a flaw in request handling does not give root in the container.
RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

# Owned by root and not writable by the service user.
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/models /app/models

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ORT_DISABLE_TELEMETRY=1 \
    BIOMETRIC_MODEL_DIRECTORY=/app/models

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

CMD ["uvicorn", "biometric_service.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
