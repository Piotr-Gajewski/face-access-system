# face-access-system

[![CI](https://github.com/Piotr-Gajewski/face-access-system/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Piotr-Gajewski/face-access-system/actions/workflows/ci.yml?query=branch%3Amain)
[![CodeQL](https://github.com/Piotr-Gajewski/face-access-system/actions/workflows/github-code-scanning/codeql/badge.svg)](https://github.com/Piotr-Gajewski/face-access-system/actions/workflows/github-code-scanning/codeql)
[![Quality gate](https://sonarcloud.io/api/project_badges/measure?project=Piotr-Gajewski_face-access-system&metric=alert_status)](https://sonarcloud.io/summary/new_code?id=Piotr-Gajewski_face-access-system)
[![Latest release](https://img.shields.io/github/v/release/Piotr-Gajewski/face-access-system)](https://github.com/Piotr-Gajewski/face-access-system/releases/latest)
[![License](https://img.shields.io/github/license/Piotr-Gajewski/face-access-system)](LICENSE)

**Spoof-resistant face recognition access control** – a research platform that measures how much layered defences protect a face recognition door reader against presentation attacks (printed photos, screens, masks) and injection attacks (virtual cameras, forged frames, session replay). The study compares a classical and a neural recogniser, each with no defence, with passive liveness detection, and with liveness plus an active challenge, and reports how often each attack succeeds, how often genuine users are rejected and how much latency each layer adds. It is the practical part of a master's thesis, developed in public the way a team would work.

## Status

Early development. The engineering foundation is in place, and the first measured result is in: classical (K) and neural (S) face recognition evaluated on LFW.

| Part | Status |
|---|---|
| Engineering foundation: CI/CD, security checks, release automation, sprint process ([below](#engineering-practices-in-place)) | Working since [v0.1.0](https://github.com/Piotr-Gajewski/face-access-system/releases/tag/v0.1.0) |
| biometric-service skeleton and the first baseline: classical (K) and neural (S) recognition on LFW | Working ([results](experiments/lfw-baseline.md#results)) |
| access-service: Java, Spring Boot, Keycloak login, PostgreSQL with pgvector | Planned |
| Web admin panel with a live view of access attempts | Planned |
| Door reader (Raspberry Pi) and its simulator | Planned |
| Defence layers: passive liveness detection (P) and an active challenge (W) | Planned |
| MLOps: a [model registry](docs/models/README.md) with source, licence, training data and checksum of every model, and a model card for each; experiment tracking in MLflow from phase 2 | Registry working; model cards in progress |
| Observability: request tracing with OpenTelemetry and Jaeger, which measures the latency of each defence layer | Planned |
| Security: threat model, security tests of the API and the panel, SBOM of container images, data protection impact assessment | Planned |
| System documentation site: MkDocs, arc42, architecture decision records | Planned |
| Attack experiments on all six variants, with confidence intervals | Planned |

**Extensions** – planned after the core study; each one is optional:

| Extension | What it adds |
|---|---|
| Own anti-spoofing model | Trained in PyTorch, exported to ONNX and tracked in MLflow next to the off-the-shelf model |
| decision-agent | An AI decision stage on model results and metadata that can only make a decision stricter (variant A) |
| Kubernetes with Helm | The system on a local cluster, next to Docker Compose |
| Prometheus and Grafana | Metrics and dashboards |
| RabbitMQ with the outbox pattern | Events for the audit log, alerts and the live view |
| Supply chain and transport security | Signed container images (cosign), mTLS with an own certificate authority, an OWASP ASVS assessment |
| Infrared defence layer (D) | A low-cost near-infrared check on the door reader |

What is being worked on now: the [current sprint on the project board](https://github.com/users/Piotr-Gajewski/projects/2/views/3) and its goal in the [sprint issue](https://github.com/Piotr-Gajewski/face-access-system/issues?q=is%3Aissue%20is%3Aopen%20label%3Asprint). The whole plan: [roadmap](https://github.com/users/Piotr-Gajewski/projects/2/views/6).

## Engineering practices in place

Everything listed here exists in the repository today. How it is used day to day: [CONTRIBUTING.md](CONTRIBUTING.md).

**Delivery**

- Every change goes through a pull request: one ticket, one branch, squash merge, signed commits, linear history ([ruleset in `github-setup.sh`](scripts/github-setup.sh)).
- CI on every pull request with two required checks, `ci` and `pr-title` ([`ci.yml`](.github/workflows/ci.yml), [`pr-title.yml`](.github/workflows/pr-title.yml)).
- Conventional Commits enforced on pull request titles ([`check-pr-title.sh`](scripts/check-pr-title.sh), with [tests](scripts/tests/check-pr-title.test.sh)).
- Versions, release notes and the changelog generated from commit history with release-please ([config](release-please-config.json), [`CHANGELOG.md`](CHANGELOG.md)).
- Weekly grouped dependency updates with a 7-day cooldown against hijacked releases ([`dependabot.yml`](.github/dependabot.yml)).

**Security**

- GitHub Actions pinned to full commit SHAs, enforced by a repository setting; every workflow starts with no token permissions and each job asks only for what it needs ([`ci.yml`](.github/workflows/ci.yml)).
- Secrets caught three times: gitleaks before each commit, gitleaks on the whole Git history in CI, and GitHub push protection ([`.pre-commit-config.yaml`](.pre-commit-config.yaml), [`ci.yml`](.github/workflows/ci.yml), [`github-setup.sh`](scripts/github-setup.sh)).
- CodeQL code scanning with the extended query suite; high and critical alerts block merging ([setup](scripts/README.md#codeql), [merge blocking](scripts/README.md#code-scanning-results)).
- Workflows linted and checked for security problems with actionlint and zizmor; shell scripts with ShellCheck ([`.pre-commit-config.yaml`](.pre-commit-config.yaml)).
- Container images run as an unprivileged user, from base images pinned by digest, with an allow-listed build context ([`Dockerfile`](services/biometric-service/Dockerfile)).
- New releases of dependencies wait a week before use, in Dependabot and in uv's resolver, so a hijacked release has time to be found ([`dependabot.yml`](.github/dependabot.yml), [Dependency updates](CONTRIBUTING.md#dependency-updates)).
- A private channel for vulnerability reports ([`SECURITY.md`](SECURITY.md)).

**Quality**

- SonarQube Cloud analysis with test coverage on every pull request; its quality gate blocks merging ([`sonar-project.properties`](sonar-project.properties), [Code quality](CONTRIBUTING.md#code-quality)).
- Python checked with ruff, strict mypy and pytest with at least 80% coverage; a test fails when the stored OpenAPI contract of biometric-service differs from the code ([`pyproject.toml`](pyproject.toml), [biometric-service](services/biometric-service/README.md)).
- An advisory AI code reviewer that runs with least privilege: the model can only read code, and a separate job without a model posts its comment ([`ai-review.yml`](.github/workflows/ai-review.yml), [instructions](.github/ai-review/instructions.md), [AI review](CONTRIBUTING.md#ai-review)).

**Privacy by design**

- Pre-commit hooks reject face images, recordings, array and model files, which could hold biometric data, and CI runs the same hooks ([`.pre-commit-config.yaml`](.pre-commit-config.yaml), [Local checks](CONTRIBUTING.md#local-checks)).

**Process**

- Two-week sprints with a public sprint issue, tickets with acceptance criteria, a Definition of Ready and Done ([Sprints](CONTRIBUTING.md#sprints), [issue templates](.github/ISSUE_TEMPLATE)).
- GitHub configuration as code: one script applies and verifies the rulesets, labels, project board and security settings ([`github-setup.sh`](scripts/github-setup.sh), [README](scripts/README.md#github-setupsh)).
- Written rules for AI coding agents ([`AGENTS.md`](AGENTS.md)).

## Planned architecture

None of this is built yet; it is the target design.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/architecture-dark.png">
  <img alt="Planned architecture: the door reader, its simulator and the admin panel are untrusted clients of access-service, which uses Redis, PostgreSQL with pgvector, Garage object storage, Keycloak, an optional decision-agent and biometric-service. Experiments run the biometric models and log runs to MLflow." src="docs/assets/architecture-light.png">
</picture>

Diagram source: [`docs/assets/architecture.mmd`](docs/assets/architecture.mmd).

The door reader is a thin client and is not trusted: it only sends camera frames, and every decision is made on the server. The dashed box marks what the server does not trust; the dashed node is optional.

- **access-service** – Java 25, Spring Boot 4: sessions, policies, decisions, audit log, login through Keycloak with a Backend-for-Frontend (tokens stay on the server).
- **biometric-service** – Python 3.12, FastAPI, ONNX Runtime: face detection and recognition (classical LBP and neural SFace), passive liveness detection, active challenge.
- **web panel** – React, TypeScript, Vite: users, face enrolment, live view of access attempts.
- **data** – PostgreSQL with pgvector for face templates, Redis for session state, S3-compatible object storage (Garage) for recordings and model artefacts.
- **research** – every experiment writes a result file with the commit, the checksums of the data and the models, and the library versions, so each number in the thesis can be reproduced. MLflow takes over the tracking when the study compares trained model versions.

## Planned study

The study compares recognition variants (classical **K** vs neural **S**) combined with defence layers (none, passive liveness **P**, liveness + active challenge **W**), reporting:

- **FMR / FNMR and EER** for face comparison on LFW pairs
- **FNIR / FPIR** for the door reader, which identifies a person among all N enrolled people (1:N)
- **APCER / BPCER** (ISO/IEC 30107-3) for the attack detection layers, and **IAPAR** for attacks with an enrolled person's face that end in granted access
- the latency cost of each layer

**First result** – LFW, 6000 pairs in ten folds, counting the pairs where both faces were found; 95% confidence intervals in brackets. The neural recogniser S has an equal error rate of 1.19% [0.77, 1.56] and the classical K 34.67% [33.00, 36.54]. When at most 1% of impostors are accepted, S rejects 1.22% [0.71, 1.71] of genuine pairs and K 83.92% [81.04, 88.36]. Protocol, all numbers and limitations: [experiments/lfw-baseline.md](experiments/lfw-baseline.md). Every number comes from an experiment that can be repeated.

## Repository layout

The directories exist; biometric-service is a running skeleton, most other components have only a README so far.

```
device/                       door reader and simulator
web/                          admin panel
services/access-service/      Java / Spring Boot
services/biometric-service/   Python / FastAPI: HTTP layer
libs/face-analysis/           Python: recognition and liveness, shared with experiments
services/decision-agent/      optional decision stage (Python)
deploy/                       Docker Compose, later Helm
experiments/                  experiment definitions and analysis
docs/                         system documentation
scripts/                      repository maintenance (GitHub configuration)
```

## Getting started

You need Git, [pre-commit](CONTRIBUTING.md#local-checks), [uv](https://docs.astral.sh/uv/) and Docker. Tool versions are pinned in [`.sdkmanrc`](.sdkmanrc), [`.python-version`](.python-version) and [`.node-version`](.node-version).

The only runnable service so far is the biometric-service skeleton, which answers a health check: [how to run it](services/biometric-service/README.md#run). Python commands for tests and checks: [AGENTS.md](AGENTS.md#build-and-test).

## Contributing

How work is done is described in [CONTRIBUTING.md](CONTRIBUTING.md); instructions for AI coding agents are in [AGENTS.md](AGENTS.md). Bug reports and ideas are welcome as [issues](https://github.com/Piotr-Gajewski/face-access-system/issues).

## Data and privacy

This repository never contains biometric data, recordings, datasets, secrets or model weights with restricted licences. Every model is listed in the [model registry](docs/models/README.md) with its source and licence, and its weights are downloaded outside the repository and verified by checksum.

## License

[Apache License 2.0](LICENSE)
