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
export CRITERIA_COUNT=0

# finding <severity> <title> [file] [line]: one finding as JSON
finding() {
  jq -nc --arg s "$1" --arg t "$2" --arg f "${3-}" --argjson l "${4-0}" \
    '{severity: $s, category: "bug", title: $t, file: $f, line: $l, explanation: "why", suggestion: "fix"}'
}
# review <findings as a JSON array>: a review with a fixed summary and checked list
review() {
  jq -nc --argjson f "$1" '{summary: "Adds a script.", checked: ["the script", "its tests"], criteria: [], findings: $f}'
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

run '{"summary": "Fine.", "checked": [], "criteria": [], "findings": []}'
expect_code 0 "empty checked list"
expect_out "- (not stated)" "empty checked list"
expect_no_out "Acceptance criteria" "no criteria and no checkboxes, no section"

# --- acceptance criteria: one verdict for each ---

# criterion <verdict> <text> [left_for_later] [file] [line] [note] [issue]: one verdict as JSON
criterion() {
  jq -nc --arg v "$1" --arg c "$2" --argjson later "${3-false}" --arg f "${4-}" --argjson l "${5-0}" \
    --arg n "${6-a note}" --argjson i "${7-13}" \
    '{issue: $i, criterion: $c, verdict: $v, left_for_later: $later, file: $f, line: $l, note: $n}'
}
# numbered <verdict> <from> <to>: verdicts for the criteria "criterion <n>.", with a file and a line
numbered() {
  jq -nc --arg v "$1" --argjson from "$2" --argjson to "$3" \
    'range($from; $to + 1) | {issue: 13, criterion: "criterion \(.).", verdict: $v, left_for_later: false, file: "a.md", line: 1, note: "n"}'
}
# run_criteria <CRITERIA_COUNT> <verdict>...: a review without findings that has these verdicts
run_criteria() {
  local count="$1" json
  shift
  json=$(printf '%s\n' "$@" | jq -sc '{summary: "s", checked: [], criteria: ., findings: []}')
  OUT=$(CRITERIA_COUNT="$count" REVIEW_JSON="$json" bash "$SCRIPT" 2>/dev/null); CODE=$?
}

# The lines of the section, without its heading and without blank lines.
section() {
  awk '/^### Acceptance criteria$/ { on = 1; next }
       /^### / || /What was checked/ || /^---$/ { on = 0 }
       on && NF' <<<"$OUT"
}
# The lines of the section that a reader sees without a click, and those inside <details>.
visible() { section | awk '/<details/ { hidden = 1 } !hidden { print } /<\/details>/ { hidden = 0 }'; }
collapsed() { section | awk '/<details/ { hidden = 1 } hidden { print } /<\/details>/ { hidden = 0 }'; }
items() { grep -E '^- ' || true; }

expect_equal() {  # expect_equal <want> <got> <description>
  if [[ "$2" == "$1" ]]; then pass; else fail "$3: got '$2', expected '$1'"; fi
}
expect_item() {  # expect_item <whole line> <description>: a list item of the section, exactly
  if grep -qxF -- "$1" <<<"$(section)"; then pass; else fail "$2: no item '$1' in '$(section | items)'"; fi
}
expect_visible() {  # expect_visible <fixed string> <description>
  if grep -qF -- "$1" <<<"$(visible)"; then pass; else fail "$2: '$1' is not visible without a click"; fi
}

BLOB="https://github.com/$REPO/blob/$HEAD_SHA"

# All groups, given in an order that is not the order of the groups.
run_criteria 7 \
  "$(criterion met "met one" false "src/a.py" 5 "test_a checks it" 13)" \
  "$(criterion not-met "later one" true "" 0 "left for #14" 13)" \
  "$(criterion met "unproven one" false "" 0 "looks fine" 14)" \
  "$(criterion cannot-judge "unclear one" false "" 0 "needs a run" 14)" \
  "$(criterion met "met two" false "src/b.py" 6 "test_b checks it" 14)" \
  "$(criterion not-met "missed one" false "src/a.py" 12 "no test" 13)" \
  "$(criterion not-met "missed two" false "" 0 "nothing found" 14)"
expect_code 0 "all groups"
expect_out "### Acceptance criteria" "all groups"
expect_out "**No findings.**" "criteria are not findings"
expect_equal "**2 not met · 1 cannot be judged · 1 met, no evidence given · 1 left for later · 2 met**" \
  "$(section | head -n 1)" "all groups: the sizes come first"
expect_equal "- **Not met** · #13 missed one · [\`src/a.py:12\`]($BLOB/src/a.py#L12): no test
- **Not met** · #14 missed two: nothing found
- **Cannot be judged** · #14 unclear one: needs a run
- **Met, no evidence given** · #14 unproven one: looks fine
- **Left for later** · #13 later one: left for #14" "$(visible | items)" "all groups: visible items and their order"
expect_equal "- **Met** · #13 met one · [\`src/a.py:5\`]($BLOB/src/a.py#L5): test_a checks it
- **Met** · #14 met two · [\`src/b.py:6\`]($BLOB/src/b.py#L6): test_b checks it" \
  "$(collapsed | items)" "all groups: collapsed items and their order"
expect_out "<summary>Met (2)</summary>" "all groups: summary of the collapsed group"
expect_no_out "may be missing" "all groups: as many verdicts as checkboxes"
expect_no_out "not shown" "all groups: nothing is cut"
# GitHub renders Markdown inside <details> only after a blank line.
before=$(grep -B1 -F -- "- **Met** · #13 met one" <<<"$OUT" | head -n 1)
expect_equal "" "$before" "a blank line before the collapsed list"

# Each group alone: only its own size is given.
run_criteria 1 "$(criterion not-met "c")"
expect_equal "**1 not met**" "$(section | head -n 1)" "only not met"
expect_no_out "<summary>Met" "only not met: no collapsed group"
run_criteria 1 "$(criterion cannot-judge "c")"
expect_equal "**1 cannot be judged**" "$(section | head -n 1)" "only cannot be judged"
run_criteria 1 "$(criterion met "c")"
expect_equal "**1 met, no evidence given**" "$(section | head -n 1)" "only met without evidence"
run_criteria 1 "$(criterion not-met "c" true)"
expect_equal "**1 left for later**" "$(section | head -n 1)" "only left for later"

# Everything met, as many as the twelve criteria of #27: one visible line.
mapfile -t twelve < <(numbered met 1 12)
run_criteria 12 "${twelve[@]}"
expect_code 0 "everything met"
expect_equal "**12 met**" "$(visible)" "everything met: only the sizes are visible"
expect_out "<summary>Met (12)</summary>" "everything met"
if grep -qE '<details[^>]*open' <<<"$OUT"; then fail "everything met: the group is open from the start"; else pass; fi
expect_equal 12 "$(collapsed | items | wc -l)" "everything met: no criterion is dropped"

# --- acceptance criteria: evidence and reasons ---
run_criteria 1 "$(criterion met "c" false "a.md" 1 "n")"
expect_equal "- **Met** · #13 c · [\`a.md:1\`]($BLOB/a.md#L1): n" "$(collapsed | items)" "met on line 1 has evidence"
run_criteria 1 "$(criterion met "c" false "a.md" 0 "n")"
expect_code 0 "met without a line is still posted"
expect_equal "- **Met, no evidence given** · #13 c · [\`a.md\`]($BLOB/a.md): n" "$(visible | items)" "met without a line"
run_criteria 1 "$(criterion met "c" false "" 7 "n")"
expect_code 0 "met without a file is still posted"
expect_equal "- **Met, no evidence given** · #13 c: n" "$(visible | items)" "met without a file"
run_criteria 1 "$(criterion met "c" false $' \t\n' 7 "n")"
expect_equal "- **Met, no evidence given** · #13 c: n" "$(visible | items)" "met with a file of whitespace"

for blank in "" $' \t\n '; do
  run_criteria 5 \
    "$(criterion not-met "a" false "" 0 "$blank")" "$(criterion cannot-judge "b" false "" 0 "$blank")" \
    "$(criterion met "c" false "" 0 "$blank")" "$(criterion not-met "d" true "" 0 "$blank")" \
    "$(criterion met "e" false "a.md" 1 "$blank")"
  expect_code 0 "a blank note is still posted"
  expect_item "- **Not met** · #13 a: no reason given" "a blank note"
  expect_item "- **Cannot be judged** · #13 b: no reason given" "a blank note"
  expect_item "- **Met, no evidence given** · #13 c" "a blank note"
  expect_item "- **Left for later** · #13 d: no reason given" "a blank note"
  expect_item "- **Met** · #13 e · [\`a.md:1\`]($BLOB/a.md#L1)" "a blank note"

  run_criteria 1 "$(criterion not-met "$blank" false "" 0 "n")"
  expect_code 0 "a blank criterion is still posted"
  expect_item "- **Not met** · #13 (not stated): n" "a blank criterion"
done

# --- acceptance criteria: left for later or forgotten ---
# left_for_later counts only with not-met.
run_criteria 3 "$(criterion met "a" true "a.md" 1 "n")" "$(criterion met "b" true "" 0 "n")" "$(criterion cannot-judge "c" true "" 0 "n")"
expect_code 0 "left_for_later with another verdict"
expect_equal "**1 cannot be judged · 1 met, no evidence given · 1 met**" "$(section | head -n 1)" "left_for_later with another verdict"
expect_no_out "Left for later" "left_for_later with another verdict"

# --- acceptance criteria: none is dropped silently ---
mapfile -t verdicts < <(numbered not-met 1 30)
run_criteria 30 "${verdicts[@]}"
expect_equal 30 "$(visible | items | wc -l)" "30 criteria are all shown"
expect_no_out "not shown" "30 criteria"

mapfile -t verdicts < <(numbered not-met 1 31)
run_criteria 31 "${verdicts[@]}"
expect_code 0 "31 criteria"
expect_equal "**31 not met**" "$(section | head -n 1)" "31 criteria: the size counts the one that is not shown"
expect_equal 30 "$(visible | items | wc -l)" "31 criteria: 30 are shown"
expect_visible "Only 30 of 31 criteria are shown; 1 " "31 criteria"
expect_out "criterion 30." "31 criteria: the first ones are shown"
expect_no_out "criterion 31." "31 criteria: the last one is not shown"

# The limit applies in the order of the groups: what is not met is never cut in favour of what is met.
mapfile -t verdicts < <(numbered met 1 31; numbered not-met 32 34)
run_criteria 34 "${verdicts[@]}"
expect_visible "Only 30 of 34 criteria are shown; 4 are not shown." "34 criteria"
expect_equal "**3 not met · 31 met**" "$(section | head -n 1)" "34 criteria: sizes with those not shown"
expect_equal 3 "$(visible | items | wc -l)" "34 criteria: all that are not met are shown"
expect_out "<summary>Met (27)</summary>" "34 criteria: the summary counts what it shows"
expect_equal 27 "$(collapsed | items | wc -l)" "34 criteria: the rest of the 30 are met"
expect_out "criterion 27." "34 criteria"
expect_no_out "criterion 28." "34 criteria"
expect_no_out "may be missing" "34 criteria: a verdict that is not shown is not missing"

run_criteria 36 "${verdicts[@]}"
expect_visible "Only 30 of 34 criteria are shown; 4 are not shown." "34 verdicts for 36 checkboxes"
expect_visible "The linked issues have 36 checkboxes, but the review gives 34 verdicts: 2 may be missing." "34 verdicts for 36 checkboxes"

# A whole group beyond the limit still has its size.
mapfile -t verdicts < <(numbered met 1 2; numbered not-met 3 34)
run_criteria 34 "${verdicts[@]}"
expect_equal "**32 not met · 2 met**" "$(section | head -n 1)" "met is beyond the limit: sizes"
expect_equal 30 "$(section | items | wc -l)" "met is beyond the limit: 30 are shown"
expect_no_out "- **Met**" "met is beyond the limit"

# --- acceptance criteria: fewer verdicts than checkboxes ---
mapfile -t verdicts < <(numbered met 1 11)
run_criteria 13 "${verdicts[@]}"
expect_code 0 "11 verdicts for 13 checkboxes"
expect_visible "The linked issues have 13 checkboxes, but the review gives 11 verdicts: 2 may be missing." "11 verdicts for 13 checkboxes"
expect_equal "**11 met**" "$(section | head -n 1)" "11 verdicts for 13 checkboxes: the sizes still come first"
run_criteria 12 "${verdicts[@]}"
expect_visible "The linked issues have 12 checkboxes, but the review gives 11 verdicts: 1 may be missing." "one verdict fewer"
run_criteria 11 "${verdicts[@]}"
expect_code 0 "as many verdicts as checkboxes"
expect_no_out "may be missing" "as many verdicts as checkboxes"
run_criteria 10 "${verdicts[@]}"
expect_code 0 "more verdicts than checkboxes"
expect_no_out "may be missing" "more verdicts than checkboxes"
expect_equal 11 "$(collapsed | items | wc -l)" "more verdicts than checkboxes: all are shown"
run_criteria 0 "${verdicts[@]}"
expect_equal "**11 met**" "$(section | head -n 1)" "verdicts without checkboxes have a section"
expect_no_out "may be missing" "verdicts without checkboxes"

run_criteria 13
expect_code 0 "no verdicts for 13 checkboxes"
expect_out "### Acceptance criteria" "no verdicts for 13 checkboxes"
expect_equal "The linked issues have 13 checkboxes, but the review gives 0 verdicts: 13 may be missing." \
  "$(visible)" "no verdicts for 13 checkboxes: nothing else in the section"
run_criteria 9999
expect_code 0 "CRITERIA_COUNT=9999"
expect_visible "have 9999 checkboxes, but the review gives 0 verdicts: 9999 may be missing." "CRITERIA_COUNT=9999"
run_criteria 0
expect_code 0 "no verdicts and no checkboxes"
expect_no_out "Acceptance criteria" "no verdicts and no checkboxes"
expect_no_out "may be missing" "no verdicts and no checkboxes"

# --- acceptance criteria: the text is limited and untrusted ---
z300=$(printf 'Z%.0s' $(seq 1 300))
z500=$(printf 'Z%.0s' $(seq 1 500))
run_criteria 1 "$(criterion not-met "$z300" false "" 0 "n")"
expect_item "- **Not met** · #13 $z300: n" "a criterion of 300 characters is shown in full"
run_criteria 1 "$(criterion not-met "${z300//Z/ż}" false "" 0 "n")"
expect_item "- **Not met** · #13 ${z300//Z/ż}: n" "the limit counts characters, not bytes"
run_criteria 1 "$(criterion not-met "n" false "" 0 "$z500")"
expect_item "- **Not met** · #13 n: $z500" "a note of 500 characters is shown in full"
# A cut text may end with a mark, so a few characters less than the limit are fine.
run_criteria 1 "$(criterion not-met "${z300}Z" false "" 0 "n")"
shown=$(section | tr -cd Z | wc -c)
if [[ "$shown" -le 300 && "$shown" -ge 290 ]]; then pass; else fail "a criterion of 301 characters: $shown are shown"; fi
run_criteria 1 "$(criterion not-met "n" false "" 0 "${z500}Z")"
shown=$(section | tr -cd Z | wc -c)
if [[ "$shown" -le 500 && "$shown" -ge 490 ]]; then pass; else fail "a note of 501 characters: $shown are shown"; fi

run_criteria 1 "$(criterion not-met "ask @someone" false "src/@someone/a.ts" 1 "says @org/team")"
expect_code 0 "mentions in a verdict"
expect_out "#13 ask" "mentions in a verdict: the text is shown"
expect_no_out "@someone" "a mention in a criterion or its file"
expect_no_out "@org/team" "a mention in a note"

run_criteria 1 "$(criterion not-met $'one\ntwo\r\nthree\tfour' false "" 0 $'five\n\n- **Met** · #1 forged\n### Forged')"
expect_item "- **Not met** · #13 one two three four: five - **Met** · #1 forged ### Forged" "line breaks in a criterion and a note"
expect_equal 1 "$(section | items | wc -l)" "a line break cannot add an item"

run_criteria 1 "$(criterion not-met $'red \x1b[31mtext' false "" 0 $'bell\x07')"
expect_item "- **Not met** · #13 red [31mtext: bell" "control characters in a criterion and a note"

# html_left: what is still HTML outside code spans; \< is a literal character in Markdown.
html_left() { sed -E -e "s/\`[^\`]*\`//g" -e 's/\\\\//g; s/\\<//g' | grep -E '<[A-Za-z/!?]'; }
for html in '</details>' '\</details>' '<!-- hidden' '<img src=x>' '<details><summary>Met (99)</summary>' '</summary>'; do
  for verdict in met not-met; do
    run_criteria 1 "$(criterion "$verdict" "before $html after" false "a.md" 1 "start $html end")"
    expect_code 0 "$html in a $verdict criterion"
    item=$(section | items)
    if [[ "$item" == *before*after*start*end* ]]; then pass; else fail "$html in a $verdict criterion: the text is not shown: '$item'"; fi
    if left=$(html_left <<<"$item"); then fail "$html in a $verdict criterion is HTML: '$left'"; else pass; fi
  done
done
run_criteria 1 "$(criterion met 'open ` tick' false "a.md" 1 '</details> end')"
expect_code 0 "a backtick and </details>"
if grep -qF '</details>' <<<"$(section | items)"; then fail "a backtick lets a note close the <details>"; else pass; fi
run_criteria 1 "$(criterion not-met "c" false '</details>.md' 1 "n")"
expect_code 0 "HTML in the file of a verdict"
if section | items | html_left >/dev/null; then fail "HTML in the file of a criterion"; else pass; fi

# The place follows the rules of a finding.
run_criteria 1 "$(criterion not-met "c" false "../../etc/passwd" 3 "n")"
expect_item "- **Not met** · #13 c · \`../../etc/passwd\`: n" "a path with .. in a verdict is not a link"
run_criteria 1 "$(criterion met "c" false 'a`b c.md' 1 "n")"
expect_item "- **Met** · #13 c · \`ab c.md\`: n" "an odd path in a verdict"

marker=$(mktemp -u)
run_criteria 1 "$(criterion not-met "\$(touch $marker)" false "\`touch $marker\`" 1 "\`touch $marker\` \$(touch $marker)")"
expect_code 0 "command substitution in a verdict"
if [[ -e "$marker" ]]; then fail "a command in a verdict was executed"; rm -f "$marker"; else pass; fi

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
run "$(jq -nc --arg e "$long" '{summary: "s", checked: [], criteria: [], findings: [{severity: "idea", category: "docs", title: "t", file: "", line: 0, explanation: $e, suggestion: "s"}]}')"
expect_code 0 "long explanation"
if [[ ${#OUT} -lt 4000 ]]; then pass; else fail "long explanation not shortened: ${#OUT} characters"; fi

# --- untrusted text is data ---
run '{"summary": "Thanks @Piotr-Gajewski and @org/team", "checked": [], "criteria": [], "findings": []}'
expect_no_out "@Piotr-Gajewski" "a mention would notify someone"
expect_no_out "@org/team" "a team mention would notify a team"

run "$(review "[$(finding blocking "Bad path" "../../etc/passwd" 3)]")"
expect_no_out "](https://github.com/$REPO/blob/$HEAD_SHA/../" "a path with .. must not be a link"
expect_out "\`../../etc/passwd\` · bug" "a path with .. is shown as text"

run "$(review "[$(finding blocking "Odd path" 'a`b c.md' 1)]")"
expect_out "\`ab c.md\` · bug" "backticks are removed from a path shown as text"

run "$(review "[$(finding blocking $'Title\nwith a newline')]")"
expect_out "**Title with a newline**" "a newline in a title"

run "$(jq -nc '{summary: "red \u001b[31mtext", checked: [], criteria: [], findings: []}')"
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
run '{"checked": [], "criteria": [], "findings": []}'
expect_code 1 "no summary"
run '{"summary": "s", "criteria": [], "findings": []}'
expect_code 1 "no checked list"
run '{"summary": "s", "checked": [1], "criteria": [], "findings": []}'
expect_code 1 "checked is not text"
run "$(review "[$(finding critical "Unknown severity")]")"
expect_code 1 "unknown severity"
run "$(review "[$(finding idea "Negative line" "a.md" -1)]")"
expect_code 1 "negative line"
run "$(review "[$(finding idea "Fractional line" "a.md" 1.5)]")"
expect_code 1 "fractional line"
run "$(review '[{"severity": "idea", "title": "t"}]')"
expect_code 1 "finding without fields"
if [[ -z "$OUT" ]]; then pass; else fail "an invalid review must print no comment"; fi


# --- invalid verdicts ---
# expect_invalid <criteria as JSON> <description>: exit 1 and no comment
expect_invalid() {
  run "$(jq -nc --argjson c "$1" '{summary: "s", checked: [], criteria: $c, findings: []}')"
  expect_code 1 "$2"
  if [[ -z "$OUT" ]]; then pass; else fail "$2: a comment was printed"; fi
}
valid_criterion=$(criterion met "c" false "a.md" 1 "n")
# The base of the cases below is valid, so each of them fails for its own reason.
run_criteria 1 "$valid_criterion"
expect_code 0 "a valid verdict"
run_criteria 1 "$(jq -c '.issue = 1' <<<"$valid_criterion")"
expect_code 0 "issue 1"

run '{"summary": "s", "checked": [], "findings": []}'
expect_code 1 "no criteria"
expect_invalid 'null' "criteria is null"
expect_invalid '{}' "criteria is an object"
expect_invalid '"met"' "criteria is text"
expect_invalid '["#13: a criterion"]' "a verdict is text"
expect_invalid '[null]' "a verdict is null"
# One bad verdict after a good one is enough.
while IFS='|' read -r change description; do
  expect_invalid "$(jq -c "[., ($change)]" <<<"$valid_criterion")" "$description"
done <<'CASES'
.verdict = "partly"|an unknown verdict
.verdict = "Met"|a verdict in another case
.verdict = ""|an empty verdict
.verdict = null|a verdict of null
.verdict = true|a verdict that is not text
.issue = 0|issue 0
.issue = -1|a negative issue
.issue = 1.5|a fractional issue
.issue = "13"|an issue that is text
.criterion = 1|a criterion that is not text
.criterion = null|a criterion of null
.left_for_later = "false"|left_for_later as text
.left_for_later = 0|left_for_later as a number
.left_for_later = null|left_for_later of null
.file = null|a file of null
.file = 1|a file that is not text
.line = -1|a negative line of a verdict
.line = 1.5|a fractional line of a verdict
.line = "1"|a line that is text
.line = null|a line of null
.note = null|a note of null
.note = ["n"]|a note that is not text
CASES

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
if [[ "$schema_required" == "checked criteria findings summary" ]]; then pass; else fail "schema requires '$schema_required', the script checks 'checked criteria findings summary'"; fi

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

# The same for the verdicts.
schema_verdicts=$(jq -r '.properties.criteria.items.properties.verdict.enum | sort | join(" ")' "$SCHEMA")
expect_equal "cannot-judge met not-met" "$schema_verdicts" "schema verdicts"
for verdict in $(jq -r '.properties.criteria.items.properties.verdict.enum[]' "$SCHEMA"); do
  run_criteria 1 "$(criterion "$verdict" "the criterion" false "a.md" 1)"
  expect_code 0 "schema verdict '$verdict'"
  expect_out "#13 the criterion" "schema verdict '$verdict'"
done
schema_fields=$(jq -r '.properties.criteria.items.required | sort | join(" ")' "$SCHEMA")
expect_equal "criterion file issue left_for_later line note verdict" "$schema_fields" "schema fields of a verdict"
expect_equal "$schema_fields" "$(jq -r '.properties.criteria.items.properties | keys | join(" ")' "$SCHEMA")" "every field of a verdict is required"
for field in $schema_fields; do
  expect_invalid "$(jq -c --arg f "$field" '[del(.[$f])]' <<<"$valid_criterion")" "a verdict without '$field'"
done
expect_equal "null" "$(jq -c '.properties.missing_criteria' "$SCHEMA")" "the schema has no missing_criteria"

# --- CRITERIA_COUNT ---
for count in "" 00 01 -1 +1 1.5 1e3 0x10 10000 99999999999999999999 abc " 1" "1 " $'1\n' $'1\n2' "1;2"; do
  run_criteria "$count"
  expect_code 2 "CRITERIA_COUNT='$count'"
  expect_equal "" "$OUT" "CRITERIA_COUNT='$count' must print no comment"
done
OUT=$(unset CRITERIA_COUNT; REVIEW_JSON="$(review '[]')" bash "$SCRIPT" 2>/dev/null); CODE=$?
expect_code 2 "an unset CRITERIA_COUNT"
expect_equal "" "$OUT" "an unset CRITERIA_COUNT must print no comment"

printf 'format-ai-review: %d passed, %d failed\n' "$PASSED" "$FAILED"
[[ "$FAILED" -eq 0 ]]
