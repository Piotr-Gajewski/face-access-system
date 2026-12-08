#!/usr/bin/env bash
# Tests for scripts/check-pr-title.sh. Run from the repository root:
#
#   bash scripts/tests/check-pr-title.test.sh
#
# Needs only bash and jq. Exits with 1 if any test fails.
set -uo pipefail

SCRIPT="scripts/check-pr-title.sh"
FAILED=0
PASSED=0

pass() { PASSED=$((PASSED+1)); }
fail() { printf 'FAIL: %s\n' "$1"; FAILED=$((FAILED+1)); }

# expect <exit code> <title>: runs the check with the title in PR_TITLE
expect() {
  local want="$1" title="$2" got
  PR_TITLE="$title" bash "$SCRIPT" >/dev/null 2>&1
  got=$?
  if [[ "$got" -eq "$want" ]]; then pass; else fail "title '$title': exit $got, expected $want"; fi
}

# --- valid titles ---
for type in $(bash "$SCRIPT" --list-types); do
  expect 0 "$type: a change"
done
expect 0 "feat(access-service): add audit log"
expect 0 "fix(web): handle an empty list"
expect 0 "ci(release2): pin the action"
expect 0 "feat!: drop the old protocol"
expect 0 "feat(api)!: drop the old protocol"
expect 0 "docs: explain \$(PR_TITLE) and \"quotes\" in titles"
expect 0 "chore(main): release 0.1.0"                       # title of a release-please pull request
expect 0 "ci: bump the github-actions group with 2 updates" # title of a Dependabot pull request

# --- invalid titles ---
expect 1 ""
expect 1 "add login page"
expect 1 "feature: add login page"
expect 1 "Feat: add login page"
expect 1 "FEAT: add login page"
expect 1 "feat add login page"
expect 1 "feat:add login page"
expect 1 "feat: "
expect 1 "feat:  two spaces"
expect 1 "feat():  empty scope"
expect 1 "feat(): empty scope"
expect 1 "feat(Web): upper-case scope"
expect 1 "feat(web app): space in scope"
expect 1 "feat (web): space before scope"
expect 1 "feat!(web): ! before scope"
expect 1 " feat: leading space"
expect 1 "wip: not done"
expect 1 "fixup! fix: something"
expect 1 "Revert \"feat: add login page\""          # GitHub's revert title; rename it to revert: ...

# --- untrusted text is data, not code ---
marker=$(mktemp -u)
expect 1 "\$(touch $marker)"
expect 1 "\`touch $marker\`"
expect 0 "feat: \$(touch $marker)"
if [[ -e "$marker" ]]; then fail "a command in the title was executed"; rm -f "$marker"; else pass; fi

# A newline in the title must not reach the output at the start of a line (workflow command).
out=$(PR_TITLE=$'bad title\n::warning::injected' bash "$SCRIPT" 2>&1)
if grep -q '^::warning::' <<<"$out"; then fail "a newline in the title started a workflow command"; else pass; fi

# --- arguments ---
bash "$SCRIPT" unexpected >/dev/null 2>&1
if [[ $? -eq 2 ]]; then pass; else fail "an unknown argument must exit with 2"; fi
if (unset PR_TITLE; bash "$SCRIPT" >/dev/null 2>&1); then fail "an unset PR_TITLE must fail"; else pass; fi

# --- the same types everywhere ---
want=$(bash "$SCRIPT" --list-types | sort | paste -sd' ')
same_types() {  # same_types <description> <types, one per line>
  local got; got=$(sort <<<"$2" | sed '/^$/d' | paste -sd' ')
  if [[ "$got" == "$want" ]]; then pass; else fail "$1 lists '$got', the script allows '$want'"; fi
}
# The backticks in the two patterns below are Markdown, not command substitution.
# shellcheck disable=SC2016
same_types ".github/pull_request_template.md" \
  "$(grep -m1 '^Allowed types:' .github/pull_request_template.md | grep -o '`[a-z]*`' | tr -d '`')"
# shellcheck disable=SC2016
same_types "CONTRIBUTING.md (Commits)" \
  "$(sed -n '/^## Commits$/,/^## /p' CONTRIBUTING.md | grep -o '^| `[a-z]*` |' | tr -d '|` ')"
same_types "release-please-config.json (changelog-sections)" \
  "$(jq -r '.["changelog-sections"][].type' release-please-config.json)"

echo "check-pr-title: $PASSED passed, $FAILED failed"
[[ $FAILED -eq 0 ]]
