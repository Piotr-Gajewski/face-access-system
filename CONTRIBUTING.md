# Contributing

How work is done in this repository. Rules for AI coding agents that go beyond this process are in [AGENTS.md](AGENTS.md).

This is the code of a master's thesis, developed by one person. Bug reports and ideas are welcome as [issues](https://github.com/Piotr-Gajewski/face-access-system/issues). Before writing a larger change, please open an issue first, because the scope is set by the research plan. Report vulnerabilities privately, as described in [SECURITY.md](SECURITY.md).

Everything here is in English: code, comments, commits, issues, pull requests and documentation.

## Workflow

One ticket = one branch = one pull request. Nothing is pushed directly to `main`.

1. **Pick a ticket** that is *Ready* on the [project board](https://github.com/users/Piotr-Gajewski/projects/2) and whose dependencies are closed. Move it to *In Progress*.
2. **Create a branch** linked to the issue: `gh issue develop <number> --checkout`.
3. **Make small commits** in the [Conventional Commits](#commits) format. Tests belong to the same pull request as the code; who writes them is decided in the plan of the ticket ([below](#who-writes-the-tests)).
4. **Open a draft pull request** with `Closes #<number>` in the description. Say what changed, why, and how it was tested.
5. **Review:** the author reads every changed file, the required checks `ci` and `pr-title` pass ([Continuous integration](#continuous-integration)) and all review threads are resolved. When the pull request is ready for review, an [AI reviewer](#ai-review) comments on it; its findings are advice.
6. **Squash merge:** only the repository owner merges. The branch is deleted automatically.

A pull request contains only what its ticket asks for. Anything else becomes a new issue.

### Who writes the tests

An agent that writes both the code and its tests repeats its own wrong assumptions in the tests. So the tests of new or changed behaviour are written by an independent tester, whatever the [risk](#risk): a fresh subagent that gets the acceptance criteria and the contract (docstrings, signatures, API), but not the implementation or the conversation that led to it.

- **Small change:** when the expected result is obvious and one or two tests are enough, the agent that writes the code writes them too. This does not apply to `risk: high`.
- **Refactoring:** no new tests; the existing ones pass unchanged. Code without tests gets them first, from a subagent.
- **Nothing to test**, such as documentation or configuration: no tests.

The plan of each ticket says who writes the tests and why, and the owner approves it with the plan. A test written by the subagent is never changed silently, and the owner settles disputes between a test and the code. The steps are in the [`start-ticket` skill](.claude/skills/start-ticket/SKILL.md).

The separation rests on instructions and a separate working directory, not on a technical barrier. So the report of the subagent is checked, not trusted: among other things, the real implementation is broken on purpose to see whether the tests notice, and the pull request gives the results. The subagent may also share blind spots with the agent that writes the code, so it does not replace the author's review.

## Local checks

[pre-commit](https://pre-commit.com/) runs checks on the staged files before every commit. If a check fails, the commit is not created. The hooks and their pinned versions are in [`.pre-commit-config.yaml`](.pre-commit-config.yaml).

Set it up once per clone:

```sh
uv tool install pre-commit   # once per machine
pre-commit install           # once per clone: run the hooks on every git commit
pre-commit run --all-files   # check the whole repository
```

The first run downloads the hook tools into `~/.cache/pre-commit` and takes a few minutes. Nothing is installed system-wide.

| Check | What it does |
|---|---|
| Whitespace, end of file | Removes trailing whitespace (not in Markdown, where it is a line break) and adds a final newline. These hooks fix the files and stop the commit: review the change, `git add` it and commit again. |
| YAML, JSON, TOML | Rejects files that do not parse. |
| Merge conflict markers | Rejects leftover `<<<<<<<` lines. |
| Case conflicts | Rejects file names that differ only in case, which break checkouts on Windows and macOS. |
| Shebangs | Rejects executable files without a `#!` line, and scripts with a `#!` line that are not executable. |
| Large files | Rejects files over 500 KB, such as datasets or model weights. |
| Private keys, gitleaks | Reject private keys, tokens, passwords and other secrets. |
| ShellCheck | Lints shell scripts. |
| actionlint | Lints GitHub Actions workflows: syntax, expressions, job dependencies and the shell in `run:` steps. |
| zizmor | Finds security problems in workflows and `dependabot.yml`: actions not pinned to a commit SHA, broad `permissions`, template injection, credentials left by checkout. Runs offline. |
| ruff | Lints (`ruff check --fix`) and formats (`ruff format`) Python code. The configuration is in the root [`pyproject.toml`](pyproject.toml); the hook is the only pin of the ruff version. Fixes stop the commit like the whitespace hooks. |
| uv lock | Rejects a `uv.lock` that does not match the `pyproject.toml` files of the workspace. Run `uv lock` and commit the result. |
| hadolint | Lints Dockerfiles. Runs in a Docker container, so Docker must be running. |
| nbstripout | Removes cell outputs from Jupyter notebooks, because they can embed images as base64. Like the whitespace hooks, it fixes the file and stops the commit. |
| Forbid media | Rejects images, audio and video outside `docs/assets/`, because photos and recordings of faces must never be committed. |
| Forbid arrays and models | Rejects array, pickle and model files (`.npy`, `.pkl`, `.h5`, `.onnx`, `.pt`, `.safetensors` and others) everywhere, because they can hold face embeddings. `.gitignore` alone is not enough: `git add -f` bypasses it. |

- Never skip the hooks with `git commit --no-verify`. CI runs the same checks, so a skipped failure comes back in the pull request.
- If gitleaks flags something that is not a secret, such as a documented example, add `gitleaks:allow` as a comment on that line and explain it in the pull request. Do not disable the hook.
- If a real secret was committed, revoke it first. Deleting it in a later commit does not remove it from the history.
- To allow media in another directory, extend the `exclude` pattern of the `forbid-media` hook and say why in the pull request. Generate test images in the test code instead of committing them.
- Update the hooks with `pre-commit autoupdate --freeze`, in a pull request of its own. Check each new `rev` against the release: for an annotated tag it pins the tag object instead of the commit, and it ignores tags that are not on the default branch.

## Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every pull request and on every push to `main`:

| Job | What it does |
|---|---|
| `pre-commit` | `pre-commit run --all-files`: the same hooks and versions as on your machine. |
| `gitleaks (history)` | Scans every commit for secrets. The pre-commit hook sees only staged changes, and the commits of a pull request stay on GitHub after a squash merge. |
| `script tests` | Tests of the repository scripts, such as the pull request title check and the AI review formatter and package list. |
| `biometric-service` | The Python workspace: installs it from `uv.lock`, runs mypy and the tests with coverage, builds the image of biometric-service and smoke tests it (starts without a GPU, runs as a non-root user, answers `/health`, analyses generated images with the real weights). |
| `sonarqube` | Sends the code and the coverage report to SonarQube Cloud and waits for the quality gate ([Code quality](#code-quality)). |
| `ci` | Always runs and fails if a job in its `needs` failed or was cancelled. |

- **`ci` is the required check of this workflow** in the `main` ruleset. A job skipped by a path filter would never report, and a pull request that requires it would wait forever. A new job is added to `needs` of `ci`, not to the ruleset.
- **No path filters yet.** Every job runs on every pull request. The tests are fast, and the coverage report must reach every SonarQube Cloud analysis.
- **`pr-title` is the other required check.** [`.github/workflows/pr-title.yml`](.github/workflows/pr-title.yml) checks the pull request title ([Commits](#commits)). It is a workflow of its own because it also runs when the title or description is edited, and that must not re-run all of CI.
- **Actions are pinned to full commit SHAs** with the version in a comment (`uses: owner/action@<sha>  # vX.Y.Z`). A tag can be moved to other code, as in the Trivy supply chain attack in March 2026. The repository setting that requires SHA pinning is on, so a workflow that uses an action by tag fails.
- **Least privilege:** the workflow sets `permissions: {}` and each job asks only for what it needs. Checkout uses `persist-credentials: false`. The repository default for the token is read-only (`scripts/github-setup.sh`).
- Tools downloaded outside an action are pinned too: a fixed version, checked against its SHA-256 checksum.

### Code scanning

[CodeQL](https://codeql.github.com/) looks for security bugs in the code and in the workflows. It runs in GitHub's default setup, not in `ci.yml`: on every pull request, on every push to `main` and once a week. It uses the extended query suite, which adds queries with slightly lower precision to the default ones. Its result shows on the pull request as a separate check. The `main` ruleset blocks merging while that analysis is still running and when it finds an error or a security alert of high or critical severity. The setup is in [`scripts/github-setup.sh`](scripts/github-setup.sh) ([README](scripts/README.md#codeql), [merge blocking](scripts/README.md#code-scanning-results)).

- **A new component in Java, Python or TypeScript** adds its CodeQL language (`java-kotlin`, `python`, `javascript-typescript`) to `CODEQL_LANGUAGES` in the setup script, in the same pull request. GitHub starts analysing a new language by itself, but not always and not at once: when `bash scripts/github-setup.sh --check` still shows the language as missing some time after the merge, the owner adds it with a run of the script without `--check`.
- **Alerts** are in the *Security* tab. Fix an alert, or dismiss it with a reason and a comment that says why it does not apply. Never dismiss an alert without a comment.

### Code quality

[SonarQube Cloud](https://sonarcloud.io) measures code quality: bugs, code smells, duplication, security hotspots and test coverage. The `sonarqube` job in `ci.yml` runs the analysis on every pull request and every push to `main`; the project settings are in [`sonar-project.properties`](sonar-project.properties). Automatic analysis in SonarQube Cloud is off, so the analysis runs only from CI, with the scanner version pinned like every other action.

- **The quality gate is required.** The job waits for the gate and fails when it fails (`sonar.qualitygate.wait=true`), and `sonarqube` is in `needs` of `ci`, so the ruleset needs no extra check. The project uses the default gate, *Sonar way*, which judges new code only, including at least 80% coverage. The result also shows on the pull request as a comment from the SonarQube Cloud app.
- **Coverage** comes from the `biometric-service` job: pytest writes `coverage.xml`, and the `sonarqube` job downloads it. Locally, `uv run pytest --cov` fails below 80% too. A new component adds its tests directory to `sonar.tests` and `sonar.exclusions` and its coverage report to the analysis.
- **Pull requests from forks and from Dependabot skip the analysis.** GitHub gives them no Actions secrets, so the job would fail without the token. A skipped job is not a failure.
- **An outage of SonarQube Cloud blocks merging**, since the gate is required. Wait for it, or re-run the job when the service is back; do not remove the job from `needs`.
- **The token** is the `SONAR_TOKEN` Actions secret and nowhere else. Setup and what to do if it leaks: [scripts/README.md](scripts/README.md#actions-secrets-and-sonarqube-cloud).
- **Issues** found by SonarQube Cloud are fixed, or marked in SonarQube Cloud as accepted or false positive with a comment that says why.

### AI review

[`.github/workflows/ai-review.yml`](.github/workflows/ai-review.yml) adds a second pair of eyes to every pull request: Claude Code reviews the change in a session of its own, separate from any agent that wrote it, and posts one comment. It looks for security and privacy problems, bugs (also in code outside the diff that the change breaks), errors that would make research results wrong, performance problems with evidence in the code, breaks of the rules in this file and in [AGENTS.md](AGENTS.md), and problems that may come later. It only reads the code: it does not run tests or measure anything, so it complements tests and experiments, not replaces them. Its instructions are in [`.github/ai-review/instructions.md`](.github/ai-review/instructions.md).

- **When it runs:** when a pull request is opened as ready for review or a draft is marked ready, and again when the owner adds the `ai-review` label. The workflow removes the label afterwards, so adding it again requests the next review. It does not run on every push, to limit usage.
- **Which model:** Opus, for every pull request. In the test of #114, on the diff of #113, it read the whole change where Sonnet skipped the tests twice, and found a real break of a rule; it used about five times as much. The model is set in one place, at the top of the workflow (`AI_REVIEW_MODEL`), and the comment names it.
- **The comment** lists the findings by severity: *blocking* (must change before merging), *should fix* and *idea for later*. When there are none, it says so and lists what was checked.
- **A verdict for each acceptance criterion** of the linked issues: *met* with a file and line, *not met* or *cannot be judged* with the reason. The reviewer looks for the evidence itself; the table "criterion → evidence" in the pull request only tells it where to look. *Met* means that the code and the tests show it, not that the tests pass; CI shows that. A criterion counts as *left for later* only when the description says so and the pull request does not close the issue. Everything except *met* is visible at once. The workflow counts the checkboxes in the issues without the model, and the comment says when verdicts are missing or not shown. The reviewer cannot notice that a criterion itself is wrong or missing.
- **It gets the body of the linked issues, not their comments**, because in a public repository anyone can write a comment. So the body must hold the [current criteria](#definition-of-ready).
- **It advises; the owner decides.** The review is not a required check and not in `needs` of `ci`. Answer a finding by fixing it, by turning an idea into an issue, or by ignoring it; a finding needs no reply. The author and the reviewer may use related models and share blind spots, so the review does not replace reading the change, tests, CodeQL or SonarQube Cloud.
- **It reads the whole change.** Every changed file, source code and tests first, then configuration, documentation and generated files; it skips a large, less important file only when it would otherwise run out of turns, and names every skipped file in the comment. Instead of the diff of `uv.lock` it gets the list of added, removed and changed packages from [`scripts/lock-changes.sh`](scripts/lock-changes.sh).
- **It can only read and comment.** The model runs with a read-only token and only the Read, Grep and Glob tools: no shell, no file edits, no GitHub tools. It returns JSON ([`findings.schema.json`](.github/ai-review/findings.schema.json)); a separate job without a model formats it with [`scripts/format-ai-review.sh`](scripts/format-ai-review.sh) and posts the comment. No job can approve, push or merge.
- **Which pull requests:** only those the owner opened from a branch of this repository. Pull requests from forks get no secrets; Dependabot and release-please pull requests are skipped too. The trigger is `pull_request`, never `pull_request_target`.
- **The token** is the `CLAUDE_CODE_OAUTH_TOKEN` Actions secret, from the owner's Claude subscription, and nowhere else. Without it, the job passes without reviewing. Setup and what to do if it leaks: [scripts/README.md](scripts/README.md#actions-secrets-and-sonarqube-cloud).
- **Limits:** 20 minutes and 30 turns per review (`AI_REVIEW_MAX_TURNS`); a turn is one reply of the model, with all the tool calls in it. The turn limit is also the cap on usage. The prompt tells the model the limit, so it keeps the last three turns for its answer; a review that hits the limit ends without a comment. The job summary shows the turns, time and tokens of each review.

### Dependency updates

Dependabot ([`.github/dependabot.yml`](.github/dependabot.yml)) checks GitHub Actions, pre-commit hooks, the Python packages in `uv.lock` and the base images of Dockerfiles every week and opens one grouped pull request per ecosystem, labelled `type: chore` and `area: infra`; the `uv-pre-commit` hook gets a pull request of its own. The labels are set because `labels: []` does not turn off Dependabot's default labels ([dependabot-core#11783](https://github.com/dependabot/dependabot-core/issues/11783)). A new release waits 7 days before it is proposed, except for images: registries give no publication date, so the cooldown is often not applied and the pull request says so. uv applies the same week itself: `exclude-newer = "1 week"` in the root [`pyproject.toml`](pyproject.toml) makes `uv lock` and `uv add` ignore files uploaded in the last 7 days.

Review such a pull request like any other:

- Read the release notes of each update.
- Check that each new SHA is the commit of the release tag in the upstream repository. For an annotated tag, this is the commit the tag points to, not the tag object.
- Keep the gitleaks version in `ci.yml` (`GITLEAKS_VERSION` and `GITLEAKS_SHA256`) in step with the gitleaks hook. Dependabot does not update it.
- Keep one uv minor line everywhere. `[tool.uv] required-version` in the root [`pyproject.toml`](pyproject.toml) names the line, e.g. `>=0.13.12,<0.14`, and uv outside it stops before doing any work: locally, in the `uv-lock` hook, in CI and in the image build. A new minor release may change `uv.lock`; a patch rarely does. Within the line, the `uv-pre-commit` hook, `version` of `setup-uv` in `ci.yml`, the `ghcr.io/astral-sh/uv` image in `services/biometric-service/Dockerfile` and your local uv may run different patches for a while; raise them when convenient. The lower bound is the oldest uv checked here: raise it only when needed. `uv_build` in the members' `pyproject.toml` stays in the same line; uv does not check it, so the `script tests` job runs [`scripts/check-uv-line.sh`](scripts/README.md#check-uv-linesh). A new minor line goes into one pull request for every place (`required-version`, `uv_build`, `ci.yml`, the Dockerfile, the hook), which waits until `setup-uv` knows the checksum of the new release: `setup-uv` runs with `require-checksums` and accepts only uv releases whose checksum it bundles ([`known-checksums.json`](https://github.com/astral-sh/setup-uv/blob/main/src/download/checksum/known-checksums.json)). Dependabot proposes uv only through the hook, whose cooldown works, and ignores the uv image and `uv-build`. Dependabot runs the uv bundled in [dependabot-core](https://github.com/dependabot/dependabot-core/blob/main/uv/helpers/requirements.txt), not one of ours: while it is outside the line (0.13.7 in December 2026), its `uv.lock` updates fail with `tool_version_not_supported` ([dependabot-core#13199](https://github.com/dependabot/dependabot-core/issues/13199)). Until it bundles a uv in the line, or installs the one `required-version` asks for ([dependabot-core#16847](https://github.com/dependabot/dependabot-core/pull/16847)), update Python packages by hand in a pull request of their own: `uv lock --upgrade-package <name>`, which keeps the one-week cutoff of `exclude-newer`.
- An image update without a cooldown: check on the release page that the version is at least 7 days old, or wait before merging. Dependabot proposes only new patch versions of the Python image; a new minor version follows `requires-python` and is a decision of its own.
- Dependabot proposes no new major version of `opencv-python-headless`: OpenCV 5 has no `cv2.CascadeClassifier`, which the Haar detector in `libs/face-analysis` uses, so moving to 5 is a decision of its own.
- The hadolint hook runs an image pinned by digest in its `entry`. Dependabot updates only the hook's `rev`: change the image tag and digest to the same release by hand.

## Commits

Commits and pull request titles follow [Conventional Commits](https://www.conventionalcommits.org/): `type(scope): description`. The scope is optional; it uses lower-case letters, digits and hyphens, e.g. `feat(access-service): add audit log`. A `!` before the colon marks a breaking change: `feat(api)!: drop the old protocol`.

| Type | Use for |
|---|---|
| `feat` | new functionality |
| `fix` | bug fix |
| `docs` | documentation only |
| `refactor` | code change without a change in behaviour |
| `perf` | performance improvement |
| `test` | tests only |
| `build` | build system, dependencies |
| `ci` | CI workflows |
| `chore` | other maintenance |
| `revert` | reverting an earlier commit |

- The pull request title and description become the commit on `main`, so write them for the project history. The title also sets the next version and the changelog entry ([Releases](#releases)).
- The required `pr-title` check fails when the title does not follow this format ([`scripts/check-pr-title.sh`](scripts/check-pr-title.sh)). Edit the title and the check runs again. Rename GitHub's default revert title (`Revert "..."`) to `revert: ...`.
- Commits must be signed; `main` rejects unsigned commits.

## Releases

Versions follow [SemVer](https://semver.org/) and start at 0.1.0. [release-please](https://github.com/googleapis/release-please) prepares each release from the commits on `main` ([`.github/workflows/release-please.yml`](.github/workflows/release-please.yml), configuration in [`release-please-config.json`](release-please-config.json)).

| Commit type | Next version before 1.0.0 | From 1.0.0 |
|---|---|---|
| `feat` | minor (0.1.0 → 0.2.0) | minor |
| `fix`, `perf` and the other types | patch (0.1.0 → 0.1.1) | patch |
| `!` or a `BREAKING CHANGE:` footer | minor | major |

Every type has its own section in `CHANGELOG.md`, so every merged pull request is listed there.

How a release is made:

1. After each merge to `main`, release-please opens or updates one release pull request, `chore(main): release X.Y.Z`. It changes `CHANGELOG.md` and `.release-please-manifest.json`, which holds the current version. Do not edit it by hand: it is rewritten after the next merge.
2. Workflows on a pull request opened or updated with the workflow token wait for approval. In the release pull request, select *Approve workflows to run*. Repeat it after each update of the release pull request.
3. When you want a release, check the version and the changelog, and squash merge the pull request like any other, after `ci` and `pr-title` pass.
4. release-please then creates the tag `vX.Y.Z` and a GitHub release with the changelog of that version.

To release a version other than the computed one, add a `Release-As: X.Y.Z` footer to the description of a pull request before merging it (the description becomes the commit message).

## Tickets

- Each ticket has one `area:`, one `type:` and one [`risk:`](#risk) label and a size: **S** (up to one day), **M** (2–3 days) or **L** (about a week). An L ticket may wait in the backlog as material to split; only its smaller parts become *Ready*.
- A **spike** answers a question within a time box set in advance. Its result is a comment on the issue, not production code. When the time is up, it ends, even without a full answer.

### Risk

Size says how long a ticket takes; risk says how much damage a mistake in it can do. One changed line in a metric can change a result.

| Label | Use for |
|---|---|
| `risk: high` | metrics and code that produces results, the biometric-service contract, access decisions, biometric data, workflows with secrets |
| `risk: medium` | any other change to code, CI or configuration |
| `risk: low` | changes that do not affect how the system behaves: documentation, thesis tasks |

- A ticket that fits more than one level gets the highest.
- **High risk:** the tests are always written from the acceptance criteria in a separate agent session that has not seen the implementation, also for a small change. A fresh subagent without access to the implementation counts as a separate session ([Who writes the tests](#who-writes-the-tests)).
- Risk decides how deep the review goes, not whether there is one: the author reads every changed file at every level.

### Sprints

Work is planned in two-week sprints that start on a Monday. Each sprint has one issue, *Sprint N*, created from the [sprint template](.github/ISSUE_TEMPLATE/6-sprint.yml). It holds the goal, the plan, the review and the retrospective, so the history of the project can be read sprint by sprint ([`sprint` label](https://github.com/Piotr-Gajewski/face-access-system/issues?q=label%3Asprint)).

1. **Planning (first day):** count the days actually available. An absence makes the plan smaller; it does not move the end of the sprint. Write the goal in one sentence and pick *Ready* tickets that serve it and fit the capacity, plus a few stretch tickets. Set the **Sprint** field of each ticket on the project board. Open the sprint issue with the goal, the capacity, the planned and the stretch tickets, and set its Sprint field too, so the goal shows on the board.
2. **During the sprint:** tickets follow the [workflow](#workflow). When the plan changes, say why in a comment on the sprint issue.
3. **Review (last day):** each unfinished ticket moves to the next sprint or back to the backlog, with one sentence why on the ticket. Fill in the review in the sprint issue (what was done, what was not and why, what can be shown) and the retrospective (what went well, what went badly, what to change), then close it.
4. **Release:** when `main` has changes since the last release, merge the release pull request ([Releases](#releases)).

A sprint issue is not a ticket: it has only the `sprint` label, no `area:`, `type:` or `risk:` label and no size, and the Definition of Ready and Done do not apply to it. Like every issue here, it contains no thesis text.

### Definition of Ready

A ticket can enter a sprint when:

- [ ] the goal is clear without asking anyone
- [ ] the acceptance criteria are specific and can be checked
- [ ] the size is S or M (an L ticket has been split)
- [ ] dependencies and blockers are known
- [ ] it has an `area:`, a `type:` and a [`risk:`](#risk) label

Acceptance criteria may be added, changed or removed during the work. The body of the issue always holds the current criteria: edit the body, and say why in a comment. A criterion that is only in a comment does not count, and the [AI reviewer](#ai-review) does not see it.

### Definition of Done

A ticket is done when:

- [ ] the acceptance criteria are met
- [ ] tests pass locally and in CI
- [ ] documentation or an ADR is updated, or neither is needed
- [ ] the change contains no secrets, biometric data, recordings, datasets or model weights with restricted licences
- [ ] the pull request is merged and the issue is closed
