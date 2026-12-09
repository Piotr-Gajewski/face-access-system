#!/usr/bin/env bash
# Tests for scripts/format-ai-review.sh. Run from the repository root:
#
#   bash scripts/tests/format-ai-review.test.sh
#
# Needs only bash and jq. Exits with 1 if any test fails.
set -uo pipefail

SCRIPT="scripts/format-ai-review.sh"
FAILED=0
PASSED=0

pass() { PASSED=$((PASSED+1)); }
fail() { printf 'FAIL: %s\n' "$1"; FAILED=$((FAILED+1)); }

export REPO="Piotr-Gajewski/face-access-system"
export HEAD_SHA="0123456789abcdef0123456789abcdef01234567"
export RUN_URL="https://github.com/Piotr-Gajewski/face-access-system/actions/runs/1"
export MODEL="claude-sonnet-5-5"

# finding <severity> <title> [file] [line]: one finding as JSON
finding() {
  jq -nc --arg s "$1" --arg t "$2" --arg f "${3-}" --argjson l "${4-0}" \
    '{severity: $s, category: "bug", title: $t, file: $f, line: $l, explanation: "why", suggestion: "fix"}'
}
# review <findings as a JSON array>: a review with a fixed summary and checked list
review() {
  jq -nc --argjson f "$1" '{summary: "Adds a script.", checked: ["the script", "its tests"], missing_criteria: [], findings: $f}'
}

OUT=""
CODE=0
# run <json>: runs the script, keeps stdout in OUT and the exit code in CODE
run() { OUT=$(REVIEW_JSON="$1" bash "$SCRIPT" 2>/dev/null); CODE=$?; }

expect_code() {  # expect_code <want> <description>
  if [[ "$CODE" -eq "$1" ]]; then pass; else fail "$2: exit $CODE, expected $1"; fi
}
expect_out() {   # expect_out <fixed string> <description>
  if grep -qF -- "$1" <<<"$OUT"; then pass; else fail "$2: output lacks '$1'"; fi
}
expect_no_out() {  # expect_no_out <fixed string> <description>
  if grep -qF -- "$1" <<<"$OUT"; then fail "$2: output contains '$1'"; else pass; fi
}

# --- no findings ---
run "$(review '[]')"
expect_code 0 "no findings"
expect_out "## AI review (advisory)" "no findings"
expect_out "Adds a script." "no findings"
expect_out "**No findings.**" "no findings"
expect_out "- the script" "no findings: what was checked"
expect_out "claude-sonnet-5-5 of 0123456" "no findings: footer"

run '{"summary": "Fine.", "checked": [], "missing_criteria": [], "findings": []}'
expect_code 0 "empty checked list"
expect_out "- (not stated)" "empty checked list"
expect_no_out "Not covered by this change" "no missing criteria, no section"

# --- acceptance criteria the change does not cover ---
run '{"summary": "s", "checked": [], "missing_criteria": ["#13: a comment after five reviews", "#13: thanks @someone"], "findings": []}'
expect_code 0 "missing criteria"
expect_out "### Not covered by this change" "missing criteria"
expect_out "- #13: a comment after five reviews" "missing criteria"
expect_no_out "@someone" "a mention in a missing criterion"
expect_out "**No findings.**" "missing criteria are not findings"

criteria=$(for i in $(seq 1 12); do echo "#1: criterion $i"; done | jq -Rsc 'split("\n") | map(select(. != ""))')
run "$(jq -nc --argjson c "$criteria" '{summary: "s", checked: [], missing_criteria: $c, findings: []}')"
expect_out "criterion 10" "ten missing criteria are shown"
expect_no_out "criterion 11" "more than ten missing criteria are cut"

# --- findings, sorted by severity ---
f1=$(finding idea "An idea")
f2=$(finding blocking "A blocker" ".github/workflows/ai-review.yml" 12)
f3=$(finding should-fix "Worth fixing" "scripts/format-ai-review.sh" 0)
run "$(review "[$f1,$f2,$f3]")"
expect_code 0 "three findings"
expect_out "**Findings:** 1 blocking · 1 should fix · 1 for later" "three findings: counts"
order=$(grep -nE '^### ' <<<"$OUT" | cut -d: -f2- | paste -sd'|')
if [[ "$order" == "### 🔴 Blocking|### 🟠 Should fix|### 💡 Idea for later" ]]; then pass; else fail "sections in wrong order: $order"; fi
expect_out "[\`.github/workflows/ai-review.yml:12\`](https://github.com/$REPO/blob/$HEAD_SHA/.github/workflows/ai-review.yml#L12)" "link to a line"
expect_out "[\`scripts/format-ai-review.sh\`](https://github.com/$REPO/blob/$HEAD_SHA/scripts/format-ai-review.sh)" "link to a file without a line"
expect_out "**Suggestion:** fix" "suggestion"

# Two findings of the same severity keep the order the reviewer gave them.
run "$(review "[$(finding should-fix First),$(finding should-fix Second)]")"
first=$(grep -n 'First' <<<"$OUT" | cut -d: -f1)
second=$(grep -n 'Second' <<<"$OUT" | cut -d: -f1)
if [[ -n "$first" && -n "$second" && "$first" -lt "$second" ]]; then pass; else fail "order within a severity changed"; fi

# --- limits ---
many=$(for i in $(seq 1 16); do finding idea "Idea $i"; done | jq -sc '.')
run "$(review "$many")"
expect_code 0 "16 findings"
expect_out "Only the first 15 of 16 findings are shown." "16 findings"
expect_no_out "Idea 16" "16 findings"

long=$(printf 'x%.0s' $(seq 1 5000))
run "$(jq -nc --arg e "$long" '{summary: "s", checked: [], missing_criteria: [], findings: [{severity: "idea", category: "docs", title: "t", file: "", line: 0, explanation: $e, suggestion: "s"}]}')"
expect_code 0 "long explanation"
if [[ ${#OUT} -lt 4000 ]]; then pass; else fail "long explanation not shortened: ${#OUT} characters"; fi

# --- untrusted text is data ---
run '{"summary": "Thanks @Piotr-Gajewski and @org/team", "checked": [], "missing_criteria": [], "findings": []}'
expect_no_out "@Piotr-Gajewski" "a mention would notify someone"
expect_no_out "@org/team" "a team mention would notify a team"

run "$(review "[$(finding blocking "Bad path" "../../etc/passwd" 3)]")"
expect_no_out "](https://github.com/$REPO/blob/$HEAD_SHA/../" "a path with .. must not be a link"
expect_out "\`../../etc/passwd\` · bug" "a path with .. is shown as text"

run "$(review "[$(finding blocking "Odd path" 'a`b c.md' 1)]")"
expect_out "\`ab c.md\` · bug" "backticks are removed from a path shown as text"

run "$(review "[$(finding blocking $'Title\nwith a newline')]")"
expect_out "**Title with a newline**" "a newline in a title"

run "$(jq -nc '{summary: "red \u001b[31mtext", checked: [], missing_criteria: [], findings: []}')"
expect_out "red [31mtext" "control characters are removed"

marker=$(mktemp -u)
run "$(review "[$(finding blocking "\$(touch $marker)" "\`touch $marker\`")]")"
expect_code 0 "command substitution in text"
if [[ -e "$marker" ]]; then fail "a command in the review was executed"; rm -f "$marker"; else pass; fi

# --- invalid reviews ---
run 'not json'
expect_code 1 "not JSON"
run '[]'
expect_code 1 "an array"
run '{"checked": [], "findings": []}'
expect_code 1 "no summary"
run '{"summary": "s", "missing_criteria": [], "findings": []}'
expect_code 1 "no checked list"
run '{"summary": "s", "checked": [1], "missing_criteria": [], "findings": []}'
expect_code 1 "checked is not text"
run '{"summary": "s", "checked": [], "findings": []}'
expect_code 1 "no missing_criteria"
run '{"summary": "s", "checked": [], "missing_criteria": [{"text": "x"}], "findings": []}'
expect_code 1 "missing_criteria is not text"
run "$(review "[$(finding critical "Unknown severity")]")"
expect_code 1 "unknown severity"
run "$(review "[$(finding idea "Negative line" "a.md" -1)]")"
expect_code 1 "negative line"
run "$(review "[$(finding idea "Fractional line" "a.md" 1.5)]")"
expect_code 1 "fractional line"
run "$(review '[{"severity": "idea", "title": "t"}]')"
expect_code 1 "finding without fields"
if [[ -z "$OUT" ]]; then pass; else fail "an invalid review must print no comment"; fi

# --- arguments and environment ---
REVIEW_JSON="$(review '[]')" bash "$SCRIPT" unexpected >/dev/null 2>&1
if [[ $? -eq 2 ]]; then pass; else fail "an argument must exit with 2"; fi
(unset REVIEW_JSON; bash "$SCRIPT" >/dev/null 2>&1)
if [[ $? -eq 2 ]]; then pass; else fail "an unset REVIEW_JSON must exit with 2"; fi
REVIEW_JSON="$(review '[]')" HEAD_SHA="main" bash "$SCRIPT" >/dev/null 2>&1
if [[ $? -eq 2 ]]; then pass; else fail "HEAD_SHA that is not a full SHA must exit with 2"; fi
REVIEW_JSON="$(review '[]')" REPO="owner/repo/extra" bash "$SCRIPT" >/dev/null 2>&1
if [[ $? -eq 2 ]]; then pass; else fail "REPO that is not owner/repo must exit with 2"; fi

# --- the schema and the script agree ---
SCHEMA=".github/ai-review/findings.schema.json"
schema_severities=$(jq -r '.properties.findings.items.properties.severity.enum | sort | join(" ")' "$SCHEMA")
if [[ "$schema_severities" == "blocking idea should-fix" ]]; then pass; else fail "schema severities are '$schema_severities'"; fi

schema_required=$(jq -r '.required | sort | join(" ")' "$SCHEMA")
if [[ "$schema_required" == "checked findings missing_criteria summary" ]]; then pass; else fail "schema requires '$schema_required', the script checks 'checked findings missing_criteria summary'"; fi

# Every category of the schema is accepted, and one outside it is not.
for category in $(jq -r '.properties.findings.items.properties.category.enum[]' "$SCHEMA"); do
  run "$(review "[$(finding idea "A finding" "a.md" 1 | jq -c --arg c "$category" '.category = $c')]")"
  if [[ "$CODE" -eq 0 ]] && grep -qF -- "· $category" <<<"$OUT"; then pass; else fail "schema category '$category' not accepted"; fi
done
run "$(review "[$(finding idea "A finding" | jq -c '.category = "style"')]")"
expect_code 1 "a category outside the schema"
for category in performance research; do
  if jq -e --arg c "$category" '.properties.findings.items.properties.category.enum | index($c)' "$SCHEMA" >/dev/null; then pass; else fail "schema lacks the category '$category'"; fi
done

printf 'format-ai-review: %d passed, %d failed\n' "$PASSED" "$FAILED"
[[ "$FAILED" -eq 0 ]]
