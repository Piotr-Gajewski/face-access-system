#!/usr/bin/env bash
# Tests for scripts/check-uv-line.sh. Run from the repository root:
#
#   bash scripts/tests/check-uv-line.test.sh
#
# Needs only bash and the usual text tools. Exits with 1 if any test fails.
set -uo pipefail

SCRIPT="scripts/check-uv-line.sh"
FAILED=0
PASSED=0
TMP=$(mktemp -d)
trap 'rm -r "$TMP"' EXIT

pass() { PASSED=$((PASSED+1)); }
fail() { printf 'FAIL: %s\n' "$1"; FAILED=$((FAILED+1)); }

# repo <name> <required-version> <uv_build bound>...: writes a workspace with one member per bound
# (m1, m2, ...) and prints its path. A required-version of "-" leaves the key out; a bound of "-" gives
# the member another build backend. The files carry the other keys and tables the script must skip.
repo() {
  local dir="$TMP/$1" required="$2" i=0 bound members=""
  shift 2
  mkdir -p "$dir"
  for bound in "$@"; do
    i=$((i+1))
    members+="    \"m$i\",  # member $i"$'\n'
    mkdir -p "$dir/m$i"
    {
      printf '[project]\nname = "m%d"\nrequires-python = "==3.12.*"\ndependencies = ["requests>=2"]\n\n' "$i"
      printf '[build-system]\n'
      if [[ "$bound" == "-" ]]; then
        printf 'requires = ["hatchling>=1.0"]\nbuild-backend = "hatchling.build"\n'
      else
        printf 'requires = ["uv_build%s"]\nbuild-backend = "uv_build"\n' "$bound"
      fi
    } > "$dir/m$i/pyproject.toml"
  done
  {
    printf '# required-version = ">=9.9,<9.10" in a comment does not count\n'
    printf '[tool.uv.workspace]\nmembers = [\n%s]\n\n' "$members"
    printf '[tool.uv]  # settings\nexclude-newer = "1 week"\n'
    if [[ "$required" != "-" ]]; then printf 'required-version = "%s"\n' "$required"; fi
    printf 'no-build = true\n\n[tool.other]\nrequired-version = ">=9.9,<9.10"\n'
  } > "$dir/pyproject.toml"
  printf '%s' "$dir"
}

# expect <description> <exit code> <text the output must contain> <arguments>...
expect() {
  local description="$1" want="$2" text="$3" got output
  shift 3
  output=$(bash "$SCRIPT" "$@" 2>&1)
  got=$?
  if [[ "$got" -ne "$want" ]]; then
    fail "$description: exit $got, expected $want"$'\n'"$output"
  elif [[ "$output" != *"$text"* ]]; then
    fail "$description: output does not contain \"$text\""$'\n'"$output"
  else
    pass
  fi
}

# --- in the line ---
expect "every bound in the line" 0 'uv line 0.13: required-version ">=0.13.7,<0.14", uv_build of 2 members' \
  "$(repo ok ">=0.13.7,<0.14" ">=0.13.12,<0.14.0" ">=0.13.12,<0.14")"
expect "spaces and a three-part upper bound" 0 "uv line 0.13" \
  "$(repo spaces ">= 0.13.12, < 0.14.0" ">=0.13,<0.14")"
expect "the line after 1.0" 0 "uv line 1.2" \
  "$(repo one ">=1.2.0,<1.3" ">=1.2.3,<1.3.0")"

# --- out of the line ---
expect "lower bound of uv_build in the next line" 1 'm2/pyproject.toml: uv_build ">=0.14.0,<0.15.0" is not in the uv line 0.13' \
  "$(repo next ">=0.13.7,<0.14" ">=0.13.12,<0.14.0" ">=0.14.0,<0.15.0")"
expect "upper bound of uv_build too wide" 1 'm1/pyproject.toml: uv_build ">=0.13.12,<0.15"' \
  "$(repo wide ">=0.13.7,<0.14" ">=0.13.12,<0.15")"
expect "uv_build without an upper bound" 1 'm1/pyproject.toml: uv_build ">=0.13.12"' \
  "$(repo open ">=0.13.7,<0.14" ">=0.13.12")"
expect "a member without uv_build" 1 "m2/pyproject.toml: no uv_build in [build-system] requires" \
  "$(repo hatch ">=0.13.7,<0.14" ">=0.13.12,<0.14" "-")"

# --- errors ---
expect "no required-version" 2 "has no [tool.uv] required-version" "$(repo none "-" ">=0.13.12,<0.14")"
expect "required-version over two lines" 2 'required-version ">=0.13,<0.15" is not one minor line' \
  "$(repo two ">=0.13,<0.15" ">=0.13.12,<0.14")"
expect "required-version as an exact version" 2 'required-version "==0.13.12" is not one minor line' \
  "$(repo exact "==0.13.12" ">=0.13.12,<0.14")"
dir=$(repo missing ">=0.13.7,<0.14" ">=0.13.12,<0.14")
rm "$dir/m1/pyproject.toml"
expect "a member without pyproject.toml" 2 "cannot read $dir/m1/pyproject.toml" "$dir"
expect "no pyproject.toml in the root" 2 "cannot read $TMP/empty/pyproject.toml" "$TMP/empty"
expect "two arguments" 2 "Usage:" a b

printf '%d passed, %d failed\n' "$PASSED" "$FAILED"
[[ "$FAILED" -eq 0 ]]
