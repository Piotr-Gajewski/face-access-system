# Scripts

## check-pr-title.sh

Checks that a pull request title follows Conventional Commits ([CONTRIBUTING.md](../CONTRIBUTING.md#commits)). The `pr-title` workflow runs it on every pull request.

```sh
PR_TITLE="feat(web): add login page" bash scripts/check-pr-title.sh
bash scripts/check-pr-title.sh --list-types
bash scripts/tests/check-pr-title.test.sh   # tests; also run by the `script tests` CI job
```

The title is read from the `PR_TITLE` environment variable only. It is text from whoever opened the pull request, so the workflow never pastes it into shell code, where it could run as a command. Exit codes: 0 valid, 1 invalid, 2 wrong arguments.

The allowed types are in `TYPES` at the top of the script. The tests fail if the pull request template, the table in `CONTRIBUTING.md` or `changelog-sections` in `release-please-config.json` list different ones.

## format-ai-review.sh

Turns the JSON answer of the [AI review](../CONTRIBUTING.md#ai-review) into the Markdown of its pull request comment. [`ai-review.yml`](../.github/workflows/ai-review.yml) runs it; the JSON follows [`findings.schema.json`](../.github/ai-review/findings.schema.json).

```sh
REVIEW_JSON='{"summary":"...","checked":[],"criteria":[],"findings":[]}' CRITERIA_COUNT=0 \
  REPO=owner/repo HEAD_SHA=<full sha> RUN_URL=<url> MODEL=<model> bash scripts/format-ai-review.sh > comment.md
bash scripts/tests/format-ai-review.test.sh   # tests; also run by the `script tests` CI job
```

Every input comes through the environment: `REVIEW_JSON` (the review), `CRITERIA_COUNT` (the number of checkboxes in the linked issues, counted without the model), `REPO` (`owner/repo`), `HEAD_SHA` (the full commit SHA reviewed), `RUN_URL` (the workflow run) and `MODEL`. The review is text written by a model that has read the pull request, so it is never an argument or part of shell code, and the comment cannot mention people. The comment goes to standard output. Exit codes: 0 comment printed, 1 the JSON is not a valid review, 2 wrong usage (an argument, a missing variable, a malformed `CRITERIA_COUNT`, `REPO` or `HEAD_SHA`). How the verdicts on the acceptance criteria are grouped, limited and compared with the count is in the header of the script.

## lock-changes.sh

Lists the packages that changed between two versions of `uv.lock`: added, removed and changed, with versions and sources. The [AI review](../CONTRIBUTING.md#ai-review) gives the reviewer this list instead of the long, generated diff of the lock file, so its turns go to the code.

```sh
bash scripts/lock-changes.sh <base uv.lock> <head uv.lock>   # an empty file as the base: every package is added
bash scripts/tests/lock-changes.test.sh                      # tests; also run by the `script tests` CI job
```

The lock file is part of the pull request, so its text only goes into the output, with control characters replaced. Exit codes: 0 listed, 1 a file cannot be read, 2 wrong arguments.

## check-uv-line.sh

Checks that the `uv_build` bound in `[build-system] requires` of every workspace member is in the uv minor line of `required-version` in the root [`pyproject.toml`](../pyproject.toml), e.g. `>=0.13.12,<0.14.0` in the line of `>=0.13.12,<0.14`. uv itself stops when it is outside `required-version`, but it does not compare `uv_build` with it ([CONTRIBUTING.md](../CONTRIBUTING.md#dependency-updates)).

```sh
bash scripts/check-uv-line.sh                # this repository; also run by the `script tests` CI job
bash scripts/check-uv-line.sh <directory>    # another workspace root
bash scripts/tests/check-uv-line.test.sh     # tests; also run by the `script tests` CI job
```

Both specifiers must have the form `>=X.Y[.Z],<X.(Y+1)[.0]`. Exit codes: 0 every bound in the line, 1 a bound outside the line or a member without `uv_build`, 2 wrong arguments, a file that cannot be read or a `required-version` that is not one minor line.

## github-setup.sh

Describes the GitHub configuration of this repository as code: repository settings, GitHub Actions permissions, CodeQL code scanning, required Actions secrets (names only), the `main` ruleset with its required CI checks and code scanning results, labels, milestones and the [project board](https://github.com/users/Piotr-Gajewski/projects/2). The target state is at the top of the script; change it there, in a pull request, not in the GitHub interface.

| Command | Effect |
|---|---|
| `bash scripts/github-setup.sh --check` | Verifies the configuration. Changes nothing, including the `gh` token. |
| `bash scripts/github-setup.sh` | **Changes live settings** to the target state, then verifies them. Can be run many times. |

Any other argument is rejected before GitHub is called, so a mistyped `--check` cannot start the mode that changes settings.

| Exit code | Meaning |
|---|---|
| 0 | No errors. Items marked ● still need a look by hand. |
| 1 | Something differs from the target state (✘), or the run could not start or finish. |
| 2 | Unknown or too many arguments. |

### Requirements

- Bash 4.4 or newer and GNU coreutils, as in Ubuntu
- [`gh`](https://cli.github.com) logged in as the repository owner; tested with 2.105.0 (`gh auth status` must support `--no-refresh`)
- `jq`; tested with 1.7
- To change the script: `pre-commit run shellcheck --all-files` must pass. pre-commit brings its own pinned ShellCheck ([CONTRIBUTING.md](../CONTRIBUTING.md#local-checks)).

### Token scopes

| Scope | Used for |
|---|---|
| `repo` | settings, ruleset, names of Actions secrets, labels, milestones, issues |
| `project` | reading and changing the board |

`gh auth login` already grants `repo`, together with `read:org` and `gist`, which `gh` always requires. Add the other one with:

```
gh auth refresh -h github.com -s project
```

Without `project`, `--check` stops with an error that shows this command, and the mode that changes settings runs it (it opens a browser).

### Settings to make by hand

The API cannot set these. The script checks what it can read and marks the rest with ●.

| Where on the board | Setting | Checked by the script |
|---|---|---|
| ⋯ → Workflows | On: *Auto-add to project* (filter `is:issue is:open`), *Item added to project*, *Pull request linked to issue*, *Item closed*, *Item reopened*, *Pull request merged* | on/off only |
| ⋯ → Workflows | *Item added to project* sets Status to Backlog; *Pull request linked to issue* to In review; *Pull request merged* and *Item closed* to Done | no |
| ⋯ → Workflows | *Auto-archive items* off | no |
| View *Planning* | Group by Sprint | yes |
| View *Roadmap* | Group by Milestone | yes |
| View *Roadmap* | Date fields: Sprint start and end | no |
| Fields *Status* and *Size* | Options and their order, if they ever change | yes |

The script creates *Status* and *Size* when they are missing, but never overwrites their options. The API replaces all options and gives them new IDs: every item loses its value, and the workflows that set *Status* are switched off. Editing the options in the UI keeps their IDs.

If the board cannot be read during a run, the script stops instead of going on, because missing data would look like missing fields and they would be created again.

### Board workflows

Changing the board can switch its workflows off without a message. The script reads the state of every workflow before the first change and again at the end, and reports each one that was switched off or disappeared. Turn it on again by hand.

### CodeQL

The script turns on CodeQL [default setup](https://docs.github.com/en/code-security/code-scanning/enabling-code-scanning/configuring-default-setup-for-code-scanning) with the query suite in `CODEQL_QUERY_SUITE`. GitHub analyses the CodeQL languages it detects and is meant to add new ones by itself, but that can fail without notice, and it waits for GitHub's language detection, which can lag behind a merge. So the script adds the languages from `CODEQL_LANGUAGES` that are missing. It sends the languages already analysed together with the missing ones, so a language that GitHub added is never dropped. GitHub refuses a language that its language detection has not found yet (`One or more languages you selected are not present in the repository`, HTTP 422); the script then reports the error, and a later run adds the language.

`CODEQL_LANGUAGES` lists the languages that must be analysed. The check fails when one of them is missing; a run without `--check` adds it. A language that is analysed but not listed is marked with ●.

The script changes the setup only when its state or query suite differs from the target or a language is missing, because every change starts a setup run in the background, and GitHub refuses another change while one runs. During that run the API can already report the new state but no languages yet. So after a change, the script marks CodeQL with ● and shows the link to the run instead of checking it; run `--check` again when the run has finished.

### Pull requests from GitHub Actions

release-please opens the release pull request with the workflow token (`GITHUB_TOKEN`). GitHub allows this only when the repository setting *Allow GitHub Actions to create and approve pull requests* is on (`WORKFLOW_CAN_CREATE_AND_APPROVE_PRS`, the API field `can_approve_pull_request_reviews`). GitHub has no setting for creating pull requests alone.

So any workflow that is given `pull-requests: write` could also approve a pull request. In this repository that unlocks nothing: the ruleset requires no approvals, `ci` and `pr-title` must still pass, and only the owner merges. Only these jobs ask for `pull-requests: write`, and none of them runs a model: the release-please job and the `comment` and `remove label` jobs of the AI review, which only post a comment and remove a label ([CONTRIBUTING.md](../CONTRIBUTING.md#ai-review)). Every other job starts from `permissions: {}`. If the ruleset ever requires approvals, turn this setting off and give release-please a GitHub App token instead, so that no workflow, and the AI review least of all, can count as an approval.

The `ai-review` label requests another AI review of a pull request; the workflow removes it after the review ([CONTRIBUTING.md](../CONTRIBUTING.md#ai-review)).

The labels `autorelease: pending` and `autorelease: tagged` are in `LABELS` because release-please uses them to find its pull requests; without them, the check would report them as extra labels.

### Actions secrets and SonarQube Cloud

`REQUIRED_SECRETS` lists the GitHub Actions secrets that must exist. The API shows only their names, so the script checks that each one exists and never sets a value: secret values are not in the repository or in this script.

`SONAR_TOKEN` lets the `sonarqube` job in `ci.yml` send the analysis to SonarQube Cloud ([CONTRIBUTING.md](../CONTRIBUTING.md#code-quality)). SonarQube Cloud is outside GitHub, so the script cannot check its settings. Set it up once by hand:

1. Sign in to [SonarQube Cloud](https://sonarcloud.io) with GitHub and import the `Piotr-Gajewski` account as an organization. Install the SonarQube Cloud GitHub app only for this repository: it reports the quality gate on pull requests.
2. Choose the free plan for open source projects and create the project from this repository. The organization and project keys must match `sonar-project.properties`.
3. Turn off *Automatic Analysis* (Administration → Analysis Method). The analysis runs only from CI, and the scanner fails while automatic analysis is on.
4. Create a token (My Account → Security) and store it as a secret: `gh secret set SONAR_TOKEN`. The command asks for the value, so it does not end up in the shell history. Never save the token in a file.

If the token leaks, revoke it in SonarQube Cloud first, then create a new one and set the secret again.

`CLAUDE_CODE_OAUTH_TOKEN` lets the AI review in `ai-review.yml` use the owner's Claude subscription ([CONTRIBUTING.md](../CONTRIBUTING.md#ai-review)). Until it exists, the review job passes without reviewing. Set it up once:

1. On your own machine, run `claude setup-token` and sign in with the subscription account. It prints an OAuth token that is valid for one year and saves it nowhere ([Claude Code docs, Authentication](https://code.claude.com/docs/en/authentication)).
2. Store it as a secret: `gh secret set CLAUDE_CODE_OAUTH_TOKEN`, and paste the token when asked. Copy only the token, as one unbroken string: the terminal may wrap it over several lines, and a line break pasted into the secret makes Claude Code reject it at once. Never save it in a file.

Reviews run on that subscription, not on API billing. The token is not an API key, so it is not managed in the Claude Console. Create a new one before the year is over; once it expires, the review job fails until the secret is set again.

If the token leaks: deleting the secret does not revoke it. Revoke it at [claude.ai/settings/claude-code](https://claude.ai/settings/claude-code) (the address `claude setup-token` prints; seen 2026-12-09), then create a new token and set the secret again. Revoke a replaced token there too.

### Required CI checks

`REQUIRED_CHECKS` lists the jobs that must pass before a pull request can be merged:

- `ci` summarises the jobs of `ci.yml` in its `needs` ([CONTRIBUTING.md](../CONTRIBUTING.md#continuous-integration)), so a new CI job needs no change here. The SonarQube Cloud quality gate is required through it ([CONTRIBUTING.md](../CONTRIBUTING.md#code-quality)).
- `pr-title` checks the pull request title ([CONTRIBUTING.md](../CONTRIBUTING.md#commits)). It is a workflow of its own because it also runs when the title is edited, and that must not re-run all of CI.

Each check must be reported by the GitHub Actions app (`CHECKS_APP_ID`), so no other token can mark it as passed.

The script writes the checks into a new ruleset and into the existing one. In the existing ruleset it replaces only the `required_status_checks` and `code_scanning` rules and sends all other rules back unchanged, so the result does not depend on whether the API merges the list of rules or replaces it.

Add a job to `REQUIRED_CHECKS` only after it has run at least once in a pull request. A required check that has never reported blocks every pull request.

### Code scanning results

The ruleset rule `code_scanning` blocks merging while the CodeQL analysis of the pull request is still running, and when it finds alerts at or above the levels in `CODE_SCANNING_ALERTS` (`errors`) and `CODE_SCANNING_SECURITY_ALERTS` (`high_or_higher`). A tool that has no results for the pull request also blocks merging, so the rule was added only after CodeQL had reported on pull requests, including the release pull request of release-please. The script writes the rule like the required checks: into a new ruleset, and in place of the old `code_scanning` rule in the existing one.
