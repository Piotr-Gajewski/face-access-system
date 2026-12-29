#!/usr/bin/env bash
# format-ai-review.sh - turns the JSON of the AI reviewer into the Markdown of a pull request comment.
#
#   REVIEW_JSON='{"summary":"...","checked":[],"criteria":[],"findings":[]}' CRITERIA_COUNT=0 \
#     REPO=owner/repo HEAD_SHA=<sha> RUN_URL=<url> MODEL=<model> bash scripts/format-ai-review.sh > comment.md
#
# Used by .github/workflows/ai-review.yml (CONTRIBUTING.md, "AI review"). The JSON follows
# .github/ai-review/findings.schema.json. It is text written by a model that has read the pull
# request, so it is treated as untrusted data: it comes in through the environment, never as an
# argument or inside shell code, it is never executed, and the comment cannot mention people.
#
# CRITERIA_COUNT is the number of checkboxes in the linked issues, counted without the model: 0 to
# 9999, without leading zeros. Unset or anything else is wrong usage.
#
# The section "### Acceptance criteria" shows `criteria`, one verdict for each acceptance criterion:
# - Each entry belongs to one group. The groups, in the order shown, with their labels:
#     Not met                 verdict not-met, left_for_later false
#     Cannot be judged        verdict cannot-judge
#     Met, no evidence given  verdict met, but file is blank or line is 0
#     Left for later          verdict not-met, left_for_later true
#     Met                     verdict met with a file and a line
#   left_for_later means something only with not-met; with another verdict it is ignored.
# - First a line with the size of each group that is not empty, counting also entries that are not
#   shown: "**1 not met · 1 cannot be judged · 1 met, no evidence given · 1 left for later · 9 met**".
# - Then one list item for each entry, in the order of the groups and, within a group, of the review:
#     - **Not met** · #13 the criterion · [`path:12`](link): the note
#   The place is left out when file is blank, and is linked by the same rules as in a finding.
#   A blank criterion is shown as "(not stated)". A blank note is left out for the two groups of met,
#   and shown as "no reason given" for the others. Blank means empty or only whitespace.
# - The group Met is inside <details> with the summary "Met (9)", the number of entries shown in it.
#   Every other group is visible without a click.
# - At most 30 entries are shown, the first ones in that order. When there are more, the section says
#   "Only 30 of 34 criteria are shown; 4 are not shown."
# - When there are fewer entries than CRITERIA_COUNT, the section says "The linked issues have 13
#   checkboxes, but the review gives 11 verdicts: 2 may be missing." It says so also for 0 verdicts.
# - Without entries and with CRITERIA_COUNT=0 there is no section.
# - Text is limited to 300 characters for a criterion and 500 for a note, is put on one line, and
#   cannot mention people or add HTML, e.g. close the <details>.
#
# Exit codes: 0 comment printed, 1 the JSON is not a valid review, 2 wrong usage.
set -euo pipefail

if [[ $# -gt 0 ]]; then
  echo "Usage: REVIEW_JSON=<json> CRITERIA_COUNT=<number> REPO=<owner/repo> HEAD_SHA=<sha> RUN_URL=<url> MODEL=<model> bash scripts/format-ai-review.sh" >&2
  exit 2
fi
for var in REVIEW_JSON CRITERIA_COUNT REPO HEAD_SHA RUN_URL MODEL; do
  if [[ -z "${!var-}" ]]; then
    echo "format-ai-review.sh: $var is not set" >&2
    exit 2
  fi
done
if [[ ! "$REPO" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ || ! "$HEAD_SHA" =~ ^[0-9a-f]{40}$ ]]; then
  echo "format-ai-review.sh: REPO must be owner/repo and HEAD_SHA a full commit SHA" >&2
  exit 2
fi
if [[ ! "$CRITERIA_COUNT" =~ ^(0|[1-9][0-9]{0,3})$ ]]; then
  echo "format-ai-review.sh: CRITERIA_COUNT must be a number from 0 to 9999" >&2
  exit 2
fi

MAX_FINDINGS=15   # the limit in .github/ai-review/instructions.md
MAX_CHECKED=10
MAX_CRITERIA=30
MAX_CRITERION=300  # characters
MAX_NOTE=500
MAX_TEXT=3000     # characters per text field; a comment may have at most 65536

# Validate the shape first, so a broken review fails loudly instead of posting half a comment.
# The severities, categories and verdicts are those of the schema; scripts/tests/format-ai-review.test.sh
# compares them.
valid='
  type == "object"
  and (.summary | type == "string")
  and (.checked | type == "array" and all(.[]; type == "string"))
  and (.criteria | type == "array" and all(.[];
        type == "object"
        and (.issue | type == "number" and . >= 1 and . == floor)
        and (.criterion | type == "string")
        and (.verdict | IN("met", "not-met", "cannot-judge"))
        and (.left_for_later | type == "boolean")
        and (.file | type == "string")
        and (.line | type == "number" and . >= 0 and . == floor)
        and (.note | type == "string")))
  and (.findings | type == "array" and all(.[];
        type == "object"
        and (.severity | IN("blocking", "should-fix", "idea"))
        and (.category | IN("bug", "security", "privacy", "performance", "research", "rules", "tests", "docs", "maintainability"))
        and (.title | type == "string")
        and (.file | type == "string")
        and (.line | type == "number" and . >= 0 and . == floor)
        and (.explanation | type == "string")
        and (.suggestion | type == "string")))
'
if ! jq -e "$valid" >/dev/null 2>&1 <<<"$REVIEW_JSON"; then
  echo "format-ai-review.sh: REVIEW_JSON is not a valid review (.github/ai-review/findings.schema.json)" >&2
  exit 1
fi

jq -r \
  --arg repo "$REPO" --arg sha "$HEAD_SHA" --arg run "$RUN_URL" --arg model "$MODEL" \
  --argjson max_findings "$MAX_FINDINGS" --argjson max_checked "$MAX_CHECKED" --argjson max_criteria "$MAX_CRITERIA" --argjson max_text "$MAX_TEXT" \
  --argjson max_criterion "$MAX_CRITERION" --argjson max_note "$MAX_NOTE" --argjson criteria_count "$CRITERIA_COUNT" '
  # Text from the model: no control characters except newlines and tabs, limited length, and a
  # zero-width space after every @, so the comment cannot notify anyone.
  def clean($max): gsub("[\u0000-\u0008\u000b-\u001f\u007f]"; "")
             | if length > $max then .[0:$max] + " …" else . end
             | gsub("@"; "@​");
  def clean: clean($max_text);
  def one_line: clean | gsub("[\r\n\t]+"; " ");
  def rank: {"blocking": 0, "should-fix": 1, "idea": 2}[.severity];
  def heading: {"blocking": "🔴 Blocking", "should-fix": "🟠 Should fix", "idea": "💡 Idea for later"}[.];
  # A link only for a plain repository path; anything else is shown as text.
  def location:
    if .file == "" then ""
    elif (.file | test("^[A-Za-z0-9_.][A-Za-z0-9_./-]*$")) and (.file | contains("..") | not) then
      (if .line > 0 then "\(.file):\(.line)" else .file end) as $text
      | (if .line > 0 then "#L\(.line)" else "" end) as $anchor
      | "[`\($text)`](https://github.com/\($repo)/blob/\($sha)/\(.file)\($anchor)) · "
    else "`" + (.file | one_line | gsub("`"; "")) + "` · "
    end;

  def blank: test("^\\s*$");
  # Text of a criterion: one line, and a zero-width space after every <, so it cannot add HTML.
  def short($max): gsub("\\s+"; " ") | gsub("^ | $"; "") | clean($max) | gsub("<"; "<​");
  # The groups of criteria, in the order shown.
  def groups: ["Not met", "Cannot be judged", "Met, no evidence given", "Left for later", "Met"];
  def group:
    if .verdict == "cannot-judge" then 1
    elif .verdict == "not-met" then (if .left_for_later then 3 else 0 end)
    elif (.file | blank) or .line == 0 then 2
    else 4 end;
  def criterion_item:
    (if .group == 2 or .group == 4 then "" else "no reason given" end) as $no_note
    | (if .file | blank then "" else location | rtrimstr(" · ") | gsub("<"; "<​") end) as $place
    | (if .note | blank then $no_note else .note | short($max_note) end) as $note
    | "- **\(groups[.group])** · #\(.issue) "
      + (if .criterion | blank then "(not stated)" else .criterion | short($max_criterion) end)
      + (if $place == "" then "" else " · " + $place end)
      + (if $note == "" then "" else ": " + $note end);

  (.findings | length) as $total
  | (.findings | to_entries | map(.value + {order: .key}) | sort_by(rank, .order) | .[0:$max_findings]) as $shown
  | (.criteria | to_entries | map(.value + {order: .key, group: (.value | group)}) | sort_by(.group, .order)) as $criteria
  | $criteria[0:$max_criteria] as $shown_criteria
  | [$shown_criteria[] | select(.group == 4)] as $met
  | [
      "## AI review (advisory)",
      "",
      (.summary | clean),
      "",
      (if $total == 0 then "**No findings.**"
       else "**Findings:** " + ([
              ("blocking", "should-fix", "idea") as $s
              | "\([$shown[] | select(.severity == $s)] | length) \({"blocking": "blocking", "should-fix": "should fix", "idea": "for later"}[$s])"
            ] | join(" · "))
       end),
      (if $total > $max_findings then "", "Only the first \($max_findings) of \($total) findings are shown." else empty end),
      ( $shown | group_by(rank)[] as $group
        | "", "### \($group[0].severity | heading)",
          ( $group[]
            | "", "**\(.title | one_line)**", "",
              "\(location)\(.category | one_line)", "",
              (.explanation | clean), "",
              "**Suggestion:** \(.suggestion | clean)" ) ),
      (if ($criteria | length) > 0 or $criteria_count > 0 then
         "", "### Acceptance criteria",
         (if ($criteria | length) > 0 then
            "", "**" + ([range(groups | length) as $g
                         | ([$criteria[] | select(.group == $g)] | length) as $n
                         | select($n > 0) | "\($n) \(groups[$g] | ascii_downcase)"] | join(" · ")) + "**"
          else empty end),
         (if ($criteria | length) < $criteria_count then
            "", "The linked issues have \($criteria_count) checkboxes, but the review gives \($criteria | length) verdicts: \($criteria_count - ($criteria | length)) may be missing."
          else empty end),
         (if ($criteria | length) > $max_criteria then
            "", "Only \($max_criteria) of \($criteria | length) criteria are shown; \(($criteria | length) - $max_criteria) are not shown."
          else empty end),
         (if ($shown_criteria | length) > ($met | length) then
            "", ($shown_criteria[] | select(.group != 4) | criterion_item)
          else empty end),
         (if ($met | length) > 0 then
            "", "<details><summary>Met (\($met | length))</summary>", "", ($met[] | criterion_item), "", "</details>"
          else empty end)
       else empty end),
      "",
      "<details><summary>What was checked</summary>",
      "",
      (if (.checked | length) == 0 then "- (not stated)" else (.checked[0:$max_checked][] | "- " + one_line) end),
      "",
      "</details>",
      "",
      "---",
      "<sub>Advisory review by \($model) of \($sha[0:7]) ([run](\($run))). It cannot approve, block or merge: the owner decides. To review again, add the `ai-review` label. Instructions: `.github/ai-review/instructions.md`.</sub>"
    ]
  | join("\n")
' <<<"$REVIEW_JSON"
