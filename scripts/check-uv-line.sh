#!/usr/bin/env bash
# check-uv-line.sh - checks that the uv_build bound of every workspace member is in the uv minor line
# of required-version.
#
#   bash scripts/check-uv-line.sh [repository root]
#
# The root pyproject.toml pins one uv minor line with [tool.uv] required-version, e.g.
# ">=0.13.7,<0.14": uv outside it stops before doing any work. uv does not compare the uv_build bound
# in [build-system] requires of the members with it, so this script does (CONTRIBUTING.md,
# "Dependency updates"). Both must have the form ">=X.Y[.Z],<X.(Y+1)[.0]".
#
# Reads the files as uv writes and as people format them: one key per line, string values in double
# quotes; the members array may span several lines.
#
# Exit codes: 0 every bound is in the line, 1 a bound is not, 2 usage error or a file that cannot be
# read.
set -euo pipefail

if [[ $# -gt 1 ]]; then
  echo "Usage: bash scripts/check-uv-line.sh [repository root]" >&2
  exit 2
fi
ROOT="${1:-.}"

die() { printf 'check-uv-line: %s\n' "$1" >&2; exit 2; }

# section_values <file> <table> <key>: prints every double-quoted string of <key> in [<table>], one per
# line, also when the value is an array over several lines.
section_values() {
  awk -v table="[$2]" -v key="$3" '
    # A table header; inside an array a line starting with "[" is a value, not a header
    !collecting && /^[ \t]*\[/ {
      header = $0; sub(/[ \t]*(#.*)?$/, "", header); sub(/^[ \t]*/, "", header)
      in_table = (header == table)
      next
    }
    in_table && !collecting && $0 ~ "^[ \t]*" key "[ \t]*=" {
      sub(/^[^=]*=[ \t]*/, "")
      collecting = 1
      array = /^\[/
    }
    collecting {
      text = $0
      sub(/#.*$/, "", text)
      done = !array || text ~ /\]/
      while (match(text, /"[^"]*"/)) {
        print substr(text, RSTART + 1, RLENGTH - 2)
        text = substr(text, RSTART + RLENGTH)
      }
      if (done) collecting = 0
    }
  ' "$1"
}

# minor_line <specifier>: prints "X.Y" for ">=X.Y[.Z],<X.(Y+1)[.0]" (spaces allowed), nothing otherwise.
minor_line() {
  local spec="${1// /}" re='^>=([0-9]+)\.([0-9]+)(\.[0-9]+)?,<([0-9]+)\.([0-9]+)(\.0)?$'
  if [[ "$spec" =~ $re ]] \
    && [[ "${BASH_REMATCH[4]}" -eq "${BASH_REMATCH[1]}" ]] \
    && [[ "${BASH_REMATCH[5]}" -eq $((BASH_REMATCH[2] + 1)) ]]; then
    printf '%s.%s' "${BASH_REMATCH[1]}" "${BASH_REMATCH[2]}"
  fi
}

root_file="$ROOT/pyproject.toml"
[[ -f "$root_file" && -r "$root_file" ]] || die "cannot read $root_file"

required=$(section_values "$root_file" tool.uv required-version | head -n 1)
[[ -n "$required" ]] || die "$root_file has no [tool.uv] required-version"
line=$(minor_line "$required")
[[ -n "$line" ]] || die "required-version \"$required\" is not one minor line (>=X.Y.Z,<X.Y+1)"

mapfile -t members < <(section_values "$root_file" tool.uv.workspace members)
[[ ${#members[@]} -gt 0 ]] || die "$root_file lists no [tool.uv.workspace] members"

failed=0
for member in "${members[@]}"; do
  file="$ROOT/$member/pyproject.toml"
  [[ -f "$file" && -r "$file" ]] || die "cannot read $file"
  build=$(section_values "$file" build-system requires | sed -n 's/^uv_build[ \t]*//p' | head -n 1)
  if [[ -z "$build" ]]; then
    printf '%s: no uv_build in [build-system] requires\n' "$member/pyproject.toml"
    failed=1
  elif [[ "$(minor_line "$build")" != "$line" ]]; then
    printf '%s: uv_build "%s" is not in the uv line %s of required-version "%s"\n' \
      "$member/pyproject.toml" "$build" "$line" "$required"
    failed=1
  fi
done

if [[ $failed -eq 0 ]]; then
  printf 'uv line %s: required-version "%s", uv_build of %d members in the line\n' \
    "$line" "$required" "${#members[@]}"
fi
exit "$failed"
