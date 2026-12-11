#!/usr/bin/env bash
# Smoke test of a built biometric-service image: it starts without a GPU, runs as a non-root user
# and answers /health. Used by CI; locally:
#   docker build -f services/biometric-service/Dockerfile -t biometric-service:dev .
#   bash services/biometric-service/scripts/smoke-test-image.sh biometric-service:dev
set -euo pipefail

image="${1:?usage: $0 <image>}"
container="biometric-service-smoke-$$"
port=8000

cleanup() {
  docker rm --force "$container" > /dev/null 2>&1 || true
}
trap cleanup EXIT

fail() {
  echo "FAIL: $*" >&2
  echo "--- container log ---" >&2
  docker logs "$container" >&2 || true
  exit 1
}

# No --gpus flag: the CPU image must start on a machine without a GPU.
docker run --detach --name "$container" --publish "127.0.0.1::${port}" "$image" > /dev/null
host_port="$(docker port "$container" "${port}/tcp" | head -n 1 | sed 's/.*://')"

uid="$(docker exec "$container" id -u)"
[[ "$uid" != "0" ]] || fail "the service runs as root"
echo "ok: runs as uid $uid"

body=""
for _ in $(seq 1 30); do
  if body="$(curl --fail --silent --show-error "http://127.0.0.1:${host_port}/health" 2> /dev/null)"; then
    break
  fi
  [[ "$(docker inspect --format '{{.State.Running}}' "$container")" == "true" ]] || fail "the container exited"
  sleep 1
done
[[ "$body" == '{"status":"ok"}' ]] || fail "unexpected /health response: '${body}'"
echo "ok: /health answered $body"
