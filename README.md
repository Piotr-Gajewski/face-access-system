# face-access-system

**Spoof-resistant face recognition access control system** – a research platform for measuring how well layered defences protect face recognition against presentation attacks (printed photos, screens, masks) and injection attacks (virtual cameras, forged frames, session replay).

> Status: early development – phase 1 ("backbone"). Built as part of a master's thesis.

## Overview

A low-cost door reader (Raspberry Pi Zero 2 W with a NoIR camera and a presence radar) acts as a thin client. All decisions are made server-side:

- **access-service** – Java 25, Spring Boot 4: sessions, policies, decisions, audit log, OAuth2 (Keycloak) via BFF.
- **biometric-service** – Python 3.12, FastAPI, ONNX Runtime: face detection and recognition (classical LBP and neural SFace), liveness detection, active challenge.
- **web panel** – React, TypeScript, Vite: users, face enrolment, live view of access attempts.
- **data** – PostgreSQL with pgvector, Redis, S3-compatible object storage for experiment recordings.

```mermaid
flowchart LR
  reader["Door reader / simulator"] -- WebSocket --> access["access-service<br/>(Spring Boot)"]
  panel["Web panel<br/>(React)"] -- REST / STOMP --> access
  access -- REST --> bio["biometric-service<br/>(FastAPI, ONNX)"]
  access --> db[("PostgreSQL + pgvector")]
  access --> redis[("Redis")]
  panel -. OIDC .-> kc["Keycloak"]
```

## Research

The study compares recognition variants (classical **K** vs neural **S**) combined with defence layers (none, passive liveness **P**, liveness + active challenge **W**), reporting:

- **FMR / FNMR and EER** for face comparison on LFW pairs
- **FNIR / FPIR** for the door reader, which identifies a person among all N enrolled people (1:N)
- **APCER / BPCER** (ISO/IEC 30107-3) for the attack detection layers, and **IAPAR** for attacks with an enrolled person's face that end in granted access
- the latency cost of each layer

## Repository layout

The directories exist; most components have only a README so far.

```
device/                       door reader and simulator
web/                          admin panel
services/access-service/      Java / Spring Boot
services/biometric-service/   Python / FastAPI
services/decision-agent/      optional decision stage (Python)
deploy/                       Docker Compose, later Helm
experiments/                  experiment definitions and analysis
docs/                         system documentation (MkDocs)
scripts/                      repository maintenance (GitHub configuration)
```

## Getting started

Prerequisites: Docker with Docker Compose, Java 25, Python 3.12 with [uv](https://docs.astral.sh/uv/), Node.js LTS. Run instructions will be added together with the first runnable service.

## Contributing

The plan and current work are on the public [project board](https://github.com/users/Piotr-Gajewski/projects/2). How work is done is described in [CONTRIBUTING.md](CONTRIBUTING.md); instructions for AI coding agents are in [AGENTS.md](AGENTS.md).

## Data and privacy

This repository never contains biometric data, recordings, datasets, secrets or model weights with restricted licences. Models are listed in a model registry with their source and licence.

## License

[Apache License 2.0](LICENSE)
