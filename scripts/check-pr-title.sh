#!/usr/bin/env bash
# check-pr-title.sh - checks that a pull request title follows Conventional Commits.
#
#   PR_TITLE="feat(web): add login page" bash scripts/check-pr-title.sh
#   bash scripts/check-pr-title.sh --list-types   # print the allowed types, one per line
#
# Pull requests are squash-merged with the title as the commit message, and release-please reads
# that message to pick the next version and write the changelog (CONTRIBUTING.md, "Commits").
# The title comes from an environment variable, never as an argument or pasted into shell code,
# because it is text written by whoever opened the pull request.
set -euo pipefail

# Keep in step with CONTRIBUTING.md ("Commits"), .github/pull_request_template.md and
# changelog-sections in release-please-config.json; scripts/tests/check-pr-title.test.sh compares them.
TYPES=(feat fix docs chore refactor test ci build perf revert)

if [[ $# -eq 1 && "$1" == "--list-types" ]]; then
  printf '%s\n' "${TYPES[@]}"
  exit 0
elif [[ $# -gt 0 ]]; then
  echo "Usage: PR_TITLE=<title> bash scripts/check-pr-title.sh | bash scripts/check-pr-title.sh --list-types" >&2
  exit 2
fi

title="${PR_TITLE-}"
types_alt=$(IFS='|'; echo "${TYPES[*]}")
# type, optional (scope), optional ! for a breaking change, then ": " and a description
pattern="^(${types_alt})(\([a-z0-9-]+\))?!?: [^[:space:]]"

if [[ "$title" =~ $pattern ]]; then
  echo "Pull request title follows Conventional Commits."
  exit 0
fi

# Control characters are replaced before printing, so the title cannot start a new line that the
# runner would read as a workflow command (::...::).
echo "::error title=Pull request title::The title does not follow Conventional Commits (CONTRIBUTING.md, \"Commits\")."
printf 'Title:    %s\n' "${title//[[:cntrl:]]/?}"
echo "Expected: type(scope): description   (the scope and a ! before the colon are optional)"
echo "Types:    ${TYPES[*]}"
echo "Scope:    lower-case letters, digits and hyphens, e.g. feat(access-service): add audit log"
exit 1
