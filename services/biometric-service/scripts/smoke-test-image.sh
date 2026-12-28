#!/usr/bin/env bash
# Smoke test of a built biometric-service image: it starts without a GPU and with a read-only file
# system, runs as a non-root user, answers /health and analyses two generated images with the real
# weights: noise without a face (YuNet runs) and a drawn face (SFace runs too). Used by CI; locally:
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

# No --gpus flag: the CPU image must start on a machine without a GPU. --read-only: the service
# writes nothing to disk, so it must work when it cannot.
docker run --detach --read-only --name "$container" --publish "127.0.0.1::${port}" "$image" > /dev/null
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

# Print a generated PNG image; the Python and OpenCV of the image draw it.
draw() {
  docker exec --interactive "$container" python - "$1" << 'PYTHON'
import sys

import cv2
import numpy as np

if sys.argv[1] == "noise":
    image = np.random.default_rng(0).integers(0, 256, (240, 320, 3), dtype=np.uint8)
else:  # a drawing that YuNet takes for a face; no photo of a person is needed
    image = np.full((250, 250, 3), 90, dtype=np.uint8)
    cv2.ellipse(image, (125, 125), (55, 72), 0, 0, 360, (190, 190, 190), -1)
    for x in (103, 147):
        cv2.ellipse(image, (x, 110), (13, 7), 0, 0, 360, (60, 60, 60), -1)
        cv2.line(image, (x - 15, 95), (x + 15, 95), (70, 70, 70), 5)
    cv2.line(image, (125, 112), (125, 140), (225, 225, 225), 9)
    cv2.ellipse(image, (125, 165), (22, 6), 0, 0, 360, (90, 90, 90), -1)
    image = cv2.resize(cv2.GaussianBlur(image, (7, 7), 0), None, fx=2, fy=2)
sys.stdout.buffer.write(cv2.imencode(".png", image)[1].tobytes())
PYTHON
}

# Send the generated image $1; print the status, the content type and the body, one per line.
analyse() {
  draw "$1" | curl --silent --show-error --header 'Content-Type: image/png' --data-binary @- \
    --write-out '\n%{http_code} %{content_type}' \
    "http://127.0.0.1:${host_port}/embeddings?variant=S"
}

response="$(analyse noise)" || fail "no response to an image without a face"
if [[ "$(tail -n 1 <<< "$response")" != "422 application/problem+json" ]] \
  || ! jq --exit-status '.type == "urn:face-access-system:biometric-service:no-face"' \
    <<< "$(head -n 1 <<< "$response")" > /dev/null; then
  fail "unexpected response to an image without a face: '${response}'"
fi
echo "ok: an image without a face gives the no-face problem"

# The drawing is nobody's face, but its embedding is still not printed.
response="$(analyse face)" || fail "no response to a drawn face"
if [[ "$(tail -n 1 <<< "$response")" != "200 application/json" ]] \
  || ! jq --exit-status '(.embedding | length) == 128 and .recognition.model.name == "SFace"' \
    <<< "$(head -n 1 <<< "$response")" > /dev/null; then
  fail "unexpected response to a drawn face: $(tail -n 1 <<< "$response")"
fi
echo "ok: a drawn face gives an SFace embedding"
